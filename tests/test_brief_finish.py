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


STEP = {"visual_format": "step_sequence"}


def working(*numbers, labels=STEP, **more):
    """Ads that clearly work well. Five with one label make it worth a test."""
    return [ad(n, [day("400.00", leads=80)], labels=labels, **more) for n in numbers]


def others(*numbers):
    """Ads without a label that clearly cost more."""
    return [ad(n, [day("600.00", leads=5)]) for n in numbers]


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
        """Its middle gives no goal since 1.7.0, because plays aren't people who stay."""
        films = [film(n, 300, 100, ms=12_000, seen=1000) for n in range(1, 5)]
        found = line(films, format="video", judge_by="stop")
        self.assertEqual(found["good"], "36.00% or more. Your usual is 30.00%.")
        self.assertIn("3 seconds", found["measure"])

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
        (said,) = self.faults(Line.ads, judge_by="stop")
        self.assertIn("Only a video", said)
        self.assertEqual(self.faults(Line.ads, judge_by="stop", format="video"), [])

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
        self.assertIn("A result in your other ads cost USD 2.50", said)
        self.assertNotIn("Your average is USD 10.00", said)
        self.assertIn("own_gap, research, competitor", said)

    def test_a_group_that_works_does_not_speak_for_an_ad_that_costs_more(self):
        dear = ad(2, [day("200.00", leads=5)], labels=STEP)
        early = ad(3, [day("20.00", leads=2)], labels=STEP)
        ads = [dear, early, *working(*range(11, 16)), *others(*range(21, 27))]
        own = dict(evidence="own_result")
        self.assertTrue(self.faults(ads, based_on=["ad-002"], **own))
        self.assertTrue(self.faults(ads, based_on=["ad-003", "ad-002"], **own))
        # Too early to say, but the ads made like it are worth a test.
        self.assertEqual(self.faults(ads, based_on=["ad-003"], **own), [])
        # With four of them, one fewer than it takes, nobody knows that.
        few = [one for one in ads if one["ad"] not in ("ad-002", "ad-011")]
        self.assertTrue(self.faults(few, based_on=["ad-003"], **own))

    def test_withheld_ad_needs_another_contributor_for_group_support(self):
        paid = lambda n: ad(n, [day("100", leads=10)] * 10, labels=STEP)
        first = ad(1, [day("200", leads=14)] + [day("0", leads=0)] * 9, labels=STEP)
        ads = [first, *map(paid, (4, 5, 6))]
        ads += [ad(n, [day("600", leads=30)] * 10) for n in (2, 7, 8, 9, 10)]
        for days in ([], [day("0", leads=0)] * 10, [day("5", leads=None)] * 10):
            with self.subTest(days=len(days)):
                held = [*ads, ad(3, days, labels=STEP)]
                self.assertIsNone(self.works(held, evidence="own_result"))
        found = self.works([*ads, paid(3)], evidence="own_result")
        self.assertIn("5 ads with Step sequence", found)

    def test_changed_goal_or_peers_do_not_blame_the_new_rule(self):
        first = ad(1, [day("100", leads=10)] * 10)
        before = [first, ad(2, [day("300", leads=10)] * 10)]
        new = [first, ad(2, [day("50", leads=10)] * 10)]
        common = dict(currency="USD", minimum="200")
        own = brief(evidence="own_result", judge_by="result")
        for ads, old, now in (
            (new, common, common),
            (before, dict(common, goal="20"), dict(common, goal="6")),
        ):
            old_rule = status.rule(before, old)
            was = finish.line(own, before, old_rule) | finish.support(
                own, before, old_rule, BRAND, GUIDE
            )
            messages = finish.since(
                dict(own, finish=was), ads, status.rule(ads, now), now, BRAND, GUIDE
            )
            self.assertTrue(messages)
            self.assertNotIn("stricter", " ".join(messages))

    def test_old_proof_with_same_money_can_fall_short(self):
        first = ad(1, [day("200", leads=14)] + [day("0", leads=0)] * 9)
        ads = [first, ad(2, [day("600", leads=30)] * 10)]
        settings = dict(currency="USD")
        rule = status.rule(ads, settings)
        own = brief(evidence="own_result", judge_by="result")
        row = status.total([first["versions"][0]["sums"]])
        for selected in (
            dict(kind="revision", ad="ad-001", version=1),
            dict(
                kind="group",
                axis="visual_format",
                value="step_sequence",
                revisions=["ad-001-v1"],
            ),
        ):
            was = finish.line(own, ads, rule) | finish._supported(
                "Earlier evidence.", selected, row
            )
            messages = finish.since(
                dict(own, finish=was), ads, rule, settings, BRAND, GUIDE
            )
            self.assertIn("stricter", " ".join(messages))
            self.assertNotIn("numbers of these days are different", " ".join(messages))

    def test_the_page_says_what_works(self):
        """Not only that something does. The number is there to check."""
        early = ad(3, [day("20.00", leads=2)], labels=STEP)
        ads = [early, *working(4, name="Three pots"), *working(*range(11, 15))]
        ads += others(5, *range(21, 25))
        own = dict(evidence="own_result")
        found = lambda *names: self.works(ads, based_on=list(names), **own)
        self.assertEqual(found("ad-004"), "Three pots: USD 5.00 per result.")
        self.assertEqual(
            found("ad-003"),
            "6 ads with Step sequence (Visual formats). 5 of the 5 ads with this that can"
            " be compared are in the cheaper half of your ads. Meta chose who saw them, so"
            " test it. Together: USD 5.02 per result.",
        )
        self.assertIsNone(found("ad-005"))
        self.assertIsNone(self.works(ads, based_on=["ad-004"], evidence="own_gap"))

    def works(self, ads, **changes):
        rule = status.rule(ads, dict(currency="USD"))
        return finish.works(brief(**changes), ads, rule, BRAND, GUIDE)

    def test_a_good_group_of_other_ads_proves_nothing(self):
        dear = ad(2, [day("200.00", leads=5)], labels=LABELS)
        own = dict(evidence="own_result")
        flat = working(*range(11, 16), labels={"visual_format": "flat_lay"})
        ads = [*flat, dear, *others(*range(21, 25))]
        self.assertEqual(len(self.faults(ads, based_on=["ad-002"], **own)), 1)
        # Not even if the brief is made like that group, but the ad behind it isn't.
        early = lambda labels: ad(3, [day("1.00", leads=0)], labels=labels)
        ads = [*working(*range(11, 16)), dear, *others(*range(21, 25))]
        said = self.faults([*ads, early({})], based_on=["ad-003"], **own)
        self.assertEqual(len(said), 1)
        # With the label of the group, the same ad gets its support.
        self.assertEqual(
            self.faults([*ads, early(STEP)], based_on=["ad-003"], **own), []
        )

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
