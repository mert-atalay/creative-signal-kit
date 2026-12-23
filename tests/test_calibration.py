"""Frozen synthetic fixtures exercise a held-out pair screen without a model."""

import json
from copy import deepcopy
from unittest import TestCase

from examples.calibration.build import fixture
from src.creative_signal.calibration import calibrate
from src.creative_signal.contracts import ROOT, read
from src.creative_signal.review import compare


class CalibrationTest(TestCase):
    def setUp(self):
        self.brand = read(ROOT / "config/brand.example.json")
        self.tax = read(ROOT / "config/taxonomy.json")
        self.batch, self.labels = fixture()
        self.units = self.batch["units"]

    def run_screen(self):
        return calibrate(self.brand, self.tax, self.batch, self.labels)

    def test_fixture_is_current_and_no_input_changed(self):
        folder = ROOT / "examples/calibration"
        original = (self.brand, self.tax, self.batch, self.labels)
        before = deepcopy(original)
        result = self.run_screen()
        self.assertEqual(original, before)
        self.assertEqual(self.batch, read(folder / "batch.json"))
        self.assertEqual(self.labels, read(folder / "labels.json"))
        self.assertEqual(result, json.loads(json.dumps(result, allow_nan=False)))
        self.assertTrue(result["synthetic"])
        self.assertFalse(result["network"] or result["policy_changed"])
        self.assertEqual(result["pair_counts"], {"development": 6, "test": 6})

    def test_error_ids_and_evidence_coverage(self):
        channels = self.run_screen()["channels"]
        visual = channels["visual"]
        self.assertEqual(visual["candidate"], 0.75)
        self.assertEqual(visual["status"], "abstain")
        test = visual["test"]
        self.assertEqual(test["precision"], 0.5)
        self.assertEqual(test["recall"], 0.5)
        self.assertEqual(test["false_positive_rate"], 0.25)
        self.assertEqual(test["cost"], 3)
        self.assertEqual(
            [(row["left"], row["reason"]) for row in test["review_pairs"]],
            [("test-c", "miss"), ("test-e", "false_alarm")],
        )
        self.assertEqual(channels["message"]["status"], "example_only")
        self.assertEqual(channels["hash_distance"]["candidate"], 6)
        self.assertEqual(channels["hash_distance"]["test"]["unlabelled"], 1)
        missing = channels["joint"]["test"]
        self.assertEqual(missing["positive"]["coverage"], 0.5)
        self.assertEqual(missing["recall"], 0.5)
        self.assertEqual(missing["false_negative"], 0)
        self.assertEqual(missing["review_pairs"][0]["reason"], "missing_score")
        self.assertIn("positive_coverage", missing["failed_checks"])

    def test_same_scoring_boundary_as_review(self):
        self.labels["grid"]["message"] = [0.8]
        self.labels["grid"]["hash_distance"] = [6]
        self.brand["policy"]["similarity_candidates"]["message"] = 0.8
        self.brand["policy"]["hash_distance"] = 6
        report = self.run_screen()["channels"]
        self.assertEqual(report["message"]["development"]["true_positive"], 2)
        self.assertEqual(report["hash_distance"]["development"]["true_positive"], 2)
        first = compare(self.units[0], self.units[1], self.brand["policy"])
        self.assertIn("message", first["threshold_hits"])
        # A value close enough to round to 0.80000 is still below the test boundary.
        self.units[1]["vectors"]["message"]["values"][-1] = 3.000001
        below = self.run_screen()["channels"]["message"]
        self.assertEqual(below["current_development"]["true_positive"], 1)
        self.assertIsNone(below["candidate"])
        self.assertNotIn("test", below)

    def test_held_out_answers_do_not_choose_the_threshold(self):
        before = self.run_screen()["channels"]
        for pair in self.labels["pairs"]:
            if pair["split"] == "test":
                pair["labels"]["message"] = False
        after = self.run_screen()["channels"]
        self.assertEqual(
            before["message"]["development_grid"], after["message"]["development_grid"]
        )
        self.assertEqual(before["message"]["candidate"], after["message"]["candidate"])
        self.assertEqual(after["message"]["status"], "abstain")
        self.assertIsNone(after["message"]["test"]["recall"])

    def test_support_and_unknown_values(self):
        for u in self.units:
            u["vectors"]["message"] = None
        self.labels["criteria"]["min_families_per_class"] = 4
        report = self.run_screen()["channels"]
        self.assertIsNone(report["message"]["current_development"]["precision"])
        self.assertIsNone(report["message"]["candidate"])
        self.assertEqual(report["visual"]["status"], "abstain")
        self.assertIn(
            "positive_families",
            report["visual"]["development_grid"][0]["failed_checks"],
        )

    def test_predeclared_error_cost_changes_development_choice(self):
        # 0.75 and 0.90 miss one positive. 0.55 flags one negative.
        self.units[1]["vectors"]["visual"]["values"] = [3, 0, 0, 4]
        self.labels["criteria"].update(
            min_precision=0, min_recall=0, max_false_positive_rate=1
        )
        self.assertEqual(self.run_screen()["channels"]["visual"]["candidate"], 0.55)
        self.labels["criteria"].update(false_alarm_cost=5)
        self.assertEqual(self.run_screen()["channels"]["visual"]["candidate"], 0.90)

    def test_cross_split_links_and_unlabelled_bridges(self):
        for key in ("concept_id", "execution_id", "copy", "parts"):
            with self.subTest(key=key):
                original = self.units[6][key]
                self.units[6][key] = self.units[0][key]
                with self.assertRaises(ValueError):
                    self.run_screen()
                self.units[6][key] = original
        link = deepcopy(self.units[0])
        link.update(revision_id="bridge", parent_revision_id="test-a")
        self.units.append(link)
        with self.assertRaisesRegex(ValueError, "crosses splits"):
            self.run_screen()

    def test_explicitly_linked_source_family_and_duplicate_pairs(self):
        families = self.labels["families"]
        families["test-a"] = families["development-a"]
        with self.assertRaisesRegex(ValueError, "crosses splits"):
            self.run_screen()
        families["test-a"] = "test-a"
        pair = self.labels["pairs"][0]
        self.labels["pairs"].append(dict(pair, left=pair["right"], right=pair["left"]))
        with self.assertRaisesRegex(ValueError, "Repeated or reversed"):
            self.run_screen()

    def test_mixed_recipes_and_incomplete_media_are_invalid(self):
        vector = self.units[-1]["vectors"]["message"]
        for field, new in (("space", "other"), ("values", [1, 2, 3])):
            original = vector[field]
            vector[field] = new
            with self.assertRaisesRegex(ValueError, "one vector space"):
                self.run_screen()
            vector[field] = original
        self.units[0]["completeness"] = "partial"
        with self.assertRaisesRegex(ValueError, "complete revisions"):
            self.run_screen()
        self.units[0]["completeness"] = "full"
        self.units[0]["parts"][0]["sha256"] = None
        with self.assertRaisesRegex(ValueError, "file identities"):
            self.run_screen()

    def test_market_and_inventory_rules_follow_review(self):
        self.units[-1]["location_id"] = "lakeside"
        with self.assertRaisesRegex(ValueError, "comparison scope"):
            self.run_screen()
        self.batch["overlaps"] = [
            dict(
                locations=["lakeside", "northport"],
                valid_from="2026-04-03",
                valid_to="2026-04-04",
                evidence_ref="local-scope",
            )
        ]
        self.run_screen()
        self.units[-1]["status"] = "active"
        with self.assertRaisesRegex(ValueError, "comparison scope"):
            self.run_screen()
        self.batch["inventory"] = dict(
            captured_at=self.batch["as_of"], complete=True, scope_verified=True
        )
        self.run_screen()

    def test_wrong_workspace_invalid_label_and_synthetic_guard(self):
        self.labels["synthetic"] = False
        self.assertTrue(self.run_screen()["synthetic"])
        self.labels["workspace_id"] = "other"
        with self.assertRaisesRegex(ValueError, "workspace"):
            self.run_screen()
        self.labels["workspace_id"] = "demo"
        self.labels["pairs"][0]["labels"]["joint"] = "unknown"
        with self.assertRaisesRegex(ValueError, "joint should be true, false or null"):
            self.run_screen()
