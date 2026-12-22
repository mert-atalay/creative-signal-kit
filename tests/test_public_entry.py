"""Protect the short public path and its independently reproducible examples."""

import csv
import re
from collections import defaultdict
from decimal import Decimal
from unittest import TestCase
from urllib.parse import urlsplit

from src.creative_signal.contracts import ROOT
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
        for campaign, order in (("discovery", [8, 9]), ("returning", [1, 2])):
            self.assertEqual(
                [ctr(rows[campaign, a]) for a in ("field", "detail")], order
            )
        combined = totals(base / "groups.csv", lambda r: r["revision_id"])
        self.assertEqual(
            [str(ctr(combined[a])) for a in ("field", "detail")], ["7.36", "2.64"]
        )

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
