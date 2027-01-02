"""Acceptance tests for the last questions about offers and prices in 1.8.0. All made up.

Somebody who didn’t write the fixes wrote them, and six of them failed at first.
"""

import unittest

from test_offer_said_twice import amount, sale
from test_offers_now import Loaded, offer

from src.creative_signal import claims

OFF = amount("saving", "20%")


def told(text, *aside, picture, terms=(OFF,)):
    """An offer in the post text. The picture says `picture`, and `aside` is set aside."""
    found = sale(*terms, text=text, line=picture, not_terms=aside, condition=None)
    return found["doubt"]


class HeadlineAndPicture(unittest.TestCase):
    """`_part_of_it`: “A line that the ad has on its own too, such as its headline, is set
    aside as that line.” A careful labeller lists it as often as the ad has it."""

    ADS = (
        ("Spare 20% auf alle Becher.", "BECHER", "Becher"),
        ("Économisez 20% sur toutes les tasses.", "TASSES", "Tasses"),
        ("Save 20% on every bowl.", "BOWL", "Bowl"),
        ("Der Töpferkurs am Samstag ist 20% günstiger.", "TÖPFERKURS", "Töpferkurs"),
    )

    def test_set_aside_once_it_is_quiet(self):
        for text, picture, _ in self.ADS:
            with self.subTest(text):
                self.assertIsNone(told(text, picture, picture=f"\n{picture}"))

    def test_set_aside_in_both_ways_to_write_it(self):
        """The product in the headline and in the picture."""
        for text, picture, headline in self.ADS:
            with self.subTest(text):
                self.assertIsNone(told(text, picture, headline, picture=f"\n{picture}"))

    def test_next_to_the_logo_in_one_note(self):
        """The note has “TAMBER CERAMICS BECHER” in one line."""
        for text, picture, _ in self.ADS:
            with self.subTest(text):
                self.assertIsNone(told(text, picture, picture=picture))

    def test_the_name_of_the_shop(self):
        """Two words were asked about before too."""
        text = "Kiln Leaf classes are 20% off."
        self.assertIsNone(told(text, "KILN LEAF", "Kiln Leaf", picture="\nKILN LEAF"))

    def test_a_limit_is_still_asked_about(self):
        self.assertTrue(told("Neukunden sparen 20%.", "ZUR BOX", "Neukunden", picture="ZUR BOX"))


class WithCommands(Loaded):
    headline = "Mugs"
    posts = ("Get free mugs with every class.",) * 2

    def saved(self, name, *aside):
        """The picture says MUGS too, and the labeller read all of it."""
        art = dict(id="art", source="ocr", part=1, box=[0, 0, 1, 1], note="“MUGS”")
        tag = offer(value="gift", full_sentence=self.posts[0], ending="complete",
                    not_terms=["Learn more", *aside])
        self.save({name: tag}, more=[art])
        return self.state(name)

    def test_the_headline_once(self):
        self.assertEqual(self.saved("ad-001", "Mugs"), "sure")

    def test_the_headline_and_the_same_word_in_the_picture(self):
        """A person is asked if “Mugs” limits “free mugs with every class”."""
        self.assertEqual(self.saved("ad-002", "Mugs", "MUGS"), "sure")


class OnlyAPrice(unittest.TestCase):
    """`_ONLY_PRICE` takes “Sadece 500 TL” for what something costs."""

    def asks(self, *lines):
        for line in lines:
            with self.subTest(line):
                self.assertTrue(told("Save 20% on mugs.", line, picture=line))

    def test_a_minimum_in_the_usual_words(self):
        self.asks("Sadece 500 TL ve üzeri", "Uniquement dès 50 €", "Nur ab 50 € Einkauf")

    def test_a_minimum_right_behind_the_word(self):
        """“Only valid on purchases of 500 TL” was asked about before."""
        self.asks("Sadece 500 TL alışverişlerde geçerli", "Uniquement 50 € et plus")


class PriceInAQuestion(unittest.TestCase):
    """docs/many-ads.md: `check-ad` shows “an offer that differs from the one in the closest ad”."""

    def shown(self, text):
        new = dict(headline="Save 20% on mugs", text=text)
        near = dict(headline="Save 20% on mugs", text="Every box.")
        found = claims._next_to(new, near, "Mugs", "")
        return any(row["about"].startswith("Another offer") for row in found)

    def test_what_something_else_costs_is_quiet(self):
        for text in ("Another $90 dinner out?", "Tired of spending $12 on lunch?"):
            self.assertFalse(self.shown(text), text)

    def test_a_price_of_its_own_is_shown(self):
        for text in ("A class for $15?", "Was $40, now $15?", "Mugs, $15. Ready?"):
            self.assertTrue(self.shown(text), text)

    def test_a_price_of_its_own_in_other_words(self):
        """Only a few English words in front of the amount count."""
        for text in ("Your first class at $15?", "Ein Kurs für 15 €?", "Mindestbestellwert 50 €?"):
            with self.subTest(text):
                self.assertTrue(self.shown(text))


del Loaded  # Its own tests run in their own file.


if __name__ == "__main__":
    unittest.main()
