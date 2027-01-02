"""Offers in the words and places that shops really use. All ads here are fictional.

A German “3. Kurs” isn't the end of a sentence, a discount code isn't a price, and a limit
that the label set aside inside the offer is a question and no silent yes.
"""

import unittest

from test_offer_said_twice import amount, sale

from src.creative_signal.quotes import sentences

GIFT = "Gratis Becher nach deinem 3. Kurs!"
AFTER = "nach deinem 3. Kurs"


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
        said = told(GIFT, AFTER, amount("minimum", "3. Kurs"), value="gift")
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

    def test_what_one_of_it_costs_is_no_minimum(self):
        for line, asks in (
            ("Ab 3 € pro Tasse", False),
            ("Dès 3 € par tasse", False),
            ("Ab 50 € pro Bestellung", True),
        ):
            with self.subTest(line):
                said = told("Becher gratis zum Kurs.", None, aside=[line], value="gift")
                self.assertEqual(bool(said["doubt"]), asks)

    def test_a_line_that_stands_there_twice_is_named_once(self):
        line = "Only for members"
        said = told("Save 20% on mugs.", None, amount("saving", "20%"), aside=[line, line.upper()])
        self.assertEqual(said["doubt"].casefold().count(line.casefold()), 1)

    def test_a_price_from_which_something_starts_is_no_minimum(self):
        """“Ab 50 € Einkauf” limits the gift. “Kurse ab 50 €” is a price of a course."""
        gift = lambda line: told("Gratis Becher heute.", None, aside=[line], value="gift")["doubt"]
        for line in ("Ab 50 € Einkauf", "Ab 50 EUR", "ab 2 Tassen", "Gilt ab 50 € Bestellwert"):
            self.assertIn(line, gift(line) or "", line)
        for line in ("Kurse ab 50 €", "Kurse ab 120 EUR.", "Cours à partir de 50 €", "Cours dès 50 €"):
            self.assertIsNone(gift(line), line)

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


class Footnotes(unittest.TestCase):
    """“10 free mugs*” and its star, as in the ads of many shops."""

    LIMIT = "*Free mugs go into the first box only."

    def picture(self, text, *amounts, notes=(), condition=None, aside=(), **more):
        """The offer is in the picture, and each of these lines has a note of its own."""
        from copy import deepcopy
        from unittest.mock import patch

        from src.creative_signal import offers

        kept = []
        with patch("test_offer_said_twice.offer", lambda unit: kept.append(deepcopy(unit)) or {}):
            told("Mugs for every day.", condition, *amounts, aside=aside, value="gift", **more)
        (unit,) = kept
        art = unit["vision"]["evidence"][1]
        art["note"] = f"“{text}”"
        unit["vision"]["evidence"] += [
            art | dict(id=f"n{n}", note=f"“{line}”") for n, line in enumerate(notes)
        ]
        ids = ["art", *(f"n{n}" for n in range(len(notes)))]
        tag = unit["vision"]["axes"]["offer_type"]
        aside = ["Mugs for every day.", *tag["not_terms"]]
        tag |= dict(full_sentence=text, source_kind="image", evidence_ids=ids, not_terms=aside)
        return offers.offer(unit)

    def test_another_gift_behind_a_plus_isn_t_a_part_of_the_amount(self):
        said = told("Get 10 free mugs + a free bowl!", None, amount("quantity", "10 free mugs"),
                    value="gift")
        self.assertIsNone(said["doubt"])

    def test_a_plus_at_the_number_still_is(self):
        said = told("Get 10+ free mugs!", None, amount("quantity", "10"), value="gift")
        self.assertIn("as “10+”", said["doubt"])

    def test_the_reason_says_that_the_star_is_missing(self):
        found = lambda quote: self.picture(
            "GET 10 FREE MUGS*", amount("quantity", quote, "art"), condition=self.LIMIT,
            notes=[self.LIMIT],
        )["doubt"]
        self.assertIn("as “10 FREE MUGS*”", found("10 FREE MUGS"))
        self.assertIsNone(found("10 FREE MUGS*"))

    def test_the_condition_with_another_star_is_the_same_one(self):
        """The picture has it with two stars, and the post text with one."""
        said = self.picture(
            "GET 10 FREE MUGS**", amount("quantity", "10 FREE MUGS**", "art"),
            condition=f"*{self.LIMIT}", notes=[f"*{self.LIMIT}"], aside=[self.LIMIT],
        )
        self.assertIsNone(said["doubt"])

    def test_a_condition_without_a_note_says_which_one(self):
        said = self.picture(
            "GET 10 FREE MUGS*", amount("quantity", "10 FREE MUGS*", "art"),
            condition=f"{self.LIMIT}\nOne box for each home.", notes=[self.LIMIT],
        )
        self.assertIn("has this part of the condition: “One box for each home.”", said["doubt"])
        self.assertNotIn("another card", said["doubt"])

    def test_the_question_shows_the_words_of_the_picture(self):
        """The post text has nearly the same offer, and the label isn’t about that one."""
        said = self.picture("MUGS FOR EVERY DAY", aside=["Mugs for every day."])
        self.assertTrue(said["sentence"].startswith("MUGS FOR EVERY DAY"))

    def test_a_code_of_letters_and_digits_is_no_amount(self):
        for code in ("B7-KL20PQ4", "ANNA10FM", "9Z-44TX81"):
            limit = f"Use code: {code}"
            said = told(f"Free mug today! {limit}", limit, value="gift", full_sentence="Free mug today!")
            self.assertIsNone(said["doubt"], code)
        for limit in ("Use code: 20USD", "Use code ANNA for $10"):
            said = told(f"Free mug today! {limit}", limit, value="gift", full_sentence="Free mug today!")
            self.assertTrue(said["doubt"], limit)

    def test_what_comes_along_is_no_condition(self):
        said = told("Free kiln visit incl. tea.", None, aside=["incl. tea"], value="gift")
        self.assertIsNone(said["doubt"])


if __name__ == "__main__":
    unittest.main()
