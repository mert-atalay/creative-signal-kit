"""A picture without words shows no promise. Acceptance tests from the docs. All fictional.

A reader says so with an unclear promise and no gain on that side. With a gain on both
sides, the same unclear promise means that the reader couldn't decide.
"""

import copy
import re
import unittest
from itertools import product
from unittest.mock import patch

import pottery
import test_new_ad_answer as answers
from draft_case import BOWL, MUG, VASE
from src.creative_signal.pair_review import opening_history
from test_draft_answer import CLASSES
from test_lineup import NEW, Sheets

SHOWS, SILENT = "A day out with clay", None
# What the new ad and the other ad show at once.
SIDES = dict(
    new=(SILENT, SHOWS), old=(SHOWS, SILENT), both=(SILENT,) * 2, neither=(SHOWS,) * 2
)


def wanted(look, whole, silent):
    """The class that the docs promise for an unclear promise in the openings."""
    if "unclear" in (look, whole) or silent == "neither":
        return None
    if whole == "same":
        return "close_variation" if look == "similar" else "visual_refresh"
    if silent == "old":
        return "message_variation" if look == "similar" else "distinct_concept"
    return "close_variation" if look == "similar" else None


class Silent(Sheets):
    def read(self, new, old, look, whole, gains, *second, swap=False, sound=(), **more):
        """Both readings of one pair, saved. `second` is the look and gains of another."""
        pair = (old, new) if swap else (new, old)
        form = self.run_kit("compare-ads", *pair, "--opening-only", *sound)

        def one(look, gains, promise="unclear"):
            reply = dict(code=form["code"], visual=look, promise=promise)
            for side, gain in zip(("left", "right"), gains[::-1] if swap else gains):
                reply[side] = self._seen(form, side, detail="Clay on a wheel", gain=gain)
            return reply

        first = one(look, gains, **more)
        reply = [dict(first=first, second=one(*second))] if second else first
        self.whole(*pair, whole, "different", remember=False)
        words = ("--review", self.reply, "--openings", self._save("both.json", reply))
        return self.run_kit("compare-ads", *pair, *words, *sound, "--remember")

    def kind_of(self, ident=NEW):
        return self.answered(ident)["kind"]

    def see_all(self, ident=NEW, **seen):
        return self.looked(self.sheets(ident), ident, **seen)

    def numbers(self, ad):
        """Which number on the sheets is the picture of this ad, and a note on it."""
        for n in range(1, self.sheets()["pictures"] + 1):
            row = [dict(n=n, detail="The same cup")]
            if ad in self.see_all(same_photo=row)["found_by"]["same_photo"]:
                return row
        self.fail(f"{ad} is on no sheet")


class OnePair(Silent):
    def test_each_mix_of_look_promise_and_silent_side_in_both_orders(self):
        looks, whole = ("similar", "different", "unclear"), ("same", "different", "unclear")
        for swap, look, says, silent in product((False, True), looks, whole, SIDES):
            with self.subTest(look=look, whole=says, silent=silent, swap=swap):
                self.read(NEW, MUG, look, says, SIDES[silent], swap=swap)
                self.assertEqual(self.kind_of(), wanted(look, says, silent))
                (row,) = opening_history(self.workspace)
                self.assertEqual(row["reading"]["kind"], self.kind_of())

    def test_openings_with_a_clear_promise_work_as_before(self):
        self.read(NEW, MUG, "different", "different", SIDES["old"], promise="different")
        self.assertIsNone(self.kind_of())  # That form contradicts itself.
        for (look, promise), (kind, _) in CLASSES.items():
            with self.subTest(look=look, promise=promise):
                self.read(NEW, MUG, look, "different", SIDES["neither"], promise=promise)
                self.assertEqual(self.kind_of(), kind)

    def test_two_readers_settle_it_only_if_they_agree(self):
        for name, one, two, kind in (
            ("both say so", ("different", "old"), ("different", "old"), "distinct_concept"),
            ("another look", ("different", "old"), ("similar", "old"), None),
            ("one couldn’t decide", ("different", "old"), ("different", "neither"), None),
            ("the other side", ("different", "old"), ("different", "new"), None),
            ("if the new one shows it", ("different", "old"), ("different", "both"), None),
            ("the same, swapped", ("different", "both"), ("different", "old"), None),
        ):
            with self.subTest(name):
                second = (two[0], SIDES[two[1]])
                self.read(NEW, MUG, one[0], "different", SIDES[one[1]], *second)
                self.assertEqual(self.kind_of(), kind)

    def test_the_answer_is_kept_with_its_reason(self):
        self.read(NEW, MUG, "different", "same", SIDES["both"])
        (row,) = self.kept()["decisions"]
        self.assertEqual((row["kind"], row["like"]), ("visual_refresh", [MUG]))
        self.assertIn("whole ads promise the same", row["basis"])

    def test_a_picture_that_waits_for_its_promise_has_a_next_step(self):
        """Both were read, so reading them once more can't be the way out."""
        other = self.add(self.plain("plate.png", "#8FA98F"), "A plate for two")
        self.see_all()
        for ad, silent in ((MUG, "new"), (MUG, "old"), (other, "old")):
            with self.subTest(ad=ad, silent=silent):
                self.read(NEW, ad, "different", "different", SIDES[silent])
                step = self.answered(NEW)["test"]
                self.assertTrue(step and "Read the opening next to" not in step, step)


class OtherPairs(Silent):
    def test_two_new_ads_or_two_that_ran(self):
        other = self.add(self.plain("plate.png", "#8FA98F"), "A plate for two")
        for look, whole, silent, kind in (
            ("similar", "same", "both", "close_variation"),
            ("different", "same", "old", "visual_refresh"),
            ("similar", "different", "both", "close_variation"),
            ("different", "different", "both", None),
        ):
            with self.subTest(look=look, whole=whole, silent=silent):
                self.read(MUG, VASE, look, whole, SIDES[silent])
                self.read(NEW, other, look, whole, SIDES[silent])
                self.assertEqual([self.kind_of(), self.kind_of(other)], [kind] * 2)
                data = self.page_data()
                both, rows = data["fresh_pairs"], data["opening_comparisons"]
                self.assertEqual([row["reading"]["kind"] for row in rows], [kind] * 2)
                self.assertEqual(both["read"], int(bool(kind)))
                self.assertEqual(both["groups"], 1 if kind == "close_variation" else 2)

    def test_it_never_says_that_no_picture_shows_the_promise_when_one_does(self):
        """Two new ads, or two that ran. Nobody can call one of them “the new one”."""
        other = self.add(self.plain("plate.png", "#8FA98F"), "A plate for two")
        both = ((NEW, other), (MUG, VASE))
        for (one, two), look in product(both, ("similar", "different")):
            with self.subTest(pair=(one, two), look=look):
                self.read(one, two, look, "different", SIDES["old"])
                rows = opening_history(self.workspace)
                (row,) = [r["reading"] for r in rows if r["left"] == one]
                self.assertNotIn("no picture shows", row["basis"])
                self.assertNotIn("picture of the new one doesn’t", row["basis"])

    def test_with_and_without_sound_the_closer_class_counts(self):
        self.read(NEW, "ad-004", "different", "different", SIDES["old"])
        self.assertEqual(self.kind_of(), "distinct_concept")
        on = ("--sound", "on")
        self.read(NEW, "ad-004", "similar", "different", SIDES["old"], sound=on)
        self.assertEqual(self.kind_of(), "message_variation")

    def test_a_video_that_was_read_with_the_sound_on_was_heard(self):
        film = self.home / "again.mp4"
        (ran,) = self.ads.glob("media/*.mp4")
        film.write_bytes(ran.read_bytes() + pottery.SAVED_AGAIN)
        with patch("src.creative_signal.film.has_sound", lambda path: True):
            new = self.add(film, "A film with a voice")
            for other in (BOWL, VASE):  # Without labels, three read ads are needed.
                self.read(new, other, "different", "different", SIDES["neither"],
                          sound=("--sound", "on"), promise="different")
            for more in (dict(promise="different"), {}):
                with self.subTest(more):
                    gains, on = SIDES["neither" if more else "old"], ("--sound", "on")
                    self.read(new, MUG, "different", "different", gains, sound=on, **more)
                    found = self.answered(new)
                    self.assertEqual(found["unseen"], [])
                    self.assertEqual(found["kind"], "distinct_concept")


class ManyAds(Silent):
    closest = None

    def setUp(self):
        super().setUp()
        self.closest = self.numbers(MUG)

    def see_all(self, ident=NEW, **seen):
        """The whole answer: it also says which ad comes closest, as the docs ask for."""
        if not self.closest:
            return super().see_all(ident, **seen)  # Only looks for the number of an ad.
        found = super().see_all(ident, **seen, comes_close=self.closest)
        self.assertEqual(found["found_by"]["comes_close"], [MUG])
        return found

    def test_the_same_photo_and_a_new_look_need_another_look(self):
        seen = self.numbers(MUG)
        for whole, silent in (("different", "old"), ("same", "both")):
            with self.subTest(whole):
                self.see_all(same_photo=seen)
                self.read(NEW, MUG, "different", whole, SIDES[silent])
                found = self.answered(NEW)
                self.assertIsNone(found["kind"])
                self.assertIn("Look at both pictures again", found["test"])
                self.see_all()
                self.assertEqual(self.kind_of(), wanted("different", whole, silent))

    def test_ads_read_only_as_a_whole_do_not_hold_a_settled_promise_back(self):
        self.read(NEW, MUG, "different", "different", SIDES["old"])
        self.whole(NEW, VASE, "different", "different")
        self.assertIsNone(self.kind_of())  # Nobody looked at all the pictures yet.
        self.see_all()
        for ad in (BOWL, "ad-002", "ad-005"):
            self.whole(NEW, ad, "different", "different")
        self.assertEqual(self.kind_of(), "distinct_concept")
        self.read(NEW, BOWL, "different", "different", SIDES["neither"])
        self.assertIsNone(self.kind_of())  # A reader of these openings couldn't decide.

    def test_an_ad_that_is_close_in_some_way_still_holds_it_back(self):
        seen = self.numbers(VASE)
        self.read(NEW, MUG, "different", "different", SIDES["old"])
        for whole, photo, kind in (
            (("different", "different"), seen, None),
            (("different", "same"), [], None),
            (("unclear", "different"), [], None),
            (("same", "different"), [], "visual_refresh"),
            (("different", "different"), [], "distinct_concept"),
        ):
            with self.subTest(whole=whole, photo=bool(photo)):
                self.see_all(same_photo=photo)
                self.whole(NEW, VASE, *whole, why=f"Photo {bool(photo)}")
                self.assertEqual(self.kind_of(), kind)

    def open_labels(self):
        """The gift ad again, now without the labels that name its message."""
        code = self.check(NEW, "--to-label")["to_label"][0]["code"]
        labels = copy.deepcopy(answers.OF_GIFT)
        for axis in ("need", "intended_audience", "angle"):
            labels["axes"].pop(axis)
        labels.update(segments=[dict(part=1, tags={})], code=code)
        path = self._save("labels.json", {NEW: labels})
        self.check(NEW, "--labels", path, "--assistant", "example")
        self.see_all()

    def test_open_labels_need_three_ads(self):
        self.open_labels()
        for ad in (MUG, VASE, BOWL):
            self.assertIsNone(self.kind_of(), ad)
            self.assertIn("Read it next to ad-", self.answered(NEW)["test"])
            self.read(NEW, ad, "different", "different", SIDES["old"])
        self.assertEqual(self.kind_of(), "distinct_concept")

    def test_each_ad_it_names_for_open_labels_can_be_read(self):
        """The studio has an ad without its picture. Another one may not be used."""
        self.one_ad(11, Permission="no")
        self.open_labels()
        for _ in range(3):
            (ad,) = re.findall(r"next to (ad-\d+)", self.answered(NEW)["test"])
            self.read(NEW, ad, "different", "different", SIDES["old"])
        self.assertEqual(self.kind_of(), "distinct_concept")

    def test_two_versions_of_one_ad_are_not_two_ads(self):
        self.open_labels()
        for ad in ("ad-001", "ad-001-v2", MUG):
            self.read(NEW, ad, "different", "different", SIDES["old"])
        self.assertIn("2 of your 12 ads", self.answered(NEW)["read"])
        self.assertIsNone(self.kind_of())


if __name__ == "__main__":
    unittest.main()
