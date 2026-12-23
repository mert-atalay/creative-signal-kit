"""The draft editor is an experiment. A page only has it when someone asks for it."""

import json
import re
import tempfile
from pathlib import Path
from unittest import TestCase

from kit import execute, parser
from src.creative_signal import board, dashboard, portfolio
from src.creative_signal.contracts import ROOT, read
from src.creative_signal.review import review

EDITOR = (
    "Edit as draft",
    "Edit drafts",
    "Edit both drafts",
    "Import edits",
    "Reopen drafts",
    "Download design",
    "#edit-example",
    "studio-body",
    'id="studio"',
    "openStudio",
    "edit-selection",
    "quick-edit",
    "tray-edit",
    "load-design",
    "design-file",
    "drafts-banner",
    "draft-tick",
    "draft_ids",
    "data.design",
    '"design":',
)
EXAMPLES = ("board.html", "board/groups.html", "portfolio.html", "demo.html")


def data(page):
    body = page.split('<script type="application/json" id="snapshot">', 1)[1]
    return json.loads(body.split("</script>", 1)[0])


def found(page):
    return [text for text in EDITOR if text in page]


class OptionalEditor(TestCase):
    def setUp(self):
        self.brand = read(ROOT / "config/brand.example.json")
        self.brand["theme_labels"] = {"daily_carry": "Every day"}
        self.tax = read(ROOT / "config/taxonomy.json")
        self.batch = read(ROOT / "examples/board/batch.json")
        self.csv = ROOT / "examples/board/delivery.csv"
        self.hint = dict(status="ready", summary=["Keep this."], as_of="2026-05-02")

    def pages(self, **options):
        advice = {u["revision_id"]: self.hint for u in self.batch["units"]}
        drafts = read(ROOT / "examples/driftloom.json")
        return {
            "board": board.board(
                self.brand, self.tax, self.batch, self.csv, advice=advice, **options
            ),
            "portfolio": portfolio.render(
                self.brand,
                self.batch,
                portfolio.portfolio(self.brand, self.tax, self.batch),
                advice=advice,
                **options,
            ),
            "review": dashboard.render(
                self.brand,
                drafts,
                review(self.brand, self.tax, drafts),
                advice={"sequence": self.hint},
                **options,
            ),
        }

    def test_pages_have_no_editor_unless_asked(self):
        for name, page in self.pages().items():
            with self.subTest(page=name):
                self.assertEqual(found(page), [])
                self.assertNotIn("Keep this.", page)

    def test_the_experiment_is_whole_when_asked(self):
        for name, page in self.pages(editor=True).items():
            with self.subTest(page=name):
                for text in ("Edit as draft", "Import edits", 'id="studio"'):
                    self.assertIn(text, page)
                self.assertTrue(data(page)["design"]["draft_ids"])
                self.assertIn("Keep this.", page)

    def test_scripts_only_use_elements_on_the_page(self):
        for name, page in self.pages().items():
            with self.subTest(page=name):
                script = page.rsplit("<script>", 1)[1]
                used = set(re.findall(r"(?:\$|byId)\('([\w-]+)'\)", script))
                self.assertTrue(used)
                self.assertEqual(
                    used - set(re.findall(r'\bid="([\w-]+)"', page)), set()
                )

    def test_no_template_marks_are_left(self):
        for options in ({}, {"editor": True}):
            for name, page in self.pages(**options).items():
                with self.subTest(page=name, **options):
                    self.assertNotRegex(page, r"@[\w-]+@|(/\*|<!--) (end )?editor")

    def test_theme_names_stay_without_the_editor(self):
        for name in ("board", "portfolio"):
            with self.subTest(page=name):
                self.assertEqual(
                    data(self.pages()[name])["labels"]["messaging_theme"],
                    {"daily_carry": "Every day"},
                )

    def test_commands_leave_it_out_without_the_flag(self):
        with tempfile.TemporaryDirectory() as tmp:
            for command in ("board", "portfolio"):
                for flags in ([], ["--with-editor"]):
                    with self.subTest(command=command, flags=flags):
                        page = Path(tmp) / f"{command}{len(flags)}.html"
                        execute(
                            parser().parse_args(
                                [command, *flags, "--output", str(page)]
                            )
                        )
                        text = page.read_text(encoding="utf8")
                        self.assertEqual('id="studio"' in text, bool(flags))
                        self.assertEqual(bool(found(text)), bool(flags))

    def test_example_pages_do_not_offer_it(self):
        for name in EXAMPLES:
            with self.subTest(page=name):
                page = (ROOT / "examples" / name).read_text(encoding="utf8")
                self.assertEqual(found(page), [])
        for name in ("index.html", "flow.html"):
            with self.subTest(page=name):
                page = (ROOT / "examples" / name).read_text(encoding="utf8")
                self.assertNotIn("#edit-example", page)
