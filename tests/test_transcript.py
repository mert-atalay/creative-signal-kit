"""Spoken words come from a file, with times that have to be right."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from src.creative_signal.transcript import first_words, parse, spoken

SRT = """1
00:00:00,000 --> 00:00:02,500
Your first bowl
takes one afternoon.

2
00:00:02,500 --> 00:00:05,000
<i>Come</i> by on Sunday.
"""
VTT = """WEBVTT - made up

NOTE
Written by hand

STYLE
::cue { color: red }

intro
00:00.000 --> 00:02.500 align:start
<v Anna>Your first bowl</v> &amp; cup

00:04.000 --> 00:05.000
Come by.
"""


class Transcript(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)

    def read(self, text, kind="srt", ms=6000):
        path = self.home / f"words.{kind}"
        path.write_bytes(text if isinstance(text, bytes) else text.encode("utf8"))
        return parse(path, ms)

    def refused(self, says, *args, **more):
        with self.assertRaisesRegex(ValueError, says):
            self.read(*args, **more)

    def test_each_kind_gives_the_same_words(self):
        rows = self.read(SRT)
        self.assertEqual(
            rows[0],
            dict(start_ms=0, end_ms=2500, text="Your first bowl takes one afternoon."),
        )
        self.assertEqual(rows[1]["text"], "Come by on Sunday.")
        self.assertEqual(self.read("\ufeff" + SRT.replace("\n", "\r\n")), rows)
        web = self.read(VTT, "vtt")
        self.assertEqual([r["start_ms"] for r in web], [0, 4000])
        self.assertEqual(web[0]["text"], "Your first bowl & cup")
        plain = self.read("0:00 Your first bowl\n[0:02.5] Come by.\n", "txt")
        self.assertEqual(
            [(r["start_ms"], r["end_ms"]) for r in plain], [(0, 2500), (2500, 6000)]
        )
        plain = self.read("0:00-0:01 One.\n0:04 – 0:05 Two.\n0:04 Three.", "txt")
        self.assertEqual([r["end_ms"] for r in plain], [1000, 5000, 6000])

    def test_the_first_three_seconds_hold_only_lines_that_start_there(self):
        rows = self.read("0:00 [music]\n0:02 Hello (really).\n0:03 Later.", "txt")
        self.assertEqual(spoken(rows, 3000), "Hello (really).")
        self.assertEqual(first_words(rows), 2000)
        rows = self.read("0:00 [music]\n0:02 (birds)\n0:03 ♪ la la ♪", "txt")
        self.assertEqual(spoken(rows), "")
        self.assertIsNone(first_words(rows))

    def test_broken_times_are_refused_with_their_line(self):
        srt = lambda time: f"1\n{time}\nHello\n"
        for says, text in (
            ("Line 2 .*broken time", srt("00:00:00 --> 00:00:02,000")),
            ("Line 2 .*broken time", srt("00:00:71,000 --> 00:00:72,000")),
            ("Line 2 .*ends before", srt("00:00:03,000 --> 00:00:02,000")),
            ("Line 2 .*more than a time", srt("00:00:00,000 --> 00:00:02,000 x")),
            ("line 1", "Hello\n00:00:00,000 --> 00:00:02,000\nHello\n"),
            ("line 1", "Only words\n"),
            ("no words", "1\n00:00:00,000 --> 00:00:02,000\n"),
            ("empty", "\n\n"),
            (
                "Line 6 .*before the one above",
                srt("00:00:02,000 --> 00:00:03,000")
                + "\n"
                + srt("00:00:01,000 --> 00:00:03,000"),
            ),
        ):
            with self.subTest(text):
                self.refused(says, text)
        for text in ("Hello", "0:00 Hello\nand more", "0:75 Hello", "0:02"):
            with self.subTest(text):
                self.refused("Line [12] of the transcript", text, "txt")
        self.refused("WEBVTT", "00:00.000 --> 00:01.000\nHi", "vtt")
        self.refused(
            "empty line after WEBVTT", "WEBVTT\n00:00.000 --> 00:01.000\nHi", "vtt"
        )

    def test_times_after_the_end_belong_to_another_video(self):
        self.refused("another video", SRT, ms=4000)
        self.refused("another video", "0:00 Hi.\n0:09 Bye.", "txt")
        self.assertTrue(self.read(SRT, ms=4600))  # A last line can hang over a little.

    def test_only_bounded_text_comes_in(self):
        self.refused("UTF-8", b"\xff\xfe\x00")
        self.refused("too long", f"0:00 {'word ' * 400}", "txt")
        self.refused("too many", "\n".join(["0:00 Hi"] * 5001), "txt")
        self.refused("up to 1 MB", "0:00 Hi" + " " * 1_000_000, "txt")
        self.refused(r"\.srt, \.vtt or \.txt", SRT, "doc")

    def test_nobody_can_hide_a_sign_in_the_words(self):
        (row,) = self.read("0:00 Pay\u202e less\u200b\x07 now <b>&lt;b&gt;</b>", "txt")
        self.assertEqual(row["text"], "Pay less now <b>")
