"""Offline camera, transcript, provider response and taxonomy boundaries."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from src.creative_signal import gemini, ledger, provider, retrieval
from src.creative_signal.contracts import ROOT, SLUG, read, schemas
from src.creative_signal.diversity import signature
from src.creative_signal.portfolio import portfolio
from src.creative_signal.review import validate_inventory
from src.creative_signal.vision_audit import audit_unit, opening_tags


def label(value, *ids):
    return {"value": value, "confidence": 0.96, "evidence_ids": list(ids)}


def response(parts):
    return json.dumps(
        {"candidates": [{"finishReason": "STOP", "content": {"parts": parts}}]}
    ).encode()


class ProviderProtocol(TestCase):
    def test_remove_thought_only_keep_text_with_signature(self):
        body = response(
            [
                {"thought": True, "text": "discard"},
                {"thought": True, "text": "another"},
                {"thoughtSignature": "opaque", "text": "copy"},
            ]
        )
        with patch.object(gemini, "_post", return_value=body):
            result = gemini.GeminiObserver("my-model").write(
                instructions="Draft", brief="supply copy"
            )
        self.assertEqual(result, "copy")

    def test_structured_tagging_ignores_summary_but_still_checks_payload(self):
        observation = {"axes": [], "evidence": [], "segments": []}
        schema = gemini._response_schema({"need": []}, {"framing": []}, ["headline"])
        summary = {"thought": True, "text": "discard"}
        decoded = gemini._decode(
            response([summary, {"text": json.dumps(observation)}]), schema
        )
        self.assertEqual(decoded["axes"], {})
        malformed = response([summary, {"text": "{}"}])
        with self.assertRaises(ValueError):
            gemini._decode(malformed, schema)

    def test_incomplete_or_ambiguous_answers_stay_rejected(self):
        summary = {"thought": True, "text": "omit"}
        answer = {"text": "text"}
        for case in [
            [],
            [summary],
            [answer, answer],
            [summary, {"text": " "}],
            [{"thought": "true", "text": "no"}, answer],
            [answer, {"functionCall": {}}],
            [{**answer, "inlineData": {}}],
            [None, answer],
        ]:
            with self.subTest(case=case), self.assertRaises(ValueError):
                gemini._output_text(response(case))

    def test_model_aliases_are_stable_bounded_and_distinct(self):
        models = [
            "gemini-3.5",
            "gemini-3-5",
            "Gemini-3-5",
            "2-test",
            "mref-test",
            "a" * 99 + "0",
            "a" * 99 + "1",
        ]
        aliases = [gemini.model_ref(m) for m in models]
        self.assertEqual(len(set(aliases)), len(models))
        self.assertEqual(aliases[1], "gemini-3-5")
        self.assertNotEqual(gemini.model_ref(aliases[0]), aliases[0])
        for model, alias in zip(models, aliases, strict=True):
            self.assertRegex(alias, SLUG["pattern"])
            self.assertEqual(gemini.model_ref(model), alias)
        for invalid in ("../bad", "", None, "x" * 101):
            with self.assertRaises(ValueError):
                gemini.model_ref(invalid)


class GuidedLabels(TestCase):
    def setUp(self):
        self.brand = read(ROOT / "config/brand.example.json")
        self.brand["needs"] = {
            "custom_question": "Never send this confidential question"
        }
        self.guide = read(ROOT / "config/strategy-guide.json")
        self.image = (ROOT / "examples/board/art/frame-0.webp").read_bytes()
        self.part = read(ROOT / "examples/board/batch.json")["units"][0]["parts"][0]

    def test_angle_definitions_exactly_match_each_profile_and_preserve_private_ids(
        self,
    ):
        for name in ("focus", "taxonomy", "strategy"):
            tax = read(ROOT / f"config/{name}.json")
            body, _ = gemini._request(
                provider.instructions(tax),
                schemas(self.brand, tax)["vision"],
                (self.image,),
                {"parts": [self.part]},
            )
            prompt = json.loads(body)["systemInstruction"]["parts"][0]["text"]
            self.assertIn("custom_question", prompt)
            self.assertNotIn("Never send this confidential question", prompt)
            for key, text in self.guide["axes"]["angle"]["values"].items():
                with self.subTest(profile=name, angle=key):
                    self.assertEqual(
                        prompt.count(text), int(key in tax["axes"]["angle"])
                    )
            self.assertIn("demonstration", prompt)
            if name == "strategy":
                self.assertNotIn(
                    json.dumps(tax["axes"]["hook_tactic"], separators=(",", ":"))[:-1],
                    prompt,
                )
                self.assertLess(len(prompt.encode()), 47_000)

    def test_unknown_version_does_not_inherit_fixed_semantics(self):
        for name in ("focus", "taxonomy", "strategy"):
            tax = read(ROOT / f"config/{name}.json")
            tax["axes"]["angle"].append("new_promise")
            with self.assertRaisesRegex(ValueError, "own version"):
                provider.instructions(tax)
            tax["version"] = "independent-v2"
            self.assertEqual(provider.definition_scope(tax), "ids_only")
            body, _ = gemini._request(
                provider.instructions(tax),
                schemas(self.brand, tax)["vision"],
                (self.image,),
                {"parts": [self.part]},
            )
            prompt = json.loads(body)["systemInstruction"]["parts"][0]["text"]
            self.assertIn("new_promise", prompt)
            self.assertNotIn(self.guide["axes"]["angle"]["rule"], prompt)


class OpeningEvidence(TestCase):
    def setUp(self):
        self.brand = read(ROOT / "config/brand.example.json")
        self.tax = read(ROOT / "config/strategy.json")
        self.batch = read(ROOT / "examples/driftloom.json")
        self.unit = next(
            u for u in self.batch["units"] if u["revision_id"] == "local-video"
        )
        self.batch["units"] = [self.unit]
        self.v = self.unit["vision"]
        self.v["taxonomy_version"] = self.tax["version"]
        self.v["segments"] = self.v["segments"][:1]
        self.seg = self.v["segments"][0]
        self.seg["end_ms"] = 6000
        for group, keys in (
            (self.v["axes"], self.tax["axes"]),
            (self.seg["tags"], self.tax["frames"]),
        ):
            for k in keys:
                group.setdefault(
                    k, dict(value="unclear", evidence_ids=[], confidence=None)
                )
        self.late = next(e for e in self.v["evidence"] if e["id"] == "part-1-1")
        self.late.update(start_ms=5500, end_ms=6000)
        self.v["axes"].update(
            hook_tactic=label("demonstration", "part-1-1"),
            opening_channel=label("visual", "part-1-1"),
        )
        self.seg["tags"].update(
            framing=label("macro", "part-1-1"), camera=label("pan", "part-1-1")
        )

    def test_late_only_evidence_stays_on_segment_not_opening_or_learning(self):
        validate_inventory(self.brand, self.tax, self.batch)
        row = portfolio(self.brand, self.tax, self.batch)["names"]["local-video"]
        self.assertNotIn("hook_tactic", row["tags"])
        self.assertNotIn("opening_channel", row["tags"])
        self.assertNotIn("camera", row["opening"])
        self.assertNotIn("framing", row["opening"])
        self.assertEqual(
            row["audit"]["segments"][0]["eligible_tags"]["framing"], "macro"
        )
        self.assertEqual(row["opening"]["subject"], "product")
        self.assertNotIn("framing", signature(self.unit, 0.8))
        self.assertNotIn("hook_tactic", signature(self.unit, 0.8))
        with TemporaryDirectory() as temp:
            db = Path(temp) / "events.sqlite"
            ledger.ingest(db, self.brand, self.tax, self.batch)

            def current():
                return ledger.snapshot(
                    db, "demo", "2026-04-03", brand=self.brand, tax=self.tax
                )["revisions"][0]

            self.assertNotIn("framing", opening_tags(current()))
            self.assertIsNone(retrieval._treatment(current())["background"])
            self.assertEqual(current()["tags"]["hook_tactic"]["value"], "unclear")
            # Old observations keep their audit trail until a new review is supplied.
            with closing(sqlite3.connect(db)) as con, con:
                con.execute("""UPDATE history SET payload=json_set(payload,'$.audit_version','evidence-v1')
                               WHERE kind='observation'""")
            self.assertIn("needs_evidence_reaudit", current()["flags"])
            self.assertFalse(current()["tags"])

    def test_bounded_opening_requires_localized_cue(self):
        for start, end, accepted in (
            (0, 6000, False),
            (0, 3000, True),
            (2999, 3001, False),
            (3000, 3200, False),
        ):
            self.late.update(start_ms=start, end_ms=end)
            validate_inventory(self.brand, self.tax, self.batch)
            audit = audit_unit(self.unit, 0.8)
            with self.subTest(start=start, end=end):
                for name in ("opening_channel", "hook_tactic"):
                    self.assertEqual(name in audit["eligible_axes"], accepted)
                self.assertEqual("framing" in opening_tags(self.unit, audit), accepted)
        self.late.update(start_ms=2100, end_ms=2300)
        self.seg["end_ms"] = 2000
        self.seg["tags"].update(
            framing=label("wide", "part-1-0"), camera=label("pan", "part-1-0")
        )
        validate_inventory(self.brand, self.tax, self.batch)
        self.assertNotIn("hook_tactic", audit_unit(self.unit, 0.8)["eligible_axes"])

    def test_supplied_opening_copy_survives_without_turning_late_frames_into_a_visual_hook(
        self,
    ):
        self.v["axes"]["hook_tactic"] = label("question", "h")
        self.v["axes"]["opening_channel"] = label("mixed", "h", "part-1-1")
        validate_inventory(self.brand, self.tax, self.batch)
        audit = audit_unit(self.unit, 0.8)
        self.assertEqual(audit["eligible_axes"]["hook_tactic"], "question")
        self.assertEqual(audit["axis_issues"]["opening_channel"], "needs_opening")
        self.assertNotIn("framing", opening_tags(self.unit, audit))

    def test_sound_off_for_dialogue_needs_spoken_reference(self):
        for source in ("speech", "sound"):
            self.v["evidence"].append(
                dict(self.late, id=source, source=source, box=None, note="Clip audio")
            )
        self.v["axes"].update(
            audio_role=label("dialogue", "speech"),
            sound_off=label("complete", "part-1-0", "sound"),
        )
        validate_inventory(self.brand, self.tax, self.batch)
        self.assertEqual(
            audit_unit(self.unit, 0.8)["axis_issues"]["sound_off"], "needs_speech"
        )
        self.v["axes"]["sound_off"] = label("complete", "part-1-0", "speech")
        self.assertEqual(
            audit_unit(self.unit, 0.8)["eligible_axes"]["sound_off"], "complete"
        )
