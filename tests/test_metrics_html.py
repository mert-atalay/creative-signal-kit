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

    def test_summary_and_comparison_bars_use_group_totals(self):
        report = analyze(
            read(ROOT / "examples/driftloom.json"),
            ROOT / "examples/delivery.csv",
            "headline_tactic",
        )
        html = render_metrics(report)
        self.assertIn("USD 8.50", html)
        self.assertIn("USD 6.25", html)
        self.assertIn("USD 10.00", html)
        self.assertIn('width="62.50000%"', html)
        self.assertIn('width="66.66667%"', html)
        self.assertEqual(html.count('width="100.00000%"'), 2)
        self.assertEqual(
            (ROOT / "examples/metrics.html").read_text(encoding="utf8"), html
        )

    def test_ineligible_buckets_remain_in_tables_only(self):
        report = analyze(
            read(ROOT / "examples/driftloom.json"),
            ROOT / "examples/delivery.csv",
            "headline_tactic",
        )
        group = report["scopes"][0]["groups"][1]
        group.update(status="draft_revision", value=None)
        html = render_metrics(report)
        self.assertNotIn("<figure>", html)
        self.assertIn("draft revision", html)
        self.assertIn("420.00", html)

    def test_scope_summary_respects_configured_primary_and_missing_results(self):
        scope = self.report["scopes"][0]
        scope["totals"]["qualified_inquiries"] = None
        scope["totals"]["cost_per_qualified_inquiry"] = None
        scope["primary_result"] = {"metric": "cost_per_inquiry", "value": 4.25}
        summary = (
            render_metrics(self.report)
            .split('<div class="kpis">')[1]
            .split('<div class="box')[0]
        )
        self.assertIn('<div class="kpi">Cost per inquiry<b>USD 4.25</b>', summary)
        self.assertIn("Inquiries<b>140</b>", summary)
        self.assertNotIn("Qualified inquiries", summary)

    def test_zero_is_different_from_an_unavailable_cost(self):
        report = analyze(
            read(ROOT / "examples/driftloom.json"),
            ROOT / "examples/delivery.csv",
            "headline_tactic",
        )
        scope = report["scopes"][0]
        for group in [scope, *scope["groups"]]:
            group["totals"].update(
                qualified_inquiries=0, cost_per_qualified_inquiry=None
            )
        html = render_metrics(report)
        self.assertEqual(html.count('width="0.00000%"'), 2)
        self.assertIn("Cost per qualified inquiry<b>—</b>", html)
        self.assertIn("Qualified inquiries<b>0</b>", html)
        self.assertIn("No recorded result", html)

    def test_small_costs_and_rates_are_distinct_from_zero(self):
        row = self.report["scopes"][0]["totals"]
        row.update(
            outbound_ctr_pct=0.000123, cost_per_qualified_inquiry=0.0007, cpm=3.125
        )
        page = render_metrics(self.report)
        self.assertIn("0.000123%", page)
        self.assertIn("USD 0.0007", page)
        self.assertIn(">3.13<", page)
