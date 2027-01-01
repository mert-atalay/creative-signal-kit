"""Second round of acceptance tests, for what the first round didn't reach. All made up."""

import unittest

from test_accept_review28 import DISTINCT, LIKE, OTHER, VASE, Check
from test_offer_said_twice import amount, sale


def aside(text, line, *amounts, condition=None, **more):
    """What the kit says if this line of the picture is under not_terms."""
    return sale(*amounts, text=text, line=line, not_terms=(line,), condition=condition, **more)


class TheOfferAgain(unittest.TestCase):
    """A line that says the offer again with something more waits for a person."""

    FIRST = "Your first class is free."
    SAVING = "Save $20 on mugs."

    def test_a_gift_that_does_not_repeat_which_one_it_is(self):
        """“Free class for students” is about the free first class, and limits it."""
        for line in (
            "FREE CLASS FOR STUDENTS",
            "FREE CLASS WITH CODE GLAZE",
            "FREE CLASS WHEN YOU BUY A MUG",
            "1ST CLASS FREE FOR TEACHERS",
            "Your first pottery class is free for teachers",
        ):
            with self.subTest(line):
                self.assertTrue(aside(self.FIRST, line, value="trial")["ask"])

    def test_the_place_is_only_in_the_line(self):
        line = "First mug free for teachers"
        self.assertTrue(aside("Get a free mug.", line, value="gift")["ask"])

    def test_the_same_amount_without_a_word_for_saving(self):
        for line in (
            "$20 FOR TEACHERS",
            "$20 VOUCHER FOR TEACHERS",
            "$20 LESS WITH STUDENT ID",
            "ONLY TEACHERS GET $20",
        ):
            with self.subTest(line):
                self.assertTrue(aside(self.SAVING, line, amount("saving", "$20"))["ask"])

    def test_gifts_that_still_ask(self):
        for text, line in (
            (self.FIRST, "FIRST CLASS FREE FOR TEACHERS"),
            ("Get a free mug.", "FREE MUG WITH YOUR FIRST ORDER"),
            ("Get a free mug.", "FREE MUG FOR THE FIRST 50"),
        ):
            with self.subTest(line):
                self.assertTrue(aside(text, line, value="gift")["ask"])

    def test_other_gifts_and_prices_do_not_ask(self):
        for line in ("Your tenth class is free too", "Free parking", "Sale ends Sunday"):
            with self.subTest(line):
                self.assertIsNone(aside(self.FIRST, line, value="trial")["doubt"])
        for line in ("Plates $20", "Plates cost $20", "$20 OFF MUGS"):
            with self.subTest(line):
                said = aside(self.SAVING, line, amount("saving", "$20"))
                self.assertIsNone(said["doubt"])

    def test_hours_and_facts_do_not_ask(self):
        for line in (
            "Monday through Friday",
            "Open Tuesday through Sunday",
            "Scan the QR code",
            "Spend 2 hours with us",
            "Free shipping on orders over $75",
            "New customers welcome",
            "Plates $80",
        ):
            with self.subTest(line):
                said = aside(self.SAVING, line, amount("saving", "$20"))
                self.assertIsNone(said["doubt"])

    def test_a_code_that_is_no_discount_code(self):
        for line in ("Dress code CASUAL", "Post code AB12"):
            with self.subTest(line):
                said = aside(self.SAVING, line, amount("saving", "$20"))
                self.assertIsNone(said["doubt"])


class TheClosestAd(Check):
    """“Distinct concept” needs somebody who said which ads come closest."""

    def setUp(self):
        super().setUp()
        self.new()

    def test_naming_one_always_opens_the_way_again(self):
        self.look(named=False)
        self.read("ad-004")
        self.open(self.now(), "comes_close")
        said = self.follow(close=("vase",))
        self.were_read(VASE)
        self.assertEqual(said["different"]["kind"], DISTINCT)

    def test_an_answer_without_any_says_what_to_do(self):
        form = self.sheets(self.ident)
        with self.assertRaisesRegex(ValueError, "always comes closest"):
            self.looked(form, self.ident, same_photo=[], comes_close=[])

    def test_nobody_looked_at_all(self):
        """many-ads.md: then it's only about the ads that were read, and the card says so.

        test_accept_real_round has the same rule: read ads can settle it without the sheets.
        """
        self.read("ad-004")
        found = self.now()["different"]
        self.assertRegex(found["read"], "^1 of your 12 ads")
        self.assertIn("Look at all your pictures", found["todo"])
        self.assertIn("--look-at-all", self.now()["run_next"])

    def test_a_picture_that_comes_later_does_not_lift_the_gate(self):
        self.look(named=False)
        self.read("ad-004")
        self.assertIsNone(self.now()["different"]["kind"])
        self.add(self.plain("later.png", "#8FA98F"), "One more plate")
        self.assertIsNone(self.now()["different"]["kind"])


class OneAnswerAboutAPair(Check):
    """The reply, the card and the page agree before and after the sheet is corrected."""

    def places(self, said):
        pairs = self.card(self.ident)["opening_comparisons"]
        pair = next(one for one in pairs if VASE in (one["left"], one["right"]))
        title = said["reading"]["title"]
        self.assertTrue(said["answer"].startswith(title), said["answer"])
        self.assertEqual(pair["reading"]["title"], title)
        return title

    def test_open_and_then_settled(self):
        self.new()
        self.look("tiles", photo=("vase",))
        said = self.read(VASE, "same", OTHER, (OTHER, LIKE))
        self.assertEqual(self.places(said), "Insufficient evidence")
        self.look("tiles")
        said = self.whole(self.ident, VASE, "same", OTHER)
        self.assertEqual(self.places(said), "Visual refresh")


del Check


if __name__ == "__main__":
    unittest.main()
