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
        # 987 paid for 98 results, 10.07 each.
        self.assertEqual(
            found["say"],
            "1 of 4 running ads costs at least 20% more than your average of USD 10.07."
            " It took USD 280.00, 28% of the spend. Look at Ad number 2 first. Its results"
            " cost USD 139.02 more than they would at your average. 1 more ad is too"
            " early to judge.",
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
        self.assertEqual(found["ads"][0]["above_average"], "USD 210.00")
        self.assertIn(
            "than your average of USD 13.50, or brought no result.", found["say"]
        )
        self.assertIn("Look at Ad number 6 first.", found["say"])
        self.assertIn("It brought no result.", found["say"])
        found = self.ask("stop", settings=SETTINGS | {"goal": "8"})
        self.assertEqual(found["ads"][0]["above_goal"], "USD 168.00")

    def test_nothing_to_stop(self):
        found = self.ask("stop", [ADS[3], running(6, "10.00", 1)])
        self.assertEqual(found["ads"], [])
        self.assertEqual(
            found["say"],
            "No running ad costs at least 20% more than your average of USD 10.00.",
        )
        paused = [running(n, "10.00", 1, running=False) for n in (1, 2)]
        for question in ("stop", "more"):
            found = self.ask(question, paused)
            self.assertEqual(found["say"], "No ad is running now.")

    def test_one_running_ad_reads_well(self):
        one = [ADS[1], running(6, "10.00", 4, running=False)]
        said = self.ask("stop", one)["say"]
        self.assertTrue(said.startswith("Your only running ad costs at least"), said)
        self.assertEqual(self.ask("more", one)["say"], "No running ad works well yet.")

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
        self.assertIn("than the average of these 3 ads, USD 10.00. ", found["say"])
        self.assertIn("The average of these 3 ads is USD 10.00.", self.text)
        self.assertNotIn("Your average", self.text)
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
        self.assertEqual(self.names(found["ads"]), ["ad-002", "ad-004"])
        self.assertIn("than your goal of USD 8.00.", found["say"])

    def test_more_names_what_works_well(self):
        cheap = running(6, "1.00", 1)
        found = self.ask("more", [*ADS, cheap])
        self.assertEqual(self.names(found["ads"]), ["ad-001"])
        self.assertEqual(self.names(found["early_signs"]), ["ad-006"])
        self.assertIn("1 of 5 running ads works well.", found["say"])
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
        for question in questions.QUESTIONS:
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
        found = self.ask("works", self.ads)
        (themes, looks) = (
            next(row for row in found["lists"] if row["title"] == title)
            for title in ("Themes", "Visual formats")
        )
        # One ad is no pattern, so it doesn't stand next to the others.
        self.assertEqual([g["name"] for g in themes["costs_more"]], ["Materials"])
        self.assertEqual(themes["costs_more"][0]["cost_per_result"], "USD 20.00")
        self.assertEqual(themes["works_well"], [])
        self.assertEqual(themes["only_one_ad"], dict(works_well=["Orientation"]))
        self.assertEqual([g["name"] for g in looks["works_well"]], ["Still scene"])
        self.assertEqual(looks["only_one_ad"], dict(costs_more=["Step sequence"]))
        self.assertEqual(
            found["say"],
            "These work well with two ads or more: Still scene (Visual formats). These"
            " cost at least 20% more: Materials (Themes). 2 more groups stand out, but have"
            " only one ad, so that’s no pattern yet.",
        )
        self.assertIn("in several groups", " ".join(found["notes"]))
        found = self.ask("works", self.ads[:2])
        self.assertIn("No group with two ads or more", found["say"])

    def test_messages_come_before_the_way_it_looks(self):
        ads = [
            running(
                n,
                spend,
                4,
                labels=dict(messaging_theme="orientation", visual_format="still_scene")
                if n < 3
                else dict(visual_format="still_scene"),
            )
            for n, spend in enumerate(("20.00", "20.00", "25.00"), 1)
        ]
        ads += [running(4, "90.00", 1), running(5, "90.00", 1)]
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
                "1 ad about Orientation, made as Still scene, cost USD 5.00 per result.",
                "But 1 ad about Materials, made as Step sequence, cost USD 20.00 per"
                " result.",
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
        self.assertIn(
            "No mix of message and look works well", self.ask("make", alike)["say"]
        )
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
