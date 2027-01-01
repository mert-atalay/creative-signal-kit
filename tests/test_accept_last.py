"""Acceptance tests for the last fixes of 1.8.0. All made up.

They hold the kit to what CHANGELOG.md, the docs and its own page say. Somebody who didn’t
write the fixes wrote them, and 14 of them failed at first.
"""

import unittest

import films
import pottery
import test_offers_as_sold
from draft_case import MUG_WORDS, Draft
from test_first_labels import Careful
from test_offer_said_twice import amount, sale
from test_offers_now import Loaded, offer

OFF = amount("saving", "20%")


def aside(text, line, *more, own=None, condition=None):
    """An offer of 20% whose label put this line under not_terms."""
    terms = [amount("saving", "%20") if "%20" in text else OFF, *more]
    return sale(*terms, text=text, line=own or "ZUR BOX", not_terms=("ZUR BOX", line),
                condition=condition)


class OwnSentence(unittest.TestCase):
    """CHANGELOG: “If a label sets words of the offer’s own sentence aside, a person is asked
    and the question names the words.” It has no list of words for which that is true."""

    def asks(self, *rows):
        for text, part, *more in rows:
            with self.subTest(text, part=part):
                found = aside(text, part, *more)
                self.assertTrue(found["doubt"], "The offer counts without its limit.")
                self.assertIn(part, found["doubt"])

    def test_without_a_sign_in_front_any_words_are_asked_about(self):
        self.asks(
            ("Save 20% for new guests only.", "for new guests only"),
            ("Ahorra 20% solo para socios.", "solo para socios"),
            ("Bespaar 20% tot zondag.", "tot zondag"),
        )

    def test_behind_a_colon_or_a_new_line(self):
        """There, words outside a fixed list were lost in silence."""
        self.asks(
            ("Save 20%: new guests only.", "new guests only"),
            ("Save 20%: one per home.", "one per home"),
            ("Save 20%\nas a new guest.", "as a new guest"),
            ("Spare 20%: für neue Gäste.", "für neue Gäste"),
            ("Économisez 20% : en magasin.", "en magasin"),
            ("Économisez 20% : jusqu’à dimanche.", "jusqu’à dimanche"),
            ("Ahorra 20%: solo socios.", "solo socios"),
            ("Ahorra 20%: hasta el domingo.", "hasta el domingo"),
            ("Risparmia 20%: fino a domenica.", "fino a domenica"),
            ("Economize 20%: até domingo.", "até domingo"),
            ("Bespaar 20%: alleen leden.", "alleen leden"),
            ("%20 indirim: stoklarla sınırlı.", "stoklarla sınırlı"),
        )

    def test_a_gift_behind_a_colon(self):
        """“Mugs are free for members only.” is asked about."""
        for text in ("Mugs are free for members only.", "Mugs: free for members only."):
            with self.subTest(text):
                found = sale(text=text, line="ZUR BOX", value="gift", condition=None,
                             not_terms=("ZUR BOX", "free for members only"))
                self.assertTrue(found["doubt"])

    def test_one_word(self):
        """No list of words has all of these."""
        date = [amount("context", "5/1"), amount("context", "5/12")]
        self.asks(
            ("Locals save 20%.", "Locals"),
            ("Schüler sparen 20%.", "Schüler"),
            ("Spare 20% montags.", "montags"),
            ("Économisez 20% dimanche.", "dimanche"),
            ("Ahorra 20% hoy.", "hoy"),
            ("Risparmia 20% oggi.", "oggi"),
            ("Economize 20% hoje.", "hoje"),
            ("Bespaar 20% vandaag.", "vandaag"),
            ("Bugün %20 indirim.", "Bugün"),
            ("Üyelere %20 indirim.", "Üyelere"),
        )
        found = aside("Save 20% from 5/1 until 5/12.", "from 5/1", *date, condition="until 5/12")
        self.assertTrue(found["doubt"], "The first day is lost.")


class WithCommands(Loaded):
    """The same with the commands, as an assistant saves it."""

    posts = (
        "Your first class is free for new guests only.",
        "Your first class is free: new guests only.",
    )

    def saved(self, name, post, line):
        tag = offer(full_sentence=post, ending="complete", not_terms=["Kiln Leaf", "Learn more", line])
        self.save({name: tag})
        return self.state(name)

    def test_without_a_colon(self):
        self.assertEqual(self.saved("ad-001", self.posts[0], "for new guests only"), "check")

    def test_behind_a_colon(self):
        """The free class counted for everybody, and nobody was asked."""
        self.assertEqual(self.saved("ad-002", self.posts[1], "new guests only"), "check")


class Repeated(unittest.TestCase):
    """docs/vision.md: “The same goes for a line that says the offer again with something more.”"""

    LIMIT = "*Free mugs go into the first box only."

    def told(self, line):
        return test_offers_as_sold.Footnotes().picture(
            "GET 10 FREE MUGS*", amount("quantity", "10 FREE MUGS*", "art"),
            condition=self.LIMIT, notes=[self.LIMIT], aside=[line],
        )["doubt"]

    def test_the_same_condition_with_another_star_needs_no_question(self):
        self.assertIsNone(self.told("**Free mugs go into the first box only."))

    def test_with_something_more_and_no_star_it_is_asked_about(self):
        self.assertTrue(self.told("Free mugs go into the first box only, until Sunday."))

    def test_with_something_more_and_a_star(self):
        """Every limit behind the repeated condition was lost in silence.

        `_aside` took the known condition out, and then still found “free” in the whole line.
        """
        for more in (", until Sunday.", " for members.", " with any order over $50."):
            with self.subTest(more):
                self.assertTrue(self.told(f"*{self.LIMIT[:-1]}{more}"))


class PlainPrice(unittest.TestCase):
    """“Nur 12 €” is what something costs, and no limit of “Save 20% on mugs”."""

    def quiet(self, *lines):
        for line in lines:
            with self.subTest(line):
                self.assertIsNone(aside("Save 20% on mugs.", line, own=line)["doubt"])

    def test_these_are_quiet(self):
        self.quiet("Only $12", "Nur 12 €", "Solo 50 €", "Apenas 50 €", "Kurse ab 50 €")

    def test_the_same_in_other_words(self):
        """These were one question too many."""
        self.quiet("Nur noch 12 €", "Seulement 50 €", "Sadece 500 TL", "Yalnızca 500 TL")


class AnotherOffer(Draft):
    """docs/many-ads.md: `check-ad` shows “an offer that differs from the one in the closest ad”."""

    def look(self, near, new):
        self.one_ad(7, Headline=near[0], Post_text=near[1])
        found = self.check(self.add(self.loaded("mug.png"), *new))["claims"]["look"]
        return [row["words"] for row in found if row["about"].startswith("Another offer")]

    def test_the_price_of_something_else_in_both_is_quiet(self):
        both = ("10 free mugs", MUG_WORDS[1])
        self.assertEqual(self.look(both, ("Get 10 free mugs", MUG_WORDS[1])), [])

    def test_a_price_or_a_minimum_that_only_the_new_ad_has(self):
        """One shared “free” or “20%” hid each new price."""
        for near, new in (
            (("10 free mugs", "Every box has them."), ("10 free mugs for $90", "Every box has them.")),
            (("Save 20% on mugs", "Every box."), ("Save 20% on mugs", "Minimum order $50.")),
            (("Free delivery", "Mugs for you."), ("Free delivery", "Mugs now $15 instead of $30.")),
        ):
            with self.subTest(new):
                self.assertTrue(self.look(near, new))


class StartAlike(pottery.Studio):
    """Door was a picture until October 18. Its video starts like the one of Apron."""

    BEFORE = ("--from", "2026-10-05", "--to", "2026-10-11")

    def films(self, *changes):
        films.stand_in(self, ffmpeg=True)
        media = self.ads / "media"
        for name, *scenes in changes:
            films.video(media, name, *scenes)

    def files(self, **names):
        """Other files for the two versions of Door, and for Apron, Seat and Two clays."""
        place = dict(old=(1, 0), new=(1, 1), apron=(2, 0), seat=(5, 0), clays=(6, 0))

        def change(rows):
            for key, file in names.items():
                n, version = place[key]
                [row for row in rows if pottery.of(row, n)][version]["Files"] = file

        self.edit("ads.csv", change)
        self.load()

    def pairs(self, *choice):
        found = self.ask("alike", *choice).get("same_start", [])
        return [[ad["ad"] for ad in pair["ads"]] for pair in found]

    def setUp(self):
        super().setUp()
        self.films(
            ("one", [0, "bowl"], [3500, "ten cups"]), ("two", [0, "bowl"], [3500, "a shelf"]),
            ("three", [0, "kiln"]), ("four", [0, "kiln"], [3500, "a door"]),
        )

    def test_days_before_the_video_ran(self):
        """`same_start` takes the version of those days, as `same_picture` does."""
        self.files(new="one.mp4", apron="two.mp4")
        self.run_kit("check-ad", "ad-002", "--in-order")
        self.assertEqual(self.pairs(), [["ad-001", "ad-002"]])
        self.assertEqual(self.pairs(*self.BEFORE), [])

    def test_days_when_the_video_still_ran(self):
        """The first version was the video."""
        self.files(old="one.mp4", apron="two.mp4")
        for name in ("ad-001", "ad-002"):
            self.run_kit("check-ad", name, "--in-order")
        self.assertEqual(self.pairs(), [])
        self.assertEqual(self.pairs(*self.BEFORE), [["ad-001", "ad-002"]])

    def test_two_pairs_in_one_sentence(self):
        """It said “and so do 1 other pair”."""
        self.files(apron="one.mp4", new="two.mp4", seat="three.mp4", clays="four.mp4")
        for name in ("ad-002", "ad-005"):
            self.run_kit("check-ad", name, "--in-order")
        self.assertEqual(len(self.pairs()), 2)
        self.assertNotIn("so do 1 ", self.ask("alike")["say"])


class AYesForOneAd(Careful):
    def label(self, labels=pottery.EXAMPLE / "labels.json"):
        return super().label(labels)

    def state(self, ad):
        row = next(row for row in self.data()["ads"] if row["ad"] == ad)
        return next(one["state"] for one in row["labels"] if one["key"] == "need")

    def test_original_goes_back(self):
        """AGENTS.md: “with the value `original` to go back”."""
        self.unsure()
        correct = lambda value: self.run_kit("save-labels", "--correct", f"ad-003:need={value}")
        correct("first_visit")
        self.assertEqual((self.state("ad-003"), self.state("ad-002")), ("sure", "check"))
        self.assertTrue(correct("original")["saved"])
        self.assertEqual(self.state("ad-003"), "check")


class PartOfTheDays(pottery.Studio):
    """CHANGELOG: “An ad that ran only a part of the days is no longer said to get little
    spend, or more than before.” The page says: “measured by those” days."""

    def lists(self, off, row=None):
        """Mug without these days, and what both the page and the command list."""
        first, last = (f"2026-{day}" for day in off)
        gone = lambda one: pottery.of(one, 7) and first <= one["Day"] <= last
        self.edit("results.csv", lambda rows: [one for one in rows if not gone(one)])
        if row:
            self.results(row, lambda one: pottery.of(one, 7))
        self.load()
        page = {one["key"]: [ad["ad"] for ad in one["ads"]] for one in self.view()["moved"]["lists"]}
        told = {one["title"]: [ad["ad"] for ad in one["ads"]] for one in self.ask("changed")["lists"]}
        for key, title in (("up", "Spend is growing"), ("down", "Spend is dropping")):
            self.assertEqual(page.get(key), told.get(title))
        return page

    def cheap(self, row):
        row[pottery.BOOKINGS] = "9"

    def test_it_ran_on_the_last_days_only(self):
        self.assertNotIn("ad-007", self.lists(("10-05", "10-25"), self.cheap).get("cheap", []))

    def test_it_was_off_in_the_middle(self):
        """On 7 of 28 days it got its usual spend. That isn’t little."""
        self.assertNotIn("ad-007", self.lists(("10-09", "10-29"), self.cheap).get("cheap", []))

    def test_it_ran_on_one_of_the_seven_days_before(self):
        """One day next to seven says little about a week."""
        self.assertNotIn("ad-007", self.lists(("10-20", "10-25")).get("up", []))

    def test_a_drop_stays_one_if_it_was_off_on_the_first_day(self):
        """USD 360 on 6 days, and then USD 21 on 7."""

        def less(row):
            row[pottery.SPEND] = "60" if row["Day"] < "2026-10-26" else "3"

        self.assertIn("ad-007", self.lists(("10-19", "10-19"), less).get("down", []))


del Careful, Loaded  # Their own tests run in their own files.


if __name__ == "__main__":
    unittest.main()
