"""Evidence-isolation checks with generated observations and no credential."""

import json
import os
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from test_gemini import message, wire_reply
from src.creative_signal import gemini, intake, operations, provider
from src.creative_signal.contracts import ROOT, read
from src.creative_signal.tag_batch import tag_batch


class Prompt(TestCase):
    def test_unique_version_and_specific_instructions(self):
        self.assertEqual(gemini.PROMPT_VERSION, "evidence-v14")
        for marker in ("160 characters", "same part", "0.0", "each occurrence"):
            self.assertIn(marker, gemini.LOCAL_EVIDENCE)
            self.assertIn(marker, gemini.COMPACT_EVIDENCE)


class FieldReview(TestCase):
    def test_observer_has_explicit_local_path(self):
        self.assertTrue(callable(gemini.GeminiObserver("gemini-test").review_fields))


class SavedFields(TestCase):
    def setUp(self):
        self.enterContext(
            patch(
                "socket.socket.connect",
                side_effect=AssertionError("unexpected connection"),
            )
        )
        self.temp = Path(self.enterContext(TemporaryDirectory()))
        self.batch = read(ROOT / "examples/board/batch.json")
        self.brand = read(ROOT / "config/brand.example.json")
        self.tax = read(ROOT / "config/taxonomy.json")
        self.unit = self.batch["units"][0]
        self.wire = wire_reply(self.unit)
        self.unit["vision"] = None
        self.batch["units"] = [self.unit]
        self.files = [
            p
            for p in (ROOT / "examples/board/art").glob("*.webp")
            if sha256(p.read_bytes()).hexdigest() == self.unit["parts"][0]["sha256"]
        ]
        self.media = intake.bound_media(self.unit, self.files)
        self.model = "demo-reader"
        self.actor = gemini.GeminiObserver(self.model)

    def answer(self):
        raw = json.loads(message(json.dumps(self.wire)))
        raw["modelVersion"] = self.model
        return operations.encode(raw).encode()

    def args(self, prompt="evidence-v14", glossary=False):
        state = {}

        class Observe:
            def observe(_, **kw):
                body, _ = gemini._request(**kw, prompt_version=prompt)
                rendered = json.loads(body)["systemInstruction"]["parts"][0]["text"]
                if prompt == gemini.PROMPT_VERSION:
                    self.assertTrue(
                        rendered.endswith(
                            gemini.LOCAL_EVIDENCE
                            if glossary
                            else gemini.COMPACT_EVIDENCE
                        )
                    )
                state["body"] = body
                raise StopIteration

        with self.assertRaises(StopIteration):
            provider.annotate_unit(
                brand=self.brand,
                taxonomy=self.tax,
                unit=self.unit,
                media=self.media,
                model_ref=self.model,
                observed_at=intake.now(),
                processing_authorized=True,
                prompt_version=prompt,
                share_glossary=glossary,
                locale="en",
                observer=Observe(),
            )
        response = self.answer()
        unit = operations.encode(self.unit).encode()
        receipt = dict(
            model=self.model,
            profile="developer",
            locale="en",
            prompt_version=prompt,
            share_glossary=glossary,
            share_labels=False,
            unit_sha256=sha256(unit).hexdigest(),
            response_sha256=sha256(response).hexdigest(),
            request_sha256=sha256(state["body"]).hexdigest(),
            observed_at=intake.now(),
            scope_sha256=operations.digest([self.brand, self.tax]),
        )
        return dict(
            brand=self.brand,
            taxonomy=self.tax,
            unit_bytes=unit,
            media=self.media,
            response_bytes=response,
            receipt=receipt,
            receipt_sha256=operations.digest(receipt),
        )

    def field(self, n):
        return next(e for e in self.wire["axes"] if e["name"] == n)

    def anchor(self, k):
        return next(e for e in self.wire["evidence"] if e["id"] == k)

    def test_both_versions_accepted_only_under_original_dispatch(self):
        old = self.args("evidence-v13")
        fresh = self.args()
        self.assertNotEqual(
            old["receipt"]["request_sha256"], fresh["receipt"]["request_sha256"]
        )
        for a in (old, fresh, self.args(glossary=True)):
            report = self.actor.review_fields(**a)
            self.assertEqual(report["state"], "stock_valid")
        old["receipt"]["prompt_version"] = "evidence-v14"
        old["receipt_sha256"] = operations.digest(old["receipt"])
        with self.assertRaisesRegex(ValueError, "Request changed"):
            self.actor.review_fields(**old)

    def test_shared_bad_note_does_not_taint_independent_pixels(self):
        self.anchor("promise")["note"] = "a" * 221
        result = self.actor.review_fields(**self.args())
        self.assertEqual(result["state"], "partial_diagnostic")
        self.assertFalse(result["whole_record_valid"])
        self.assertEqual(result["eligible"]["asset_type"], "photo")
        for key in ("angle", "messaging_theme", "need", "offer_type", "seasonality"):
            self.assertNotIn(key, result["eligible"])
        self.assertNotIn("a" * 221, json.dumps(result))
        self.assertNotIn("vision", result)

    def test_unquoted_primary_requires_an_actual_passage(self):
        for damaged in (False, True):
            with self.subTest(damaged=damaged):
                self.anchor("card-1")["note"] = "x" * (225 if damaged else 8)
                self.anchor("promise")["note"] = (
                    "Fictional unrelated offer comes with a paid vacation."
                )
                report = self.actor.review_fields(**self.args())
                self.assertEqual(
                    report["state"], "partial_diagnostic" if damaged else "stock_valid"
                )
                for field in ("messaging_theme", "hook_tactic", "story_structure"):
                    self.assertNotIn(field, report["eligible"])
                self.anchor("promise")["note"] = self.unit["copy"]["primary"]
                actual = self.actor.review_fields(**self.args())
                self.assertIn("messaging_theme", actual["eligible"])

    def test_explicit_ordered_excerpt_can_locate_topic_but_cannot_cover_offer(self):
        for bad_box in (False, True):
            if bad_box:
                self.anchor("card-1")["box"] = [0, 0, 5, 1]
            for text, eligible in (
                ("“A clean silhouette ... the Field bag.”", True),
                ("“A clean silhouette … the Field bag.”", True),
                ("A clean silhouette ... the Field bag.", False),
                ("“the Field bag ... A clean silhouette”", False),
                ("“A clean silhouette ... the expensive bag.”", False),
                ("“A clean silhouette ...”", True),
                ("“A clean silhouette … invented ending”", False),
            ):
                with self.subTest(bad_box=bad_box, text=text):
                    self.anchor("promise")["note"] = text
                    report = self.actor.review_fields(**self.args())
                    self.assertEqual("need" in report["eligible"], eligible)
                    self.assertNotIn("offer_type", report["eligible"])

    def test_invalid_box_never_clipped(self):
        self.anchor("card-1")["box"] = [0, 0, 8.895, 1]
        result = self.actor.review_fields(**self.args())
        self.assertIn("invalid_region", result["root_reasons"])
        self.assertNotIn("asset_type", result["eligible"])
        self.assertNotIn("visual_format", result["eligible"])
        self.assertIn("headline_tactic", result["eligible"])

    def test_no_dangling_ids_or_duplicates(self):
        self.anchor("promise")["note"] = "b" * 222
        self.field("asset_type")["evidence_ids"] = ["nowhere"]
        self.assertEqual(self.actor.review_fields(**self.args())["eligible"], {})
        self.wire["evidence"].append(deepcopy(self.anchor("promise")))
        self.assertEqual(self.actor.review_fields(**self.args())["eligible"], {})

    def test_untrusted_receipt_stops(self):
        for field in ("response_bytes", "unit_bytes"):
            k = self.args()
            k[field] += b" "
            with self.assertRaises(ValueError):
                self.actor.review_fields(**k)
        k = self.args()
        k["media"] = (b"not-original",)
        with self.assertRaises(ValueError):
            self.actor.review_fields(**k)
        k = self.args()
        k["receipt_sha256"] = "f" * 64
        with self.assertRaises(ValueError):
            self.actor.review_fields(**k)

    def test_scope_and_provider_identity_are_required(self):
        k = self.args()
        k["brand"] = deepcopy(self.brand)
        k["brand"]["version"] = "independent-v2"
        with self.assertRaisesRegex(ValueError, "scope"):
            self.actor.review_fields(**k)
        k = self.args()
        changed = operations.decode(k["response_bytes"])
        changed["modelVersion"] = "other-reader"
        k["response_bytes"] = operations.encode(changed).encode()
        k["receipt"]["response_sha256"] = sha256(k["response_bytes"]).hexdigest()
        k["receipt_sha256"] = operations.digest(k["receipt"])
        with self.assertRaisesRegex(ValueError, "Model identity"):
            self.actor.review_fields(**k)

    def test_lost_rights_block_even_correctly_bound_bytes(self):
        k = self.args()
        item = operations.decode(k["unit_bytes"])
        item["checks"]["rights"] = "restricted"
        k["unit_bytes"] = operations.encode(item).encode()
        k["receipt"]["unit_sha256"] = sha256(k["unit_bytes"]).hexdigest()
        k["receipt_sha256"] = operations.digest(k["receipt"])
        with self.assertRaises(ValueError):
            self.actor.review_fields(**k)

    def test_amount_evidence_always_withheld_on_damaged_record(self):
        self.anchor("promise")["note"] = "b" * 240
        self.field("offer_type")["value"] = "none"
        self.wire["offer_context"] = dict(
            offers_now="no",
            condition=None,
            full_sentence=None,
            source_kind=None,
            amounts=[dict(role="minimum", evidence_id="card-1", quote="USD 30")],
        )
        result = self.actor.review_fields(**self.args())
        self.assertNotIn("offer_type", result["eligible"])
        self.assertNotIn("asset_type", result["eligible"])

    def test_one_bad_reference_blocks_even_with_a_good_reference(self):
        self.anchor("promise")["note"] = "z" * 228
        self.field("asset_type")["evidence_ids"].append("promise")
        self.field("visual_format")["confidence"] = 0.01
        out = self.actor.review_fields(**self.args())
        self.assertNotIn("asset_type", out["eligible"])
        self.assertEqual(out["axis_issues"]["visual_format"], "low_confidence")

    def availability(self):
        # The damaged anchor is separate from the audience and offer.
        self.anchor("button")["note"] = "x" * 223
        self.wire["evidence"].append(
            dict(
                self.anchor("card-1"),
                id="notice",
                source="ocr",
                box=[0.2, 0.3, 0.6, 0.4],
                note="Now available for all commuters.",
            )
        )
        self.field("intended_audience").update(
            value="commuters", confidence=0.96, evidence_ids=["notice", "promise"]
        )
        self.field("offer_type").update(
            value="availability", confidence=0.96, evidence_ids=["notice"]
        )
        self.wire["offer_context"] = dict(
            offers_now="yes",
            condition=None,
            source_kind="image",
            ending="complete",
            full_sentence="Now available for all commuters.",
            amounts=[],
            not_terms=[],
        )

    def test_double_support_preserves_only_a_descriptive_tag(self):
        self.availability()
        self.field("benefit")["evidence_ids"] = ["notice", "promise"]
        report = self.actor.review_fields(**self.args())
        self.assertEqual(report["state"], "partial_diagnostic")
        self.assertEqual(report["eligible"].get("intended_audience"), "commuters")
        self.assertEqual(len(report["evidence"]["intended_audience"]["ids"]), 2)
        self.assertEqual(report["corroborated_fields"], ["intended_audience"])
        self.assertNotIn("offer_type", report["eligible"])
        self.assertNotIn("benefit", report["eligible"])
        self.assertFalse(report["commercial_approval"])

    def test_shared_proof_requires_a_second_literal_source_and_no_terms(self):
        self.availability()
        base = deepcopy(self.wire)
        for problem in (
            "shared_only",
            "all_shared",
            "wrong_copy",
            "bad_region",
            "amount",
            "condition",
            "cut_off",
            "unreported",
            "price",
            "monetary_words",
            "different_offer",
            "ambiguous_money",
            "duplicate_passage",
            "ambiguous_condition",
            "missing_notes",
        ):
            with self.subTest(problem=problem):
                self.wire = deepcopy(base)
                ctx = self.wire["offer_context"]
                if problem == "shared_only":
                    self.field("intended_audience")["evidence_ids"] = ["notice"]
                if problem == "all_shared":
                    self.field("offer_type")["evidence_ids"].append("promise")
                if problem == "wrong_copy":
                    self.anchor("promise")["note"] = "Invented commute."
                if problem == "bad_region":
                    self.anchor("notice")["box"] = [0, 0, 3.5, 1]
                if problem == "amount":
                    ctx["amounts"] = [
                        dict(role="minimum", evidence_id="notice", quote="USD 30")
                    ]
                if problem == "condition":
                    ctx["condition"] = "Minimum purchase"
                if problem == "cut_off":
                    ctx["ending"] = "cut_off"
                if problem == "unreported":
                    ctx.pop("amounts")
                if problem == "price":
                    self.field("offer_type")["value"] = "price_reduction"
                if problem == "monetary_words":
                    ctx["full_sentence"] = self.anchor("notice")["note"] = (
                        "Now available for USD 50."
                    )
                if problem == "ambiguous_money":
                    ctx["full_sentence"] = self.anchor("notice")["note"] = (
                        "Now available for 50 usd."
                    )
                if problem == "ambiguous_condition":
                    ctx["full_sentence"] = self.anchor("notice")["note"] = (
                        "Applies on orders over kr"
                    )
                if problem == "duplicate_passage":
                    ctx["full_sentence"] = self.anchor("notice")["note"] = self.unit[
                        "copy"
                    ]["primary"]
                if problem == "missing_notes":
                    ctx.pop("not_terms")
                if problem == "different_offer":
                    ctx["full_sentence"] = "Different availability."
                result = self.actor.review_fields(**self.args())
                self.assertNotIn("intended_audience", result["eligible"])
                self.assertNotIn("offer_type", result["eligible"])

    def test_batch_opt_in_produces_field_report_without_retry(self):
        def batch(**kw):
            return tag_batch(
                self.brand,
                self.tax,
                self.batch,
                self.files,
                self.model,
                self.temp / "out",
                **kw,
            )

        self.anchor("promise")["note"] = "z" * 228
        with (
            patch.object(gemini, "_post", return_value=self.answer()) as send,
            patch.dict(os.environ, {"GEMINI_API_KEY": "fiction"}),
        ):
            code = batch(review_fields=True)["confirmation"]
            self.assertNotEqual(code, batch()["confirmation"])
            result = batch(review_fields=True, allow_upload=True, confirm=code)
            self.assertEqual(send.call_count, 1)
            self.assertFalse(result["valid"])
            self.assertEqual(result["status"], "stopped")
            self.assertIsNone(read(self.temp / "out/batch.json")["units"][0]["vision"])
            partial = read(self.temp / "out/field-review.json")
            self.assertEqual(partial["eligible"]["asset_type"], "photo")
            self.assertFalse(partial["whole_record_valid"])
            self.assertEqual(
                result["field_review"]["sha256"],
                sha256((self.temp / "out/field-review.json").read_bytes()).hexdigest(),
            )
            self.assertNotIn("z" * 228, json.dumps(result))
            self.assertNotIn("z" * 228, json.dumps(partial))
