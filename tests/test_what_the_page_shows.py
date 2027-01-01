"""What My ads says about a link that leads nowhere known, and which still it shows.

All of it is made up.
"""

import hashlib
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import draft_case
import pottery
from PIL import Image, ImageDraw

from src.creative_signal import in_order
from src.creative_signal.ad_groups import page_of


class OnlyMeta(pottery.Studio):
    """Meta writes its own address as the link of a form or a chat."""

    def setUp(self):
        super().setUp()

        def change(rows):
            for row in rows:
                if row["Ad name"] in ("Apron", "Mug", "Vase"):
                    row["Link"] = "http://fb.me/"

        self.edit("ads.csv", change)
        self.load()

    def test_they_share_no_page_and_the_ad_says_why(self):
        data = self.data()
        ads = {ad["title"]: ad for ad in data["ads"]}
        for name in ("Apron", "Mug", "Vase"):
            self.assertEqual(ads[name]["page"], "")
            self.assertIn("address of Meta", " ".join(ads[name]["notes"]))
            self.assertEqual(ads[name]["state"], "Ready")
        self.assertNotIn("address of Meta", " ".join(ads["Bowl"]["notes"]))
        groups = next(p for p in data["pages"] if p["key"] == "page")["groups"]
        self.assertNotIn("fb.me", str(groups))

    def test_a_page_on_it_is_still_a_page(self):
        for page in ("facebook.com/kilnleaf", "fb.me/kilnleaf-class"):
            self.assertEqual(page_of(dict(page=page)), page)
        for page in ("fb.me", "facebook.com", "www.facebook.com", "m.me"):
            self.assertEqual(page_of(dict(page=page)), "")


class FirstStill(unittest.TestCase):
    """A black start with one small line isn't what the video shows."""

    def shown(self, *stills):
        with TemporaryDirectory() as folder:
            rows = []
            for n, draw in enumerate(stills):
                image = Image.new("RGB", (400, 500), "black")
                draw(ImageDraw.Draw(image))
                path = Path(folder, f"{n}.png")
                image.save(path)
                digest = hashlib.sha256(path.read_bytes()).hexdigest()
                rows.append(dict(file=path.name, sha256=digest, n=n))

            class Kept:
                def folder(self, part):
                    return folder

                def load(self, parts):
                    return dict(opening=rows)

            found = in_order.showing(Kept(), {})
            return found and found["n"]

    def line(self, draw):
        draw.rectangle((40, 230, 200, 238), fill="white")

    def scene(self, draw):
        draw.rectangle((0, 0, 400, 260), fill="white")

    def quiet(self, draw):
        draw.rectangle((0, 0, 400, 500), fill=(90, 90, 90))
        draw.ellipse((100, 100, 300, 300), fill=(190, 190, 190))

    def test_the_first_full_scene_comes_before_a_line_on_black(self):
        self.assertEqual(self.shown(self.line, self.scene), 1)

    def test_a_line_on_black_is_shown_if_there_is_nothing_else(self):
        self.assertEqual(self.shown(self.line, self.line), 0)

    def test_the_start_stays_if_it_shows_something(self):
        self.assertEqual(self.shown(self.quiet, self.scene), 0)

    def test_only_empty_stills_show_none(self):
        self.assertIsNone(self.shown(lambda draw: None))


class Letters(unittest.TestCase):
    def test_a_link_reads_like_its_page(self):
        page = lambda link: page_of({"page": link})
        self.assertEqual(page("clay.example/caf%C3%A9-kiln"), "clay.example/café-kiln")
        # What stands for a sign, or for nothing that anybody can read, stays as it is.
        for link in ("clay.example/a%2Fb", "clay.example/%E9t%E9", "clay.example/%C2%85"):
            self.assertEqual(page(link), link)


class OtherPlaces(draft_case.Draft):
    """A picture for stories that may be another one. Before, nobody was told to open it."""

    def setUp(self):
        super().setUp()
        with Image.open(self.loaded("mug.png")) as image:
            wide = image.convert("RGB")
        tall = Image.new("RGB", (540, 960), "#223344")
        # Cut like this, the kit can’t tell if it’s the same picture.
        part = wide.crop((100, 100, wide.width - 200, wide.height - 200))
        tall.paste(part.resize((540, 540)), (0, 210))
        tall.save(self.ads / "media/mug-story.png")

        def change(rows):
            for row in rows:
                row["Other placements"] = "mug-story.png" * bool(pottery.of(row, 7))

        self.reload(change=change)

    def test_whoever_labels_the_ad_gets_its_other_picture(self):
        reply = self.run_kit("save-labels", "--with", "assistant", "--replace")
        rows = {row["ad"]: row for row in reply["to_label"]}
        (path,) = rows["ad-007"]["other_places"]
        self.assertNotIn(path, rows["ad-007"]["files"])
        self.assertTrue(Path(path).is_file())
        self.assertIn("Under other_places", reply["next"])
        self.assertNotIn("other_places", rows["ad-008"])

    def test_the_sheets_say_what_they_leave_out(self):
        reply = self.run_kit("check-ad", "new-001", "--look-at-all")
        self.assertEqual(reply["other_places"]["ads"], ["ad-007"])

    def test_a_picture_that_nobody_may_use_stays_out(self):
        self.one_ad(7, Permission="no")
        reply = self.run_kit("check-ad", "new-001", "--look-at-all")
        self.assertNotIn("other_places", reply)


if __name__ == "__main__":
    unittest.main()
