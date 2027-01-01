"""Pages speak of ad versions and ad ideas. Files keep their technical field names."""

import re
from html import unescape
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from src.creative_signal.contracts import ROOT, read
from src.creative_signal.metrics import DIMENSIONS
from src.creative_signal.onboard import onboard
from src.creative_signal.review import review
from src.creative_signal.workspace import split_name

PAGES = [
    *sorted((ROOT / "src/creative_signal").glob("*.html")),
    *sorted((ROOT / "src/creative_signal").glob("*.js")),
    *sorted((ROOT / "src/creative_signal").glob("*_html.py")),
    ROOT / "src/creative_signal/watch.py",
    *sorted((ROOT / "examples").rglob("*.html")),
]
INTERNAL = re.compile(r"\b(revisions?|concepts?)\b", re.I)
# The name of one answer about a new ad. The page says next to it what it means.
NAMED = "Distinct concept"
STRING = re.compile(r"'(?:[^'\\\n]|\\.)*'|\"(?:[^\"\\\n]|\\.)*\"|`(?:[^`\\]|\\.)*`")


def shown(page):
    """Text between tags, and the sentences and labels a script can put on screen."""
    text = page.read_text(encoding="utf8")
    if page.suffix == ".html":
        text = re.sub(
            r"<(style|script type)\b.*?</(style|script)>", "", text, flags=re.S
        )
        body = re.sub(r"<script>.*?</script>", "", text, flags=re.S)
        body = re.sub(r"<(pre|code)>.*?</\1>", "", body, flags=re.S)
        yield from re.findall(r">([^<>]*[A-Za-z][^<>]*)<", body)
        yield from re.findall(r'(?:aria-label|placeholder|title|alt)="([^"]+)"', body)
        text = "\n".join(re.findall(r"<script>(.*?)</script>", text, re.S))
    for found in STRING.findall(text):
        found = re.sub(r"\$\{[^}]*\}|\{[^{}]*\}|<code>.*?</code>", " ", found[1:-1])
        if re.search(r"[A-Za-z] |^[A-Z][a-z]+$", found) and "kit.py" not in found:
            yield re.sub(r"<[^>]*>", " ", found)


class PlainWords(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name) / "brand"
        self.answers = read(ROOT / "examples/onboarding.json")

    def page(self, name="index.html", **changes):
        onboard(self.home, {**self.answers, **changes})
        return unescape((self.home / name).read_text(encoding="utf8"))

    def test_pages_name_things_the_way_people_do(self):
        found = [
            f"{page.name}: {text.strip()}"
            for page in PAGES
            for text in shown(page)
            if INTERNAL.search(text.replace(NAMED, ""))
        ]
        self.assertEqual(found, [])

    def test_what_to_fix_in_a_draft_is_in_plain_words(self):
        brand, tax, batch = (
            read(ROOT / name)
            for name in (
                "config/brand.example.json",
                "config/taxonomy.json",
                "examples/driftloom.json",
            )
        )
        for ad in batch["units"]:
            ad["vision"] = None
        found = [
            issue["action"]
            for result in review(brand, tax, batch)["results"]
            for issue in result["issues"]
        ]
        self.assertIn("Label this ad before you compare it with others.", found)
        self.assertEqual([text for text in found if INTERNAL.search(text)], [])

    def test_the_workspace_says_what_it_compares(self):
        self.assertIn(
            "Compare results by ad version.", self.page(report_by=["revision_id"])
        )

    def test_the_place_is_named_once(self):
        page = self.page()
        self.assertIn('<span class="chip">Harbour</span>', page)
        self.assertNotIn("<p>harbour</p>", page.lower())
        self.assertNotIn("<p></p>", page)

    def test_every_comparison_has_a_plain_name(self):
        names = {key: split_name(key) for key in DIMENSIONS}
        self.assertEqual(names["revision_id"], "ad version")
        self.assertEqual(names["concept_id"], "ad idea")
        for key, name in names.items():
            with self.subTest(key):
                self.assertNotRegex(name, r"_|\bid\b|revision|concept|execution")
        self.assertEqual(split_name("need"), "customer question")
        self.assertEqual(split_name("hook_tactic"), "opening tactic")
        self.assertEqual(split_name("voice_style"), "voice style")

    def test_the_form_asks_for_names(self):
        form = self.page("campaign.html")
        self.assertIn("Name for this version<input", form)
        self.assertIn("Ad idea<input", form)

    def test_the_open_decision_says_logo(self):
        page = self.page()
        self.assertIn("Confirm the correct logo.", page)
        self.assertNotIn("local mark", page)
