"""Independent acceptance tests for the review after 1.7.0: offers, luck, labels, replies.

Each class is one finding. The expected answers come from the docs and the handoff. All ads,
offers and results are made up, and nothing leaves this computer.
"""

import copy
import json
import re
import unittest
from unittest.mock import patch

import test_ask_ads as asked
import test_field_recovery as recovery
import test_first_labels as first
from pottery import EXAMPLE
from test_offer_said_twice import amount, sale
from test_offers_now import FREE, Loaded, offer

# Loaded here, so that the changed clock below can't stay in it for the tests after this one.
from src.creative_signal import field_recovery  # noqa: F401
from src.creative_signal.first_step import start

SALE = "Set a new table and save up to 30% during the Spring Sale."
PLAIN = "Save up to 30% on mugs."
OFF = amount("saving", "up to 30%")


def aside(line, text=SALE, *amounts, condition=None):
    """What the kit says if this line of the picture is under not_terms."""
    limit = "during the Spring Sale" if text == SALE else condition
    terms = amounts or (OFF,)
    return sale(*terms, text=text, line=line, not_terms=(line,), condition=limit)


class OffersWithACondition(unittest.TestCase):
    """Finding 2. A line that says more than the offer waits for a person."""

    REPEATS_WITH_MORE = (
        # From the review.
        "WHEN YOU SPEND $80",
        "FOR MEMBERS ONLY",
        "FOR NEW CUSTOMERS",
        "YOUR FIRST ORDER",
        "WITH CODE GLAZE",
        "IN STORE ONLY",
        "UNTIL SUNDAY",
        # The same things in other words.
        "STUDENTS ONLY",
        "FOR TEACHERS",
        "FIRST ORDER",
        "THROUGH MONDAY",
        "THRU 11/5",
        "TODAY ONLY",
        "THIS WEEKEND",
        "CODE GLAZE",
        "USE GLAZE AT CHECKOUT",
        "ON ORDERS OVER €80",
        "ON ORDERS OVER 80 KR",
        "FROM 80 CHF",
        "MIN. ¥8000",
        "WHEN YOU BUY TWO",
        "SELECTED ITEMS",
        "WITH A SUBSCRIPTION",
        "WHILE STOCKS LAST",
        "FOR THE FIRST 50",
        "BY APPOINTMENT",
        "FÜR MITGLIEDER",
        "POUR LES MEMBRES",
        "ILK SIPARIS",
    )

    def test_the_offer_again_with_something_more_asks(self):
        for text in (SALE, PLAIN):
            for more in self.REPEATS_WITH_MORE:
                line = f"UP TO 30% OFF {more}"
                with self.subTest(line, text=text):
                    said = aside(line, text)
                    self.assertTrue(said["ask"], said["doubt"])
                    self.assertIn(f"“{line}”", said["doubt"])

    def test_another_amount_asks_also_if_the_label_does_not_list_it(self):
        for line in ("15% OFF FOR MEMBERS", "MEMBERS SAVE 15%", "UP TO 40% OFF"):
            with self.subTest(line):
                said = aside(line)
                self.assertTrue(said["ask"])
                self.assertIn(line, said["doubt"])

    def test_other_kinds_of_offers(self):
        price = amount("price", "$24")
        for text, amounts, line in (
            ("Mugs are $24.", [price], "MUGS $24 FOR MEMBERS"),
            ("Mugs are $24.", [price], "MUGS $24 WHEN YOU BUY TWO"),
            ("Save 20% for members.", [amount("saving", "20%")], "20% OFF FOR NEW MEMBERS"),
            ("Save 20% with code CLAY.", [amount("saving", "20%")], "20% OFF WITH CODE GLAZE"),
            (
                "Save $20 on orders over $100.",
                [amount("saving", "$20"), amount("minimum", "$100")],
                "$20 OFF ORDERS OVER $120",
            ),
        ):
            with self.subTest(line):
                end = re.search(r" (for members|with code CLAY|on orders .*)\.$", text)
                said = aside(line, text, *amounts, condition=end and end[1])
                self.assertTrue(said["ask"], said["doubt"])

    def test_a_repeat_that_adds_nothing_does_not_ask(self):
        for line in (
            "UP TO 30% OFF",
            "SAVE UP TO 30% NOW",
            "UP TO 30% OFF!",
            "GET UP TO 30% OFF",
            "ENJOY UP TO 30% OFF",
            "UP TO 30 PERCENT OFF",
            "THE SPRING SALE UP TO 30% OFF",
            "SPRING SALE: UP TO 30% OFF",
            "UP TO 30% OFF DURING THE SPRING SALE",
            "SHOP THE SPRING SALE",
            "Made for slow mornings",
            "Ships in two days",
        ):
            with self.subTest(line):
                self.assertIsNone(aside(line)["doubt"])

    def test_the_condition_that_the_label_has_does_not_ask(self):
        for text, limit, line in (
            ("Save 20% for members.", "for members", "20% OFF FOR MEMBERS"),
            ("Save 20% for members.", "for members", "MEMBERS SAVE 20%"),
            ("Save 20% until Sunday.", "until Sunday", "20% OFF UNTIL SUNDAY"),
            ("Save 20% with code CLAY.", "with code CLAY", "20% OFF. CODE CLAY"),
        ):
            with self.subTest(line):
                said = aside(line, text, amount("saving", "20%"), condition=limit)
                self.assertIsNone(said["doubt"])

    def test_the_same_minimum_again_does_not_ask(self):
        """The label has the whole condition, so there is nothing more in this line."""
        for text, saving, minimum in (
            ("Save $20 on orders over $100.", "$20", "$100"),
            ("Save 20% on orders over $80.", "20%", "$80"),
        ):
            line = f"{saving} OFF ORDERS OVER {minimum}"
            with self.subTest(line):
                terms = amount("saving", saving), amount("minimum", minimum)
                said = aside(line, text, *terms, condition=f"on orders over {minimum}")
                self.assertIsNone(said["doubt"])

    def test_the_words_of_a_button_are_nothing_more(self):
        for line in ("UP TO 30% OFF. SHOP NOW", "Shop now and save up to 30%"):
            with self.subTest(line):
                self.assertIsNone(aside(line)["doubt"])

    def test_a_limit_in_a_line_of_its_own_asks(self):
        """CHANGELOG: “such as a minimum order, a date or ‘for members’”."""
        for line in (
            "MINIMUM ORDER $80",
            "ORDERS OVER £80",
            "FOR MEMBERS",
            "NEW CUSTOMERS ONLY",
            "UNTIL SUNDAY",
            "WITH CODE GLAZE",
        ):
            with self.subTest(line):
                self.assertTrue(aside(line)["ask"])

    def test_a_minimum_or_a_date_alone_asks_in_other_words_too(self):
        for line in (
            "Min. order €80",
            "$80 minimum",
            "Spend €80",
            "THROUGH MONDAY",
            "Through Nov 5",
            "Before Friday",
            "First order only",
        ):
            with self.subTest(line):
                self.assertTrue(aside(line)["ask"])

    def test_an_exclusion_is_no_name_of_a_sale(self):
        self.assertTrue(aside("UP TO 30% OFF EXCLUDING SALE")["ask"])

    def test_one_question_names_every_such_line(self):
        lines = "30% OFF FOR STUDENTS", "UNTIL SUNDAY", "Members save 15%"
        line = ". ".join(lines)
        said = sale(OFF, text=PLAIN, line=line, not_terms=lines, condition=None)
        self.assertTrue(said["ask"])
        for one in lines:
            self.assertIn(one, said["doubt"])


class OfferInTheKit(Loaded):
    """Finding 2, with the commands. The offer waits, and a person’s yes settles it."""

    posts = (f"{FREE} Free first class for students.", f"{FREE} {FREE}")

    def test_it_waits_until_a_person_says_yes(self):
        ends = ("Kiln Leaf", "Learn more")
        more = "Free first class for students."
        self.save(
            {
                "ad-001": offer(ending="complete", not_terms=[*ends, more]),
                "ad-002": offer(ending="complete", not_terms=[*ends, FREE]),
            }
        )
        self.assertEqual([self.state(f"ad-00{n}") for n in (1, 2)], ["check", "sure"])
        row = self.rows()["ad-001"]
        self.assertIn(more, row["why"])
        listed = self.run_kit("save-labels")
        self.assertIn(more, json.dumps(listed["ask"], ensure_ascii=False))
        self.assertNotIn("offer_type", listed.get("yes_to_all", ""))
        self.agree(row["answer"])
        self.assertEqual(self.state("ad-001"), "sure")


class Luck(asked.Ask):
    """Finding 4. What the answer says about luck fits the numbers in it."""

    ONE = dict(stop=(308, 5), more=(308, 20))
    MOST, HALF = "doesn’t explain most", "half of it or more"

    def listed(self, question, judged, count, *more):
        """`count` of these ads stand out a little, and the others are all alike."""
        odd = asked.Among().odd
        ads = [asked.running(1000 + n, "27.00", 1) for n in range(judged - count)]
        ads += [odd(n, f"Odd {n}", *self.ONE[question]) for n in range(1, count + 1)]
        found = self.ask(question, [*ads, *more], asked.SETTINGS)
        self.assertEqual(len(found["ads"]), count + len(more))
        return found

    def fits(self, found, count):
        said = f"{found['say']} {' '.join(found['notes'])}"
        luck = re.search(r"Luck alone can put about (\d+) of (\d+) ads", said)
        if "explain most" in said:
            self.assertTrue(luck, said)
            self.assertLess(2 * int(luck[1]), count)
        if luck and self.HALF in said:
            self.assertGreaterEqual(2 * int(luck[1]) + 1, count)
        self.assertFalse(self.MOST in said and self.HALF in said)
        return said

    def test_the_four_cases_of_the_review(self):
        for question in self.ONE:
            for judged, count in ((500, 67), (80, 16), (100, 19), (200, 31)):
                with self.subTest(question, judged=judged, count=count):
                    found = self.listed(question, judged, count)
                    said = self.fits(found, count)
                    self.assertNotIn("explain most", said)
                    self.assertRegex(found["say"], "^No running ad .* for sure")

    def test_at_half_and_just_beside_it(self):
        for question in self.ONE:
            for judged, half in ((80, 16), (100, 20), (150, 30)):
                for count in (half - 1, half, half + 1):
                    with self.subTest(question, judged=judged, count=count):
                        said = self.fits(self.listed(question, judged, count), count)
                        self.assertEqual(self.MOST in said, count > half)

    def test_odd_numbers_are_rounded_without_a_contradiction(self):
        for judged, count in ((95, 20), (75, 16), (155, 32), (106, 22), (64, 13)):
            with self.subTest(judged=judged, count=count):
                self.fits(self.listed("stop", judged, count), count)

    def test_one_ad_in_the_list(self):
        for question in self.ONE:
            for judged in (10, 20, 60):
                with self.subTest(question, judged=judged):
                    found = self.listed(question, judged, 1)
                    self.assertNotIn("explain most", self.fits(found, 1))
                    self.assertIn("the one that looks", found["say"])

    def test_only_one_ad_at_all(self):
        for question in self.ONE:
            found = self.ask(question, [asked.running(1, "27.00", 1)], asked.SETTINGS)
            self.assertEqual(found["ads"], [])
            self.assertNotIn("uck alone", found["say"])

    def test_with_one_that_luck_cannot_explain(self):
        """Then the sentence about luck is only about the others."""
        dear = asked.running(900, "90.00", 1, name="Really dear")
        found = self.listed("stop", 79, 12, dear)
        said = self.fits(found, 12)
        self.assertRegex(found["say"], "^1 of 80 running ads clearly costs more: Really dear")
        self.assertNotIn("explain most", said)


class QuestionAboutLabels(first.AnOldYes):
    """Finding 10. Somebody can say “I don’t know”, and a yes is about what was shown."""

    def row(self, said, answer):
        return next((row for row in said["ask"] if row["answer"] == answer), None)

    def state(self, ad, key="need"):
        one = next(row for row in self.data()["ads"] if row["ad"] == ad)
        label = next(x for x in one["labels"] if x["key"] == key)
        return label["value"], label["state"]

    def test_i_do_not_know_to_everything_ends_the_question(self):
        said = self.one_more()
        for _ in range(5):
            if not said["ask"]:
                break
            self.again(said["yes_to_all"].replace("--agree", "--unknown"))
            said = self.run_kit("save-labels")
        self.assertEqual(said["ask"], [])
        self.assertNotIn("yes_to_all", said)
        self.assertNotIn("wait for a yes", said["say"])
        self.assertIn("stay open", said["say"])
        reply = start(self.workspace)
        steps = json.dumps([reply["next"], *reply["also"]], ensure_ascii=False)
        self.assertNotIn("labels that aren’t clear", steps)
        page = self.data()
        self.assertNotIn("isn’t clear", page["next"]["said"][0])
        self.assertEqual(page["check"], [])
        self.assertIn("ad-001", page["left_open"][0]["ads"])
        # It stays out of its group.
        self.assertEqual(self.state("ad-001"), ("first_visit", "check"))

    def test_a_later_yes_still_counts(self):
        row = self.row(self.asked, "need=first_visit")
        self.again(row["if_unknown"])
        self.assertIsNone(self.row(self.one_more(), "need=first_visit"))
        self.again(row["if_yes"])
        self.assertEqual(self.state("ad-001"), ("first_visit", "sure"))

    def test_an_ad_that_comes_later_is_the_only_one_asked_about(self):
        self.again(self.row(self.asked, "need=choose_clay")["if_unknown"])
        row = self.row(self.one_more(), "need=choose_clay")
        self.assertEqual(row["ads"], [self.LATE])
        self.again(row["if_yes"])
        self.assertEqual(self.state(self.LATE), ("choose_clay", "sure"))
        self.assertEqual(self.state("ad-006"), ("choose_clay", "check"))

    def test_an_old_code_says_nothing_about_an_ad_that_joined(self):
        row = self.row(self.asked, "need=choose_clay")
        self.one_more()
        for key in ("if_yes", "if_unknown"):
            with self.subTest(key):
                with self.assertRaisesRegex(ValueError, "changed after you asked"):
                    self.again(row[key])
        self.assertTrue(self.row(self.run_kit("save-labels"), "need=choose_clay"))

    def test_one_ad_can_be_unclear_and_go_back(self):
        self.one_more()
        self.run_kit("save-labels", "--correct", "ad-003:need=unclear")
        row = self.row(self.run_kit("save-labels"), "need=first_visit")
        self.assertNotIn("ad-003", row["ads"])
        self.assertIn("ad-002", row["ads"])
        self.run_kit("save-labels", "--correct", "ad-003:need=original")
        row = self.row(self.run_kit("save-labels"), "need=first_visit")
        self.assertIn("ad-003", row["ads"])

    def test_another_label_after_i_do_not_know_is_a_new_question(self):
        self.one_more()
        row = self.row(self.run_kit("save-labels"), "need=choose_clay")
        self.again(row["if_unknown"])
        labels = json.loads((self.home / "labels.json").read_text("utf8"))
        one = copy.deepcopy(labels["ad-007"])
        one["axes"]["need"]["value"] = "first_visit"
        path = self.home / "again.json"
        path.write_text(json.dumps({"ad-007": one}), encoding="utf8")
        words = ("--labels", path, "--assistant", "example", "--replace")
        said = self.run_kit("save-labels", *words)
        self.assertIn("ad-007", self.row(said, "need=first_visit")["ads"])
        self.assertIsNone(self.row(said, "need=choose_clay"))


class MoreThanTwelve(first.Careful):
    """Finding 10. Themes that come right after the yes aren't called hooks."""

    def test_it_names_what_comes_next(self):
        topics = json.loads((EXAMPLE / "topics.json").read_text("utf8"))
        more = {f"theme_{n}": f"Theme number {n}" for n in "abcdefgh"}
        topics["themes"] += more
        topics["theme_labels"] |= more
        labels = json.loads((EXAMPLE / "labels.json").read_text("utf8"))
        for n, one in enumerate(labels.values()):
            theme = dict(value=topics["themes"][n % 13])
            one["axes"]["messaging_theme"] = one["axes"]["need"] | theme
            for key, tag in one["axes"].items():
                if key != "offer_type":
                    tag["confidence"] = 0.6
        for name, value in (("topics", topics), ("labels", labels)):
            (self.home / f"{name}.json").write_text(json.dumps(value), encoding="utf8")
        self.run_kit("save-topics", self.home / "topics.json")
        self.run_kit("save-labels", "--with", "assistant")
        words = ("--labels", self.home / "labels.json", "--assistant", "example")
        said = self.run_kit("save-labels", *words)
        self.assertEqual(len(said["ask"]), 12)
        now, _, later = said["unsure_too"].partition("come next")
        self.assertIn("Themes", now)
        self.assertNotIn("Hooks", now)
        self.assertRegex(later, "Hooks can wait")
        left = int(re.search(r"(\d+) for Themes", now)[1])
        said = self.again(said["yes_to_all"])
        self.assertEqual(len(said["ask"]), left)
        self.assertNotIn("come next", said["unsure_too"])
        said = self.again(said["yes_to_all"])
        self.assertNotIn("before anything else", said["next"])


class SavedReplies(recovery.SavedFields):
    """Finding 14. A saved reply fits only the very same request."""

    # Made with the code of 1.7.0 (e103b88) for the made-up ad of these tests.
    REQUESTS = {
        ("evidence-v13", False): "cc54da92227830bb",
        ("evidence-v14", False): "787071f73914091a",
        ("evidence-v14", True): "bf9810a4b604d410",
    }

    def test_the_request_is_the_one_of_the_last_release(self):
        with patch("src.creative_signal.intake.now", lambda: "2026-11-01T00:00:00Z"):
            for (prompt, glossary), digest in self.REQUESTS.items():
                with self.subTest(prompt, glossary=glossary):
                    saved = self.args(prompt, glossary)
                    self.assertEqual(saved["receipt"]["request_sha256"][:16], digest)
                    report = self.actor.review_fields(**saved)
                    self.assertEqual(report["state"], "stock_valid")


# The borrowed set-ups have tests of their own, and those run in their own files.
for borrowed in (QuestionAboutLabels, SavedReplies):
    for name in {*dir(borrowed)} - {*vars(borrowed)}:
        if name.startswith("test_"):
            setattr(borrowed, name, None)
del borrowed, name


if __name__ == "__main__":
    unittest.main()
