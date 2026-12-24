"""When a new ad is good, said before it runs: the kit's numbers for a brief. Fictional."""

from unittest import TestCase

from src.creative_signal import ad_status as status
from src.creative_signal import brief_finish as finish
from test_ad_groups import BRAND, GUIDE, ad, day
from test_ad_steps import film, image

LABELS = dict(messaging_theme="orientation", visual_format="still_scene")


def brief(**changes):
    return (
        dict(
            format="static",
            judge_by="click",
            evidence="own_gap",
            based_on=["ad-001"],
            theme="orientation",
            visual_format="step_sequence",
        )
        | changes
    )


def line(ads, settings=None, quick=0, **changes):
    rule = status.rule(ads, dict(currency="USD") | (settings or {}), quick)
    return finish.line(brief(**changes), ads, rule)


class Line(TestCase):
    # A result costs 10.00 on average, and a click rate of 2% for each ad.
    ads = [image(n, 5000, 100, 5) for n in range(1, 5)]

    def test_the_cost_of_a_result(self):
        found = line(self.ads, judge_by="result")
        self.assertEqual(found["measure"], "Cost per result")
        each = status.rule(self.ads, {"currency": "USD"})["average"]
        self.assertEqual(each, "10.00")
        # Five results, as for a group, would be close to a coin flip.
        self.assertEqual(
            found["after"],
            "At least 8 days and USD 100.00 of spend, about what 10 results cost.",
        )
        self.assertEqual(found["good"], "USD 8.00 or less. Your average is USD 10.00.")
        self.assertEqual(found["weak"], "USD 12.00 or more, or no result.")
        self.assertNotIn("cost", found)

    def test_it_says_what_to_do_in_between(self):
        for step in ("result", "click"):
            found = line(self.ads, judge_by=step)
            self.assertIn("luck", found["between"])
            self.assertIn("Wait or test it again", found["between"])

    def test_a_cost_of_less_than_a_cent(self):
        ads = [image(n, 5000, 100, 10_000) for n in range(1, 5)]
        found = line(ads, judge_by="result")
        self.assertEqual(found["good"], "USD 0.004 or less. Your average is USD 0.005.")

    def test_a_goal_is_the_line(self):
        found = line(self.ads, {"goal": "3", "minimum": "55"}, judge_by="result")
        self.assertEqual(found["good"], "USD 3.00 or less, your goal.")
        self.assertEqual(found["weak"], "USD 3.60 or more, or no result.")
        self.assertEqual(found["after"], "At least 8 days and USD 55.00 of spend.")

    def test_a_click_rate_next_to_the_usual_one(self):
        found = line(self.ads)
        self.assertEqual(found["measure"], "Click rate")
        self.assertEqual(found["good"], "2.40% or more. Your usual is 2.00%.")
        self.assertEqual(found["weak"], "1.60% or less.")
        # Clicks alone don't pay. So what a result may cost is there too.
        self.assertEqual(found["cost"], "A result for USD 8.00 or less.")

    def test_the_first_seconds_of_a_video(self):
        films = [film(n, 300, 100, ms=12_000, seen=1000) for n in range(1, 5)]
        found = line(films, format="video", judge_by="stop")
        self.assertEqual(found["good"], "36.00% or more. Your usual is 30.00%.")
        self.assertIn("3 seconds", found["measure"])
        # How long the new video gets is open, so there is no number for its middle.
        found = line(films, format="video", judge_by="watch")
        self.assertTrue(
            found["good"].startswith(
                "More than your other videos of about the same length. This is provisional."
            )
        )
        self.assertNotIn("weak", found)

    def test_with_few_ads_like_it_the_number_is_only_a_hint(self):
        found = line([image(1, 5000, 100, 5), image(2, 5000, 200, 5)])
        self.assertEqual(
            found["good"],
            "More than 3.00%. That comes from only 2 ads like it, so it’s a hint.",
        )
        self.assertNotIn("weak", found)
        self.assertIn("from only 1 ad like it", line(self.ads[:1])["good"])
        found = line(self.ads, format="video", judge_by="stop")
        self.assertEqual(
            found["good"],
            "No ad like it has enough views yet, so this one sets your first number.",
        )

    def test_a_usual_rate_that_leaves_no_room(self):
        films = [film(n, 990, 100, ms=12_000, seen=1000) for n in range(1, 5)]
        found = line(films, format="video", judge_by="stop")
        self.assertEqual(found["good"], "More than your usual 99.00%.")
        none = [image(n, 5000, 0, 5) for n in range(1, 5)]
        found = line(none)
        self.assertEqual(found["good"], "More than your usual 0.00%.")
        self.assertNotIn("weak", found)

    def test_without_results_there_is_still_a_line(self):
        ads = [ad(n, [day("5.00", 5000, 100)]) for n in range(1, 5)]
        found = line(ads)
        self.assertEqual(found["after"], "At least 8 days and 1,000 views.")
        self.assertNotIn("cost", found)
        self.assertEqual(found["good"], "2.40% or more. Your usual is 2.00%.")

    def test_only_ads_with_the_same_goal_say_what_is_usual(self):
        other = [image(n, 5000, 500, 5, goal="purchase") for n in range(5, 9)]
        found = line(self.ads + other)
        self.assertEqual(found["good"], "2.40% or more. Your usual is 2.00%.")

        # The other way round, the goal of the ad it's based on decides.
        found = line(self.ads + other, based_on=["ad-005"])
        self.assertEqual(found["good"], "12.00% or more. Your usual is 10.00%.")

    def test_other_kinds_and_small_ads_say_nothing_about_it(self):
        films = [film(n, clicks=900) for n in range(5, 9)]
        small = [image(n, 900, 300, 1) for n in range(9, 13)]
        found = line(self.ads + films + small)
        self.assertEqual(found["good"], "2.40% or more. Your usual is 2.00%.")

        # An ad without a goal says nothing about it, so the next one does.
        nobody = image(9, 5000, 100, 5, goal="")
        found = line([nobody, *self.ads], based_on=["ad-009", "ad-001"])
        self.assertEqual(found["good"], "2.40% or more. Your usual is 2.00%.")

    def test_without_any_day_there_is_no_date(self):
        self.assertNotIn("from", line([ad(1, [])]))

    def test_it_says_which_days_it_comes_from(self):
        self.assertEqual(line(self.ads)["from"], ["2026-10-01", "2026-10-01"])


class Faults(TestCase):
    def faults(self, ads, settings=None, quick=0, **changes):
        rule = status.rule(ads, dict(currency="USD") | (settings or {}), quick)
        return finish.faults(brief(**changes), ads, rule, BRAND, GUIDE)

    def test_only_a_video_has_first_seconds(self):
        for step in ("stop", "watch"):
            (said,) = self.faults(Line.ads, judge_by=step)
            self.assertIn("Only a video", said)
            self.assertEqual(self.faults(Line.ads, judge_by=step, format="video"), [])

    def test_a_brief_with_holes_still_gets_checked(self):
        """So a person sees all that's wrong at once."""
        rule = status.rule(Line.ads, {})
        for left_out in ("judge_by", "evidence", "format", "based_on"):
            half = brief(judge_by="stop", evidence="own_result")
            del half[left_out]
            finish.faults(half, Line.ads, rule, BRAND, GUIDE)
        half = brief(judge_by="stop", evidence=["own_result"], based_on="ad-001")
        self.assertEqual(len(finish.faults(half, Line.ads, rule, BRAND, GUIDE)), 1)

    def test_a_result_needs_a_result(self):
        ads = [ad(1, [day("5.00", 5000, 100)])]
        (said,) = self.faults(ads, judge_by="result")
        self.assertIn("No result", said)
        self.assertEqual(self.faults(ads), [])

    def test_a_result_of_their_own_has_to_be_there(self):
        """The assistant can't say that something works if the numbers don't."""
        cheap = ad(1, [day("50.00", leads=20)], labels=LABELS, name="Mug")
        dear = ad(2, [day("200.00", leads=5)], labels=LABELS)
        own = dict(evidence="own_result")
        self.assertEqual(self.faults([cheap, dear], based_on=["ad-001"], **own), [])
        (said,) = self.faults([cheap, dear], based_on=["ad-002"], **own)
        self.assertIn("Base it on an ad that works well", said)
        self.assertIn("ad-002 (USD 40.00 per result)", said)
        self.assertIn("Your average is USD 10.00", said)
        self.assertIn("own_gap, research, competitor", said)

    def test_a_group_that_works_does_not_speak_for_an_ad_that_costs_more(self):
        step = {"visual_format": "step_sequence"}
        dear = ad(2, [day("200.00", leads=5)], labels=step)
        early = ad(3, [day("20.00", leads=2)], labels=step)
        good = ad(4, [day("400.00", leads=80)], labels=step)
        other = ad(5, [day("600.00", leads=5)])
        ads, own = [dear, early, good, other], dict(evidence="own_result")
        self.assertTrue(self.faults(ads, based_on=["ad-002"], **own))
        self.assertTrue(self.faults(ads, based_on=["ad-003", "ad-002"], **own))
        # Too early to say, but the ads made like it do work.
        self.assertEqual(self.faults(ads, based_on=["ad-003"], **own), [])

    def test_the_page_says_what_works(self):
        """Not only that something does. The number is there to check."""
        step = {"visual_format": "step_sequence"}
        early = ad(3, [day("20.00", leads=2)], labels=step)
        good = ad(4, [day("400.00", leads=80)], labels=step, name="Three pots")
        dear = ad(5, [day("600.00", leads=5)])
        own = dict(evidence="own_result")
        found = lambda *names: self.works(
            [early, good, dear], based_on=list(names), **own
        )
        self.assertEqual(found("ad-004"), "Three pots: USD 5.00 per result.")
        self.assertEqual(
            found("ad-003"),
            "2 ads with Step sequence (Visual formats): USD 5.12 per result.",
        )
        self.assertIsNone(found("ad-005"))
        self.assertIsNone(
            self.works([early, good, dear], based_on=["ad-004"], evidence="own_gap")
        )

    def works(self, ads, **changes):
        rule = status.rule(ads, dict(currency="USD"))
        return finish.works(brief(**changes), ads, rule, BRAND, GUIDE)

    def test_a_good_group_of_other_ads_proves_nothing(self):
        cheap = ad(1, [day("50.00", leads=20)], labels={"visual_format": "flat_lay"})
        dear = ad(2, [day("200.00", leads=5)], labels=LABELS)
        said = self.faults([cheap, dear], based_on=["ad-002"], evidence="own_result")
        self.assertEqual(len(said), 1)
        # Not even if the brief is made like that group, but the ad behind it isn't.
        good = ad(
            1, [day("50.00", leads=20)], labels={"visual_format": "step_sequence"}
        )
        early = ad(3, [day("1.00", leads=0)], labels={})
        said = self.faults(
            [good, dear, early], based_on=["ad-003"], evidence="own_result"
        )
        self.assertEqual(len(said), 1)

    def test_too_few_days_prove_nothing(self):
        cheap = ad(1, [day("50.00", leads=20)], labels=LABELS)
        dear = ad(2, [day("200.00", leads=5)], labels=LABELS)
        (said,) = self.faults([cheap, dear], quick=5, evidence="own_result")
        self.assertIn("5 days are too short", said)


class Order(TestCase):
    def test_what_worked_comes_first_and_a_competitor_last(self):
        rows = [
            dict(id="brief-001", evidence="competitor", status="suggested"),
            dict(id="brief-002", status="suggested"),  # From before version 1.6.0.
            dict(id="brief-003", evidence="own_gap", status="suggested"),
            dict(id="brief-004", evidence="own_result", status="suggested"),
            dict(id="brief-005", evidence="research", status="chosen"),
            dict(id="brief-006", evidence="own_result", status="dropped"),
        ]
        self.assertEqual(
            [row["id"][-1] for row in sorted(rows, key=finish.order)],
            ["5", "4", "3", "1", "2", "6"],
        )
