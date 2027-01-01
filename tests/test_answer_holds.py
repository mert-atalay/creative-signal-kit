"""One answer for a pair, and one next step that leads somewhere. All fictional.

An independent tester found six ways in which the answer for a new ad said more than its
readings, or asked for a step that changes nothing.
"""

import json
import unittest

import pottery
import test_new_ad_answer as answers
from draft_case import MUG, MUG_WORDS, VASE
from test_lineup import NEW
from test_silent_picture import SIDES, Silent

ON = ("--sound", "on")
FILM = "ad-004"


class Sound(Silent):
    def test_another_look_with_the_sound_on_keeps_it_open(self):
        """The look has nothing to do with the sound, so one of the two readings is wrong."""
        self.read(NEW, FILM, "different", "different", SIDES["old"])
        self.assertEqual(self.kind_of(), "distinct_concept")
        self.read(NEW, FILM, "similar", "different", SIDES["neither"], sound=ON)
        found = self.answered(NEW)
        self.assertIsNone(found["kind"])
        self.assertIn("sound", found["basis"])
        self.assertIn("with and without the sound", found["test"])
        self.read(NEW, FILM, "different", "different", SIDES["old"], sound=ON)
        self.assertEqual(self.kind_of(), "distinct_concept")

    def test_a_promise_that_only_the_sound_settles_is_settled(self):
        self.read(NEW, FILM, "different", "different", SIDES["neither"])
        self.assertIsNone(self.kind_of())
        gains = SIDES["neither"]
        self.read(NEW, FILM, "different", "different", gains, sound=ON, promise="different")
        self.assertEqual(self.kind_of(), "distinct_concept")


class FewLabels(answers.Twins.__base__):
    """The new ad has its labels, and only three of the twelve ads that ran do.

    Labels name the ads with the same message. Here they can’t, so one ad that somebody
    read says too little for “Distinct concept”.
    """

    def labels(self):
        given = json.loads(self.labelled.read_text("utf8"))
        path = self.home / "labels.json"
        few = {name: given[name] for name in ("ad-002", "ad-005", "ad-007")}
        path.write_text(json.dumps(few), encoding="utf8")
        return path

    def read(self, ad):
        words = ("compare-ads", NEW, ad)
        form = self.run_kit(*words, "--opening-only")["write"]
        form.update(visual="different", promise="different")
        for side in ("left", "right"):
            form[side].update(detail=f"The {side} picture", gain=f"Gain {side}")
        path = self.home / "openings.json"
        path.write_text(json.dumps(form), encoding="utf8")
        self.run_kit(*words, "--openings", path, "--remember")
        return self.run_kit("check-ad", NEW)["different"]

    def test_three_ads_are_read_before_it_is_new(self):
        self.gift()
        for ad in ("ad-002", "ad-005"):
            said = self.read(ad)
            self.assertIsNone(said["kind"])
            self.assertRegex(said["test"], r"^Read it next to ad-\d+ too\. Most of your ads")
        said = self.read("ad-007")
        self.assertEqual(said["kind"], "distinct_concept")
        self.assertIn("3 of your 12 ads", said["read"])


class SamePhoto(Silent):
    def test_it_is_named_also_if_another_ad_gives_the_answer(self):
        seen = self.numbers(MUG)
        self.read(NEW, MUG, "different", "different", SIDES["old"])
        self.read(NEW, VASE, "different", "same", SIDES["both"])
        found = self.answered(NEW)
        self.assertEqual(found["kind"], "visual_refresh")
        self.assertEqual([row["ad"] for row in found["like"]], [VASE])
        self.assertIn("Look at both pictures again, next to “Mug”", found["todo"])
        self.see_all()
        self.assertNotIn("Look at both pictures again", self.answered(NEW)["todo"])
        self.see_all(same_photo=seen)
        self.assertIn("Look at both pictures again", self.answered(NEW)["todo"])

    def test_two_readers_who_see_another_look_settle_it(self):
        """The same photo in another treatment can be a new look, and both can be right."""
        self.numbers(MUG)
        self.read(NEW, MUG, "different", "different", SIDES["old"])
        found = self.answered(NEW)
        self.assertIsNone(found["kind"])
        self.assertIn("second reader", found["test"])
        form = self.run_kit("compare-ads", NEW, MUG, "--opening-only")
        self.assertIn("first", form["same_photo"])
        second = ("different", SIDES["old"])
        self.read(NEW, MUG, "different", "different", SIDES["old"], *second)
        found = self.answered(NEW)
        self.assertEqual(found["kind"], "distinct_concept")
        self.assertIn("The same photo as “Mug”", " ".join(found["why"]))

    def test_the_form_of_another_pair_says_nothing_about_it(self):
        self.numbers(MUG)
        form = self.run_kit("compare-ads", NEW, VASE, "--opening-only")
        self.assertNotIn("same_photo", form)


class TwoNewAds(Silent):
    def setUp(self):
        super().setUp()
        self.other = self.add(self.plain("plate.png", "#8FA98F"), "A plate for two")
        # A new ad is only new next to the loaded ones, so somebody read one of those.
        self.read(NEW, VASE, "different", "different", SIDES["old"])

    def both(self, look):
        """Only new-001 shows its promise. The card of each, and the row of the pair."""
        self.read(NEW, self.other, look, "different", SIDES["old"])
        pair = self.page_data()["fresh_pairs"]
        ((ads, says),) = [(row["ads"], row["says"]) for row in pair["rows"]]
        self.assertEqual(ads, [NEW, self.other])
        return [self.kind_of(), self.kind_of(self.other)], says

    def test_the_pair_says_which_one_has_to_show_its_promise(self):
        for look, kinds, start in (
            ("similar", ["message_variation", "close_variation"], "Close variation"),
            ("different", ["distinct_concept", None], "Open"),
        ):
            with self.subTest(look):
                found, says = self.both(look)
                self.assertEqual(found, kinds)
                self.assertTrue(says.startswith(start), says)
                self.assertIn(f"until {self.other} shows its promise at once", says)

    def test_a_pair_with_one_answer_needs_no_more_words(self):
        self.read(NEW, self.other, "similar", "different", SIDES["both"])
        (row,) = self.page_data()["fresh_pairs"]["rows"]
        self.assertEqual(row["says"], "Close variation")


class NextStep(Silent):
    def test_an_ad_that_nobody_may_open_needs_something_else_than_a_reader(self):
        self.one_ad(pottery.MUG, Permission="no")
        new = self.add(pottery.EXAMPLE / "new-ads/vase-new.png", *MUG_WORDS)
        self.see_all(new)
        self.assertIn(MUG, self.check(new)["found_by"]["same_words"])
        self.read(new, VASE, "different", "different", SIDES["old"])
        found = self.answered(new)
        self.assertIsNone(found["kind"])
        self.assertNotIn(f"Read it next to {MUG}", found["test"])
        self.assertIn("may use", found["test"])
        self.one_ad(pottery.MUG, Permission="yes")
        self.assertIn(f"Read it next to {MUG}", self.answered(new)["test"])

    def test_a_close_ad_that_nobody_read_comes_before_another_picture(self):
        """First find out what is there. Changing the picture costs more."""
        self.numbers(VASE)
        self.read(NEW, MUG, "different", "different", SIDES["new"])
        self.assertIn(f"Read it next to {VASE}", self.answered(NEW)["test"])
        self.read(NEW, VASE, "different", "same", SIDES["both"], "different", SIDES["both"])
        self.assertEqual(self.kind_of(), "visual_refresh")
        self.assertIn("Show the promise", self.answered(NEW)["todo"])


if __name__ == "__main__":
    unittest.main()
