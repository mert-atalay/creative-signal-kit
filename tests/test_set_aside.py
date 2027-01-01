"""A line that a label puts aside can still change the offer. All fictional.

An ad says “30% off mugs”, and its picture says “Minimum order $30”. If the label calls
that line no term, the offer would count without its minimum. Nobody can tell from the
words alone, so the kit asks a person one question.
"""

import json
import unittest

from test_offer_said_twice import amount, sale
from test_offers_now import FREE, Loaded, offer

OFF = amount("saving", "30%")


def found(line, text="Save 30% on mugs.", *, amounts=(OFF,), condition=None):
    """What the kit says if this line of the picture is under not_terms."""
    return sale(*amounts, text=text, line=line, not_terms=(line,), condition=condition)


class Lines(unittest.TestCase):
    def test_another_saving_asks_which_one_is_meant(self):
        for line in (
            "15% off for members.",
            "Members save 15%.",
            "UP TO 40% OFF",
            "Save USD 50",
            "-40%",
            "40%",
            "40 Prozent Rabatt",
            "%40 indirim",
        ):
            with self.subTest(line):
                said = found(line)
                self.assertTrue(said["ask"])
                self.assertIn(f"“{line}”", said["doubt"])
                self.assertIn("Which of the two", said["doubt"])

    def test_a_line_that_can_limit_it_asks_if_it_does(self):
        for line in (
            "Minimum order USD 30.",
            "On orders over USD 30.",
            "Spend over USD 30.",
            "Buy two or more.",
            "30% OFF orders over $40",
            "Use code SPRING",
            "Members only",
            "Mindestbestellwert 30 €",
            "En az 500 TL",
        ):
            with self.subTest(line):
                said = found(line)
                self.assertTrue(said["ask"])
                self.assertIn(f"“{line}”", said["doubt"])
                self.assertIn("into condition", said["doubt"])

    def test_the_same_offer_again_and_other_words_need_no_question(self):
        for line in (
            "UP TO 30% OFF",
            "Free shipping on orders over $75",
            "95% of people would buy them again.",
            "100% cotton",
            "99% natural clay",
            "Mugs from $25",
            "Save time with one set.",
            "Save 1 hour a week",
            "Order from our studio in 2 minutes.",
            "Feel good when you buy local.",
            "Loved by more than 300 cooks.",
            "Rated 4.8 by 1,200 cooks",
            "Size 30-40% bigger",
            "Made in 3-5 days",
        ):
            with self.subTest(line):
                self.assertEqual(found(line)["doubt"], None)

    def test_a_lower_price_and_its_percentage_are_one_offer(self):
        text = "Mugs are now $24 instead of $30."
        prices = amount("price", "$24"), amount("price", "$30")
        for line, asks in (("20% OFF", False), ("Save $6", False), ("SAVE 25%", True)):
            with self.subTest(line):
                self.assertEqual(found(line, text, amounts=prices)["ask"], asks)

    def test_a_percentage_is_not_the_same_as_an_amount(self):
        said = found("Save 20%", "Save $20 on mugs.", amounts=(amount("saving", "$20"),))
        self.assertIn("Which of the two", said["doubt"])

    def test_a_term_that_the_label_has_is_no_second_offer(self):
        text = "Save $20 on orders over $100."
        terms = amount("saving", "$20"), amount("minimum", "$100")
        said = found("$20 OFF", text, amounts=terms, condition="on orders over $100")
        self.assertIsNone(said["doubt"])


class Yes(Loaded):
    """A person settles it, and the yes is about exactly this line too."""

    posts = (f"{FREE} Members save 15%.", FREE)
    LINE = "Members save 15%."

    def aside(self, *lines):
        ends = ("Kiln Leaf", "Learn more")
        return offer(ending="complete", not_terms=[*ends, *lines])

    def setUp(self):
        super().setUp()
        self.save({"ad-001": self.aside(self.LINE), "ad-002": self.aside()})

    def test_it_waits_with_the_question_and_counts_after_a_yes(self):
        self.assertEqual([self.state(f"ad-00{n}") for n in (1, 2)], ["check", "sure"])
        row = self.rows()["ad-001"]
        self.assertIn(self.LINE, row["why"])
        self.assertFalse(self.label()["commercially_supported"])
        self.agree(row["answer"])
        self.assertEqual(self.state("ad-001"), "sure")

    def test_an_offer_is_never_in_the_yes_to_all(self):
        said = self.run_kit("save-labels")
        self.assertIn("ad-001", json.dumps(said["ask"]))
        self.assertNotIn("offer_type", said.get("yes_to_all", ""))


if __name__ == "__main__":
    unittest.main()
