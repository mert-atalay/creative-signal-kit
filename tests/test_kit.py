"""Contract, scoping, provenance and decision tests using synthetic examples."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from jsonschema import Draft202012Validator
from PIL import Image
from src.creative_signal.contracts import ROOT, read, schemas
from src.creative_signal.review import review, fingerprint, validate


class FixtureTests(TestCase):
    def setUp(self):
        self.brand = read(ROOT / "config/brand.example.json")
        self.tax = read(ROOT / "config/taxonomy.json")
        self.data = read(ROOT / "examples/driftloom.json")
        self.live, self.test, self.other, self.cards, self.clip = self.data["units"]

    def run_review(self):
        return review(self.brand, self.tax, self.data)

    def first(self):
        return self.run_review()["results"][0]

    def bad(self):
        with self.assertRaises(ValueError):
            self.run_review()

    def test_snapshot_and_metadata(self):
        result = self.run_review()
        self.assertEqual(result, read(ROOT / "examples/review.json"))
        self.assertEqual(
            [u["grade"] for u in result["results"]], ["Ready", "Refine", "Hold"]
        )
        event = read(ROOT / "examples/feedback.json")
        self.assertIn(
            event["finding_id"],
            [
                i["finding_id"]
                for r in result["results"]
                if r["revision_id"] == event["revision_id"]
                for i in r["issues"]
            ],
        )

    def test_schemas(self):
        for k, s in schemas(self.brand, self.tax).items():
            Draft202012Validator.check_schema(s)
            self.assertEqual(s, read(ROOT / f"schemas/{k}.schema.json"))
            if k in ("usage", "feedback"):
                validate(read(ROOT / f"examples/{k}.json"), s)

    def test_workspace(self):
        self.data["workspace_id"] = "outside"
        self.bad()

    def test_incomplete_inventory(self):
        self.data["inventory"]["complete"] = False
        report = self.run_review()
        self.assertEqual(report["inventory"], "batch_only")
        self.assertFalse(any(r["grade"] == "Ready" for r in report["results"]))
        self.assertEqual(len(report["results"][0]["comparisons"]), 2)

    def test_stale_inventory(self):
        self.data["inventory"]["captured_at"] = "2025-01-01T00:00:00Z"
        self.assertEqual(self.run_review()["inventory"], "batch_only")

    def test_overlap_before_comparison(self):
        def found():
            return "remote" in {m["revision_id"] for m in self.first()["comparisons"]}

        self.assertFalse(found())
        self.data["overlaps"] = [
            dict(
                locations=["lakeside", "northport"],
                valid_from="2026-01-01",
                valid_to="2026-04-03",
                evidence_ref="verified",
            )
        ]
        self.assertTrue(found())
        self.assertEqual(self.first()["grade"], "Refine")
        self.data["overlaps"][0]["valid_to"] = "2026-04-02"
        self.assertFalse(found())

    def test_recent_window(self):
        self.live.update(status="recent", last_delivery="2026-03-05")
        self.assertEqual(self.first()["grade"], "Ready")
        self.live["last_delivery"] = "2026-03-04"
        self.assertEqual(self.first()["grade"], "Refine")

    def test_missing_input_and_intent_changes(self):
        self.live["vision"] = None
        self.assertEqual(self.first()["grade"], "Refine")
        self.live["completeness"] = "dynamic_pool"
        self.assertEqual(self.first()["grade"], "Refine")
        self.setUp()
        self.test["intent"]["objective"] = "conversion"
        self.assertEqual(self.first()["grade"], "Refine")

    def test_cross_version_vectors(self):
        self.cards["vectors"]["message"]["space"] = "next-model"
        c = next(
            x for x in self.first()["comparisons"] if x["revision_id"] == "sequence"
        )
        self.assertIsNone(c["scores"]["message"])
        self.assertEqual(c["relationship"], "incomplete")

    def test_unknown_not_silently_passing(self):
        self.test["checks"]["rights"] = "unknown"
        self.assertEqual(self.first()["grade"], "Refine")
        self.test["checks"]["rights"] = "restricted"
        self.assertEqual(self.first()["grade"], "Hold")

    def test_expired_evidence(self):
        self.brand["claims"]["pull"]["expires"] = "2026-01-02"
        self.assertEqual(self.first()["grade"], "Hold")

    def test_new_brand_needs(self):
        self.brand["needs"]["repairability"] = "Can the part be replaced?"
        self.test["intent"]["need"] = "repairability"
        self.assertEqual(self.first()["grade"], "Refine")
        self.test["intent"]["need"] = "invented"
        self.bad()

    def test_evidence_cannot_move_between_cards(self):
        self.cards["vision"]["segments"][0]["tags"]["subject"]["evidence_ids"] = [
            "part-2-0"
        ]
        self.bad()

    def test_unlocated_event(self):
        self.clip["vision"]["evidence"][3]["end_ms"] = 2300
        self.bad()

    def test_invalid_geometry(self):
        self.clip["parts"][0]["regions"][0]["box"] = [0.6, 0.4, 0.5, 0.7]
        self.bad()

    def test_untrusted_estimate_vs_layer(self):
        self.assertEqual(self.run_review()["results"][1]["grade"], "Refine")
        self.cards["parts"][1]["regions"][1]["source"] = "layer"
        self.assertEqual(self.run_review()["results"][1]["grade"], "Hold")

    def test_conflicting_digest(self):
        self.other["parts"][0]["sha256"] = self.test["parts"][0]["sha256"]
        self.bad()

    def test_bad_enum(self):
        self.test["vision"]["axes"]["need"]["value"] = "anything_new"
        self.bad()

    def test_real_image_math(self):
        with TemporaryDirectory() as d:
            p = Path(d) / "x.png"
            Image.new("RGB", (80, 100), "white").save(p)
            r = fingerprint(p)
            self.assertEqual(
                (r["width"], r["height"], r["dhash64"]), (80, 100, "0" * 16)
            )
            self.assertEqual(len(r["sha256"]), 64)

    def test_duplicate_json_fields(self):
        with TemporaryDirectory() as d:
            p = Path(d) / "invalid.json"
            p.write_text('{"field":1,"field":2}')
            with self.assertRaises(ValueError):
                read(p)

    def test_rejection_is_private(self):
        self.brand["needs"]["Private key not for printing"] = 99
        with self.assertRaises(ValueError) as err:
            self.run_review()
        self.assertNotIn("Private key", str(err.exception))
