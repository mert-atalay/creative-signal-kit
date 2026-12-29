"""compare-ads on a folder: what repeats, what changed and one next test, read-only.

All ads are fictional.
"""

import contextlib
import copy
import csv
import hashlib
import html
import io
import json
import os
import re
import subprocess
import sys
import unicodedata
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import ads_folder as made
import kit
import new_case
from PIL import Image, ImageDraw

A, B, C, D, E = "a.png", "b.png", "c.png", "d.png", "e.png"
HOT = "Keeps a litre hot for nine hours. Lid sold separately."
# a and c promise the same with other words. b gives another reason to buy.
FLASK = {
    A: ("Hot tea until the last meeting.", HOT, "See the flask"),
    B: (
        "Pours without a single drip.",
        "The narrow spout stops when you do.",
        "See the spout",
    ),
    C: ("Still steaming at four in the afternoon.", HOT, "See the flask"),
    D: (
        "Fits the holder of every bicycle.",
        "Slim, light and round.",
        "Check the size",
    ),
    E: ("Made from one sheet of steel.", "No seam, nothing to scrub.", "See the steel"),
}
COLUMNS = ("file", "headline", "primary", "button")
FIELDS = ("headline", "text", "button")
SAID = r"(?i)\b(no|not|never|nobody|none|nothing|without|cannot|neither)\b|n['’]t\b"
CODE = re.compile(r"\b(?=[0-9a-f]*\d)[0-9a-f]{8,}\b")
INTERNAL = re.compile(
    r"(?i)\bsha\b|sha-?256|\b(ad|new)-\d{3}\b|one_change|not_known|not_checked|no_match"
    r"|layout_check|same_file|not_listed|next_test"
)


# What the process opened and wrote. Python reports every open here, whoever does it.

LOG = None
WRITES = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC
CHANGES = (
    "os.mkdir os.rename os.remove os.rmdir os.symlink os.link os.chmod os.truncate"
    " os.utime tempfile.mkstemp tempfile.mkdtemp sqlite3.connect"
).split()
NETWORK = "socket.connect socket.getaddrinfo socket.sendto urllib.Request".split()


def _hear(event, args):
    if LOG is None:
        return
    if event == "open" and isinstance(args[0], (str, bytes, os.PathLike)):
        flags = args[2] if isinstance(args[2], int) else 0
        LOG.append(("write" if flags & WRITES else "read", os.fsdecode(args[0])))
    elif event in CHANGES:
        LOG.append(("write", f"{event} {args[0]!r}"))
    elif event in NETWORK:
        LOG.append(("network", event))


sys.addaudithook(_hear)


@contextlib.contextmanager
def listening():
    global LOG
    LOG = heard = []
    try:
        yield heard
    finally:
        LOG = None


def same_name(one, two):
    fold = lambda name: unicodedata.normalize("NFC", Path(name).name).casefold()
    return fold(one) == fold(two)


def snapshot(root):
    """Every name below a folder with its bytes, its time and its rights."""
    found = {}
    for path in (root, *sorted(root.rglob("*"))):
        about = path.lstat()
        if path.is_symlink():
            data = os.readlink(path)
        else:
            data = (
                hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else ""
            )
        found[str(path.relative_to(root))] = (data, about.st_mtime_ns, about.st_mode)
    return found


def card(
    title="Kettle Fern", *, shape="flask", size=(400, 400), hue="#224466", turned=False
):
    """A band with two lines, one drawing and a button. `turned` moves them."""
    wide, high = size
    image = Image.new("RGB", size, "#F3E9D6")
    draw = ImageDraw.Draw(image)
    top = high - 110 if turned else 0
    draw.rectangle((0, top, wide, top + 110), fill=hue)
    draw.text((25, top + 15), title, fill="#FFFFFF", font_size=32)
    draw.text((25, top + 65), "Ready when you are", fill="#FFD27A", font_size=20)
    y = 100 if turned else 125
    if shape == "flask":
        draw.rectangle((160, y, 240, y + 170), fill="#B5533C")
        draw.rectangle((180, y - 10, 220, y), fill="#5A2A1E")
    elif shape == "cup":
        draw.ellipse((110, y, 290, y + 160), fill="#0F7A5A")
    elif shape == "hill":
        draw.polygon([(0, y + 160), (200, y), (400, y + 160)], fill="#E9A04A")
    elif shape == "bars":
        for n in range(0, 400, 80):
            draw.rectangle((n, y, n + 40, y + 160), fill="#763F2D")
    else:
        draw.rectangle((60, y + 30, 340, y + 110), fill="#7A2D76")
    y = 25 if turned else high - 85
    draw.rounded_rectangle((240, y, 375, y + 50), 12, fill=hue)
    draw.text((255, y + 13), "Look inside", fill="#FFFFFF", font_size=18)
    return image


PICTURES = {
    A: card(),
    B: card("One clean pour", shape="cup"),
    C: card("Four o’clock tea", shape="hill"),
    D: card("Ride along", shape="bars"),
    E: card("One sheet", shape="box"),
}


def png(image):
    out = io.BytesIO()
    image.save(out, "PNG")
    return out.getvalue()


PNG = {name: png(image) for name, image in PICTURES.items()}


def visible(text):
    """Markdown as somebody reads it: without the escapes."""
    return html.unescape(re.sub(r"\\([^\w\s])", r"\1", text)).replace("\u200b", "")


def live(text):
    """What Markdown would still act on, without code and escaped signs."""
    out, i = "", 0
    while i < len(text):
        if text[i] == "\\" and re.match(r"[^\w\s]", text[i + 1 : i + 2]):
            i += 2
            continue
        if text[i] == "`":
            run = re.match("`+", text[i:])[0]
            end = re.search(rf"(?<!`){run}(?!`)", text[i + len(run) :])
            i += len(run)
            if end:
                i += end.end()
            continue
        out += text[i]
        i += 1
    return out


def sentences(text):
    return re.split(r"(?<=[.!?])\s+|\n+", visible(text))


class Folder(TestCase):
    """A folder with pictures and copy.csv, and the command on it."""

    maxDiff = None

    def setUp(self):
        place = TemporaryDirectory()
        self.addCleanup(place.cleanup)
        self.home = Path(place.name).resolve()
        self.folder = self.home / "ads"
        self.folder.mkdir()

    # Input

    def table(self, rows, columns=COLUMNS, encoding="utf-8", end="\n"):
        out = io.StringIO(newline="")
        writer = csv.writer(out, lineterminator=end)
        writer.writerows([columns, *rows])
        self.raw(out.getvalue().encode(encoding))

    def raw(self, data):
        (self.folder / "copy.csv").write_bytes(data)

    def draw(self, *names, **pictures):
        for name in names:
            (self.folder / name).write_bytes(PNG[name])

    def put(self, *names, **words):
        """The ads of these files. `a=(headline, text, button)` gives other words."""
        names = names or (A, B, C)
        self.draw(*names)
        self.table([(n, *words.get(n[0], FLASK[n])) for n in names])

    # Commands

    def run_kit(self, *words):
        with contextlib.redirect_stderr(io.StringIO()) as said:
            try:
                args = kit.parser().parse_args(["compare-ads", *map(str, words)])
            except SystemExit:
                self.fail("The command form is missing: " + said.getvalue()[-300:])
            return kit.execute(args)

    def packet(self, *more, folder=None):
        return self.run_kit(folder or self.folder, "--permission", "yes", *more)

    def refused(self, *names, call=None, kind=None):
        """It says why, in its own words, and leaves the folder alone."""
        before = snapshot(self.folder)
        with self.assertRaises(kind or ValueError) as caught:
            (call or self.packet)()
        said = kit.reason(caught.exception)
        if not kind:
            self.assertIs(type(caught.exception), ValueError, "Say it in plain words")
        self.assertGreater(len(said.split()), 2, said)
        for name in names:
            self.assertIn(name, said)
        self.assertEqual(snapshot(self.folder), before)
        return said

    def sound(self, job):
        """What holds for every packet and for every pair of facts."""
        self.assertIs(job["network"], False)
        self.assertIs(job["saved"], False)
        files = [ad["file"] for ad in job["ads"]]
        every = [(x, y) for n, x in enumerate(files) for y in files[n + 1 :]]
        self.assertEqual([(p["left"], p["right"]) for p in job["pairs"]], every)
        ads = {ad["file"]: ad for ad in job["ads"]}
        for pair in job["pairs"]:
            with self.subTest(pair=(pair["left"], pair["right"])):
                self.sound_pair(pair, ads[pair["left"]], ads[pair["right"]])
        return job

    def sound_pair(self, pair, left, right):
        self.assertIn(pair["artwork"], ("same", "near", "new", "unknown"))
        self.assertIn(
            pair["resemblance"], ("same", "alike", "layout", "other", "unknown")
        )
        self.assertTrue(pair["says"].strip())
        layout = pair["layout_check"]
        self.assertIn(layout["state"], ("match", "no_match", "not_checked"))
        if layout["state"] == "not_checked":
            self.assertTrue(layout.get("reason"))
        changed, unknown = pair["changed"], pair["not_known"]
        self.assertLessEqual(set(changed), {"picture", *FIELDS})
        self.assertEqual(len(changed), len(set(changed)))
        self.assertFalse(set(changed) & set(unknown))
        self.assertEqual(set(pair["words"]), set(FIELDS))
        for field, state in pair["words"].items():
            self.assertIn(state, ("same", "new", "unknown"))
            self.assertEqual(field in changed, state == "new", field)
            self.assertEqual(field in unknown, state == "unknown", field)
            gap = field in left["not_known"] or field in right["not_known"]
            self.assertEqual(state == "unknown", gap, field)
        if pair["artwork"] in ("same", "new"):
            self.assertEqual("picture" in changed, pair["artwork"] == "new")
        self.assertIn(pair["one_change"], (True, False, None))
        if pair["one_change"]:
            self.assertEqual(len(changed), 1)
            self.assertFalse(unknown)
            self.assertNotEqual(pair["artwork"], "unknown")

    def pair(self, job, left=A, right=B):
        [found] = [p for p in job["pairs"] if (p["left"], p["right"]) == (left, right)]
        return found

    # The assistant's reply

    def reply(self, job, same=((A, C),), **changes):
        """A good reading. Each ad quotes its own headline, or its picture."""
        ads = []
        for ad in job["ads"]:
            proof = dict(field="headline", quote=ad["headline"])
            if "headline" in ad["not_known"]:
                proof = dict(part=1, detail="A flask on a plain ground")
            ads.append(
                dict(
                    file=ad["file"],
                    promise=f"What {ad['file'][0].upper()} gives: a good drink",
                    evidence=proof,
                    opening="The claim is on top and the drawing below it",
                    terms=[],
                )
            )
        pairs = [
            dict(
                left=p["left"],
                right=p["right"],
                product="same",
                promise="same" if (p["left"], p["right"]) in same else "different",
                layout="same",
                execution="different",
                why="The headlines say what the buyer gets",
            )
            for p in job["pairs"]
        ]
        first = lambda kind: next(
            (
                dict(left=p["left"], right=p["right"])
                for p in pairs
                if p["promise"] == kind
            ),
            None,
        )
        return (
            dict(
                code=job["code"],
                ads=ads,
                pairs=pairs,
                repeat=first("same"),
                contrast=first("different"),
                next_test=dict(
                    file=ads[0]["file"],
                    change="headline",
                    to="Your tea waits for you.",
                    why="It keeps the promise and changes the words only",
                ),
            )
            | changes
        )

    def save(self, reply, name="reply.json"):
        path = self.home / name
        path.write_text(json.dumps(reply, ensure_ascii=False), encoding="utf8")
        return path

    def review(self, reply, *more):
        return self.packet("--review", self.save(reply), *more)

    def not_accepted(self, reply, *names):
        return self.refused(*names, call=lambda: self.review(reply))

    def readings(self, reply, **by_pair):
        """`ab=dict(product="different")` changes the reading of a.png and b.png."""
        for pair in reply["pairs"]:
            pair |= by_pair.get(pair["left"][0] + pair["right"][0], {})
        return reply

    # The answer

    def short(self, answer):
        self.assertIsInstance(answer, str)
        self.assertLessEqual(len(answer.strip("\n").split("\n")), 25, answer)
        self.assertNotRegex(answer, CODE)
        self.assertNotRegex(visible(answer), INTERNAL)
        for said in sentences(answer):
            if re.search(r"(?i)\b(winner|winning|wins|won|best|outperform\w*)\b", said):
                self.assertRegex(said, SAID)
        return visible(answer)


class OldForm(new_case.Base):
    """Two saved IDs with a workspace. These controls are green before and after."""

    def setUp(self):
        super().setUp()
        made.write(self.ads, [made.ad(1), made.ad(2)], made.days(1) + made.days(2))
        self.confirm()

    def test_the_packet_and_the_review_are_as_before(self):
        job = self.run_kit("compare-ads", "ad-001", "ad-002")
        keys = "network saved code instructions left right choices write evidence media_folders"
        self.assertEqual(set(job), set(keys.split()))
        self.assertEqual(
            set(job["write"]), {"code", "promise", "template", "left", "right", "why"}
        )
        self.assertEqual(job["choices"], ("same", "different", "unclear"))
        reply = dict(
            code=job["code"], promise="different", template="unclear", why="Words"
        )
        for side in ("left", "right"):
            reply[side] = dict(field="headline", quote=job[side]["headline"])
        path = self.home / "reply.json"
        path.write_text(json.dumps(reply), encoding="utf8")
        found = self.run_kit("compare-ads", "ad-001", "ad-002", "--review", path)
        keys = (
            "network saved left right assessment tag_message picture shared_layout_detected"
            " decision conflict source note evidence_in_ad"
        )
        self.assertEqual(set(found) - {"layout_check"}, set(keys.split()))
        self.assertEqual(found["assessment"], reply)
        self.assertEqual(found["source"], "Assistant interpretation")

    def test_it_still_needs_a_workspace_and_two_ads(self):
        with self.assertRaisesRegex(
            ValueError, "Use --workspace FOLDER before compare-ads"
        ):
            kit.execute(kit.parser().parse_args(["compare-ads", "ad-001", "ad-002"]))
        with self.assertRaisesRegex(ValueError, "two different ads"):
            self.run_kit("compare-ads", "ad-001", "ad-001")

    def test_the_options_of_the_folder_form_are_refused(self):
        out = self.home / "answer.md"
        for more in (("--permission", "yes"), ("--output", out)):
            with self.subTest(more[0]), self.assertRaises((ValueError, SystemExit)):
                self.run_kit("compare-ads", "ad-001", "ad-002", *more)
        self.assertFalse(out.exists())

    def test_one_id_is_no_pair(self):
        with self.assertRaises((ValueError, OSError, SystemExit)):
            self.run_kit("compare-ads", "ad-001")


class HappyPath(Folder):
    def test_three_ads(self):
        self.put()
        job = self.sound(self.packet())
        keys = (
            "network saved code instructions folder ads same_file pairs write answer"
            " not_listed"
        )
        self.assertLessEqual(set(keys.split()), set(job))
        self.assertEqual(Path(job["folder"]).resolve(), self.folder)
        self.assertTrue(job["instructions"].strip())
        self.assertEqual([ad["file"] for ad in job["ads"]], [A, B, C])
        for ad in job["ads"]:
            self.assertEqual(tuple(ad[k] for k in FIELDS), FLASK[ad["file"]])
            self.assertEqual(ad["not_known"], [])
            self.assertEqual(ad["sha256"], hashlib.sha256(PNG[ad["file"]]).hexdigest())
        self.assertEqual(job["same_file"], [])
        self.assertEqual(job["not_listed"], [])
        self.assertEqual(len(job["pairs"]), 3)
        repeat = self.pair(job, A, C)
        self.assertEqual(
            repeat["words"], dict(headline="new", text="same", button="same")
        )
        self.assertEqual(set(repeat["changed"]), {"picture", "headline"})
        self.assertIs(repeat["one_change"], False)
        other = self.pair(job, A, B)
        self.assertEqual(set(other["changed"]), {"picture", *FIELDS})
        self.assertIs(other["one_change"], False)

    def test_the_shape_of_the_reply_is_there(self):
        self.put()
        job = self.packet()
        self.assertEqual(
            set(job["write"]),
            {"code", "ads", "pairs", "repeat", "contrast", "next_test"},
        )
        self.assertEqual(job["write"]["code"], job["code"])

    def test_without_a_reader_the_answer_is_pending(self):
        self.put()
        said = self.short(self.packet()["answer"])
        for name in (A, B, C):
            self.assertIn(name, said)
        self.assertRegex(
            said, r"(?i)pending|not (been )?(read|judged)|still open|\byet\b"
        )
        claim = r"(?i)\b(same|shared?s?|different|another|repeats?) (a |the )?(\w+ )?promise"
        honest = SAID + r"|(?i:\b(if|whether|which|until|pending|open|needs?|read)\b)"
        honest = honest.replace("(?i)", "(?i:", 1).replace(
            "|n['’]t\\b", "|n['’]t\\b)", 1
        )
        for sentence in sentences(said):
            if re.search(claim, sentence):
                self.assertRegex(sentence, honest)

    def test_four_and_five_ads(self):
        for names, pairs in (((D, B, A, C), 6), ((E, A, D, C, B), 10)):
            with self.subTest(len(names)):
                self.put(*names)
                job = self.sound(self.packet())
                self.assertEqual([ad["file"] for ad in job["ads"]], list(names))
                self.assertEqual(len(job["pairs"]), pairs)
                self.assertEqual(
                    len({frozenset((p["left"], p["right"])) for p in job["pairs"]}),
                    pairs,
                )
                said = self.short(job["answer"])
                for name in names:
                    self.assertIn(name, said)

    def test_two_and_six_ads_are_refused(self):
        for names in ((), (A,), (A, B), (A, B, C, D, E, "f.png")):
            with self.subTest(len(names)):
                for name in names:
                    (self.folder / name).write_bytes(PNG.get(name) or png(card("Six")))
                self.table([(n, *FLASK.get(n, ("Six", "Six", "Six"))) for n in names])
                self.assertRegex(self.refused(), "3.*5|three.*five")

    def test_columns_in_another_order(self):
        self.put()
        rows = [(FLASK[n][2], FLASK[n][1], n, FLASK[n][0]) for n in (A, B, C)]
        self.table(rows, columns=("button", "primary", "file", "headline"))
        for ad in self.packet()["ads"]:
            self.assertEqual(tuple(ad[k] for k in FIELDS), FLASK[ad["file"]])

    def test_pictures_without_a_row_are_listed_and_not_read(self):
        self.put()
        self.draw(D)
        with listening() as heard:
            job = self.packet()
        self.assertEqual(job["not_listed"], [D])
        self.assertFalse([x for x in heard if same_name(x[1], D)])
        self.assertEqual(len(job["ads"]), 3)


class Permission(Folder):
    def opened(self, heard):
        return {Path(name).name for _, name in heard if name.lower().endswith(".png")}

    def test_without_it_no_picture_is_opened(self):
        self.put()
        with listening() as heard:
            said = self.refused_quietly(self.folder)
        self.assertRegex(said, "(?i)permission|right")
        self.assertRegex(said, "(?i)picture|image|ad")
        self.assertEqual(self.opened(heard), set())

    def refused_quietly(self, *words):
        """Without a snapshot, because that opens the files too."""
        with self.assertRaises(ValueError) as caught:
            self.run_kit(*words)
        self.assertIs(type(caught.exception), ValueError)
        return str(caught.exception)

    def test_the_watch_notices_an_opened_picture(self):
        """The control for the tests here: a permitted run is seen opening all three."""
        self.put()
        with listening() as heard:
            self.packet()
        self.assertEqual(self.opened(heard), {A, B, C})

    def test_any_other_word_is_no_permission(self):
        self.put()
        self.packet()
        for word in ("no", "maybe", ""):
            with self.subTest(word), listening() as heard:
                with contextlib.redirect_stderr(io.StringIO()):
                    with self.assertRaises((ValueError, SystemExit)):
                        words = ["compare-ads", str(self.folder), "--permission", word]
                        kit.execute(kit.parser().parse_args(words))
            self.assertEqual(self.opened(heard), set())

    def test_a_review_needs_it_too(self):
        self.put()
        path = self.save(self.reply(self.packet()))
        with listening() as heard:
            self.refused_quietly(self.folder, "--review", path)
        self.assertEqual(self.opened(heard), set())

    def rights(self, *answers):
        self.put()
        rows = [(n, *FLASK[n], word) for n, word in zip((A, B, C), answers)]
        self.table(rows, columns=(*COLUMNS, "permission"))

    def test_no_in_one_row(self):
        for word in ("no", "No", " NO "):
            with self.subTest(word):
                self.rights("yes", word, "yes")
                with listening() as heard:
                    said = self.refused_quietly(self.folder, "--permission", "yes")
                self.assertIn("Row 3", said)
                self.assertIn(B, said)
                self.assertRegex(said, "(?i)permission")
                self.assertNotIn(B, self.opened(heard))

    def test_yes_or_nothing_in_the_column_is_fine(self):
        self.rights("yes", "", "yes")
        self.assertEqual(len(self.packet()["ads"]), 3)


class Rows(Folder):
    def rows(self, *files):
        """b.png is replaced by something else. The other two rows are fine."""
        self.draw(A, C)
        self.table([(A, *FLASK[A]), *((f, *FLASK[B]) for f in files), (C, *FLASK[C])])

    def test_a_missing_picture_and_what_it_may_be_called_now(self):
        self.rows(B)
        self.refused("Row 3", B)
        self.draw(D)
        self.refused("Row 3", B, D)

    def test_two_rows_for_one_file(self):
        self.put()
        self.table([(n, *FLASK[n]) for n in (A, B, C)] + [(A, *FLASK[D])])
        self.refused("Row 5", A)

    def test_a_name_never_leaves_the_folder(self):
        secret = self.home / "secret.png"
        secret.write_bytes(PNG[B])
        (self.folder / "sub").mkdir()
        (self.folder / "sub" / B).write_bytes(PNG[B])
        self.draw(B)
        for name in (
            "../secret.png",
            str(secret),
            f"sub/{B}",
            f"sub\\{B}",
            f"./{B}",
            f"../ads/{B}",
            str(self.folder / B),
            "..\\secret.png",
            "C:\\ads\\secret.png",
        ):
            with self.subTest(name):
                self.rows(name)
                with listening() as heard:
                    with self.assertRaises(ValueError) as caught:
                        self.packet()
                self.assertIs(type(caught.exception), ValueError)
                self.assertIn("Row 3", str(caught.exception))
                self.assertIn(name, str(caught.exception))
                read = {x for _, x in heard}
                self.assertNotIn(str(secret), {str(Path(x).resolve()) for x in read})
                self.assertFalse([x for x in read if "/sub/" in x])

    def test_no_name_at_all(self):
        for name in ("", ".", ".."):
            with self.subTest(name):
                self.rows(name)
                self.refused("Row 3")

    def test_a_folder_that_is_called_like_a_picture(self):
        self.rows(B)
        (self.folder / B).mkdir()
        self.refused("Row 3", B)

    def test_too_many_or_too_few_cells(self):
        self.put()
        head = ",".join(COLUMNS)
        for name, row in (
            ("few", f"{B},One drip,See"),
            ("only the file", B),
            ("many", f"{B},Pours, without a drip,The spout,See"),
            ("an empty one at the end", f"{B},Pours,The spout,See,"),
        ):
            with self.subTest(name):
                lines = [
                    head,
                    f"{A},Hot,Nine hours,See",
                    row,
                    f"{C},Warm,Nine hours,See",
                ]
                self.raw("\n".join([*lines, ""]).encode())
                self.refused("Row 3", B)

    def test_a_missing_column(self):
        for missing in COLUMNS:
            with self.subTest(missing):
                self.draw(A, B, C)
                kept = [n for n, c in enumerate(COLUMNS) if c != missing]
                rows = [[(name, *FLASK[name])[k] for k in kept] for name in (A, B, C)]
                self.table(rows, columns=[COLUMNS[k] for k in kept])
                self.assertRegex(self.refused(), rf"\b{missing}\b")

    def test_all_problems_come_in_one_message(self):
        self.draw(A, C, E)
        (self.folder / C).write_bytes(b"not a picture")
        words = FLASK[B]
        self.table(
            [
                (A, *words, "no"),
                (B, *words, ""),
                (C, *words, ""),
                ("../d.png", *words, ""),
                (E, *words),
            ],
            columns=(*COLUMNS, "permission"),
        )
        names = [f"Row {n}" for n in range(2, 7)]
        said = self.refused(*names, A, B, C, "../d.png", E)
        self.assertNotIn("Row 1", said)

    def test_a_row_is_counted_as_in_a_spreadsheet(self):
        """A line break inside a cell doesn't start another row."""
        self.draw(A, C)
        two = "First line.\nSecond line.\n\nFourth line."
        self.table([(A, "Hot", two, "See"), (B, *FLASK[B]), (C, *FLASK[C])])
        self.refused("Row 3", B)

    def test_no_table_or_no_folder(self):
        self.draw(A, B, C)
        either = (ValueError, OSError)
        self.refused(kind=either)
        self.raw(b"")
        self.refused(kind=either)
        for path in (self.home / "gone", self.folder / A):
            self.refused(call=lambda: self.packet(folder=path), kind=either)

    def test_a_table_that_is_not_utf8(self):
        self.put()
        self.table([(n, "Grüße", "Tee", "Los") for n in (A, B, C)], encoding="latin-1")
        self.refused(kind=ValueError)


class Links(Folder):
    """A link could lead to something that nobody allowed."""

    def not_followed(self, target, *names):
        with listening() as heard:
            with self.assertRaises(ValueError) as caught:
                self.packet()
        self.assertIs(type(caught.exception), ValueError)
        for name in names:
            self.assertIn(name, str(caught.exception))
        self.assertNotIn(str(target), {str(Path(x).resolve()) for _, x in heard})

    def test_a_picture_from_outside(self):
        self.put()
        target = self.home / "elsewhere.png"
        (self.folder / B).rename(target)
        (self.folder / B).symlink_to(target)
        self.not_followed(target, "Row 3", B)

    def test_a_picture_inside_the_folder(self):
        self.put()
        (self.folder / B).rename(self.folder / "real.png")
        (self.folder / B).symlink_to("real.png")
        self.not_followed(self.folder / "real.png", "Row 3", B)

    def test_a_link_to_nothing(self):
        self.put()
        (self.folder / B).unlink()
        (self.folder / B).symlink_to(self.home / "gone.png")
        self.refused("Row 3", B)

    def test_the_table(self):
        self.put()
        target = self.home / "words.csv"
        (self.folder / "copy.csv").rename(target)
        (self.folder / "copy.csv").symlink_to(target)
        self.not_followed(target, "copy.csv")

    def test_the_folder(self):
        self.put()
        link = self.home / "link"
        link.symlink_to(self.folder, target_is_directory=True)
        self.packet()
        self.refused(call=lambda: self.packet(folder=link))


class Words(Folder):
    def test_bom_and_windows_lines(self):
        self.put()
        rows = [(n, *FLASK[n]) for n in (A, B, C)]
        plain = self.packet()["ads"]
        for encoding, end in (
            ("utf-8-sig", "\n"),
            ("utf-8", "\r\n"),
            ("utf-8-sig", "\r\n"),
        ):
            with self.subTest(encoding=encoding, end=end):
                self.table(rows, encoding=encoding, end=end)
                self.assertEqual(self.packet()["ads"], plain)

    def test_quotes_commas_umlauts_and_lines(self):
        words = (
            'Sie sagt: "Heiß, bis 16 Uhr"',
            "Grüße aus Köln, für 5 €.\nZweite Zeile 🫖",
            "Los’ geht’s",
        )
        self.put(a=words)
        job = self.sound(self.packet())
        self.assertEqual(tuple(job["ads"][0][k] for k in FIELDS), words)
        reply = self.reply(job)
        reply["ads"][0]["terms"] = [dict(field="text", quote="für 5 €")]
        said = self.short(self.review(reply)["answer"])
        self.assertIn("Heiß, bis 16 Uhr", said)
        self.assertIn("für 5 €", said)

    def one_file(self, written, listed):
        # A previous spelling can be a separate file on this filesystem.
        self.folder = Path(self.enterContext(TemporaryDirectory(dir=self.home)))
        self.draw(A, C)
        (self.folder / written).write_bytes(PNG[B])
        # The kit normalizes Unicode itself. Only case aliases depend on the disk.
        if (
            unicodedata.normalize("NFC", written)
            != unicodedata.normalize("NFC", listed)
            and not (self.folder / listed).exists()
        ):
            self.skipTest("Here these are two files")
        self.table([(A, *FLASK[A]), (listed, *FLASK[B]), (C, *FLASK[C])])

    def test_the_two_ways_to_write_an_umlaut_in_a_name(self):
        """A Mac and a spreadsheet can write ü with other bytes. It is one name."""
        for written, listed in (("NFD", "NFC"), ("NFC", "NFD")):
            with self.subTest(written):
                names = [
                    unicodedata.normalize(f, "Grün.png") for f in (written, listed)
                ]
                self.one_file(*names)
                job = self.sound(self.packet())
                self.assertEqual(job["not_listed"], [])
                self.assertTrue(same_name(job["ads"][1]["file"], "Grün.png"))
                self.review(self.reply(job))

    def test_two_spellings_are_still_one_file(self):
        for one, two in (
            ("Grün.png", unicodedata.normalize("NFD", "Grün.png")),
            ("green.png", "Green.PNG"),
        ):
            with self.subTest(one):
                self.one_file(one, two)
                rows = [
                    (A, *FLASK[A]),
                    (one, *FLASK[B]),
                    (two, *FLASK[D]),
                    (C, *FLASK[C]),
                ]
                self.table(rows)
                self.refused("Row 4")

    def test_a_name_in_other_letters_is_never_half_matched(self):
        self.one_file("Green.PNG", "green.png")
        try:
            job = self.packet()
        except ValueError as problem:
            self.assertIn("Row 3", str(problem))
            self.assertIn("green.png", str(problem))
        else:
            self.assertEqual(job["not_listed"], [])
            self.assertTrue(same_name(job["ads"][1]["file"], "green.png"))

    def test_capital_letters_that_match(self):
        self.draw(A, C)
        (self.folder / "B.PNG").write_bytes(PNG[B])
        self.table([(A, *FLASK[A]), ("B.PNG", *FLASK[B]), (C, *FLASK[C])])
        self.assertEqual(self.packet()["ads"][1]["file"], "B.PNG")

    def test_an_empty_cell_is_not_known_anywhere(self):
        for n, field in enumerate(FIELDS):
            for blank in ("", "   "):
                with self.subTest(field=field, blank=blank):
                    words = list(FLASK[A])
                    words[n] = blank
                    self.put(a=tuple(words))
                    job = self.sound(self.packet())
                    first = job["ads"][0]
                    self.assertEqual(first["not_known"], [field])
                    self.assertNotRegex(str(first[field]), r"(?i)^\W*(none|no )")
                    for right in (B, C):
                        pair = self.pair(job, A, right)
                        self.assertEqual(pair["words"][field], "unknown")
                        self.assertEqual(pair["not_known"], [field])
                        self.assertNotIn(field, pair["changed"])
                        self.assertIsNot(pair["one_change"], True)
                    self.assertEqual(self.pair(job, B, C)["not_known"], [])
                    shown = {"text": "(post )?text"}.get(field, field)
                    said = self.short(job["answer"])
                    self.assertNotRegex(said, rf"(?i)\bno {shown}\b|\b{field}: none\b")
                    self.assertRegex(said, r"(?i)not known|unknown|empty|blank|missing")

    def test_two_empty_cells_are_not_the_same(self):
        words = (*FLASK[A][:2], "")
        self.put(a=words, c=(*FLASK[C][:2], ""))
        pair = self.pair(self.sound(self.packet()), A, C)
        self.assertEqual(pair["words"]["button"], "unknown")

    def test_none_is_known(self):
        bare = lambda name: (*FLASK[name][:2], "none")
        self.put(a=bare(A), c=bare(C))
        job = self.sound(self.packet())
        self.assertEqual([ad["not_known"] for ad in job["ads"]], [[], [], []])
        self.assertEqual(self.pair(job, A, C)["words"]["button"], "same")
        self.assertEqual(self.pair(job, A, B)["words"]["button"], "new")
        self.assertIn("button", self.pair(job, A, B)["changed"])

    def test_an_empty_cell_after_the_reading(self):
        """Nobody can quote it, and the answer doesn't call the pair a clean test."""
        self.draw(A, B, C)
        (self.folder / C).write_bytes(PNG[A])
        ours = FLASK[A]
        self.table([(A, "", *ours[1:]), (B, *FLASK[B]), (C, *ours)])
        job = self.sound(self.packet())
        for quote in ("", "unknown", "none", ours[0]):
            with self.subTest(quote):
                reply = self.reply(job)
                reply["ads"][0]["evidence"] = dict(field="headline", quote=quote)
                self.not_accepted(reply)
        reply = self.reply(job)
        self.not_accepted(reply)  # Its test changes a headline that nobody knows.
        said = self.review(reply | dict(next_test=None))["answer"]
        for sentence in sentences(said):
            if re.search(r"(?i)\bclean\b", sentence):
                self.assertRegex(sentence, SAID + r"|unknown|open|unclear|empty|blank")


class Pictures(Folder):
    def test_one_picture_under_two_names(self):
        self.put(A, B, C, D)
        (self.folder / C).write_bytes(PNG[A])
        job = self.sound(self.packet())
        self.assertEqual([sorted(group) for group in job["same_file"]], [[A, C]])
        pair = self.pair(job, A, C)
        self.assertEqual((pair["artwork"], pair["resemblance"]), ("same", "same"))
        self.assertEqual(pair["changed"], ["headline"])
        said = self.short(job["answer"])
        self.assertRegex(said, r"(?i)same (file|picture|image|bytes)|identical|reuse")

    def test_two_groups(self):
        self.put(A, B, C, D, E)
        (self.folder / C).write_bytes(PNG[A])
        (self.folder / E).write_bytes(PNG[B])
        found = sorted(sorted(group) for group in self.packet()["same_file"])
        self.assertEqual(found, [[A, C], [B, E]])

    def test_the_same_pixels_saved_again(self):
        self.put()
        PICTURES[A].save(self.folder / C, compress_level=1)
        self.assertNotEqual((self.folder / C).read_bytes(), PNG[A])
        job = self.sound(self.packet())
        self.assertEqual(job["same_file"], [])
        self.assertNotEqual(self.pair(job, A, C)["artwork"], "new")

    def test_what_is_no_static_png(self):
        moving = io.BytesIO()
        PICTURES[A].save(moving, "PNG", save_all=True, append_images=[PICTURES[B]])
        self.assertTrue(Image.open(moving).is_animated)
        files = {
            "moving": moving.getvalue(),
            "cut off": PNG[B][: len(PNG[B]) // 2],
            "empty": b"",
            "words": b"This is a note.",
            "only the first bytes": PNG[B][:8],
        }
        for kind in ("JPEG", "GIF", "WEBP"):
            out = io.BytesIO()
            PICTURES[B].save(out, kind)
            files[kind] = out.getvalue()
        for name, data in files.items():
            with self.subTest(name):
                self.put()
                (self.folder / B).write_bytes(data)
                self.refused("Row 3", B)

    def test_a_jpeg_with_its_own_name(self):
        self.draw(A, C)
        PICTURES[B].save(self.folder / "b.jpg")
        self.table([(A, *FLASK[A]), ("b.jpg", *FLASK[B]), (C, *FLASK[C])])
        self.refused("Row 3", "b.jpg")

    def test_a_picture_that_cannot_be_opened(self):
        self.put()
        path = self.folder / B
        path.chmod(0)
        self.addCleanup(path.chmod, 0o600)
        if os.access(path, os.R_OK):
            self.skipTest("This user can open every file")
        with self.assertRaises(ValueError) as caught:
            self.packet()
        self.assertIn("Row 3", str(caught.exception))
        self.assertIn(B, str(caught.exception))

    def test_another_size(self):
        """Another shape can't be compared for its layout. The words still can."""
        self.put()
        card(size=(400, 711)).save(self.folder / C)
        job = self.sound(self.packet())
        layout = self.pair(job, A, C)["layout_check"]
        self.assertEqual(layout["state"], "not_checked")
        self.assertRegex(layout["reason"], "(?i)shape|size|format")
        self.assertEqual(self.pair(job, A, C)["words"]["text"], "same")
        self.review(self.reply(job))

    def test_the_same_layout_and_another_one(self):
        self.put()
        card(shape="cup", turned=True).save(self.folder / C)
        job = self.sound(self.packet())
        self.assertEqual(self.pair(job, A, B)["layout_check"]["state"], "match")
        self.assertEqual(self.pair(job, A, C)["layout_check"]["state"], "no_match")


class OneChange(Folder):
    """a.png next to c.png, of which the test says what differs."""

    def facts(self, headline=None, text=None, button=None, picture=False, mine=None):
        ours = mine or FLASK[A]
        given = (headline, text, button)
        theirs = tuple(o if g is None else g for o, g in zip(ours, given))
        self.put(a=ours, c=theirs)
        if not picture:
            (self.folder / C).write_bytes(PNG[A])
        pair = self.pair(self.sound(self.packet()), A, C)
        return set(pair["changed"]), pair["one_change"]

    def test_exactly_one(self):
        for field in FIELDS:
            with self.subTest(field):
                self.assertEqual(self.facts(**{field: "New words"}), ({field}, True))
        # A new file can change the subject, the price and the words in it at once.
        self.assertEqual(self.facts(picture=True), ({"picture"}, False))
        self.assertEqual(self.facts(button="none"), ({"button"}, True))

    def test_several_or_none(self):
        self.assertEqual(self.facts(), (set(), False))
        both = self.facts(headline="New words", picture=True)
        self.assertEqual(both, ({"headline", "picture"}, False))
        both = self.facts(headline="New words", text="Others")
        self.assertEqual(both, ({"headline", "text"}, False))

    def test_something_unknown_could_hide_a_second_change(self):
        self.assertEqual(self.facts(headline="New", button=""), ({"headline"}, None))
        self.assertEqual(self.facts(picture=True, text=""), ({"picture"}, None))
        both = (*FLASK[A][:2], "")
        self.assertEqual(self.facts(headline="New", mine=both), ({"headline"}, None))

    def test_two_known_changes_stay_two(self):
        found = self.facts(headline="New", text="Others", button="")
        self.assertEqual(found, ({"headline", "text"}, False))

    def test_only_something_unknown_is_never_one_change(self):
        changed, one = self.facts(button="")
        self.assertEqual(changed, set())
        self.assertIsNot(one, True)


class ReadOnly(Folder):
    def quiet(self, call):
        before = snapshot(self.home)
        with listening() as heard:
            found = call()
        self.assertEqual(snapshot(self.home), before)
        self.assertEqual([x for x in heard if x[0] == "network"], [])
        writes = [x for x in heard if x[0] == "write"]
        writes = [x for x in writes if "__pycache__" not in x[1] and x[1] != os.devnull]
        self.assertEqual(writes, [])
        return found

    def test_the_packet_and_the_review_write_nothing(self):
        self.put()
        job = self.quiet(self.packet)
        path = self.save(self.reply(job))
        self.quiet(lambda: self.packet("--review", path))

    def test_a_refusal_writes_nothing(self):
        self.put()
        (self.folder / B).unlink()

        def call():
            with self.assertRaises(ValueError):
                self.packet()

        self.quiet(call)

    def test_a_folder_that_nobody_can_write_to(self):
        self.put()
        self.folder.chmod(0o500)
        self.addCleanup(self.folder.chmod, 0o700)
        self.assertEqual(len(self.packet()["pairs"]), 3)


class Codes(Folder):
    def code(self, **more):
        return self.packet(**more)["code"]

    def test_the_same_input_gives_the_same_packet(self):
        self.put()
        first = self.packet()
        self.assertEqual(self.packet(), first)
        os.utime(self.folder / A, (1, 1))
        self.assertEqual(self.code(), first["code"])

    def test_the_place_of_the_folder_does_not_count(self):
        self.put()
        first = self.code()
        moved = self.home / "moved"
        self.folder.rename(moved)
        self.folder = moved
        self.assertEqual(self.code(), first)

    def test_every_change_gives_another_code(self):
        self.put()
        job = self.packet()
        path = self.save(self.reply(job))
        self.packet("--review", path)
        seen = {job["code"]}

        def words(name, n, value):
            row = list(FLASK[name])
            row[n] = value
            self.put(**{name[0]: tuple(row)})

        def order(*names):
            self.put()
            self.table([(n, *FLASK[n]) for n in names])

        def bytes_(name, data):
            self.put()
            (self.folder / name).write_bytes(data)

        def renamed():
            self.put()
            (self.folder / B).rename(self.folder / D)
            self.table([(A, *FLASK[A]), (D, *FLASK[B]), (C, *FLASK[C])])

        def swapped():
            bytes_(A, PNG[B])
            (self.folder / B).write_bytes(PNG[A])

        def one_more():
            self.put(A, B, C, D)

        saved = io.BytesIO()
        PICTURES[B].save(saved, "PNG", compress_level=1)
        for name, change in {
            "headline": lambda: words(A, 0, FLASK[A][0] + "!"),
            "one letter in the text": lambda: words(
                B, 1, FLASK[B][1].replace("when", "When")
            ),
            "button": lambda: words(C, 2, "See the lid"),
            "an empty button": lambda: words(C, 2, ""),
            "no button": lambda: words(C, 2, "none"),
            "picture": lambda: bytes_(C, PNG[D]),
            "the same pixels in other bytes": lambda: bytes_(B, saved.getvalue()),
            "swapped pictures": swapped,
            "order": lambda: order(B, A, C),
            "another order": lambda: order(A, C, B),
            "one more ad": one_more,
            "name": renamed,
        }.items():
            with self.subTest(name):
                change()
                code = self.code()
                self.assertNotIn(code, seen)
                seen.add(code)
                self.refused(call=lambda: self.packet("--review", path))
                (self.folder / D).unlink(missing_ok=True)


class GoodReply(Folder):
    def setUp(self):
        super().setUp()
        self.put()

    def test_a_good_one(self):
        job = self.packet()
        reply = self.reply(job)
        found = self.review(reply)
        self.assertIs(found["network"], False)
        self.assertFalse(found["saved"])
        self.assertEqual(found["code"], job["code"])
        self.assertEqual(found["source"], "Assistant interpretation")
        self.assertEqual(found["pairs"], job["pairs"])
        for key in ("ads", "pairs", "repeat", "contrast", "next_test"):
            self.assertEqual(found["assessment"][key], reply[key])
        self.short(found["answer"])

    def test_other_evidence_that_is_fine(self):
        reply = self.reply(self.packet())
        for ad, proof in zip(
            reply["ads"],
            (
                dict(part=1, detail="Steam above the flask"),
                dict(field="text", quote="The narrow spout stops"),
                dict(field="button", quote="See the flask"),
            ),
        ):
            ad["evidence"] = proof
        reply["ads"][0]["terms"] = [
            dict(field="text", quote="Lid sold separately."),
            dict(field="text", quote="nine hours"),
        ]
        self.assertEqual(self.review(reply)["assessment"]["ads"], reply["ads"])

    def test_five_ads(self):
        self.put(A, B, C, D, E)
        found = self.review(self.reply(self.packet()))
        self.assertEqual(len(found["pairs"]), 10)
        self.short(found["answer"])

    def test_no_pair_repeats_a_promise(self):
        found = self.review(self.reply(self.packet(), same=()))
        self.assertIsNone(found["assessment"]["repeat"])
        self.short(found["answer"])

    def test_every_pair_repeats_it(self):
        every = ((A, B), (A, C), (B, C))
        found = self.review(self.reply(self.packet(), same=every))
        self.assertIsNone(found["assessment"]["contrast"])
        self.short(found["answer"])

    def test_every_supported_pair_can_be_named(self):
        reply = self.reply(self.packet(), contrast=dict(left=B, right=C))
        said = visible(self.review(reply)["answer"])
        self.assertIn(B, said)
        self.assertIn(C, said)


class BadReply(Folder):
    """One thing is wrong each time. The untouched reply is accepted."""

    def setUp(self):
        super().setUp()
        self.put()
        self.job = self.packet()
        self.good = self.reply(self.job)
        self.good["ads"][0]["terms"] = [
            dict(field="text", quote="Lid sold separately.")
        ]

    def wrong(self, **cases):
        self.review(self.good)
        for name, change in cases.items():
            with self.subTest(name):
                reply = copy.deepcopy(self.good)
                other = change(reply)
                self.not_accepted(reply if other is None else other)

    def at(self, *path, to=...):
        """Put a value somewhere, or take the key away."""

        def change(reply):
            for key in path[:-1]:
                reply = reply[key]
            if to is ...:
                del reply[path[-1]]
            else:
                reply[path[-1]] = to

        return change

    def test_the_code_and_the_outer_fields(self):
        cases = {f"no {key}": self.at(key) for key in self.good}
        flipped = self.job["code"][:-1] + ("0" if self.job["code"][-1] != "0" else "1")
        self.wrong(
            **cases,
            other_code=self.at("code", to=flipped),
            null_code=self.at("code", to=None),
            code_as_list=self.at("code", to=[self.job["code"]]),
            unknown_field=self.at("winner", to=A),
            as_list=lambda reply: [reply],
            as_text=lambda reply: "same",
            empty=lambda reply: {},
        )

    def test_a_file_that_is_no_reply(self):
        self.review(self.good)
        path = self.home / "broken.json"
        good = json.dumps(self.good)
        for text in ("", "{", "null", good[:-1] + ', "code": "x"}'):
            with self.subTest(text[-20:]):
                path.write_text(text)
                self.refused(
                    call=lambda: self.packet("--review", path), kind=ValueError
                )
        path = self.home / "gone.json"
        self.refused(
            call=lambda: self.packet("--review", path), kind=(ValueError, OSError)
        )

    def test_quotes(self):
        quote = lambda field, words: self.at(
            "ads", 0, "evidence", to=dict(field=field, quote=words)
        )
        mine, text, button = FLASK[A]
        self.wrong(
            changed=quote("headline", "Hot tea until the first meeting."),
            other_letters=quote("headline", mine.upper()),
            of_another_ad=quote("headline", FLASK[B][0]),
            of_another_field=quote("text", mine),
            button_as_text=quote("text", button),
            unknown_field=quote("primary", text),
            field_of_a_list=quote(["headline"], mine),
            empty=quote("headline", ""),
            blank=quote("headline", " "),
            number=quote("headline", 9),
            null=quote("headline", None),
        )

    def test_other_evidence(self):
        proof = lambda value: self.at("ads", 0, "evidence", to=value)
        both = dict(field="headline", quote=FLASK[A][0], part=1, detail="Steam")
        self.wrong(
            missing=self.at("ads", 0, "evidence"),
            null=proof(None),
            text=proof(FLASK[A][0]),
            list=proof([dict(field="headline", quote=FLASK[A][0])]),
            empty=proof({}),
            both=proof(both),
            another_part=proof(dict(part=2, detail="Steam")),
            part_zero=proof(dict(part=0, detail="Steam")),
            part_true=proof(dict(part=True, detail="Steam")),
            part_text=proof(dict(part="1", detail="Steam")),
            no_detail=proof(dict(part=1)),
            empty_detail=proof(dict(part=1, detail="")),
            more=proof(dict(part=1, detail="Steam", sure=0.9)),
        )

    def test_terms(self):
        terms = lambda value: self.at("ads", 0, "terms", to=value)
        self.wrong(
            missing=self.at("ads", 0, "terms"),
            null=terms(None),
            dict=terms(dict(field="text", quote="nine hours")),
            texts=terms(["nine hours"]),
            changed=terms([dict(field="text", quote="ten hours")]),
            of_another_ad=terms([dict(field="text", quote="The narrow spout")]),
            of_another_field=terms([dict(field="headline", quote="nine hours")]),
            second_is_wrong=terms(
                [
                    dict(field="text", quote="nine hours"),
                    dict(field="text", quote="free"),
                ]
            ),
            seen=terms([dict(part=1, detail="Small print")]),
            empty=terms([dict(field="text", quote="")]),
            more=terms([dict(field="text", quote="nine hours", sure=1)]),
        )

    def test_ads(self):
        def twice(reply):
            reply["ads"].append(copy.deepcopy(reply["ads"][0]))

        def instead(reply):
            reply["ads"][1] = copy.deepcopy(reply["ads"][0])

        self.wrong(
            missing=lambda reply: reply["ads"].pop() and None,
            twice=twice,
            instead=instead,
            none=self.at("ads", to=[]),
            null=self.at("ads", to=None),
            dict=self.at("ads", to={}),
            texts=self.at("ads", to=[A, B, C]),
            another_file=self.at("ads", 0, "file", to=D),
            file_in_a_list=self.at("ads", 0, "file", to=[A]),
            unknown_field=self.at("ads", 0, "score", to=5),
            **{
                f"no {key}": self.at("ads", 0, key)
                for key in ("file", "promise", "opening")
            },
            empty_promise=self.at("ads", 0, "promise", to=" "),
            number_promise=self.at("ads", 0, "promise", to=5),
            empty_opening=self.at("ads", 0, "opening", to=""),
            list_opening=self.at("ads", 0, "opening", to=["top"]),
        )

    def test_pairs(self):
        def twice(reply):
            reply["pairs"].append(copy.deepcopy(reply["pairs"][0]))

        def instead(reply):
            reply["pairs"][2] = copy.deepcopy(reply["pairs"][0])

        def turned(reply):
            pair = reply["pairs"][2]
            pair["left"], pair["right"] = pair["right"], pair["left"]

        def also_turned(reply):
            pair = copy.deepcopy(reply["pairs"][2])
            pair["left"], pair["right"] = pair["right"], pair["left"]
            reply["pairs"].append(pair)

        keys = ("left", "right", "product", "promise", "layout", "execution", "why")
        axes = keys[2:6]
        self.wrong(
            missing=lambda reply: reply["pairs"].pop() and None,
            twice=twice,
            instead=instead,
            turned=turned,
            also_turned=also_turned,
            with_itself=self.at("pairs", 2, "right", to=B),
            another_file=self.at("pairs", 2, "right", to=D),
            null=self.at("pairs", to=None),
            texts=self.at("pairs", to=["same"] * 3),
            unknown_field=self.at("pairs", 2, "winner", to=B),
            **{f"no {key}": self.at("pairs", 2, key) for key in keys},
            **{f"{key} maybe": self.at("pairs", 2, key, to="maybe") for key in axes},
            **{f"{key} true": self.at("pairs", 2, key, to=True) for key in axes},
            **{f"{key} list": self.at("pairs", 2, key, to=["same"]) for key in axes},
            **{f"{key} null": self.at("pairs", 2, key, to=None) for key in axes},
            empty_why=self.at("pairs", 2, "why", to=" "),
            number_why=self.at("pairs", 2, "why", to=1),
        )

    def test_the_next_test(self):
        test = self.good["next_test"]
        self.wrong(
            empty=self.at("next_test", to={}),
            two=self.at("next_test", to=[test, test]),
            text=self.at("next_test", to="Try another headline"),
            another_file=self.at("next_test", "file", to=D),
            file_in_a_list=self.at("next_test", "file", to=[A]),
            unknown_field=self.at("next_test", "budget", to=50),
            change_in_a_list=self.at("next_test", "change", to=["headline"]),
            no_part_of_an_ad=self.at("next_test", "change", to="budget"),
            **{f"no {key}": self.at("next_test", key) for key in test},
            **{f"{key} empty": self.at("next_test", key, to="") for key in test},
            **{f"{key} number": self.at("next_test", key, to=3) for key in test},
        )


class RepeatAndContrast(Folder):
    """Both have to stand on the readings of the pairs."""

    def setUp(self):
        super().setUp()
        self.put()
        self.job = self.packet()

    def test_what_the_pairs_do_not_support(self):
        for key, value in (
            ("repeat", dict(left=A, right=B)),
            ("contrast", dict(left=A, right=C)),
            ("repeat", None),
            ("contrast", None),
            ("repeat", dict(left=A)),
            ("repeat", dict(left=A, right=D)),
            ("repeat", dict(left=A, right=A)),
            ("repeat", dict(left=A, right=C, why="It says so")),
            ("contrast", dict(left=[A], right=B)),
            ("repeat", [A, C]),
            ("contrast", "a.png and b.png"),
            ("contrast", False),
        ):
            with self.subTest(key=key, value=value):
                self.not_accepted(self.reply(self.job, **{key: value}))

    def test_null_that_was_not_supported_before(self):
        self.not_accepted(self.reply(self.job, same=(), repeat=dict(left=A, right=C)))
        every = ((A, B), (A, C), (B, C))
        wrong = dict(left=A, right=B)
        self.not_accepted(self.reply(self.job, same=every, contrast=wrong))

    def test_another_product_is_no_contrast(self):
        other = dict(product="different")
        reply = self.readings(self.reply(self.job), ab=other, bc=other)
        self.not_accepted(reply)
        reply["contrast"] = None
        said = self.short(self.review(reply)["answer"])
        about = [s for s in sentences(said) if re.search("(?i)product", s)]
        self.assertTrue(about, said)
        self.assertIn(B, said)
        self.assertRegex(
            said, r"(?i)\b(no|not)\b[^.]{0,40}\bcontrast|product[^.]*\b(no|not)\b"
        )

    def test_another_product_is_no_repeat(self):
        reply = self.readings(self.reply(self.job), ac=dict(product="different"))
        self.not_accepted(reply)
        reply["repeat"] = None
        self.short(self.review(reply)["answer"])

    def test_a_product_that_is_unclear_can_still_count(self):
        open_ = dict(product="unclear")
        reply = self.readings(self.reply(self.job), ab=open_, ac=open_, bc=open_)
        self.review(reply)
        self.not_accepted(reply | dict(repeat=None))
        self.not_accepted(reply | dict(contrast=None))

    def test_a_reading_that_is_unclear_supports_nothing(self):
        open_ = dict.fromkeys(("product", "promise", "layout", "execution"), "unclear")
        reply = self.readings(self.reply(self.job), ab=open_, ac=open_, bc=open_)
        self.not_accepted(reply)
        self.not_accepted(reply | dict(repeat=None))
        self.not_accepted(reply | dict(contrast=None))
        said = self.short(
            self.review(reply | dict(repeat=None, contrast=None))["answer"]
        )
        self.assertRegex(said, r"(?i)\bopen\b|unclear")
        for name in (A, B, C):
            self.assertIn(name, said)

    def test_one_unclear_pair_is_named_as_open(self):
        reply = self.readings(self.reply(self.job), bc=dict(promise="unclear"))
        said = self.short(self.review(reply)["answer"])
        about = [
            line
            for line in said.split("\n")
            if re.search(r"(?i)\bopen\b|unclear", line) and B in line and C in line
        ]
        self.assertTrue(about, said)


class Answer(Folder):
    def answer(self, change=None, **words):
        self.put(**words)
        reply = self.reply(self.packet())
        if change:
            change(reply)
        return self.short(self.review(reply)["answer"])

    def test_what_it_says(self):
        def terms(reply):
            reply["ads"][0]["terms"] = [
                dict(field="text", quote="Lid sold separately.")
            ]
            reply["ads"][2]["evidence"] = dict(part=1, detail="Steam in the last light")

        said = self.answer(terms)
        for words in (
            *(A, B, C),
            FLASK[A][0],
            FLASK[B][0],
            "Steam in the last light",
            "Lid sold separately",
            "Your tea waits for you.",
        ):
            self.assertIn(words, said)
        self.assertRegex(said, "(?i)headline")
        self.assertRegex(said, "(?i)picture|image|artwork")
        self.assertRegex(said, r"(?i)\bresults?\b")
        self.assertRegex(said, r"(?i)winner|\bwon\b|\bbest\b|better")
        self.assertLessEqual(
            len(re.findall(r"(?im)^\W*(next test|test next|one next test)\b", said)), 1
        )

    def test_no_terms_are_made_up(self):
        self.assertNotIn("Lid sold separately", self.answer())

    CLEAN = r"(?i)\bclean\b|one (thing|change)|single|more than one|at once|two things|several"

    def test_two_changes_are_no_clean_test(self):
        said = self.answer()
        self.assertRegex(said, self.CLEAN)
        for sentence in sentences(said):
            if re.search(r"(?i)\bclean\b", sentence):
                self.assertRegex(sentence, SAID)

    def test_one_change_is_a_clean_test(self):
        self.put()
        (self.folder / C).write_bytes(PNG[A])
        job = self.packet()
        self.assertIs(self.pair(job, A, C)["one_change"], True)
        said = self.short(self.review(self.reply(job))["answer"])
        self.assertRegex(said, self.CLEAN)
        self.assertNotRegex(said, r"(?i)(not|n['’]t|no) (a |yet a )?clean")

    def test_two_files_that_only_differ_in_nothing(self):
        """Nothing changed between them, so that is no test at all."""
        self.put(c=FLASK[A])
        (self.folder / C).write_bytes(PNG[A])
        said = self.short(self.review(self.reply(self.packet()))["answer"])
        for sentence in sentences(said):
            if re.search(r"(?i)\bclean\b", sentence):
                self.assertRegex(sentence, SAID)

    def test_long_or_broken_lines_in_the_words_of_an_ad(self):
        lines = "\n".join(f"Line {n} of a very long story." for n in range(60))
        for name, text in (
            ("lines", lines),
            ("windows", lines.replace("\n", "\r\n")),
            ("long", "word " * 4000),
        ):
            with self.subTest(name):
                text = text.strip()
                self.put(a=(FLASK[A][0], text, FLASK[A][2]))
                job = self.packet()
                self.assertEqual(job["ads"][0]["text"], text)
                self.short(job["answer"])
                reply = self.reply(job)
                self.short(self.review(reply)["answer"])
                reply["ads"][0]["evidence"] = dict(field="text", quote=text)
                reply["ads"][0]["terms"] = [dict(field="text", quote=text[:300])] * 12
                self.short_or_refused(reply)

    def short_or_refused(self, reply):
        try:
            found = self.review(reply)
        except ValueError as problem:
            self.assertIs(type(problem), ValueError)
        else:
            self.short(found["answer"])

    def test_long_or_broken_lines_in_the_reply(self):
        self.put(A, B, C, D, E)
        job = self.packet()
        self.review(self.reply(job))
        for name, text in (("lines", "One.\nTwo.\n\n" * 30), ("long", "word " * 5000)):
            for where in ("promise", "opening", "why", "to", "detail"):
                with self.subTest(name, where=where):
                    reply = self.reply(job)
                    for ad in reply["ads"]:
                        if where == "detail":
                            ad["evidence"] = dict(part=1, detail=text)
                        elif where in ad:
                            ad[where] = text
                    for part in (*reply["pairs"], reply["next_test"]):
                        if where in part:
                            part[where] = text
                    self.short_or_refused(reply)

    BAD = (
        "<script>alert(1)</script> <img src=x onerror=y> [Free](https://evil.example)"
        " ![x](https://evil.example/p.png) `<b>out</b>` ``` <i>deep</i>"
        "\n# Injected heading\n\n| a | b |\n<!-- hidden"
    )

    def harmless(self, answer):
        left = live(answer)
        self.assertNotRegex(left, r"<\s*[A-Za-z/!]")
        self.assertNotRegex(left, r"\]\s*\(")
        self.assertNotRegex(left, r"(?m)^\s*[>*+-]?\s*#+\s*Injected")
        self.short(answer)

    def test_markdown_and_html_in_an_ad_stay_words(self):
        self.put(a=(self.BAD, self.BAD, self.BAD), c=(self.BAD, HOT, "See"))
        job = self.packet()
        self.assertEqual(job["ads"][0]["headline"], self.BAD)
        self.harmless(job["answer"])
        reply = self.reply(job)
        reply["ads"][0]["terms"] = [dict(field="text", quote=self.BAD)]
        self.harmless(self.review(reply)["answer"])

    def test_markdown_and_html_in_the_reply_stay_words(self):
        self.put()
        job = self.packet()
        self.review(self.reply(job))
        bad = self.BAD[:240]
        reply = self.reply(job)
        for ad in reply["ads"]:
            ad |= dict(promise=bad, opening=bad, evidence=dict(part=1, detail=bad))
        for pair in reply["pairs"]:
            pair["why"] = bad
        reply["next_test"] |= dict(to=bad, why=bad)
        try:
            found = self.review(reply)
        except ValueError as problem:
            self.assertIs(type(problem), ValueError)
        else:
            self.harmless(found["answer"])

    def test_a_file_name_stays_a_name(self):
        # Include Markdown metacharacters that are legal on every filesystem.
        name = "x_![1](y).png"
        self.draw(A, C)
        (self.folder / name).write_bytes(PNG[B])
        self.table([(A, *FLASK[A]), (name, *FLASK[B]), (C, *FLASK[C])])
        job = self.packet()
        for answer in (job["answer"], self.review(self.reply(job))["answer"]):
            self.harmless(answer)
            self.assertIn(name, visible(answer))

    def test_file_name_with_html_in_both_renderers(self):
        from src.creative_signal import folder_compare

        # Windows cannot create files containing <, > or *. Use a real packet
        # and change only its display names before rendering both answers.
        self.put()
        job = self.packet()
        name = "x<b>_*[1](y).png"
        for row in job["ads"] + job["pairs"]:
            for key in ("file", "left", "right"):
                if row.get(key) == B:
                    row[key] = name
        for lines in (
            folder_compare._files_say(job),
            folder_compare._answer(job, self.reply(job)),
        ):
            answer = "\n".join(lines)
            self.harmless(answer)
            self.assertIn(name, visible(answer))


class Output(Folder):
    def setUp(self):
        super().setUp()
        self.put()
        self.out = self.home / "answer.md"

    def test_it_saves_the_answer_and_nothing_else(self):
        reply = self.save(self.reply(self.packet()))
        for name, more in (("pending", ()), ("read", ("--review", reply))):
            with self.subTest(name):
                out = self.home / f"{name}.md"
                before = snapshot(self.home)
                found = self.packet(*more, "--output", out)
                self.assertEqual(out.read_text("utf8").strip(), found["answer"].strip())
                self.assertEqual(Path(found["saved"]).resolve(), out)
                after = snapshot(self.home)
                self.assertEqual(set(after) - set(before), {out.name})
                for name in before:
                    if name != ".":
                        self.assertEqual(after[name], before[name], name)
                plain = self.packet(*more)
                self.assertEqual(found["answer"], plain["answer"])
                self.assertEqual(found["code"], plain["code"])

    def inside(self, *paths):
        self.packet()
        for path in paths:
            with self.subTest(str(path)):
                self.refused(call=lambda: self.packet("--output", path))

    def test_never_inside_the_folder(self):
        (self.folder / "sub").mkdir()
        (self.home / "other").mkdir()
        self.inside(
            self.folder / "answer.md",
            self.folder / "sub" / "answer.md",
            self.home / "other" / ".." / "ads" / "answer.md",
        )

    def test_never_through_a_link(self):
        link = self.home / "link"
        link.symlink_to(self.folder, target_is_directory=True)
        file = self.home / "file.md"
        file.symlink_to(self.folder / "answer.md")
        self.inside(link / "answer.md", file)

    def test_never_through_other_letters(self):
        other = self.home / "ADS"
        if not other.exists():
            self.skipTest("Here that is another folder")
        self.inside(other / "answer.md")

    def test_never_through_a_relative_path(self):
        before = Path.cwd()
        self.addCleanup(os.chdir, before)
        os.chdir(self.folder)
        self.inside("answer.md", "../ads/answer.md")

    def test_never_over_a_file(self):
        self.out.write_text("Mine")
        link = self.home / "link.md"
        link.symlink_to(self.out)
        for path in (self.out, link):
            with self.subTest(path.name):
                self.refused(call=lambda: self.packet("--output", path))
                self.assertEqual(self.out.read_text(), "Mine")
        self.inside(self.folder / "copy.csv", self.folder / A)

    def test_a_refusal_saves_nothing(self):
        reply = self.save(self.reply(self.packet(), repeat=None))
        self.refused(call=lambda: self.packet("--review", reply, "--output", self.out))
        self.assertFalse(self.out.exists())
        (self.folder / B).unlink()
        self.refused(call=lambda: self.packet("--output", self.out))
        self.assertFalse(self.out.exists())


class Command(Folder):
    """The real command, in an empty home, from another folder."""

    def setUp(self):
        super().setUp()
        self.put()
        for name in ("person", "desk", "tmp"):
            (self.home / name).mkdir()

    def call(self, *words, code=0, cwd="desk"):
        root = Path(kit.__file__).resolve().parent
        done = subprocess.run(
            [
                sys.executable,
                "-B",
                str(root / "kit.py"),
                "compare-ads",
                *map(str, words),
            ],
            cwd=self.home / cwd,
            env=dict(
                HOME=str(self.home / "person"),
                TMPDIR=str(self.home / "tmp"),
                PATH="/usr/bin:/bin",
                PYTHONIOENCODING="utf-8",
                PYTHONDONTWRITEBYTECODE="1",
            ),
            capture_output=True,
            encoding="utf8",
            timeout=50,
        )
        self.assertEqual(done.returncode, code, done.stderr)
        self.assertNotIn("Traceback", done.stderr)
        return done

    def test_from_the_folder_to_the_answer_without_a_trace(self):
        before = snapshot(self.home)
        job = json.loads(self.call(self.folder, "--permission", "yes").stdout)
        self.assertEqual(snapshot(self.home), before)
        self.assertEqual(len(job["pairs"]), 3)
        path = self.save(self.reply(job))
        before = snapshot(self.home)
        words = (self.folder, "--permission", "yes", "--review", path)
        found = json.loads(self.call(*words).stdout)
        self.assertEqual(snapshot(self.home), before)
        self.short(found["answer"])

    def test_a_relative_path(self):
        job = json.loads(self.call("ads", "--permission", "yes", cwd=".").stdout)
        self.assertEqual([ad["file"] for ad in job["ads"]], [A, B, C])

    def no(self, *words, says):
        done = self.call(*words, code=2)
        self.assertEqual(done.stdout, "")
        self.assertIn("Input rejected.", done.stderr)
        self.assertRegex(done.stderr, says)

    def test_no_permission(self):
        self.no(self.folder, says="(?i)permission|right")

    def test_a_missing_picture(self):
        (self.folder / B).unlink()
        self.no(
            self.folder,
            "--permission",
            "yes",
            says=r"Row 3[\s\S]*b\.png|b\.png[\s\S]*Row 3",
        )

    def test_a_reply_for_another_folder(self):
        reply = self.save(self.reply(self.packet(), code="0" * 64))
        self.no(
            self.folder, "--permission", "yes", "--review", reply, says=r"\w+ \w+ \w+"
        )


class OldCommand(Command):
    """A control, green before and after: two IDs without a workspace."""

    test_from_the_folder_to_the_answer_without_a_trace = None
    test_a_relative_path = test_no_permission = None
    test_a_missing_picture = test_a_reply_for_another_folder = None

    def test_two_ids_without_a_workspace(self):
        self.no("ad-001", "ad-002", says="Use --workspace FOLDER before compare-ads")
