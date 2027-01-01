"""Offers and claims in the words of a draft, next to what the brand approved. Fictional."""

import json
from datetime import date
from unittest import TestCase

import ads_folder as made
import test_many_ads as many
from page_numbers import data_of

from src.creative_signal import claims
from src.creative_signal.contracts import NOT_WRITTEN

TODAY = "2026-11-03"
SAVE = dict(text="Save 20% on your first class", evidence_ref="price-list-2026")
SAVE.update(expires="2027-06-30", locations=["harbour", "hillside"])
BRAND = dict(
    claims={"save": SAVE},
    voice=["Explain one step at a time."],
    forbidden_terms=["master in a day"],
    allowed_ctas=["Explore classes"],
    locations={"harbour": {}, "hillside": {}},
)


def look(headline="", text="", button="", brand=BRAND, today=TODAY, **more):
    new = dict(headline=headline, text=text, button=button, vision=more.pop("vision", None))
    return claims.review(new, brand, today, **more)


def states(found):
    return [(row["words"], row["state"]) for row in found["rows"]]


class Covered(TestCase):
    def test_approved_words_are_named_and_others_need_a_source(self):
        found = look("Save 20% on your first class.", "A mug costs $12. It’s the best one.")
        self.assertEqual(
            states(found),
            [("$12", "source"), ("best", "source"), ("Save 20%", "covered")],
        )
        price, best, save = found["rows"]
        self.assertEqual(price["sentence"], "A mug costs $12.")
        self.assertEqual(price["where"], "post text")
        self.assertIn("Ask what proves it", best["why"])
        self.assertEqual(save["claim"], "save")
        self.assertIn("is approved until 2027-06-30", save["why"])

    def test_another_number_is_not_covered(self):
        for words in ("Save 30% on your first class.", "Save 20% on your first mug."):
            with self.subTest(words):
                self.assertEqual(look(words)["rows"][0]["state"], "source")

    def test_a_shorter_offer_says_what_is_left_out(self):
        (row,) = look("Save 20% today.")["rows"]
        self.assertEqual(row["state"], "source")
        self.assertIn("is approved, and this leaves out a part of it", row["why"])

    def test_a_proof_that_ran_out_covers_nothing(self):
        for today, state in (("2027-06-30", "covered"), ("2027-07-01", "source")):
            with self.subTest(today):
                (row,) = look(SAVE["text"], today=today)["rows"]
                self.assertEqual(row["state"], state)
        self.assertIn("Its proof ran out on 2027-06-30", row["why"])

    def test_a_claim_counts_only_in_its_places(self):
        brand = dict(BRAND, claims={"save": dict(SAVE, locations=["hillside"])})
        (row,) = look(SAVE["text"], brand=brand, place="harbour")["rows"]
        self.assertEqual(row["state"], "source")
        self.assertIn("approved for another place", row["why"])
        (row,) = look(SAVE["text"], brand=brand, place="hillside")["rows"]
        self.assertEqual(row["state"], "covered")

    def test_a_no_before_approved_words_turns_them(self):
        (row,) = look("You don’t save 20% on your first class.")["rows"]
        self.assertEqual(row["state"], "source")
        self.assertIn("a “no” is before it", row["why"])

    def test_approved_words_without_a_number_are_named_too(self):
        plain = dict(SAVE, text="Made in our own kiln")
        found = look("Made in our own kiln.", brand=dict(BRAND, claims={"kiln": plain}))
        self.assertEqual(states(found), [("Made in our own kiln", "covered")])

    def test_words_that_were_read_from_the_picture_count(self):
        note = dict(source="ocr", note="The sign says “Half price”")
        found = look("Clay.", vision=dict(evidence=[note]))
        self.assertEqual(states(found), [("Half price", "source")])
        self.assertEqual(found["rows"][0]["where"], "picture")


class Rules(TestCase):
    def test_a_forbidden_word_and_a_button_are_against_a_rule(self):
        found = look("Master  in a DAY.", button="Shop now")
        self.assertEqual(
            states(found), [("master in a day", "rule"), ("Shop now", "rule")]
        )
        self.assertEqual(look("Clay.", button="explore classes")["rows"], [])

    def test_buttons_that_came_with_the_ads_are_no_rule(self):
        """load-ads takes them from the files, and nobody decided anything."""
        loaded = dict(BRAND, claims={}, forbidden_terms=[], voice=[NOT_WRITTEN])
        self.assertEqual(look("Clay.", button="Shop now", brand=loaded)["rows"], [])

    def test_a_brand_without_claims_gives_one_sentence_and_no_list(self):
        empty = dict(BRAND, claims={})
        found = look("Save 50%. The best class for $9!", brand=empty)
        self.assertEqual((found["rows"], found["say"]), ([], ""))
        self.assertIn("brand-rules", found["add"])
        # It still names the words that need a proof, each once.
        self.assertTrue(
            found["add"].startswith("Ask what proves “Save 50%”, “best” and “$9”. "),
            found["add"],
        )
        found = look("Save 50%. SAVE 50%. The best!", "Best of all.", brand=empty)
        self.assertIn("Ask what proves “Save 50%” and “best”. ", found["add"])
        many_ = look(" ".join(f"Save {n}%." for n in range(10, 19)), brand=empty)
        self.assertIn("“Save 15%” and 3 more. ", many_["add"])
        self.assertTrue(look("Clay.", brand=empty)["add"].startswith("No approved"))
        found = look("Master in a day.", brand=empty)
        self.assertEqual(states(found), [("master in a day", "rule")])
        self.assertNotIn("add", look("Clay."))

    def test_it_never_sounds_like_a_lawyer_or_like_meta(self):
        said = json.dumps(look("Save 30%. Master in a day until May 5*."), ensure_ascii=False)
        for word in ("legal", "compliant", "Meta", "—"):
            self.assertNotIn(word, said)


class Found(TestCase):
    def kinds(self, text):
        return [(kind, text[a:b]) for kind, a, b in claims.found(text)]

    def test_promises_that_real_ads_make(self):
        for text, kind in {
            "The world’s most comfortable sofa": "superlative",
            "Our most comfortable mattress yet": "superlative",
            "The most fun class ever": "superlative",
            "Maximum support for your back": "superlative",
            "Cushions that never sag": "promise",
            "It won't fade in the sun": "promise",
            "No loss of support": "promise",
            "Ships in 3-5 business days": "promise",
            "Delivered in two weeks": "promise",
            "Next-day delivery": "promise",
            "Fast shipping": "promise",
            "Stain-resistant fabric": "promise",
            "Waterproof covers": "promise",
        }.items():
            with self.subTest(text):
                self.assertEqual([found[0] for found in self.kinds(text)], [kind])

    def test_plain_words_that_look_like_a_promise(self):
        for text in (
            "Maximum 2 per person",
            "A maximum of 8 people",
            "Most people start here",
            "Make the most of spring",
            "Don’t break the bank",
            "Never miss a class",
            "Don’t tear it open",
            "Proof of purchase",
            "The proof is in the clay",
            "Bring your kid",
            "Shipping in Canada",
            "We ship on Mondays",
            "Ready in 5 days",
            "A sound idea",
        ):
            with self.subTest(text):
                self.assertEqual(self.kinds(text), [])

    def test_the_words_it_knows(self):
        for text, want in {
            "Get 20% off.": [("discount", "20% off")],
            "Was €1.250,00": [("price", "€1.250,00")],
            "Now 1 000 € less.": [("discount", "1 000 € less")],
            "Free tote on orders over USD 75.": [("discount", "Free")],
            "Book by Friday.": [("deadline", "by Friday")],
            "Offer ends October 5": [("deadline", "ends October 5")],
            "Only 3 seats left!": [("deadline", "Only 3 seats")],
            "The most trusted kiln": [("superlative", "most trusted")],
            "Our #1 clay": [("superlative", "#1")],
            "Results guaranteed": [("promise", "guaranteed")],
            "Loved by 2,000+ customers": [("promise", "2,000+ customers")],
            "100% cotton": [("promise", "100%")],
        }.items():
            with self.subTest(text):
                self.assertEqual(self.kinds(text), want)

    def test_words_that_only_look_like_a_claim_stay_quiet(self):
        for text in (
            "Feel free to come by.",
            "Gluten-free and sugar-free bread.",
            "A glaze free of lead.",
            "Bring your best friend.",
            "Show your best side.",
            "Best before the kiln cools.",
            "Most people start with a bowl.",
            "Made by hand, by the door.",
            "Eight wheels, eight seats.",
            "The 2026 class of 12 students.",
            "Interest rests on the forest floor.",
            "Open from 9 to 5.",
            "We may march on.",
        ):
            with self.subTest(text):
                self.assertEqual(self.kinds(text), [])

    def test_no_false_alarm_in_the_made_up_ads(self):
        import csv

        from src.creative_signal.contracts import ROOT

        rows = []
        for name in ("many-ads/my-ads/ads.csv", "board/first-ad.json"):
            path = ROOT / "examples" / name
            if path.suffix == ".csv":
                with path.open(encoding="utf-8-sig", newline="") as file:
                    rows += csv.DictReader(file)
        self.assertEqual(len(rows), 13)
        for row in rows:
            for text in (row["Headline"], row["Post text"], row["Button"]):
                self.assertEqual(self.kinds(text), [], text)
                self.assertEqual(claims.over(text, date(2026, 11, 3)), [], text)


class Dates(TestCase):
    def over(self, text, today="2026-11-03"):
        found = claims.over(text, date.fromisoformat(today))
        return [(text[a:b], str(on)) for a, b, on, _ in found]

    def test_a_date_that_is_over_is_named(self):
        for text, want in {
            "Until October 5.": "2026-10-05",
            "Until 5 Oct 2026.": "2026-10-05",
            "Ends 2026-10-05.": "2026-10-05",
            "October 1 to October 5": "2026-10-05",
            "From 1–5 October": "2026-10-05",
            "Our Halloween class": "2026-10-31",
            "This October, try clay.": "2026-10-31",
            "October sale": "2026-10-31",
        }.items():
            with self.subTest(text):
                self.assertEqual([on for _, on in self.over(text)], [want])

    def test_a_date_that_is_not_over_stays_quiet(self):
        for text in (
            "Until November 3.",
            "Until November 30.",
            "Since October 5, 2019.",
            "From October 5.",
            "October 28 to November 9",
            "Black Friday starts here.",
            "A Christmas mug.",
            "Until February 30.",
            "You may 5 times.",
            "On page 13-99-2026.",
            "2026-13-45",
        ):
            with self.subTest(text):
                self.assertEqual(self.over(text), [])

    def test_a_date_in_numbers_is_a_date(self):
        for text in ("Until 10/31 only", "Ends 31.10.2026", "Valid until 10/31/2026"):
            with self.subTest(text):
                self.assertEqual(len(self.over(text)), 1)
                self.assertIn(("source"), [state for _, state in states(look(text))])
        for text in ("Until 12/15 only", "Ends 15.12.2026", "Until 2/12/2026"):
            with self.subTest(text):  # 2/12 is December in some places.
                self.assertEqual(self.over(text), [])
        quiet = ("Mix 1/2 cup of slip", "Open 24/7", "Ends at 5.30", "Kiln firmware 1.2.20")
        for text in quiet:
            with self.subTest(text):
                self.assertEqual((self.over(text), look(text)["rows"]), ([], []))

    def test_the_year_turns(self):
        self.assertEqual(self.over("Until December 30.", "2027-01-02")[0][1], "2026-12-30")
        self.assertEqual(self.over("Until January 5.", "2026-12-30"), [])
        self.assertEqual(
            [str(claims._black_friday(y)) for y in (2024, 2025, 2026)],
            ["2024-11-29", "2025-11-28", "2026-11-27"],
        )
        self.assertEqual(
            [str(claims._easter(y)) for y in (2024, 2025, 2026)],
            ["2024-03-31", "2025-04-20", "2026-04-05"],
        )

    def test_a_season_is_only_a_question(self):
        """It’s summer somewhere else when it’s winter here."""
        (row,) = look("The summer sale is on.")["look"]
        self.assertIn("may be over", row["about"])
        self.assertIn("Ask which one is meant", row["why"])
        self.assertEqual(look("This autumn, try clay.")["look"], [])
        self.assertEqual(look("A summer bowl.")["look"], [])


class Closest(TestCase):
    def test_another_offer_than_the_closest_ad(self):
        near = dict(headline="Save 10% today.", text="", button="")
        (row,) = look("Save 30% today.", near=near, title="Mug")["look"]
        self.assertEqual(row["words"], "Save 30%")
        self.assertIn("“Mug” says: Save 10% today.", row["why"])
        self.assertEqual(look("Save 10% today.", near=near, title="Mug")["look"], [])
        self.assertEqual(look("Clay.", near=near, title="Mug")["look"], [])

    def test_what_the_labels_know_is_said_once(self):
        near = dict(headline="Save 10% today.", text="", button="")
        known = dict(near=near, title="Mug", offer="No offer → Discount.")
        (row,) = look("Save 30% today.", **known)["look"]
        self.assertEqual(row["why"], "Next to “Mug”: No offer → Discount.")

    def test_a_condition_that_only_the_other_ad_has(self):
        near = dict(headline="Save 30% on orders over $50.", text="", button="")
        rows = look("Save 30%.", near=near, title="Mug")["look"]
        self.assertEqual([row["about"] for row in rows], ["Maybe a missing condition"])
        self.assertIn("orders over $50", rows[0]["why"])
        whole = look("Save 30% on orders over $50.", near=near, title="Mug")
        self.assertEqual(whole["look"], [])

    def test_a_star_that_leads_nowhere(self):
        (row,) = look("Only $20*.")["look"]
        self.assertEqual((row["about"], row["words"]), ("A missing condition", "$20*"))
        self.assertEqual(look("Only $20*.", "*With a class pass.")["look"], [])


class Draft(TestCase):
    """The same through check-ad and on the page."""

    run_kit, confirm, page = (getattr(many.Command, n) for n in ("run_kit", "confirm", "page"))

    def setUp(self):
        many.Command.setUp(self)
        ads = [made.ad(1, Headline="Save 10% today."), made.ad(2)]
        made.write(self.ads, ads, made.days(1) + made.days(2))
        self.confirm()

    def test_check_ad_and_my_ads_say_the_same(self):
        path = self.workspace / "brand.json"
        brand = json.loads(path.read_text("utf8"))
        brand["claims"] = {"save": dict(SAVE, locations=list(brand["locations"]))}
        brand["claims"]["save"]["expires"] = "2099-01-01"
        path.write_text(json.dumps(brand), encoding="utf8")
        picture = made.picture(self.home / "new.png", 7)
        words = ("--headline", "Save 30% today.", "--text", SAVE["text"] + ".")
        found = self.run_kit("check-ad", picture, *words, "--permission", "yes")["claims"]
        self.assertEqual(states(found), [("Save 30%", "source"), ("Save 20%", "covered")])
        (draft,) = data_of(self.page())["fresh"]
        self.assertEqual(draft["claims"]["rows"], found["rows"])

    def test_a_draft_with_nothing_to_say_is_fine(self):
        picture = made.picture(self.home / "new.png", 7)
        words = ("--headline", "none", "--text", "none")
        found = self.run_kit("check-ad", picture, *words, "--permission", "yes")["claims"]
        self.assertEqual((found["rows"], found["look"], found["sentences"]), ([], [], []))
