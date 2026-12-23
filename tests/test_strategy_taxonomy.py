"""Contract, source and multilingual checks for the opt-in strategy vocabulary."""

import hashlib
import json
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from jsonschema import Draft202012Validator

from src.creative_signal.contracts import (
    ROOT,
    SLUG,
    longer_list,
    read,
    schemas,
    vocab,
)
from src.creative_signal.gemini import _request
from src.creative_signal.onboard import onboard
from src.creative_signal.portfolio import portfolio
from src.creative_signal.provider import (
    annotate_unit,
    definition_scope,
    field_guide,
    instructions,
)
from src.creative_signal.review import policy, validate_inventory
from src.creative_signal.workspace import load_workspace


def observed(value, *sources):
    return {"value": value, "confidence": 0.91, "evidence_ids": list(sources)}


def complete(fields, structure):
    for name in structure:
        fields.setdefault(
            name, {"value": "unclear", "confidence": None, "evidence_ids": []}
        )


class StrategyTaxonomyTests(TestCase):
    def setUp(self):
        self.brand = read(ROOT / "config/brand.example.json")
        self.tax = read(ROOT / "config/strategy.json")
        self.guide = read(ROOT / "config/strategy-guide.json")
        self.batch = read(ROOT / "examples/board/batch.json")
        unit = next(u for u in self.batch["units"] if u["revision_id"] == "detail")
        self.batch["units"] = [unit]
        self.unit = unit

    def test_guide_defines_every_permitted_field_and_static_value_once(self):
        self.assertEqual(self.tax["version"], "strategy-v1")
        self.assertEqual(self.tax["version"], self.guide["version"])
        self.assertTrue(all(r.strip() for r in self.guide["rules"]))
        self.assertEqual(len(self.tax["axes"]), 26)
        self.assertEqual(len(self.tax["frames"]), 15)
        self.assertFalse(set(self.tax["axes"]) & set(self.tax["frames"]))
        for section in ("axes", "frames"):
            self.assertEqual(set(self.tax[section]), set(self.guide[section]))
            for key, values in self.tax[section].items():
                with self.subTest(section=section, key=key):
                    self.assertRegex(key, SLUG["pattern"])
                    item = self.guide[section][key]
                    self.assertEqual(set(item), {"question", "rule", "values"})
                    self.assertTrue(item["question"].endswith("?"))
                    self.assertTrue(item["rule"].strip())
                    if isinstance(values, str):
                        self.assertIn(values, ["$needs", "$themes", "$audiences"])
                        self.assertEqual(item["values"], {})
                        continue
                    self.assertEqual(list(item["values"]), values)
                    self.assertEqual(len(set(item["values"].values())), len(values))
                    for name, definition in item["values"].items():
                        self.assertRegex(name, SLUG["pattern"])
                        self.assertTrue(definition.strip())

    def test_earlier_ids_preserved_without_relabelling_observations(self):
        merged = vocab(self.brand, self.tax)
        for source in ("focus", "taxonomy"):
            old = read(ROOT / f"config/{source}.json")
            self.assertNotEqual(old["version"], self.tax["version"])
            for section, fields in vocab(self.brand, old).items():
                for name, values in fields.items():
                    self.assertTrue(set(values) <= set(merged[section][name]), name)
        with self.assertRaises(ValueError):
            validate_inventory(self.brand, self.tax, self.batch)
        self.unit["vision"]["taxonomy_version"] = self.tax["version"]
        # Changing a version string alone cannot supply fields that were never seen.
        with self.assertRaises(ValueError):
            validate_inventory(self.brand, self.tax, self.batch)

    def test_labels_in_other_scripts_keep_their_private_id_namespaces(self):
        self.brand.update(
            audiences=["first"],
            themes=["materials"],
            needs={"visit": "どんな体験ですか？"},
            audience_labels={"first": "المشتركون الجدد"},
            theme_labels={"materials": "素材を選ぶ"},
        )
        policy(self.brand)
        schema = schemas(self.brand, self.tax)
        for contract in schema.values():
            Draft202012Validator.check_schema(contract)
        fields = vocab(self.brand, self.tax)["axes"]
        for name, key in (
            ("intended_audience", "first"),
            ("messaging_theme", "materials"),
            ("need", "visit"),
        ):
            self.assertEqual(fields[name], [key, "unclear", "inapplicable"])
        for text in ("どんな体験ですか？", "المشتركون الجدد", "素材を選ぶ"):
            self.assertNotIn(text, json.dumps(schema["vision"], ensure_ascii=False))
            self.assertNotIn(text, json.dumps(self.guide, ensure_ascii=False))

    def _annotation(self):
        note = deepcopy(self.unit["vision"])
        note["taxonomy_version"] = self.tax["version"]
        complete(note["axes"], self.tax["axes"])
        for segment in note["segments"]:
            complete(segment["tags"], self.tax["frames"])
        note["axes"].update(
            use_case=observed("repair", "promise"),
            mechanism=observed("direct_statement", "promise"),
            opening_channel=observed("visual", "card-1"),
            hook_tactic=observed("sensory_detail", "card-1"),
            cta_commitment=observed("inspect", "button"),
        )
        note["segments"][0]["tags"]["visual_device"] = observed("plain_scene", "card-1")
        return note

    def test_strategy_observations_make_it_into_the_private_portfolio(self):
        self.unit["vision"] = self._annotation()
        row = portfolio(self.brand, self.tax, self.batch)["names"]["detail"]
        self.assertEqual(row["tags"]["mechanism"], "direct_statement")
        self.assertEqual(row["tags"]["hook_tactic"], "sensory_detail")
        self.assertEqual(row["tags"]["cta_commitment"], "inspect")
        self.assertEqual(row["opening"]["visual_device"], "plain_scene")
        self.assertEqual(row["opening"]["subject"], "hands")
        self.assertNotIn("speaker_role", row["tags"])
        self.assertIn("speaker_role", row["audit"]["withheld_axes"])

    def test_invalid_or_unsupported_choices_do_not_count(self):
        note = self._annotation()
        self.unit["vision"] = note
        for invalid in (
            observed("unlisted_approach", "promise"),
            observed("direct_statement"),
        ):
            note["axes"]["mechanism"] = invalid
            with self.assertRaises(ValueError):
                validate_inventory(self.brand, self.tax, self.batch)

    def test_guide_is_attached_to_the_expected_vocabulary_only(self):
        rule = self.guide["axes"]["mechanism"]["rule"]
        self.assertIn(rule, instructions(self.tax))
        self.assertNotIn(rule, instructions(read(ROOT / "config/taxonomy.json")))
        self.tax["axes"]["mechanism"].append("brand_specific")
        with self.assertRaises(ValueError):
            instructions(self.tax)
        self.tax["version"] = "custom-local-v1"
        self.assertNotIn(rule, instructions(self.tax))

    def test_new_fields_require_evidence_of_the_correct_kind(self):
        self.unit["vision"] = self._annotation()
        self.unit["vision"]["axes"].update(
            speaker_role=observed("founder", "card-1"),
            voice_style=observed("playful", "card-1"),
            opening_channel=observed("speech", "headline"),
            awareness_cue=observed("problem", "button"),
            mechanism=observed("visual_contrast", "button"),
            use_case=observed("repair", "button"),
        )
        row = portfolio(self.brand, self.tax, self.batch)["names"]["detail"]
        for key in (
            "speaker_role",
            "voice_style",
            "opening_channel",
            "awareness_cue",
            "mechanism",
            "use_case",
        ):
            self.assertNotIn(key, row["tags"])
            self.assertIn(key, row["audit"]["withheld_axes"])

    def test_saved_workspace_uses_the_selected_version(self):
        with TemporaryDirectory() as folder:
            destination = Path(folder) / "brand"
            answers = read(ROOT / "examples/onboarding.json")
            answers.update(tag_mode="strategy")
            onboard(destination, answers)
            _, chosen, config, _, _ = load_workspace(destination)
            self.assertEqual(chosen, longer_list()[0])
            self.assertEqual(config["taxonomy_version"], "strategy-v2")

    def test_the_first_list_stays_as_it_was_published(self):
        """Saved workspaces and labels carry this version, so it can't change."""
        for data, digest in (
            (self.tax, "1ede1921e2aab6d5"),
            (self.guide, "e14be03eea7e4779"),
        ):
            text = json.dumps(data, sort_keys=True, ensure_ascii=False)
            self.assertEqual(hashlib.sha256(text.encode()).hexdigest()[:16], digest)
        self.assertEqual(field_guide(self.tax), self.guide)

    def test_the_longer_list_only_adds_choices(self):
        tax, guide = longer_list()
        more = read(ROOT / "config/strategy-additions.json")
        self.assertEqual((tax["version"], guide["version"]), ("strategy-v2",) * 2)
        self.assertEqual(definition_scope(tax), "strategy")
        self.assertEqual(field_guide(tax), guide)
        added = {}
        for group in ("axes", "frames"):
            self.assertEqual(list(tax[group]), list(self.tax[group]))
            for field, values in tax[group].items():
                before = self.tax[group][field]
                if values != before:
                    self.assertEqual(values[: len(before)], before)
                    added[field] = values[len(before) :]
                    words = guide[group][field]["values"]
                    self.assertEqual(list(words), values)
                    self.assertEqual(len(set(words.values())), len(values))
        self.assertEqual(
            added, {f: list(v) for g in ("axes", "frames") for f, v in more[g].items()}
        )
        self.assertIn("creator", added["speaker_role"])
        self.assertIn("giveaway", added["offer_type"])
        self.assertLessEqual({"vlog", "meme", "quiz"}, set(added["visual_format"]))
        self.assertLessEqual(
            {"email_screen", "search_screen"}, set(added["visual_device"])
        )
        for contract in schemas(self.brand, tax).values():
            Draft202012Validator.check_schema(contract)

    def test_adapter_builds_an_ordered_request_without_a_live_provider(self):
        fixture = self._annotation()
        request = {}

        class LocalProbe:
            def observe(self, **parts):
                body, _ = _request(**parts)
                request.update(json.loads(body))
                return {key: fixture[key] for key in ("axes", "segments", "evidence")}

        raw = (ROOT / "examples/board/art/frame-4.webp").read_bytes()
        result = annotate_unit(
            unit=self.unit,
            brand=self.brand,
            taxonomy=self.tax,
            observer=LocalProbe(),
            media=(raw,),
            model_ref="local-probe",
            prompt_version="probe-v1",
            observed_at="2026-05-02T09:00:00Z",
            locale="fr-CA",
            processing_authorized=True,
            synthetic=True,
        )
        self.assertEqual(result["taxonomy_version"], "strategy-v1")
        rules = request["systemInstruction"]["parts"][0]["text"]
        self.assertIn("visual_device", rules)
        self.assertIn("mechanism", rules)
        payload = json.loads(request["contents"][0]["parts"][-1]["text"])
        self.assertEqual(payload["locale"], "fr-CA")
        self.assertFalse(
            {"intent", "need_definitions", "audience_labels", "theme_labels"}
            & payload.keys()
        )
