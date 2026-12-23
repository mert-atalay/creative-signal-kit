"""The made-up ads people can try, and the prompt that makes the same folder."""

import csv
import json
import re
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless

import ads_folder as made
from src.creative_signal.ad_folder import AD_COLUMNS, NAMED, RESULT_COLUMNS, read_folder
from src.creative_signal.ad_import import add_ads
from src.creative_signal.ad_store import Store, built, plan
from src.creative_signal.contracts import ROOT, read
from src.creative_signal.onboard import onboard

HERE = ROOT / "examples/many-ads"
PROMPT = (HERE / "connector-prompt.txt").read_text(encoding="utf8")
GUIDE = (ROOT / "docs/many-ads.md").read_text(encoding="utf8")


def prompted(name):
    """The columns the prompt asks an AI app to write for one file."""
    line = re.search(rf"^{re.escape(name)}: (.+)$", PROMPT, re.M)[1]
    return [column.strip() for column in re.split(r",(?![^(]*\))", line)]


class Example(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.workspace = self.home / "brand"
        onboard(self.workspace, read(ROOT / "examples/onboarding.json"))

    @skipUnless(shutil.which("ffprobe"), "Needs ffprobe")
    def test_twelve_ads_with_ten_ready_to_compare(self):
        ads = shutil.copytree(HERE / "my-ads", self.home / "my-ads")
        look = add_ads(self.workspace, ads)
        self.assertEqual((look["ads"], look["ready"]), (12, 10))
        done = add_ads(self.workspace, ads, confirm=look["confirmation"])
        self.assertEqual((done["ready"], done["to_fix"]), (10, 2))
        self.assertTrue((self.workspace / "ads/board.html").is_file())
        page = (self.workspace / "ads/index.html").read_text(encoding="utf8")
        for words in (
            "Video",
            "2 of 3 cards",
            "from 2026-10-19 · 13 days",
            "an empty cell",
        ):
            self.assertIn(words, page)

    def test_the_prompt_asks_for_columns_the_kit_reads(self):
        for name, known in (("ads.csv", AD_COLUMNS), ("results.csv", RESULT_COLUMNS)):
            titles = {title for titles in known.values() for title in titles}
            columns = [re.sub(r" \([A-Z]{3}\)$", "", c) for c in prompted(name)]
            columns = ["Leads" if NAMED.fullmatch(c) else c for c in columns]
            self.assertLessEqual(set(columns), titles)
            self.assertIn("Ad ID", columns)

    def test_the_connector_folder_gives_the_same_ads_as_the_exports(self):
        """Same ads, once under the prompt's names and once under Meta's own."""
        rows = [made.ad(n, Question="", Permission="") for n in (1, 2, 3)]
        rows[2]["Files"] = "c-1.png|c-2.png"
        results = [row for n in (1, 2, 3) for row in made.days(n)]
        meta = {"Headline": "Title", "Post text": "Body", "Files": "Image"}
        columns = prompted("ads.csv")
        batches = []
        for name, head in (("prompt", {}), ("export", meta)):
            folder = made.write(self.home / name, rows, results)
            cells = [[row.get(column, "") for column in columns] for row in rows]
            if name == "export":
                for row in cells:
                    row[0] = "a:" + row[0]
            made.table(folder / "ads.csv", [head.get(c, c) for c in columns], cells)
            made.table(folder / "results.csv", prompted("results.csv"), results)
            brand = read(self.workspace / "brand.json")
            state = plan(
                Store(self.home / "none"),
                read_folder(folder),
                brand,
                today="2026-10-20",
            )
            result = built(state, brand, "2026-10-20")
            batches.append((state.records, result.delivery))
        self.assertEqual(*batches)

    def test_the_prompt_only_reads(self):
        self.assertIn("Don’t create, change, pause or delete anything", PROMPT)
        self.assertIn("leave the cell empty", PROMPT)
        tools = set(re.findall(r"ads_[a-z_]+", PROMPT + GUIDE))
        tools -= {"ads_read", "ads_mcp_management"}  # What the sign-in asks for.
        self.assertTrue(tools)
        for tool in tools:
            self.assertRegex(tool, r"^ads_get_")

    def test_the_guide_shows_the_same_prompt(self):
        self.assertIn(PROMPT.strip(), GUIDE)

    @skipUnless(shutil.which("ffprobe"), "Needs ffprobe")
    def test_the_page_people_open_is_built_from_these_files(self):
        sys.path.insert(0, str(HERE))
        self.addCleanup(sys.path.remove, str(HERE))
        import page

        def parts(text):
            start, rest = text.split('id="data">', 1)
            data, end = rest.split("</script>", 1)
            data = json.loads(data)
            # Pictures get a few other bytes on another computer.
            return start, dict(data, pics=sorted(data["pics"])), end

        shown = (ROOT / "examples/my-ads.html").read_text(encoding="utf8")
        self.assertEqual(
            parts(shown), parts(page.page()), "Run examples/many-ads/page.py"
        )

    def test_the_page_people_open_has_nothing_private(self):
        shown = (ROOT / "examples/my-ads.html").read_text(encoding="utf8")
        data = json.loads(shown.split('id="data">', 1)[1].split("</script>", 1)[0])
        self.assertTrue(data["example"])
        self.assertEqual(data["brand"], "Kilnleaf Studio")
        data["pics"] = {}
        words = re.sub(r"\b[0-9a-f]{64}\b", "", json.dumps(data))
        for private in (
            r"/Users/|/home/|/private/|/tmp/|[A-Z]:\\\\",
            r"(?<![.0-9])[0-9]{14,}",
        ):
            self.assertIsNone(re.search(private, words), private)

    def test_the_example_is_made_up(self):
        with (HERE / "my-ads/ads.csv").open(encoding="utf8", newline="") as file:
            rows = list(csv.DictReader(file))
        self.assertEqual(len({row["Ad ID"] for row in rows}), 12)
        for row in rows:
            self.assertRegex(row["Ad ID"], r"^99000000000[0-9]{3}$")
            self.assertRegex(row["Link"], r"^https://harbour\.kilnleaf\.example/")
