"""How a group is doing, and what moved. Every number is made up."""

from datetime import date, timedelta
from unittest import TestCase

from src.creative_signal import ad_status as status
from src.creative_signal.ad_groups import sums, total
from test_ad_groups import ad, day


def group(spend, results, **more):
    return dict(total([sums([day(spend, leads=results, **more)])]), value="photo")


class Rule(TestCase):
    """Ten ads, 100 in spend and 5 results each: one result costs 20."""

    def setUp(self):
        self.ads = [ad(n, [day("100.00", leads=5)]) for n in range(1, 11)]
        self.rule = status.rule(self.ads, {})

    def test_enough_is_five_times_what_a_result_costs(self):
        self.assertEqual(self.rule["average"], "20.00")
        self.assertEqual((self.rule["minimum"], self.rule["own"]), ("100", False))

    def test_a_result_of_less_than_a_cent_is_not_rounded_away(self):
        ads = [ad(1, [day("10.00", leads=2500)]), ad(2, [day("10.00", leads=2400)])]
        rule = status.rule(ads, {"minimum": "5"})
        self.assertEqual(status.of(group("10.00", 2500), rule)["key"], "usual")
        self.assertEqual(status.of(group("10.00", 4000), rule)["key"], "good")
        self.assertEqual(status.of(group("14.00", 2500), rule)["key"], "costly")
        self.assertEqual(status.moved(ads, rule)["lists"], [])

    def test_a_person_can_set_it(self):
        rule = status.rule(self.ads, {"minimum": "250"})
        self.assertEqual((rule["minimum"], rule["own"]), ("250", True))

    def test_the_four_answers(self):
        for spend, results, key in (
            ("160.00", 10, "good"),  # 16 is 20% less than 20.
            ("161.00", 10, "usual"),
            ("100.00", 5, "usual"),
            ("239.00", 10, "usual"),
            ("240.00", 10, "costly"),
            ("100.00", 0, "costly"),  # Enough spend, and nothing came of it.
            ("99.00", 9, "early"),
        ):
            with self.subTest(spend=spend, results=results):
                found = status.of(group(spend, results), self.rule)
                self.assertEqual(found["key"], key)
                self.assertTrue(found["why"].endswith("."))

    def test_a_missing_number_never_becomes_a_verdict(self):
        found = status.of(group("500.00", None, unknown=True), self.rule)
        self.assertEqual(found["key"], "early")
        self.assertIn("no number", found["why"])

    def test_loose_ends_get_no_status(self):
        row = dict(group("500.00", 5), value="@unclear")
        self.assertIsNone(status.of(row, self.rule))

    def test_there_is_no_status_without_a_result_that_counts(self):
        ads = [ad(1, [day("100.00")])]
        self.assertIsNone(status.rule(ads, {}))
        self.assertIsNone(status.of(group("500.00", 5), None))
        none = [ad(1, [day("100.00", leads=0)])]
        self.assertIsNone(status.rule(none, {}))

    def test_a_week_is_too_short_unless_the_person_said_what_is_enough(self):
        quick = status.rule(self.ads, {}, quick=7)
        self.assertEqual(status.of(group("900.00", 90), quick)["key"], "early")
        own = status.rule(self.ads, {"minimum": "50"}, quick=7)
        self.assertEqual(status.of(group("900.00", 90), own)["key"], "good")

    def test_ads_with_a_missing_day_do_not_change_the_average(self):
        odd = ad(11, [day("900.00", leads=1), day("900.00", unknown=True)])
        self.assertEqual(status.rule([*self.ads, odd], {})["average"], "20.00")


class Moved(TestCase):
    def daily(self, *weeks, start=1):
        """One number of spend per day for each week, with 1 result per 10."""
        first, days = date(2026, 10, start), {}
        for n, spend in enumerate(weeks):
            for k in range(7):
                if spend is not None:
                    key = (first + timedelta(7 * n + k)).isoformat()
                    days[key] = day(f"{spend}.00", leads=spend // 10)
        return days

    def test_each_list_has_its_own_ads(self):
        ads = [
            ad(1, [], daily=self.daily(10, 20)),
            ad(2, [], daily=self.daily(20, 10)),
            ad(3, [], daily=self.daily(None, 10)),
            ad(4, [], daily=self.daily(10, 0), running=False),
            ad(5, [], daily=self.daily(10, 10)),
        ]
        found = status.moved(ads, None)
        lists = {row["key"]: [a["ad"] for a in row["ads"]] for row in found["lists"]}
        self.assertEqual(
            lists, dict(up=["ad-001"], down=["ad-002"], new=["ad-003"], off=["ad-004"])
        )
        self.assertEqual(found["now"], ["2026-10-08", "2026-10-14"])
        self.assertEqual(found["before"], ["2026-10-01", "2026-10-07"])
        up = found["lists"][0]["ads"][0]
        self.assertEqual(
            (up["before"]["spend"], up["now"]["spend"]), ("70.00", "140.00")
        )
        self.assertEqual(up["now"]["each"], "10.00")

    def test_an_ad_that_stopped_long_ago_is_no_news(self):
        ads = [
            ad(1, [], daily=self.daily(10, 0, 0), running=False),
            ad(2, [], daily=self.daily(10, 10, 10)),
        ]
        self.assertEqual(status.moved(ads, None)["lists"], [])

    def test_thirteen_days_are_too_few_to_compare(self):
        days = dict(list(self.daily(10, 20).items())[1:])
        found = status.moved([ad(1, [], daily=days)], None)
        self.assertEqual((found["now"], found["lists"]), (None, []))

    def test_cost_and_spend_that_do_not_fit_together(self):
        ads = [
            ad(1, [day("400.00", leads=10)]),  # 40 each, and most of the spend.
            ad(2, [day("30.00", leads=5)]),  # 6 each with very little spend.
            ad(3, [day("150.00", leads=10)]),
            ad(4, [day("150.00", leads=10)]),
            ad(5, [day("3.00", leads=1)]),  # One lucky result says nothing.
            ad(6, [day("200.00", leads=0)]),
        ]
        rule = status.rule(ads, {})
        lists = {r["key"]: r["ads"] for r in status.moved(ads, rule)["lists"]}
        self.assertEqual([a["ad"] for a in lists["cheap"]], ["ad-002"])
        self.assertEqual([a["ad"] for a in lists["dear"]], ["ad-001", "ad-006"])

    def test_a_quick_look_names_no_ad(self):
        ads = [ad(1, [day("400.00", leads=5)]), ad(2, [day("30.00", leads=5)])]
        rule = status.rule(ads, {}, quick=1)
        self.assertEqual(status.moved(ads, rule)["lists"], [])
