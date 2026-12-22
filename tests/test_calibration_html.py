"""The private threshold report is read-only and preserves missing outcomes."""

import re
from base64 import b64encode
from copy import deepcopy
from hashlib import sha256
from unittest import TestCase

from examples.calibration.build import fixture
from src.creative_signal.calibration import calibrate
from src.creative_signal.calibration_html import render_calibration
from src.creative_signal.contracts import ROOT, read


class ThresholdPageTests(TestCase):
    def setUp(self):
        self.brand = read(ROOT / "config/brand.example.json")
        self.tax = read(ROOT / "config/taxonomy.json")
        self.batch, self.labels = fixture()

    def result(self):
        return calibrate(self.brand, self.tax, self.batch, self.labels)

    def test_frozen_example_has_no_scripts_or_network_dependencies(self):
        source = self.result()
        original = deepcopy(source)
        page = render_calibration(source)
        self.assertEqual(source, original)
        self.assertNotRegex(page, r"<(?:script|form|input|button|iframe)|href=|src=")
        css = re.search(r"<style>(.*?)</style>", page, re.S)[1]
        fingerprint = b64encode(sha256(css.encode()).digest()).decode()
        self.assertIn("default-src 'none'", page)
        self.assertIn(f"style-src 'sha256-{fingerprint}'", page)
        self.assertIn("Synthetic example", page)
        self.assertIn("Do not copy the cutoffs", page)
        self.assertEqual(page.count("<article>"), 4)
        self.assertEqual(page.count("<summary>Inspect pairs"), 4)

    def test_shows_pair_counts_threshold_directions_and_diagnostics(self):
        page = render_calibration(self.result())
        self.assertIn("≥ 0.75", page)
        self.assertIn("≤ 6 bits", page)
        self.assertIn("<b>50%</b><small>1 / 2</small>", page)
        self.assertIn("1 false alarm · 1 missed match", page)
        self.assertIn("test-c", page)
        self.assertIn("1 missing score", page)
        self.assertIn("Unlabelled pairs · 1", page)
        self.assertIn("Current rule on the same test", page)
        self.assertIn("Policy unchanged", page)

    def test_no_candidate_preserves_unseen_test_and_unknown_rates(self):
        for unit in self.batch["units"]:
            unit["vectors"]["visual"] = None
        self.labels["criteria"]["min_pairs_per_class"] = 500
        page = render_calibration(self.result())
        self.assertEqual(page.count("No development cutoff passed."), 4)
        self.assertIn("Unknown", page)
        self.assertIn("No cases", page)
        self.assertIn("Sealed", page)
        self.assertNotIn("test-c", page)
        self.assertNotIn("Current rule on the same test", page)

    def test_data_stays_text_and_private_outputs_are_marked(self):
        result = self.result()
        result["synthetic"] = False
        result["workspace_id"] = "<script>unsafe</script>"
        result["channels"]["visual"]["test"]["review_pairs"][0]["left"] = "<img src=x>"
        page = render_calibration(result)
        self.assertNotIn("<script>", page)
        self.assertNotIn("<img ", page)
        self.assertIn("&lt;img src=x&gt;", page)
        self.assertIn("&lt;script&gt;", page)
        self.assertIn("Private calibration", page)
