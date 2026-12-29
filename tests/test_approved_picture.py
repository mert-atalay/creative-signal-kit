"""A brief shows the picture a person approved, and no other one. All fictional."""

import hashlib
import json

import ads_folder as made
from pottery import MUG, SHELF, of
from src.creative_signal.ad_import import small
from test_brief_sheet import Chosen

DOOR = 1


class Approved(Chosen):
    """A chosen brief, and pictures that can change after somebody approved them."""

    def saved(self):
        path = self.workspace / "ads/briefs.json"
        return json.loads(path.read_text("utf8"))["briefs"][0]["approved"][-1]

    def part(self, n, version=-1):
        """The first picture of an ad, as it is saved now."""
        return self.record(n)["versions"][version]["parts"][0]

    def copy(self, part):
        """What the brief shows of a picture, short enough to read."""
        return self.short(small(self.workspace)(part))

    def short(self, picture):
        return hashlib.sha256(picture.encode()).hexdigest()[:12]

    def shown(self):
        """The approved pictures on the page of the person. No file has them."""
        found = self.private()
        self.left = " ".join(found["left"])
        return [self.short(row["pic"]) for row in found["pictures"]]

    def nothing_for(self, ad):
        self.assertEqual(self.shown(), [])
        self.assertIn(ad, self.left)

    def change(self, n, on="2026-11-05", **cells):
        """Another export, in which the ad is different."""

        def other(rows):
            last = [row for row in rows if of(row, n)][-1]
            if last["Version start date"]:  # Its history is in the file, so add to it.
                last = dict(last) | {"Version start date": on}
                rows.append(last)
            last.update(cells)

        self.edit("ads.csv", other)
        self.load(on)

    def replace(self, n=MUG, file="vase.png", on="2026-11-05"):
        self.change(n, on, Files=file, Headline="Other words, other picture")

    def correct(self, n, version, **cells):
        """What a person changes in to-fix.csv."""
        head = ["Ad", "Version", *cells]
        row = [f"ad-{n:03d}", version, *cells.values()]
        made.table(self.ads / "to-fix.csv", head, [row])
        self.load("2026-11-06")


class Bound(Approved):
    def test_the_approval_keeps_exactly_what_the_person_saw(self):
        self.approve(pictures=["ad-007"])
        (kept,) = self.saved()["pictures"]
        self.assertIsInstance(kept, dict)
        self.assertEqual(set(kept), {"ad", "version", "part", "sha256"})
        self.assertEqual((kept["ad"], kept["version"]), ("ad-007", 1))
        self.assertIs(type(kept["part"]), int)
        self.assertEqual(kept["sha256"], self.part(MUG)["sha256"])

    def test_of_an_ad_with_two_versions_the_newest_one_counts(self):
        self.approve(pictures=["ad-001"])
        (kept,) = self.saved()["pictures"]
        self.assertIsInstance(kept, dict)
        self.assertEqual(kept["version"], self.record(DOOR)["versions"][-1]["n"])
        self.assertEqual(kept["sha256"], self.part(DOOR)["sha256"])
        self.assertNotEqual(kept["sha256"], self.part(DOOR, 0)["sha256"])

    def test_what_was_approved_before_is_not_bound_again(self):
        """Another approval for the same brief says nothing new about the picture."""
        self.approve(pictures=["ad-007"])
        mug = self.copy(self.part(MUG))
        self.replace()
        self.approve(headline="Give them an afternoon with clay")
        self.assertEqual(self.shown(), [mug])


class Replaced(Approved):
    def test_another_picture_in_the_ad_does_not_get_into_the_brief(self):
        self.approve(pictures=["ad-007"])
        mug = self.copy(self.part(MUG))
        self.assertEqual(self.shown(), [mug])
        self.replace()
        self.assertEqual(len(self.record(MUG)["versions"]), 2)
        vase = self.copy(self.part(MUG))
        self.assertNotEqual(vase, mug)
        self.assertEqual(self.shown(), [mug])

    def test_the_third_picture_changes_nothing_either(self):
        self.approve(pictures=["ad-001"])
        door = self.copy(self.part(DOOR))
        self.replace(DOOR)
        self.replace(DOOR, "bowl.png", "2026-11-07")
        self.assertEqual(self.shown(), [door])

    def test_several_pictures_keep_their_place(self):
        self.approve(pictures=["ad-007", "ad-001", "ad-011"])
        approved = [self.copy(self.part(n)) for n in (MUG, DOOR, SHELF)]
        self.assertEqual(self.shown(), approved)
        self.replace(MUG)
        self.replace(DOOR, "bowl.png", "2026-11-06")
        self.assertEqual(self.shown(), approved)

    def test_a_person_can_approve_the_new_picture(self):
        self.approve(pictures=["ad-007"])
        self.replace()
        self.approve(pictures=["ad-007"])
        self.assertEqual(self.shown(), [self.copy(self.part(MUG))])

    def test_other_words_in_the_ad_leave_the_picture_alone(self):
        self.approve(pictures=["ad-007"])
        mug = self.copy(self.part(MUG))
        self.change(MUG, Headline="Other words, same mug")
        self.assertEqual(len(self.record(MUG)["versions"]), 2)
        self.assertEqual(self.shown(), [mug])


class Gone(Approved):
    """Without the approved picture there is none, and never another one instead."""

    def test_a_permission_that_ended_for_the_approved_version(self):
        self.approve(pictures=["ad-007"])
        self.replace()
        self.correct(MUG, 1, Permission="no")
        first, second = self.record(MUG)["versions"]
        self.assertNotEqual(first["permission"], "documented")
        self.assertEqual(second["permission"], "documented")
        self.nothing_for("ad-007")

    def test_a_permission_that_ended_before_any_other_version(self):
        self.approve(pictures=["ad-007"])
        self.change(MUG, Permission="no")
        self.assertEqual(len(self.record(MUG)["versions"]), 1)
        self.nothing_for("ad-007")

    def test_a_version_that_got_another_picture_in_place(self):
        """A correction keeps the number of the version, but it isn’t what they saw."""
        self.approve(pictures=["ad-007"])
        before = self.part(MUG)["sha256"]
        self.correct(MUG, 1, Files="vase.png")
        self.assertEqual(len(self.record(MUG)["versions"]), 1)
        self.assertNotEqual(self.part(MUG)["sha256"], before)
        self.nothing_for("ad-007")

    def test_a_version_that_is_not_there_any_more(self):
        self.approve(pictures=["ad-007"])
        self.replace()
        path = self.workspace / "ads/records/ad-007.json"
        record = json.loads(path.read_text("utf8"))
        del record["versions"][0]
        path.write_text(json.dumps(record), encoding="utf8")
        self.run_kit("next-briefs", "--choose", "brief-001")
        self.nothing_for("ad-007")

    def test_a_file_that_is_not_there_any_more(self):
        self.approve(pictures=["ad-007"])
        part = self.part(MUG)
        self.replace()
        (self.workspace / "ads/media" / part["file"]).unlink()
        for thumb in (self.workspace / "ads/small").glob(f"{part['sha256']}*.jpg"):
            thumb.unlink()
        self.run_kit("next-briefs", "--choose", "brief-001")  # Builds the page again.
        self.nothing_for("ad-007")

    def test_the_other_approved_picture_still_goes_out(self):
        self.approve(pictures=["ad-007", "ad-001"])
        door = self.copy(self.part(DOOR))
        self.replace()
        self.correct(MUG, 1, Permission="no")
        self.assertEqual(self.shown(), [door])
        self.assertIn("ad-007", self.left)
        self.assertNotIn("ad-001", self.left)


class SamePicture(Approved):
    """Two ads can use one file. A no to it counts, whichever ad it was said for."""

    def setUp(self):
        super().setUp()
        self.approve(pictures=["ad-007"])
        self.mug = self.part(MUG)["sha256"]

    def files(self, n, version=-1):
        return [part["sha256"] for part in self.record(n)["versions"][version]["parts"]]

    def test_a_no_for_another_ad_with_this_picture(self):
        self.change(SHELF, Files="mug.png", Headline="Other words", Permission="no")
        self.assertEqual(self.files(SHELF), [self.mug])
        self.assertEqual(self.record(MUG)["versions"][0]["permission"], "documented")
        self.nothing_for("ad-007")

    def test_a_no_for_an_earlier_version_of_another_ad(self):
        self.replace(SHELF, "mug.png")
        self.replace(SHELF, "vase.png", "2026-11-06")
        number = self.record(SHELF)["versions"][-2]["n"]
        self.correct(SHELF, number, Permission="no")
        said = [v["permission"] for v in self.record(SHELF)["versions"][-2:]]
        self.assertEqual(said, ["restricted", "documented"])
        self.assertEqual(self.files(SHELF, -2), [self.mug])
        self.nothing_for("ad-007")

    def test_a_no_for_a_card_of_another_ad(self):
        cards = "shelf.png | mug.png"
        self.change(SHELF, Files=cards, Headline="Other words", Permission="no")
        self.assertEqual(self.files(SHELF)[1:], [self.mug])
        self.nothing_for("ad-007")

    def test_a_no_for_another_picture_changes_nothing(self):
        """Control: only the same file counts."""
        self.change(SHELF, Permission="no")
        self.assertEqual(self.record(SHELF)["versions"][-1]["permission"], "restricted")
        self.assertNotIn(self.mug, self.files(SHELF))
        self.assertEqual(self.shown(), [self.copy(self.part(MUG))])

    def test_the_same_picture_with_a_yes_for_both_goes_out(self):
        """Control: two ads with one file are fine."""
        self.replace(SHELF, "mug.png")
        self.assertEqual(self.files(SHELF), [self.mug])
        self.assertEqual(self.shown(), [self.copy(self.part(MUG))])


class FromBefore(Approved):
    """An earlier version of the kit only saved the name of the ad."""

    def setUp(self):
        super().setUp()
        self.approve(pictures=["ad-001"], headline="An afternoon with clay")
        path = self.workspace / "ads/briefs.json"
        kept = json.loads(path.read_text("utf8"))
        kept["briefs"][0]["approved"][-1]["pictures"] = ["ad-001"]
        path.write_text(json.dumps(kept), encoding="utf8")
        self.run_kit("next-briefs", "--choose", "brief-001")

    def test_nobody_knows_which_picture_that_was_so_it_asks_again(self):
        self.nothing_for("ad-001")
        self.assertRegex(self.left, r"(?i)approve\b.*\bagain|again\b.*\bapprove")

    def test_its_words_still_count(self):
        self.assertEqual(self.private()["given"]["headline"], "An afternoon with clay")

    def test_after_another_approval_the_picture_goes_out(self):
        self.approve(pictures=["ad-001"])
        self.assertEqual(self.shown(), [self.copy(self.part(DOOR))])
