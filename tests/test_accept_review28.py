"""Independent acceptance tests for the review after 1.7.0: the check of a new ad.

Each class is one finding. They do what an assistant does: run the command, fill in the form,
and follow `run_next` until nothing is left. All ads, photos and readings are made up.
"""

import copy
import json
import re
import shlex
import shutil
import unittest
from tempfile import TemporaryDirectory
from unittest.mock import patch

import films
import pottery
import test_one_photo as photos
from draft_case import GIFT, MUG_WORDS
from PIL import Image, ImageChops, ImageDraw
from test_lineup import Sheets
from test_new_ad_answer import OF_GIFT

NEW_LOOK = pottery.EXAMPLE / "new-ads/gift.png"
OTHER, LIKE = "different", "similar"
TILES, MUG, VASE, BOWL = "ad-010", "ad-007", "ad-008", "ad-009"
DISTINCT = "distinct_concept"


def all_different(new, other, opening):
    return OTHER, OTHER


def versions(n, *changes):
    """Ad n was edited on these days. Each change is a date and what is new."""

    def every(rows):
        for row in rows:
            yield row
            if pottery.of(row, n):
                for date, new in changes:
                    yield row | new | {"Version start date": date}

    return lambda rows: [*every(rows)]


def with_column(name, n, value):
    """A column that only ad n fills in."""
    return lambda rows: [r | {name: value if pottery.of(r, n) else ""} for r in rows]


class Check(Sheets):
    """Twelve ads that ran, and no new one yet."""

    made = None

    def setUp(self):
        super().setUp()
        self.run_kit("check-ad", "--remove", "new-001")

    def once(self, make):
        """Make these ads for the first test of a class, and copy them for the others."""
        if not self.made:
            make()
            type(self).made = keep = TemporaryDirectory()
            self.addClassCleanup(keep.cleanup)
            shutil.copytree(self.home, keep.name, dirs_exist_ok=True)
        else:
            shutil.rmtree(self.workspace)
            shutil.copytree(self.made.name, self.home, dirs_exist_ok=True)

    def media(self, *names):
        return [self.loaded(f"{name}.png") for name in names]

    def save(self, name, image):
        path = self.home / f"{name}.png"
        image.save(path)
        return path

    def new(self, *files, headline=GIFT, text="none", label=True, more=()):
        """A new ad with its labels, so that the answer is there."""
        words = ("--headline", headline, "--text", text, "--permission", "yes", *more)
        said = self.run_kit("check-ad", *(files or [NEW_LOOK]), *words)
        self.ident = said["ad"]
        if label:
            labels = copy.deepcopy(OF_GIFT) | dict(code=said["to_label"][0]["code"])
            parts = self.kept(self.ident)["parts"]
            video = any(part["media"] == "video" for part in parts)
            times = dict(start_ms=0, end_ms=1000) if video else {}
            labels["segments"] = [
                dict(part=n, tags={}, **times) for n in range(1, len(parts) + 1)
            ]
            for row in labels["evidence"] if video else ():
                if row["source"] in ("pixels", "ocr"):
                    row.update(times)
            path = self._save("labels.json", {self.ident: labels})
            said = self.check(self.ident, "--labels", path, "--assistant", "example")
        return said

    def numbers(self, form):
        """The number of each loaded picture, found by what the sheets show."""
        cells, found = self.cells(form), {}
        for path in (self.ads / "media").glob("*.png"):
            with Image.open(path) as image:
                one = image.convert("RGB")
            one.thumbnail((288, 288))
            for n, cell in cells.items():
                # Each picture is in the middle of its cell, above the number.
                x, y = (cell.width - one.width) // 2, (300 - one.height) // 2
                shown = cell.crop((x, y, x + one.width, y + one.height))
                if max(top for _, top in ImageChops.difference(shown, one).getextrema()) < 9:
                    found[path.stem] = n
        return found

    def look(self, *close, photo=(), sheets=None, named=True):
        """Say what the sheets show. A name is the file of a loaded picture."""
        form = self.sheets(self.ident)
        at = self.numbers(form)
        rows = lambda names: [
            dict(n=at.get(name, name), detail=f"Like {name} here") for name in names
        ]
        more = dict(comes_close=rows(close)) if named else {}
        opened = sheets or [sheet["sheet"] for sheet in form["sheets"]]
        return self.looked(
            form, self.ident, same_photo=rows(photo), sheets=opened, **more
        )

    def read(self, other, promise=OTHER, look=OTHER, first=(OTHER, OTHER)):
        """Read both whole ads, and then only the openings: the look, then the promise."""
        said = self.whole(self.ident, other, promise, look)
        return self.first(self.ident, other, *first) if first else said

    def now(self):
        return self.check(self.ident)

    def follow(self, close=("tiles",), say=all_different, limit=12):
        """Do each `run_next` until there is none. It has to end."""
        self.steps, said = [], self.now()
        while command := said.get("run_next"):
            words = shlex.split(command)
            words = words[words.index("--workspace") + 2 :]
            self.steps.append(" ".join(words))
            if len(self.steps) > limit:
                self.fail("It never ends:\n" + "\n".join(self.steps))
            if "--look-at-all" in words:
                self.look(*close)
            elif "--opening-only" in words:
                self.first(words[1], words[2], *say(words[1], words[2], True))
            else:
                self.assertEqual(words[0], "compare-ads", command)
                self.whole(words[1], words[2], *say(words[1], words[2], False))
            said = self.now()
        self.assertEqual(len(self.steps), len({*self.steps}), self.steps)
        return said

    def were_read(self, *ads):
        for ad in ads:
            self.assertTrue(any(f" {ad}" in step for step in self.steps), (ad, self.steps))

    def open(self, said, *words):
        """No answer about all ads yet, and the next step names this."""
        self.assertIsNone(said["different"]["kind"])
        for word in words:
            self.assertIn(word, said["different"]["test"])


class SharedPicture(Check):
    """Finding 1. The very same picture is a reason to read the ad."""

    def both_ways(self, files, *ads):
        self.new(*files)
        self.look("tiles")
        self.read(TILES)
        said = self.now()
        self.open(said, ads[0])
        self.assertTrue(said["run_next"].endswith(f"compare-ads {self.ident} {ads[0]}"))
        said = self.follow()
        self.were_read(*ads)
        self.assertEqual(said["different"]["kind"], DISTINCT)

    def test_a_later_card_of_a_carousel_that_ran(self):
        self.both_ways(self.media("hour-2"), "ad-003")

    def test_the_same_cards_in_another_order(self):
        self.both_ways(self.media("hour-3", "hour-1", "hour-2"), "ad-003")

    def test_a_single_ad_as_a_later_card(self):
        self.both_ways([NEW_LOOK, *self.media("mug")], MUG)

    def test_cards_of_two_ads_need_two_readings(self):
        self.both_ways([NEW_LOOK, *self.media("bowl", "vase")], VASE, BOWL)

    def test_a_card_of_an_earlier_version(self):
        change = {"Headline": "The vase class.", "Files": "tiles.png"}
        self.reload(change=versions(8, ("2026-10-20", change)))
        self.new(NEW_LOOK, *self.media("vase"))
        self.look("seat")
        self.read("ad-005")
        self.open(self.now(), VASE)
        self.assertEqual(self.follow()["different"]["kind"], DISTINCT)

    def test_the_sheets_say_which_ads_they_leave_out(self):
        self.new(NEW_LOOK, *self.media("mug"))
        self.assertEqual(self.sheets(self.ident)["same_file"]["ads"], [MUG])

    def test_another_new_ad_with_one_of_its_cards(self):
        first = self.new(self.plain("one.png", "#8FA98F"), label=False)["ad"]
        self.new(NEW_LOOK, self.home / "one.png")
        self.look("tiles")
        self.read(TILES)
        self.open(self.now(), first)

    def test_an_ad_that_nobody_can_read_keeps_it_open_and_ends(self):
        """Nobody can rule out that it's the same ad, and no reading can settle it."""
        self.reload(change=with_column("Format", 7, "mixed"))
        for files in (self.media("mug"), [NEW_LOOK, *self.media("mug")]):
            with self.subTest(len(files)):
                self.new(*files)
                said = self.follow()
                self.open(said, MUG, "stays open")
                self.assertNotIn(MUG, " ".join(self.steps))

    def test_a_picture_that_nobody_may_use_keeps_it_open_and_ends(self):
        self.one_ad(8, Permission="no")
        self.new(NEW_LOOK, *self.media("vase"))
        said = self.follow()
        self.open(said, VASE, "nobody may use")
        self.assertNotIn(VASE, " ".join(self.steps))


class NobodySaidWhatComesClose(Check):
    """Finding 3. “Distinct concept” is about all ads, so it needs one that ran."""

    def other_draft(self):
        said = self.new(*self.media("vase"), headline="Something else", label=False)
        return said["ad"]

    def test_a_new_ad_alone_is_not_enough(self):
        other = self.other_draft()
        self.new()
        self.look(named=False)
        self.read(other)
        said = self.now()
        self.open(said, "loaded ads")
        self.assertRegex(said["different"]["read"], "^0 of your 12 ads")
        self.assertIn("comes_close", said["then"])

    def test_without_the_sheets_a_new_ad_alone_is_not_enough_either(self):
        other = self.other_draft()
        self.new()
        self.read(other)
        self.open(self.now(), "loaded ads")

    def test_it_asks_until_somebody_names_one(self):
        self.new()
        said = self.look(named=False)
        self.assertIn("one to three of them under comes_close", said["then"])
        said = self.look("bowl")
        self.assertNotIn("Nobody said which ads come closest", said["then"])
        self.assertEqual(said["found_by"]["comes_close"], [BOWL])

    def test_one_reading_of_any_ad_does_not_stand_in_for_the_closest(self):
        """many-ads.md: somebody “has to say which ones come closest” for this answer."""
        self.new()
        self.look(named=False)
        self.read("ad-004")
        self.assertIsNone(self.now()["different"]["kind"])

    def test_it_ends_after_that(self):
        self.new()
        self.look(named=False)
        said = self.follow(close=("bowl",))
        self.were_read(BOWL)
        self.assertEqual(said["different"]["kind"], DISTINCT)
        self.assertNotIn("comes_close", said["then"])


def design(name, words=""):
    """A product of its own on a busy wall that all ads of this brand have."""
    image = photos.shot("busy wall").copy()
    image.paste(photos.shot(name, (520, 620)), (172, 330))
    ImageDraw.Draw(image).text((60, 60), words or name, fill="#fff", font_size=60)
    return image


class OneDesign(Check):
    """Finding 5. A background that many ads share is no reason to read them all."""

    def designs(self, count):
        def more(rows):
            for n in range(count):
                design(f"thing {n}").save(self.ads / f"media/design-{n}.png")
                yield rows[-1] | {
                    "Ad ID": f"99000000000{100 + n}",
                    "Ad name": f"Design {n}",
                    "Headline": f"Number {n} is here.",
                    "Post text": "A zebra bowl." if n == 5 else f"About item{n}.",
                    "Files": f"design-{n}.png",
                    "Card headlines": "",
                }

        self.reload(change=lambda rows: [*rows, *more(rows)])

    def test_three_readings_are_enough_and_it_says_why(self):
        self.once(lambda: self.designs(8))
        said = self.new(self.save("new", design("brand new", "fresh")))
        likely = said["found_by"]["maybe_photo"]
        self.assertGreater(len(likely), 3)
        asked = []

        def say(new, other, opening):
            if other in likely and not opening:
                asked.append(self.now()["different"]["test"])
            return OTHER, OTHER

        said = self.follow(say=say, limit=16)
        self.assertEqual(said["different"]["kind"], DISTINCT)
        self.assertEqual(len(asked), 3)
        for text in asked:
            # It names the other reason too, and doesn't claim one photo.
            self.assertRegex(text, r"background.*one design.*3 of them are enough")

    def test_the_ad_with_the_closest_words_is_one_of_the_three(self):
        self.once(lambda: self.designs(8))
        new = self.save("new", design("brand new", "fresh"))
        self.new(new, text="One zebra for two.")
        found = self.now()["found_by"]
        self.assertIn("ad-018", found["maybe_photo"])
        self.follow(limit=16)
        self.were_read("ad-018")

    def test_three_ads_or_fewer_are_all_read(self):
        self.designs(3)
        self.new(self.save("new", design("brand new", "fresh")))
        found = self.now()["found_by"]
        likely = {*found["maybe_photo"], *found["looks_alike"]}
        self.assertTrue(likely)
        self.follow()
        self.were_read(*likely)


class PictureTest(pottery.Studio):
    """Finding 6. Somebody changes only the picture, in the same busy design."""

    follow, read, now, check = Check.follow, Check.read, Check.now, Check.check
    whole, first, _save, _seen = Check.whole, Check.first, Check._save, Check._seen
    add, save = Check.add, Check.save

    def setUp(self):
        super().setUp()
        films.stand_in(self)
        self.old = design("mug thing")
        self.old.save(self.ads / "media/mug.png")
        self.load()
        quiet = patch("src.creative_signal.ad_import.refresh", lambda *_, **__: None)
        quiet.start()
        self.addCleanup(quiet.stop)

    def test_a_reading_settles_it(self):
        cases = {
            "another product": (design("other thing"), OTHER, (OTHER, LIKE)),
            "a new cut": (photos.cut(self.old, 0.08, 0.08, 0.92, 0.92), "same", (LIKE, LIKE)),
        }
        for name, (image, look, first) in cases.items():
            with self.subTest(name):
                words = ("--button", "Explore classes", "--testing", "picture")
                self.ident = self.add(self.save("new", image), *MUG_WORDS, *words)
                said = self.now()
                self.assertEqual(said["found_by"]["maybe_photo"], [MUG])
                # They did just that, so nobody tells them to do it.
                self.assertNotIn("Make only the picture different", json.dumps(said))
                self.assertIn("both", said["decision"]["next"])
                self.read(MUG, "same", look, first)
                said = self.now()
                self.assertNotEqual(said["answer"], "One step left")
                self.assertNotIn("isn’t known", json.dumps(said, ensure_ascii=False))
                kind = "visual_refresh" if look == OTHER else "close_variation"
                self.assertEqual(said["different"]["kind"], kind)
                self.run_kit("check-ad", "--remove", self.ident)


class Edited(Check):
    """Finding 7. An edited ad is read once, in the version that has this picture."""

    CHANGES = [
        (f"2026-10-{day}", {"Headline": f"The mug class {day}."}) for day in (10, 20)
    ]

    def one_picture(self, count):
        self.reload(change=versions(7, *self.CHANGES[: count - 1]))
        self.new()
        self.look("mug")
        said = self.follow()
        self.were_read(f"{MUG}-v{count}")
        self.assertEqual(len(self.steps), 2)
        self.assertRegex(said["different"]["read"], "^1 of your 12 ads")
        self.assertEqual(said["different"]["kind"], DISTINCT)

    def test_two_versions_with_one_picture(self):
        self.one_picture(2)

    def test_three_versions_with_one_picture(self):
        self.one_picture(3)

    def test_the_photo_search_finds_an_edited_ad(self):
        photo = photos.shot("bench")
        photo.save(self.ads / "media/bench.png")
        new = {"Headline": "The vase class.", "Files": "bench.png"}
        newer = {"Headline": "The tall vase class.", "Files": "bench.png"}
        self.reload(change=versions(8, ("2026-10-16", new), ("2026-10-24", newer)))
        cut = photos.panel(photos.cut(photo, 0.1, 0.1, 0.9, 0.9), "Sit", top=True)
        self.new(self.save("cut", cut))
        said = self.follow()
        self.were_read(f"{VASE}-v3")
        self.assertEqual(said["different"]["kind"], DISTINCT)

    def test_a_picture_that_only_the_first_version_has(self):
        self.new()
        self.look("door")
        said = self.follow()
        self.assertEqual(len(self.steps), 2)
        self.assertRegex(said["different"]["read"], "^1 of your 12 ads")

    def test_an_edit_after_the_reading_asks_once_more(self):
        self.new()
        self.look("mug")
        self.read(MUG)
        self.assertEqual(self.now()["different"]["kind"], DISTINCT)
        self.reload(change=versions(7, ("2026-10-20", {"Headline": "Mugs for two."})))
        said = self.now()
        self.assertIsNone(said["different"]["kind"])
        said = self.follow()
        self.were_read(f"{MUG}-v2")
        self.assertEqual(said["different"]["kind"], DISTINCT)


class SeveralSheets(Check):
    """Finding 8. Three sheets, one answer after the other."""

    def setUp(self):
        super().setUp()
        self.once(lambda: self.plates(34))
        self.new()

    def first_of(self, n):
        return self.sheets(self.ident)["sheets"][n - 1]["numbers"][0]

    def test_any_order_adds_up_and_names_what_is_open(self):
        left, kept = [1, 2, 3], set()
        for n, count in ((3, 1), (1, 25), (2, 49)):
            self.assertEqual(self.sheets(self.ident)["open_sheets"], left)
            at = self.first_of(n)
            said = self.look(at, photo=(at,), sheets=[n])
            left.remove(n)
            self.assertIn(f"{count} of 49 pictures", said["different"]["looked"])
            found = {*said["found_by"]["comes_close"], *said["found_by"]["same_photo"]}
            self.assertLess(kept, found)
            kept = found
        self.assertEqual(self.sheets(self.ident)["open_sheets"], [])

    def test_a_second_answer_for_a_sheet_replaces_only_that_sheet(self):
        self.look(1, photo=(2,), sheets=[1])
        before = self.look(25, photo=(26,), sheets=[2])["found_by"]["same_photo"]
        after = self.look(25, sheets=[2])["found_by"]["same_photo"]
        self.assertEqual(len(before), 2)
        self.assertEqual(len(after), 1)
        self.assertLess({*after}, {*before})

    def test_one_sheet_at_a_time_comes_to_an_end(self):
        self.look(2, sheets=[1])
        named = []
        for _ in range(16):
            said = self.now()
            if "--look-at-all" in (said.get("run_next") or ""):
                open_ = self.sheets(self.ident)["open_sheets"]
                named.append(said["different"]["test"])
                self.assertIn(", ".join(map(str, open_)), named[-1])
                self.look(self.first_of(open_[0]), sheets=open_[:1])
            elif command := said.get("run_next"):
                words = command.split()
                if words[-1] == "--opening-only":
                    self.first(*words[-3:-1], OTHER, OTHER)
                else:
                    self.whole(*words[-2:], OTHER, OTHER)
            else:
                break
        self.assertEqual(len(named), 2)
        self.assertEqual(said["different"]["kind"], DISTINCT)

    def test_a_new_picture_between_two_answers_keeps_the_first_one(self):
        close = self.look(3, sheets=[1])["found_by"]["comes_close"]
        self.add(self.plain("more.png", "#8FA98F"), "One more plate")
        self.assertIn("24 of 50", self.now()["different"]["looked"])
        said = self.look(30, sheets=[2])
        self.assertIn(close[0], said["found_by"]["comes_close"])
        self.assertEqual(self.sheets(self.ident)["open_sheets"], [3])


class NobodyCanReadIt(Check):
    """Finding 9. Such an ad is named once, and the next one is read."""

    def test_an_ad_that_meta_mixes(self):
        self.reload(change=with_column("Format", 7, "mixed"))
        self.new()
        self.look("mug", "tiles")
        said = self.follow()
        self.were_read(TILES)
        self.assertNotIn(MUG, " ".join(self.steps))
        self.assertEqual(said["different"]["kind"], DISTINCT)
        self.assertRegex(said["different"]["read"], "“Mug” comes close too, but nobody can")

    def test_another_picture_in_stories_has_its_own_reason(self):
        self.reload(change=with_column("Other placements", 8, "bowl.png"))
        self.new()
        self.look("vase", "tiles")
        said = self.follow()
        told = said["different"]["read"]
        self.assertRegex(told, "“Vase”.*nobody can read it.*stories")
        self.assertNotRegex(told, "mix|swaps")
        self.assertEqual(said["different"]["kind"], DISTINCT)

    def test_a_no_is_an_answer_and_nobody_asks_again(self):
        self.new()
        self.look("tiles", "seat")
        self.one_ad(10, Permission="no")
        said = self.follow(close=("seat",))
        self.assertNotIn(TILES, " ".join(self.steps))
        self.assertEqual(said["different"]["kind"], DISTINCT)
        self.assertNotIn("Say if you may use", json.dumps(said["different"]))

    def test_it_never_says_that_nothing_is_close(self):
        """Somebody named an ad as the closest. It only can't be read."""
        self.reload(change=with_column("Format", 7, "mixed"))
        self.new()
        self.look("mug")
        asked = []

        def say(new, other, opening):
            asked.append(self.now()["different"]["test"])
            return OTHER, OTHER

        self.follow(close=("mug",), say=say)
        self.assertNotIn("Nothing looks close", " ".join(asked))


class VideosThatStop(Check):
    """Finding 11. The command for stills goes on past a video that can't be read."""

    def test_a_mixed_one_and_a_missing_file_do_not_stop_the_others(self):
        films.stand_in(self, ffmpeg=True)
        names = {5: "a", 6: "b", 7: "c"}
        for name in names.values():
            films.video(self.ads / "media", name, [0, name])

        def every(rows):
            for row in rows:
                row["Format"] = "mixed" if pottery.of(row, 4) or pottery.of(row, 5) else ""
                for n, name in names.items():
                    if pottery.of(row, n):
                        row["Files"] = f"{name}.mp4"

        self.reload(change=every)
        part = self.record(6)["versions"][-1]["parts"][0]
        (self.workspace / "ads/media" / part["file"]).unlink()
        self.new()
        form, ran = self.sheets(self.ident), []
        while command := form.get("see_videos"):
            self.assertNotIn(command, ran)
            ran.append(command)
            words = shlex.split(command)
            self.run_kit(*words[words.index("check-ad") :])
            form = self.sheets(self.ident)
        self.assertEqual(len(ran), 1)
        left = {row["ad"] for row in form["not_on_a_sheet"]}
        self.assertNotIn("ad-007-v2", left)
        self.assertIn("ad-006-v2", left)


class HonestlyUnclear(Check):
    """Finding 12. “I can't tell” is kept, and nobody asks for the same reading again."""

    def test_an_unclear_promise_can_stay_open(self):
        self.new()
        self.look("vase")
        say = lambda *_: (OTHER, "unclear") if _[2] else (OTHER, OTHER)
        said = self.follow(close=("vase",), say=say)
        self.assertEqual(len(self.steps), 2)
        self.open(said, "can stay open")
        self.assertIn("fresh reader", said["different"]["test"])

    def test_everything_unclear_ends_too(self):
        self.new(NEW_LOOK, *self.media("vase"))
        said = self.follow(say=lambda *_: ("unclear", "unclear"))
        self.assertIsNone(said["different"]["kind"])

    def test_an_unclear_ad_does_not_hide_a_clear_match(self):
        self.new()
        self.look("vase", "bowl")
        self.read(VASE, first=("unclear", "unclear"))
        self.read(BOWL, "same", "same", (LIKE, LIKE))
        self.assertEqual(self.now()["different"]["kind"], "close_variation")


class Counts(Check):
    """Finding 13. The numbers of one reply agree with each other."""

    COVERS = r"covers (\d+) of the 12 loaded ads"

    def test_the_named_ads_come_first_also_if_photos_were_found(self):
        photo = photos.shot("bench")
        for name in ("apron", "seat", "shelf"):
            cut = photos.cut(photo, 0.05, 0.05, 0.95, 0.95)
            photos.panel(cut, name).save(self.ads / f"media/{name}.png")
        self.reload(change=lambda rows: rows)
        self.new(self.save("new", photos.panel(photo, "new", top=True)))
        said = self.look("tiles", "bowl", "vase")
        self.assertEqual(len(said["found_by"]["maybe_photo"]), 3)
        named = [command.split()[-1] for command in said["direct_review"]]
        self.assertEqual(named, [TILES, BOWL, VASE])

    def test_read_and_covered_fit_together(self):
        self.new()
        self.look("tiles", "bowl", "vase")
        for count, ad in enumerate((TILES, BOWL, VASE, "ad-005", "ad-002"), 1):
            self.read(ad)
            said = self.now()
            read = int(said["different"]["read"].split()[0])
            self.assertEqual(read, count)
            if covers := re.search(self.COVERS, said["then"]):
                self.assertGreaterEqual(int(covers[1]), read)
                self.assertEqual(int(covers[1]), read + len(said["direct_review"]))


class TwoReaders(Check):
    """Finding 15. Every place gives the same answer about one pair."""

    OPEN = "Insufficient evidence"

    def setUp(self):
        super().setUp()
        self.new()
        self.look("tiles", photo=("vase",))

    def clash(self):
        return self.read(VASE, "same", OTHER, (OTHER, LIKE))

    def test_the_card_and_the_reading_stay_open(self):
        said = self.clash()
        self.assertEqual(said["reading"]["title"], self.OPEN)
        self.assertEqual(self.card(self.ident)["different"]["title"], self.OPEN)
        self.open(self.now(), "second reader")

    def test_the_reply_does_not_contradict_itself(self):
        """`answer` is the sentence that the assistant passes on."""
        said = self.clash()
        self.assertFalse(said["answer"].startswith("Visual refresh"), said["answer"])
        said = self.whole(self.ident, VASE, "same", OTHER)
        self.assertFalse(said["answer"].startswith("Visual refresh"), said["answer"])

    def test_the_page_shows_the_pair_as_the_card_does(self):
        self.clash()
        (pair,) = self.card(self.ident)["opening_comparisons"]
        self.assertEqual(pair["reading"]["title"], self.OPEN)

    def test_two_readers_or_a_corrected_sheet_settle_it(self):
        self.clash()
        self.look("tiles")
        self.assertEqual(self.now()["different"]["kind"], "visual_refresh")
        self.look("tiles", photo=("vase",))
        self.assertIsNone(self.now()["different"]["kind"])
        self.first(self.ident, VASE, OTHER, LIKE, OTHER, LIKE)
        self.assertEqual(self.now()["different"]["kind"], "visual_refresh")


class GrayAndNoPictures(Check):
    """Finding 16."""

    def test_a_16_bit_gray_copy_is_found(self):
        photo = photos.shot("bench")
        photo.save(self.ads / "media/mug.png")
        self.reload(change=lambda rows: rows)
        ad = f"{MUG}-v{len(self.record(7)['versions'])}".removesuffix("-v1")
        for name, image in {
            "whole": photo,
            "cut": photos.cut(photo, 0.1, 0.1, 0.9, 0.9),
        }.items():
            with self.subTest(name):
                gray = image.convert("L").convert("I").point(lambda v: v * 257)
                path = self.save(name, gray.convert("I;16"))
                with Image.open(path) as saved:
                    self.assertTrue(saved.mode.startswith("I"))
                said = self.new(path, label=False)
                found = said["found_by"]
                self.assertIn(ad, [*found["maybe_photo"], *found["looks_alike"]])


class OnlyVideos(pottery.Studio):
    """Finding 16, second part. There is nothing to look at, so nobody is sent there."""

    def test_no_step_leads_to_a_command_that_is_refused(self):
        films.stand_in(self, ffmpeg=False)
        rows = self.rows("ads.csv")[2:4]
        for n, row in enumerate(rows):
            films.video(self.ads / "media", f"film-{n}", [0, f"film-{n}"])
            row.update({"Files": f"film-{n}.mp4", "Card headlines": ""})
        ids = {row["Ad ID"] for row in rows}
        self.write("ads.csv", rows)
        self.edit("results.csv", lambda every: [r for r in every if r["Ad ID"] in ids])
        self.load()
        words = ("--headline", GIFT, "--text", "none", "--permission", "yes")
        said = self.run_kit("check-ad", NEW_LOOK, *words)
        self.assertNotIn("look-at-all", json.dumps(said))
        self.assertNotIn("look_at_all", json.dumps(said))
        self.assertIn("compare-ads new-001", said["run_next"])


class OtherKinds(Check):
    """A new video and a new carousel come to an end as well."""

    def test_a_silent_new_video_gets_an_answer(self):
        films.stand_in(self, ffmpeg=True)
        self.new(films.video(self.home, "quiet", [0, "quiet"], [1500, "shelf"], sound=False))
        self.assertEqual(self.follow()["different"]["kind"], DISTINCT)

    def test_a_new_video_with_sound_waits_for_somebody_who_hears_it(self):
        films.stand_in(self, ffmpeg=True)
        self.new(films.video(self.home, "loud", [0, "loud"], [1500, "shelf"]))
        self.open(self.follow(), "spoken words")

    def test_the_closest_ad_is_a_video(self):
        films.stand_in(self, ffmpeg=True)
        self.run_kit("check-ad", "ad-004", "--in-order")
        self.new()
        form = self.sheets(self.ident)
        (n,) = {*range(1, form["pictures"] + 1)} - {*self.numbers(form).values()}
        self.assertEqual(self.look(n)["found_by"]["comes_close"], ["ad-004"])
        self.assertEqual(self.follow()["different"]["kind"], DISTINCT)

    def test_an_ordinary_new_ad_needs_no_more_than_it_did(self):
        self.new()
        said = self.follow()
        self.assertEqual(said["different"]["kind"], DISTINCT)
        self.assertEqual(len(self.steps), 3, self.steps)


if __name__ == "__main__":
    unittest.main()
