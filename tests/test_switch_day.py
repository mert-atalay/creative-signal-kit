"""An unknown predecessor cannot establish that a switch day was safe."""

from datetime import date
from unittest import TestCase

import ads_folder as made
import test_result_integrity as external


class SwitchDay(TestCase):
    setUp = external.ResultIntegrity.setUp
    call = external.ResultIntegrity.call
    assert_withheld = external.ResultIntegrity.assert_withheld

    def import_period(self, *, predecessor, delivered):
        folder = self.case.ads
        change = made.ad(
            3, Headline="Studio basics", **{"Version start date": "2026-10-15"}
        )
        previous = [made.ad(3)] if predecessor else []
        made.write(folder, [made.ad(1), made.ad(2), *previous, change])
        days = made.days(3, 10, start=date(2026, 10, 17))
        first = made.days(3, 1, start=date(2026, 10, 15))[0]
        if not delivered:
            first[2:] = ["0.00", 0, 0]
        rows = [[*first, 4 if delivered else 0], *[[*r, 4] for r in days]]
        made.table(
            folder / "results.csv",
            (*made.RESULTS, "Results (Website leads, 7-day click)"),
            rows,
        )
        self.case.confirm("--read-on", "2026-11-21")

    def test_earlier_switch_day_without_predecessor_is_unresolved(self):
        self.import_period(predecessor=False, delivered=True)
        self.assert_withheld(self.call())

    def test_earlier_switch_day_with_predecessor_is_also_unresolved(self):
        self.import_period(predecessor=True, delivered=True)
        self.assert_withheld(self.call("--ad", "ad-003-v2"))

    def test_demonstrated_zero_delivery_on_switch_day_does_not_block(self):
        self.import_period(predecessor=False, delivered=False)
        self.assertEqual(self.call()["outcome"], "worked")
