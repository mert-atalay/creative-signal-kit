"""The ads that come closest to a new one, and how the kit gets somebody to read them.

Ads can be close without one photo or one layout: the same collection in another room, or
the same offer in other words. All of it is made up.
"""

import json
import unittest

import films
from draft_case import BOWL, MUG, VASE
from PIL import Image
from test_lineup import NEW, Sheets

from src.creative_signal import draft_answer, near_words

CLOSE = draft_answer.POINTS["comes_close"]
FILM = "ad-004"


def ad(headline, text="(no post text)", **quotes):
    rows = [
        dict(id=str(n), source=source, note=note)
        for n, (source, note) in enumerate(quotes.items())
    ]
    return dict(headline=headline, text=text, vision=dict(evidence=rows))


def others(*names):
    """Ads about something else, so that a word of two ads is still a rare one."""
    return {name: ad(f"Lamp {name}", "For one evening.") for name in names}


class RareWords(unittest.TestCase):
    def test_a_name_that_few_ads_have_comes_first(self):
        ads = {
            "ad-001": ad("A sofa for your home", "Order your sofa today."),
            "ad-002": ad("A chair for your home", "Order your chair today."),
            "ad-003": ad("Meet Larkspur", "A bench for two."),
            "ad-004": ad("A lamp for your home", "Order your lamp today."),
        }
        new = ad("Larkspur for your home", "Order yours today.")
        self.assertEqual(near_words.order(new, ads), ["ad-003"])

    def test_words_in_the_picture_count_too(self):
        ads = {
            "ad-001": ad("New in", ocr="“Larkspur, now in moss”"),
            "ad-002": ad("New in", pixels="Somebody reads about Larkspur"),
            "ad-003": ad("New in", speech="“This is Larkspur”"),
            **others("ad-004", "ad-005", "ad-006"),
        }
        found = near_words.order(ad("Larkspur in clay"), ads)
        self.assertEqual({*found}, {"ad-001", "ad-003"})

    def test_a_long_text_is_not_close_just_because_it_is_long(self):
        long = " ".join(f"word{n}" for n in range(80))
        ads = {
            "ad-001": ad("Larkspur bench", f"{long} oak linen"),
            "ad-002": ad("Larkspur bench", "For two."),
            **others("ad-003", "ad-004", "ad-005", "ad-006"),
        }
        found = near_words.order(ad("Larkspur bench", "Oak for two."), ads)
        self.assertEqual(found[0], "ad-002")

    def test_nothing_in_common_is_nobody(self):
        ads = {"ad-001": ad("(no headline)", "(no post text)"), "ad-002": ad("A lamp")}
        for new in (ad("Three plates"), ad("(no headline)"), dict(headline="", text="")):
            self.assertEqual(near_words.order(new, ads), [])
        self.assertEqual(near_words.order(ad("A lamp"), {}), [])

    def test_the_order_never_changes_by_itself(self):
        ads = {f"ad-{n:03d}": ad("Clay and oak and linen") for n in (3, 1, 2)}
        ads |= others("ad-004", "ad-005", "ad-006", "ad-007")
        found = near_words.order(ad("Oak linen clay"), ads)
        self.assertEqual(found, ["ad-001", "ad-002", "ad-003"])


class Named(Sheets):
    titles = {VASE: "Vase", BOWL: "Bowl"}

    def number(self, ident, form=None):
        """The number of an ad's picture, found by what the sheet shows there."""
        form = form or self.sheets()
        for n in range(1, form["pictures"] + 1):
            row = [dict(n=n, detail="This one")]
            seen = self.looked(form, same_photo=row)["found_by"]["same_photo"]
            if ident in seen:
                return n
        self.fail(f"{ident} is on no sheet")

    def close(self, *ads, **more):
        form = self.sheets()
        rows = [
            dict(n=self.number(name, form), detail=f"The same shelf as {name}")
            for name in ads
        ]
        return self.looked(form, comes_close=rows, **more)


class Naming(Named):
    """Somebody who sees all the pictures says which ones to read first."""

    def test_the_named_ad_is_the_first_one_to_read(self):
        for name in (VASE, BOWL):
            with self.subTest(name):
                said = self.close(name)
                self.assertEqual(said["found_by"]["comes_close"], [name])
                self.assertIn(f"compare-ads {NEW} {name}", said["direct_review"][0])
                found = said["different"]
                self.assertIsNone(found["kind"])
                self.assertEqual(found["test"], f"Read it next to {name}. {CLOSE}")
                self.assertTrue(said["run_next"].endswith(f"compare-ads {NEW} {name}"))
                title = self.titles[name]
                self.assertIn(f"Close to “{title}”: The same shelf", " ".join(found["why"]))

    def test_after_a_reading_the_words_of_the_reader_say_why(self):
        self.close(VASE, BOWL)
        self.whole(NEW, VASE, "same", "different")
        self.assertNotIn("Close to", " ".join(self.different()["why"]))
        self.whole(NEW, VASE, "different", "different")
        self.first(NEW, VASE, "different", "different")
        found = self.different()
        self.assertIsNone(found["kind"])
        self.assertNotIn(f"Close to “{self.titles[VASE]}”", " ".join(found["why"]))
        self.assertIn(f"Close to “{self.titles[BOWL]}”", " ".join(found["why"]))

    def test_nobody_calls_an_ad_new_before_the_closest_ones_were_read(self):
        self.close(VASE, BOWL)
        self.whole(NEW, MUG, "different", "different")
        self.first(NEW, MUG, "different", "different")
        for name in (VASE, BOWL):
            found = self.different()
            self.assertIsNone(found["kind"])
            self.assertIn(f"Read it next to {name}", found["test"])
            self.whole(NEW, name, "different", "different")
            self.first(NEW, name, "different", "different")
        self.assertEqual(self.kind(), "distinct_concept")

    def test_the_reading_decides_and_not_the_name(self):
        self.close(VASE)
        self.whole(NEW, VASE, "same", "different")
        found = self.different()
        self.assertEqual(found["kind"], "visual_refresh")
        self.assertEqual([row["ad"] for row in found["like"]], [VASE])

    def test_a_close_variation_asks_for_no_more_readings(self):
        self.close(VASE, BOWL)
        self.whole(NEW, VASE, "same", "same")
        found = self.different()
        self.assertEqual(found["kind"], "close_variation")
        self.assertNotIn(BOWL, found["todo"])
        self.assertNotIn(CLOSE, found["todo"])

    def test_an_answer_without_this_list_still_counts(self):
        said = self.looked(self.sheets())
        self.assertEqual(said["found_by"]["comes_close"], [])
        self.assertNotIn(CLOSE, json.dumps(said, ensure_ascii=False))

    def test_what_is_refused(self):
        form, row = self.sheets(), lambda n, detail="A shelf": dict(n=n, detail=detail)
        for why, rows in {
            "one to 3": [],
            "one to 3 ": [row(n) for n in range(1, 5)],
            "once": [row(1), row(1)],
            "sheet you opened": [row(99)],
            "in detail": [form["write"]["comes_close"][0]],
        }.items():
            with self.subTest(why), self.assertRaisesRegex(ValueError, why.strip()):
                self.looked(form, comes_close=rows)
        with self.assertRaisesRegex(ValueError, "in detail"):
            self.looked(form, same_photo=form["write"]["same_photo"])

    def test_one_picture_in_two_ads_is_one_reading(self):
        """The ad with the words of the new one stands for both."""
        words = ("A present from the wheel", "For two evenings in June.")
        other = self.add(self.loaded("vase.png"), *words)
        new = self.add(self.plain("june.png", "#6688aa"), "For June", words[1])
        form = self.sheets(new)
        for n in range(1, form["pictures"] + 1):
            rows = [dict(n=n, detail="A vase")]
            said = self.looked(form, new, same_photo=rows, comes_close=rows)["found_by"]
            if VASE in said["same_photo"]:
                self.assertLessEqual({VASE, other}, {*said["same_photo"]})
                self.assertEqual(said["comes_close"], [other])
                return
        self.fail("The vase is on no sheet")


class Videos(Sheets):
    def setUp(self):
        super().setUp()
        films.stand_in(self, ffmpeg=True)

    def test_one_command_puts_all_videos_on_the_sheets(self):
        before = self.sheets()
        self.assertIn(FILM, [row["ad"] for row in before["not_on_a_sheet"]])
        self.assertIn("see_videos", before["then"])
        self.assertTrue(before["see_videos"].endswith(f"check-ad {FILM} --in-order"))
        self.run_kit("check-ad", FILM, "--in-order")
        after = self.sheets()
        self.assertEqual(after["pictures"], before["pictures"] + 1)
        self.assertNotIn(FILM, [row["ad"] for row in after["not_on_a_sheet"]])
        self.assertNotIn("see_videos", after)
        rows = [dict(n=n, detail="A wheel") for n in range(1, after["pictures"] + 1)]
        said = self.looked(after, same_layout=rows)["found_by"]["same_layout"]
        self.assertIn(FILM, said)

    def test_the_still_on_the_sheet_shows_something(self):
        path = films.video(self.home, "late", [0, "black"], [900, "kiln"])
        self.add(path, "A late start")
        self.run_kit("check-ad", "new-002", "--in-order")
        form = self.sheets()
        kiln = films.scene("kiln")
        kiln.thumbnail((288, 288))
        middle = kiln.getpixel((kiln.width // 2, kiln.height // 2))
        cells = self.cells(form).values()
        shown = [cell.getpixel((cell.width // 2, 150)) for cell in cells]
        self.assertTrue(
            any(max(abs(a - b) for a, b in zip(middle, one)) < 12 for one in shown)
        )

    def test_a_video_without_ffmpeg_gets_no_command_that_fails(self):
        films.stand_in(self, ffmpeg=False)
        form = self.sheets()
        self.assertNotIn("see_videos", form)
        self.assertNotIn("see_videos", form["then"])
        self.assertIn(FILM, [row["ad"] for row in form["not_on_a_sheet"]])

    def test_a_damaged_still_does_not_stop_the_others(self):
        self.run_kit("check-ad", FILM, "--in-order")
        count = self.sheets()["pictures"]
        for path in (self.workspace / "ads/in-order").rglob("opening-*.png"):
            path.write_bytes(b"no picture")
        self.assertEqual(self.sheets()["pictures"], count)

    def test_a_new_video_is_shown_by_its_stills(self):
        path = films.video(self.home, "glaze", [0, "glaze"], [1500, "shelf"])
        new = self.add(path, "Glaze day")
        form = self.sheets(new)
        self.assertEqual([one[-4:] for one in form["new_picture"]], [".mp4"])
        self.assertIn(f"check-ad {new} --in-order", form["see_it"])
        self.run_kit("check-ad", new, "--in-order")
        form = self.sheets(new)
        self.assertNotIn("see_it", form)
        self.assertGreater(len(form["new_picture"]), 1)
        for file in form["new_picture"]:
            with Image.open(file) as still:
                self.assertEqual(still.size, (432, 540))


class Reply(Named):
    """A long reply gets cut off at its end, and two answers at once confuse a reader."""

    def test_the_answer_and_the_next_step_are_at_the_top(self):
        keys = [*self.close(VASE)]
        self.assertEqual(keys[3:6], ["different", "then", "run_next"])
        self.assertEqual(keys[-1], "comparisons")

    def test_look_first_and_then_read(self):
        said = self.check()
        self.assertIn("run look_at_all and save what you saw", said["then"])
        self.assertNotIn("look_at_all", self.close(VASE)["then"])

    def test_what_somebody_read_is_no_longer_on_the_list(self):
        self.close(VASE)
        self.whole(NEW, VASE, "different", "different")
        said = self.check()
        named = lambda key: [line.split(f"{NEW} ")[1] for line in said[key]]
        self.assertNotIn(VASE, named("direct_review"))
        self.assertIn(f"{VASE} --opening-only", named("opening_review"))
        self.assertTrue(said["run_next"].endswith(f"{NEW} {VASE} --opening-only"))
        self.first(NEW, VASE, "different", "different")
        said = self.check()
        self.assertNotIn(f"{VASE} --opening-only", named("opening_review"))

    def test_the_second_reading_keeps_the_order_of_the_first(self):
        self.close(VASE)
        self.whole(VASE, NEW, "different", "different")
        said = self.check()
        command = f"compare-ads {VASE} {NEW} --opening-only"
        self.assertTrue(said["run_next"].endswith(command))
        self.assertTrue(any(line.endswith(command) for line in said["opening_review"]))

    def test_the_first_look_does_not_deny_a_photo_that_a_reader_saw(self):
        said = self.close(VASE, same_photo=[])
        self.assertNotIn("same photo", said["because"])
        rows = [dict(n=self.number(VASE), detail="The blue vase")]
        said = self.looked(self.sheets(), same_photo=rows)
        self.assertIn("A reader saw the same photo in", said["because"])
        self.assertNotIn("No ad has nearly the same picture", said["because"])

    def test_a_refused_quote_names_its_side_and_field(self):
        form = self.run_kit("compare-ads", NEW, VASE)
        reply = dict(code=form["code"], promise="same", template="same", why="Made up")
        good, bad = dict(part=1, detail="A vase"), dict(field="text", quote="No such words")
        for side, other in (("left", "right"), ("right", "left")):
            file = self._save("whole.json", reply | {side: bad, other: good})
            with self.assertRaisesRegex(ValueError, f"{side} side.*post text"):
                self.run_kit("compare-ads", NEW, VASE, "--review", file)


if __name__ == "__main__":
    unittest.main()
