"""My ads shows a still of a video if somebody made its stills. All of it is made up."""

import base64
import json
from hashlib import sha256

import films
import pottery

from src.creative_signal.ad_import import refresh


class Still(pottery.Studio):
    """The studio has one video, ad-004, and it is the example's own file."""

    def setUp(self):
        super().setUp()
        films.stand_in(self, ffmpeg=True)
        self.load()

    def draft(self, name, *scenes):
        path = films.video(self.home, name, *scenes)
        words = ("--headline", "A bowl of your own", "--text", "none")
        self.run_kit("check-ad", path, *words, "--permission", "yes")

    def ad(self, name="ad-004"):
        refresh(self.workspace)
        page = self.data()
        return next(ad for ad in page["ads"] if ad["ad"] == name), page["pics"]

    def test_without_stills_the_page_says_video(self):
        ad, pics = self.ad()
        self.assertEqual(ad["art"], "Video")
        self.assertNotIn("pics", ad)

    def test_a_loaded_video_shows_its_first_still(self):
        self.run_kit("check-ad", "ad-004", "--in-order")
        ad, pics = self.ad()
        (one,) = ad["pics"]
        self.assertEqual(one, sha256(films.VIDEO.read_bytes()).hexdigest())
        self.assertTrue(pics[one].startswith("data:image/jpeg;base64,"))
        self.assertTrue(ad["still"])
        self.assertEqual(ad["kind"], "Video")

    def test_the_board_shows_the_same_still(self):
        """Before, each video there was an empty box, also if My ads had its still."""

        def covers():
            refresh(self.workspace)
            html = (self.workspace / "ads/board.html").read_text("utf8")
            _, _, rest = html.partition('"names":')
            names, _ = json.JSONDecoder().raw_decode(rest.lstrip())
            return next(row["covers"] for row in names.values() if row["format"] == "video")

        self.assertEqual(covers(), [None])
        self.run_kit("check-ad", "ad-004", "--in-order")
        (still,) = covers()
        self.assertTrue(base64.b64decode(still).startswith(b"\xff\xd8"))

    def test_a_picture_is_no_still(self):
        ad, _ = self.ad("ad-002")
        self.assertTrue(ad["pics"])
        self.assertNotIn("still", ad)

    def test_an_empty_start_is_skipped(self):
        self.draft("dark", [0, "black"], [900, "bowl"])
        self.draft("night", [0, "black"])
        shown = {}
        for ident in ("new-001", "new-002"):
            self.run_kit("check-ad", ident, "--in-order")
            refresh(self.workspace)
            shown[ident] = next(row for row in self.data()["fresh"] if row["id"] == ident)
        self.assertIn("pic", shown["new-001"])
        self.assertEqual(shown["new-002"]["art"], "Video")

    def test_a_damaged_still_is_left_out(self):
        self.run_kit("check-ad", "ad-004", "--in-order")
        for path in (self.workspace / "ads/in-order").rglob("opening-*.png"):
            path.write_bytes(b"no picture")
        ad, _ = self.ad()
        self.assertEqual(ad["art"], "Video")

    def test_a_video_they_may_not_use_stays_hidden(self):
        self.run_kit("check-ad", "ad-004", "--in-order")
        self.edit(
            "ads.csv",
            lambda rows: [
                row | {"Permission": "no"} if row["Ad ID"].endswith("004") else row
                for row in rows
            ],
        )
        self.load()
        ad, pics = self.ad()
        self.assertIn("Hidden", ad["art"])
        self.assertNotIn(sha256(films.VIDEO.read_bytes()).hexdigest(), pics)


if __name__ == "__main__":
    import unittest

    unittest.main()
