"""Two ads with one picture can still promise something else. All fictional.

Each case has a name that stays (A1-...), so a report can point to it. The words that have
to be named are written here by hand. No rule of the kit works them out.
"""

import json

import test_new_ad_answer as answer

Case = answer.Twins.__base__  # The studio with its labels, ready for a new ad.
BODY = "Spend a Saturday afternoon at the wheel in our bright studio by the harbour."
# The words of two ads, and what the first line has to show of each.
PAIRS = {
    "A1-percent-or-dollars": ("Save 20% today", "Save $20 today", "20%", "$20"),
    "A1-from-8-or-only-8": ("Ages 8+ only", "Ages 8 only", "8+", "8"),
    "A1-under-or-over-5": ("Groups of <5 people", "Groups of >5 people", "<5", ">5"),
    "A1-no-interest": ("Pay later at 0%", "Pay later at 19%", "0%", "19%"),
    "A1-non-toxic": ("Non-toxic glazes", "Toxic glazes", "Non-toxic", "Toxic"),
    "A1-refund": ("Full refunds", "No refunds", "Full", "No"),
    "A1-guarantee": (
        "30-day guarantee on every class",
        "90-day guarantee on every class",
        "30",
        "90",
    ),
    "A1-guarantee-kind": (
        "Money-back guarantee on every class",
        "Satisfaction guarantee on every class",
        "Money-back",
        "Satisfaction",
    ),
    "A1-brackets": (
        "(no deposit) First class",
        "(no refunds) First class",
        "deposit",
        "refunds",
    ),
}
AS_ONE = "count as one idea"


class Drafts(Case):
    """Two new ads with the same picture file and the same post text."""

    def two(self, one, two, **more):
        for ident in self.listed():
            self.run_kit("check-ad", "--remove", ident)
        return [
            self.new(headline=words, text=BODY, **more)["ad"] for words in (one, two)
        ]

    def test_the_first_line_shows_what_differs_in_both_orders(self):
        for case, (one, two, mine, theirs) in PAIRS.items():
            for words, shown in (
                ((one, two), (mine, theirs)),
                ((two, one), (theirs, mine)),
            ):
                with self.subTest(case, first=words[0]):
                    first, second = self.two(*words)
                    listed = self.listed()
                    for ident, other, (here, there) in (
                        (first, second, shown),
                        (second, first, shown[::-1]),
                    ):
                        twin = self.fresh(ident)["twin"]
                        said = f"“{here}” here and “{there}” in {other}"
                        self.assertIn(said, twin["says"])
                        self.assertIn("Same picture", twin["says"])
                        self.assertEqual(listed[ident]["twin"], twin["says"])
                        self.assertNotIn(AS_ONE, twin["why"])
                        self.assertIn("before you combine them", twin["why"])
                        self.assertEqual(twin["ads"], [other])

    def test_a_sign_can_be_the_only_difference(self):
        for one, two, *shown in (
            ("✅ Hidden fees", "❌ Hidden fees", "✅", "❌"),
            ("We 👍 refunds", "We 👎 refunds", "👍", "👎"),
            ("Kids ↑ 5", "Kids ↓ 5", "↑", "↓"),
            ("Grade A+ clay", "Grade A clay", "+"),
            ("Save 20% today*", "Save 20% today", "*"),
        ):
            with self.subTest(one):
                _, second = self.two(one, two)
                twin = self.fresh(second)["twin"]
                for sign in shown:
                    self.assertIn(f"“{sign}”", twin["says"])
                self.assertNotIn(AS_ONE, twin["why"])

    def test_a_sign_without_a_meaning_is_no_difference(self):
        _, second = self.two("🎉 Free class!", "Free class")
        self.assertIn(AS_ONE, self.fresh(second)["twin"]["why"])

    def test_two_offers_with_other_pictures_are_named_in_a_note(self):
        first = self.new(headline="Save 20% today", text=BODY)["ad"]
        second = self.new(
            *self.media("vase.png"), headline="Save $20 today", text=BODY
        )["ad"]
        for ident, other, mine, theirs in (
            (second, first, "$20", "20%"),
            (first, second, "20%", "$20"),
        ):
            notes = " ".join(self.fresh(ident)["notes"])
            self.assertIn(f"“{mine}” here and “{theirs}” in {other}", notes)

    def test_equal_ads_still_count_as_one_idea(self):
        """Control A1-equal: the check has to say yes too."""
        for words in ("Save 20% today", "(no deposit) First class"):
            with self.subTest(words):
                for ident in self.two(words, words):
                    twin = self.fresh(ident)["twin"]
                    self.assertTrue(twin["says"].startswith("Almost the same as new-"))
                    self.assertIn(AS_ONE, twin["why"])
                    self.assertNotIn("differ", twin["why"])

    def test_another_size_of_the_same_offer_is_one_idea(self):
        """Control A1-resize: a wider file of one ad isn't another offer."""
        from PIL import Image

        paths = []
        with Image.open(self.file("new-ads/gift.png", of=".")) as picture:
            wide, high = picture.size
            for factor in (1, 0.75):
                path = self.home / f"gift-{factor}.png"
                picture.convert("RGB").resize(
                    (round(wide * factor), round(high * factor))
                ).save(path)
                paths.append(path)
        for path in paths:
            self.new(path, headline="Save 20% today", text=BODY)
        twin = self.fresh("new-002")["twin"]
        self.assertEqual(twin["says"], "Almost the same as new-001")
        self.assertIn(AS_ONE, twin["why"])

    def test_a_test_of_two_prices_may_stay_as_two_ads(self):
        """Control A1-price-test: nobody is told to remove one of them."""
        first, _ = self.two("First class for $20", "First class for $25")
        twin = self.fresh(first)["twin"]
        self.assertIn("keep both", twin["why"])
        self.assertIn("“$20” here and “$25” in", twin["says"])

    def test_a_missing_headline_is_no_difference_in_the_offer(self):
        """Control A1-placeholder: the kit's own note isn't a word of the ad."""
        first, _ = self.two("none", "none")
        twin = self.fresh(first)["twin"]
        self.assertIn(AS_ONE, twin["why"])
        self.assertNotIn("(no headline)", json.dumps(self.fresh(first)["twin"]))

    def test_one_ad_can_have_an_equal_and_a_changed_twin(self):
        self.new(headline="Save 20% today", text=BODY)
        self.new(headline="Save 20% today", text=BODY)
        self.new(headline="Save $20 today", text=BODY)
        twin = self.fresh("new-001")["twin"]
        self.assertIn("Almost the same as new-002", twin["says"])
        self.assertIn("“20%” here and “$20” in new-003", twin["says"])
        self.assertIn("new-002", twin["why"])


class Loaded(Case):
    """A new ad next to one that ran."""

    def like_mug(self, was, now):
        self.correct(was)
        text = next(
            row["Post text"] for row in self.rows("ads.csv") if row["Ad name"] == "Mug"
        )
        return self.new(*self.media("mug.png"), headline=now, text=text)

    def test_the_answer_itself_shows_what_differs(self):
        for case, (one, two, mine, theirs) in PAIRS.items():
            for was, now, there, here in (
                (one, two, mine, theirs),
                (two, one, theirs, mine),
            ):
                with self.subTest(case, now=now):
                    done = self.like_mug(was, now)
                    self.assertIn(
                        f"“{here}” here and “{there}” in “Mug”", done["answer"]
                    )
                    self.assertNotIn("Almost the same ad", done["answer"])
                    self.assertIn("before you combine them", done["means"])
                    row = self.fresh(done["ad"])
                    self.assertEqual(
                        (row["title"], row["means"]), (done["answer"], done["means"])
                    )
                    self.assertEqual(
                        self.listed()[done["ad"]]["answer"], done["answer"]
                    )
                    self.assertIn("words that differ", done["then"])

    def test_the_same_words_are_still_the_same_ad(self):
        done = self.like_mug("(no refunds) First class", "(no refunds) First class")
        self.assertEqual(done["answer"], "Almost the same ad")
        self.assertNotIn("differ", done["because"])

    def test_another_offer_shows_next_to_an_exact_match(self):
        """Mug has the same words. Shelf has the same picture and another offer."""
        text = next(
            row["Post text"] for row in self.rows("ads.csv") if row["Ad name"] == "Mug"
        )

        def change(rows):
            for row in rows:
                if row["Ad name"] in ("Mug", "Shelf"):
                    row["Post text"] = text
                    row["Headline"] = "Save 20% on your first class today"
                if row["Ad name"] == "Shelf":
                    row["Headline"] = "Save $20 on your first class today"

        self.edit("ads.csv", change)
        self.load("2026-11-03")
        done = self.new(
            *self.media("mug.png"),
            headline="Save 20% on your first class today",
            text=text,
        )
        self.assertEqual(done["answer"], "Almost the same ad")
        self.assertIn("“Shelf” has nearly the same words too", done["because"])
        self.assertIn("“20%” here and “$20” in “Shelf”", done["because"])

    def test_labels_alone_never_say_that_it_looks_alike(self):
        """Mug's words with another picture that is made the same way."""
        labels = self.of_gift()
        theirs = json.loads(self.labelled.read_text("utf8"))["ad-007"]
        for axis in ("asset_type", "visual_format"):
            labels["axes"][axis]["value"] = theirs["axes"][axis]["value"]
        mug = next(row for row in self.rows("ads.csv") if row["Ad name"] == "Mug")
        headline, text = f"Not {mug['Headline']}", mug["Post text"]
        name = self.new(headline=headline, text=text)["ad"]
        for note in labels["evidence"]:
            if note["source"] == "headline":
                note["note"] = f"“{headline}”"
            if note["source"] == "primary":
                note["note"] = f"“{text}”"
        done = self.reply(labels, name)
        self.assertIn("“Not” only here", done["answer"])
        self.assertIn("made the same way", done["answer"])
        self.assertNotIn("looks alike", done["answer"])

    def test_the_headlines_page_keeps_brackets_as_words(self):
        """A headline that starts with “(no” is a headline, not a missing one."""

        def change(rows):
            for row in rows:
                if row["Ad name"] in ("Mug", "Shelf"):
                    row["Headline"] = "(no deposit) Your first class at the wheel"

        self.edit("ads.csv", change)
        self.load("2026-11-03")
        rows = self.view()["words"]["headline"]
        self.assertIn(
            "(no deposit) Your first class at the wheel", [row["text"] for row in rows]
        )


class Labels(Case):
    """Labels and words are two kinds of evidence. Neither wins without a word."""

    def two(self, first, second, headlines):
        for ident in self.listed():
            self.run_kit("check-ad", "--remove", ident)
        names = []
        for headline, changes in zip(headlines, (first, second)):
            name = self.new(headline=headline, text=BODY)["ad"]
            labels = self.of_gift(**changes)
            labels["evidence"][0]["note"] = f"“{headline}”"
            self.reply(labels, name)
            names.append(name)
        return names

    def test_clear_labels_that_disagree_are_named_in_the_first_line(self):
        for angles in (("benefit", "objection"), ("objection", "benefit")):
            with self.subTest(angles):
                names = self.two(
                    dict(angle=angles[0]),
                    dict(angle=angles[1]),
                    ("Full refunds", "No refunds"),
                )
                for ident, (here, there) in zip(names, (angles, angles[::-1])):
                    twin = self.fresh(ident)["twin"]
                    self.assertIn("labels disagree", twin["says"])
                    self.assertIn("“Full”", twin["says"])
                    other = next(name for name in names if name != ident)
                    self.assertIn(
                        f"Reason: {here.capitalize()} here and {there.capitalize()}"
                        f" in {other}",
                        twin["why"],
                    )
                    self.assertNotIn(AS_ONE, twin["why"])

    def test_equal_words_with_other_labels_are_a_question_about_the_labels(self):
        names = self.two(
            dict(angle="benefit"), dict(angle="objection"), ("Full refunds",) * 2
        )
        twin = self.fresh(names[0])["twin"]
        self.assertIn("labels disagree", twin["says"])
        self.assertNotIn(AS_ONE, twin["why"])

    def test_labels_that_agree_do_not_hide_another_offer(self):
        names = self.two({}, {}, ("Save 20% today", "Save $20 today"))
        twin = self.fresh(names[0])["twin"]
        self.assertIn("“20%” here and “$20”", twin["says"])
        self.assertNotIn("labels disagree", twin["says"])
        self.assertNotIn(AS_ONE, twin["why"])

    def test_shared_labels_alone_are_called_that(self):
        """Case A1-labels-only (G): one picture, the same three labels, other words."""
        said = "Tall vases should never use grog."
        self.new(*self.media("vase.png"), headline=said)
        labels = json.loads(json.dumps(answer.OF_VASE))
        labels["evidence"][0]["note"] = f"“{said}”"
        done = self.reply(labels)
        self.assertNotIn("Almost the same ad", done["answer"])
        self.assertEqual(done["answer"], "Same picture, other words. The labels match")
        self.assertNotIn("says the same", done["because"])
        self.assertIn("the same question, audience and reason", done["because"])
        self.assertIn("didn’t check if both promise the same", done["because"])
        self.assertEqual(
            done["closest"][0]["says"], "The same question, audience and reason"
        )


del Case
