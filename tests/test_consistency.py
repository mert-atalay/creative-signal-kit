from unittest import TestCase
from src.creative_signal.contracts import read, ROOT
from src.creative_signal.consistency import compare_trials


class ConsistencyTests(TestCase):
    def setUp(self):
        self.brand = read(ROOT / "config/brand.example.json")
        self.tax = read(ROOT / "config/taxonomy.json")
        self.trials = [read(ROOT / "examples/driftloom.json") for _ in range(3)]
        for j, b in enumerate(self.trials):
            b["units"][0]["vision"]["observed_at"] = f"2026-04-03T10:00:0{j}Z"

    def run_check(self):
        return compare_trials(self.brand, self.tax, self.trials, "control")

    def test_unstable(self):
        self.trials[-1]["units"][0]["vision"]["axes"]["angle"]["value"] = "discovery"
        out = self.run_check()["fields"]
        self.assertEqual(out["angle"]["same"], 0)
        self.assertEqual(out["need"]["same_and_clear"], 1)
        self.assertEqual(out["camera"]["same_and_clear"], 0)

    def test_ignore_replay(self):
        self.trials[1] = self.trials[0]
        with self.assertRaises(ValueError):
            self.run_check()

    def test_ignore_mixed_recipe(self):
        self.trials[1]["units"][0]["vision"]["model_ref"] = "other"
        with self.assertRaises(ValueError):
            self.run_check()
