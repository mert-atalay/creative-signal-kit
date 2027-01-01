"""One verdict, one set of words: with a goal or without, for an ad or for a version."""

import re
from decimal import Decimal
from itertools import product
from unittest import TestCase

from pottery import BOOKINGS, DOOR, SPEND, Studio, of
from src.creative_signal import ad_groups as groups
from src.creative_signal import ad_questions as questions
from src.creative_signal import ad_status as status
from test_ad_groups import BRAND, GUIDE, ad, day

SETTINGS = dict(currency="USD", result=dict(name="Leads"))
# What a day costs and brings, for each verdict. Ten dollars is the average and the goal.
DAYS = dict(
    good=("20.00", 4),
    tied=("20.00", 2),
    usual=("100.00", 10),
    near=("110.00", 10),  # 11 for a result: above the goal, but less than 20%.
    open=("22.00", 2),  # The same cost, without enough results to say it is usual.
    costly=("20.00", 1),
    nothing=("20.00", 0),
    early=("0.10", 0),
)


def week(first, spend, leads):
    return {f"2026-10-{first + k:02d}": day(spend=spend, leads=leads) for k in range(7)}


def edited(first, second, running=True):
    """An ad that had one version for a week, and has another one since."""
    old, new = week(1, *DAYS[first]), week(8, *DAYS[second])
    found = ad(1, [], daily=old | new, running=running, name="Door")
    (one,) = found["versions"]
    two = dict(one, n=2, name="ad-001-v2", on=list(new), days=7, maybe=[])
    two["sums"] = groups.sums(new.values())
    one.update(on=list(old), days=7, sums=groups.sums(old.values()), maybe=[])
    found["versions"].append(two)
    return found


def others():
    """Enough other ads that a result costs 10 on average, whatever Door does."""
    fine = week(1, "2000.00", 200) | week(8, "2000.00", 200)
    return [ad(n, [], daily=fine, name=f"Ad number {n}") for n in (2, 3)]


WORDS = {
    "Works well": "works well",
    "About average": "is about average",
    "Near your goal": "is near your goal",
    "Costs more": "costs more",
    "Too early to say": "is too early to judge",
    "Not clear yet": "isn’t clear yet",
}


class Words(TestCase):
    def test_every_verdict_has_words_with_a_goal_and_without(self):
        for goal, middle in (({}, "About average"), ({"goal": "10"}, "Near your goal")):
            rule = status.rule(others(), SETTINGS | goal)
            for key, name in (status.NAMES | {"usual": middle}).items():
                self.assertEqual(status.verdict(key, rule), WORDS[name])

    def test_every_pair_of_versions_gets_an_answer_that_fits_its_status(self):
        for first, second, running, goal in product(
            DAYS, DAYS, (True, False, None), ({}, {"goal": "10"})
        ):
            ads = [edited(first, second, running), *others()]
            ask = lambda question, **choice: questions.answer(
                question, ads, SETTINGS | goal, BRAND, GUIDE, **choice
            )
            with self.subTest(first=first, second=second, running=running, goal=goal):
                found = ask("ad", ad="Door")
                now = found["versions"][-1]
                self.assertEqual(now["ad"], "ad-001-v2")
                about = re.search(
                    r" The (?:last |newest )?version(.*?)\. (.*)", found["say"]
                )
                if now["status"] == found["ad"]["status"]:
                    self.assertIsNone(about)
                else:
                    self.fits(about[1], now["status"])
                    self.assertIn(now["why"], about[2])
                    # Without a status in the files, nobody knows that it runs.
                    self.assertEqual("runs now" in about[1], running is True)
                self.assertEqual(
                    ask("ad", ad="ad-001-v2")["ad"]["status"], now["status"]
                )
                for question in ("stop", "more"):
                    said = ask(question)["say"]
                    if about := re.search(
                        r"but the version that runs now(.*?)\.", said
                    ):
                        self.assertTrue(running)
                        self.fits(about[1], now["status"])

    def fits(self, said, name):
        self.assertEqual(re.sub("^ that runs now", "", said).strip(), WORDS[name])


class Goal(Studio):
    def test_a_version_over_the_goal_can_still_be_uncertain(self):
        self.load()
        self.run_kit("good-cost", "9.00")
        found = self.ask("ad", "--ad", "Door")
        self.assertEqual(found["ad"]["status"], "Costs more")
        self.assertEqual(found["versions"][-1]["status"], "Not clear yet")
        self.assertIn("The version that runs now isn’t clear yet.", found["say"])
        stop = self.ask("stop")
        self.assertIn("ad-001-v2", [r["ad"] for r in stop["leaning"]])
        self.assertNotIn("ad-001-v2", [r["ad"] for r in stop["ads"]])

    def test_a_version_near_the_goal_stands_next_to_a_dear_ad(self):
        """Double the sample, keeping costs of 11.35 overall and 10.67 for version 2."""

        def double(row):
            row[BOOKINGS] = str(2 * int(row[BOOKINGS]))
            row[SPEND] = str(2 * Decimal(row[SPEND]))

        self.results(double, lambda row: of(row, DOOR))
        self.load()
        self.run_kit("good-cost", "9.00")
        found = self.ask("ad", "--ad", "Door")
        self.assertEqual(found["ad"]["status"], "Costs more")
        self.assertIn("A result cost USD 11.35.", found["say"])
        self.assertIn("The version that runs now is near your goal.", found["say"])
        self.assertIn("A result cost USD 10.67. Your goal is USD 9.00.", found["say"])
        self.assertEqual(found["versions"][-1]["status"], "Near your goal")
        said = self.ask("stop")["say"]
        self.assertIn("Door cost more before, but the version that runs now", said)
        self.assertIn("is near your goal.", said)
        self.assertNotIn("average", said)
