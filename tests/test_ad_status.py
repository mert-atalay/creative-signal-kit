"""How an ad and a group are doing, and what moved. Every number is made up."""

from copy import deepcopy
from datetime import date, timedelta
from unittest import TestCase

from src.creative_signal import ad_status as status
from src.creative_signal.ad_days import holes, loaded, periods
from src.creative_signal.ad_groups import axes, sums, total
from src.creative_signal.ad_patterns import judge
from test_ad_groups import BRAND, GUIDE, ad, day


NEW = "ad-011"  # An ad next to the ten of Rule, so all ten are its others.


def line(spend, results, **more):
    """What one ad did, on one day."""
    return total([sums([day(spend, leads=results, **more)])])


def moved(ads, rule):
    return status.moved(ads, rule, periods(loaded(ads), missing=holes(ads)))


class Rule(TestCase):
    """Ten ads, 1,000 in spend and 50 results each: one result costs 20."""

    def setUp(self):
        self.ads = [ad(n, [day("1000.00", leads=50)]) for n in range(1, 11)]
        self.rule = status.rule(self.ads, {})

    def of(self, spend, results, rule=None, **more):
        """The answer for one more ad next to these ten."""
        return status.of(line(spend, results, **more), rule or self.rule, NEW)

    def test_enough_is_five_times_what_a_result_costs(self):
        self.assertEqual(self.rule["average"], "20.00")
        self.assertEqual((self.rule["minimum"], self.rule["own"]), ("100", False))

    def test_a_result_of_less_than_a_cent_is_not_rounded_away(self):
        ads = [ad(1, [day("10.00", leads=2500)]), ad(2, [day("10.00", leads=2400)])]
        rule = status.rule(ads, {"minimum": "5"})
        self.assertEqual(self.of("10.00", 2500, rule)["key"], "usual")
        self.assertEqual(self.of("10.00", 4000, rule)["key"], "good")
        self.assertEqual(self.of("14.00", 2500, rule)["key"], "costly")
        self.assertEqual(moved(ads, rule)["lists"], [])

    def test_a_person_can_set_it(self):
        rule = status.rule(self.ads, {"minimum": "250"})
        self.assertEqual((rule["minimum"], rule["own"]), ("250", True))

    def test_a_person_can_say_what_a_good_cost_is(self):
        rule = status.rule(self.ads, {"goal": "30"})
        self.assertEqual((rule["goal"], rule["average"]), ("30", "20.00"))
        for spend, results, key, name in (
            ("3000.00", 100, "good", "Works well"),
            ("3001.00", 100, "usual", "Near your goal"),
            ("3599.00", 100, "usual", "Near your goal"),
            ("3600.00", 100, "costly", "Costs more"),
            ("99.00", 9, "early", "Too early to say"),
            # The same costs with a tenth of the results can still be luck.
            ("300.00", 10, "open", "Not clear yet"),
            ("300.10", 10, "open", "Not clear yet"),
            ("359.90", 10, "open", "Not clear yet"),
            ("360.00", 10, "open", "Not clear yet"),
        ):
            with self.subTest(spend=spend):
                found = self.of(spend, results, rule)
                self.assertEqual((found["key"], found["name"]), (key, name))
        self.assertIn(
            "Your goal is USD 30.00",
            self.of("3000.00", 100, dict(rule, currency="USD"))["why"],
        )
        self.assertIn("goal of 30.00", status.explain(rule))
        self.assertIsNone(self.rule["goal"])
        self.assertNotIn("goal", status.explain(self.rule))

    def test_the_five_answers(self):
        for spend, results, key in (
            ("1600.00", 100, "good"),  # 16 is 20% less than 20.
            ("1601.00", 100, "usual"),
            ("2000.00", 100, "usual"),
            ("2399.00", 100, "usual"),
            ("2400.00", 100, "costly"),
            ("100.00", 0, "costly"),  # Enough spend, and nothing came of it.
            ("99.00", 9, "early"),
            # The same costs with a tenth of the results can still be luck.
            ("160.00", 10, "open"),
            ("161.00", 10, "open"),
            ("100.00", 5, "open"),
            ("239.00", 10, "open"),
            ("240.00", 10, "open"),
        ):
            with self.subTest(spend=spend, results=results):
                found = self.of(spend, results)
                self.assertEqual(found["key"], key)
                self.assertTrue(found["why"].endswith("."))

    def test_a_missing_number_never_becomes_a_verdict(self):
        found = self.of("500.00", None, unknown=True)
        self.assertEqual(found["key"], "early")
        self.assertIn("no number", found["why"])

    def test_spend_on_days_without_a_number_is_no_cost(self):
        """Someone chose a result later, so the first days have none."""
        days = [day("1000.00")] * 7 + [day("1000.00", leads=50)] * 8
        ads = [ad(1, days), ad(2, days)]
        rule = status.rule(ads, {})
        found = status.of(total([sums(days)]), rule, "ad-001")
        self.assertEqual((rule["average"], found["key"]), ("20.00", "usual"))
        self.assertEqual(moved(ads, rule)["lists"], [])

    def test_a_week_with_results_is_too_few_of_many_days(self):
        own = status.rule(self.ads, {"minimum": "50"})
        for some, want in ((1, "early"), (7, "early"), (8, "good")):
            with self.subTest(days=some):
                days = [day("100.00")] * 9 + [day("100.00", leads=20)] * some
                row = total([sums(days)])
                self.assertEqual(status.of(row, self.rule, NEW)["key"], want)
                self.assertEqual(status.of(row, own, NEW)["key"], "good")
        why = status.of(row | dict(longest=7), self.rule, NEW)["why"]
        self.assertIn("days have a number", why)
        # An ad that only ran a few days has no other days.
        self.assertEqual(self.of("900.00", 90)["key"], "good")

    def test_a_group_is_not_longer_than_its_longest_ad(self):
        """Nine ads with a week of results each don't add up to nine weeks."""
        for some, want, judged in ((1, "early", 0), (7, "early", 0), (8, "good", 9)):
            with self.subTest(days=some):
                days = [day("100.00")] * 9 + [day("100.00", leads=20)] * some
                nine = [ad(n, days) for n in range(11, 20)]
                ads = [*self.ads, *nine]
                parts = [(one["ad"], one["versions"][0]["sums"]) for one in nine]
                found = judge(ads, status.rule(ads, {}))(parts)
                self.assertEqual((found["key"], found["judged"]), (want, judged))
                own = judge(ads, status.rule(ads, {"minimum": "50"}))(parts)
                self.assertEqual((own["key"], own["judged"]), ("good", 9))

    def test_results_that_cost_nothing_get_no_status(self):
        self.assertIsNone(status.rule([ad(1, [day("0.00", leads=3)])], {}))

    def test_loose_ends_get_no_status(self):
        labels = ("orientation", ("unclear", "x"), ("check", "x"))
        ads = [
            ad(n, [day("500.00", leads=5)], labels=dict(messaging_theme=label))
            for n, label in enumerate(labels, 1)
        ]
        ads.append(ad(4, [day("500.00", leads=5)]))
        say = judge(ads, status.rule(ads, {}))
        (page,) = (
            page
            for page in axes(ads, BRAND, GUIDE, judge=say)
            if page["key"] == "messaging_theme"
        )
        found = {row["value"]: bool(row["status"]) for row in page["groups"]}
        loose = {"@unclear": False, "@check": False, "@none": False}
        self.assertEqual(found, dict(orientation=True) | loose)

    def test_there_is_no_status_without_a_result_that_counts(self):
        ads = [ad(1, [day("100.00")])]
        self.assertIsNone(status.rule(ads, {}))
        self.assertIsNone(status.of(line("500.00", 5), None, NEW))
        none = [ad(1, [day("100.00", leads=0)])]
        self.assertIsNone(status.rule(none, {}))

    def test_a_week_is_too_short_unless_the_person_said_what_is_enough(self):
        quick = status.rule(self.ads, {}, quick=7)
        self.assertEqual(self.of("900.00", 90, quick)["key"], "early")
        own = status.rule(self.ads, {"minimum": "50"}, quick=7)
        self.assertEqual(self.of("900.00", 90, own)["key"], "good")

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
        found = moved(ads, None)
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
        self.assertEqual(moved(ads, None)["lists"], [])

    def test_thirteen_days_are_too_few_to_compare(self):
        days = dict(list(self.daily(10, 20).items())[1:])
        found = moved([ad(1, [], daily=days)], None)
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
        lists = {r["key"]: r["ads"] for r in moved(ads, rule)["lists"]}
        self.assertNotIn("cheap", lists)  # Five results can still be luck.
        self.assertEqual([a["ad"] for a in lists["dear"]], ["ad-001", "ad-006"])
        ads[1] = ad(2, [day("60.00", leads=10)])
        lists = {r["key"]: r["ads"] for r in moved(ads, status.rule(ads, {}))["lists"]}
        self.assertEqual([a["ad"] for a in lists["cheap"]], ["ad-002"])

    def test_with_a_goal_the_goal_says_what_is_cheap(self):
        """Else an ad looks good in one list and costs too much in another answer."""
        ads = [
            ad(1, [day("400.00", leads=20)]),
            ad(2, [day("300.00", leads=30)]),
            ad(3, [day("37.50", leads=5)]),
        ]
        rule = status.rule(ads, {"goal": "5"})
        lists = {
            r["key"]: [a["ad"] for a in r["ads"]] for r in moved(ads, rule)["lists"]
        }
        self.assertEqual(lists, dict(dear=["ad-001", "ad-002"]))
        rule = status.rule(ads, {"goal": "7.50"})
        lists = {r["key"]: r for r in moved(ads, rule)["lists"]}
        self.assertNotIn("cheap", lists)
        # Keep the exact goal boundary while supplying enough results.
        ads = [
            ad(1, [day("4000.00", leads=200)]),
            ad(2, [day("3000.00", leads=300)]),
            ad(3, [day("375.00", leads=50)]),
        ]
        rule = status.rule(ads, {"goal": "7.50"})
        lists = {r["key"]: r for r in moved(ads, rule)["lists"]}
        self.assertEqual([a["ad"] for a in lists["cheap"]["ads"]], ["ad-003"])
        self.assertIn("your goal", lists["cheap"]["about"])

    def test_only_counted_spend_makes_an_ad_dear(self):
        ads = [
            ad(1, [day("300.00", leads=None), day("1.00", leads=0)]),
            ad(2, [day("100.00", leads=10)]),
        ]
        self.assertEqual(moved(ads, status.rule(ads, {}))["lists"], [])

    def test_a_result_for_nothing_is_cheap_too(self):
        free = [day("0.00", leads=4), *[day("0.00", leads=0)] * 7]
        ads = [
            ad(1, [day("40.00", leads=None), *free]),
            ad(2, [day("200.00", leads=10)]),
            ad(3, [day("200.00", leads=10)]),
        ]
        self.assertEqual(moved(ads, status.rule(ads, {}))["lists"], [])
        ads[0]["daily"]["2026-10-02"]["leads"] = 5
        (row,) = moved(ads, status.rule(ads, {}))["lists"]
        self.assertEqual((row["key"], row["ads"]), ("cheap", [dict(ad="ad-001")]))

    def test_a_cost_that_changed(self):
        """Spend can stay as it is while a result gets dearer."""

        def ran(old, new):
            weeks = zip((1, 8), (old, new))
            return {
                f"2026-10-{first + k:02d}": day("10.00", leads=leads if k < 1 else 0)
                for first, leads in weeks
                for k in range(7)
            }

        ads = [
            ad(1, [], daily=ran(12, 10)),  # Exactly a fifth more.
            ad(2, [], daily=ran(8, 10)),  # Exactly a fifth less.
            ad(3, [], daily=ran(11, 10)),
            ad(4, [], daily=ran(10, 2)),  # Too few results to say anything.
        ]
        self.assertEqual(moved(ads, None)["lists"], [])
        ads[0] = ad(1, [], daily=ran(1200, 1000))
        ads[1] = ad(2, [], daily=ran(800, 1000))
        (row,) = moved(ads, None)["lists"]
        self.assertEqual(row["key"], "cost")
        self.assertEqual([a["ad"] for a in row["ads"]], ["ad-001", "ad-002"])
        self.assertIn("luck", row["about"])

    def test_a_quick_look_names_no_ad(self):
        ads = [ad(1, [day("400.00", leads=5)]), ad(2, [day("30.00", leads=5)])]
        rule = status.rule(ads, {}, quick=1)
        self.assertEqual(moved(ads, rule)["lists"], [])


class Started(TestCase):
    """New ads per week: how many got enough spend, and how many a good cost."""

    def setUp(self):
        def ran(first, count, spend, leads):
            start = date(2026, 10, 1)
            return {
                (start + timedelta(first + k)).isoformat(): day(spend, leads=leads)
                for k in range(count)
            }

        self.ads = [
            ad(1, [], daily=ran(0, 28, "20.00", 1)),  # It ran before.
            ad(2, [], daily=ran(16, 12, "10.00", 1)),  # Enough spend, a good cost.
            ad(3, [], daily=ran(16, 12, "40.00", 1)),  # Enough spend, too dear.
            ad(4, [], daily=ran(25, 3, "5.00", 1)),  # Not enough spend yet.
            ad(5, [], daily=ran(26, 2, "90.00", 0)),  # Enough spend, no result.
        ]
        self.rule = status.rule(self.ads, {})

    def far(self, first, last):
        found = status.started(self.ads, self.rule, [first, last])
        keys = "ads", "enough", "good"
        return found, [[len(row[key]) for key in keys] for row in found["weeks"]]

    def test_each_week_counts_the_ads_that_started_in_it(self):
        self.assertEqual((self.rule["average"], self.rule["minimum"]), ("24.64", "123"))
        found, weeks = self.far("2026-10-01", "2026-10-28")
        self.assertEqual(weeks, [[0, 0, 0], [0, 0, 0], [2, 1, 0], [2, 1, 0]])
        self.assertEqual(found["unsure"], ["ad-001"])
        self.assertEqual(
            [(row["ad"], row["began"]) for row in found["ads"]],
            [
                ("ad-005", "2026-10-27"),
                ("ad-004", "2026-10-26"),
                ("ad-003", "2026-10-17"),
                ("ad-002", "2026-10-17"),
            ],
        )
        self.rule = status.rule(self.ads, {"minimum": "100"})
        found, weeks = self.far("2026-10-01", "2026-10-28")
        self.assertEqual(weeks[2:], [[2, 2, 1], [2, 1, 0]])
        self.assertEqual(
            [row["good"] for row in found["ads"]], [False, False, False, True]
        )

    def test_only_ads_that_started_in_the_chosen_days_count(self):
        found, weeks = self.far("2026-10-20", "2026-10-28")
        self.assertEqual(weeks, [[0, 0, 0], [2, 1, 0]])
        self.assertEqual(found["weeks"][0]["days"], 2)
        self.assertEqual(found["unsure"], ["ad-001"])

    def test_an_ad_that_never_ran_is_not_unsure(self):
        never = ad(6, [], daily={"2026-10-02": day("0.00", 0, 0)})
        found = status.started([never], None, ["2026-10-01", "2026-10-28"])
        self.assertEqual((found["ads"], found["unsure"]), ([], []))

    def test_the_average_itself_is_a_good_cost(self):
        ads = [ad(n, [], daily=deepcopy(self.ads[1]["daily"])) for n in (1, 2)]
        for leads in (1, 3, 7):  # 10.00, 3.33 and 1.43 each.
            for value in [row for one in ads for row in one["daily"].values()]:
                value["leads"] = leads
            rule = status.rule(ads, {})
            found = status.started(ads, rule, ["2026-10-01", "2026-10-28"])
            self.assertEqual(found["weeks"][2]["good"], ["ad-001", "ad-002"])

    def test_without_a_result_nothing_is_judged(self):
        found = status.started(self.ads, None, ["2026-10-01", "2026-10-28"])
        self.assertEqual([row["enough"] for row in found["weeks"]], [[]] * 4)
        self.assertEqual(
            status.started([], None, None),
            dict(weeks=[], months=[], ads=[], unsure=[]),
        )

    def test_months_follow_the_calendar(self):
        found = status.started(self.ads, self.rule, ["2026-09-28", "2026-12-02"])
        self.assertEqual(
            [(row["first"], row["last"], row["days"]) for row in found["months"]],
            [
                ("2026-09-28", "2026-09-30", 3),
                ("2026-10-01", "2026-10-31", 31),
                ("2026-11-01", "2026-11-30", 30),
                ("2026-12-01", "2026-12-02", 2),
            ],
        )
        self.assertEqual([len(row["ads"]) for row in found["months"]], [0, 4, 0, 0])
        self.assertEqual([len(row["enough"]) for row in found["months"]], [0, 2, 0, 0])


class Counted(TestCase):
    """Only the days with a number of results can say if an ad works."""

    def state(self, days, settings=None):
        ads = [ad(1, days), ad(2, [day("1000.00", leads=100)])]
        rule = status.rule(ads, {"minimum": "50"} | (settings or {}))
        return status.of(total([sums(ads[0]["daily"].values())]), rule, "ad-001")

    def test_spend_without_a_number_of_results_proves_nothing(self):
        old = [day("50.00", leads=None)] * 4
        for late in (day("1.00", leads=0), day("1.00", leads=3)):
            found = self.state([*old, late])
            self.assertEqual(found["key"], "early")
            self.assertIn("Only 1.00 of its spend", found["why"])
        self.assertEqual(self.state([*old, day("50.00", leads=0)])["key"], "costly")

    def test_a_cost_of_less_than_a_cent_is_not_nothing(self):
        found = self.state([day("50.00", leads=10_000)])
        self.assertIn("A result cost 0.005.", found["why"])
        self.assertEqual(status.money("0", {"currency": "USD"}), "USD 0.00")
        self.assertEqual(status.money("0.0099", {"currency": "USD"}), "USD 0.0099")
        self.assertEqual(status.money("0.01", {"currency": "USD"}), "USD 0.01")

    def test_one_day_is_too_short(self):
        rule = status.rule([ad(1, [day(leads=1)])], {}, quick=1)
        self.assertIn("One day is too short", status.explain(rule))


class Whose(TestCase):
    """A person has to know which ads make up the average."""

    def why(self, ads, **more):
        rule = status.rule(ads, {"minimum": "5"}, **more)
        return status.of(total([sums(ads[0]["daily"].values())]), rule, ads[0]["ad"])

    def test_the_average_of_some_ads_is_not_your_average(self):
        ads = [ad(1, [day("20.00", leads=1)]), ad(2, [day("10.00", leads=2)])]
        self.assertIn("A result in your other ads cost 5.00.", self.why(ads)["why"])
        self.assertIn(
            "A result in the other ads you see cost 5.00.",
            self.why(ads, some=True)["why"],
        )

    def test_one_ad_alone_is_not_about_average(self):
        ads = [ad(1, [day("20.00", leads=1)]), ad(2, [day("10.00", leads=None)])]
        found = self.why(ads)
        self.assertEqual(found["key"], "early")
        self.assertIn("no other ad with results", found["why"])
        rule = status.rule(ads, {"minimum": "5", "goal": "25"})
        row = total([sums(ads[0]["daily"].values())])
        self.assertEqual(status.of(row, rule, "ad-001")["key"], "open")
        ads[0] = ad(1, [day("1000.00", leads=50)])
        self.assertEqual(self.why_with_goal(ads)["key"], "good")

    def why_with_goal(self, ads):
        rule = status.rule(ads, {"minimum": "5", "goal": "25"})
        return status.of(total([sums(ads[0]["daily"].values())]), rule, ads[0]["ad"])


class Detail(TestCase):
    """One group: what its ads were made of, and what started in it."""

    def detail(self, value="orientation", minimum="10", times=1):
        """`times` is how often each of these five ads is there, as an ad of its own."""
        span = ["2026-10-01", "2026-10-28"]
        look = lambda theme, hook: {"messaging_theme": theme, "hook_tactic": hook}
        ads = []
        for n in range(0, 5 * times, 5):
            late = {"2026-10-09": day("20.00", leads=9)}
            of = lambda spend, leads: [day(spend, leads=leads)]
            ads += [
                ad(n + 1, of("40.00", 10), labels=look("orientation", "question")),
                ad(n + 2, of("90.00", 5), labels=look("orientation", "contrast")),
                ad(n + 3, of("9.00", 1), labels=look("orientation", ("check", "x"))),
                ad(n + 4, of("61.00", 5), labels=look("material", "question")),
                ad(n + 5, [], daily=late, labels=look("orientation", "question")),
            ]
        rule = status.rule(ads, {"minimum": minimum})
        self.assertEqual(rule["average"], "7.33")
        rows = (ads, "messaging_theme", value, rule, span, BRAND, GUIDE)
        return status.detail(*rows)

    def parts(self, **more):
        rows = self.detail(**more)["pairs"]["hook_tactic"]
        return [(r["value"], r["spend"], r["each"], r["status"]["key"]) for r in rows]

    def test_each_part_has_its_own_cost_and_pattern(self):
        self.assertEqual(list(self.detail()["pairs"]), ["hook_tactic"])
        # The question outside of this theme doesn't count here.
        self.assertEqual(
            self.parts(times=5),
            [
                ("contrast", "450.00", "18.00", "costly"),
                ("question", "300.00", "3.16", "good"),
            ],
        )
        # Four ads with a contrast are too few for a pattern.
        self.assertEqual(
            self.parts(times=4),
            [
                ("contrast", "360.00", "18.00", "early"),
                ("question", "240.00", "3.16", "good"),
            ],
        )

    def test_only_the_new_ads_of_this_group_count(self):
        (month,) = self.detail()["months"]
        self.assertEqual((month["ads"], month["good"]), (["ad-005"], ["ad-005"]))
        (month,) = self.detail("material")["months"]
        self.assertEqual(month["ads"], [])

    def test_too_little_spend_has_no_answer(self):
        """61 is what the ads without this theme spent, so those still count."""
        keys = [key for *_, key in self.parts(minimum="61", times=5)]
        self.assertEqual(keys, ["costly", "early"])
