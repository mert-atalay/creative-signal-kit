"""Fictional carousel copy and repeated headline panels over different scenes."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import ads_folder as made
import new_case
from PIL import ImageDraw
from test_diversity_v10 import ad, compare, landscape

from src.creative_signal import new_ads, pair_review, templates


class CarouselCopy(new_case.Loaded):
    def setUp(self):
        super().setUp()
        carousel = made.ad(
            1,
            Files="one.png | two.png",
            **{"Card headlines": "Save money | This week only"},
        )
        made.write(self.ads, [carousel, made.ad(2)], made.days(1) + made.days(2))
        self.confirm()
        self.job = self.run_kit("compare-ads", "ad-001", "ad-002")
        self.reply = dict(
            code=self.job["code"],
            promise="unclear",
            template="unclear",
            left=dict(field="card", part=2, quote="This week only"),
            right=dict(field="headline", quote="Headline 2"),
            why="The second card limits the timing. The other ad gives no timing.",
        )

    def test_review_includes_card_headlines_in_order(self):
        material = json.dumps(self.job["left"])
        self.assertIn("Save money", material)
        self.assertIn("This week only", material)
        self.assertLess(material.index("Save money"), material.index("This week only"))

    def test_an_edit_to_the_other_card_invalidates_the_review(self):
        versions = new_ads._Desk(self.workspace).versions
        left, right = (versions[name][1] for name in ("ad-001", "ad-002"))
        self.assertEqual(left["cards"], ["Save money", "This week only"])
        self.assertEqual(pair_review.packet(left, right)["code"], self.job["code"])
        edited = dict(left, cards=["Save time", "This week only"])
        job = pair_review.packet(edited, right)
        self.assertNotEqual(job["code"], self.job["code"])
        with self.assertRaises(ValueError):
            pair_review.validate(job, self.reply)

    def test_card_quote_must_be_on_that_card_of_that_ad(self):
        self.assertEqual(pair_review.validate(self.job, self.reply), self.reply)
        point = self.reply["left"]
        for invalid in (
            dict(left=dict(point, part=1)),
            dict(left=dict(point, part=3)),
            dict(left=dict(point, quote="Tomorrow only")),
            dict(right=point),
        ):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                pair_review.validate(self.job, dict(self.reply, **invalid))


def panel(day, content):
    image = landscape(day)
    draw = ImageDraw.Draw(image)
    draw.rectangle((0, 0, 599, 184), fill="#112846")
    if content == "title":
        title, subtitle = (
            ("WALK WITH US", "Join a guided trail walk")
            if day
            else ("FIND NEW PATHS", "Meet your local guides")
        )
        draw.text((300, 57), title, anchor="mm", fill="white", font_size=46)
        draw.text((300, 123), subtitle, anchor="mm", fill="#ffcc4a", font_size=28)
    if content == "logo":
        draw.ellipse((244, 36, 356, 148), fill="#ffcc4a")
        draw.polygon([(265, 120), (300, 63), (335, 120)], fill="#112846")
    return image


class TitlePanel(TestCase):
    def test_two_centered_lines_with_changed_copy_and_artwork(self):
        day, night = panel(True, "title"), panel(False, "title")
        self.assertTrue(templates.same_template(day, night))
        self.assertTrue(templates.same_template(night, day))

    def test_shared_header_is_found_in_the_draft_check(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            draft = ad(root, "draft", panel(True, "title"), "A fresh start")
            old = ad(root, "old", panel(False, "title"), "Find a view")
            result = compare(root, draft, old)
        self.assertEqual([row["ad"] for row in result["closest"]], ["old"])
        row = result["closest"][0]
        self.assertTrue(row["template"])
        self.assertEqual(row["looks"], "other")
        self.assertEqual(row["message"], "unknown")

    def test_shared_logo_or_background_alone_is_insufficient(self):
        for content in ("logo", "solid"):
            with self.subTest(content=content):
                day, night = panel(True, content), panel(False, content)
                self.assertFalse(templates.same_template(day, night))
                self.assertFalse(templates.same_template(night, day))
