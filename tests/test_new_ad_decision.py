"""What a new ad shares with one that ran, what is new, and if that is a test."""

import json

import ads_folder as made
from new_case import LONG, Base, Case, scene
from PIL import Image

HEAD, TEXT = "Your first class starts here.", "Hang up your coat and pick an apron."
# What the loaded ads have. Without it on the new ad too, nothing can be a test.
BUTTON = ("--button", "Learn more")


def checks(done):
    return {
        row["about"]: (row["says"], row["state"]) for row in done["decision"]["checks"]
    }


class Loads(Case):
    def load(self, rows, days, **pictures):
        """A new workspace with these ads. `pictures` says what each file shows."""
        Base.setUp(self)
        self.start()
        made.write(self.ads, rows, days)
        for name, kind in pictures.items():
            scene(self.ads / f"media/{name.replace('_', '-')}.png", kind)
        self.confirm()

    def start(self):
        """What a workspace has before its ads."""


class Tests(Loads):
    """The same picture with one other line can be a test. Only a person knows that."""

    def one(self, *more, kind="door", headline="Come and see the wheel.", text=TEXT):
        return self.new(kind, *more, headline=headline, text=text)

    def test_a_headline_test_that_someone_wants(self):
        done = self.one("--testing", "headline", *BUTTON)
        self.assertEqual(
            done["answer"][:52],
            "A test of the headline, next to “Made-up ad 1”. Check"[:52],
        )
        self.assertIn("“Come and see the wheel", done["answer"])
        self.assertEqual(
            checks(done)["As a test"][0],
            "You test the headline, and only that differs.",
        )
        self.assertIn("run both to the same people", done["decision"]["next"])
        self.assertNotIn("to_label", done)
        self.assertEqual(self.fresh()[0]["kind"], "")

    def test_without_that_word_it_is_only_a_possible_test(self):
        done = self.one(*BUTTON, headline="Your first class starts today.")
        self.assertNotIn("A test of", done["answer"])
        said = checks(done)["As a test"][0]
        self.assertEqual(
            said,
            "Only the headline differs. It can be a test of that, if you mean it as one."
            " Nobody said so.",
        )
        self.assertIn("Read the words that differ", done["decision"]["next"])

    def test_two_changes_are_no_test_of_one(self):
        done = self.one("--testing", "headline", text="Every class starts at nine.")
        self.assertIn(
            "but the post text differs too. So the result can’t say which one did it.",
            checks(done)["As a test"][0],
        )
        self.assertNotIn("A test of", done["answer"])

    def test_a_test_of_something_that_did_not_change(self):
        done = self.one("--testing", "headline", headline=HEAD)
        self.assertIn("but it is the same in both.", checks(done)["As a test"][0])

    def test_another_button_is_seen(self):
        rows = [made.ad(1, Headline=HEAD, Button="Learn more", **{"Post text": TEXT})]
        self.load(rows, made.days(1), ad_1="door")
        done = self.one("--button", "Book now", "--testing", "button", headline=HEAD)
        self.assertEqual(done["answer"], "A test of the button, next to “Made-up ad 1”")
        self.assertIn("The button differs.", checks(done)["Words"][0])

    def test_a_picture_file_can_differ_despite_identical_supplied_words(self):
        done = self.one("--testing", "picture", *BUTTON, kind="rings", headline=HEAD)
        self.assertEqual(
            done["answer"], "The picture file differs from “Made-up ad 1”. Check the artwork"
        )
        self.assertEqual(checks(done)["Words"][1], "same")
        self.assertIn("A single change isn’t verified", checks(done)["As a test"][0])

    def test_an_exact_copy_has_one_next_step(self):
        done = self.one(headline=HEAD)
        self.assertEqual(done["answer"], "Almost the same ad")
        self.assertIn("Don’t run it next to “Made-up ad 1”", done["decision"]["next"])

    def test_the_word_can_be_taken_back(self):
        done = self.one("--testing", "headline", *BUTTON)
        self.assertIn("A test of", done["answer"])
        done = self.run_kit("check-ad", done["ad"], "--testing", "none")
        self.assertNotIn("A test of", done["answer"])

    def test_a_sign_on_the_picture_is_a_second_change(self):
        sign = "#2F6BFF"
        path = scene(self.home / "sign.png", "door", sign=sign)
        words = ("--headline", "Come and see the wheel.", "--text", TEXT)
        done = self.run_kit("check-ad", path, *words, "--testing", "headline")
        self.assertNotIn("A test of", done["answer"])
        self.assertEqual(checks(done)["Picture"], ("Nearly the same picture.", "near"))
        self.assertIn("The picture isn’t quite the same", checks(done)["As a test"][0])
        self.assertIn("Use the same picture in both", done["decision"]["next"])

    def test_a_small_change_of_the_picture_also_needs_a_check(self):
        path = scene(self.home / "sign.png", "door", sign="#2F6BFF")
        words = ("--headline", HEAD, "--text", TEXT, *BUTTON)
        done = self.run_kit("check-ad", path, *words, "--testing", "picture")
        said = checks(done)["As a test"][0]
        self.assertNotIn("same in both", said)
        self.assertEqual(
            done["answer"], "The picture file differs from “Made-up ad 1”. Check the artwork"
        )
        self.assertIn("Check both pictures", done["decision"]["next"])

    def test_the_same_picture_saved_again_keeps_the_test(self):
        """Meta saves every picture again, so the file of an ad that ran is never yours."""
        path = self.home / "again.jpg"
        with Image.open(self.ads / "media/ad-1.png") as image:
            image.convert("RGB").resize((540, 540)).save(path, quality=70)
        words = ("--headline", "Come and see the wheel.", "--text", TEXT, *BUTTON)
        done = self.run_kit("check-ad", path, *words, "--testing", "headline")
        self.assertIn("A test of the headline", done["answer"])
        self.assertIn(
            "The picture is another file, and the kit sees no change in it.",
            checks(done)["As a test"][0],
        )

    def test_signs_and_capitals_are_a_change_too(self):
        loud = "HANG UP YOUR COAT 🎉 and pick an apron!!!"
        done = self.one("--testing", "headline", *BUTTON, text=loud)
        self.assertNotIn("A test of", done["answer"])
        self.assertIn("Only signs or capitals", self.words(text=loud, headline=HEAD))
        done = self.one(
            "--testing", "headline", *BUTTON, headline="Your first class starts here 🎉"
        )
        self.assertEqual(
            done["answer"], "A test of the headline, next to “Made-up ad 1”"
        )

    def test_another_kind_of_apostrophe_is_no_change(self):
        rows = [made.ad(1, Headline="It's warm", **{"Post text": 'Say "hi"  to us.'})]
        self.load(rows, made.days(1), ad_1="door")
        words = dict(headline="It’s warm", text="Say “hi” to us.")
        done = self.one("--testing", "button", **words)
        self.assertIn("The same.", checks(done)["Words"][0])

    def words(self, **said):
        return checks(self.one(**said))["Words"][0]

    def test_the_other_half_is_the_ad_that_fits_and_not_the_one_that_spent_more(self):
        rows = [
            made.ad(1, Headline="Glaze nights", **{"Post text": "Pick a color."}),
            made.ad(2, Headline=HEAD, **{"Post text": TEXT}),
        ]
        for much in ("50.00", "1.00"):
            with self.subTest(much):
                days = made.days(1, spend=much) + made.days(2, spend="5.00")
                self.load(rows, days, ad_1="door", ad_2="door")
                done = self.one("--testing", "headline", *BUTTON)
                self.assertIn("next to “Made-up ad 2”", done["answer"])
                self.assertIn("ad-002", [row["ad"] for row in done["closest"]])

    def test_an_earlier_version_is_no_other_half(self):
        rows = [
            made.ad(1, Headline=HEAD, Files="ad-1.png", **{"Post text": TEXT}),
            made.ad(1, Headline="Stoneware or porcelain?", Files="ad-2.png")
            | {"Post text": LONG, "Version start date": "2026-10-04"},
        ]
        self.load(rows, made.days(1), ad_1="door", ad_2="stripes")
        done = self.one("--testing", "headline")
        self.assertNotIn("A test of", done["answer"])
        self.assertIn("shows something else now", checks(done)["As a test"][0])

    def test_an_ad_that_meta_mixes_is_no_other_half(self):
        rows = [made.ad(1, Headline=HEAD, Format="mixed", **{"Post text": TEXT})]
        self.load(rows, made.days(1), ad_1="door")
        done = self.one("--testing", "headline")
        self.assertNotIn("A test of", done["answer"])
        self.assertIn("Meta swaps", checks(done)["As a test"][0])

    LATER = {"Version start date": "2026-10-04"}
    BLUE = "#2F6BFF"

    def ad(self, n=1, text=TEXT, **cells):
        return made.ad(n, Headline=HEAD, **{"Post text": text}, **cells)

    def picture(self, name, **how):
        path = scene(self.home / name, "door", **how)
        return path

    def test_a_change_in_the_picture_is_not_nothing_new(self):
        words = ("--headline", HEAD, "--text", TEXT)
        done = self.run_kit(
            "check-ad", self.picture("sign.png", sign=self.BLUE), *words
        )
        self.assertEqual(done["answer"], "Almost the same ad. Look at both pictures")
        self.assertIn("isn’t quite the same", done["decision"]["next"])
        self.assertNotIn("nothing new", done["decision"]["next"] + done["means"])

    def test_a_copy_of_the_ad_that_runs_now_is_no_earlier_version(self):
        """The version before it spent more, and it looks or reads nearly the same."""
        rows = [
            self.ad(Files="ad-1.png", Button="Learn more"),
            self.ad(Files="ad-1.png", Button="Book now") | self.LATER,
        ]
        self.load(rows, made.days(1), ad_1="door")
        for button, now in (("Book now", True), ("Learn more", False)):
            with self.subTest(button):
                done = self.one("--button", button, headline=HEAD)
                said = " ".join([*done["notes"], done["decision"]["next"]])
                self.assertEqual("shows something else now" in said, not now)
                self.assertEqual("Don’t run it next to" in said, now)
        rows = [self.ad(Files="ad-1.png"), self.ad(Files="ad-2.png") | self.LATER]
        Base.setUp(self)
        made.write(self.ads, rows, made.days(1))
        scene(self.ads / "media/ad-1.png", "door")
        scene(self.ads / "media/ad-2.png", "door", sign=self.BLUE)
        self.confirm()
        path = self.home / "again.jpg"
        with Image.open(self.picture("sign.png", sign=self.BLUE)) as image:
            image.convert("RGB").resize((540, 540)).save(path, quality=80)
        done = self.run_kit("check-ad", path, "--headline", HEAD, "--text", TEXT)
        self.assertNotIn("something else now", " ".join(done["notes"]))
        self.assertIn("Don’t run it next to", done["decision"]["next"])

    def test_the_ads_own_tall_picture_is_the_same_picture(self):
        Base.setUp(self)
        rows = [self.ad() | {"Other placements": "tall.png"}]
        made.write(self.ads, rows, made.days(1))
        scene(self.ads / "media/ad-1.png", "door")
        scene(self.ads / "media/tall.png", "door", size=(600, 1066))
        self.confirm()
        path = self.home / "tall.jpg"
        with Image.open(self.picture("tall.png", size=(600, 1066))) as image:
            image.convert("RGB").save(path, quality=95)
        words = ("--headline", "Come along.", "--text", TEXT, *BUTTON)
        done = self.run_kit("check-ad", path, *words, "--testing", "headline")
        self.assertIn("A test of the headline", done["answer"])

    def test_the_notes_are_about_the_other_half_of_the_test(self):
        rows = [
            self.ad(text=TEXT + " Pay $20.", Files="ad-1.png"),
            self.ad(text=TEXT + " Pay $30.", Files="ad-1.png") | self.LATER,
        ]
        self.load(rows, made.days(1), ad_1="door")
        words = dict(headline=HEAD, text=TEXT + " Pay $35.")
        done = self.one("--testing", "text", *BUTTON, **words)
        self.assertIn("A test of the post text", done["answer"])
        self.assertNotIn("something else now", " ".join(done["notes"]))

    def test_the_title_and_the_reason_are_about_one_ad(self):
        rows = [self.ad(1, TEXT + " Pay $20."), self.ad(2, TEXT + " Pay $30.")]
        days = made.days(1, spend="90.00") + made.days(2)
        self.load(rows, days, ad_1="door", ad_2="door")
        done = self.one(headline=HEAD, text=TEXT + " Pay $30.")
        self.assertEqual(done["answer"], "Almost the same ad")
        self.assertEqual(done["closest"][0]["ad"], "ad-002")
        start = done["because"].split(". ")[0]
        self.assertIn("“Made-up ad 2”", start)

    def test_a_test_of_a_line_that_did_not_change_says_that_first(self):
        path = self.picture("sign.png", sign=self.BLUE)
        words = ("--headline", HEAD, "--text", TEXT, "--testing", "headline")
        done = self.run_kit("check-ad", path, *words)
        self.assertIn("it is the same in both", checks(done)["As a test"][0])
        self.assertIn("Make only the headline different", done["decision"]["next"])

    def test_words_that_meta_already_shows_are_no_new_message(self):
        rows = [
            self.ad(1, Format="mixed"),
            made.ad(2, Headline="Which glaze?", **{"Post text": LONG}),
        ]
        days = made.days(1) + made.days(2)
        self.load(rows, days, ad_1="door", ad_2="stripes")
        self.write_labels({"ad-002": self.axes()})
        self.one(headline=HEAD)
        done = self.answer(need="first_visit", angle="how_it_works")
        self.assertEqual(
            done["answer"], "“Made-up ad 1” has these words too. Look at both"
        )
        self.assertIn("Meta swaps", done["means"])
        self.assertNotIn("good next step", done["means"])

    def test_without_another_half_it_says_so(self):
        done = self.one("--testing", "headline", kind="rings", text="A new idea.")
        self.assertIsNone(done["decision"])
        self.assertIn(
            "No loaded ad is close enough to be the other half of this test.",
            " ".join(done["notes"]),
        )

    def test_the_word_comes_along_with_labels(self):
        self.new("rings")
        path = self.file({"new-001": self.axes()})
        given = ("check-ad", "new-001", "--labels", path, "--assistant", "claude")
        self.run_kit(*given, "--testing", "picture")
        saved = json.loads((self.workspace / "ads/new/new-001.json").read_text("utf8"))
        self.assertEqual(saved["testing"], "picture")
        self.assertTrue(saved["vision"])
        with self.assertRaisesRegex(ValueError, "in a command of their own"):
            self.run_kit(*given, "--headline", "Other words")


class Proof(Case):
    def test_a_new_layout_is_no_new_proof(self):
        second = dict(need="choose_clay", angle="comparison")
        other = dict(visual_format="side_by_side", asset_type="graphic")
        self.new("rings")
        done = self.answer(**second, **other)
        self.assertEqual(done["answer"], "New look, same message")
        said, state = checks(done)["Proof"]
        self.assertEqual(state, "unknown")
        self.assertIn("a new picture may still show the same proof", said)

    def test_the_labels_tell_two_kinds_of_proof_apart(self):
        second = dict(need="choose_clay", angle="comparison")
        self.write_again(second | dict(proof_type="demonstration"))
        for mine, state in (("demonstration", "same"), ("test_result", "new")):
            with self.subTest(mine):
                self.new("rings")
                ident = f"new-{len(self.fresh()):03d}"
                done = self.answer(ident, **second, proof_type=mine)
                self.assertEqual(checks(done)["Proof"][1], state)

    def write_again(self, axes):
        path = self.file({"ad-002": self.axes(**axes)})
        self.run_kit(
            *("save-labels", "--replace", "--labels", path, "--assistant", "claude")
        )


class Cards(Loads):
    """A carousel and one picture of it share the same thing, whichever is new."""

    def setUp(self):
        Base.setUp(self)
        media = self.ads / "media"
        rows = [
            made.ad(1, Headline=HEAD, **{"Post text": TEXT}),
            made.ad(
                2,
                Headline="Stoneware or porcelain?",
                Files="a.png|b.png|c.png",
                **{"Post text": LONG},
            ),
        ]
        made.write(self.ads, rows, made.days(1) + made.days(2))
        scene(media / "ad-1.png", "door")
        for name, kind in (("a", "stripes"), ("b", "rings"), ("c", "stairs")):
            scene(media / f"{name}.png", kind)
        self.confirm()

    def test_one_card_alone(self):
        done = self.new("rings")
        self.assertEqual(done["closest"][0]["looks"], "One of its cards")
        done = self.run_kit(
            *("check-ad", scene(self.home / "x.png", "door")),
            *(scene(self.home / "y.png", "stairs", sign="#00F"), "--permission", "yes"),
        )
        shared = {row["ad"]: row["looks"] for row in done["closest"]}
        self.assertEqual(shared["ad-001"], "1 of 2 cards")

    def test_a_card_in_another_size_is_only_a_maybe(self):
        carousel = made.ad(1, Headline=HEAD, Files="a.png|b.png", **{"Post text": LONG})
        for first, second in (("door", "rings"), ("rings", "door")):
            with self.subTest(first):
                self.load([carousel], made.days(1), a=first, b=second)
                done = self.new("door", size=(600, 1066))
                self.assertIn(
                    "“Made-up ad 1” may have the same picture in another size.",
                    " ".join(done["notes"]),
                )
                self.assertNotIn("also a card", done["because"])
                self.assertNotIn("No ad has nearly", done["because"])

    def test_the_same_cards_in_another_order(self):
        cards = [
            scene(self.home / f"{k}.png", k) for k in ("rings", "stairs", "stripes")
        ]
        done = self.run_kit("check-ad", *cards, "--permission", "yes")
        self.assertEqual(done["closest"][0]["looks"], "The same cards in another order")
        self.assertIn("only the start is new", done["because"])


class Places(Loads):
    """An ad that ran somewhere else is no repeat for people here."""

    def setUp(self):
        super().setUp()
        self.start()

    def start(self):
        path = self.workspace / "brand.json"
        brand = json.loads(path.read_text("utf8"))
        (first,) = brand["locations"]
        brand["locations"]["hillside"] = brand["locations"][first]
        path.write_text(json.dumps(brand), encoding="utf8")
        self.here = first

    def copy(self, *more):
        return self.new("door", *more, headline=HEAD, text=TEXT)

    def mark(self, one, two):
        rows = [
            made.ad(1, Headline=HEAD, Market=one, **{"Post text": TEXT}),
            made.ad(
                2, Headline="Stoneware or porcelain?", Market=two, **{"Post text": LONG}
            ),
        ]
        self.load(rows, made.days(1) + made.days(2), ad_1="door", ad_2="stripes")

    def test_the_same_ad_in_another_place_is_only_named(self):
        self.mark("hillside", self.here)
        done = self.copy("--market", self.here)
        self.assertNotIn("Almost the same", done["answer"])
        self.assertIn("in Hillside is nearly the same ad", " ".join(done["notes"]))
        self.assertEqual(done["compared"]["elsewhere"], 1)
        self.assertEqual(done["compared"]["loaded"], 1)

    def test_in_the_same_place_it_is_a_repeat(self):
        self.mark(self.here, "hillside")
        self.assertEqual(
            self.copy("--market", self.here)["answer"], "Almost the same ad"
        )

    def test_without_a_place_the_answer_says_what_that_changes(self):
        self.mark("hillside", self.here)
        done = self.copy()
        self.assertEqual(done["answer"], "Almost the same ad")
        self.assertIn("Nobody said where this ad runs.", " ".join(done["notes"]))
        self.assertIn("ran in Hillside", " ".join(done["notes"]))

    def test_the_first_ad_in_a_place(self):
        self.mark("hillside", "hillside")
        done = self.copy("--market", self.here)
        self.assertIn("You have no ad in", " ".join(done["notes"]))
        self.assertIn("Your first ad in ", done["answer"])
        self.assertNotIn("Don’t run it", done["decision"]["next"])
        self.assertEqual(self.fresh()[0]["kind"], "")

    def test_new_here_is_not_new_everywhere(self):
        self.mark("hillside", self.here)
        first = dict(need="first_visit", angle="how_it_works")
        self.write_labels({"ad-001": self.axes(**first), "ad-002": self.axes()})
        here = self.here.replace("_", " ").title()
        words = dict(headline="Kids clay camp", text="Drop them off at nine.")
        self.new("door", "--market", self.here, **words)
        done = self.answer(**first)
        there = "Also look at “Made-up ad 1” in Hillside"
        self.assertEqual(done["answer"], f"New in {here}. {there}")
        self.assertIn(f"No ad in {here} has nearly the same picture.", done["because"])
        self.assertIn(f"No ad in {here} answers this question", done["because"])
        self.assertIn(f"your ads in {here}", done["means"])
        self.assertIn(
            "“Made-up ad 1” in Hillside has the same picture and the same question,"
            " audience and reason.",
            " ".join(done["notes"]),
        )
        self.assertEqual(self.fresh()[0]["kind"], "")
        done = self.answer(need="first_visit", angle="benefit")
        self.assertIn("in Hillside has the same picture.", " ".join(done["notes"]))

    def test_the_note_names_the_ad_with_the_same_words(self):
        rows = [
            made.ad(1, Headline="Porcelain?", Market="hillside", **{"Post text": LONG}),
            made.ad(2, Headline=HEAD, Market="hillside", **{"Post text": TEXT}),
            made.ad(3, Headline="Glaze", Market=self.here, **{"Post text": "At noon."}),
        ]
        days = made.days(1) + made.days(2) + made.days(3)
        self.load(rows, days, ad_1="door", ad_2="door", ad_3="stairs")
        notes = " ".join(self.copy("--market", self.here)["notes"])
        self.assertIn("“Made-up ad 2” in Hillside is nearly the same ad", notes)

    def test_each_version_counts_where_it_ran(self):
        for one, two in (("hillside", self.here), (self.here, "hillside")):
            with self.subTest(one):
                rows = [
                    made.ad(1, Headline=HEAD, Files="ad-1.png", Market=one)
                    | {"Post text": TEXT},
                    made.ad(1, Headline="Stoneware?", Files="ad-2.png", Market=two)
                    | {"Post text": LONG, "Version start date": "2026-10-04"},
                    made.ad(3, Headline="Glaze", Market=self.here)
                    | {"Post text": "At noon."},
                ]
                days = made.days(1) + made.days(3)
                self.load(rows, days, ad_1="door", ad_2="stripes", ad_3="stairs")
                done = self.copy("--market", self.here)
                again = done["answer"] == "Almost the same ad"
                self.assertEqual(again, one == self.here)
                if again:  # It ran here, but it isn't what people see now.
                    self.assertIn("shows something else now", " ".join(done["notes"]))
                    self.assertNotIn("Don’t run it next to", done["decision"]["next"])

    def test_a_test_needs_one_place(self):
        self.mark("hillside", "hillside")
        test = lambda *more: self.new(
            *("door", "--testing", "headline", *BUTTON, *more),
            headline="Come along.",
            text=TEXT,
        )
        for more, said in (
            (("--market", self.here), "ran in Hillside"),
            ((), "Nobody said where this ad runs"),
        ):
            with self.subTest(said):
                done = test(*more)
                self.assertNotIn("A test of", done["answer"])
                self.assertIn(said, checks(done)["As a test"][0])
        self.assertIn("A test of", test("--market", "hillside")["answer"])
        self.mark("hillside", self.here)
        said = " ".join(test("--market", self.here)["notes"])
        self.assertIn("“Made-up ad 1” in Hillside is close, but it ran there", said)

    def test_two_new_ads_for_two_places_are_not_twins(self):
        self.mark(self.here, self.here)
        for place in (self.here, "hillside"):
            done = self.new("rings", "--market", place)
        self.assertIsNone(done["twin"])
        done = self.run_kit("check-ad", done["ad"], "--market", self.here)
        self.assertIsNotNone(done["twin"])


class Plain(Case):
    def test_two_flat_colors_are_two_pictures(self):
        rows = [made.ad(1, Headline=HEAD, **{"Post text": TEXT})]
        made.write(self.ads, rows, made.days(1))
        Image.new("RGB", (600, 600), "white").save(self.ads / "media/ad-1.png")
        self.confirm()
        for color, same in (("black", False), ("white", True)):
            path = self.home / f"{color}.png"
            Image.new("RGB", (600, 600), color).save(path)
            done = self.run_kit("check-ad", path, "--permission", "yes")
            with self.subTest(color):
                self.assertEqual(bool(done["closest"]), same)
