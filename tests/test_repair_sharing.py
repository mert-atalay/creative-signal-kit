"""Nothing about a brief leaves the workspace while sharing is on hold.

Independent acceptance tests for the cases A1 to A8 and D4. Each test has the name of its
case. Everything is fictional: the studio, its numbers and its pictures. They use the
commands and the data of the page, and only the few functions that the contract names.
"""

import base64
import datetime as clock_module
import html
import importlib.util
import io
import json
import re
import shutil
import subprocess
import sys
from unittest import TestCase, addModuleCleanup
from unittest.mock import patch

from PIL import Image, ImageChops, ImageDraw, ImageStat, UnidentifiedImageError

from page_numbers import data_of
from pottery import EXAMPLE, MUG, SHELF, SPEND, Studio, film, of
from src.creative_signal import ad_briefs, ad_import, new_ads
from src.creative_signal import brief_sheet as sheets
from src.creative_signal.contracts import ROOT

BOWL = 9
BRIEFS = json.loads((EXAMPLE / "briefs.json").read_text("utf8"))["briefs"]
FIELDS = ("headline", "text", "button", "offer", "price", "proof")
KEPT = {}  # One loaded studio for the whole file. Each test gets a fresh copy.


class Example(Studio):
    """A studio with labelled ads and three briefs. The person chose the first one."""

    def setUp(self):
        if not KEPT:
            studio = Studio()
            studio.setUp()
            addModuleCleanup(KEPT.clear)
            addModuleCleanup(studio.doCleanups)
            studio.load()
            studio.label()
            words = ("--briefs", EXAMPLE / "briefs.json", "--assistant", "example")
            studio.run_kit("next-briefs", *words)
            studio.run_kit("next-briefs", "--choose", "brief-001")
            for name in ("pottery", "pottery-ads"):
                shutil.copytree(studio.home / name, studio.home / "kept" / name)
            KEPT["studio"] = studio
        self.home = KEPT["studio"].home
        self.workspace, self.ads = self.home / "pottery", self.home / "pottery-ads"
        self.out = self.home / "out"
        for path in (self.workspace, self.ads, self.out):
            shutil.rmtree(path, ignore_errors=True)
        for name in ("pottery", "pottery-ads"):
            shutil.copytree(self.home / "kept" / name, self.home / name)
        self.out.mkdir()

    # ------------------------------------------------------------ what people do

    def give(self, name, value):
        path = self.home / name
        path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf8")
        return path

    def approve(self, brief="brief-001", **given):
        path = self.give("approved.json", {brief: given})
        return self.run_kit("next-briefs", "--approve", path)

    def make(self, rows):
        """Save and choose a brief for each row. Gives the names of the briefs."""
        topics = json.loads((EXAMPLE / "topics.json").read_text("utf8"))
        briefs, have = [], len(self.data()["briefs"])
        for n, row in enumerate(rows, 1):
            row = dict(row)
            letter = "abcdefghijklmnop"[n]  # A number could be about the account.
            words = f"Is an evening of kind {letter} for me?"
            topics["needs"][f"asked_{n}"] = row.pop("question", words)
            if (who := row.get("audience")) and who not in topics["audiences"]:
                topics["audiences"].append(who)
            # Every brief says and shows something of its own, so none is a repeat.
            own = dict(
                question=f"asked_{n}",
                title=f"Idea {letter.upper()}",
                message=f"An evening with clay, told in way {letter}.",
                show=f"Two people at wheel {letter}, seen from the side.",
            )
            briefs.append(BRIEFS[0] | own | row)
        self.run_kit("save-topics", self.give("topics.json", topics))
        for n in range(0, len(briefs), 10):
            path = self.give("briefs.json", dict(briefs=briefs[n : n + 10]))
            self.run_kit("next-briefs", "--briefs", path, "--assistant", "example")
        names = [f"brief-{have + n:03d}" for n in range(1, len(briefs) + 1)]
        self.run_kit("next-briefs", "--choose", *names)
        return names

    def export(self, n, on="2026-11-05", **cells):
        """Another export of the account, in which the row of one ad is different."""
        rows = self.rows("ads.csv")
        for row in rows:
            row.setdefault("Other placements", "")
        [row for row in rows if of(row, n)][-1].update(cells)
        self.write("ads.csv", rows)
        self.load(on)
        return self.record(n)["versions"]

    # ------------------------------------------------------------- what they see

    def brief(self, name="brief-001"):
        return next(b for b in self.data()["briefs"] if b["id"] == name)

    def private(self, name="brief-001"):
        """Interface: what the operator alone sees of the approvals."""
        row = self.brief(name)
        self.assertIn("private", row, "The page has no private view of the approvals")
        return row["private"]

    def given(self, name="brief-001"):
        """The words that count as approved now, as the operator reads them."""
        row = self.brief(name)
        if "private" in row:
            return row["private"]["given"]
        # Only the kit from before the repair has no `private`. This keeps the controls
        # comparable there.
        words = sheets.approved(row)
        return {key: words[key] for key in words if key != "pictures"}

    def lacks(self, page, *words):
        """A page is long. So a failure only says which words are in it."""
        self.assertEqual([said for said in words if said in page], [])

    # ------------------------------------------------------------- what gets out

    def exported(self, name="brief-001"):
        """Everything that each sharing route hands over now, by its name."""
        found = {}
        for kind in ("html", "txt"):
            path = self.out / f"for-the-maker.{kind}"
            path.unlink(missing_ok=True)
            words = ("next-briefs", "--sheet", name, "--output", path)
            try:
                found[f"reply for {kind}"] = json.dumps(
                    self.run_kit(*words), ensure_ascii=False
                )
            except ValueError as refusal:
                found[f"refusal for {kind}"] = str(refusal)
            if path.exists():
                found[f"file {kind}"] = path.read_text("utf8")
        # What the buttons of the page would copy and save.
        if sheet := self.brief(name).get("sheet"):
            found["page"] = json.dumps(sheet, ensure_ascii=False)
        return found

    def closed(self, name="brief-001", secrets=()):
        """None of the four routes gives anything, and none has a secret."""
        found = self.exported(name)
        leaks = [(s, where) for s in secrets for where in found if s in found[where]]
        self.assertEqual(leaks, [], "This went out")
        self.assertEqual(set(found), {"refusal for html", "refusal for txt"})
        for refusal in found.values():
            self.assertIn("on hold", refusal)
        self.assertEqual(list(self.out.iterdir()), [])
        self.nothing_to_share(self.page())

    def nothing_to_share(self, page):
        """The page has no export inside, and no control that could make one."""
        data = data_of(page)
        for brief in data["briefs"]:
            self.assertNotIn("sheet", brief)
            self.assertNotIn("approved", brief)
        ready = [text[:60] for text in strings(data) if re.search("(?i)<html", text)]
        self.assertEqual(ready, [], "A finished file is inside the page")
        self.lacks(page, "Download the brief", "Copy as text", "createObjectURL")


def strings(value):
    """Every text inside of some data."""
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for key, inside in value.items():
            yield from strings(key)
            yield from strings(inside)
    elif isinstance(value, list):
        for inside in value:
            yield from strings(inside)


# ------------------------------------------------------------------- A1, words that stay


class PrivateWords(Example):
    """A note about the account, in words that no list of metrics can know."""

    def stays(self, rows, secrets):
        names = self.make(rows)
        for name, row, secret in zip(names, rows, secrets, strict=True):
            with self.subTest(row):
                self.closed(name, [secret])

    def test_A1_an_amount_in_words_reaches_nobody(self):
        self.stays(
            [
                dict(
                    question="Is the workshop a good gift? Internal ad spend was two"
                    " thousand dollars."
                ),
                dict(question="Bin ich mit zwölf Euro pro Anfrage zu teuer?"),
                dict(question="Rezervasyon başına maliyetimiz iki bin lira. İyi mi?"),
                dict(question="Notre budget pub était de deux mille euros. Et vous ?"),
            ],
            ["two thousand dollars", "zwölf Euro", "iki bin lira", "deux mille euros"],
        )

    def test_A1_a_metric_with_punctuation_reaches_nobody(self):
        self.stays(
            [
                dict(question="Could I cut my cost-per-booking of $58.40?"),
                dict(question="Can I trust my C.P.A. of €61,20?"),
                dict(question="My C.P.L.: €44,00 (internal). Can I share it?"),
            ],
            ["58.40", "61,20", "44,00"],
        )

    def test_A1_an_amount_that_looks_like_a_year_reaches_nobody(self):
        self.stays(
            [
                dict(question="Could I bring my cost-per-seat of $2031 down?"),
                dict(question="Can I get below €2044 per Buchung?"),
            ],
            ["2031", "2044"],
        )

    def test_A1_fields_that_only_say_it_together_reach_nobody(self):
        """The question and the audience are harmless apart."""
        self.stays(
            [
                dict(
                    question="Is a class worth a cost per booking of",
                    audience="two_thousand_dollars_a_week",
                )
            ],
            ["wo thousand dollars"],
        )

    def test_A1_no_file_name_gives_it_away(self):
        for title, slug in (
            ("Our campaign cost $12.47 per booking.", "12-47"),
            ("Eine Buchung kostet uns acht Euro", "kostet-uns-acht"),
        ):
            with self.subTest(title):
                self.approve(title=title)
                self.lacks(json.dumps(self.data()).lower(), slug)
                self.closed(secrets=[title, slug])

    def test_A1_control_the_operator_still_reads_the_brief(self):
        note = "Is it a good gift? Internal ad spend was nine hundred pounds."
        (name,) = self.make([dict(question=note, message="Two seats, one evening.")])
        shown = self.brief(name)
        self.assertEqual(shown["status"], "chosen")
        self.assertEqual(shown["names"]["question"], note)
        self.assertEqual(shown["message"], "Two seats, one evening.")
        self.assertIn(name, [b["id"] for b in self.run_kit("next-briefs")["briefs"]])


# ------------------------------------------------------------- A2, approvals stay apart


class Approvals(Example):
    NOTE = "Internal only. Our campaign CPA was USD 39.42."

    def test_A2_an_approved_private_note_reaches_nobody(self):
        self.approve(text=self.NOTE)
        self.closed(secrets=[self.NOTE, "39.42"])

    def test_A2_the_same_note_in_the_question_and_the_title(self):
        note = "Nur intern: eine Buchung kostete uns einundvierzig Euro."
        for field in ("question", "title", "headline", "proof", "next"):
            with self.subTest(field):
                self.setUp()
                self.approve(**{field: note})
                self.closed(secrets=[note, "einundvierzig"])

    def test_A2_a_headline_opens_no_other_line(self):
        """A campaign name is fine as this headline. The instruction isn't approved."""
        campaign = "Cobalt_RTG_North"
        self.edit("ads.csv", lambda rows: [r | {"Campaign": campaign} for r in rows])
        self.load("2026-11-05")
        show = f"Copy the opening of {campaign}, with two people."
        (name,) = self.make([dict(show=show)])
        self.approve(name, headline=campaign)
        self.closed(name, [show, campaign])
        self.assertEqual(self.private(name)["given"], {"headline": campaign})

    def test_A2_only_the_words_of_now_count(self):
        """Interface: `private` has what counts, and the page has no old approvals."""
        self.approve(headline="Ein Abend mit Ton", offer="$20 off")
        self.approve(headline="Eine Schale zu zweit")
        self.approve(offer=None)
        row = self.brief()
        self.assertNotIn("approved", row)
        self.assertEqual(self.private()["given"], {"headline": "Eine Schale zu zweit"})
        self.lacks(self.page(), "Ein Abend mit Ton")

    def test_A2_control_an_earlier_approval_stays_on_record(self):
        self.approve(headline="Ein Abend mit Ton", offer="$20 off")
        self.approve(headline="Eine Schale zu zweit")
        self.approve(offer=None)
        kept = json.loads((self.workspace / "ads/briefs.json").read_text("utf8"))
        rows = kept["briefs"][0]["approved"]
        self.assertEqual(
            [(row.get("headline"), row.get("offer")) for row in rows],
            [
                ("Ein Abend mit Ton", "$20 off"),
                ("Eine Schale zu zweit", None),
                (None, None),
            ],
        )

    def test_A2_control_an_approval_is_for_one_brief(self):
        self.run_kit("next-briefs", "--choose", "brief-002")
        self.approve("brief-001", headline="Iki kişi, bir kase", pictures=["ad-007"])
        self.assertEqual(self.given("brief-001")["headline"], "Iki kişi, bir kase")
        self.assertEqual(self.given("brief-002"), {})
        self.assertNotIn(
            "Iki kişi", json.dumps(self.brief("brief-002"), ensure_ascii=False)
        )

    def test_A2_control_an_approval_is_for_one_workspace(self):
        """Another workspace has a brief with the same name."""
        other = self.home / "second"
        self.addCleanup(shutil.rmtree, other)
        shutil.copytree(self.workspace, other)
        before = (other / "ads/briefs.json").read_bytes()
        self.approve(headline="Iki kişi, bir kase")
        ad_import.refresh(other)
        self.assertEqual((other / "ads/briefs.json").read_bytes(), before)
        page = (other / "ads/index.html").read_text("utf8")
        self.lacks(page, "Iki kişi")
        self.assertTrue("Iki kişi" in self.page())


# ----------------------------------------------------- A3, the command and the old page


class OnHold(Example):
    SENTINEL = b"\x00 my own file, do not touch \xff"

    def state(self):
        """Every file of the workspace, to see that nothing changed."""
        files = [path for path in self.workspace.rglob("*") if path.is_file()]
        return {path: path.read_bytes() for path in files}

    def test_A3_the_command_refuses_before_it_writes(self):
        self.approve(headline="Two hands, one evening", pictures=["ad-007"])
        before = self.state()
        for name in ("new.html", "new.HTM", "new.txt", "new"):
            with self.subTest(name):
                words = ("--sheet", "brief-001", "--output", self.out / name)
                try:
                    said = self.run_kit("next-briefs", *words)["file"]
                except ValueError as refusal:
                    said = str(refusal)
                wrote = [path.name for path in self.out.iterdir()]
                (self.out / name).unlink(missing_ok=True)
                self.assertEqual(wrote, [])
                self.assertIn("on hold", said)
        self.assertEqual(self.state(), before)

    def test_A3_the_function_behind_it_refuses_too(self):
        with self.assertRaisesRegex(ValueError, "on hold"):
            ad_briefs.save_sheet(self.workspace, "brief-001", self.out / "new.html")
        self.assertEqual(list(self.out.iterdir()), [])

    def test_A3_a_person_reads_a_sentence_and_no_error_of_python(self):
        """The real program, as a person starts it."""
        path = self.out / "new.html"
        words = ["--workspace", self.workspace, "next-briefs"]
        words += ["--sheet", "brief-001", "--output", path]
        done = subprocess.run(
            [sys.executable, "-B", ROOT / "kit.py", *words],
            capture_output=True,
            encoding="utf8",
            cwd=ROOT,
        )
        self.assertFalse(path.exists(), "It wrote the file")
        self.assertNotEqual(done.returncode, 0)
        said = done.stdout + done.stderr
        self.assertIn("on hold", said)
        self.assertNotIn("Traceback", said)
        # A copy that somebody has already stays theirs. The kit can't take it back.
        self.assertNotRegex(said, r"(?i)\b(revoked|recalled|taken back|withdrawn)\b")

    def test_A3_control_an_existing_file_survives(self):
        for name in ("mine.html", "mine.txt"):
            with self.subTest(name):
                path = self.out / name
                path.write_bytes(self.SENTINEL)
                with self.assertRaises(ValueError):
                    words = ("--sheet", "brief-001", "--output", path)
                    self.run_kit("next-briefs", *words)
                self.assertEqual(path.read_bytes(), self.SENTINEL)

    def test_A3_an_existing_file_is_no_reason_to_try_another_name(self):
        """Another name helps nobody while sharing is on hold."""
        path = self.out / "mine.html"
        path.write_bytes(self.SENTINEL)
        with self.assertRaisesRegex(ValueError, "on hold"):
            self.run_kit("next-briefs", "--sheet", "brief-001", "--output", path)
        self.assertEqual(path.read_bytes(), self.SENTINEL)

    def test_A3_a_page_that_is_built_again_has_nothing_to_share(self):
        """The old page has a finished sheet. A saved brief can have one too."""
        old = dict(text="OLD-SHEET-WORDS", page="<html>OLD-SHEET-PAGE</html>")
        old |= dict(name="old-name.html", missing=[], left=[])
        path = self.workspace / "ads/briefs.json"
        kept = json.loads(path.read_text("utf8"))
        for brief in kept["briefs"]:
            brief["sheet"] = old
        path.write_text(json.dumps(kept), encoding="utf8")
        (self.workspace / "ads/index.html").write_text("OLD-SHEET-WORDS", "utf8")
        ad_import.refresh(self.workspace)
        page = self.page()
        self.lacks(page, "OLD-SHEET-WORDS", "OLD-SHEET-PAGE", "old-name.html")
        self.nothing_to_share(page)

    def test_A3_no_answer_sends_a_person_to_the_export(self):
        """Choosing and approving still work. Their next step isn't a closed door."""
        for answer in (
            self.run_kit("next-briefs", "--choose", "brief-002"),
            self.approve(headline="Two hands, one evening"),
        ):
            self.assertTrue(answer["saved"])
            self.assertNotIn("--sheet", answer["then"])


# ------------------------------------------------------------------ pictures in general


def look(source):
    """A picture, small enough to compare it with another one."""
    with Image.open(io.BytesIO(source) if isinstance(source, bytes) else source) as one:
        return one.convert("RGB").resize((24, 24), Image.Resampling.BOX)


def alike(one, two):
    """If two pictures show the same. A smaller JPEG of a PNG does."""
    try:
        pair = look(one), look(two)
    except UnidentifiedImageError:  # Empty or cut off, so it shows nothing.
        return False
    return max(ImageStat.Stat(ImageChops.difference(*pair)).mean) < 6


def raw(uri):
    return base64.b64decode(uri.partition(";base64,")[2])


def inside(page):
    """The bytes of every JPEG or PNG in a page, however the page holds it."""
    found = re.findall(r"(?:/9j/|iVBORw0KGgo)[A-Za-z0-9+/]{200,}={0,2}", page)
    return [base64.b64decode(data) for data in found]


class Pictures(Example):
    """The person approved the pictures of Mug and of Bowl for the chosen brief."""

    def setUp(self):
        super().setUp()
        self.approve(pictures=["ad-007", "ad-009"])
        self.mug, self.bowl = self.part(MUG)["sha256"], self.part(BOWL)["sha256"]
        self.media = self.ads / "media"

    def part(self, n, version=-1, card=0):
        return self.record(n)["versions"][version]["parts"][card]

    def source(self, part):
        return self.workspace / "ads/media" / part["file"]

    def thumbnail(self, part):
        # Adapted: the small copy has its own fingerprint in its name now.
        (small,) = (self.workspace / "ads/small").glob(f"{part['sha256']}*.jpg")
        return small

    def selected(self):
        """The media selection itself: the fingerprints that may go on, and why not."""
        _, _, ads, *_ = ad_import.load(self.workspace)
        kept = json.loads((self.workspace / "ads/briefs.json").read_text("utf8"))
        rows = kept["briefs"][0]["approved"][-1]["pictures"]
        # A no for a new ad is about its files too.
        refused = {
            part["sha256"]: new["id"]
            for new in new_ads.Drafts(self.workspace).saved()
            if new["permission"] == "restricted"
            for part in new["parts"]
        }
        small = ad_import.small(self.workspace)
        if hasattr(sheets, "references"):
            found, why = sheets.references(rows, ads, small, refused)
        else:  # The kit from before the repair, so that its behaviour can be seen.
            row = dict(approved=[dict(pictures=rows)])
            data, why = sheets._references(row, ads, small, refused)
            found = [dict(data=one) for one in data]
        return found, " ".join(why)

    def seen(self):
        """The approved pictures that the operator sees, as bytes, and the reasons."""
        data = self.data()
        row = next(b for b in data["briefs"] if b["id"] == "brief-001")
        if "private" in row:
            pics = [one["pic"] for one in row["private"]["pictures"]]
            uris = [p if p.startswith("data:") else data["pics"][p] for p in pics]
            return [raw(uri) for uri in uris], " ".join(row["private"]["left"])
        uris = re.findall(r'<img src="(.*?)"', row["sheet"].get("page", ""))
        return [raw(uri) for uri in uris], " ".join(row["sheet"].get("left", ()))

    def shows(self, *files):
        """Selection and preview have exactly these pictures, in this order."""
        found, _ = self.selected()
        for where, some in (
            ("selection", [raw(one["data"]) for one in found]),
            ("preview", self.seen()[0]),
        ):
            with self.subTest(where):
                self.assertEqual(len(some), len(files))
                for one, file in zip(some, files):
                    self.assertTrue(alike(one, self.media / file), f"Not {file}")

    def only_the_bowl(self):
        """Mug is out with a reason for the operator, and Bowl is still in."""
        self.shows("bowl.png")
        for reasons in (self.selected()[1], self.seen()[1]):
            self.assertIn("ad-007", reasons)
            self.assertNotIn("ad-009", reasons)

    def draft(self, *files, permission="no", name="Entwurf"):
        """A new ad that isn't published yet, with its own copies of the files."""
        words = ("--headline", "Komm vorbei", "--text", "Ein Abend mit Ton.")
        words += ("--permission", permission, "--name", name)
        return self.run_kit("check-ad", *files, *words)["ad"]


# ----------------------------------------------- A4, private changes and a withdrawal


class PrivateChanges(Pictures):
    def numbers(self):
        self.results(lambda row: row.update({SPEND: "777.31"}), lambda r: of(r, SHELF))
        self.load("2026-11-05")

    def campaign(self):
        change = lambda rows: [r | {"Campaign": "Nordlicht_TEST_4"} for r in rows]
        self.edit("ads.csv", change)
        self.load("2026-11-05")

    def rejected(self):
        self.run_kit("next-briefs", "--drop", "brief-003")

    def test_A4_private_changes_open_nothing(self):
        for change, secret in (
            (self.numbers, "777.31"),
            (self.campaign, "Nordlicht_TEST_4"),
            (self.rejected, BRIEFS[2]["title"]),
        ):
            with self.subTest(change.__name__):
                self.setUp()
                change()
                self.assertTrue(secret in self.page())  # The operator still has it.
                self.closed(secrets=[secret])

    def test_A4_a_withdrawn_picture_leaves_and_all_routes_stay_closed(self):
        self.shows("mug.png", "bowl.png")
        self.export(MUG, Permission="no")
        self.only_the_bowl()
        self.closed()

    def test_A4_control_a_withdrawn_picture_is_not_selected(self):
        self.shows("mug.png", "bowl.png")
        (now,) = self.export(MUG, Permission="no")
        self.assertEqual(now["permission"], "restricted")
        self.only_the_bowl()
        self.assertNotIn(self.mug, list(self.data()["pics"]))

    def test_A4_the_preview_is_for_the_operator_only(self):
        """Interface: approved pictures and reasons are in `private`."""
        self.export(MUG, Permission="no")
        private = self.private()
        self.assertEqual([one["ad"] for one in private["pictures"]], ["ad-009"])
        self.assertEqual(len(private["left"]), 1)
        self.assertIn("ad-007", private["left"][0])


# --------------------------------------------------------- A5, one file, several places


class SameBytes(Pictures):
    """A no is about the file, wherever else it stands and whatever its name is."""

    def setUp(self):
        super().setUp()
        for copy in ("wand.png", "duvar-2.png"):
            shutil.copyfile(self.media / "mug.png", self.media / copy)

    def test_A5_no_in_an_older_version_of_another_ad(self):
        self.export(SHELF, Files="wand.png", Headline="Welcher Ton?", Permission="no")
        cells = dict(Files="vase.png", Headline="Hangi kil?", Permission="yes")
        versions = self.export(SHELF, on="2026-11-07", **cells)
        older, now = versions[-2:]
        self.assertEqual(older["parts"][0]["sha256"], self.mug)
        self.assertEqual(older["permission"], "restricted")
        self.assertEqual(now["permission"], "documented")
        self.only_the_bowl()

    def test_A5_no_in_another_placement(self):
        cells = {"Other placements": "vase.png | wand.png", "Permission": "no"}
        now = self.export(SHELF, **cells)[-1]
        self.assertIn(self.mug, [other["part"]["sha256"] for other in now["others"]])
        self.only_the_bowl()

    def test_A5_no_on_a_card_of_a_carousel(self):
        cards = "shelf.png | vase.png | duvar-2.png"
        now = self.export(SHELF, Files=cards, Headline="Seç", Permission="no")[-1]
        self.assertEqual(now["parts"][2]["sha256"], self.mug)
        self.only_the_bowl()

    def test_A5_no_for_a_draft(self):
        self.draft(self.media / "wand.png")
        self.only_the_bowl()

    def test_A5_no_for_a_card_of_a_draft(self):
        self.draft(self.media / "vase.png", self.media / "duvar-2.png")
        self.only_the_bowl()

    def test_A5_control_no_for_an_unrelated_file(self):
        """The same places, and a file that nobody approved here."""
        for where in ("older version", "placement", "card", "draft"):
            with self.subTest(where):
                self.setUp()
                if where == "older version":
                    cells = dict(Files="vase.png", Headline="A", Permission="no")
                    self.export(SHELF, **cells)
                    cells = dict(Files="tiles.png", Headline="B", Permission="yes")
                    self.export(SHELF, on="2026-11-07", **cells)
                elif where == "placement":
                    cells = {"Other placements": "vase.png", "Permission": "no"}
                    self.export(SHELF, **cells)
                elif where == "card":
                    cells = dict(Files="shelf.png | vase.png", Permission="no")
                    self.export(SHELF, Headline="C", **cells)
                else:
                    self.draft(self.media / "vase.png")
                self.shows("mug.png", "bowl.png")
                self.assertEqual(self.selected()[1], "")

    def test_A5_control_yes_for_the_same_file_in_a_draft(self):
        self.draft(self.media / "wand.png", permission="yes")
        self.shows("mug.png", "bowl.png")

    def test_A5_the_selection_says_which_picture_it_is(self):
        """Interface: each picture keeps its binding next to its data."""
        self.assertTrue(hasattr(sheets, "references"), "There is no references()")
        found, reasons = self.selected()
        self.assertEqual(reasons, "")
        self.assertEqual([one["ad"] for one in found], ["ad-007", "ad-009"])
        self.assertEqual([one["sha256"] for one in found], [self.mug, self.bowl])
        for one in found:
            self.assertLessEqual({"ad", "version", "part", "sha256", "data"}, set(one))
            self.assertTrue(one["data"].startswith("data:image/"))


# ---------------------------------------------------- A6, the source is gone or another


class Kept(Pictures):
    """The kit keeps a source under its fingerprint. Then something happens to it."""

    def setUp(self):
        super().setUp()
        # Nobody may use the picture of Shelf. So it must not show up anywhere.
        self.export(SHELF, Permission="no")
        self.denied = (self.media / "shelf.png").read_bytes()
        self.mug_part = self.part(MUG)
        self.true = self.source(self.mug_part).read_bytes()
        self.first = self.data()
        self.board = self.workspace / "ads/board.html"

    def cold(self):
        shutil.rmtree(self.workspace / "ads/small", ignore_errors=True)

    def refresh(self):
        """Build the pages again, as each command does at the end."""
        try:
            ad_import.refresh(self.workspace)
        except Exception as problem:  # Any crash here is the failure.
            self.fail(f"It crashed: {type(problem).__name__}: {problem}")

    def nowhere(self, *pictures):
        """No page of the workspace shows one of these pictures."""
        pages = {"My ads": self.page()}
        if self.board.exists():
            pages["the board"] = self.board.read_text("utf8")
        for where, page in pages.items():
            shown = inside(page)
            self.assertGreater(len(shown), 5, f"{where} lost the other pictures")
            for picture in pictures:
                self.assertFalse(any(alike(one, picture) for one in shown), where)

    def gap(self, *names):
        """The page says which picture isn't there. An id or the title is enough."""
        gaps = self.data().get("media_gaps") or []
        self.assertTrue(gaps, "Nobody is told that a picture is missing")
        self.assertTrue(all(isinstance(line, str) for line in gaps), gaps)
        self.assertRegex(" ".join(gaps), "|".join(map(re.escape, names)))
        self.assertNotIn(str(self.home), " ".join(gaps))

    def the_rest_stays(self):
        """The other ads keep their numbers, labels and pictures, also on the board."""
        now = self.data()
        for key in ("counted", "span"):
            self.assertEqual(now[key], self.first[key])
        self.assertEqual(len(now["ads"]), len(self.first["ads"]))
        others = lambda data: {
            ad["ad"]: (ad["labels"], ad["runs"])
            for ad in data["ads"]
            if ad["ad"] != "ad-007"
        }
        self.assertEqual(others(now), others(self.first))
        self.assertTrue(self.board.exists(), "The other ads have no board any more")
        for sha, picture in self.first["pics"].items():
            if sha != self.mug:
                self.assertTrue(now["pics"].get(sha) == picture, sha[:8])

    def same_pictures(self):
        """Exactly the thumbnails from before, byte for byte."""
        now, before = self.data()["pics"], self.first["pics"]
        self.assertEqual(sorted(now), sorted(before))
        self.assertEqual([sha[:8] for sha in now if now[sha] != before[sha]], [])

    def gone(self):
        """Mug isn't selected and isn't shown. The person reads why."""
        self.refresh()
        self.only_the_bowl()
        self.assertNotIn(self.mug, list(self.data()["pics"]))
        self.nowhere(self.media / "mug.png", self.denied)
        self.gap("Mug", "ad-007")
        self.the_rest_stays()


class Sources(Kept):
    def test_A6_a_deleted_source_with_a_warm_thumbnail(self):
        self.source(self.mug_part).unlink()
        self.assertTrue(self.thumbnail(self.mug_part).exists())
        self.gone()

    def test_A6_a_deleted_source_with_a_cold_thumbnail(self):
        self.source(self.mug_part).unlink()
        self.cold()
        self.gone()

    def test_A6_the_selection_never_trusts_the_thumbnail_alone(self):
        """The same without any refresh in between."""
        for change in ("deleted", "another picture"):
            with self.subTest(change):
                self.setUp()
                source = self.source(self.mug_part)
                if change == "deleted":
                    source.unlink()
                else:
                    source.write_bytes(self.denied)
                found, reasons = self.selected()
                self.assertEqual(len(found), 1)
                self.assertTrue(alike(raw(found[0]["data"]), self.media / "bowl.png"))
                self.assertIn("ad-007", reasons)

    def test_A6_denied_bytes_under_the_old_name_with_a_warm_thumbnail(self):
        self.source(self.mug_part).write_bytes(self.denied)
        self.gone()

    def test_A6_denied_bytes_under_the_old_name_with_a_cold_thumbnail(self):
        self.source(self.mug_part).write_bytes(self.denied)
        self.cold()
        self.gone()

    def test_A6_a_replaced_thumbnail_is_never_shown(self):
        """The source is fine. So the kit can make the right copy again, or none."""
        other = io.BytesIO()
        with Image.open(io.BytesIO(self.denied)) as picture:
            picture.convert("RGB").save(other, "JPEG")
        for name, data in (("another picture", other.getvalue()), ("empty", b"")):
            with self.subTest(name):
                self.setUp()
                self.thumbnail(self.mug_part).write_bytes(data)
                self.refresh()
                self.nowhere(self.denied)
                if self.mug in self.data()["pics"]:
                    self.shows("mug.png", "bowl.png")
                    shown = raw(self.data()["pics"][self.mug])
                    self.assertTrue(alike(shown, self.media / "mug.png"))
                else:
                    self.only_the_bowl()
                    self.gap("Mug", "ad-007")
                self.the_rest_stays()

    def test_A6_no_single_missing_file_stops_the_pages(self):
        """Also a card, an older version and a film. Every ad stays on the page."""
        names = sorted(p.name for p in (self.workspace / "ads/media").iterdir())
        self.assertGreater(len(names), 12)
        for name in names:
            with self.subTest(name[:8]):
                path = self.workspace / "ads/media" / name
                data = path.read_bytes()
                path.unlink()
                self.cold()
                try:
                    self.refresh()
                    self.assertEqual(len(self.data()["ads"]), len(self.first["ads"]))
                finally:
                    path.write_bytes(data)

    def test_A6_the_true_source_brings_everything_back(self):
        for change in ("deleted", "another picture"):
            with self.subTest(change):
                self.setUp()
                boards = len(inside(self.board.read_text("utf8")))
                source = self.source(self.mug_part)
                if change == "deleted":
                    source.unlink()
                else:
                    source.write_bytes(self.denied)
                self.cold()
                self.refresh()
                source.write_bytes(self.true)
                self.refresh()
                self.shows("mug.png", "bowl.png")
                self.same_pictures()
                self.assertFalse(self.data().get("media_gaps"))
                self.assertEqual(len(inside(self.board.read_text("utf8"))), boards)

    def test_A6_control_pages_from_intact_sources_are_the_same_again(self):
        """Without any change there is no warning, also after the thumbnails went."""
        self.cold()
        self.refresh()
        self.same_pictures()
        self.assertFalse(self.data().get("media_gaps"))
        self.shows("mug.png", "bowl.png")
        self.nowhere(self.denied)
        self.assertTrue(
            any(alike(one, self.true) for one in inside(self.board.read_text("utf8")))
        )


class DraftSources(Kept):
    """The same for a new ad that somebody checks against the ads that ran."""

    def setUp(self):
        super().setUp()
        self.scene = self.home / "krug.png"
        image = Image.new("RGB", (400, 500), "#C8D7E1")
        ImageDraw.Draw(image).polygon([(60, 440), (200, 60), (340, 440)], "#5B2A86")
        image.save(self.scene)
        self.name = self.draft(self.scene, permission="yes")
        root = self.workspace / "ads/new"
        self.new = json.loads((root / f"{self.name}.json").read_text("utf8"))["parts"]
        self.kept, self.small = root / "media" / self.new[0]["file"], root / "small"

    def row(self):
        return next(new for new in self.data()["fresh"] if new["id"] == self.name)

    def without_picture(self, *wrong):
        self.refresh()
        self.assertNotIn(self.new[0]["sha256"], list(self.data()["pics"]))
        self.assertIn("Komm vorbei", self.row()["headline"])
        self.gap(self.name, "Entwurf")
        for picture in wrong:
            shown = [raw(one) for one in self.data()["pics"].values()]
            self.assertFalse(any(alike(one, picture) for one in shown))
        self.shows("mug.png", "bowl.png")

    def test_A6_a_draft_whose_picture_is_gone(self):
        for warm in (True, False):
            with self.subTest(warm=warm):
                self.setUp()
                self.kept.unlink()
                if not warm:
                    shutil.rmtree(self.small)
                self.without_picture(self.scene)

    def test_A6_a_draft_with_denied_bytes_under_its_name(self):
        for warm in (True, False):
            with self.subTest(warm=warm):
                self.setUp()
                self.kept.write_bytes(self.denied)
                if not warm:
                    shutil.rmtree(self.small)
                self.without_picture(self.scene, self.denied)

    def forget(self):
        """The kit remembers which pairs it compared. Here it has to look again."""
        (self.workspace / "ads/new/alike.json").unlink(missing_ok=True)

    def check(self, *words):
        try:
            return self.run_kit("check-ad", *words)
        except Exception as problem:
            self.fail(f"It crashed: {type(problem).__name__}: {problem}")

    def test_A6_a_comparison_survives_a_missing_source(self):
        """Of the draft itself, or of one ad that ran. The other ads still count."""
        for where in ("ran", "draft"):
            with self.subTest(where):
                self.setUp()
                gone = self.kept if where == "draft" else self.source(self.mug_part)
                gone.unlink()
                self.forget()
                self.assertEqual(self.check(self.name)["ad"], self.name)
                # Another new ad, which is the picture of Bowl, still finds Bowl.
                copy = self.media / "bowl.png"
                words = ("--headline", "Bol", "--text", "Az su.", "--permission", "yes")
                found = self.check(copy, *words)
                self.assertIn("ad-009", json.dumps(found["closest"]))

    def test_A6_control_a_comparison_finds_the_same_picture(self):
        self.forget()
        self.assertEqual(self.check(self.name)["ad"], self.name)
        words = ("--headline", "Bol", "--text", "Az su.", "--permission", "yes")
        found = self.check(self.media / "bowl.png", *words)
        self.assertIn("ad-009", json.dumps(found["closest"]))

    def test_A6_a_comparison_never_judges_the_wrong_picture(self):
        """A new ad is nearly the picture of Mug. The file of Mug isn't the true one now.

        So nobody can say that no ad looks like it. Mug is still found, or it is named
        as an ad whose look wasn't compared.
        """
        near = self.home / "fast-gleich.png"
        with Image.open(self.media / "mug.png") as picture:
            other = picture.convert("RGB")
        ImageDraw.Draw(other).rectangle((4, 4, 16, 16), fill="#404040")
        other.save(near)
        words = ("--headline", "Tasse", "--text", "Bir akşam.", "--permission", "yes")
        for change in ("another picture", "deleted"):
            with self.subTest(change):
                self.setUp()
                found = self.check(near, *words)
                self.assertIn("ad-007", json.dumps(found["closest"]), "Not even before")
                self.run_kit("check-ad", "--remove", found["ad"])
                source = self.source(self.mug_part)
                source.unlink()
                if change != "deleted":
                    source.write_bytes(self.denied)
                self.forget()
                found = self.check(near, *words)
                said = [found["closest"], found["missing"]["look_of"]]
                said += [found["because"], found["notes"]]
                self.assertRegex(
                    json.dumps(said, ensure_ascii=False), r"ad-007|\bMug\b"
                )


# -------------------------------------------------- A7, real prices in a private brief


class Prices(Example):
    ASKED = "Do I get my USD 38.75 back if I can’t come in 2029?"

    def brief_with_prices(self):
        (name,) = self.make([dict(question=self.ASKED)])
        self.words = dict(
            offer="Your seat is $38.75, clay included.",
            text="Pay USD 38.75 once.\nOur kiln has been warm since 2019.",
        )
        self.approve(name, **self.words)
        return name

    def private_words(self, name):
        self.assertEqual(self.brief(name)["names"]["question"], self.ASKED)
        for key, said in self.words.items():
            self.assertEqual(self.given(name)[key], said)

    def test_A7_control_a_price_and_a_year_survive_every_step(self):
        name = self.brief_with_prices()
        self.private_words(name)
        first = self.brief(name)["finish"]["good"]

        def fewer(row):
            row["Outbound clicks"] = str(int(row["Outbound clicks"] or 0) // 2)

        self.results(fewer)
        self.load("2026-11-05")
        self.assertTrue(self.brief(name)["finish"]["renew"])
        self.run_kit("next-briefs", "--renew", name)
        self.private_words(name)
        now = self.brief(name)
        self.assertEqual(now["status"], "chosen")
        self.assertNotEqual(now["finish"]["good"], first)
        self.assertEqual([row["good"] for row in now["earlier"]], [first])
        ad_import.refresh(self.workspace)  # Close it and open it again.
        self.private_words(name)

    def test_A7_the_prices_are_private_while_sharing_is_on_hold(self):
        """Containment only. This doesn't say that a later export gets them right."""
        name = self.brief_with_prices()
        self.assertEqual(self.private(name)["given"], self.words)
        self.closed(name, ["38.75"])


# ---------------------------------------------- A8, what a recipient could ever receive


class Recipient(TestCase):
    """The narrow renderer, only in memory. It gets permitted words and pictures."""

    REVISION = "entwurf-7c"
    WORDS = dict(
        headline="Zwei Hände, eine Schale",
        text="Bir akşam, bir çark.\nKil bizden.",
        button="Platz sichern",
        offer="Bring a friend: $38.75 for two",
        price="USD 38.75",
        proof="Seit 2019 am Hafen & <immer> offen",
    )

    def texts(self, revision=REVISION, **words):
        return [
            sheets.permit(field, revision, said)
            for field, said in (words or self.WORDS).items()
        ]

    def picture(self, color="#A0522D", revision=REVISION):
        out = io.BytesIO()
        Image.new("RGB", (40, 50), color).save(out, "JPEG")
        data = "data:image/jpeg;base64," + base64.b64encode(out.getvalue()).decode()
        sha = (color.strip("#").lower() * 11)[:64]
        return sheets.permit_picture(revision, sha, data)

    def setUp(self):
        self.assertTrue(hasattr(sheets, "render"), "There is no render() yet")

    def render(self, texts=(), pictures=(), revision=REVISION):
        found = sheets.render(revision, texts, pictures)
        self.assertEqual(set(found), {"text", "page", "name", "missing", "left"})
        return found

    def has(self, found, said):
        """The words are there for a reader, in the text and in the page."""
        page = html.unescape(found["page"])
        return all(line in found["text"] and line in page for line in said.split("\n"))

    def nothing_of(self, found, *secrets):
        for where in ("text", "page", "name"):
            for secret in secrets:
                self.assertNotIn(secret, html.unescape(found[where]), where)

    def test_A8_control_everything_permitted_is_there(self):
        """A renderer that drops everything fails here."""
        one = self.picture()
        found = self.render(self.texts(), [one])
        for field, said in self.WORDS.items():
            with self.subTest(field):
                self.assertTrue(self.has(found, said), said)
        shown = re.findall(r'<img[^>]* src="(.*?)"', found["page"])
        self.assertEqual(shown, [one["data"]])
        self.assertEqual(found["missing"], [])
        self.assertEqual(found["left"], [])

    def test_A8_control_each_field_works_alone_and_has_its_own_label(self):
        seen = {}
        for field in FIELDS:
            found = self.render(self.texts(**{field: "Dienstag"}))
            self.assertTrue(self.has(found, "Dienstag"), field)
            seen[found["text"]] = field
        self.assertEqual(len(seen), len(FIELDS), "Two fields look the same")
        empty = self.render()["missing"]
        self.assertEqual(len(empty), len(set(empty)))
        self.assertGreaterEqual(len(empty), len(FIELDS))
        with_one = self.render(self.texts(price="$38.75"))["missing"]
        self.assertEqual(len(with_one), len(empty) - 1)

    def test_A8_words_stay_words(self):
        page = self.render(self.texts())["page"]
        self.assertNotIn("<immer>", page)
        self.assertIn("&lt;immer&gt;", page)
        for sign in ("<script", "http://", "https://", "<a "):
            self.assertNotIn(sign, page.lower())

    def test_A8_the_file_name_says_nothing(self):
        names = {
            self.render(texts, pictures, revision)["name"]
            for texts, pictures, revision in (
                (self.texts(), [self.picture()], self.REVISION),
                (self.texts(headline="Kostet uns $12.47"), [], self.REVISION),
                ((), (), "brief-031 Nordlicht"),
            )
        }
        self.assertEqual(len(names), 1, names)
        self.assertNotRegex(names.pop(), r"\d|/|\\")

    def test_A8_a_changed_entry_is_not_shown(self):
        """Another field, revision or text, each with the permission from before."""
        for field, said in self.WORDS.items():
            other = "headline" if field != "headline" else "proof"
            (entry,) = self.texts(**{field: said})
            for change in (
                dict(field=other),
                dict(revision="entwurf-8a"),
                dict(text=said + " Interner CPA 39,42 €"),
                dict(text=said.swapcase()),
                dict(seal=""),
                dict(seal=None),
            ):
                with self.subTest(field, change=change):
                    before = self.render([entry])
                    found = self.render([entry | change])
                    self.nothing_of(found, said, (entry | change)["text"])
                    self.assertGreater(len(found["missing"]), len(before["missing"]))

    def test_A8_a_permission_is_for_one_revision(self):
        """Everything was permitted, and then the draft became another one."""
        texts, pictures = self.texts(), [self.picture()]
        self.assertTrue(self.has(self.render(texts), self.WORDS["price"]))
        found = self.render(texts, pictures, "entwurf-8a")
        self.nothing_of(found, *self.WORDS.values(), "38.75", "2019")
        self.assertNotIn("<img", found["page"])

    def test_A8_a_permission_does_not_move_to_other_words(self):
        """Two permitted entries swap their seals. A seal can't come along."""
        first, second = self.texts(headline="Ein Abend", offer="$38.75 für zwei")
        swapped = [first | dict(seal=second["seal"]), second | dict(seal=first["seal"])]
        self.nothing_of(self.render(swapped), "Ein Abend", "38.75")
        bare = {key: first[key] for key in ("field", "revision", "text")}
        try:
            self.nothing_of(self.render([bare]), "Ein Abend")
        except (KeyError, AttributeError) as problem:
            self.fail(f"An entry without a permission crashed it: {problem!r}")

    def test_A8_a_changed_picture_is_not_shown(self):
        one, other = self.picture("#A0522D"), self.picture("#2E8B57")
        self.assertEqual(self.render((), [one, other])["page"].count("<img"), 2)
        for change in (
            dict(data=other["data"]),
            dict(sha256=other["sha256"]),
            dict(revision="entwurf-8a"),
            dict(seal=other["seal"]),
            dict(other, sha256=one["sha256"]),
        ):
            with self.subTest([*change]):
                found = self.render(self.texts(), [one | change])
                self.assertNotIn("<img", found["page"])
                self.assertNotIn("data:image", found["page"])
                self.assertTrue(found["missing"])
                self.assertTrue(self.has(found, self.WORDS["headline"]))

    def test_A8_one_bad_entry_takes_no_good_one_away(self):
        texts = self.texts()
        texts[0] = texts[0] | dict(text="Interne Notiz")
        found = self.render(texts, [self.picture()])
        self.nothing_of(found, "Interne Notiz")
        for field in FIELDS[1:]:
            self.assertTrue(self.has(found, self.WORDS[field]), field)
        self.assertEqual(found["page"].count("<img"), 1)

    def test_A8_an_unknown_field_gets_no_permission(self):
        for field in ("question", "campaign", "why", "next", "", "Headline"):
            with self.subTest(field), self.assertRaises((ValueError, KeyError)):
                sheets.permit(field, self.REVISION, "Nordlicht_TEST_4")

    def test_A8_only_a_picture_can_be_a_picture(self):
        """Nothing that loads from outside, runs or ends the tag early."""
        for data in (
            "https://studio.example/tracker.png",
            "data:text/html;base64,PHNjcmlwdD4=",
            'data:image/jpeg;base64,AAAA"><script>alert(1)</script>',
        ):
            with self.subTest(data):
                try:
                    one = sheets.permit_picture(self.REVISION, "ab" * 32, data)
                    page = self.render((), [one])["page"]
                except ValueError:
                    continue  # Not giving the permission is right too.
                for sign in ("<script", "https://studio", 'src="data:text'):
                    self.assertNotIn(sign, page)

    def test_A8_a_whole_brief_is_no_input(self):
        """A renderer that reads a private object fails here."""
        secrets = ("Nordlicht_TEST_4", "39.42", "Leiser Entwurf", "krug-geheim.png")
        private = dict(
            id="brief-004",
            title="Leiser Entwurf",
            headline="Leiser Entwurf",
            text="Interner CPA USD 39.42",
            names=dict(campaign="Nordlicht_TEST_4"),
            approved=[dict(headline="Leiser Entwurf", text="39.42")],
            file="krug-geheim.png",
        )
        for texts, pictures in (([private], ()), ((), [private]), (private, private)):
            with self.subTest(texts=type(texts).__name__):
                try:
                    found = self.render(texts, pictures)
                except (ValueError, TypeError, KeyError, AttributeError):
                    continue  # A refusal gives nobody anything.
                self.nothing_of(found, *secrets)
        # Private keys next to a permitted text or picture never come along either.
        clean = self.render(self.texts(), [self.picture()])
        note = dict(note="Interner CPA USD 39.42", campaign="Nordlicht_TEST_4")
        note |= dict(file="krug-geheim.png")
        mixed = self.render(
            [entry | note for entry in self.texts()], [self.picture() | note]
        )
        self.nothing_of(mixed, *secrets)
        if not mixed["missing"]:
            self.assertEqual(mixed, clean)

    def test_A8_a_revision_or_a_reason_never_goes_along(self):
        texts = self.texts("brief-031-r4")
        texts[1] = texts[1] | dict(text="Interne Notiz")
        found = self.render(texts, (), "brief-031-r4")
        self.assertTrue(self.has(found, self.WORDS["headline"]))
        self.nothing_of(found, "brief-031", *[r for r in found["left"] if r])


class RecipientAndWorkspace(Pictures):
    """Private changes around the same public inputs. The output stays the same."""

    REVISION = "entwurf-7c"

    def setUp(self):
        self.assertTrue(hasattr(sheets, "render"), "There is no render() yet")
        super().setUp()

    def drafted(self):
        """The public words and what the media layer selects now, both permitted."""
        texts = [
            sheets.permit("headline", self.REVISION, "Zwei Hände, eine Schale"),
            sheets.permit("price", self.REVISION, "USD 38.75"),
        ]
        pictures = [
            sheets.permit_picture(self.REVISION, one["sha256"], one["data"])
            for one in self.selected()[0]
        ]
        return sheets.render(self.REVISION, texts, pictures)

    def names(self):
        change = lambda rows: [
            r | {"Campaign": "Nordlicht_TEST_4", "Ad set": "Alte Kunden"} for r in rows
        ]
        self.edit("ads.csv", change)
        self.load("2026-11-05")

    def costs(self):
        self.results(lambda row: row.update({SPEND: "777.31"}))
        self.load("2026-11-05")

    def approvals(self):
        self.run_kit("next-briefs", "--choose", "brief-002")
        self.approve("brief-002", headline="Nur für uns", offer="$5 off")

    def topic(self):
        """A command keeps a question that is in use. A person can edit it by hand."""
        path = self.workspace / "brand.json"
        brand = json.loads(path.read_text("utf8"))
        brand["needs"]["good_present"] = "Gift? Internal spend was nine hundred."
        path.write_text(json.dumps(brand), encoding="utf8")
        ad_import.refresh(self.workspace)

    def filename(self):
        (self.media / "mug.png").rename(self.media / "kunde-nordlicht-v3.png")
        self.export(MUG, Files="kunde-nordlicht-v3.png")
        shutil.copy(self.media / "kunde-nordlicht-v3.png", self.media / "mug.png")

    def test_A8_private_changes_leave_every_byte_alone(self):
        first = self.drafted()
        self.assertIn("USD 38.75", first["text"])
        self.assertEqual(first["page"].count("<img"), 2)
        for change in (
            self.names,
            self.costs,
            self.approvals,
            self.topic,
            self.filename,
        ):
            with self.subTest(change.__name__):
                self.setUp()
                before = self.page()
                change()
                self.assertNotEqual(self.page(), before, "Nothing changed at all")
                self.assertEqual(self.drafted(), first)

    def test_A8_a_real_withdrawal_takes_the_picture_away(self):
        first = self.drafted()
        self.export(MUG, Permission="no")
        found = self.drafted()
        self.assertEqual(found["page"].count("<img"), 1)
        gone = [raw(uri) for uri in re.findall(r' src="(data:.*?)"', found["page"])]
        self.assertFalse(any(alike(one, self.media / "mug.png") for one in gone))
        self.assertIn("USD 38.75", found["text"])
        self.assertNotEqual(found["page"], first["page"])

    def test_A8_no_command_and_no_page_uses_the_renderer(self):
        """It is only for a later review, so nothing may call it."""
        with patch.object(sheets, "render", side_effect=AssertionError("Called")):
            self.run_kit("next-briefs", "--choose", "brief-002")
            self.approve("brief-002", headline="Zwei Hände", pictures=["ad-007"])
            ad_import.refresh(self.workspace)
            self.closed("brief-002")
        self.lacks(self.page(), '"seal"')


# ------------------------------------------------------------------- D4, the same page


def at(moment):
    """The kit's clock says this moment. The clock of the computer stays alone.

    Every module that imported `datetime` or `date` gets one that knows only this moment,
    so it doesn't matter which function asks for the day.
    """
    now = clock_module.datetime.fromisoformat(moment)

    class Same(type):
        def __instancecheck__(cls, one):
            return isinstance(one, cls.__mro__[1])

    class Moment(clock_module.datetime, metaclass=Same):
        @classmethod
        def now(cls, tz=None):
            return now.astimezone(tz) if tz else now.replace(tzinfo=None)

        @classmethod
        def utcnow(cls):
            return now.replace(tzinfo=None)

    class Day(clock_module.date, metaclass=Same):
        @classmethod
        def today(cls):
            return now.date()

    swaps = []
    for name, module in list(sys.modules.items()):
        if name.startswith("src.creative_signal") or name == "many_ads_page":
            for key, real, fake in (
                ("datetime", clock_module.datetime, Moment),
                ("date", clock_module.date, Day),
            ):
                if getattr(module, key, None) is real:
                    swaps.append(patch.object(module, key, fake))
    return swaps


class AtMoment:
    def __init__(self, moment):
        self.swaps = at(moment)

    def __enter__(self):
        for one in self.swaps:
            one.start()

    def __exit__(self, *_):
        for one in self.swaps:
            one.stop()


def example_page():
    """The program that builds the page people can open, as a module."""
    spec = importlib.util.spec_from_file_location("many_ads_page", EXAMPLE / "page.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["many_ads_page"] = module
    addModuleCleanup(sys.modules.pop, "many_ads_page", None)
    before = list(sys.path)
    spec.loader.exec_module(module)
    sys.path[:] = before
    return module


class SamePage(Example):
    BEFORE, AFTER = "2026-12-26T23:59:40+00:00", "2026-12-27T00:00:20+00:00"
    LATER, EARLIER = "2028-02-29T12:00:00+00:00", "2026-11-20T12:00:00+00:00"

    def built(self, moment):
        page = example_page()
        # The example has one film. Its reader isn't on every computer.
        film_ = patch("src.creative_signal.ad_store.mp4", film)
        with film_, AtMoment(moment):
            return page.page()

    def parts(self, text):
        """The page without the bytes of its pictures. Those differ by computer."""
        start, rest = text.split('id="data">', 1)
        data, end = rest.split("</script>", 1)
        data = json.loads(data)
        return start, dict(data, pics=sorted(data["pics"])), end

    def same(self, one, two):
        """Say only what differs, because the page is long."""
        (start, first, end), (start_2, second, end_2) = self.parts(one), self.parts(two)
        differ = []

        def walk(a, b, place):
            if isinstance(a, dict) and isinstance(b, dict) and a.keys() == b.keys():
                for key in a:
                    walk(a[key], b[key], f"{place}.{key}")
            elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
                for n, pair in enumerate(zip(a, b)):
                    walk(*pair, f"{place}[{n}]")
            elif a != b:
                differ.append((place, str(a)[:60], str(b)[:60]))

        walk(first, second, "")
        self.assertEqual(differ, [])
        self.assertEqual((start, end), (start_2, end_2))

    def test_D4_both_sides_of_midnight_give_one_page(self):
        self.same(self.built(self.BEFORE), self.built(self.AFTER))

    def test_D4_a_later_and_an_earlier_day_give_one_page(self):
        self.same(self.built(self.LATER), self.built(self.EARLIER))

    def test_D4_the_page_in_the_example_is_that_page(self):
        shown = (ROOT / "examples/my-ads.html").read_text(encoding="utf8")
        for moment in (self.AFTER, self.LATER):
            with self.subTest(moment):
                self.same(shown, self.built(moment))

    def test_D4_control_two_builds_at_one_moment_are_equal(self):
        self.same(self.built(self.BEFORE), self.built(self.BEFORE))

    def days_of(self, name="brief-002"):
        """The days that the kit writes when a person works on a brief."""
        self.setUp()
        briefs = self.workspace / "ads/briefs.json"
        briefs.unlink()
        words = ("--briefs", EXAMPLE / "briefs.json", "--assistant", "example")
        self.run_kit("next-briefs", *words)
        self.run_kit("next-briefs", "--choose", name)
        self.approve(name, headline="Bir kase, iki el")
        kept = json.loads(briefs.read_text("utf8"))["briefs"]
        row = next(brief for brief in kept if brief["id"] == name)
        rows = [row["on"], row["decided"], row["finish"]["written"]]
        return {*rows, row["approved"][0]["on"]}

    def test_D4_control_the_kit_itself_uses_the_day_of_now(self):
        """Two injected days, and then the real one, also after the example ran."""
        for day in ("2027-01-15", "2028-02-29"):
            with self.subTest(day), AtMoment(f"{day}T12:00:00+00:00"):
                self.assertEqual(self.days_of(), {day})
        self.built(self.LATER)
        utc = lambda: clock_module.datetime.now(clock_module.timezone.utc)
        before = utc().date().isoformat()
        found = self.days_of()
        self.assertLessEqual(found, {before, utc().date().isoformat()})
        self.assertEqual(ad_import._today(), utc().date().isoformat())
