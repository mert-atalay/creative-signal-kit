"""Mobile-first reviewer reports must preserve evidence and trustworthy scales."""

import base64
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from examples.benchmark.build import build
from src.creative_signal.benchmark import benchmark
from src.creative_signal.benchmark_html import show
from src.creative_signal.context import documents
from src.creative_signal.contracts import ROOT, read


class ReviewPages(TestCase):
    def assert_static(self, page):
        self.assertNotIn("<script", page.lower())
        self.assertNotIn("unsafe-inline", page)
        css = page.split("<style>", 1)[1].split("</style>", 1)[0]
        digest = base64.b64encode(hashlib.sha256(css.encode()).digest()).decode()
        self.assertIn(f"style-src 'sha256-{digest}'", page)

    def test_benchmark_scores_and_trials(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "benchmark"
            build(path)
            result = benchmark(path / "manifest.json")
        page = show(result)
        self.assert_static(page)
        self.assertEqual(
            page, (ROOT / "examples/benchmark.html").read_text(encoding="utf8")
        )
        self.assertIn("<span>Human-supported</span>—</span>", page)
        self.assertIn('width="66.6667"', page)
        self.assertEqual(page.count('<details class="trial">'), 8)
        self.assertEqual(page.count("<li>"), 24)
        self.assertIn("Visible CTA", page)

    def test_context_scope_and_chart(self):
        snapshot = read(ROOT / "examples/context/context.json")
        page = documents(snapshot)["index.html"]
        self.assert_static(page)
        self.assertEqual(
            page, (ROOT / "examples/context/index.html").read_text(encoding="utf8")
        )
        self.assertIn('data-label="Location"', page)
        self.assertIn("1.82%", page)
        self.assertIn("1.24%", page)
        self.assertEqual(page.count('width="100.00000%"'), 1)
        for current in snapshot["suggestions"]:
            current["comparison"].update(reference_value=0, peer_value=0)
            current["question"] = "</p><script>broken</script>"
        revised = documents(snapshot)["index.html"]
        self.assertIn("&lt;script&gt;", revised)
        self.assertNotIn("<script>", revised)
        self.assertEqual(revised.count('width="0.00000%"'), 4)
