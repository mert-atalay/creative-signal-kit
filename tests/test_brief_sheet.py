"""One chosen brief for whoever makes the ad, with nothing else from the account.

All fictional. The words that must not come along are planted here by hand, and the
finished file is searched for them as raw bytes.
"""

import base64
import io
import json
import re

from PIL import Image

import codes
from pottery import BOOKINGS, EXAMPLE, SHELF, SPEND, Studio, of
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

    def sheet(self, name="brief-001"):
        self.out = self.home / "for-the-designer.html"
        self.out.unlink(missing_ok=True)
        return self.run_kit("next-briefs", "--sheet", name, "--output", self.out)

    def brief(self, name="brief-001"):
        return next(row for row in self.data()["briefs"] if row["id"] == name)


class Sheet(Chosen):
    def test_b1_it_says_all_that_a_designer_needs(self):
        self.approve(**GIVEN, proof="Every class has eight seats", pictures=["ad-001"])
        text = self.sheet()["text"]
        for line in (
            "Make this ad: Two hands, one bowl",
            "Who it’s for: Gift givers",
            "Hook: ",
            "What the ad has to say: Give an afternoon they’ll remember",
            "Approved headline: Give them an afternoon with clay",
            "Approved offer: A gift card for one class, $45",
            "Proof you can show: Every class has eight seats",
            "What to change: ",
            "What to keep: ",
            "Format: ",
            "- Does the studio sell a class as a gift?",
            "Next step: ",
        ):
            self.assertIn(line, text)
        page = self.out.read_text("utf8")
        self.assertIn("Wrapped for you.", page)
        self.assertEqual(page.count("<img "), 1)

    def test_b1_what_nobody_gave_is_called_missing(self):
        found = self.sheet()
        self.assertEqual(
            found["missing"],
            [
                "Approved headline",
                "Approved post text",
                "Approved button",
                "Approved offer",
                "Proof you can show",
                "What to keep",
                "Pictures to look at",
            ],
        )
        self.assertIn("Approved headline: Missing", found["text"])
        self.assertEqual(self.out.read_text("utf8").count("Missing. Ask"), 7)

    def test_b1_nothing_else_from_the_account_comes_along(self):
        self.approve(**GIVEN, pictures=["ad-001"])
        found = self.sheet()
        raw = self.out.read_bytes()
        inside = b"".join(
            base64.b64decode(data)
            for data in re.findall(rb"base64,([A-Za-z0-9+/=]+)", raw)
        )
        self.assertGreater(len(inside), 500)  # The picture is there.
        with Image.open(io.BytesIO(inside)) as picture:
            self.assertEqual(dict(picture.getexif()), {})
        page = self.brief()["sheet"]
        everything = [raw, inside, *(page[k].encode() for k in ("text", "page"))]
        everything.append(found["text"].encode())
        for secret in (
            SECRET,
            CAMPAIGN,
            "4321",
            "99000000000",
            PLACE,
            str(self.home),
            self.home.name,
            "ad-0",
            "brief-0",
            "USD",
            "First hour",  # From the reason that the operator reads.
            "Seat",
            "example",  # Who wrote it.
        ):
            for part in everything:
                self.assertNotIn(secret.encode(), part, secret)
        for sign in (b"<script", b"<!--", b"http://", b"https://", b"data-", b"<a "):
            self.assertNotIn(sign, raw.lower())
        # The canaries are real: the operator's own page has them.
        for secret in (SECRET, CAMPAIGN, "4321.98"):
            self.assertIn(secret, self.page())

    def test_b1_the_page_and_the_command_give_the_same(self):
        self.approve(**GIVEN, pictures=["ad-001"])
        found, page = self.sheet(), self.brief()["sheet"]
        self.assertEqual(page["text"], found["text"])
        self.assertEqual(page["page"], self.out.read_text("utf8"))
        self.assertEqual(page["name"], "two-hands-one-bowl.html")

    def test_b1_only_a_chosen_brief_goes_out(self):
        with self.assertRaisesRegex(ValueError, "Choose brief-002 first"):
            self.sheet("brief-002")
        self.assertNotIn("sheet", self.brief("brief-002"))

    def test_b1_the_name_of_another_ad_stops_it(self):
        own = json.loads((EXAMPLE / "briefs.json").read_text("utf8"))["briefs"][0]
        for key, words, said in (
            ("show", f"Like “{SECRET}”, with two people.", SECRET),
            ("message", "It beats ad-007.", "ad-007"),
            ("show", "Bookings cost USD 9.57 there.", "USD 9.57"),
            ("message", "Our click rate of 2.1% can go up.", "click rate"),
            ("show", f"See {PLACE}/door.png", PLACE),
        ):
            with self.subTest(words):
                (self.workspace / "ads/briefs.json").unlink()
                self.save(own | {key: words})
                self.run_kit("next-briefs", "--choose", "brief-001")
                with self.assertRaises(ValueError) as caught:
                    self.sheet()
                self.assertIn(said, str(caught.exception))
                self.assertFalse(self.out.exists())
                self.assertNotIn("text", self.brief()["sheet"])
                self.assertIn(said, " ".join(self.brief()["sheet"]["stops"]))
                # The person can give other words for the sheet. The brief stays.
                self.assertIn(f"Approve other words as {key}", str(caught.exception))
                self.approve(**{key: "Two people at one wheel."})
                self.assertIn("Two people at one wheel.", self.sheet()["text"])
                self.assertEqual(self.brief()[key], words)

    def test_b1_every_way_to_write_a_name_stops_it(self):
        """The account is named by hand here, and written in other ways in the text."""
        names = {
            1: "Q4_Prospecting-LAL3_v7",
            2: "Mom's quiet day out",
            4: "Cafe\u0301 opening week",
            5: "Autumn",
        }

        def change(rows):
            for row in rows:
                for n, name in names.items():
                    if of(row, n):
                        row["Ad name"] = name
                if of(row, 7):
                    row["Ad set"] = "Lapsed buyers 180d"

        self.edit("ads.csv", change)
        self.load("2026-11-03")
        own = json.loads((EXAMPLE / "briefs.json").read_text("utf8"))["briefs"][0]
        for words in (
            "Like q4_prospecting-lal3_v7, with two people.",
            "Same shot as Mom’s quiet day out.",
            "Same shot as Café opening week.",
            "Same as ‘Autumn’ but closer.",
            "Same as 'autumn' but closer.",
            "Same as *Autumn*, closer.",
            "Same as “Autumn,” but closer.",
            'Like "Autumn."',
            f"From the {CAMPAIGN.replace(' ', '  ')} campaign.",
            "Bookings cost 9.57 usd there.",
            f"From the {CAMPAIGN} campaign.",
            "For Lapsed buyers 180d.",
            "Ad 99 000 000 000 007 again.",
            "Look at door.png",
            f"See {self.home.name}/pottery-ads/media/door.png",
            "See /Volumes/clients/door",
        ):
            with self.subTest(words):
                (self.workspace / "ads/briefs.json").unlink()
                self.save(own | {"show": words})
                self.run_kit("next-briefs", "--choose", "brief-001")
                with self.assertRaisesRegex(ValueError, "belongs to your account"):
                    self.sheet()
        for words in ("An autumn table.", "A quiet day out.", "Open the door."):
            with self.subTest(words):
                self.approve(show=words)
                self.assertIn(words, self.sheet()["text"])

    def test_b1_normal_words_for_a_designer_go_out(self):
        """A campaign has the name of the brand, and an ad is only called 2."""
        brand = json.loads((self.workspace / "brand.json").read_text("utf8"))[
            "brand_name"
        ]

        def change(rows):
            for row in rows:
                if of(row, SHELF):
                    row["Ad name"] = "2"
                if of(row, 7):
                    row["Campaign"] = brand

        self.edit("ads.csv", change)
        self.load("2026-11-03")
        for words in (
            f"The {brand} sign on the wall.",
            "Show 2 bowls and try 3 colors.",
            "Save it as gift-card.png and send me a final.mp4.",
            "Questions? WhatsApp me on 442071234567.",
        ):
            with self.subTest(words):
                self.approve(show=words)
                self.assertIn(words, self.sheet()["text"])
        self.approve(show=None, headline="The all-new-2027 classes")
        self.assertIn("all-new-2027", self.sheet()["text"])

    def test_b1_a_label_of_the_brand_is_no_secret(self):
        """An ad and a campaign have the name of an audience. The sheet has it anyway."""

        def change(rows):
            for row in rows:
                if of(row, SHELF):
                    row["Ad name"] = "Gift givers"
                if of(row, 7):
                    row["Campaign"] = "Gift givers"

        self.edit("ads.csv", change)
        self.load("2026-11-03")
        self.assertIn("Who it’s for: Gift givers", self.sheet()["text"])

    def test_b1_words_a_person_approved_for_the_ad_go_out(self):
        for given in (
            dict(offer="USD 45 for one class"),
            dict(headline="Cut your CPA in half"),
            dict(text="Call 442071234567 to book"),
            dict(text="Book at https://clay.example/home/gifts"),
            dict(headline=SECRET),
        ):
            with self.subTest(given):
                self.approve(**given)
                self.assertIn(*given.values(), self.sheet()["text"])
        for words in ("As in ad-007", f"From {PLACE}/a.png", "Ad 99000000000007"):
            with self.subTest(words):
                self.approve(text=words)
                with self.assertRaisesRegex(ValueError, "Approve other words as text"):
                    self.sheet()

    def test_b1_the_finished_ad_can_have_the_title_of_its_brief(self):
        title = self.brief()["title"]

        def more(rows):
            new = rows[0] | {"Ad ID": "99000000000099", "Ad name": title}
            return [*rows, new | {"Headline": "Give them an afternoon"}]

        self.edit("ads.csv", more)
        self.load("2026-11-03")
        self.assertIn(f"Make this ad: {title}", self.sheet()["text"])

    def test_b1_a_new_brief_takes_no_title_from_an_ad(self):
        own = json.loads((EXAMPLE / "briefs.json").read_text("utf8"))["briefs"][0]
        (self.workspace / "ads/briefs.json").unlink()
        with self.assertRaisesRegex(ValueError, "title of its own"):
            self.save(own | {"title": SECRET.lower()})

    def test_b1_nobody_promises_that_all_is_found(self):
        self.assertIn("Read the file first", self.sheet()["then"])

    def test_b1_words_that_only_look_like_an_ad_are_fine(self):
        """“Door” and “First hour” are ads. In a sentence they are just words."""
        self.approve(show="Open the door. The first hour is quiet.", offer="$20 off")
        self.assertIn("Open the door", self.sheet()["text"])

    def test_b1_a_picture_needs_permission(self):
        with self.assertRaisesRegex(ValueError, "There is no ad-099"):
            self.approve(pictures=["ad-099"])

        def no(rows):
            for row in rows:
                if row["Ad name"] == "Door":
                    row["Permission"] = "no"

        self.approve(pictures=["ad-001"])
        self.edit("ads.csv", no)
        self.load("2026-11-03")
        found = self.sheet()
        self.assertNotIn("<img", self.out.read_text("utf8"))
        self.assertIn("Pictures to look at", found["missing"])
        self.assertIn("ad-001", " ".join(found["notes"]))

    def test_b1_only_known_fields_can_be_approved(self):
        for given, said in (
            (dict(spend="12"), "Leave out spend"),
            (dict(headline=""), "headline"),
            (dict(headline="x" * 301), "300"),
            (dict(pictures=["ad-001"] * 4), "up to 3"),
        ):
            with self.subTest(said), self.assertRaisesRegex(ValueError, said):
                self.approve(**given)
        path = self.home / "approved.json"
        path.write_text(json.dumps({"brief-002": GIVEN}), encoding="utf8")
        with self.assertRaisesRegex(ValueError, "Choose brief-002 first"):
            self.run_kit("next-briefs", "--approve", path)

    def test_b1_what_was_approved_before_stays_on_record(self):
        self.approve(headline="Give them an afternoon")
        self.approve(headline="Give them a bowl", offer="$20 off")
        self.approve(offer=None)
        kept = json.loads((self.workspace / "ads/briefs.json").read_text("utf8"))
        rows = kept["briefs"][0]["approved"]
        self.assertEqual(
            [row.get("headline") for row in rows],
            ["Give them an afternoon", "Give them a bowl", None],
        )
        text = self.sheet()["text"]
        self.assertIn("Approved headline: Give them a bowl", text)
        self.assertIn("Approved offer: Missing", text)

    def test_b1_words_with_signs_stay_words(self):
        self.approve(headline="<script>alert(1)</script> & “you”")
        self.sheet()
        raw = self.out.read_text("utf8")
        self.assertNotIn("<script", raw)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt; &amp; “you”", raw)

    def test_b1_text_for_a_file_that_is_no_page(self):
        out = self.home / "brief.txt"
        found = self.run_kit("next-briefs", "--sheet", "brief-001", "--output", out)
        self.assertEqual(out.read_text("utf8"), found["text"])

    def test_b1_every_field_comes_from_the_list(self):
        """A new key in a saved brief must not reach the sheet by itself."""
        path = self.workspace / "ads/briefs.json"
        kept = json.loads(path.read_text("utf8"))
        kept["briefs"][0]["note_for_me"] = "Walrus"
        path.write_text(json.dumps(kept), encoding="utf8")
        self.assertNotIn("Walrus", self.sheet()["text"] + self.out.read_text("utf8"))
        self.assertLessEqual(sheets.REFERENCES, 3)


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
        self.assertIn("different now", " ".join(self.sheet()["notes"]))
        self.assertNotIn("different now", self.sheet()["text"])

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
        self.assertIn(GIVEN["headline"], brief["sheet"]["text"])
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
        self.assertIn("“Door” gives the same reason in the same look", self.since())
        self.assertNotIn("renew", self.brief()["finish"])  # The line is the same.


class Free(Chosen):
    def test_b1_what_belongs_to_the_account(self):
        find = lambda text: sheets.leaks(text, ["Door", SECRET], currency="USD")
        for text, found in (
            ("Like “Door”", ["Door"]),
            (f"Like {SECRET}", [SECRET]),
            ("Open the door", []),
            ("Save $20 today", []),
            ("It cost USD 1,234.50 a week", ["USD 1,234.50"]),
            ("CPA under 12", ["CPA"]),
            ("a CTR of 2%", ["CTR"]),
            ("cost per result", ["cost per result"]),
            ("It cost 9.57 USD there", ["9.57 USD"]),
            ("US$9.57 each", ["US$9.57"]),
            ("a cpa of 12", ["cpa"]),
            ("Our CTRs went up", ["CTRs"]),
            ("cost per class booking was 9", ["cost per class booking"]),
            ("cost per sale 9", ["cost per sale"]),
            ("conversion rate 4%", ["conversion rate"]),
            ("What does it cost per person?", []),
            ("private/ads/media/door.png", ["private/ads/media/door.png"]),
            ("Book at https://clay.example/home/gifts", []),
            (f"like {SECRET.lower()}", [SECRET]),
            ("ask ad 001 people", []),
            ("ad-012-v2", ["ad-012-v2"]),
            ("120000000000123", ["120000000000123"]),
            (r"C:\Users\me\a.png", [r"C:\Users\me\a.png"]),
            ("~/ads/a.png", ["~/ads/a.png"]),
            ("Make a good first impression", []),
        ):
            with self.subTest(text):
                self.assertEqual(find(text), found)
