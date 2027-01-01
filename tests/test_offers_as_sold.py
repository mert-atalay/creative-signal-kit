"""Offers in the words and places that shops really use. All ads here are fictional.

A German “3. Box” isn't the end of a sentence, a discount code isn't a price, and a limit
that the label set aside inside the offer is a question and no silent yes.
"""

import unittest

from test_offer_said_twice import amount, sale

from src.creative_signal.quotes import sentences

GIFT = "Gratis Pfanne nach Deiner 3. Box!"
AFTER = "nach Deiner 3. Box"


def told(text, condition=None, *amounts, aside=(), **more):
    return sale(
        *amounts, text=text, line="ZUR BOX", condition=condition,
        not_terms=("ZUR BOX", *aside), **more
    )


class GermanNumbers(unittest.TestCase):
    def test_a_number_with_a_full_stop_goes_on(self):
        for text in (
            GIFT,
            "Spare bis zum 24. Dezember.",
            "Nur am 2. Advent im Laden.",
            "Zu jeder 5. Kanne ein Becher.",
        ):
            with self.subTest(text):
                self.assertEqual(sentences(text), [text])

    def test_a_number_that_really_ends_a_sentence_still_does(self):
        for text in ("Ages 5 to 12. Book now.", "Seit 1985. Komm vorbei.", "Save $5. Shop now."):
            with self.subTest(text):
                self.assertEqual(len(sentences(text)), 2)

    def test_the_condition_with_it_counts(self):
        said = told(GIFT, AFTER, amount("minimum", "3. Box"), value="gift")
        self.assertIsNone(said["doubt"])


class SetAsideInside(unittest.TestCase):
    """The label said that a part of the offer’s own sentence is no condition."""

    def test_it_is_a_question_that_names_the_words(self):
        for text, part, *amounts in (
            (GIFT, AFTER, amount("context", "3.")),
            ("Free mug after your second class.", "after your second class"),
            ("Free delivery if you live in town.", "if you live in town"),
        ):
            with self.subTest(text):
                said = told(text, None, *amounts, aside=[part], value="gift")
                self.assertTrue(said["ask"])
                self.assertIn(f"“{part}”", said["doubt"])
                self.assertIn("holds without it", said["doubt"])

    def test_the_same_words_in_the_condition_need_no_question(self):
        said = told("Free mug after your second class.", "after your second class", value="gift")
        self.assertIsNone(said["doubt"])

    def test_a_headline_that_the_offer_repeats_needs_none(self):
        said = told("Get 20% off cups that are Made to be used.", None, amount("saving", "20%"))
        self.assertIsNone(said["doubt"])


class Codes(unittest.TestCase):
    def test_the_number_of_a_code_is_no_amount(self):
        for text, limit in (
            ("Save 20% with code GLAZE15.", "with code GLAZE15"),
            ("Spare 20% mit dem Gutscheincode TON25.", "mit dem Gutscheincode TON25"),
            ("Get 20% off, code: KILN07.", "code: KILN07"),
        ):
            with self.subTest(text):
                self.assertIsNone(told(text, limit, amount("saving", "20%"))["doubt"])

    def test_an_amount_after_the_word_code_still_is_one(self):
        for text in ("Save 20% with code USD25.", "Save 20% with code GLAZE and $15 more."):
            with self.subTest(text):
                said = told(text, None, amount("saving", "20%"))
                self.assertIn("Check the amount", said["doubt"])


class Videos(unittest.TestCase):
    """What the labeller can correct comes before what only a person can settle."""

    SEEN = [dict(surface="picture", part=1, state="inspected")]

    def test_a_missing_amount_is_named_before_the_sound(self):
        said = told("Save 20% on cups.", None, video=True, inspection=self.SEEN)
        self.assertIn("Check the amount", said["doubt"])
        self.assertFalse(said["ask"])

    def test_with_the_amount_a_person_is_asked_to_watch_it(self):
        said = told(
            "Save 20% on cups.", None, amount("saving", "20%"), video=True, inspection=self.SEEN
        )
        self.assertIn("Watch it once", said["doubt"])
        self.assertTrue(said["ask"])


class Elsewhere(unittest.TestCase):
    """The offer is in the post text, and its condition only in a scene of the video."""

    def test_it_stays_a_mention_and_the_reason_gives_a_way_out(self):
        said = sale(
            amount("saving", "20%"), text="Save 20% on cups.", line="NEW GUESTS ONLY",
            not_terms=(), condition="NEW GUESTS ONLY", source_kind="both",
            evidence_ids=["words", "art"], video=True,
        )
        self.assertFalse(said["ask"])
        self.assertIn("If one place of the ad says both", said["doubt"])


if __name__ == "__main__":
    unittest.main()
