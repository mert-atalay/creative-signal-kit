"""Exercise the fictional two-ad fixture on both sides of account midnight."""

from unittest import TestCase
from unittest.mock import patch

import ads_folder as made
import test_many_ads as many
from src.creative_signal import ad_import
from src.creative_signal.contracts import read

BEFORE, AFTER = "2026-12-30", "2026-12-31"


class ImportBoundary(TestCase):
    def setUp(self):
        self.case = many.Command()
        self.addCleanup(self.case.doCleanups)
        self.case.setUp()
        made.write(self.case.ads, [made.ad(1), made.ad(2)], made.days(1) + made.days(2))

    def command(self, day, *options):
        with patch.object(ad_import, "_today", return_value=day):
            return self.case.run_kit("add-ads", self.case.ads, *options)

    def test_fixture_uses_one_account_day_for_one_confirmation_only(self):
        days = iter([BEFORE, AFTER])
        with patch.object(
            ad_import, "_today", side_effect=lambda zone: next(days, AFTER)
        ):
            self.assertTrue(self.case.confirm()["saved"])
            self.assertEqual(ad_import._today("UTC"), AFTER)
        settings = read(self.case.workspace / "ads/settings.json")
        self.assertEqual(set(settings["read"].values()), {BEFORE})

    def test_real_commands_require_a_new_preview_when_the_inferred_day_changes(self):
        code = self.command(BEFORE)["confirmation"]
        with self.assertRaisesRegex(ValueError, "Something changed"):
            self.command(AFTER, "--confirm", code)
        self.assertFalse((self.case.workspace / "ads").exists())
        self.assertNotEqual(code, self.command(AFTER)["confirmation"])

    def test_explicit_export_day_can_span_midnight(self):
        args = ("--read-on", BEFORE)
        code = self.command(BEFORE, *args)["confirmation"]
        self.assertTrue(self.command(AFTER, *args, "--confirm", code)["saved"])
        settings = read(self.case.workspace / "ads/settings.json")
        self.assertEqual(set(settings["read"].values()), {BEFORE})

    def test_explicit_export_day_does_not_allow_changed_results(self):
        args = ("--read-on", BEFORE)
        code = self.command(BEFORE, *args)["confirmation"]
        changed = made.days(1, spend="20.00") + made.days(2)
        made.table(self.case.ads / "results.csv", made.RESULTS, changed)
        with self.assertRaisesRegex(ValueError, "Something changed"):
            self.command(AFTER, *args, "--confirm", code)
        self.assertFalse((self.case.workspace / "ads").exists())
