"""Two ads are only called a test if the kit knows that they can be one. All fictional.

The other ad has to run now, in the same place, and with a button that is known on both.
What nobody said is a question for the person, and never a yes.
"""

import json

import ads_folder as made
from new_case import Base, scene
from PIL import Image

HEAD, TEXT = "Your first class starts here.", "Hang up your coat and pick an apron."
NEW = "Come and see the wheel."


class Pair(Base):
    """A new ad with another headline, next to ads that have the same picture."""

    def ad(self, n=1, **cells):
        return made.ad(n, Headline=HEAD, **{"Post text": TEXT}, **cells)

    def load(self, *rows):
        """Load these ads. The second one spent more than the first.

        A file that ends in .jpg is the same picture saved again.
        """
        days = []
        for row, spend in zip(rows, ("5.00", "50.00")):
            days += made.days(int(row["Ad ID"][-3:]), spend=spend)
        media = self.ads / "media"
        made.write(self.ads, rows, days)
        for path in [media / row["Files"] for row in rows]:
            scene(path.with_suffix(".png"), "door")
            if path.suffix == ".jpg":
                with Image.open(path.with_suffix(".png")) as image:
                    image.resize((540, 540)).save(path, quality=70)
        self.confirm("--read-on", "2026-10-08")

    def places(self):
        """The brand has two places from now on."""
        path = self.workspace / "brand.json"
        brand = json.loads(path.read_text("utf8"))
        (self.here,) = brand["locations"]
        brand["locations"]["hillside"] = brand["locations"][self.here]
        path.write_text(json.dumps(brand), encoding="utf8")

    def check(self, *more, button="Learn more", testing="headline", headline=NEW):
        path = scene(self.home / "new.png", "door")
        words = ["--headline", headline, "--text", TEXT, "--testing", testing]
        words += ["--button", button] if button else []
        return self.run_kit("check-ad", path, *words, *more)

    def a_test(self, done, beside):
        """The answer, the next step and the page all say that this is a test."""
        self.assertIn("A test of the ", done["answer"])
        self.assertIn(f"next to “{beside}”", done["answer"])
        self.assertEqual(done["decision"]["beside"], f"“{beside}”")
        self.assertIn("run both", done["decision"]["next"].lower())
        self.assertIn("A test of the ", self.data()["fresh"][0]["title"])

    def no_test(self, done, *missing):
        """Nothing tells them to run both, and the answer says what isn't known."""
        judged, page = done["decision"], self.data()["fresh"][0]
        everything = json.dumps([done, page], ensure_ascii=False).lower()
        self.assertNotIn("run both", everything)
        self.assertNotIn("a test of the ", everything)
        self.assertNotIn("and only that differs", everything)
        said = [row["says"] for row in judged["checks"] if row["about"] == "As a test"]
        for word in missing:
            self.assertRegex(" ".join([*said, judged["next"]]), word)


class Running(Pair):
    def test_an_ad_that_runs_can_be_the_other_half(self):
        self.load(self.ad(Status="ACTIVE"))
        self.a_test(self.check(), "Made-up ad 1")

    def test_an_ad_that_stopped_is_no_other_half(self):
        self.load(self.ad(Status="PAUSED"))
        done = self.check()
        self.assertEqual(done["closest"][0]["running"], "Not running")
        self.no_test(done, r"(?i)\brun(s|ning)?\b")

    def test_nobody_said_if_the_other_ad_runs(self):
        self.load(self.ad(Status=""))
        done = self.check()
        self.assertEqual(done["closest"][0]["running"], "Not known")
        self.no_test(done, r"(?i)\brun(s|ning)?\b")

    def test_a_test_of_the_picture_or_the_text_needs_that_too(self):
        self.load(self.ad(Status="PAUSED"))
        words = ("--text", "Every class starts at nine.")
        self.no_test(self.check(*words, testing="text", headline=HEAD))
        path = scene(self.home / "sign.png", "door", sign="#2F6BFF")
        words = ("--headline", HEAD, "--text", TEXT, "--button", "Learn more")
        self.no_test(self.run_kit("check-ad", path, *words, "--testing", "picture"))


class Place(Pair):
    def load_in(self, place, new):
        self.places()
        self.load(self.ad(Market=place))
        return self.check(*(["--market", new] if new else []))

    def test_two_ads_in_one_place(self):
        self.a_test(self.load_in("hillside", "hillside"), "Made-up ad 1")

    def test_two_unknown_places_are_not_the_same_place(self):
        self.no_test(self.load_in("", ""), "(?i)place|where")

    def test_one_unknown_place_is_not_enough_either(self):
        for place, new in (("", "hillside"), ("hillside", "")):
            with self.subTest(place or "none"):
                self.setUp()
                self.no_test(self.load_in(place, new), "(?i)place|where")

    def test_two_places_are_no_test(self):
        self.places()
        self.load(self.ad(Market="hillside"))
        self.no_test(self.check("--market", self.here), "Hillside")

    def test_a_brand_with_one_place_needs_no_word_about_it(self):
        self.load(self.ad())
        self.a_test(self.check(), "Made-up ad 1")


class Button(Pair):
    def test_a_button_that_nobody_gave_for_the_new_ad(self):
        self.load(self.ad())
        self.no_test(self.check(button=None), "(?i)button")

    def test_a_button_that_the_files_do_not_have(self):
        self.load(self.ad(Button=""))
        self.no_test(self.check(), "(?i)button")

    def test_a_button_that_is_known_and_different(self):
        self.load(self.ad())
        self.no_test(self.check(button="Book now"), "(?i)button")

    def test_no_button_on_both_is_known_and_the_same(self):
        self.load(self.ad(Button="none"))
        self.a_test(self.check(button="none"), "Made-up ad 1")

    def test_the_button_itself_can_be_what_they_test(self):
        self.load(self.ad())
        done = self.check(button="Book now", testing="button", headline=HEAD)
        self.a_test(done, "Made-up ad 1")

    def test_a_test_of_the_button_needs_both_buttons(self):
        for theirs, mine in (("", "Book now"), ("Learn more", None)):
            with self.subTest(theirs or "none"):
                self.setUp()
                self.load(self.ad(Button=theirs))
                done = self.check(button=mine, testing="button", headline=HEAD)
                self.no_test(done, "(?i)button")


class NextStep(Pair):
    """What to do next, if this ad can't be the other half of a test yet."""

    OTHER = r"(?i)\bcompare\b|\banother ad\b|\ban ad that runs\b"

    def fill_in(self, done, word):
        """Somebody can find it out, so nobody has to look for another ad."""
        self.no_test(done)
        said = done["decision"]["next"]
        self.assertNotRegex(said, self.OTHER)
        self.assertRegex(said, word)
        self.assertRegex(said, r"(?i)\bcheck\b.*\bagain\b")

    def other_ad(self, done):
        self.no_test(done)
        self.assertRegex(done["decision"]["next"], self.OTHER)

    def test_a_status_that_nobody_gave(self):
        self.load(self.ad(Status=""))
        self.fill_in(self.check(), r"(?i)\brun(s|ning)?\b|\bstatus\b")

    def test_a_place_that_nobody_gave(self):
        for place, new in (("", ""), ("", "hillside"), ("hillside", "")):
            with self.subTest(place or "none", new=new or "none"):
                self.setUp()
                self.places()
                self.load(self.ad(Market=place))
                done = self.check(*(["--market", new] if new else []))
                self.fill_in(done, r"(?i)\bplaces?\b|\bwhere\b")

    def test_neither_the_status_nor_the_place(self):
        self.places()
        self.load(self.ad(Market="", Status=""))
        word = r"(?i)\brun(s|ning)?\b|\bstatus\b|\bplaces?\b"
        self.fill_in(self.check(), word)

    def test_an_ad_that_does_not_run_needs_another_one(self):
        """Control: nothing that somebody fills in makes this one run."""
        self.load(self.ad(Status="PAUSED"))
        self.other_ad(self.check())

    def test_an_ad_in_another_place_needs_another_one(self):
        """Control, also if its status isn't known."""
        for status in ("ACTIVE", ""):
            with self.subTest(status or "none"):
                self.setUp()
                self.places()
                self.load(self.ad(Market="hillside", Status=status))
                self.other_ad(self.check("--market", self.here))

    def test_an_ad_that_stopped_in_an_unknown_place_needs_another_one(self):
        """Control: the place doesn't matter any more."""
        self.places()
        self.load(self.ad(Market="", Status="PAUSED"))
        self.other_ad(self.check("--market", self.here))


class Choice(Pair):
    """An ad that can be the other half comes before one that only looks closer."""

    def test_the_one_that_runs_comes_before_the_same_file(self):
        for status in ("PAUSED", ""):
            with self.subTest(status or "none"):
                self.setUp()
                self.load(self.ad(2, Files="again.jpg"), self.ad(1, Status=status))
                self.a_test(self.check(), "Made-up ad 2")

    def test_a_known_button_comes_before_more_spend(self):
        self.load(self.ad(1), self.ad(2, Button=""))
        self.a_test(self.check(), "Made-up ad 1")

    def test_a_known_place_comes_before_more_spend(self):
        self.places()
        self.load(self.ad(1, Market=self.here), self.ad(3, Market="hillside"))
        self.a_test(self.check("--market", self.here), "Made-up ad 1")

    def test_of_two_that_can_be_it_the_one_that_spent_more_counts(self):
        self.load(self.ad(1), self.ad(2))
        self.a_test(self.check(), "Made-up ad 2")

    def test_if_none_can_be_it_there_is_no_test(self):
        """One ad stopped, and the other one has no button."""
        self.load(self.ad(1, Status="PAUSED"), self.ad(2, Button=""))
        self.no_test(self.check())
