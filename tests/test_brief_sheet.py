"""What a person approved for a chosen brief, on their own page and nowhere else.

All fictional. Until 1.7.0 a brief could go out as a file for a designer. Sharing is on
hold now, so the same words that these tests planted have to stay in the workspace.
"""

import base64
import io
import json

from PIL import Image

import codes
from pottery import BOOKINGS, EXAMPLE, HOUR, SHELF, SPEND, Studio, of
from src.creative_signal import brief_sheet as sheets

SECRET, CAMPAIGN = "Zebra launch plan", "Quokka retargeting"
PLACE = "/Users/someone/private/clients"
GIVEN = {
    "headline": "Give them an afternoon with clay",
    "text": "One class, one bowl.\nWrapped for you.",
    "offer": "A gift card for one class, $45",
}


class Chosen(Studio):
    def setUp(self):
        super().setUp()

        def names(rows):
            for row in rows:
                if of(row, SHELF):
                    row["Ad name"], row["Campaign"] = SECRET, CAMPAIGN

        self.edit("ads.csv", names)
        self.results(lambda row: row.update({SPEND: "4321.98"}), lambda r: of(r, SHELF))
        # A brief builds on First hour. Next to that much spend it needs more of its own
        # before it clearly works well. A result still costs USD 9.57.
        self.multiply(HOUR, results=4, spend=4)
        for name in ("door.png", "door-new.png"):
            with Image.open(self.ads / "media" / name) as picture:
                exif = Image.Exif()
                exif[0x010E] = PLACE  # What a camera or an editor leaves behind.
                picture.convert("RGB").save(self.ads / "media" / name, exif=exif)
        self.load()
        self.relabel()
        self.save(*json.loads((EXAMPLE / "briefs.json").read_text("utf8"))["briefs"])
        self.run_kit("next-briefs", "--choose", "brief-001")

    def relabel(self):
        """The example's labels, for pictures that this test saved again."""
        labels = json.loads((EXAMPLE / "labels.json").read_text("utf8"))
        for label in labels.values():
            label.pop("code", None)
        path = self.home / "labels.json"
        path.write_text(json.dumps(labels), encoding="utf8")
        self.run_kit("save-topics", EXAMPLE / "topics.json")
        self.run_kit("save-labels", "--with", "assistant")
        given = codes.add(self.workspace, path)
        self.run_kit("save-labels", "--labels", given, "--assistant", "example")

    def save(self, *briefs):
        path = self.home / "briefs.json"
        path.write_text(json.dumps({"briefs": briefs}), encoding="utf8")
        return self.run_kit("next-briefs", "--briefs", path, "--assistant", "example")

    def approve(self, **given):
        path = self.home / "approved.json"
        path.write_text(json.dumps({"brief-001": given}), encoding="utf8")
        return self.run_kit("next-briefs", "--approve", path)

    def private(self, name="brief-001"):
        """What the page shows the person of their approvals. None of it goes out."""
        out = self.home / "for-the-designer.html"
        with self.assertRaisesRegex(ValueError, "on hold"):
            self.run_kit("next-briefs", "--sheet", name, "--output", out)
        self.assertFalse(out.exists())
        brief = self.brief(name)
        self.assertNotIn("sheet", brief)
        return brief["private"]

    def brief(self, name="brief-001"):
        return next(row for row in self.data()["briefs"] if row["id"] == name)


class Kept(Chosen):
    def one(self, **changes):
        """The first brief of the example with other words, saved and chosen."""
        own = json.loads((EXAMPLE / "briefs.json").read_text("utf8"))["briefs"][0]
        (self.workspace / "ads/briefs.json").unlink()
        self.save(own | changes)
        self.run_kit("next-briefs", "--choose", "brief-001")

    def test_the_person_sees_all_that_they_approved(self):
        words = GIVEN | dict(proof="Every class has eight seats")
        self.approve(**words, pictures=["ad-001"])
        found = self.private()
        self.assertEqual(found["given"], words)
        self.assertEqual([row["ad"] for row in found["pictures"]], ["ad-001"])
        self.assertEqual(found["left"], [])

    def test_a_video_is_named_as_one(self):
        """Before, the refusal said that the video has no picture, which helps nobody."""
        film = "ad-004"  # The studio’s only video.
        with self.assertRaisesRegex(ValueError, f"{film} is a video, and a brief only"):
            self.approve(pictures=[film])

    def test_what_nobody_gave_is_not_filled_in(self):
        self.assertEqual(self.private(), dict(given={}, pictures=[], left=[]))

    def test_the_picture_has_nothing_of_the_camera(self):
        self.approve(pictures=["ad-001"])
        ((one,),) = [self.private()["pictures"]]
        inside = base64.b64decode(one["pic"].partition("base64,")[2])
        self.assertGreater(len(inside), 500)
        with Image.open(io.BytesIO(inside)) as picture:
            self.assertEqual(dict(picture.getexif()), {})
        self.assertNotIn(PLACE, self.page())

    def test_only_a_chosen_brief_has_approvals(self):
        self.assertNotIn("private", self.brief("brief-002"))
        path = self.home / "approved.json"
        path.write_text(json.dumps({"brief-002": GIVEN}), encoding="utf8")
        with self.assertRaisesRegex(ValueError, "Choose brief-002 first"):
            self.run_kit("next-briefs", "--approve", path)

    def test_words_about_the_account_stay_with_the_person(self):
        """The kit looked for these before. Now nothing goes out, so they may stay."""
        for key, words in (
            ("show", f"Like “{SECRET}”, with two people."),
            ("message", "It beats ad-007."),
            ("show", "Bookings cost USD 9.57 there."),
            ("message", "Our click rate of 2.1% can go up."),
            ("show", f"See {PLACE}/door.png"),
            ("show", f"From the {CAMPAIGN} campaign."),
            ("show", "Bookings cost us nine dollars there."),
            ("show", "Look at door.png"),
        ):
            with self.subTest(words):
                self.one(**{key: words})
                self.private()
                self.assertEqual(self.brief()[key], words)

    def test_approved_words_are_kept_as_they_are(self):
        for given in (
            dict(offer="USD 45 for one class"),
            dict(headline="Cut your CPA in half"),
            dict(text="Call 442071234567 to book"),
            dict(text="Book at https://clay.example/home/gifts"),
            dict(headline=SECRET),
            dict(show="Save it as gift-card.png and send me a final.mp4."),
            dict(headline="The all-new-2027 classes"),
            dict(text="As in ad-007"),
        ):
            with self.subTest(given):
                self.approve(**given)
                ((key, words),) = given.items()
                self.assertEqual(self.private()["given"][key], words)

    def test_a_new_brief_takes_no_title_from_an_ad(self):
        own = json.loads((EXAMPLE / "briefs.json").read_text("utf8"))["briefs"][0]
        (self.workspace / "ads/briefs.json").unlink()
        with self.assertRaisesRegex(ValueError, "title of its own"):
            self.save(own | {"title": SECRET.lower()})

    def test_a_picture_needs_permission(self):
        with self.assertRaisesRegex(ValueError, "There is no ad-099"):
            self.approve(pictures=["ad-099"])

        def no(rows):
            for row in rows:
                if row["Ad name"] == "Door":
                    row["Permission"] = "no"

        self.approve(pictures=["ad-001"])
        self.edit("ads.csv", no)
        self.load("2026-11-03")
        found = self.private()
        self.assertEqual(found["pictures"], [])
        self.assertIn("ad-001", " ".join(found["left"]))

    def test_only_known_fields_can_be_approved(self):
        for given, said in (
            (dict(spend="12"), "Leave out spend"),
            (dict(headline=""), "headline"),
            (dict(headline="x" * 301), "300"),
            (dict(pictures=["ad-001"] * 4), "up to 3"),
        ):
            with self.subTest(said), self.assertRaisesRegex(ValueError, said):
                self.approve(**given)
        self.assertEqual(sheets.REFERENCES, 3)

    def test_what_was_approved_before_stays_on_record(self):
        self.approve(headline="Give them an afternoon")
        self.approve(headline="Give them a bowl", offer="$20 off")
        self.approve(offer=None)
        kept = json.loads((self.workspace / "ads/briefs.json").read_text("utf8"))
        rows = kept["briefs"][0]["approved"]
        self.assertEqual(
            [row.get("headline") for row in rows],
            ["Give them an afternoon", "Give them a bowl", None],
        )
        self.assertEqual(self.private()["given"], {"headline": "Give them a bowl"})

    def test_words_with_signs_stay_words(self):
        said = "<script>alert(1)</script> & “you”"
        self.approve(headline=said)
        self.assertEqual(self.private()["given"]["headline"], said)
        self.assertNotIn("<script>alert(1)", self.page())

    def test_a_text_file_is_on_hold_too(self):
        out = self.home / "brief.txt"
        with self.assertRaisesRegex(ValueError, "on hold"):
            self.run_kit("next-briefs", "--sheet", "brief-001", "--output", out)
        self.assertFalse(out.exists())

    def test_a_new_key_in_a_saved_brief_is_no_approval(self):
        path = self.workspace / "ads/briefs.json"
        kept = json.loads(path.read_text("utf8"))
        kept["briefs"][0]["note_for_me"] = "Walrus"
        path.write_text(json.dumps(kept), encoding="utf8")
        self.run_kit("next-briefs", "--choose", "brief-001")
        self.assertNotIn("Walrus", json.dumps(self.private()))


class Aged(Chosen):
    """The line stays. What it rests on can change, and then the brief says so."""

    def since(self):
        return " ".join(self.brief()["finish"].get("since", []))

    def test_b1_nothing_changed_and_nothing_is_said(self):
        self.assertEqual(self.since(), "")
        self.load("2026-11-04")
        self.assertEqual(self.since(), "")

    def test_b1_a_late_correction_shows(self):
        before = self.brief()["finish"]

        def fewer(row):
            row["Outbound clicks"] = str(int(row["Outbound clicks"] or 0) // 2)
            row[BOOKINGS] = str(int(row[BOOKINGS] or 0) // 2)

        self.results(fewer)
        self.load("2026-11-05")
        after = self.brief()["finish"]
        self.assertEqual(
            [before[k] for k in ("good", "weak", "after")],
            [after[k] for k in ("good", "weak", "after")],
        )
        self.assertIn("The numbers of these days are different now", self.since())
        self.assertIn("or more. Your usual is", self.since())
        self.assertNotIn("different now", json.dumps(self.private()))

    def test_b1_newer_days_show(self):
        rows = [r for r in self.rows("results.csv") if r["Day"] == "2026-11-01"]
        more = []
        for n in range(2, 9):
            for row in rows:
                extra = row | {"Day": f"2026-11-{n:02d}"}
                extra["Outbound clicks"] = str(int(row["Impressions"] or 0) // 5)
                more.append(extra)
        self.edit("results.csv", lambda old: old + more)
        self.load("2026-11-20")
        self.assertIn("Your results now go from 2026-10-05 to 2026-11-08", self.since())

    def test_b1_another_result_or_currency_shows(self):
        path = self.workspace / "ads/settings.json"
        for key, value, said in (
            ("result", dict(name="Calls", rule="7-day click"), "Calls"),
            ("currency", "CAD", "CAD"),
        ):
            with self.subTest(key):
                settings = json.loads(path.read_text("utf8"))
                path.write_text(json.dumps(settings | {key: value}), encoding="utf8")
                self.run_kit("next-briefs", "--choose", "brief-001")
                self.assertIn(said, self.brief()["finish"]["other"])
                path.write_text(json.dumps(settings), encoding="utf8")

    def test_b1_a_new_line_keeps_the_first_one(self):
        first = self.brief()["finish"]["good"]
        self.approve(**GIVEN)
        self.results(
            lambda r: r.update(
                {"Outbound clicks": str(int(r["Outbound clicks"] or 0) // 2)}
            )
        )
        self.load("2026-11-05")
        done = self.run_kit("next-briefs", "--renew", "brief-001")
        self.assertIn("If the ad already ran", done["then"])
        brief = self.brief()
        self.assertNotEqual(brief["finish"]["good"], first)
        self.assertEqual([row["good"] for row in brief["earlier"]], [first])
        self.assertIn("written", brief["earlier"][0])
        self.assertEqual(self.since(), "")
        self.assertEqual(brief["status"], "chosen")
        self.assertEqual(brief["private"]["given"], GIVEN)
        with self.assertRaisesRegex(ValueError, "still says the same"):
            self.run_kit("next-briefs", "--renew", "brief-001")

    def test_b1_a_new_line_is_only_offered_if_there_is_one(self):
        self.assertNotIn("renew", self.brief()["finish"])
        self.results(
            lambda r: r.update(
                {"Outbound clicks": str(int(r["Outbound clicks"] or 0) // 2)}
            )
        )
        self.load("2026-11-05")
        self.assertTrue(self.brief()["finish"]["renew"])
        self.run_kit("next-briefs", "--renew", "brief-001")
        self.assertNotIn("renew", self.brief()["finish"])

    def test_b1_an_edit_later_changes_no_line_from_before(self):
        """1.6.2 didn’t save which version a line rests on. The days still say it."""
        path = self.workspace / "ads/briefs.json"
        kept = json.loads(path.read_text("utf8"))
        third = next(b for b in kept["briefs"] if "ad-003" in b["based_on"])
        third["finish"].pop("rests_on")
        path.write_text(json.dumps(kept), encoding="utf8")
        self.run_kit("next-briefs", "--choose", third["id"])
        before = self.brief(third["id"])["finish"].get("since")
        self.assertIsNone(before)

        def edited(rows):
            row = next(row for row in rows if of(row, 3))
            new = {"Headline": "Other words here", "Version start date": "2026-11-02"}
            return [*rows, row | new]

        self.edit("ads.csv", edited)
        day = [r for r in self.rows("results.csv") if of(r, 3)][-1]
        self.edit("results.csv", lambda rows: [*rows, day | {"Day": "2026-11-02"}])
        self.load("2026-11-05")
        said = " ".join(self.brief(third["id"])["finish"].get("since", []))
        self.assertNotIn("these days", said)

    def test_b1_an_ad_like_it_that_runs_by_now_shows(self):
        path = self.workspace / "ads/briefs.json"
        kept = json.loads(path.read_text("utf8"))
        label = {
            k: v["value"]
            for k, v in json.loads((EXAMPLE / "labels.json").read_text("utf8"))[
                "ad-001"
            ]["axes"].items()
        }
        kept["briefs"][0].update(
            question=label["need"],
            audience=label["intended_audience"],
            angle=label["angle"],
            picture_type=label["asset_type"],
            visual_format=label["visual_format"],
        )
        path.write_text(json.dumps(kept), encoding="utf8")
        self.run_kit("next-briefs", "--choose", "brief-001")
        self.assertIn("“Door” has the same labels as this brief", self.since())
        self.assertNotIn("renew", self.brief()["finish"])  # The line is the same.
