"""Protect the short public path and its independently reproducible examples."""

import csv
import re
from collections import defaultdict
from decimal import Decimal
from unittest import TestCase
from urllib.parse import urlsplit

from src.creative_signal.contracts import ROOT, read
from src.creative_signal.onboard import OPTIONAL
from src.creative_signal.workspace import EXTRA
from tests.test_cli_help import ADVANCED, CORE
from tools import front_page
from tools.package_demo import CORE_SKILLS


def totals(path, group):
    counts = defaultdict(lambda: defaultdict(Decimal))
    with path.open(encoding="utf8", newline="") as f:
        for row in csv.DictReader(f):
            if (
                row["day"] < "2026-04-13"
                or row["day"] > "2026-04-26"
                or row["revision_id"] not in {"detail", "field"}
            ):
                continue
            for k in ["outbound_clicks", "qualified_inquiries", "impressions", "spend"]:
                counts[group(row)][k] += Decimal(row[k] or "0")
    return counts


class EntryChecks(TestCase):
    def test_real_demo_numbers_and_reversal(self):
        base = ROOT / "examples/board"
        all_ads = totals(base / "delivery.csv", lambda r: r["revision_id"])

        def ctr(f):
            return round(100 * f["outbound_clicks"] / f["impressions"], 2)

        def cost(row):
            return row["spend"] / row["qualified_inquiries"]

        whole, close = all_ads["field"], all_ads["detail"]
        self.assertEqual([str(ctr(a)) for a in [whole, close]], ["1.76", "1.74"])
        self.assertEqual(
            [str(round(cost(a), 2)) for a in [whole, close]], ["11.91", "8.53"]
        )
        self.assertEqual(round((1 - cost(close) / cost(whole)) * 100), 28)
        rows = totals(
            base / "groups.csv", lambda r: (r["campaign_id"], r["revision_id"])
        )
        for campaign, expected in (
            ("discovery", ["33.60", "21.00"]),
            ("returning", ["12.00", "8.40"]),
        ):
            self.assertEqual(
                [f"{cost(rows[campaign, a]):.2f}" for a in ("field", "detail")],
                expected,
            )
        combined = totals(base / "groups.csv", lambda r: r["revision_id"])
        self.assertEqual(
            [f"{cost(combined[a]):.2f}" for a in ("field", "detail")],
            ["13.77", "16.15"],
        )

    def test_front_page_uses_the_tested_chance_code_and_prompt(self):
        page = (ROOT / "examples/index.html").read_text(encoding="utf8")
        source = (ROOT / "src/creative_signal/chance.js").read_text(encoding="utf8")
        prompt = (ROOT / "examples/vision/prompt.txt").read_text(encoding="utf8")
        self.assertEqual(front_page.render(page, source, prompt), page)

    def test_public_pages_say_who_made_them_and_where_the_code_is(self):
        for name in ("index.html", "flow.html"):
            page = (ROOT / "examples" / name).read_text(encoding="utf8")
            footer = page.split("<footer")[1].split("</footer>")[0]
            with self.subTest(name):
                self.assertIn('href="https://mertatalay.com"', footer)
                self.assertIn("Yigit Mert Atalay", footer)
                self.assertIn(
                    'href="https://github.com/mert-atalay/creative-signal-kit"', footer
                )

    def test_shared_link_has_a_title_and_a_real_picture(self):
        page = (ROOT / "examples/index.html").read_text(encoding="utf8")
        tags = dict(
            re.findall(r'<meta (?:property|name)="([^"]+)" content="([^"]+)">', page)
        )
        home = "https://mert-atalay.github.io/creative-signal-kit/"
        self.assertEqual(tags["og:url"], home)
        self.assertEqual(tags["og:image"], home + "share.png")
        self.assertEqual(tags["twitter:card"], "summary_large_image")
        for key in ("og:title", "og:description", "og:image:alt"):
            self.assertGreater(len(tags[key]), 20, key)
        picture = (ROOT / "examples/share.png").read_bytes()
        self.assertEqual(picture[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(
            [int.from_bytes(picture[i : i + 4], "big") for i in (16, 20)],
            [int(tags["og:image:width"]), int(tags["og:image:height"])],
        )

    def test_first_read_shows_a_decision_before_setup(self):
        readme = (ROOT / "README.md").read_text(encoding="utf8")
        first = readme.split("Try the live demo", 1)[0]
        for words in (
            "fictional",
            "1.76%",
            "1.74%",
            "qualified inquiry",
            "USD 11.91",
            "USD 8.53",
            "too early",
        ):
            self.assertIn(words, first)
        self.assertNotRegex(readme.split("## What you need")[0], r"Hermes|Agentic")
        self.assertIn("docs/always-on.md", readme)
        self.assertIn("docs/levels.md#easy", readme)

    def test_guide_coverage_and_first_screen(self):
        readme = (ROOT / "README.md").read_text(encoding="utf8")
        self.assertLess(len(readme.splitlines()), 100)
        first = "\n".join(readme.splitlines()[:35])
        for text in [
            "Try the live demo",
            "five core Markdown skills",
            "docs/first-campaign.md",
            "docs/walkthrough.gif",
        ]:
            self.assertIn(text, first)
        self.assertNotIn("watch.md", readme)
        self.assertIn("docs/index.md", readme)
        self.assertIn("never sends those labels to Meta", readme)
        docs = ROOT / "docs"
        index = (docs / "index.md").read_text(encoding="utf8")
        targets = {urlsplit(s).path for s in re.findall(r"\]\(([^)]+)\)", index)}
        for path in docs.rglob("*.md"):
            if path.name != "index.md":
                self.assertIn(path.relative_to(docs).as_posix(), targets)
        menu = (
            (ROOT / "skills/README.md")
            .read_text(encoding="utf8")
            .split("## Five core skills")[1]
            .split("## ")[0]
        )
        self.assertEqual(
            set(re.findall(r"\]\(([a-z-]+)/SKILL.md\)", menu)), set(CORE_SKILLS)
        )

    def test_the_guides_cover_every_command_and_every_answer(self):
        guides = "\n".join(
            path.read_text(encoding="utf8") for path in (ROOT / "docs").glob("*.md")
        )
        for name in CORE + ADVANCED:
            with self.subTest(command=name):
                self.assertRegex(guides, rf"`{name}\b|kit\.py (?:--\S+ \S+ )*{name}\b")
        setup = (ROOT / "docs/onboarding.md").read_text(encoding="utf8")
        examples = [
            read(ROOT / "examples" / name)
            for name in ("onboarding.json", "brand-session.json")
        ]
        for key in {*OPTIONAL, *EXTRA, *examples[0], *examples[1]}:
            with self.subTest(answer=key):
                self.assertIn(f"`{key}`", setup)

    def test_people_learn_early_how_meta_results_get_in(self):
        """Own developer access or Meta's connector, each with its limit, or a CSV."""
        page = (ROOT / "examples/index.html").read_text(encoding="utf8")
        readme = (ROOT / "README.md").read_text(encoding="utf8")
        for text in (page, readme):
            text = re.sub(r"<[^>]+>|\]\([^)]*\)|[*\[]", "", text)
            self.assertIn("Meta developer access", text)
            self.assertIn("Load my ads", text)
            self.assertIn("connector (MCP)", text)
            self.assertIn("not every ad account has it yet", text)
        self.assertIn("docs/meta.md", page)
        self.assertIn("docs/meta.md", readme)
        top = (ROOT / "docs/meta.md").read_text(encoding="utf8").split("\n## ")[0]
        for words in ("CSV", "connector (MCP)", "load-ads", "read-only"):
            self.assertIn(words, top)

    def test_logo_has_no_version_that_can_go_stale(self):
        logo = (ROOT / "docs/wordmark.svg").read_text(encoding="utf8")
        self.assertIsNone(re.search(r">[^<]*\bv?\d+\.\d+[^<]*<", logo))

    def test_readme_says_where_to_get_the_kit(self):
        readme = (ROOT / "README.md").read_text(encoding="utf8")
        local = readme.split("## Run locally")[1].split("\n## ")[0]
        self.assertIn("Download ZIP", local)
        self.assertIn("https://docs.astral.sh/uv/getting-started/installation/", local)

    def test_only_the_demo_can_be_deployed(self):
        workflow = (ROOT / ".github/workflows/pages.yml").read_text(encoding="utf8")
        self.assertIn("workflow_dispatch:", workflow)
        self.assertNotIn("pull_request", workflow)
        self.assertIn("github.ref == 'refs/heads/main'", workflow)
        self.assertIn("github.event.repository.private == false", workflow)
        self.assertIn("python tools/package_demo.py dist/demo", workflow)
        self.assertEqual(
            re.findall(r"^\s+path: (.+)$", workflow, re.M), ["dist/demo/site"]
        )
        self.assertNotIn("--refresh-manifest", workflow)
        self.assertNotIn("contents: write", workflow)
        for action in re.findall("uses: (.*)", workflow):
            self.assertRegex(action, "^actions/[-a-z]+@[a-f0-9]{40} ")
