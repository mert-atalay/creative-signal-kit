"""Delivery aggregation on fictional daily rows."""

import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from src.creative_signal.contracts import ROOT, read
from src.creative_signal.metrics import analyze


class MetricsTests(TestCase):
    def setUp(self):
        self.batch = read(ROOT / "examples/driftloom.json")
        self.path = ROOT / "examples/delivery.csv"
        with self.path.open(newline="") as file:
            self.rows = list(csv.DictReader(file))

    def run_rows(self, rows, split="messaging_theme"):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "data.csv"
            with path.open("w", newline="") as file:
                writer = csv.DictWriter(file, fieldnames=list(self.rows[0]))
                writer.writeheader()
                writer.writerows(rows)
            return analyze(self.batch, path, split)

    def test_ratio_of_sums_and_weekly_change(self):
        report = analyze(self.batch, self.path, "messaging_theme")
        json.dumps(report, allow_nan=False)
        (scope,) = report["scopes"]
        (group,) = scope["groups"]
        self.assertEqual(group["value"], "small_repairs")
        self.assertEqual(group["totals"], scope["totals"])
        self.assertEqual(scope["totals"]["spend"], "595.00")
        self.assertEqual(scope["totals"]["cost_per_qualified_inquiry"], 8.5)
        a, b = group["weeks"]
        self.assertEqual(a["totals"]["outbound_ctr_pct"], 1.25)
        self.assertEqual(b["outbound_ctr_change_pp"], 0.25)
        self.assertTrue(b["balanced"])

    def test_partial_or_changed_panel(self):
        for rows in (self.rows[1:], self.rows[:14] + self.rows[14::2]):
            weeks = self.run_rows(rows)["scopes"][0]["groups"][0]["weeks"]
            self.assertIsNone(weeks[-1]["outbound_ctr_change_pp"])

    def test_dimensions_and_carousel(self):
        rows = [dict(self.rows[0], revision_id="sequence"), self.rows[1]]
        for split in (
            "format",
            "location_id",
            "revision_id",
            "placement",
            "headline_tactic",
        ):
            scope = self.run_rows(rows, split)["scopes"][0]
            self.assertEqual(
                sum(g["totals"]["impressions"] for g in scope["groups"]), 4000
            )
        with self.assertRaises(ValueError):
            self.run_rows(rows, "imaginary")

    def test_unknown_revision_and_missing_vision(self):
        self.batch["units"][0]["vision"] = None
        rows = [self.rows[0], dict(self.rows[1], revision_id="private-unmapped")]
        scope = self.run_rows(rows)["scopes"][0]
        self.assertNotIn("private-unmapped", json.dumps(scope))
        self.assertEqual(scope["totals"]["spend"], "42.50")
        self.assertEqual(
            [g["status"] for g in scope["groups"]], ["missing_annotation", "unmatched"]
        )
        self.batch["units"][0]["completeness"] = "dynamic_pool"
        scope = self.run_rows(rows)["scopes"][0]
        self.assertEqual(scope["groups"][0]["status"], "incomplete_revision")

    def test_unavailable_vs_zero(self):
        row = dict(self.rows[0], inquiries="", qualified_inquiries="")
        totals = self.run_rows([row, self.rows[1]])["scopes"][0]["totals"]
        self.assertIsNone(totals["inquiries"])
        self.assertIsNone(totals["cost_per_qualified_inquiry"])
        self.assertEqual(totals["cost_per_outbound_click"], 0.85)
        row.update(
            impressions="0", outbound_clicks="0", inquiries="0", qualified_inquiries="0"
        )
        totals = self.run_rows([row])["scopes"][0]["totals"]
        self.assertEqual(totals["qualified_inquiries"], 0)
        for field in ("outbound_ctr_pct", "cost_per_qualified_inquiry", "cpm"):
            self.assertIsNone(totals[field])

    def test_separate_scopes(self):
        first, second = self.rows[:2]
        for key, value in (
            ("currency", "CAD"),
            ("account_ref", "local"),
            ("platform", "alt"),
            ("objective", "awareness"),
            ("attribution", "one-day"),
            ("data_through", "2026-05-01"),
        ):
            report = self.run_rows([first, dict(second, **{key: value})])
            self.assertEqual(len(report["scopes"]), 2)
            self.assertNotIn("totals", report)

    def test_replays_and_conflicts(self):
        row = self.rows[0]
        result = self.run_rows([row, row])
        self.assertEqual(result["duplicate_rows"], 1)
        self.assertEqual(result["scopes"][0]["totals"]["rows"], 1)
        for changed in (
            dict(spend="1.99"),
            dict(currency="CAD"),
            dict(revision_id="remote"),
        ):
            with self.assertRaises(ValueError):
                self.run_rows([row, dict(row, **changed)])

    def test_reject_invalid_delivery_without_echo(self):
        for key, value in (
            ("day", "2026-02-30"),
            ("data_through", "2020-01-01"),
            ("spend", "-1"),
            ("spend", "NaN"),
            ("currency", "usd"),
            ("workspace_id", "elsewhere"),
            ("account_ref", "=PRIVATE()"),
            ("impressions", "0.1"),
            ("qualified_inquiries", "9"),
        ):
            with self.assertRaises(ValueError) as error:
                self.run_rows([dict(self.rows[0], **{key: value})])
            self.assertNotIn("PRIVATE", str(error.exception))
        with self.assertRaises(ValueError):
            self.run_rows([])
        self.rows[0]["personal_details"] = "private"
        with self.assertRaises(ValueError):
            self.run_rows(self.rows[:1])

    def test_duplicate_batch_revision(self):
        self.batch["units"].append(self.batch["units"][0])
        with self.assertRaises(ValueError):
            analyze(self.batch, self.path, "format")

    def test_unresolved_weeks_do_not_get_a_delta(self):
        rows = [dict(row, revision_id="") for row in self.rows]
        (group,) = self.run_rows(rows)["scopes"][0]["groups"]
        self.assertTrue(group["weeks"][1]["balanced"])
        self.assertIsNone(group["weeks"][1]["outbound_ctr_change_pp"])

    def test_bad_rows_and_encoding(self):
        header = self.path.read_bytes().splitlines()[0] + b"\n"
        with TemporaryDirectory() as directory:
            path = Path(directory) / "bad.csv"
            for row in (b"short", b'"unfinished', b"\xff", b"x," * 20):
                path.write_bytes(header + row)
                with self.assertRaises(ValueError):
                    analyze(self.batch, path, "format")
