"""One ad with a picture for the feed and another shape for stories stays one ad."""

from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from PIL import Image, ImageEnhance

import fake_meta as fake
from src.creative_signal.contracts import ROOT
from src.creative_signal.meta_ads import describe
from src.creative_signal.shapes import same_picture
from test_load_ads_again import Again

ART = ROOT / "examples/board/art"


def said(content):
    ad = describe(content)
    names = [f["hash"] for f in ad["files"]], [f["hash"] for f in ad.get("others", [])]
    return (ad["format"], *names)


def h(n):
    return fake.image_hash(n)


class Rules(TestCase):
    def test_the_feed_picture_is_the_ad_and_the_story_is_listed(self):
        ad = describe(fake.placed(1, 2))
        self.assertEqual(said(fake.placed(1, 2)), ("image", [h(1)], [h(2)]))
        self.assertEqual(ad["headline"], "Headline 1")
        self.assertEqual(ad["text"], "Words above ad 1.")
        self.assertEqual(ad["button"], "Learn more")

    def test_any_number_of_placements_stays_one_ad(self):
        content = fake.everywhere(1, 2, 3, 4)
        self.assertEqual(said(content), ("image", [h(1)], [h(2), h(3), h(4)]))

    def test_words_that_differ_by_placement_are_not_a_mix(self):
        self.assertEqual(
            said(fake.placed(1, 2, words="Shorter.")), ("by placement", [h(1)], [h(2)])
        )

    def test_it_stays_mixed_when_meta_picks(self):
        content = fake.placed(1, 2)
        feed = content["asset_feed_spec"]
        without = {**feed, "asset_customization_rules": []}
        picked = {**feed, "optimization_type": "REGULAR"}
        two = {**feed, "titles": [{"text": "A"}, {"text": "B"}]}
        same_label = {
            **feed,
            "images": [*feed["images"], {**feed["images"][1], "hash": h(3)}],
        }
        by_age = [
            {**rule, "customization_spec": {"age_min": 18}}
            for rule in feed["asset_customization_rules"]
        ]
        for spec in (
            without,
            picked,
            two,
            same_label,
            {**feed, "asset_customization_rules": by_age},
        ):
            self.assertEqual(said({"id": "1", "asset_feed_spec": spec})[0], "mixed")

    def test_a_rule_for_the_rest_counts_as_the_feed_when_none_names_it(self):
        content = fake.placed(1, 2)
        rule = content["asset_feed_spec"]["asset_customization_rules"][1]
        rule["customization_spec"] = {}
        self.assertEqual(said(content), ("image", [h(1)], [h(2)]))

    def test_one_picture_everywhere_lists_nothing(self):
        self.assertEqual(said(fake.placed(1, 1)), ("image", [h(1)], []))

    def test_an_odd_rule_is_a_mix_and_no_crash(self):
        for odd in ([None], ["x"], [{}], [{"customization_spec": None}]):
            content = fake.placed(1, 2, asset_customization_rules=odd)
            self.assertEqual(said(content)[0], "mixed")


class Shapes(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)

    def save(self, image, name="b.jpg"):
        path = self.home / name
        image.convert("RGB").save(path, quality=80)
        return path

    def test_a_crop_a_border_and_a_new_save_are_the_same_picture(self):
        for n in range(6):
            path = ART / f"frame-{n}.webp"
            with Image.open(path) as image:
                image = image.convert("RGB")
            w, height = image.size
            tall = Image.new("RGB", (w, w * 16 // 9), (20, 20, 20))
            tall.paste(image, (0, 120))
            narrow = image.crop((112, 0, 400, height))
            brighter = ImageEnhance.Brightness(image).enhance(1.06)
            for other in (tall, narrow, brighter, image.resize((w, w * 5 // 4))):
                self.assertIs(same_picture(path, self.save(other)), True, n)

    def test_a_flat_color_on_an_edge_is_still_the_same(self):
        for level in range(0, 250, 7):
            one = self.save(Image.new("RGB", (400, 500), (level,) * 3), "a.png")
            two = self.save(Image.new("RGB", (400, 700), (level + 2,) * 3), "b.png")
            self.assertIs(same_picture(one, two), True, level)

    def test_another_photo_is_another_picture(self):
        pairs = [(0, 3), (2, 5)]
        media = ROOT / "examples/many-ads/my-ads/media"
        for one, two in (
            *((ART / f"frame-{a}.webp", ART / f"frame-{b}.webp") for a, b in pairs),
            (media / "mug.png", media / "hour-1.png"),
        ):
            self.assertIs(same_picture(one, two), False, (one.name, two.name))

    def test_it_says_so_when_it_cannot_tell(self):
        """Two photos of one product share colors, so neither answer is safe."""
        self.assertIsNone(same_picture(ART / "frame-1.webp", ART / "frame-4.webp"))


class Page(Again):
    def tall(self, n, of):
        """The same drawing with room above and below, as a story has it."""
        with Image.open(BytesIO(self.meta.pictures[h(of)])) as image:
            tall = Image.new("RGB", (400, 710), image.getpixel((2, 2)))
            tall.paste(image, (0, 105))
        out = BytesIO()
        tall.save(out, "PNG")
        self.meta.pictures[h(n)] = out.getvalue()

    def page(self):
        return (self.work / "ads/index.html").read_text(encoding="utf8")

    def test_the_same_picture_in_two_shapes_is_ready_and_lists_both(self):
        self.tall(30, of=1)
        self.now(fake.placed(1, 30))
        look = self.on("2026-10-31")
        self.assertEqual(look["ready"], 1)
        page = self.page()
        self.assertEqual(page.count("data:image/jpeg"), 2)
        self.assertIn("for all placements together", page)
        self.assertIn("Picture in other placements", page)
        self.assertEqual(len(self.record()["versions"][0]["parts"]), 1)
        self.assertEqual(self.on("2026-10-31", save=False)["step"], "nothing_new")

    def test_four_shapes_of_one_picture_are_one_ad(self):
        for n in (30, 31, 32):
            self.tall(n, of=1)
        for n, size in ((31, (400, 400)), (32, (600, 500))):
            with Image.open(BytesIO(self.meta.pictures[h(n)])) as image:
                out = BytesIO()
                image.crop((0, 105, 400, 505)).resize(size).save(out, "PNG")
            self.meta.pictures[h(n)] = out.getvalue()
        self.now(fake.everywhere(1, 30, 31, 32))
        self.assertEqual(self.on("2026-10-31")["ready"], 1)
        page = self.page()
        self.assertEqual(page.count("data:image/jpeg"), 4)
        self.assertIn("Pictures in other placements (3)", page)
        self.assertEqual(self.on("2026-10-31", save=False)["step"], "nothing_new")

    def test_one_other_picture_out_of_three_is_named(self):
        self.tall(30, of=1)
        self.tall(31, of=1)
        self.meta.pictures[h(32)] = (ART / "frame-3.webp").read_bytes()
        self.now(fake.everywhere(1, 30, 31, 32))
        self.assertEqual(self.on("2026-10-31")["ready"], 0)
        self.assertEqual(self.page().count("This is another picture."), 1)

    def test_a_shape_between_two_others_links_them(self):
        """A story can look unlike the search picture while both match the square."""
        for n in (30, 31, 32):
            self.tall(n, of=n)
        links = {frozenset((1, 31)), frozenset((31, 30)), frozenset((30, 32))}
        ident = {}

        def alike(a, b):
            two = frozenset(ident[Path(p).read_bytes()] for p in (a, b))
            return True if two in links else False

        for n in (1, 30, 31, 32):
            ident[self.meta.pictures[h(n)]] = n
        self.now(fake.everywhere(1, 30, 31, 32))
        with patch("src.creative_signal.ad_store.same_picture", alike):
            self.assertEqual(self.on("2026-10-31")["ready"], 1)
        others = self.record()["versions"][0]["others"]
        self.assertEqual([o["same"] for o in others], [True] * 3)

    def test_two_different_pictures_are_not_compared(self):
        self.meta.pictures[h(30)] = (ART / "frame-3.webp").read_bytes()
        self.now(fake.placed(1, 30))
        look = self.on("2026-10-31")
        self.assertEqual((look["ready"], look["needs"]), (0, []))
        self.assertIn("nobody can tell which one people saw", self.page())
        self.assertIn("Its spend still counts", self.page())

    def test_two_pictures_it_cannot_judge_are_shown_with_a_warning(self):
        self.meta.pictures[h(1)] = (ART / "frame-1.webp").read_bytes()
        self.meta.pictures[h(30)] = (ART / "frame-4.webp").read_bytes()
        self.now(fake.placed(1, 30))
        self.assertEqual(self.on("2026-10-31")["ready"], 1)
        self.assertIn("can’t tell if this is the same picture", self.page())

    def test_different_words_by_placement_are_not_compared(self):
        self.tall(30, of=1)
        self.now(fake.placed(1, 30, words="Shorter."))
        look = self.on("2026-10-31")
        self.assertEqual((look["ready"], look["needs"]), (0, []))
        self.assertIn("other words in other placements", self.page())
        self.assertIn("Headline 1", self.page())

    def test_a_story_picture_that_did_not_arrive_does_not_hold_the_ad_back(self):
        self.now(fake.placed(1, 99))
        look = self.on("2026-10-31")
        self.assertEqual(look["ready"], 1)
        self.assertNotIn("Until then", self.words(look))
        self.assertIn("wasn’t saved", self.page())

    def test_a_new_story_picture_starts_a_new_version(self):
        self.tall(30, of=1)
        self.tall(31, of=1)
        self.now(fake.placed(1, 30))
        self.on("2026-10-10")
        self.now(fake.placed(1, 31))
        self.assertEqual(self.on("2026-10-15")["edited"], ["ad-001"])
        self.assertEqual(self.on("2026-10-16")["edited"], [])


del Again


class Films(TestCase):
    def test_a_video_of_another_place_is_named_by_its_file(self):
        """The page plays no video. So nobody could tell which two to look at."""
        from src.creative_signal.ads_html import _others

        part = dict(media="video", sha256="a" * 64, file="a.mp4")
        version = dict(
            permission="documented", same_idea=None,
            others=[dict(part=part, same=None, name="Bowl story.mp4")],
        )
        with patch("src.creative_signal.ads_html.unsure", lambda version: True):
            (row,) = _others(version, {})["rows"]
        self.assertEqual(row["said"][0], "Its file is “Bowl story.mp4”.")
        self.assertIn("Look at both", row["said"][1])
