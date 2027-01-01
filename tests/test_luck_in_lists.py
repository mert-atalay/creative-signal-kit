"""Many ads, more luck. Acceptance tests from the docs for stop and more. All fictional.

With ten judged ads or more, the answer says which ones also hold up as the most striking
one of them all. The others are only to watch.
"""

import re
import unittest

import test_ask_ads as asked
from test_ask_ads import running

CLEARLY = dict(stop=r"clearly costs? more", more=r"clearly works? well")


class Luck(asked.Ask):
    usual = asked.Among.usual

    def setUp(self):
        odd = asked.Among().odd
        self.bad, self.lucky = odd(30, "Bad luck", 200, 2), odd(30, "Lucky", 308, 20)
        self.dear = running(40, "60.00", 1, name="Really dear")
        self.great = running(50, "27.00", 5, name="Great")
        self.odd = odd

    def first(self, question, ads, **more):
        """The answer and its first sentence, which a hurried person goes by."""
        found = self.ask(question, ads, asked.SETTINGS | more)
        return found, found["say"].split(". ")[0]

    def week(self, ads, **more):
        """What the note of the week says about money, as one text, and whom it names."""
        found = self.ask("week", ads, asked.SETTINGS | more, today="2026-10-15")
        (line,) = [line for line in found["lines"] if line["key"] == "money"]
        said = " ".join(part["say"] for part in line["parts"])
        return said, [part["name"] for part in line["parts"] if "ad" in part]

    def unknown(self, *ads):
        return [dict(ad, running=None) for ad in ads]

    def test_it_starts_with_ten_judged_ads_with_and_without_a_goal(self):
        early = [running(n, "0.50", 0) for n in range(60, 63)]
        for question, one in (("stop", self.bad), ("more", self.lucky)):
            for goal in ({}, dict(goal="30")):
                with self.subTest(question=question, goal=goal):
                    found, first = self.first(question, [*self.usual[:8], one, *early], **goal)
                    self.assertEqual(len(found["ads"]), 1)
                    self.assertNotIn("clear_among_all", found["ads"][0])
                    self.assertRegex(first, CLEARLY[question])
                    self.assertNotIn("luck alone", found["say"])
                    found, first = self.first(question, [*self.usual[:9], one, *early], **goal)
                    (row,) = found["ads"]
                    sure = row["clear_among_all"]
                    self.assertEqual(bool(re.search(CLEARLY[question], first)), sure)
                    self.assertEqual("luck alone" in found["say"], not sure)
                    self.assertEqual("watch" in found["say"], not sure)

    def test_it_agrees_with_the_note_of_the_week(self):
        for question, ads, goal in (
            ("stop", [self.bad], {}),
            ("stop", [self.bad, self.dear], {}),
            ("stop", [self.bad, self.dear], dict(goal="30")),
            ("stop", [self.dear], dict(goal="40")),
            ("more", [self.lucky], {}),
            ("more", [self.lucky], dict(goal="30")),
            ("more", [self.great], {}),
        ):
            with self.subTest(question=question, ads=len(ads), goal=goal):
                found, _ = self.first(question, [*self.usual, *ads], **goal)
                said, names = self.week([*self.usual, *ads], **goal)
                best = found["ads"][0]
                self.assertIn(best["name"], names)
                clear = dict(stop="Look at this one first", more="could get more money")
                self.assertEqual(clear[question] in said, best["clear_among_all"])

    def test_one_that_holds_up_comes_first_in_both_lists(self):
        weaker = running(20, "27.00", 2, name="Weaker")
        better = self.odd(30, "Better", 308, 26)
        for question, ads in (("stop", [self.bad, self.dear]), ("more", [weaker, better])):
            with self.subTest(question):
                found, _ = self.first(question, [*self.usual[:19], *ads])
                sure = [row["clear_among_all"] for row in found["ads"]]
                self.assertEqual(sure, [True, False])

    def test_ads_that_may_not_run_count_as_in_the_note_of_the_week(self):
        """The note picks out of 22 judged ads. Most of them may not run."""
        ads = [*self.unknown(*self.usual[3:]), *self.usual[:3], self.bad]
        self.assertIn("Nothing is clear enough to stop", self.week(ads)[0])
        self.assertNotRegex(self.first("stop", ads)[0]["say"], CLEARLY["stop"])

    def test_luck_also_counts_for_an_ad_that_may_not_run(self):
        both = [*self.usual, *self.unknown(self.bad)], self.unknown(*self.usual, self.bad)
        for ads in both:
            with self.subTest(len([ad for ad in ads if ad["running"] is None])):
                found, _ = self.first("stop", ads)
                self.assertEqual([r["name"] for r in found["ask_if_running"]], ["Bad luck"])
                self.assertNotRegex(found["say"], "it clearly costs more|Bad luck clearly")

    def test_an_answer_does_not_contradict_itself(self):
        found, first = self.first("stop", [*self.usual, self.bad, self.dear])
        self.assertNotIn("2 of 23 running ads clearly", first)  # Only one of them is clear.
        self.assertLessEqual(found["say"].count(" first."), 1)  # Two ads can't both be first.

    def test_it_says_which_ones_hold_up_also_in_a_long_list(self):
        some = [self.odd(70 + n, f"Bad {n}", 240, 2) for n in range(4)]
        dear = [running(40 + n, "90.00", 1, name=f"Dear {n}") for n in range(2)]
        found, _ = self.first("stop", [*self.usual, *some, *dear])
        sure = [row["name"] for row in found["ads"] if row["clear_among_all"]]
        self.assertEqual(sorted(sure), ["Dear 0", "Dear 1"])
        for name in sure:
            self.assertIn(name, found["say"])


class Sentences(Luck):
    """Four sentences that didn't fit their own numbers."""

    def test_luck_does_not_explain_most_of_the_ads(self):
        """With a goal, nearly all ads can be on one side of it."""
        found, first = self.first("more", [*self.usual, self.dear], goal="40")
        self.assertIn("21 of 22 running ads", first)
        self.assertNotIn("luck alone often makes one", found["say"])
        self.assertIn("about 2 of 22 ads", found["say"])
        self.assertNotIn("so watch them", found["say"])

    def test_a_few_more_ads_than_luck_gives_are_still_only_to_watch(self):
        few = [self.odd(60 + n, f"Lucky {n}", 308, 20) for n in range(3)]
        found, _ = self.first("more", [*self.usual, *few])
        self.assertEqual({row["clear_among_all"] for row in found["ads"]}, {False})
        self.assertIn("luck alone often makes one", found["say"])

    def test_the_only_running_ad_is_one_of_many_that_were_judged(self):
        found, first = self.first("stop", [*self.unknown(*self.usual), self.bad])
        self.assertEqual(
            first, "Your only running ad costs more, but luck alone can explain that"
        )
        self.assertIn("22 ads here have enough numbers, also ones that may not run", found["say"])
        found, _ = self.first("stop", [*self.usual, self.bad])
        self.assertNotIn("may not run", found["say"])

    def test_it_says_which_one_to_ask_about_first(self):
        for ads in (
            self.unknown(*self.usual, self.bad, self.dear),
            [*self.usual, *self.unknown(self.bad, self.dear)],
        ):
            with self.subTest(len([ad for ad in ads if ad["running"] is None])):
                found, _ = self.first("stop", ads)
                asked_ = [(r["name"], r["clear_among_all"]) for r in found["ask_if_running"]]
                self.assertEqual(asked_, [("Really dear", True), ("Bad luck", False)])
                self.assertIn("Really dear clearly costs more", found["say"])
                self.assertNotRegex(found["say"], "Bad luck clearly")

    def test_a_note_never_starts_what_the_answer_only_watches(self):
        start = "Start with the first one"
        for question, one in (("stop", self.bad), ("more", self.lucky)):
            with self.subTest(question):
                found, _ = self.first(question, [*self.usual, one])
                self.assertIn("so watch it", found["say"])
                self.assertNotIn(start, " ".join(found["notes"]))
                found, _ = self.first(question, self.usual)
                self.assertEqual(found["ads"], [])
                self.assertNotIn(start, " ".join(found["notes"]))
        for ads in ([*self.usual, self.dear], [*self.usual[:5], self.dear]):
            self.assertIn(start, " ".join(self.first("stop", ads)[0]["notes"]))


if __name__ == "__main__":
    unittest.main()
