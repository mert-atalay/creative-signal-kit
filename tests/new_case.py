"""Pictures, labels and two ads that ran, for the tests of a new ad. All fictional."""

import json
from unittest import TestCase

import ads_folder as made
import codes
import test_next_briefs as briefs
from PIL import Image, ImageDraw

NEW = "Bring a friend and share one wheel for the afternoon."
LONG = "Stoneware forgives a slow start while porcelain shows every single fingerprint you leave."


def scene(path, kind, *, size=(600, 600), sign=None):
    """Four drawings that nobody would mix up. `sign` puts another word on one."""
    image = Image.new("RGB", (600, 600), "#F6ECD8")
    draw = ImageDraw.Draw(image)
    if kind == "door":
        draw.rectangle((0, 0, 600, 600), fill="#BCD3D6")
        draw.rectangle((190, 90, 410, 560), fill="#183E38")
        draw.ellipse((360, 330, 390, 360), fill="#D9A066")
    elif kind == "stripes":
        for n in range(0, 600, 120):
            draw.rectangle((n, 0, n + 55, 600), fill="#763F2D")
    elif kind == "rings":
        for n, color in enumerate(("#8FA98F", "#F6ECD8", "#183E38", "#D9958A")):
            draw.ellipse((40 + n * 65, 40 + n * 65, 560 - n * 65, 560 - n * 65), color)
    else:
        for n in range(6):
            draw.rectangle((n * 100, 500 - n * 90, n * 100 + 99, 600), fill="#D9A066")
    if sign:
        draw.rectangle((30, 20, 170, 70), fill=sign)
    if size != (600, 600):
        # The same picture in a taller frame, as for stories.
        tall = Image.new("RGB", size, "#BCD3D6")
        tall.paste(image, ((size[0] - 600) // 2, (size[1] - 600) // 2))
        image = tall
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path)
    return path


class Loaded(TestCase):
    """A workspace without any ads."""

    run_kit, confirm, data = (
        getattr(briefs.many.Command, name) for name in ("run_kit", "confirm", "data")
    )

    def setUp(self):
        briefs.many.Command.setUp(self)
        brand = json.loads((self.workspace / "brand.json").read_text("utf8"))
        self.audience, self.theme = brand["audiences"][0], brand["themes"][0]


class Base(Loaded):
    """What puts labels on ads, without any test."""

    def axes(self, sure=0.9, unsure=(), **changes):
        values = {
            **briefs.OLD,
            "intended_audience": self.audience,
            "messaging_theme": self.theme,
            "hook_tactic": "question",
            **changes,
        }
        return {
            key: dict(
                value=value,
                confidence=0.3 if key in unsure else sure,
                evidence_ids=["words", "look"],
            )
            for key, value in values.items()
            if value
        }

    def file(self, found):
        path = self.home / "answer.json"
        box = [0, 0, 1, 1]
        seen = [
            dict(id="words", source="headline", note="The headline"),
            dict(id="look", source="pixels", part=1, box=box, note="The picture"),
        ]
        parts = [dict(part=1, tags={})]
        labels = {
            k: dict(evidence=seen, axes=v, segments=parts) for k, v in found.items()
        }
        return codes.add(self.workspace, path, labels)

    def write_labels(self, found):
        self.run_kit("save-labels", "--with", "assistant")
        path = self.file(found)
        return self.run_kit("save-labels", "--labels", path, "--assistant", "claude")


class Case(Base):
    """Two ads that ran: a door for beginners, and stripes for people who know clay."""

    def setUp(self):
        super().setUp()
        media = self.ads / "media"
        words = [
            ("Your first class starts here.", "Hang up your coat and pick an apron.")
        ]
        words.append(("Stoneware or porcelain?", LONG))
        rows = [
            made.ad(n, Headline=head, **{"Post text": text})
            for n, (head, text) in enumerate(words, 1)
        ]
        made.write(self.ads, rows, made.days(1) + made.days(2, spend="4.00"))
        scene(media / "ad-1.png", "door")
        scene(media / "ad-2.png", "stripes")
        self.confirm()
        first = dict(need="first_visit", angle="how_it_works")
        self.write_labels({"ad-001": self.axes(**first), "ad-002": self.axes()})

    def new(self, kind="rings", *more, name="new.png", headline=NEW, text=NEW, **how):
        path = scene(self.home / name, kind, **how)
        words = ("--headline", headline, "--text", text, "--permission", "yes")
        return self.run_kit("check-ad", path, *words, *more)

    def answer(self, ident="new-001", **axes):
        path = self.file({ident: self.axes(**axes)})
        return self.run_kit(
            "check-ad", ident, "--labels", path, "--assistant", "claude"
        )

    def fresh(self):
        return self.data()["fresh"]
