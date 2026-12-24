"""What a first test on a real account asked for: real names, fewer questions and a clear
next step. Every ad, name and number here is made up."""

import json
from unittest import TestCase

import ads_folder as made
import test_load_ads as loading
import test_next_briefs as briefs
from src.creative_signal.assistant_labels import PROOF
from src.creative_signal.contracts import read
from src.creative_signal.load_ads import SHAPE
from src.creative_signal.vision_audit import _axis_issue


class Board(TestCase):
    setUp = briefs.Briefs.setUp
    run_kit, confirm, page, tag = (
        getattr(briefs.Briefs, name) for name in ("run_kit", "confirm", "page", "tag")
    )

    def board(self):
        text = (self.workspace / "ads/board.html").read_text(encoding="utf8")
        return json.loads(text.split('id="snapshot">')[1].split("</script>")[0])

    def load(self, *ads):
        made.write(self.ads, ads, [row for ad in ads for row in self.days(ad)])
        self.confirm()

    def days(self, ad):
        return made.days(int(ad["Ad ID"][-3:]))

    def test_it_uses_the_names_from_the_account(self):
        self.load(made.ad(1, Campaign="Autumn | Classes"), made.ad(2))
        data = self.board()
        self.assertEqual(data["names"]["ad-001"]["title"], "Made-up ad 1")
        labels = {scope.get("group_label") for scope in data["scopes"]}
        self.assertIn("Campaign Autumn | Classes · Ad set West", labels)

    def test_it_opens_the_ad_set_with_the_most_ads(self):
        one = made.ad(1, Campaign="Alone")
        self.load(one, *(made.ad(n, Campaign="Together") for n in (2, 3, 4)))
        data = self.board()
        first = data["scopes"][data["first"]]
        self.assertFalse(first.get("overall"))
        self.assertIn("Together", first["group_label"])

    def test_its_groups_are_the_pages_of_the_menu(self):
        self.tag()
        axes = self.board()["axes"]
        self.assertEqual(axes["messaging_theme"], "Themes")
        self.assertNotIn("revision_id", axes)

    def test_a_label_the_person_confirmed_counts_here_too(self):
        self.tag(sure=0.3)
        tags = lambda: self.board()["names"]["ad-001"]["tags"]
        self.assertEqual(tags()["angle"], "unclear")
        self.run_kit("save-labels", "--agree", "angle=comparison")
        self.assertEqual(tags()["angle"], "comparison")


class Start(loading.QuickStart):
    """The start page after loading ads leads to the pages of My ads."""

    test_the_simple_workspace_says_what_is_still_open = None
    test_topics_open_the_way_to_labels = None
    test_topics_that_do_not_fit_change_nothing = None
    test_topics_in_use_stay = None

    def test_five_steps_that_open_the_menu(self):
        page = (self.work / "index.html").read_text("utf8")
        first = page.split("What to do next")[1].split("</section>")[0]
        for place in ("ads", "labels", "g/messaging_theme", "variety", "briefs", "new"):
            self.assertIn(f'href="ads/index.html#{place}"', first)
        self.assertEqual(first.count("<li>"), 5)
        self.assertIn("Labels are next", page)
        self.assertNotIn("two-ad form", first)

    def test_the_topics_it_asks_for_are_topics_it_takes(self):
        path = self.home / "topics.json"
        path.write_text(json.dumps(SHAPE), encoding="utf8")
        self.assertTrue(self.kit("save-topics", path)["saved"])
        brand = read(self.work / "brand.json")
        self.assertEqual(brand["theme_labels"], SHAPE["theme_labels"])


class Names(loading.Case):
    """A workspace called my-brand isn't a brand called my-brand."""

    def connected(self, *words):
        self.load("--route", "mcp")
        ads = [made.ad(n, Question="") for n in (1, 2)]
        made.write(self.ads, ads, made.days(1) + made.days(2))
        look = self.load("--timezone", "UTC", *words)
        return look, lambda *more: self.load("--confirm", look["confirmation"], *more)

    def brand(self):
        return read(self.work / "brand.json")["brand_name"]

    def test_the_account_gives_the_name(self):
        look, confirm = self.connected("--account", "Kilnleaf Studio")
        self.assertNotIn("--account", look["then"])
        confirm()
        self.assertEqual(self.brand(), "Kilnleaf Studio")

    def test_without_it_the_folder_becomes_words_and_the_assistant_is_told(self):
        look, confirm = self.connected()
        self.assertIn('--account "NAME"', look["then"])
        confirm()
        self.assertEqual(self.brand(), "My brand")

    def test_a_name_that_comes_later_is_used(self):
        look, confirm = self.connected()
        confirm("--account", "Kilnleaf Studio")
        self.assertEqual(self.brand(), "Kilnleaf Studio")
        self.assertIn("Kilnleaf Studio", (self.work / "index.html").read_text("utf8"))

    def test_a_name_someone_chose_stays(self):
        _, confirm = self.connected("--account", "Kilnleaf Studio")
        confirm()
        made.write(self.ads, [made.ad(3, Question="")], made.days(3))
        look = self.load("--account", "Other name", "--use-folder")
        if look["step"] == "check":
            self.load("--confirm", look["confirmation"])
        self.assertEqual(self.brand(), "Kilnleaf Studio")


class Proof(TestCase):
    """The proof an assistant is told to give is the proof the kit asks for."""

    def test_the_named_source_is_enough_and_a_button_is_not(self):
        sources = {
            "headline": "headline",
            "pixels or ocr": "pixels",
            "headline, primary, or anything in part 1": "primary",
            "the words or the picture, not only the button": "ocr",
            "platform_cta, or words that ask for something": "platform_cta",
            "the words, the picture or the order of the parts": "sequence",
            "headline, primary, ocr or speech": "speech",
        }
        for told, axes in PROOF.items():
            if told not in sources:
                continue
            for axis in axes:
                with self.subTest(axis):
                    issue = lambda source, part=None: _axis_issue(
                        axis, "x", [dict(source=source, part=part)], False, False
                    )
                    self.assertIsNone(issue(sources[told]))
                    if "platform_cta" not in told:
                        self.assertIsNotNone(issue("platform_cta"))
