"""Ready questions about the loaded ads, answered with the kit's own numbers. Fictional."""

import json
import re
import shutil
from decimal import Decimal
from unittest import TestCase

from src.creative_signal import ad_questions as questions
import test_many_ads as many
from test_ad_groups import BRAND, GUIDE, PHOTO, ad, day


def week(first, count=7, **values):
    return {f"2026-10-{first + k:02d}": day(**values) for k in range(count)}


def running(n, spend, results, **more):
    """An ad that ran for 14 days. Spend and results are for each day."""
    name = more.pop("name", f"Ad number {n}")
    return ad(n, [], daily=week(1, 14, spend=spend, leads=results), name=name, **more)


SETTINGS = dict(currency="USD", result=dict(name="Leads"))
ADS = [
    running(1, "20.00", 4, name="Pot 120000000000001"),  # 5.00 each
    running(2, "20.00", 1),  # 20.00 each
    running(3, "20.00", 1, running=False, campaign="Autumn"),
    running(4, "10.00", 1),  # 10.00 each
    running(5, "0.50", 0),
]


class Ask(TestCase):
    def ask(self, question, ads=ADS, settings=SETTINGS, **choice):
        found = questions.answer(question, ads, settings, BRAND, GUIDE, **choice)
        self.text = json.dumps(found, ensure_ascii=False)
        return found

    def names(self, rows):
        return [row["ad"] for row in rows]


class Money(Ask):
    def test_stop_names_running_ads_that_cost_more(self):
        found = self.ask("stop")
        self.assertEqual(self.names(found["ads"]), ["ad-002"])
        (row,) = found["ads"]
        self.assertEqual(row["name"], "Ad number 2")
        self.assertEqual(row["spend"], "USD 280.00")
        self.assertEqual(row["cost_per_result"], "USD 20.00")
        self.assertEqual(row["share_of_spend"], "28%")
        # Excluding ad 2 leaves USD 707 for 84 results. The rate shown rounds to 8.42.
        self.assertEqual(
            found["say"],
            "1 of 4 running ads clearly costs more."
            " It took USD 280.00, 28% of the spend. Look at Ad number 2 first."
            " It spent USD 162.17 more for its results than expected at USD 8.42"
            " per result in your other ads. 1 more ad is too early to judge."
            " The result isn’t clear yet for 1 running ad.",
        )
        self.assertIn("The kit never changes anything in Meta.", self.text)

    def test_stop_adds_up_what_several_ads_took(self):
        found = self.ask("stop", [*ADS, running(6, "20.00", 0)])
        self.assertEqual(self.names(found["ads"]), ["ad-006", "ad-002"])
        self.assertIn("They took USD 560.00, ", found["say"])

    def test_stop_starts_with_the_ad_that_wasted_most(self):
        """Not the one with the most spend. An ad without results cost all of it."""
        ads = [*ADS, running(6, "15.00", 0), running(7, "36.00", 2)]
        found = self.ask("stop", ads)
        self.assertEqual(self.names(found["ads"]), ["ad-006", "ad-007", "ad-002"])
        self.assertEqual(
            [row["above_others"] for row in found["ads"]],
            ["USD 210.00", "USD 162.00", "USD 102.38"],
        )
        self.assertIn("USD 11.83 per result in your other ads", found["say"])
        self.assertIn("Look at Ad number 6 first.", found["say"])
        self.assertIn("It brought no result.", found["say"])
        found = self.ask("stop", settings=SETTINGS | {"goal": "8"})
        self.assertEqual(found["ads"][0]["above_goal"], "USD 168.00")

    def test_nothing_to_stop(self):
        found = self.ask("stop", [ADS[3], running(6, "10.00", 1)])
        self.assertEqual(found["ads"], [])
        self.assertEqual(
            found["say"],
            "No running ad clearly costs more."
            " The result isn’t clear yet for 2 running ads.",
        )
        paused = [running(n, "10.00", 1, running=False) for n in (1, 2)]
        for question in ("stop", "more"):
            found = self.ask(question, paused)
            self.assertEqual(found["say"], "No ad is running now.")

    def test_one_running_ad_reads_well(self):
        one = [ADS[1], running(6, "10.00", 4, running=False)]
        said = self.ask("stop", one)["say"]
        self.assertTrue(
            said.startswith("Your only running ad clearly costs more"), said
        )
        self.assertEqual(
            self.ask("more", one)["say"], "No running ad clearly works well yet."
        )

    def test_files_without_a_status_name_no_ad_to_stop(self):
        """Nobody can stop an ad that may not run. Its cost so far stays visible."""
        ads = [dict(one, running=None) for one in ADS]
        found = self.ask("stop", ads)
        self.assertEqual(found["ads"], [])
        self.assertEqual(self.names(found["ask_if_running"]), ["ad-002", "ad-003"])
        self.assertIn("don’t say which ads are running", found["say"])
        self.assertIn("don’t say which ads are running", " ".join(found["notes"]))
        found = self.ask("more", ads)
        self.assertEqual((found["ads"], found["early_signs"]), ([], []))
        self.assertNotIn("running ad", found["say"])
        titles = [row["title"] for row in self.ask("changed", ads)["lists"]]
        self.assertNotIn("Stopped", titles)

    def test_a_filter_does_not_change_whose_average_it_is_in_silence(self):
        ads = [dict(one, campaign="Autumn") for one in ADS[:3]] + ADS[3:]
        found = self.ask("stop", ads, campaign="Autumn")
        self.assertIn("USD 8.00 per result in the other ads you see.", found["say"])
        self.assertIn("the other ads you see", found["ads"][0]["why"])
        self.assertEqual(found["ads"][0]["above_others"], "USD 168.00")
        self.assertNotIn("your average", self.text.lower())
        # One ad alone has nothing to stand next to.
        alone = [dict(ADS[1], campaign="Autumn"), *ADS[3:]]
        one = self.ask("stop", alone, campaign="Autumn")
        self.assertIn("no other ad with results", one["say"])
        self.assertEqual(one["ads"], [])

    def test_an_ad_with_another_goal_is_not_judged_the_same_way(self):
        ads = [dict(one, goal="conversion") for one in ADS]
        ads[1]["goal"] = "awareness"
        found = self.ask("stop", ads)
        self.assertEqual(found["ads"][0]["made_for"], "awareness")
        self.assertIn(
            "It’s made for awareness, and most of your spend is for conversion. So a"
            " high cost can be fine.",
            found["say"],
        )

    def test_early_signs_follow_the_goal(self):
        """Else one answer praises an ad that another one calls too expensive."""
        ads = [running(1, "20.00", 1), running(2, "20.00", 2), running(3, "7.50", 1)]
        settings = SETTINGS | {"goal": "5"}
        self.assertEqual(self.ask("more", ads, settings)["early_signs"], [])
        self.assertIn("ad-003", self.names(self.ask("stop", ads, settings)["ads"]))

    def test_spend_from_days_without_results_is_named(self):
        old = week(1, 7, spend="50.00", leads=None)
        ads = [
            ad(1, [], daily=old | week(8, 7, spend="0.00", leads=0), name="Mug"),
            running(2, "10.00", 1),
            running(3, "10.00", 2),
        ]
        found = self.ask("stop", ads)
        self.assertNotIn("ad-001", self.names(found["ads"]))
        self.assertEqual(found["all"]["spend_without_results"], "USD 350.00")
        self.assertIn("leaves it out", " ".join(found["rules"]))
        self.assertNotIn("spend_without_results", self.ask("stop")["all"])
        # Nothing spent is an amount too.
        said = self.ask("changed", ads[:1])["say"]
        self.assertIn("you spent USD 0.00, 100% less", said)

    def test_a_goal_takes_the_place_of_the_average(self):
        found = self.ask("stop", settings=SETTINGS | {"goal": "8"})
        self.assertEqual(self.names(found["ads"]), ["ad-002"])
        self.assertEqual(self.names(found["leaning"]), ["ad-004"])
        self.assertIn("than your goal of USD 8.00.", found["say"])
        # More evidence at the same cost moves the second ad into the clear list.
        ads = [*ADS[:3], running(4, "100", 10), ADS[4]]
        larger = self.ask("stop", ads, SETTINGS | {"goal": "8"})
        self.assertEqual(self.names(larger["ads"]), ["ad-004", "ad-002"])
        self.assertEqual(larger["ads"][0]["above_goal"], "USD 280.00")

    def test_more_names_what_works_well(self):
        cheap = running(6, "1.00", 1)
        found = self.ask("more", [*ADS, cheap])
        self.assertEqual(self.names(found["ads"]), ["ad-001"])
        self.assertEqual(self.names(found["early_signs"]), ["ad-006"])
        self.assertIn("1 of 5 running ads clearly works well.", found["say"])
        self.assertIn("1 ad with little spend has a low cost so far.", found["say"])
        # With enough spend, it's in the first list only.
        own = self.ask("more", [*ADS, cheap], SETTINGS | {"minimum": "5"})
        self.assertEqual(self.names(own["ads"]), ["ad-001", "ad-006"])
        self.assertEqual(own["early_signs"], [])
        self.assertIn("the cost can go up", self.text)

    def test_too_few_days_give_no_verdict(self):
        for question in ("stop", "more"):
            found = self.ask(question, days=5)
            self.assertEqual(found["ads"], [])
            self.assertIn("5 days are too short to say", found["say"])

    def test_without_a_result_nothing_is_cheap_or_dear(self):
        ads = [ad(1, [], daily=week(1, 14), name="Pot")]
        for question in ("stop", "more", "works"):
            found = self.ask(question, ads, {"currency": "USD"})
            self.assertIn("no result counts or none came", found["say"])


class ClearAnswers(Ask):
    def account(self, *totals):
        return [
            ad(
                n,
                [day(str(spend), leads=results)] + [day("0", leads=0)] * 9,
                name=f"Test {n}",
            )
            for n, (spend, results) in enumerate(totals, 1)
        ]

    def after_gap(self, results, running=True):
        old = week(1, 10, spend="10", leads=0)
        old["2026-10-01"].update(leads=None, unknown=True)
        now = week(11, 10, spend="20", leads=0)
        now["2026-10-11"]["leads"] = results
        grey = ad(1, [], daily=old | now, name="Grey", running=running)
        versions = []
        for n, days in enumerate((old, now), 1):
            versions.append(
                dict(
                    grey["versions"][0],
                    n=n,
                    name=f"ad-001-v{n}",
                    on=list(days),
                    days=len(days),
                    sums=questions.sums(days.values()),
                    maybe=[],
                )
            )
        grey["versions"] = versions
        blue = ad(2, [day("100", leads=10)] * 20, name="Blue", running=False)
        return [grey, blue]

    def test_complete_version_uses_the_only_other_ad_despite_old_unknown_day(self):
        for results, command, target, status in (
            (1, "stop", "ads", "Costs more"),
            (18, "stop", "leaning", "Not clear yet"),
            (40, "more", "ads", "Works well"),
        ):
            with self.subTest(results=results):
                ads = self.after_gap(results)
                found = self.ask(command, ads)
                self.assertEqual(self.names(found[target]), ["ad-001-v2"])
                row = found[target][0]
                self.assertEqual(row["status"], status)
                self.assertIn("USD 10.00", row["why"])
                latest = self.ask("ad", ads, ad=row["ad"])["ad"]
                self.assertEqual(row["why"], latest["why"])
                self.assertNotIn("no other ad", found["say"])
                if command == "more":
                    self.assertEqual(found["left_out"], [])
                if results == 1:
                    self.assertEqual(row["above_others"], "USD 190.00")
                if results == 18:
                    self.assertEqual((row["in_100"], found["not_clear_yet"]), (65, 1))
                    self.assertEqual(found["ads"], [])

    def test_no_reference_if_filter_removes_the_only_other_ad(self):
        for command in ("stop", "more"):
            ads = self.after_gap(1)
            remaining = self.ask(command, ads, running="yes", days=10)
            self.assertIn("no other ad", remaining["say"])
            self.assertEqual(remaining["ads"], [])
            self.assertEqual(remaining["leaning"], [])

    def test_unknown_running_version_still_requires_confirmation(self):
        for results, question in ((1, "stop"), (40, "more")):
            found = self.ask(question, self.after_gap(results, running=None))
            self.assertEqual(found["ads"], [])
            self.assertEqual(self.names(found["ask_if_running"]), ["ad-001-v2"])
            self.assertIn("USD 10.00", found["say"])

    def test_filtered_days_or_versions_keep_the_comparison_scoped(self):
        ads = self.after_gap(1)
        ads[0]["versions"][0]["format"] = "video"
        for filters in (dict(days=10), dict(kind="image")):
            with self.subTest(**filters):
                found = self.ask("stop", ads, **filters)
                self.assertEqual(self.names(found["ads"]), ["ad-001-v2"])
                self.assertIn("the other ads you see", found["say"])
                self.assertIn("the other ads you see", found["ads"][0]["why"])

    def test_leaning_is_a_watch_list_not_a_recommendation(self):
        ads = self.account((400, 20), (400, 28))
        for question, name, direction in (
            ("stop", "ad-001", "dearer"),
            ("more", "ad-002", "cheaper"),
        ):
            with self.subTest(question=question):
                found = self.ask(question, ads)
                self.assertEqual(found["ads"], [])
                self.assertEqual(found["not_clear_yet"], 2)
                self.assertEqual(self.names(found["leaning"]), [name])
                self.assertIn("2", found["say"])
                self.assertIn("clearly", found["say"])
                item = found["leaning"][0]
                self.assertEqual(item["status"], "Not clear yet")
                self.assertEqual(item["leans"], direction)
                self.assertEqual(item["in_100"], 82)
                self.assertIn("82 in 100", item["why"])
                self.assertEqual(self.ask("ad", ads, ad=name)["ad"]["why"], item["why"])

    def test_unclear_ads_without_a_direction_are_counted_only(self):
        ads = self.account((200, 10), (200, 10))
        for question in ("stop", "more"):
            found = self.ask(question, ads)
            self.assertEqual(found["not_clear_yet"], 2)
            self.assertEqual(found["leaning"], [])
            self.assertEqual(found["ads"], [])

    def test_open_goal_uses_only_which_side_of_the_goal(self):
        ads = self.account((300, 10), (300, 9), (1500, 50), (300, 5))
        for question, lean, clear in (
            ("stop", "ad-002", "ad-004"),
            ("more", "ad-001", "ad-003"),
        ):
            found = self.ask(question, ads, SETTINGS | {"goal": "30", "minimum": "200"})
            self.assertEqual(found["not_clear_yet"], 2)
            self.assertEqual(self.names(found["leaning"]), [lean])
            self.assertEqual(self.names(found["ads"]), [clear])
            self.assertNotIn("in_100", found["leaning"][0])
            self.assertNotIn("in 100", found["leaning"][0]["why"])

    def test_known_zero_with_explicit_minimum_and_goal_needs_no_average(self):
        ads = self.account((300, 0))
        settings = SETTINGS | {"goal": "30", "minimum": "100"}
        stop = self.ask("stop", ads, settings)
        self.assertNotIn("average", self.text.lower())
        self.assertEqual(stop["ads"][0]["above_goal"], "USD 300.00")
        self.assertEqual(stop["not_clear_yet"], 0)
        self.assertIn("your goal of USD 30.00", stop["say"])
        self.assertEqual(self.ask("more", ads, settings)["ads"], [])
        self.assertNotIn("average", self.text.lower())

    def test_unknown_running_status_and_paused_ads_are_not_watch_candidates(self):
        ads = self.account((400, 20), (400, 28))
        for first, second in ((None, False), (False, None), (False, False)):
            for question in ("stop", "more"):
                current = [dict(ads[0], running=first), dict(ads[1], running=second)]
                found = self.ask(question, current)
                self.assertEqual(found["not_clear_yet"], 0)
                self.assertEqual(found["leaning"], [])
                self.assertEqual(found["ads"], [])

    def test_zero_results_and_small_reference_belong_in_the_watch_list(self):
        ads = self.account((90, 6), (60, 4), (90, 0))
        found = self.ask("stop", ads, SETTINGS | {"minimum": "50"})
        self.assertEqual(found["ads"], [])
        self.assertEqual(self.names(found["leaning"]), ["ad-003"])
        self.assertEqual(found["leaning"][0]["in_100"], 88)
        self.assertEqual(found["not_clear_yet"], 3)

    def test_excess_uses_each_ads_exact_reference_before_rounding(self):
        # The first ad paid 280 for 14 results. The other ads together paid
        # 707 for 84. Multiplying the displayed 8.42 instead gives 117.88.
        found = self.ask("stop")
        row = found["ads"][0]
        self.assertEqual(row["above_others"], "USD 162.17")
        self.assertNotIn("above_average", row)
        self.assertIn("USD 8.42", row["why"])
        self.assertIn("USD 8.42", found["say"])
        self.assertIn("USD 162.17", found["say"])


class Among(Ask):
    """A made-up account of 24 ads in which two stood out by luck. A real assistant named
    them as clearly too dear, because the first sentence said so."""

    usual = [running(n, "27.00", 1) for n in range(1, 22)]

    def odd(self, n, name, spend, results):
        """An ad with few results, one on each of its first days."""
        daily = week(1, 14, spend=f"{spend / 14:.2f}", leads=0)
        for k in range(results):
            daily[f"2026-10-{k % 14 + 1:02d}"]["leads"] += 1
        return ad(n, [], daily=daily, name=name)

    def test_luck_in_a_list_of_many_is_in_the_first_sentence(self):
        for question, spend, results, said in (
            ("stop", 308, 5, "2 of 23 running ads cost more."),
            ("more", 308, 20, "2 of 23 running ads work well."),
        ):
            odd = [self.odd(n, f"Odd {n}", spend, results) for n in (30, 31)]
            with self.subTest(question):
                found = self.ask(question, [*self.usual, *odd])
                self.assertEqual([r["clear_among_all"] for r in found["ads"]], [False] * 2)
                self.assertIn(said, found["say"])
                self.assertIn("none of these stands out more than that", found["say"])
                # Somebody in a hurry reads one sentence.
                first = found["say"].split(". ")[0]
                self.assertRegex(first, "^No running ad .* for sure, because")
                self.assertIn("luck alone can explain those that look", first)

    def test_one_that_holds_up_comes_first_and_the_others_are_to_watch(self):
        big = running(40, "60.00", 1, name="Really dear")
        small = self.odd(41, "Bad luck", 200, 2)
        found = self.ask("stop", [*self.usual, small, big])
        rows = {row["name"]: row["clear_among_all"] for row in found["ads"]}
        self.assertEqual(rows, {"Really dear": True, "Bad luck": False})
        self.assertEqual(found["ads"][0]["name"], "Really dear")
        self.assertIn("1 of 23 running ads clearly costs more: Really dear.", found["say"])
        self.assertTrue(found["say"].startswith("1 of 23 running ads clearly costs more"))
        self.assertIn("like this: Bad luck. So only watch it for now.", found["say"])
        alone = self.ask("stop", [*self.usual, small])
        self.assertIn("1 of 22 running ads costs more.", alone["say"])
        self.assertIn("so watch it and decide with more results.", alone["say"])
        self.assertIn("luck alone can explain the one that looks dear. ", alone["say"])

    def test_a_small_account_reads_as_before(self):
        found = self.ask("stop")
        self.assertNotIn("luck alone", found["say"])
        self.assertNotIn("clear_among_all", self.text)


class Choice(Ask):
    def test_an_answer_says_what_it_looked_at(self):
        found = self.ask("stop", days=10, campaign="Autumn")
        self.assertEqual(
            found["looked_at"],
            dict(
                first="2026-10-05",
                last="2026-10-14",
                days=10,
                ads=1,
                of=5,
                campaign="Autumn",
                newest_day="2026-10-14",
            ),
        )
        self.assertIn("newest_day", " ".join(found["rules"]))
        self.assertEqual(found["all"]["spend"], "USD 200.00")
        self.assertEqual(found["counted"], "Leads")

    def test_chosen_dates(self):
        found = self.ask("stop", first="2026-10-03", last="2026-10-04")
        self.assertEqual(found["looked_at"]["days"], 2)
        self.assertEqual(found["all"]["spend"], "USD 141.00")

    def test_wrong_choices_say_what_there_is(self):
        for choice, said in (
            (dict(first="2026-09-01"), "2026-10-01 to 2026-10-14"),
            (dict(first="2026-10-09", last="2026-10-04"), "2026-10-01 to 2026-10-14"),
            (dict(first="yesterday"), "Write a day as 2026-10-14"),
            (dict(first="10/05/2026"), "Write a day as 2026-10-14"),
            (dict(first="2026-10-32"), "Write a day as 2026-10-14"),
            (dict(first="2026-10-09", last="2026-10-04"), "comes after the last"),
            (dict(days=0), "from 1 to 14"),
            (dict(days=20), "from 1 to 14"),
            (dict(days=7, first="2026-10-03"), "not both"),
            (dict(campaign="Spring"), "Autumn"),
            (dict(kind="video"), "No ad fits"),
        ):
            with self.subTest(choice), self.assertRaisesRegex(ValueError, said):
                self.ask("stop", **choice)
        with self.assertRaisesRegex(ValueError, "Load your ads"):
            self.ask("stop", [])
        with self.assertRaisesRegex(ValueError, "--ad"):
            self.ask("ad")
        with self.assertRaisesRegex(ValueError, "no ad called.*Ad number 2.*ad-002"):
            self.ask("ad", ad="the second one")
        with self.assertRaisesRegex(ValueError, "ask-ads ad --ad"):
            self.ask("changed", ad="ad-001")

    def test_names_that_look_like_something_else(self):
        """A version in the name, and a long number that the kit never repeats."""
        ads = [running(1, "20.00", 1, name="Mug-v2"), running(2, "9.00", 1, name="Mug")]
        ads += [running(3, "9.00", 1, name="Vase 120000000000001")]
        for name, wanted in (
            ("Mug-v2", "ad-001"),
            ("mug", "ad-002"),
            ("ad-002-v1", "ad-002"),
            ("Vase 120000000000001", "ad-003"),
            ("Vase …", "ad-003"),
        ):
            self.assertEqual(self.ask("ad", ads, ad=name)["ad"]["ad"], wanted)
        with self.assertRaisesRegex(ValueError, "There is no ad-002-v3"):
            self.ask("ad", ads, ad="ad-002-v3")

    def test_ads_without_results_can_still_be_compared(self):
        ads = [ad(1, [], look=PHOTO, name="Pot"), ad(2, [], look=PHOTO, name="Mug")]
        self.assertIn("2 ads have 1 different picture", self.ask("alike", ads)["say"])
        self.assertIn("Label your ads", self.ask("make", ads)["say"])
        with self.assertRaisesRegex(ValueError, "no results yet"):
            self.ask("stop", ads)

    def test_missing_days_are_named(self):
        ads = [
            ad(n, [], daily=week(1, 7, leads=1) | week(14, 7, leads=n), name=f"Ad {n}")
            for n in (1, 2)
        ]
        found = self.ask("stop", ads)
        gap = [["2026-10-08", "2026-10-13"]]
        self.assertEqual(found["looked_at"]["days_without_numbers"], gap)
        self.assertIn("days_without_numbers", " ".join(found["rules"]))
        said = self.ask("changed", ads)["say"]
        self.assertIn("nothing to compare with", said)
        self.assertNotIn("days_without_numbers", self.ask("stop")["looked_at"])

    def test_no_meta_id_gets_out(self):
        ads = [*ADS, running(6, "20.00", 2, campaign="Sale 120000000000009")]
        for question in questions.ANSWERS:
            self.ask(question, ads, ad="ad-001" if question == "ad" else None)
            self.assertIsNone(re.search(r"\d{10,}", self.text), question)
        self.ask("stop", ads, campaign="Sale …")


class Movement(Ask):
    def test_changed_puts_two_equal_periods_next_to_each_other(self):
        new = ad(6, [], daily=week(9, 6, spend="5.00", leads=1), name="Late one")
        found = self.ask("changed", [*ADS, new])
        self.assertEqual(
            (found["now"]["first"], found["before"]["last"]),
            ("2026-10-08", "2026-10-07"),
        )
        self.assertEqual(found["before"]["spend"], "USD 493.50")
        self.assertEqual(found["now"]["spend"], "USD 523.50")
        self.assertEqual(
            found["say"],
            "From Oct 8 to Oct 14 you spent USD 523.50, 6% more than in the 7 days"
            " before (USD 493.50). A result cost USD 9.52 instead of USD 10.07.",
        )
        # An assistant names the days that looked_at says. So those are the same days.
        self.assertEqual(found["looked_at"]["first"], "2026-10-08")
        self.assertEqual(found["all"]["spend"], "USD 523.50")
        lists = {row["title"]: self.names(row["ads"]) for row in found["lists"]}
        self.assertEqual(lists, {"New": ["ad-006"], "Stopped": ["ad-003"]})

    def test_changed_needs_the_days_before(self):
        found = self.ask("changed", days=10)
        self.assertIn("nothing to compare with", found["say"])
        self.assertEqual(found["lists"], [])

    def test_changed_leaves_out_lists_that_compare_no_time(self):
        """Even if somebody's own amount allows a verdict after a week."""
        found = self.ask("changed", settings=SETTINGS | {"minimum": "50"})
        self.assertIn(
            "ad-002",
            self.names(
                self.ask("stop", days=7, settings=SETTINGS | {"minimum": "50"})["ads"]
            ),
        )
        titles = [row["title"] for row in found["lists"]]
        self.assertNotIn("High spend at a high cost", titles)
        for row in found["lists"]:
            self.assertIn("before", row["ads"][0])

    def test_a_cost_that_changed_is_named_too(self):
        late = week(1, 7, spend="20.00", leads=4) | week(8, 7, spend="20.00", leads=1)
        found = self.ask("changed", [*ADS, ad(6, [], daily=late, name="Bowl")])
        lists = {row["title"]: self.names(row["ads"]) for row in found["lists"]}
        self.assertEqual(lists["The cost changed"], ["ad-006"])

    def test_new_ads(self):
        new = [
            ad(6, [], daily=week(4, 11, spend="20.00", leads=4), name="Good one"),
            ad(7, [], daily=week(9, 6, spend="2.00", leads=0), name="Late one"),
        ]
        found = self.ask("new", [*ADS, *new])
        self.assertEqual(self.names(found["ads"]), ["ad-007", "ad-006"])
        self.assertEqual(found["ads"][1]["started"], "2026-10-04")
        self.assertEqual(
            found["say"],
            "2 ads started in these days. 1 of them has enough spend to judge, and 1"
            " costs your average or less per result.",
        )
        self.assertEqual(found["start_not_known"], 5)
        self.assertEqual(
            self.ask("new")["say"],
            "The kit can’t be sure that any ad started in these days.",
        )


class Words(Ask):
    def labelled(self, n, theme, look, results, **more):
        labels = {"messaging_theme": theme, "visual_format": look}
        return running(n, "20.00", results, labels=labels, **more)

    def setUp(self):
        self.ads = [
            self.labelled(1, "orientation", "still_scene", 4),
            self.labelled(2, "materials", "step_sequence", 1),
            self.labelled(3, "materials", "still_scene", 1),
        ]

    def test_works_lists_groups_with_their_cost(self):
        ads = [self.labelled(n, "orientation", "still_scene", 4) for n in range(1, 6)]
        ads += [self.labelled(n, "materials", "step_sequence", 1) for n in range(6, 10)]
        ads.append(self.labelled(10, "materials", "still_scene", 1))
        found = self.ask("works", ads)
        (themes, looks) = (
            next(row for row in found["lists"] if row["title"] == title)
            for title in ("Themes", "Visual formats")
        )
        (good,), (dear,) = themes["worth_a_test"], themes["often_costs_more"]
        self.assertEqual((good["name"], dear["name"]), ("Orientation", "Materials"))
        self.assertEqual(good["cost_per_result"], "USD 5.00")
        self.assertEqual(dear["cost_per_result"], "USD 20.00")
        self.assertEqual(good["each_ad"], "5 ads: 5 work well.")
        self.assertEqual(dear["each_ad"], "5 ads: 5 cost more.")
        self.assertIn("5 of the 5 ads with this", good["why"])
        self.assertEqual([g["name"] for g in looks["worth_a_test"]], ["Still scene"])
        # Four ads are no pattern, so Step sequence doesn't stand next to the others.
        self.assertEqual(looks["often_costs_more"], [])
        self.assertEqual(found["groups_compared"], 3)
        self.assertEqual(
            found["say"],
            "Worth a test: Orientation (Themes), Still scene (Visual formats). That’s an"
            " idea and no proof. Often costs more: Materials (Themes). 5 ads work well by"
            " themselves: Ad number 1, Ad number 2, Ad number 3 and 2 more.",
        )
        self.assertIn("in several groups", " ".join(found["notes"]))

    def test_works_names_the_ads_if_no_label_shows_a_pattern(self):
        """One ad is no pattern, but it can work well by itself."""
        found = self.ask("works", self.ads)
        self.assertEqual((found["lists"], found["groups_compared"]), ([], 0))
        self.assertEqual(
            found["say"],
            "No label shows a pattern. 1 ad works well by itself: Ad number 1.",
        )
        (row,) = found["ads"]
        self.assertEqual((row["ad"], row["status"]), ("ad-001", "Works well"))
        self.assertIn("Themes: Orientation", row["labels"])
        found = self.ask("works", self.ads[1:])
        self.assertEqual(found["ads"], [])
        self.assertEqual(
            found["say"], "No label shows a pattern. No ad clearly works well yet."
        )

    def test_messages_come_before_the_way_it_looks(self):
        """Also if the look has more of the spend."""
        labels = dict(messaging_theme="orientation", visual_format="still_scene")
        ads = [running(n, "20.00", 4, labels=labels) for n in range(1, 6)]
        ads.append(running(6, "25.00", 4, labels=dict(visual_format="still_scene")))
        ads += [running(n, "90.00", 1) for n in range(7, 12)]
        said = self.ask("works", ads)["say"]
        self.assertIn("Orientation (Themes), Still scene (Visual formats)", said)

    def test_ads_without_labels_are_not_left_out_in_silence(self):
        ads = [*self.ads, running(4, "20.00", 1)]
        for question in ("works", "make"):
            said = self.ask(question, ads)["say"]
            self.assertIn(
                "1 ad with 25% of the spend has no labels, so it isn’t in this.", said
            )
            self.assertNotIn("no labels", self.ask(question, self.ads)["say"])

    def test_works_needs_labels(self):
        self.assertIn("Label your ads first", self.ask("works")["say"])
        self.assertIn("Label your ads first", self.ask("make")["say"])

    def test_make_gives_ideas_with_a_reason(self):
        found = self.ask("make", self.ads)
        (idea,) = found["ideas"]
        self.assertEqual(
            (idea["theme"], idea["look"]), ("Orientation", "Step sequence")
        )
        self.assertEqual(
            idea["why"],
            [
                "ad-001 works well. It is about Orientation, made as Still scene, and"
                " cost USD 5.00 per result.",
                "But ad-002 costs more. It is about Materials, made as Step sequence,"
                " and cost USD 20.00 per result.",
            ],
        )
        self.assertIn("1 idea", found["say"])
        self.assertIn("Orientation as Step sequence", found["say"])
        self.assertIn("Your average is USD 10.00", found["say"])
        self.assertEqual(
            found["no_ad_yet"]["Customer questions"],
            ["What happens in my first class?", "Which clay suits me?"],
        )
        self.assertIn("next-briefs", found["then"])

    def test_make_knows_why_there_is_no_idea(self):
        """Something works well, but there is no empty box next to it."""
        ads = [
            self.labelled(1, "orientation", "still_scene", 4),
            self.labelled(2, "materials", "still_scene", 1),
        ]
        said = self.ask("make", ads)["say"]
        self.assertIn("already have an ad for every mix", said)
        alike = [self.labelled(n, "materials", "still_scene", 1) for n in (1, 2)]
        self.assertIn("No ad clearly works well yet", self.ask("make", alike)["say"])
        # An ad without labels works well, and nobody can build on its message or look.
        alike.append(running(3, "20.00", 4))
        self.assertIn("has a clear theme and look", self.ask("make", alike)["say"])
        self.assertIn("5 days are too short", self.ask("make", ads, days=5)["say"])

    def test_alike(self):
        ads = [
            running(1, "20.00", 1, look=PHOTO, name="One"),
            running(2, "20.00", 1, look=PHOTO, name="Two"),
            running(3, "20.00", 1, look=(1 << 63) - 1, name="Three"),
        ]
        for one, words in zip(ads, ("A mug", "A mug", "A bowl")):
            one["versions"][0].update(headline=words, text="")
        found = self.ask("alike", ads)
        self.assertEqual(
            [self.names(row["ads"]) for row in found["same_picture"]],
            [["ad-001", "ad-002"]],
        )
        self.assertEqual(found["same_picture"][0]["share_of_spend"], "67%")
        self.assertEqual(found["same_headline"][0]["words"], "A mug")
        self.assertEqual(found["same_headline"][0]["differ"], [])
        for one, words in zip(ads, ("Save $20 today", "Save 20% today", "A bowl")):
            one["versions"][0].update(headline=words)
        (row,) = self.ask("alike", ads)["same_headline"]
        self.assertEqual(row["words"], "Save $20 today")
        self.assertEqual(
            row["differ"],
            [
                dict(
                    words="“20%” instead of “$20”",
                    ads=[dict(ad="ad-002", name="Two")],
                )
            ],
        )
        self.assertIn("3 ads have 2 different pictures.", found["say"])
        ads.append(running(4, "20.00", 1, name="Four"))
        found = self.ask("alike", ads)
        self.assertIn("4 ads have 2 different pictures.", found["say"])
        self.assertIn("1 of them has no picture here.", found["say"])


class OneAd(Ask):
    def test_missing_impressions_leave_the_click_comparison_open(self):
        ads = [
            ad(n, [], daily=week(1, 14, impressions=300, clicks=15, leads=0))
            for n in range(1, 5)
        ]
        ads[0]["daily"]["2026-10-08"].update(impressions=None, clicks=190)
        ads[0]["daily"]["2026-10-09"].update(impressions=0, clicks=0)
        found = self.ask("ad", ads, ad="ad-001")
        for row in (found["all"], found["ad"], found["lately"]["now"]):
            self.assertIsNone(row["click_rate"])
            self.assertEqual(row["click_rate_on_paired_days"], "5.00%")
            self.assertEqual(row["days_without_impressions"], 1)
        self.assertEqual(found["lately"]["before"]["click_rate"], "5.00%")
        self.assertIn("impressions", found["say"])
        self.assertIn("Oct 8", found["say"])
        self.assertIn("190 reported clicks", found["say"])
        self.assertNotIn("No step", found["say"])
        click, result = found["steps"]
        self.assertEqual(click["state"], "A number is missing")
        self.assertIsNone(click["rate"])
        self.assertEqual(result["rate"], "0.00%")
        peer = self.ask("ad", ads, ad="ad-002")
        self.assertIsNone(peer["steps"][0]["usual"])
        clean = self.ask("ad", ads, ad="ad-001", days=6)
        self.assertEqual(clean["steps"][0]["state"], "As usual")
        self.assertEqual(clean["ad"]["click_rate"], "5.00%")

    def test_missing_clicks_in_the_earlier_period_are_flagged(self):
        one = running(1, "10", 1)
        one["daily"]["2026-10-05"]["clicks"] = None
        found = self.ask("changed", [one], days=7)
        self.assertIsNone(found["before"]["click_rate"])
        self.assertEqual(found["before"]["days_without_clicks"], 1)
        self.assertEqual(found["now"]["click_rate"], "2.00%")
        self.assertIn("click rate", " ".join(found["rules"]))

    def test_one_ad_with_its_weakest_step(self):
        ads = [
            ad(
                n,
                [],
                daily=week(1, 14, spend="20.00", impressions=9000, clicks=c, leads=2),
                name=f"Number {n}",
            )
            for n, c in enumerate((40, 100, 100, 100, 100), 1)
        ]
        found = self.ask("ad", ads, ad="ad-001")
        self.assertEqual(found["ad"]["name"], "Number 1")
        self.assertEqual(found["change_first"]["step"], "Click")
        self.assertIn("they don’t click", found["change_first"]["try"])
        click = next(row for row in found["steps"] if row["step"] == "Click")
        self.assertEqual(
            (click["rate"], click["usual"], click["state"]),
            ("0.44%", "1.11%", "Lower than usual"),
        )
        self.assertIn(
            "The weakest step is Click. 0.44% of the times it was shown, someone went to"
            " your page. With your other images it’s usually 1.11%.",
            found["say"],
        )
        # Its name and the name of a version lead to the same ad.
        for name in ("number 1", "ad-001-v1"):
            self.assertEqual(self.ask("ad", ads, ad=name)["ad"]["ad"], "ad-001")
        self.assertIn("No step", self.ask("ad", ads, ad="ad-002")["say"])

        found = self.ask("lose", ads)
        self.assertEqual(self.names(found["ads"]), ["ad-001"])
        self.assertEqual(found["ads"][0]["step"], "Click")
        self.assertIn("1 of 5 ads has a step", found["say"])

    def test_an_ad_next_to_the_days_before(self):
        """Is my best ad getting tired? Its own days before say more than others do."""
        late = week(1, 7, spend="20.00", leads=4) | week(8, 7, spend="20.00", leads=2)
        ads = [ad(1, [], daily=late, name="Bowl"), running(2, "20.00", 1)]
        found = self.ask("ad", ads, ad="Bowl")
        self.assertEqual(found["lately"]["now"]["cost_per_result"], "USD 10.00")
        self.assertEqual(found["lately"]["before"]["cost_per_result"], "USD 5.00")
        self.assertIn(
            "From Oct 8 to Oct 14 a result cost USD 10.00, and in the 7 days before"
            " USD 5.00.",
            found["say"],
        )
        found = self.ask("ad", ads, ad="Bowl", days=5)
        self.assertEqual(found["lately"]["before"]["first"], "2026-10-05")
        self.assertIsNone(self.ask("ad", ads, ad="Bowl", days=10)["lately"])

    def test_a_result_has_its_name(self):
        ads = [
            ad(n, [], daily=week(1, 14, clicks=100, leads=leads), name=f"Ad {n}")
            for n, leads in enumerate((2, 8, 8, 8), 1)
        ]
        found = self.ask("ad", ads, ad="Ad 1")
        self.assertIn("2.00% of the clicks became a result (Leads).", found["say"])
        self.assertNotIn("what you count", self.text)

    def test_the_page_is_not_to_blame_if_it_works_for_other_ads(self):
        ads = [
            ad(n, [], daily=week(1, 14, clicks=100, leads=leads), name=f"Ad {n}")
            for n, leads in enumerate((2, 8, 8, 8), 1)
        ]
        self.assertIn(
            "Look at the page first",
            self.ask("ad", ads, ad="Ad 1")["change_first"]["try"],
        )
        for one in ads:
            one["versions"][0]["page"] = "kiln.example/a"
        said = self.ask("ad", ads, ad="Ad 1")["change_first"]["try"]
        self.assertIn("lead to the same page", said)
        self.assertIn("promises", said)

    def test_videos_give_what_is_known_without_others(self):
        plays = week(1, 14, impressions=1000, clicks=10)
        for row in plays.values():
            row["video"] = [300, 200, 100, 60, 20]
        film = ad(1, [], daily=plays, kind="video", ms=12_000, name="Wheel")
        film["versions"][0]["format"] = "video"
        found = self.ask("lose", [film])
        self.assertEqual(
            found["watched"],
            [
                dict(
                    ad="ad-001",
                    name="Wheel",
                    shown=14000,
                    three_seconds=4200,
                    quarter=2800,
                    half=1400,
                    three_quarters=840,
                    end=280,
                    days={key: sorted(plays) for key in questions.WATCHED},
                    rate_days=sorted(plays),
                )
            ],
        )
        self.assertIn(
            "Meta counted 4,200 plays of Wheel at 3 seconds, 1,400 at the middle and 280"
            " at the end.",
            found["say"],
        )

    def test_too_few_ads_to_compare(self):
        found = self.ask("lose", ADS[:2])
        self.assertIn("enough other ads to compare with", found["say"])

    def test_two_ads_with_one_name(self):
        ads = [running(1, "20.00", 1, name="Pot"), running(2, "20.00", 1, name="Pot")]
        with self.assertRaisesRegex(ValueError, "ad-001, ad-002"):
            self.ask("ad", ads, ad="Pot")


class AskCommand(TestCase):
    setUp = many.Command.setUp
    run_kit = many.Command.run_kit

    def test_the_command_only_reads(self):
        folder = self.home / "my-ads"
        shutil.copytree(many.ROOT / "examples/many-ads/my-ads", folder)
        shown = self.run_kit("add-ads", folder)
        self.run_kit(
            "add-ads", folder, "--permission", "yes", "--confirm", shown["confirmation"]
        )
        before = {
            path: path.read_bytes()
            for path in self.workspace.rglob("*")
            if path.is_file()
        }
        listed = self.run_kit("ask-ads")
        self.assertEqual(
            [row["ask"] for row in listed["questions"]], list(questions.QUESTIONS)
        )
        self.assertIn("ask-ads stop", listed["then"])
        found = self.run_kit("ask-ads", "stop", "--days", "14", "--kind", "image")
        self.assertIs(found["network"], False)
        self.assertIs(found["saved"], False)
        self.assertEqual(found["looked_at"]["kind"], "image")
        spent = sum(Decimal(row["spend"][4:].replace(",", "")) for row in found["ads"])
        self.assertIn(f"USD {spent:,.2f}", found["say"])
        after = {
            path: path.read_bytes()
            for path in self.workspace.rglob("*")
            if path.is_file()
        }
        self.assertEqual(before, after)
