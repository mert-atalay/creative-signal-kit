"""An ad that was paused for a day can still teach something. A lost day can't."""

from unittest import main

import test_frozen_briefs as frozen


class Paused(frozen.Account):
    def setUp(self):
        super().setUp()
        self.begin()

    def test_a_pause_that_another_ad_proves_still_gives_an_answer(self):
        # Ad 4 has a row on each day of the same export. So that export has the day.
        self.ran({3: [5, 5, 5, None, *[5] * 7], 4: [1] * 11})
        found = self.save()
        self.assertEqual((found["outcome"], found["clear"]), ("worked", True))
        self.assertEqual(found["observed"]["paused"], ["2026-10-20"])
        self.assertEqual(found["observed"]["days"], 8)
        self.assertEqual(found["observed"]["spend"], "84.00")
        self.assertTrue(self.learned()["brief-001"]["can_use"])

    def test_a_day_that_no_ad_has_stays_unknown(self):
        self.ran({3: [5, 5, 5, None, *[5] * 7]})
        found = self.see("brief-001", "ad-003-v1")
        self.assertEqual(found["outcome"], "cannot_compare")
        self.assertIn("2026-10-20", found["reason"])

    def test_a_day_from_another_export_proves_nothing(self):
        """Ad 3 was read earlier. That file says nothing about what ad 4 did."""
        self.ran({3: [1] * 6}, on="2026-10-28")
        self.ran({3: [None] * 6, 4: [5, 5, 5, None, *[5] * 7]})
        found = self.see("brief-001", "ad-004-v1")
        self.assertEqual(found["outcome"], "cannot_compare")

    def test_a_result_without_a_pause_looks_as_before(self):
        self.ran({3: 5})
        self.assertNotIn("paused", self.save()["observed"])


if __name__ == "__main__":
    main()
