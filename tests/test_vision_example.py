"""The vision agent example is a real reply. Keep the page, prompt and guides true to it."""

import re
from copy import deepcopy
from datetime import datetime
from html import unescape
from unittest import TestCase

from src.creative_signal import gemini, provider
from src.creative_signal.contracts import ROOT, read

# How the page words the kit's values, and which piece of evidence each number marks.
SHOWN = {
    "commuters": "Commuters",
    "direct_address": "Speaks to the reader",
    "person_using_product": "Someone using the product",
    "zero": "None",
    "absent": "None",
    "benefit": "Names a benefit",
}
MARKS = {"1": "e6", "2": "e7", "3": "e3", "4": "e4", "5": "e8", "all": "e1"}
GUIDE = "https://github.com/mert-atalay/creative-signal-kit/blob/main/"
SITE = "https://mert-atalay.github.io/creative-signal-kit/"


def text(name):
    return (ROOT / name).read_text(encoding="utf8")


def words(markup):
    """Visible words. Quotes inside quotes change shape on the page, so treat them alike."""
    plain = unescape(re.sub(r"<[^>]+>", " ", markup))
    plain = re.sub('[‘’“”"]', "'", plain)
    return re.sub(r"\s+", " ", plain).strip()


class Saved:
    def __init__(self, reply):
        self.reply = reply

    def observe(self, **_):
        return {k: deepcopy(self.reply[k]) for k in ("evidence", "segments", "axes")}


class VisionExample(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.brand = read(ROOT / "config/brand.example.json")
        cls.floor = cls.brand["policy"]["minimum_confidence"]
        cls.focus = read(ROOT / "config/focus.json")
        cls.reply = read(ROOT / "examples/vision/bike.json")
        cls.labels = {**cls.reply["axes"], **cls.reply["segments"][0]["tags"]}
        cls.notes = {e["id"]: e for e in cls.reply["evidence"]}
        batch = read(ROOT / "examples/board/batch.json")
        cls.unit = next(u for u in batch["units"] if u["revision_id"] == "bike")
        cls.page = text("examples/index.html")
        cls.section = cls.page.partition('<section class="check vision"')[2]
        cls.section = cls.section.partition("</section>")[0]
        cls.prompt = text("examples/vision/prompt.txt")

    def unsure(self, name):
        sure = self.labels[name]["confidence"]
        return sure is None or sure < self.floor

    def test_the_kit_accepts_the_saved_reply_for_this_exact_picture(self):
        unit = {k: v for k, v in self.unit.items() if k != "vision"}
        checked = provider.annotate_unit(
            unit=unit,
            brand=self.brand,
            taxonomy=self.focus,
            observer=Saved(self.reply),
            media=((ROOT / "examples/board/art/frame-1.webp").read_bytes(),),
            processing_authorized=True,
            **{
                k: self.reply[k]
                for k in ("model_ref", "prompt_version", "observed_at", "locale")
            },
        )
        self.assertEqual(checked, self.reply)
        self.assertEqual(self.reply["source"], "model")
        # The reply is real and stays as it came. Later versions ask for exact words.
        self.assertEqual(self.reply["prompt_version"], "evidence-v4")
        self.assertEqual(gemini.PREVIOUS_PROMPT, "evidence-v13")
        self.assertEqual(gemini.PROMPT_VERSION, "evidence-v14")

    def test_page_shows_the_ad_that_was_read(self):
        ad = self.section.partition('class="ad"')[2].partition('class="rows"')[0]
        copy = re.sub(r'<b class="n">\w+</b>', "", ad)
        for part in ("primary", "headline", "cta"):
            self.assertIn(words(self.unit["copy"][part]), words(copy), part)
        self.assertIn('src="board/art/frame-1.webp"', ad)

    def test_counts_and_date_come_from_the_reply(self):
        held = [name for name in self.labels if self.unsure(name)]
        shown = words(self.section)
        self.assertIn(
            f"It gave {len(self.labels)} labels in all and wasn't sure about {len(held)}.",
            shown,
        )
        self.assertIn(f"leaves those {len(held)} out", shown)
        day = datetime.fromisoformat(self.reply["observed_at"].replace("Z", "+00:00"))
        self.assertIn(f"{day.day} {day:%B %Y}", shown)

    def test_every_answer_quote_and_number_comes_from_the_reply(self):
        rows = self.section.split('<div class="see" data-label="')[1:]
        self.assertEqual(len(rows), 5)
        for row in rows:
            names = row.partition('"')[0].split()
            cited = {i for n in names for i in self.labels[n]["evidence_ids"]}
            with self.subTest(names):
                self.assertEqual(
                    {SHOWN[self.labels[n]["value"]] for n in names},
                    {words(re.search(r"<h3>.*?<span>(.*?)</span>", row)[1])},
                )
                quote = words(re.search(r"<p>“(.*?)”</p>", row)[1])
                self.assertTrue(
                    any(quote in words(self.notes[i]["note"]) for i in cited), quote
                )
                marks = re.findall(r'<b class="n">(\w+)</b>', row)
                self.assertTrue(marks)
                self.assertLessEqual({MARKS[m] for m in marks}, cited)
                self.assertEqual("Not sure" in row, any(self.unsure(n) for n in names))

    def test_boxes_sit_where_the_reply_put_them(self):
        for mark in ("3", "4"):
            left, top, right, bottom = self.notes[MARKS[mark]]["box"]
            inset = " ".join(
                f"{round(100 * n)}%" for n in (top, 1 - right, 1 - bottom, left)
            )
            self.assertIn(f".s{mark}{{inset:{inset}}}", self.page)
            self.assertRegex(
                self.section, rf'<i class="spot s{mark}"[^>]*><b class="n">{mark}</b>'
            )

    def test_prompt_asks_every_short_label_and_offers_the_kits_choices(self):
        fields = {**self.focus["axes"], **self.focus["frames"]}
        asked = re.findall(r"^\d+\. (.*)$", self.prompt, re.M)
        self.assertEqual(len(asked), len(fields))
        self.assertIn(f"these {len(fields)} questions", self.prompt)
        offered = re.findall(r"Pick one: (.*)\.$", self.prompt, re.M)
        self.assertCountEqual(
            offered,
            [
                ", ".join(c.replace("_", " ") for c in choices)
                for choices in fields.values()
                if isinstance(choices, list)
            ],
        )
        self.assertIn(f"under {self.floor:.0%} sure", self.prompt)
        self.assertTrue(self.prompt.endswith("Text:\nHeadline:\nButton:\n"))

    def test_page_and_readme_agree_on_what_people_need(self):
        table = self.page.partition('<section class="need"')[2].partition("</table>")[0]
        page = [
            [words(c) for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", row, re.S)]
            for row in re.findall(r"<tr>(.*?)</tr>", table, re.S)
        ]
        section = text("README.md").partition("## What you need\n")[2]
        section = section.partition("\n## ")[0]
        rows = [r for r in section.splitlines() if r.startswith("|")]
        readme = [
            [
                words(re.sub(r"\[([^\]]+)\]\([^)]+\)|\*\*", r"\1", c))
                for c in row.strip("|").split("|")
            ]
            for row in rows
            if not row.startswith("|---")
        ]
        self.assertEqual(len(page), 7)
        self.assertEqual(page, readme)
        keys = ["No, or a Meta token", *["No"] * 4, "No, or a Gemini key"]
        self.assertEqual([r[2] for r in page[1:]], keys)
        # Both lists lead to the same places, and to the two ways to label.
        rows = [
            r.replace("#two-ways-to-label-your-ads", SITE + "#labels") for r in rows
        ]
        self.assertEqual(
            [
                u.replace("#", SITE + "#", 1) if u.startswith("#") else u
                for u in re.findall(r'href="([^"]+)"', table)
            ],
            [
                u if u.startswith("https:") else GUIDE + u
                for u in re.findall(r"\]\(([^)]+)\)", "\n".join(rows))
            ],
        )

    def test_guides_show_the_picture_and_use_one_name(self):
        picture = (ROOT / "docs/vision-agent.png").read_bytes()
        self.assertEqual(picture[:8], b"\x89PNG\r\n\x1a\n")
        self.assertRegex(
            text("README.md"), r"!\[[^\]]{40,}\]\(docs/vision-agent\.png\)"
        )
        for name in ("docs/vision.md", "docs/assistant-guide.md", "skills/README.md"):
            self.assertIn("](../examples/vision/prompt.txt)", text(name), name)
        for name in (
            "README.md",
            "docs/vision.md",
            "docs/index.md",
            "docs/assistant-guide.md",
            "skills/README.md",
            "examples/flow.html",
        ):
            self.assertIn("vision agent", text(name).lower(), name)
