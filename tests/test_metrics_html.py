"""Synthetic offline performance views."""

import base64
import hashlib
from unittest import TestCase

from src.creative_signal.contracts import ROOT, read
from src.creative_signal.metrics import analyze
from src.creative_signal.metrics_html import render_metrics


class MetricsHtmlTests(TestCase):
    def setUp(self):
        self.report = analyze(
            read(ROOT / "examples/driftloom.json"),
            ROOT / "examples/delivery.csv",
            "messaging_theme",
        )

    def test_scope_and_weekly_views(self):
        page = render_metrics(self.report)
        for text in (
            "Performance by messaging theme",
            "small_repairs",
            "USD",
            "2026-04-30",
            "595.00",
            "+0.250 pp",
            "1.375%",
            "56,000",
        ):
            self.assertIn(text, page)
        self.assertEqual(page.count("<table>"), 3)
        self.assertNotIn("detail-north", page)

    def test_missing_values_and_scope_separation(self):
        scope = self.report["scopes"][0]
        scope["groups"][0].update(value=None, status="missing_annotation")
        scope["totals"]["qualified_inquiries"] = None
        self.report["scopes"].append(dict(scope, currency="CAD"))
        page = render_metrics(self.report)
        self.assertIn("missing annotation", page)
        self.assertIn("<td>—</td>", page)
        self.assertEqual(page.count("<section>"), 2)
        self.assertIn("Delivery · CAD", page)
        self.assertIn("Delivery · USD", page)

    def test_escaped_inputs_and_pinned_css(self):
        attack = '</style><script>alert("x")</script><img src=x>'
        self.report["split"] = attack
        scope = self.report["scopes"][0]
        scope["groups"][0]["value"] = attack
        scope["account_ref"] = attack
        page = render_metrics(self.report)
        self.assertIn("&lt;script&gt;", page)
        self.assertNotIn("<script", page.lower())
        self.assertNotIn("<img", page.lower())
        self.assertIn("default-src 'none'", page)
        self.assertNotIn("unsafe-inline", page)
        css = page.split("<style>", 1)[1].split("</style>", 1)[0]
        digest = base64.b64encode(hashlib.sha256(css.encode()).digest()).decode()
        self.assertIn(f"style-src 'sha256-{digest}'", page)
