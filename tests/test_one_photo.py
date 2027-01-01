"""One photo in two ads, cut, mirrored or in another design. All pictures are drawn here."""

import json
from random import Random
from unittest import TestCase
from unittest.mock import patch

import films
import pottery
from PIL import Image, ImageDraw, ImageFilter, ImageOps

from src.creative_signal import draft_answer, photos

HINT = draft_answer.POINTS["maybe_photo"]


def shot(name, size=(864, 1080)):
    """A made-up photo with soft light and many things in it, one of its own per name."""
    some = Random(name)
    image = Image.new("RGB", size, tuple(some.randrange(60, 200) for _ in range(3)))
    pen = ImageDraw.Draw(image)
    for _ in range(46):
        x, y = some.randrange(-60, size[0]), some.randrange(-60, size[1])
        wide, high = some.randrange(50, 330), some.randrange(50, 330)
        color = tuple(some.randrange(256) for _ in range(3))
        draw = some.choice((pen.ellipse, pen.rectangle))
        draw((x, y, x + wide, y + high), fill=color)
    return image.filter(ImageFilter.GaussianBlur(4))


def cut(image, left, top, right, bottom):
    wide, high = image.size
    return image.crop((left * wide, top * high, right * wide, bottom * high))


def panel(image, words, *, top=False, share=0.35):
    """The photo with a panel of words below it or above it."""
    wide, high = image.size
    sheet = Image.new("RGB", (wide, round(high * (1 + share))), "#214a3b")
    sheet.paste(image, (0, sheet.height - high if top else 0))
    at = 40 if top else high + 40
    ImageDraw.Draw(sheet).text((40, at), words, fill="#ffffff", font_size=70)
    return sheet


def found(one, other):
    return photos.same_photo(photos.Photo(one), photos.Photo(other))


class Search(TestCase):
    def test_a_photo_is_found_in_what_people_do_with_it(self):
        one = shot("loom")
        for name, other in {
            "cut": cut(one, 0.1, 0.1, 0.9, 0.9),
            "a corner": cut(one, 0, 0.3, 0.7, 1),
            "a square": cut(one, 0, 0.1, 1, 0.9),
            "a story": cut(one, 0.15, 0, 0.85, 1),
            "mirrored and cut": cut(ImageOps.mirror(one), 0.05, 0.05, 0.95, 0.95),
            "one color": ImageOps.colorize(one.convert("L"), "#1b2d4a", "#fff3dd"),
            "a panel": panel(one, "Two days only"),
            "a small picture": one.resize((216, 270)),
        }.items():
            with self.subTest(name):
                self.assertTrue(found(one, other))
                self.assertTrue(found(other, one))

    def test_two_designs_with_one_photo(self):
        one = shot("kiln")
        below = panel(one, "Your first class")
        above = panel(cut(one, 0.05, 0.05, 0.95, 0.95), "Bring a friend", top=True)
        self.assertTrue(found(below, above))

    def test_other_photos_are_not_found(self):
        some = [photos.Photo(shot(f"room {n}")) for n in range(24)]
        pairs = [(a, b) for n, a in enumerate(some) for b in some[:n]]
        self.assertEqual(sum(photos.same_photo(a, b) for a, b in pairs), 0)

    def test_nearly_empty_pictures_match_nothing(self):
        def thing(shape, color):
            image = Image.new("RGB", (800, 1000), "#f5ecd8")
            pen = ImageDraw.Draw(image)
            getattr(pen, shape)((300, 250, 560, 800), fill=color)
            return image

        for one, other in (
            (thing("rectangle", "#743c2b"), thing("ellipse", "#183f38")),
            (thing("ellipse", "#743c2b"), thing("rectangle", "#743c2b")),
            (Image.new("RGB", (800, 1000), "#fff"), thing("ellipse", "#183f38")),
            (Image.new("RGB", (800, 1000)), Image.new("RGB", (800, 1000))),
        ):
            self.assertFalse(found(one, other))

    def test_a_light_in_the_middle_is_in_many_pictures(self):
        def glow(x, y, size):
            image = Image.new("L", (400, 500), 20)
            pen = ImageDraw.Draw(image)
            for step in range(60):
                r = size * (1 - step / 60)
                pen.ellipse((x - r, y - r, x + r, y + r), fill=20 + step * 3)
            return image

        self.assertFalse(found(glow(200, 250, 220), glow(210, 240, 260)))

    def test_upside_down(self):
        image = shot("square", (960, 960))
        one, other = photos.Photo(image), photos.Photo(ImageOps.flip(image))
        steps = lambda photo: photos._steps(photo.image, 16, (0, 0, 96, 96))
        self.assertEqual(photos._flipped(steps(one), 16), steps(other))

    def test_strange_shapes(self):
        for size in ((3000, 40), (40, 3000), (30, 30), (1, 1)):
            self.assertFalse(found(Image.new("RGB", size, "#abc"), shot("loom")))


class Check(pottery.Studio):
    """A new ad with the photo of an ad that ran. Nobody labelled or read anything."""

    def setUp(self):
        super().setUp()
        films.stand_in(self, ffmpeg=True)
        self.photo = shot("bench")
        self.photo.save(self.ads / "media/mug.png")
        self.load()

    def save(self, name, image):
        image.save(self.home / f"{name}.png")
        return self.home / f"{name}.png"

    def draft(self, *files, headline="A bench by the window"):
        words = ("--headline", headline, "--text", "none", "--permission", "yes")
        return self.run_kit("check-ad", *files, *words)

    def test_it_is_a_reason_to_read_both(self):
        new = panel(cut(self.photo, 0.1, 0.1, 0.9, 0.9), "Sit down", top=True)
        said = self.draft(self.save("cut", new))
        self.assertEqual(said["found_by"]["maybe_photo"], ["ad-007"])
        self.assertIn("compare-ads new-001 ad-007", said["direct_review"][0])
        answer = said["different"]
        self.assertIsNone(answer["kind"])
        self.assertIn("ad-007", answer["test"])
        self.assertIn(HINT, answer["test"])
        note = "may have the same photo, cut or with other words. Look at both."
        self.assertIn(note, " ".join(said["notes"]))
        row = next(row for row in said["closest"] if row["ad"] == "ad-007")
        self.assertEqual(row["looks"], "Maybe the same photo")
        # Nobody looked yet, so nothing says that it is the same one or a repeat.
        self.assertIsNone(said["twin"])
        self.assertEqual(said["found_by"]["looks_alike"], [])

    def test_the_hint_goes_when_somebody_read_both(self):
        """It asks to look at both, and a reader did that."""
        new = panel(cut(self.photo, 0.1, 0.1, 0.9, 0.9), "Sit down", top=True)
        self.draft(self.save("cut", new))
        form = self.run_kit("compare-ads", "new-001", "ad-007")
        seen = dict(part=1, detail="The same bench")
        reply = dict(code=form["code"], promise="same", template="same", why="One photo")
        path = self.home / "whole.json"
        path.write_text(json.dumps(reply | dict(left=seen, right=seen)), encoding="utf8")
        self.run_kit("compare-ads", "new-001", "ad-007", "--review", path, "--remember")
        said = self.run_kit("check-ad", "new-001")
        self.assertEqual(said["different"]["title"], "Close variation")
        self.assertNotIn("may have the same photo", " ".join(said["notes"]))

    def test_another_photo_is_no_hint(self):
        said = self.draft(self.save("other", shot("stool")))
        self.assertEqual(said["found_by"]["maybe_photo"], [])
        self.assertNotIn("same photo", " ".join(said["notes"]))

    def test_a_card_and_the_first_card(self):
        cut_ = cut(self.photo, 0.1, 0.05, 0.95, 0.9)
        cards = [self.save("one", shot("one")), self.save("two", cut_)]
        said = self.draft(*cards)
        self.assertEqual(said["found_by"]["maybe_photo"], ["ad-007"])

    def test_two_new_ads(self):
        here = shot("window")
        self.draft(self.save("first", panel(here, "For rainy days")))
        other = panel(cut(here, 0.06, 0.06, 0.94, 0.94), "For sunny days", top=True)
        said = self.draft(self.save("second", other), headline="Open on Sunday")
        self.assertEqual(said["found_by"]["maybe_photo"], ["new-001"])
        self.assertIn(f"Read it next to new-001. {HINT}", said["different"]["test"])

    def test_each_pair_is_searched_once(self):
        new = self.save("cut", cut(self.photo, 0.1, 0.1, 0.9, 0.9))
        first = self.draft(new)
        with patch.object(photos, "same_photo", side_effect=AssertionError):
            again = self.run_kit("check-ad", "new-001")
        self.assertEqual(again["found_by"], first["found_by"])

    def test_a_missing_picture_is_no_hint_and_no_error(self):
        new = self.save("cut", cut(self.photo, 0.1, 0.1, 0.9, 0.9))
        for path in (self.workspace / "ads/media").glob("*.png"):
            path.unlink()
        said = self.draft(new)
        self.assertEqual(said["found_by"]["maybe_photo"], [])

    def film(self, name, image, *, black=False):
        """A made-up video whose stills show this picture, after a black start if asked."""
        path = films.video(self.home, name, [0, "black"], [900, name])
        real = films.scene
        scene = lambda called, *a, **k: (
            image.resize((432, 540)) if called == name else real(called, *a, **k)
        )
        patched = patch.object(films, "scene", scene)
        patched.start()
        self.addCleanup(patched.stop)
        return path

    def test_a_video_that_starts_with_a_photo_they_have(self):
        new = cut(self.photo, 0.08, 0.08, 0.92, 0.92)
        said = self.draft(self.film("bench film", new))
        self.assertEqual(said["found_by"]["maybe_photo"], [])  # No stills yet.
        self.run_kit("check-ad", "new-001", "--in-order")
        said = self.run_kit("check-ad", "new-001")
        self.assertEqual(said["found_by"]["maybe_photo"], ["ad-007"])


if __name__ == "__main__":
    import unittest

    unittest.main()
