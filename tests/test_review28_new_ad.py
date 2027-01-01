"""Findings of an independent review about the check of a new ad. All of it is made up.

The answer must not call an ad new while an ad with the very same picture is unread, and
each next step has to lead somewhere.
"""

import json
import unittest
from random import Random
from unittest.mock import patch

import films
import pottery
from draft_case import BOWL, GIFT, MUG, MUG_WORDS, VASE
from PIL import Image, ImageDraw, ImageOps
from test_lineup import NEW
from test_one_photo import cut, panel, shot
from test_silent_picture import Silent

CARDS, TILES, FILM = "ad-003", "ad-010", "ad-004"
DISTINCT = "distinct_concept"


class Steps(Silent):
    """A reader who does what the kit says, and finds every ad different."""

    def number(self, ad, ident=NEW, form=None):
        form = form or self.sheets(ident)
        for n in range(1, form["pictures"] + 1):
            row = [dict(n=n, detail="This one")]
            if ad in self.looked(form, ident, same_photo=row)["found_by"]["same_photo"]:
                return n
        self.fail(f"{ad} is on no sheet")

    def named(self, *ads, ident=NEW):
        """Look at every sheet once and name these ads as the closest."""
        form = self.sheets(ident)
        rows = [dict(n=self.number(ad, ident, form), detail=f"Like {ad}") for ad in ads]
        every = [sheet["sheet"] for sheet in form["sheets"]]
        return self.looked(form, ident, comes_close=rows, sheets=every)

    def apart(self, ident, other):
        """Both readings say that the two are different."""
        self.whole(ident, other, "different", "different")
        return self.first(ident, other, "different", "different")

    def state(self, ident=NEW):
        """The answer and the next step. Without labels, the reply holds them back."""
        from src.creative_signal import new_ads

        desk = new_ads._Desk(self.workspace)
        return desk.today(desk.drafts.one(ident))

    def follow(self, ident, most=12):
        """Run each next step that reads a pair, until the answer is there."""
        done = []
        for _ in range(most):
            found = self.state(ident)
            step = found["run_next"]
            if found["answer"]["kind"] or "compare-ads" not in step:
                return done
            words = step.split("compare-ads ")[1].split()
            self.assertNotIn(step, done, "the same step came back")
            done.append(step)
            (self.first if "--opening-only" in words else self.whole)(
                *words[:2], "different", "different"
            )
        self.fail(f"still not done after {most} steps")


    def new_ads_in(self, steps):
        """How many of the other new ads had to be read. Here only those look alike."""
        return len({step.split()[-1] for step in steps if step.split()[-1][:4] == "new-"})


class SamePicture(Steps):
    """A shared picture file is a reason to read."""

    def draft(self, *files, words="An evening in June"):
        words = ("--headline", words, "--text", "none", "--permission", "yes")
        return self.run_kit("check-ad", *files, *words)["ad"]

    def unread(self, new, other):
        self.named(TILES, ident=new)
        self.apart(new, TILES)
        found = self.state(new)
        self.assertIsNone(found["answer"]["kind"])
        self.assertIn(other, found["answer"]["test"])
        self.assertTrue(found["run_next"].endswith(f"compare-ads {new} {other}"))
        self.apart(new, other)
        found = self.state(new)
        self.assertNotIn(f"{new} {other}", found["run_next"])
        self.follow(new)  # It has no labels, so the kit asks for one more ad.
        self.assertEqual(self.kind_of(new), DISTINCT)

    def test_the_new_picture_is_a_card_of_a_carousel(self):
        self.unread(self.draft(self.loaded("hour-2.png")), CARDS)

    def test_the_same_cards_in_another_order(self):
        cards = [self.loaded(f"hour-{n}.png") for n in (2, 3, 1)]
        self.unread(self.draft(*cards), CARDS)

    def test_a_later_card_is_the_picture_of_an_ad(self):
        cards = [self.plain("one.png", "#8899aa"), self.loaded("mug.png")]
        self.unread(self.draft(*cards), MUG)

    def test_a_card_of_another_new_ad_is_a_reason_too(self):
        one = self.draft(self.plain("a.png", "#aa9988"), self.plain("b.png", "#335577"))
        new = self.draft(self.plain("b.png", "#335577"))
        self.assertIn(one, self.check(new)["found_by"]["same_card"])

    def test_one_end_card_in_many_ads_needs_only_a_few_readings(self):
        last = shot("end card", (540, 675))
        last.save(self.home / "end.png")
        for n in range(5):
            first = self.home / f"first-{n}.png"
            shot(f"scene {n}", (540, 675)).save(first)
            words = "Mugs Vases Tiles Bowls Lamps".split()[n]
            self.draft(first, self.home / "end.png", words=f"{words} for a {n + 2}-day trip")
        shot("the new one", (540, 675)).save(self.home / "new.png")
        new = self.draft(self.home / "new.png", self.home / "end.png")
        self.assertEqual(len(self.check(new)["found_by"]["same_card"]), 5)
        self.named(VASE, ident=new)
        self.assertEqual(self.new_ads_in(self.follow(new)), 3)
        self.assertEqual(self.kind_of(new), DISTINCT)


class NothingRead(Steps):
    def test_another_new_ad_alone_is_not_all_your_ads(self):
        other = self.add(self.plain("plate.png", "#8FA98F"), "A plate for two")
        self.looked(self.sheets())
        self.apart(NEW, other)
        found = self.check()
        self.assertIsNone(found["different"]["kind"])
        self.assertIn("0 of your 12 ads", found["different"]["read"])
        self.assertIn("compare-ads", found["run_next"])

    def test_it_asks_for_the_closest_ads_if_nobody_named_them(self):
        said = self.looked(self.sheets())
        self.assertIn("comes_close", said["then"])
        self.apart(NEW, VASE)
        found = self.different()
        self.assertIn("comes_close", found["todo"] or found["test"])
        self.named(VASE)
        found = self.check()
        self.assertEqual(found["different"]["kind"], DISTINCT)
        self.assertNotIn("comes_close", found["different"]["todo"] + found["then"])


class OneDesign(Steps):
    """Many ads with one busy background are one design, and no one photo."""

    def design(self, name):
        """The same pattern in other colors, with another product and other words on it."""
        some = Random(name)
        tint = lambda low: tuple(some.randrange(low, low + 90) for _ in range(3))
        image = shot("one busy background", (540, 675)).convert("L")
        image = ImageOps.colorize(image, tint(0), tint(160))
        ImageDraw.Draw(image).rectangle((60, 440, 480, 640), fill=tint(120))
        image.paste(shot(name, (380, 160)), (80, 460))
        path = self.home / f"{name}.png"
        image.save(path)
        return path

    def setUp(self):
        super().setUp()
        for n in range(7):
            self.add(self.design(f"product {n}"), f"Product number {n} is here")
        self.new = self.add(self.design("the newest"), "The newest one")

    def test_a_few_of_them_are_enough(self):
        found = self.state(self.new)
        self.assertEqual(len(found["leads"]["maybe_photo"]), 7)
        self.assertIn("background", found["answer"]["test"])
        self.named(VASE, ident=self.new)
        self.assertEqual(self.new_ads_in(self.follow(self.new)), 3)
        self.assertEqual(self.kind_of(self.new), DISTINCT)


class PictureTest(Steps):
    """The words of the mug ad with another cut of its photo, to test the picture."""

    def setUp(self):
        super().setUp()
        photo = shot("bench")
        photo.save(self.ads / "media/mug.png")
        self.one_ad(pottery.MUG)
        self.mug = f"{MUG}-v2"  # Its picture is another one now.
        new = panel(cut(photo, 0.1, 0.1, 0.9, 0.9), "Sit down", top=True)
        new.save(self.home / "cut.png")
        self.new = self.add(
            self.home / "cut.png", *MUG_WORDS, "--button", "Explore classes",
            "--testing", "picture",
        )

    def test_the_step_is_to_look_and_a_reading_settles_it(self):
        found = self.check(self.new)["decision"]
        said = json.dumps(found, ensure_ascii=False)
        self.assertNotIn("isn’t known for both", said)
        self.assertNotIn("Make only the picture different", said)
        self.assertIn("both", found["next"])
        self.assertRegex(found["next"], "[Rr]ead|[Ll]ook")
        self.apart(self.new, self.mug)
        said = self.check(self.new)
        self.assertIn("picture file differs", said["answer"])
        picture = said["decision"]["checks"][0]
        self.assertEqual(picture["state"], "new")

    def test_a_reader_who_sees_one_look_settles_it_the_other_way(self):
        self.whole(self.new, self.mug, "same", "same")
        self.first(self.new, self.mug, "similar", "similar")
        found = self.check(self.new)["decision"]
        self.assertNotEqual(found["checks"][0]["state"], "new")
        self.assertNotIn("isn’t known for both", json.dumps(found, ensure_ascii=False))


class EditedAd(Steps):
    """The mug has a second version with other words and the same picture."""

    def setUp(self):
        super().setUp()

        def second(rows):
            row = next(row for row in rows if pottery.of(row, pottery.MUG))
            return [*rows, dict(row, Headline="Mugs for a slow morning")]

        self.reload(change=second)
        self.assertEqual(len(self.record(pottery.MUG)["versions"]), 2)

    def test_the_step_names_the_version_that_can_be_read(self):
        said = self.named(f"{MUG}-v2")
        self.assertEqual(said["found_by"]["comes_close"], [f"{MUG}-v2"])
        steps = self.follow(NEW)
        self.assertTrue(steps[0].endswith(f"{MUG}-v2"), steps)
        self.assertEqual(self.kind_of(), DISTINCT)
        self.assertIn("1 of your 12 ads", self.different()["read"])

    def test_the_photo_that_the_kit_found_names_it_too(self):
        for file in (self.ads / "media/mug.png", self.home / "mug.png"):
            shot("bench").save(file)
        self.reload(change=lambda rows: rows)
        cut(shot("bench"), 0.1, 0.1, 0.9, 0.9).save(self.home / "cut.png")
        new = self.add(self.home / "cut.png", GIFT)
        newest = len(self.record(pottery.MUG)["versions"])
        found = self.check(new)["found_by"]["maybe_photo"]
        self.assertEqual(found, [f"{MUG}-v{newest}"])


class TwoSheets(Steps):
    """More pictures than fit on one sheet, looked at one sheet after the other."""

    def setUp(self):
        super().setUp()
        self.plates(14)
        self.form = self.sheets()
        self.count = self.form["pictures"]
        self.assertGreater(self.count, 24)
        row = lambda n, said: [dict(n=n, detail=said)]
        self.one = self.looked(
            self.form, sheets=[1], comes_close=row(2, "On one"), same_photo=row(3, "On one")
        )
        self.two = self.looked(self.sheets(), sheets=[2], comes_close=row(25, "On two"))

    def test_the_second_answer_adds_to_the_first(self):
        said = f"{self.count} of {self.count} pictures"
        self.assertIn("24 of", self.one["different"]["looked"])
        self.assertIn(said, self.two["different"]["looked"])
        found = self.two["found_by"]
        self.assertEqual(found["same_photo"], self.one["found_by"]["same_photo"])
        self.assertEqual(len(found["comes_close"]), 2)

    def test_the_step_names_the_open_sheets(self):
        new = self.add(self.plain("last.png", "#763F2D"), "The last plate")
        self.looked(self.sheets(new), new, sheets=[2])
        self.assertIn("sheets that nobody opened yet: 1", self.answered(new)["test"])
        self.assertEqual(self.sheets(new)["open_sheets"], [1])

    def test_a_second_look_at_one_sheet_replaces_what_was_said_about_it(self):
        row = [dict(n=5, detail="Again")]
        found = self.looked(self.sheets(), sheets=[1], comes_close=row)
        self.assertEqual(found["found_by"]["same_photo"], [])
        self.assertEqual(len(found["found_by"]["comes_close"]), 2)

    def test_a_later_sheet_can_have_nothing_close(self):
        found = self.looked(self.sheets(), sheets=[2], comes_close=[])
        self.assertEqual(len(found["found_by"]["comes_close"]), 1)


class NobodyCanRead(Steps):
    """The closest ad can't be read, and no step can change that."""

    def done(self, *says):
        """It says why once, goes on with other ads, and ends."""
        self.follow(NEW)
        self.apart(NEW, VASE)
        found = self.check()
        self.assertEqual(found["different"]["kind"], DISTINCT)
        told = found["different"]["read"]
        self.assertIn("nobody can read", told)
        for one in says:
            self.assertIn(one, told)
        self.assertNotIn("run_next", found)

    def test_meta_mixes_its_words(self):
        self.named(MUG, VASE)
        with self.mixed("mixed"):
            self.done("Meta swaps the words or pictures")

    def test_another_picture_in_stories(self):
        self.named(MUG, VASE)
        with self.mixed("apart"):
            self.done("show different pictures")

    def mixed(self, kind):
        """The mug ad as an ad whose pictures or words Meta mixes."""
        from src.creative_signal import ad_store

        real = ad_store.unsure
        return patch.object(
            ad_store, "unsure",
            lambda v: kind if v["headline"] == MUG_WORDS[0] else real(v),
        )

    def test_a_no_is_an_answer(self):
        self.named(MUG, VASE)
        self.one_ad(pottery.MUG, Permission="no")
        found = self.check()
        said = json.dumps(found["different"], ensure_ascii=False)
        self.assertNotIn("Say if you may use", said)

    def test_the_same_picture_in_an_ad_that_nobody_can_read_stays_open(self):
        """An ad with this very picture could be a repeat, so nobody calls it new."""
        new = self.add(self.loaded("mug.png"), "A whole new promise for June")
        with self.mixed("mixed"):
            self.named(VASE, ident=new)
            self.apart(new, VASE)
            self.follow(new)
            found = self.state(new)
            self.assertIsNone(found["answer"]["kind"])
            self.assertEqual(found["run_next"], "")
            self.assertIn("Meta swaps", found["answer"]["test"])


class Films(Steps):
    def setUp(self):
        super().setUp()
        films.stand_in(self, ffmpeg=True)

    def test_a_video_that_nobody_can_read_does_not_hide_the_others(self):
        path = films.video(self.home, "glaze", [0, "glaze"], [1500, "shelf"])
        other = self.add(path, "Glaze day")
        (self.workspace / "ads/media").joinpath(
            self.record(4)["versions"][0]["parts"][0]["file"]
        ).unlink()
        form = self.sheets()
        self.assertTrue(form["see_videos"].endswith(f"check-ad {other} --in-order"))
        self.run_kit("check-ad", other, "--in-order")
        self.assertNotIn("see_videos", self.sheets())


class StaysOpen(Steps):
    def test_an_honest_unclear_is_not_asked_for_ever(self):
        self.named(VASE)
        self.whole(NEW, VASE, "different", "different")
        self.first(NEW, VASE, "different", "unclear")
        found = self.check()
        self.assertIsNone(found["different"]["kind"])
        self.assertIn("can stay open", found["different"]["test"])
        self.assertNotIn(f"{VASE} --opening-only", found.get("run_next", ""))


class Counts(Steps):
    def test_the_list_counts_what_was_read(self):
        self.named(VASE)
        for ad in (VASE, BOWL, MUG):
            self.whole(NEW, ad, "different", "different")
        text = self.check()["then"]
        total = next(int(w) for w in text.split("covers ")[1].split() if w.isdigit())
        self.assertGreaterEqual(total, 4)

    def test_the_next_reply_starts_with_the_ads_that_were_named(self):
        for n in range(4):
            cut(shot("bench"), 0.02 * n, 0.03, 0.95, 0.97).save(self.home / f"c{n}.png")
            self.add(self.home / f"c{n}.png", f"Cut number {n} of it")
        new = self.add(self.home / "c0.png", "The newest cut of it")
        self.named(VASE, BOWL, TILES, ident=new)
        self.assertLessEqual({VASE, BOWL, TILES}, {*self.state(new)["references"][:3]})


class OneAnswer(Steps):
    def test_the_card_and_the_list_of_new_ads_agree(self):
        """One reader saw the same photo in both, and another one a new look."""
        other = self.add(self.plain("plate.png", "#8FA98F"), "A plate for two")
        row = [dict(n=self.number(other), detail="The same plate")]
        self.looked(self.sheets(), same_photo=row)
        self.whole(NEW, other, "same", "different")
        said = self.first(NEW, other, "different", "similar")
        self.assertIsNone(self.kind_of())
        (pair,) = self.page_data()["fresh_pairs"]["rows"]
        self.assertEqual(pair["says"], "Insufficient evidence")
        self.assertIsNone(said["reading"]["kind"])
        (row,) = self.page_data()["opening_comparisons"]
        self.assertEqual((row["reading"]["kind"], row["reading"]["clash"]), (None, True))


class GrayPhotos(unittest.TestCase):
    def test_a_copy_with_16_bits_is_the_same_photo(self):
        from test_one_photo import found

        gray = shot("loom").convert("L")
        deep = Image.new("I;16", gray.size)
        deep.frombytes(b"".join(bytes((v, v)) for v in gray.tobytes()))
        self.assertTrue(found(gray, deep))


class OnlyVideos(pottery.Studio):
    def test_without_ffmpeg_no_step_is_refused(self):
        def video(rows):
            return [row for row in rows if pottery.of(row, pottery.WHEEL)]

        for name in ("ads.csv", "results.csv"):
            self.edit(name, video)
        self.load()
        films.stand_in(self, ffmpeg=False)
        path = self.home / "new.png"
        shot("new").save(path)
        words = ("--headline", "Clay", "--text", "none", "--permission", "yes")
        said = self.run_kit("check-ad", path, *words)
        told = json.dumps([said["different"], said["then"], said.get("run_next")])
        self.assertNotIn("look-at-all", told)
        self.assertNotIn("look_at_all", told)


if __name__ == "__main__":
    unittest.main()
