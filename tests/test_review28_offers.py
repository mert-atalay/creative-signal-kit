"""The kit asks for a line of the picture, and the label puts it under not_terms.

That line can say more than the offer, and then the offer would lose its condition. And a
reply of Gemini that was saved with 1.7.0 still has to fit its request. All fictional.
"""

import unittest
from hashlib import sha256

from test_offer_said_twice import amount, sale

from src.creative_signal import provider

TEXT = "Save up to 30% during the Spring Sale."
MORE = (
    "WHEN YOU SPEND $80",
    "FOR MEMBERS ONLY",
    "FOR MEMBERS",
    "FOR NEW CUSTOMERS",
    "WITH YOUR FIRST ORDER",
    "WITH CODE GLAZE",
    "IN STORE ONLY",
    "UNTIL SUNDAY",
    "FROM $80",
    "ON FULL SETS",
    "MEMBERS SALE",
)


def told(line, text=TEXT, saving="up to 30%", **more):
    rows = [amount("saving", saving)] if saving else []
    return sale(*rows, line=line, text=text, not_terms=(line,), **more)


class SetAside(unittest.TestCase):
    def test_the_same_offer_with_a_condition_stays_a_question(self):
        for more in MORE:
            for line in (f"UP TO 30% OFF {more}", f"{more}: UP TO 30% OFF"):
                with self.subTest(line):
                    found = told(line)
                    self.assertTrue(found["ask"])
                    self.assertIn(f"“{line}”", found["doubt"])

    def test_the_same_saving_for_members_in_another_amount_stays_a_question(self):
        self.assertTrue(told("15% OFF FOR MEMBERS")["ask"])

    def test_a_condition_on_a_line_of_its_own_stays_a_question(self):
        for line in ("FOR NEW CUSTOMERS", "ON YOUR FIRST ORDER", "UNTIL SUNDAY", "ENDS MAY 4"):
            with self.subTest(line):
                self.assertTrue(told(line)["ask"])

    def test_a_gift_with_a_condition_stays_a_question(self):
        text, line = "Get a free mug.", "FREE MUG WITH YOUR FIRST ORDER"
        found = told(line, text, None, value="gift", condition=None)
        self.assertTrue(found["ask"], found)

    def test_only_the_same_again_needs_no_question(self):
        for line in (
            "UP TO 30% OFF",
            "SPRING SALE: UP TO 30% OFF",
            "SAVE UP TO 30% NOW",
            "GET 30% OFF",
            "AUTUMN SALE UP TO 30% OFF",
        ):
            with self.subTest(line):
                self.assertIsNone(told(line)["doubt"])

    def test_a_condition_that_the_label_has_needs_no_question(self):
        text = "Save up to 30% for members."
        found = told("UP TO 30% OFF FOR MEMBERS", text, condition="for members")
        self.assertIsNone(found["doubt"])

    def test_a_question_names_every_line_that_a_yes_would_settle(self):
        both = ("UP TO 30% OFF WITH CODE GLAZE", "FOR MEMBERS ONLY")
        line = ". ".join(both)
        found = sale(amount("saving", "up to 30%"), line=line, text=TEXT, not_terms=both)
        for one in both:
            self.assertIn(f"“{one}”", found["doubt"])

    def test_the_hint_says_where_a_condition_in_that_line_goes(self):
        line = "UP TO 30% OFF WHEN YOU SPEND $80"
        found = sale(amount("saving", "up to 30%"), line=line, text=TEXT, not_terms=())
        self.assertIn("If it says more", found["doubt"])
        self.assertIn("into condition", found["doubt"])


class SavedReplies(unittest.TestCase):
    def test_the_words_of_the_request_are_those_of_its_version(self):
        """A saved reply is bound to the exact words, and the version didn't change."""
        raw = (provider.OFFER_GUIDE + provider.INSPECTED).encode()
        self.assertEqual(sha256(raw).hexdigest(), "c2d45b848c7733f078df69bda7c52861b5fabad6dd1a1bc229304c0773a575bd")


if __name__ == "__main__":
    unittest.main()
