"""Which days and ads someone looks at, and what changed. Every number is made up."""

from unittest import TestCase

from src.creative_signal import ad_days as days
from src.creative_signal import ad_status as status
from src.creative_signal.ad_groups import axes, sums, total
from test_ad_groups import BRAND, GUIDE, ad, day


def month(first, count, **values):
    return {f"2026-10-{first + k:02d}": day(**values) for k in range(count)}


def spent(ads):
    return total(sums(one["daily"].values()) for one in ads)["spend"]


class Within(TestCase):
    def test_only_the_chosen_days_count(self):
        ads = [ad(1, [], daily=month(1, 28, spend="1.00"))]
        found = days.within(ads, "2026-10-15", "2026-10-28")
        self.assertEqual(spent(found), "14.00")
        self.assertEqual(spent(ads), "28.00")  # What was loaded stays as it is.
        page = next(p for p in axes(found, BRAND, GUIDE) if p["key"] == "format")
        self.assertEqual(page["groups"][0]["spend"], "14.00")

    def test_an_ad_that_did_not_run_then_is_left_out(self):
        early = ad(1, [], daily=month(1, 5))
        still = ad(2, [], daily=month(1, 5) | month(20, 2, spend="0.00", impressions=0))
        empty = ad(
            3, [], daily=month(20, 1, spend=None)
        )  # A hidden number may be there.
        found = days.within([early, still, empty], "2026-10-15", "2026-10-28")
        self.assertEqual([one["ad"] for one in found], ["ad-003"])

    def test_a_version_counts_in_the_days_it_ran(self):
        one = ad(1, [], daily=month(1, 9, spend="1.00"))
        old = one["versions"][0]
        new = dict(
            old, name="ad-001-v2", n=2, on=[f"2026-10-0{k}" for k in range(6, 10)]
        )
        old["on"] = [f"2026-10-0{k}" for k in range(1, 5)]  # Nobody knows about day 5.
        one["versions"] = [old, new]
        names = lambda first, last: [
            (v["name"], v["days"], str(v["sums"]["spend"]))
            for found in days.within([one], f"2026-10-0{first}", f"2026-10-0{last}")
            for v in found["versions"]
        ]
        self.assertEqual(names(1, 4), [("ad-001", 4, "4.00")])
        self.assertEqual(names(7, 9), [("ad-001-v2", 3, "3.00")])
        self.assertEqual(len(names(4, 6)), 2)
        # The day of the change has results, but they belong to no version.
        self.assertEqual(names(5, 5), [("ad-001-v2", 0, "0")])

    def test_the_other_choices(self):
        ads = [
            ad(1, [day()], campaign="Autumn"),
            ad(2, [day()], campaign="Spring", running=False),
            ad(3, [day()], campaign="Autumn", running=False),
        ]
        ads[2]["versions"][0]["format"] = "video"
        names = lambda **choice: [one["ad"] for one in days.fitting(ads, **choice)]
        self.assertEqual(names(), ["ad-001", "ad-002", "ad-003"])
        self.assertEqual(names(campaign="Autumn"), ["ad-001", "ad-003"])
        self.assertEqual(names(kind="video"), ["ad-003"])
        self.assertEqual(names(running=False), ["ad-002", "ad-003"])
        self.assertEqual(names(campaign="Autumn", running=True), ["ad-001"])


class Periods(TestCase):
    SPAN = ["2026-10-01", "2026-10-28"]

    def test_two_periods_have_the_same_length(self):
        self.assertEqual(
            days.periods(self.SPAN, "2026-10-15", "2026-10-28"),
            [["2026-10-15", "2026-10-28"], ["2026-10-01", "2026-10-14"]],
        )
        self.assertEqual(
            days.periods(self.SPAN, "2026-10-10", "2026-10-10"),
            [["2026-10-10", "2026-10-10"], ["2026-10-09", "2026-10-09"]],
        )

    def test_without_a_choice_it_is_the_last_two_weeks(self):
        self.assertEqual(
            days.periods(self.SPAN),
            [["2026-10-22", "2026-10-28"], ["2026-10-15", "2026-10-21"]],
        )

    def test_days_that_are_not_loaded_are_never_compared(self):
        self.assertIsNone(days.periods(self.SPAN, "2026-10-14", "2026-10-28"))
        self.assertIsNone(days.periods(["2026-10-16", "2026-10-28"]))
        self.assertIsNone(days.periods(None))


class Holes(TestCase):
    """Days that nobody loaded look like days without spend. Never compare across them."""

    def test_three_days_without_any_ad_are_missing(self):
        ads = [
            ad(1, [], daily=month(1, 3) | month(10, 5)),
            ad(2, [], daily=month(4, 2) | month(9, 1, spend="0.00", impressions=0)),
        ]
        self.assertEqual(days.holes(ads), [["2026-10-06", "2026-10-08"]])
        self.assertEqual(days.holes([]), [])

    def test_a_weekend_off_is_no_hole(self):
        self.assertEqual(days.holes([ad(1, [], daily=month(1, 3) | month(6, 5))]), [])

    def test_periods_with_a_hole_are_not_compared(self):
        span, hole = ["2026-10-01", "2026-10-28"], [["2026-10-12", "2026-10-16"]]
        found = lambda *choice: days.periods(span, *choice, missing=hole)
        self.assertIsNone(found())  # Oct 15 to 28.
        self.assertIsNone(found("2026-10-10", "2026-10-13"))
        self.assertIsNotNone(found("2026-10-23", "2026-10-28"))
        self.assertIsNotNone(found("2026-10-06", "2026-10-10"))


class Began(TestCase):
    """An ad is only new if the kit can see that it didn't run before."""

    def test_the_first_day_with_spend_after_the_first_loaded_day(self):
        self.assertEqual(days.began(month(5, 3), "2026-10-01"), "2026-10-05")
        quiet = month(2, 3, spend="0.00", impressions=0) | month(5, 3)
        self.assertEqual(days.began(quiet, "2026-10-01"), "2026-10-05")

    def test_an_ad_that_spent_on_the_first_loaded_day_may_be_older(self):
        self.assertIsNone(days.began(month(1, 3), "2026-10-01"))
        self.assertIsNone(days.began(month(1, 3), "2026-10-01", "2026-09-30"))
        self.assertEqual(
            days.began(month(1, 3), "2026-10-01", "2026-10-01"), "2026-10-01"
        )

    def test_an_old_ad_that_someone_switched_on_again_is_not_new(self):
        late = month(20, 3)
        made = lambda day: days.began(late, "2026-10-01", day)
        self.assertEqual(made("2026-09-22"), "2026-10-20")  # 28 days before.
        self.assertIsNone(made("2026-09-21"))
        self.assertEqual(
            days.began(month(30, 1), "2026-10-01", "2026-10-01"), "2026-10-30"
        )

    def test_an_ad_that_never_ran_began_nowhere(self):
        self.assertIsNone(days.began({}, "2026-10-01"))
        none = month(5, 3, spend="0.00", impressions=0)
        self.assertIsNone(days.began(none, "2026-10-01", "2026-10-05"))


class Changes(TestCase):
    def test_without_a_status_no_ad_has_stopped(self):
        """The Status column is optional. Nobody knows then, so the kit doesn't say it."""
        ads = [
            ad(1, [], daily=month(1, 7, spend="9.00") | month(8, 7), running=None),
            ad(2, [], daily=month(1, 14), running=False),
        ]
        found = days.changes(ads, days.periods(days.loaded(ads)))
        self.assertNotEqual(found["ad-001"]["kind"], "off")
        self.assertEqual(found["ad-002"]["kind"], "off")
        self.assertEqual(days.fitting(ads, running=False), ads[1:])
        self.assertEqual(days.fitting(ads, running=True), [])

    def test_only_an_ad_that_surely_began_then_is_new(self):
        ads = [
            ad(1, [], daily=month(1, 14)),
            ad(2, [], daily=month(9, 6)),
            ad(3, [], daily=month(9, 6), since="2026-10-09"),
            ad(4, [], daily=month(9, 6), created="2026-06-01"),
        ]
        found = days.changes(ads, days.periods(days.loaded(ads)))
        self.assertEqual(found["ad-002"], {"kind": "new"})
        self.assertEqual(set(found), {"ad-001", "ad-002"})

    def test_an_ad_from_the_middle_of_the_days_before_is_not_compared(self):
        """It had three days there and seven now, so its spend goes up by itself."""
        ads = [ad(1, [], daily=month(1, 14)), ad(2, [], daily=month(5, 10))]
        two = days.periods(days.loaded(ads))
        self.assertEqual(ads[1]["began"], "2026-10-05")
        self.assertEqual(set(days.changes(ads, two)), {"ad-001"})
        lists = {row["key"]: row["ads"] for row in status.moved(ads, None, two)["lists"]}
        self.assertNotIn("up", lists)

    def test_an_ad_that_began_later_did_not_get_little_spend(self):
        """It spends as much on each day as the others. It only had fewer days."""
        rows = lambda first, count: {
            f"2026-10-{first + n:02d}": day(40, 1000, 20, 5 if first > 1 else 2)
            for n in range(count)
        }
        ads = [ad(1, [], daily=rows(1, 30)), ad(2, [], daily=rows(1, 30)), ad(3, [], daily=rows(21, 10))]
        rule = status.rule(ads, {})
        lists = {row["key"]: row["ads"] for row in status.moved(ads, rule, None)["lists"]}
        self.assertEqual(ads[2]["began"], "2026-10-21")
        self.assertNotIn("cheap", lists)
        # This one ran all the time and spent as much in all, so it did get little.
        ads[2] = ad(3, [], daily={k: day(14, 400, 20, 2) for k in rows(1, 30)})
        lists = {row["key"]: row["ads"] for row in status.moved(ads, rule, None)["lists"]}
        self.assertEqual([row["ad"] for row in lists["cheap"]], ["ad-003"])

    def kinds(self, *pairs):
        """Spend per day in the first and in the second week, for each ad."""
        ads = [
            ad(n, [], daily=month(1, 7, spend=old) | month(8, 7, spend=new))
            for n, (old, new) in enumerate(pairs, 1)
        ]
        found = days.changes(ads, days.periods(["2026-10-01", "2026-10-14"]))
        return [found[one["ad"]]["kind"] for one in ads]

    def test_exactly_a_fifth_more_or_less_counts(self):
        self.assertEqual(
            self.kinds(("10.00", "12.00"), ("10.00", "11.99")), ["up", "steady"]
        )
        self.assertEqual(
            self.kinds(("10.00", "8.00"), ("10.00", "8.01")), ["down", "steady"]
        )

    def test_the_lists_follow_the_chosen_days(self):
        ads = [
            ad(1, [], daily=month(1, 14, spend="10.00") | month(15, 14, spend="20.00")),
            ad(2, [], daily=month(16, 13, spend="10.00")),
        ]
        two = days.periods(days.loaded(ads), "2026-10-15", "2026-10-28")
        found = status.moved(ads, None, two)
        self.assertEqual(found["now"], ["2026-10-15", "2026-10-28"])
        lists = {row["key"]: row["ads"] for row in found["lists"]}
        self.assertEqual(lists["up"][0]["before"]["spend"], "140.00")
        self.assertEqual(lists["up"][0]["now"]["spend"], "280.00")
        self.assertEqual([row["ad"] for row in lists["new"]], ["ad-002"])
