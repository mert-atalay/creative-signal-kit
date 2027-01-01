"""Acceptance tests for the last fixes of 1.8.0, written from its promises. All made up.

The promises stand in CHANGELOG.md, AGENTS.md and docs/many-ads.md. Somebody who didn’t
write the fixes wrote these tests, and 19 of them failed at first.
"""

import json
import unittest

import pottery
from draft_case import GIFT, MUG, MUG_WORDS, VASE, Draft
from page_numbers import data_of
from PIL import Image
from test_accept_review28 import OTHER, Check
from test_first_labels import Careful
from test_offer_said_twice import amount, sale
from test_offers_now import Loaded, offer

from src.creative_signal import claims
from src.creative_signal.quotes import sentences

ONCE_MORE, LOADED = "once more", "loaded already"
LIKE = "similar"


class TheSameAgain(Draft):
    """1. The same file with the same words is the answer, and it stays that."""

    def setUp(self):
        super().setUp()
        self.mug = self.loaded("mug.png")

    def told(self, ident):
        reply = self.check(ident)
        return reply, reply["different"]

    def is_the_mug(self, ident):
        reply, found = self.told(ident)
        self.assertIn(f"“Mug” {ONCE_MORE}", found["says"])
        self.assertEqual(found["like"][0]["ad"], MUG)
        self.assertNotIn("run_next", reply)

    def test_it_stays_after_readings_drafts_and_a_look_at_the_sheets(self):
        first = self.add(self.mug, *MUG_WORDS, "--button", "Explore classes")
        self.is_the_mug(first)
        second = self.add(self.mug, *MUG_WORDS, "--button", "Explore classes")
        self.whole(first, VASE, "same", "same")
        self.first(first, VASE, LIKE, LIKE)
        self.whole(first, MUG, OTHER, OTHER)
        for ident in (first, second):
            self.is_the_mug(ident)
        self.assertIn(ONCE_MORE, self.card(first)["different"]["says"])

    def test_it_stays_if_the_labels_of_the_two_disagree(self):
        ident = self.add(self.mug, *MUG_WORDS)
        labels = json.loads((pottery.EXAMPLE / "labels.json").read_text("utf8"))[MUG]
        labels["code"] = self.check(ident, "--to-label")["to_label"][0]["code"]
        labels["axes"]["need"]["value"] = "first_visit"
        path = self._save("labels.json", {ident: labels})
        self.check(ident, "--labels", path, "--assistant", "example")
        self.is_the_mug(ident)

    def test_an_earlier_version_and_a_whole_carousel_count_too(self):
        text = "Come in, hang up your coat and pick an apron. We’ll show you the rest."
        ident = self.add(self.loaded("door.png"), "Your first class starts here.", text)
        self.assertIn(f"“Door” {ONCE_MORE}", self.told(ident)[1]["says"])
        cards = [self.loaded(f"hour-{n}.png") for n in (1, 2, 3)]
        said = "Centre the clay, open it, then pull up the wall. One step at a time."
        words = ("--headline", "Your first hour at the wheel.", "--text", said)
        for some, same in ((cards, True), (cards[::-1], False), (cards[:2], False)):
            with self.subTest(cards=len(some), same=same):
                ident = self.run_kit("check-ad", *some, *words, "--permission", "yes")["ad"]
                found = self.told(ident)[1]
                self.assertEqual(found["kind"] == "close_variation", same)

    def test_a_picture_that_was_saved_again_is_not_the_same_file(self):
        path = self.home / "again.png"
        with Image.open(self.mug) as image:
            image.save(path, compress_level=1)
        reply, found = self.told(self.add(path, *MUG_WORDS))
        self.assertNotIn(ONCE_MORE, json.dumps(found))
        self.assertIn(MUG, reply["run_next"])

    def test_one_changed_amount_is_named(self):
        for old, new, sign in (
            ("Save $20 on mugs.", "Save 20% on mugs.", "20%"),
            ("Save $20 on mugs.", "Save $25 on mugs.", "$25"),
            ("Save $20 on mugs.", "Save €20 on mugs.", "€20"),
            ("Save $20 on mugs.", "Save $20* on mugs.", "*"),
            ("Now 1,500 $.", "Now 1,50 $.", "1,50 $"),
        ):
            with self.subTest(new):
                self.one_ad(7, Headline=old)
                reply, found = self.told(self.add(self.mug, new, MUG_WORDS[1]))
                self.assertNotIn(ONCE_MORE, json.dumps(found))
                self.assertIn(f"“{sign}”", reply["because"])
                self.run_kit("check-ad", "--remove", reply["ad"])

    def test_another_button_is_named(self):
        """Even a planned test of the button is “the same one twice”."""
        for more in ((), ("--testing", "button")):
            with self.subTest(more):
                words = (*MUG_WORDS, "--button", "See the studio", *more)
                _, found = self.told(self.add(self.mug, *words))
                self.assertRegex(json.dumps(found or {}), "button")
                self.assertNotIn("Don’t load it", (found or {}).get("test", ""))

    def test_nobody_knows_the_words_of_a_catalog_ad(self):
        """People saw a product name in the headline, and the new ad has none."""
        self.one_ad(7, Headline="{{product.name}}", Post_text="Free delivery this week.")
        _, found = self.told(self.add(self.mug, "none", "Free delivery this week."))
        self.assertNotIn("the same words", (found or {}).get("says", ""))


class TwoDrafts(Check):
    """1. “This ad is loaded already” is only true for an ad that ran."""

    def setUp(self):
        super().setUp()
        for _ in range(2):
            self.new()
            self.read("ad-002", "same", OTHER, (OTHER, LIKE))

    def test_a_copy_of_another_draft_is_not_loaded(self):
        """None of the two was ever loaded, and both are refused."""
        reply = self.now()
        self.assertNotIn(LOADED, reply["then"])
        self.assertNotIn("Don’t load it", reply["different"]["test"])

    def test_an_unlabelled_copy_gets_one_instruction(self):
        """“Nobody has to label anything for it. Label this ad.”"""
        picture = self.plain("pot.png", "#997755")
        for _ in range(2):
            ident = self.add(picture, "A pot for two", "Come by on Friday.")
        said = self.check(ident)["then"]
        self.assertFalse("Nobody has to read or label" in said and "label this ad" in said, said)


class ANo(Careful):
    """2. A no works at once, for one ad."""

    def label(self, labels=pottery.EXAMPLE / "labels.json"):
        return super().label(labels)

    def setUp(self):
        super().setUp()
        self.unsure()

    def tag(self, ad, key="need"):
        row = next(row for row in self.data()["ads"] if row["ad"] == ad)
        one = next(label for label in row["labels"] if label["key"] == key)
        return one["value"], one["state"]

    def asked(self, answer="need=first_visit"):
        rows = self.run_kit("save-labels")["ask"]
        return next((row for row in rows if row["answer"] == answer), None)

    def correct(self, ad, value):
        return self.run_kit("save-labels", "--correct", f"{ad}:need={value}")

    def test_only_this_ad_changes_and_the_others_still_wait(self):
        old = self.asked()
        self.correct("ad-003", "teacher_time")
        self.assertEqual(self.tag("ad-003"), ("teacher_time", "sure"))
        self.assertEqual(self.tag("ad-003", "intended_audience")[1], "check")
        for ad in ("ad-002", "ad-004", "ad-005", "ad-006"):
            self.assertEqual(self.tag(ad)[1], "check", ad)
        # The old yes was also about the ad that got a no.
        with self.assertRaisesRegex(ValueError, "changed after you asked"):
            self.again(old["if_yes"])
        self.again(self.asked()["if_yes"])
        self.assertEqual(self.tag("ad-003"), ("teacher_time", "sure"))
        self.assertEqual(self.tag("ad-002"), ("first_visit", "sure"))

    def test_a_no_after_i_do_not_know(self):
        row = self.asked("need=choose_clay")
        self.again(row["if_unknown"])
        self.correct("ad-006", "first_visit")
        self.assertEqual(self.tag("ad-006"), ("first_visit", "sure"))
        self.assertEqual(self.tag("ad-007"), ("choose_clay", "check"))

    def test_a_wrong_value_changes_nothing(self):
        for value in ("nothing_like_it", "inapplicable"):
            with self.assertRaises(ValueError):
                self.correct("ad-003", value)
        self.assertEqual(self.tag("ad-003")[1], "check")

    def test_the_value_it_has_is_a_yes_for_this_ad(self):
        """It says “saved”, and the label waits as before."""
        reply = self.correct("ad-003", "first_visit")
        self.assertTrue(reply["saved"])
        self.assertEqual(self.tag("ad-003"), ("first_visit", "sure"))


def aside(text, line, *more, condition=None):
    """An offer of 20% whose label put this line under not_terms."""
    terms = [amount("saving", "20%"), *more]
    return sale(*terms, text=text, line=line, not_terms=(line,), condition=condition)


class InItsOwnSentence(unittest.TestCase):
    """3. Words of the offer’s own sentence that were set aside are a question."""

    def asks(self, rows):
        for text, part, *more in rows:
            with self.subTest(text, part=part):
                found = aside(text, part, *more)
                self.assertTrue(found["doubt"], "The offer counts.")
                self.assertIn(part, found["doubt"])

    def test_the_usual_ways(self):
        context = amount("context", "24.")
        self.asks(
            (
                ("Save 20% for members only.", "for members only"),
                ("Save 20%, members only.", "members only"),
                ("Save 20% (new customers only).", "(new customers only)"),
                ("Save 20% with code GLAZE20.", "with code GLAZE20"),
                ("Spare 20% bis 24. Dezember.", "bis 24. Dezember", context),
                ("Spare 20% bis zum 24. Dezember.", "bis zum 24. Dezember", context),
                ("Spare 20% ab deinem 3. Kurs.", "ab deinem 3. Kurs", amount("context", "3.")),
            )
        )

    def test_behind_a_colon_dots_or_a_new_line(self):
        """`_part_of_it` takes that for the end of a sentence."""
        self.asks(
            (
                ("Save 20%: new customers only.", "new customers only"),
                ("Save 20%\nfor members only.", "for members only"),
                ("Save 20% on mugs\nwith your first order.", "with your first order"),
                ("Save 20% … only for members.", "only for members"),
            )
        )

    def test_one_word_or_a_date_in_digits(self):
        """Less than two words are never asked about."""
        date = lambda day: amount("context", day)
        self.asks(
            (
                ("Members save 20%.", "Members"),
                ("Neukunden sparen 20%.", "Neukunden"),
                ("Save 20% online.", "online"),
                ("Save 20% today.", "today"),
                ("Save 20% until 5/12.", "until 5/12", date("5/12")),
                ("Spare 20% bis 24.12.", "bis 24.12", date("24.12")),
            )
        )

    def test_more_than_the_condition_that_the_label_has(self):
        """The condition has the day, and the line has the day and for whom."""
        text, line = "Save 20% for new members on Mondays.", "for new members on Mondays"
        self.assertTrue(aside(text, line, condition="on Mondays")["doubt"])

    def test_the_part_before_a_german_date(self):
        """“Bis 24.” counts as a sentence, so the last day gets lost."""
        found = sale(
            amount("saving", "20%"), text="Bis 24. Dezember 20% sparen.",
            full_sentence="Dezember 20% sparen.", line="ZUR BOX",
            not_terms=("ZUR BOX", "Bis 24."), condition=None,
        )
        self.assertTrue(found["doubt"])

    def test_a_line_that_cannot_limit_it_needs_no_question(self):
        for line in ("Made to be used", "Small plates. Long evenings."):
            self.assertIsNone(aside("Save 20% on mugs.", line)["doubt"])

    def test_what_the_labeller_can_correct_comes_first(self):
        seen = [dict(surface="picture", part=1, state="inspected")]
        found = sale(text="Save 20% on mugs.", condition=None, video=True, inspection=seen)
        self.assertIn("amount", found["doubt"])
        self.assertFalse(found["ask"])


class OnALineOfItsOwn(unittest.TestCase):
    """3. docs/vision.md: a line under not_terms can still change the offer."""

    def asks(self, *lines):
        for line in lines:
            with self.subTest(line):
                self.assertTrue(aside("Save 20% on mugs.", line)["ask"])

    def test_in_english(self):
        self.asks("For members only", "Until 24 December", "Min. order $50", "Use code GLAZE20")

    def test_in_german(self):
        """The offer counts without its condition."""
        self.asks(
            "Nur für Neukunden", "Nur für Mitglieder", "Nur bis 24. Dezember",
            "Nur bis Sonntag", "Ab 50 € Einkauf", "Nur online",
        )


class GermanNumbers(unittest.TestCase):
    """3. “A German ‘3. Kurs’ or ‘24. Dezember’ no longer ends a sentence.”"""

    def whole(self, *texts):
        for text in texts:
            with self.subTest(text):
                self.assertEqual(sentences(text), [text])

    def test_after_an_article(self):
        self.whole("Zum 24. Dezember 20% Rabatt.", "Nach deinem 3. Kurs gratis.", "Jede 5. Stunde gratis.")

    def test_without_an_article(self):
        """That is how shops write a last day."""
        self.whole(
            "20% Rabatt bis 24. Dezember.", "Nur bis 24. Dezember: 20% Rabatt.",
            "Ab 3. Kurs 20% Rabatt.", "Am Samstag, 24. Dezember, 20% Rabatt.",
            "Vom 1. Januar bis 3. Februar 20% Rabatt.",
        )

    def test_a_real_end_stays_one(self):
        for text in ("Kinder bis 12. Jetzt buchen.", "Open from 9 to 5. Free tea."):
            self.assertEqual(len(sentences(text)), 2, text)


class Codes(unittest.TestCase):
    """3. The number of a discount code is no amount."""

    def test_codes(self):
        for code in ("GLAZE20", "SAVE15", "“KILN07”"):
            text, limit = f"Save 20% with code {code}.", f"with code {code}"
            self.assertIsNone(aside(text, "ZUR BOX", condition=limit)["doubt"], code)

    def test_a_real_amount_behind_a_code(self):
        for more in ("over $50", "ab CHF50", "and $15 more"):
            text = f"Save 20% with code GLAZE15 {more}."
            found = aside(text, "ZUR BOX", condition="with code GLAZE15")
            self.assertTrue(found["doubt"], more)


class OfferWithCommands(Loaded):
    """3. The same with the commands, as an assistant saves it."""

    posts = (
        "Your first class is free for new students.",
        "Your first class is free: new students only.",
    )

    def saved(self, name, post, line):
        ends = ("Kiln Leaf", "Learn more")
        tag = offer(full_sentence=post, ending="complete", not_terms=[*ends, line])
        self.save({name: tag})
        return self.state(name)

    def test_words_in_the_sentence(self):
        self.assertEqual(self.saved("ad-001", self.posts[0], "for new students"), "check")

    def test_words_behind_a_colon(self):
        """The free class counts for everybody."""
        self.assertEqual(self.saved("ad-002", self.posts[1], "new students only"), "check")


class BeganLater(pottery.Studio):
    """4. An ad that ran only a part of the days got no little spend, and not more."""

    BOWL, SEAT = 9, 5  # On since October 22 and since October 30, and the files begin before.

    def lists(self, made):
        """What the page and the command say, if the two ads were made on this day."""

        def change(rows):
            for row in rows:
                if pottery.of(row, self.BOWL) or pottery.of(row, self.SEAT):
                    row["Created"] = made or row["Created"]

        def cheap(row):
            row[pottery.BOOKINGS] = "9"

        self.edit("ads.csv", change)
        self.results(cheap, lambda row: pottery.of(row, self.SEAT))
        self.load()
        page = {row["key"]: [ad["ad"] for ad in row["ads"]] for row in self.view()["moved"]["lists"]}
        told = {row["title"]: [ad["ad"] for ad in row["ads"]] for row in self.ask("changed")["lists"]}
        self.assertEqual(page.get("up"), told.get("Spend is growing"))
        return page

    def test_ads_that_were_made_shortly_before(self):
        page = self.lists(None)
        self.assertNotIn("ad-009", page["up"])
        self.assertNotIn("cheap", page)

    def test_ads_that_were_made_long_before_they_ran(self):
        """4 days next to 7 are “Spend is growing”, and 3 of 28 are little spend."""
        page = self.lists("2026-05-01")
        self.assertNotIn("ad-009", page["up"])
        self.assertNotIn("ad-005", page.get("cheap", []))


class NextTest(Check):
    """5. The next test names the ad that works well and what else differs."""

    def test_the_good_one_and_only_the_words_that_differ(self):
        self.one_ad(5, Headline=GIFT, Post_text="none")
        self.new(more=("--button", "Book now"))
        self.read("ad-005-v2", "same", OTHER, (OTHER, LIKE))
        said = self.now()["different"]["test"]
        self.assertIn("“Seat”", said)
        self.assertIn("the button differs too", said)
        self.assertNotIn("headline", said)
        self.read("ad-002", "same", OTHER, (OTHER, LIKE))
        self.read("ad-003", "same", OTHER, (OTHER, LIKE))
        found = self.now()["different"]
        self.assertIn("next to “First hour”", found["test"])  # It clearly works well.
        for part in ("the headline", "the post text", "the button"):
            self.assertIn(part, found["test"])
        self.assertIn("“Apron” costs more", found["keep"])


class SameHeadline(Draft):
    """5. An ad with the same headline under other post text is named."""

    def said(self, file, headline, text):
        notes = self.check(self.add(file, headline, text))["notes"]
        return " ".join(note for note in notes if "headline is the same" in note)

    def test_it_is_named(self):
        file = self.plain("pot.png", "#997755")
        self.assertIn("“Mug”", self.said(file, MUG_WORDS[0], "Come by on Friday."))
        self.assertEqual(self.said(file, "Another line", "Come by on Friday."), "")

    def test_another_amount_is_another_headline(self):
        """“$20” and “20%” count as the same headline."""
        self.one_ad(7, Headline="Save $20 on mugs.")
        file = self.plain("pot.png", "#997755")
        self.assertEqual(self.said(file, "Save 20% on mugs.", "Come by on Friday."), "")

    def test_the_same_post_text_is_no_other_post_text(self):
        """Door has exactly these words now, and this picture had others before."""
        text = "Come in, hang up your coat and pick an apron. We’ll show you the rest."
        said = self.said(self.loaded("door.png"), "The red door is ours.", text)
        self.assertNotIn("other post text", said)


class Small(Draft):
    """6. Catalog fields, and an opening that shows no benefit."""

    def test_two_drafts_with_the_same_fields_share_no_words(self):
        file = self.plain("pot.png", "#997755")
        words = "{{product.name}}", "{{product.description}} | {{product.price}}"
        for _ in range(2):
            reply = self.check(self.add(file, *words))
        self.assertIsNone(reply["twin"])
        self.assertNotIn(LOADED, reply["then"])
        self.assertIn("catalog", " ".join(reply["notes"]))
        self.assertIn("nobody checked them", reply["claims"]["say"])

    def opening(self, left, right, promise):
        self.whole("new-001", MUG, promise=OTHER, template="same")
        form = self.run_kit("compare-ads", "new-001", MUG, "--opening-only")
        side = lambda gain: dict(part=1, detail="What is there", gain=gain)
        reply = dict(code=form["code"], visual=LIKE, promise=promise)
        path = self._save("o.json", reply | dict(left=side(left), right=side(right)))
        self.run_kit("compare-ads", "new-001", MUG, "--openings", path, "--remember")
        return self.different()

    def test_one_side_without_a_benefit_settles_it_both_ways(self):
        self.assertEqual(self.opening("A present", None, OTHER)["kind"], "message_variation")
        # If only the new ad shows none, nobody notices its new promise.
        self.assertEqual(self.opening(None, "A good mug", OTHER)["kind"], "close_variation")


class OnlyMeta(pottery.Studio):
    """6. A link that only leads to Meta is no landing page."""

    def test_links(self):
        none = ("http://fb.me/", "https://fb.com/?ref=ad", "https://www.facebook.com/", "https://m.me/")
        real = ("https://fb.me/glaze-class", "https://harbour.kilnleaf.example/fb.me")
        links = dict(enumerate((*none, *real), 5))

        def change(rows):
            for row in rows:
                row["Link"] = links.get(int(row["Ad ID"][-3:]), row["Link"])

        self.edit("ads.csv", change)
        self.load()
        ads = {ad["ad"]: ad for ad in data_of(self.page())["ads"]}
        for n, link in links.items():
            with self.subTest(link):
                ad = ads[f"ad-{n:03d}"]
                self.assertEqual(ad["page"] == "", link in none)
                self.assertEqual("address of Meta" in " ".join(ad["notes"]), link in none)


class Claims(unittest.TestCase):
    """7. Savings in words, and what something is worth."""

    def kinds(self, text):
        return [kind for kind, _, _ in claims.found(text)]

    def all_are(self, kind, *texts):
        for text in texts:
            with self.subTest(text):
                self.assertIn(kind, self.kinds(text))

    def test_a_saving_without_an_amount(self):
        self.all_are(
            "discount", "Save on bundles", "SAVE ON EVERY ORDER", "Save when you buy two",
            "Save more with a set", "Save big this week", "You save on bundles",
        )

    def test_a_saving_in_other_common_words(self):
        """The kit says that it found no discount in these words."""
        self.all_are(
            "discount", "Bundle and save", "Buy more, save more", "Save money on mugs",
            "Save even more on bundles", "Save with our bundles",
        )

    def test_other_kinds_of_saving_stay_quiet(self):
        for text in (
            "Save on time.", "Save your seat", "Save a spot", "Save the date",
            "Save time on glazing", "Save this post", "Save for later", "Save on space",
        ):
            with self.subTest(text):
                self.assertEqual(self.kinds(text), [])

    def test_time_and_space_in_a_longer_sentence(self):
        """“Save on time” is quiet, and one more word makes it a discount."""
        for text in ("Save on prep time", "Save on your time", "Save on counter space"):
            with self.subTest(text):
                self.assertEqual(self.kinds(text), [])

    def other_offer(self, worth):
        new = dict(headline="The full course.", text=f"Glaze kit {worth} inside.")
        near = dict(headline="Save $60 on the full course.", text="Glaze kit inside.")
        return [*claims._next_to(new, near, "Course", "")]

    def test_what_a_part_is_worth(self):
        for worth in ("(value $380)", "(Value: $380)", "worth $380", "valued at $380"):
            self.assertEqual(self.other_offer(worth), [], worth)

    def test_what_a_part_is_worth_in_other_common_words(self):
        """It asks if the offer of $380 is right, next to “Save $60”."""
        for worth in ("($380 value)", "worth over $380", "with a value of $380",
                      "im Wert von 380 €", "d’une valeur de 380 $"):
            with self.subTest(worth):
                self.assertEqual(self.other_offer(worth), [])

    def test_savings_gifts_and_last_days_in_other_languages(self):
        """“The usual words in seven other languages” miss these."""
        self.all_are("discount", "Bis zu 20 % sparen", "Bis zu 50 € sparen", "Kostenfreier Versand",
                     "Risparmi 20 €", "20 TL tasarruf")
        self.all_are("deadline", "Letzter Tag", "Letzte Chance", "Ultimi giorni", "Últimos dias",
                     "Laatste dag")


del Check, Careful, Loaded  # Their own tests run in their own files.


if __name__ == "__main__":
    unittest.main()
