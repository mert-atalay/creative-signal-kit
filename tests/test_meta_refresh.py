"""Only simulated provider responses. No credentials or external services."""

import csv
import io
import json
import os
import tempfile
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from src.creative_signal.contracts import ROOT, read
from src.creative_signal.intake import prepare
from src.creative_signal.ledger import snapshot
from src.creative_signal.onboard import onboard
from src.creative_signal.performance_import import import_inbox
from src.creative_signal.workspace import load_workspace
from tools import meta_refresh as job


class MetaRefreshTests(TestCase):
    def setUp(self):
        self.brand_dir = (
            Path(self.enterContext(tempfile.TemporaryDirectory())) / "brand"
        )
        onboard(self.brand_dir, read(ROOT / "examples/onboarding.json"))
        self.brand, self.tax, _, brief, _ = load_workspace(self.brand_dir)
        brief["copy"].update(
            headline="A first class", primary="Look inside the studio."
        )
        self.inventory = prepare(
            self.brand, self.tax, brief, [ROOT / "examples/board/art/frame-0.webp"]
        )
        self.inventory["units"][0]["status"] = "active"
        d = self.brand_dir / "learning"
        self.inbox = d / "inbox"
        self.db = d / "history.sqlite"
        self.path = d / "inventory.json"
        self.inbox.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.inventory))
        self.ad = "98765123"
        self.account = "67890123"
        self.token = "synthetic-key"
        self.auth = self.enterContext(
            patch.dict(
                os.environ, {"META_AD_ID": self.ad, "META_ACCESS_TOKEN": self.token}
            )
        )
        self.clock = self.enterContext(
            patch.object(job, "_today", return_value=date(2025, 2, 3))
        )
        self.get = self.enterContext(patch.object(job.meta, "get_json"))
        self.network = self.enterContext(
            patch("socket.create_connection", side_effect=AssertionError("Network"))
        )
        self.argv = [
            "--workspace",
            str(self.brand_dir),
            "--account-ref",
            "account",
            "--usage",
            "paid-one",
            "--revision",
            "draft-a",
            "--objective",
            "consideration",
            "--currency",
            "USD",
            "--timezone",
            "UTC",
            "--api-version",
            "v99.0",
            "--since",
            "2025-02-01",
            "--valid-until",
            "2025-04-01",
        ]
        self.fetch = ["--fetch", "--confirm-mapping"]

    def responses(self, dates=("2025-02-01", "2025-02-02"), spend="2.30"):
        rows = [
            dict(
                ad_id=self.ad,
                account_id=self.account,
                account_currency="USD",
                date_start=day,
                date_stop=day,
                spend=spend,
                impressions="10",
                outbound_clicks=[dict(action_type="outbound_click", value="1")],
            )
            for day in dates
        ]
        self.get.side_effect = [
            {"data": rows},
            {
                "id": "act_" + self.account,
                "currency": "USD",
                "timezone_name": "Etc/UTC",
            },
        ]

    def call(self, *flags, code=0):
        log = io.StringIO()
        with redirect_stdout(log), redirect_stderr(log):
            result = job.main(self.argv + list(flags))
        self.assertEqual(result, code, log.getvalue())
        for value in [self.ad, self.account, self.token, str(self.brand_dir)]:
            self.assertNotIn(value, log.getvalue())
        if not code:
            return json.loads(log.getvalue())

    def test_preview_is_offline_and_both_flags_required(self):
        with patch.dict(os.environ, {}, clear=True):
            plan = self.call()
            self.assertEqual(plan["days"], 2)
            self.assertFalse(plan["network"])
            self.call("--fetch", code=2)
            self.call("--confirm-mapping", code=2)
            self.call(*self.fetch, code=2)
        self.get.assert_not_called()
        self.assertFalse(list(self.inbox.iterdir()))

    def test_publication_and_later_correction_flow_through_ledger(self):
        self.responses()
        self.assertEqual(self.call(*self.fetch)["status"], "published")
        self.assertEqual(self.call(*self.fetch)["status"], "unchanged")
        self.assertEqual(self.get.call_count, 2)
        (path,) = self.inbox.glob("*.csv")
        with path.open(encoding="utf8", newline="") as f:
            rows = list(csv.DictReader(f))
        for secret in (self.ad, self.account, self.token):
            self.assertNotIn(secret, path.name + path.read_text())
        self.assertEqual(rows[0]["qualified_inquiries"], "")
        self.assertEqual(rows[0]["inquiries"], "")
        self.assertEqual(rows[0]["data_through"], "2025-02-02")

        def sync():
            return import_inbox(self.brand, self.tax, self.db, self.path, self.inbox)

        self.assertEqual(sync()["added"]["delivery"], 2)
        self.clock.return_value = date(2025, 2, 4)
        self.responses(("2025-02-02", "2025-02-03"), "3.00")
        plan = self.call(*self.fetch, "--overlap-days", "1")
        self.assertEqual(plan["since"], "2025-02-02")
        self.assertEqual(sync()["added"]["delivery"], 2)
        self.assertEqual(sync()["added"]["delivery"], 0)
        totals = [
            s["totals"]
            for s in snapshot(self.db, self.brand["workspace_id"], "9999-12-31")[
                "revisions"
            ][0]["scopes"]
        ]
        self.assertEqual(sum(t["rows"] for t in totals), 3)
        self.assertAlmostEqual(sum(float(t["spend"]) for t in totals), 8.3)
        self.assertTrue(all(t["inquiries"] is None for t in totals))

    def test_expiry_invalid_binding_and_outsize_gaps_fail_before_fetch(self):
        for flag, value in [
            ("--valid-until", "2025-02-01"),
            ("--objective", "conversion"),
            ("--since", "2025-02-03"),
            ("--since", "2024-01-01"),
            ("--timezone", "Unknown/Missing"),
            ("--revision", "unknown"),
        ]:
            self.call(*self.fetch, flag, value, code=2)
        self.inventory["units"][0]["status"] = "draft"
        self.path.write_text(json.dumps(self.inventory))
        self.call(*self.fetch, code=2)
        self.get.assert_not_called()

    def test_no_publication_on_currency_error_or_missing_days(self):
        self.responses()
        self.call(*self.fetch, "--currency", "CAD", code=2)
        self.responses(("2025-02-01",))
        self.call(*self.fetch, code=2)
        self.assertFalse(list(self.inbox.iterdir()))

    def test_ad_change_or_altered_prior_export_stops_schedule(self):
        self.responses()
        self.call(*self.fetch)
        self.get.reset_mock()
        self.clock.return_value = date(2025, 2, 4)
        with patch.dict(os.environ, {"META_AD_ID": "2012356"}):
            self.call(*self.fetch, code=2)
        self.call(*self.fetch, "--currency", "CAD", code=2)
        next(self.inbox.glob("*.csv")).write_text("changed")
        self.call(*self.fetch, code=2)
        self.get.assert_not_called()

    def test_no_partial_files_after_publication_failure(self):
        self.responses()
        with patch.object(os, "link", side_effect=OSError(self.token)):
            self.call(*self.fetch, code=2)
        self.assertFalse(list(self.inbox.iterdir()))

    def test_confirmed_date_is_bound_to_cutoff_and_imported_with_campaign(self):
        grouping = [
            "--campaign-id",
            "spring",
            "--adset-id",
            "west",
            "--comparison-group",
            "daily",
        ]
        confirmation = [
            "--confirmed-zero-day",
            "2025-02-02",
            "--zero-through",
            "2025-02-02",
            "--zero-reference",
            "panel-check",
        ]
        plan = self.call(*grouping, *confirmation)
        self.assertEqual(plan["confirmed_zero_days"], ["2025-02-02"])
        self.assertNotIn("panel-check", str(plan))
        self.get.assert_not_called()
        self.responses(("2025-02-01",))
        self.assertEqual(
            self.call(*self.fetch, *grouping, *confirmation)["status"], "published"
        )
        (receipt,) = self.inbox.glob("*.zeros.json")
        self.assertEqual(read(receipt)["reference"], "panel-check")
        result = import_inbox(self.brand, self.tax, self.db, self.path, self.inbox)
        self.assertEqual(result["added"]["delivery"], 2)
        self.assertEqual(result["rejected_files"], 0)
        rows = snapshot(self.db, self.brand["workspace_id"], "9999-12-31")["revisions"][
            0
        ]["scopes"]
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["campaign_id"], "spring")
        self.assertEqual(rows[0]["adset_id"], "west")
        self.assertEqual(rows[0]["comparison_group"], "daily")
        self.clock.return_value = date(2025, 2, 4)
        self.get.reset_mock()
        self.call(*self.fetch, *grouping, *confirmation, code=2)
        self.call(*self.fetch, "--comparison-group", "changed", code=2)
        self.get.assert_not_called()
        self.responses(("2025-02-01", "2025-02-02", "2025-02-03"))
        self.assertEqual(self.call(*self.fetch, *grouping)["status"], "published")
        result = import_inbox(self.brand, self.tax, self.db, self.path, self.inbox)
        self.assertEqual(result["rejected_files"], 0)
        scopes = snapshot(self.db, self.brand["workspace_id"], "9999-12-31")[
            "revisions"
        ][0]["scopes"]
        self.assertEqual(scopes[0]["totals"]["impressions"], 30)

    def test_sparse_refresh_cancels_on_concurrent_binding_change(self):
        self.responses(("2025-02-01",))
        args = [
            "--confirmed-zero-day",
            "2025-02-02",
            "--zero-through",
            "2025-02-02",
            "--zero-reference",
            "review-b",
        ]
        first = job._plan
        checks = []

        def switch(query):
            if checks:
                self.inventory["units"][0]["copy"]["headline"] = "Revised"
                self.path.write_text(json.dumps(self.inventory))
            checks.append(query)
            return first(query)

        with patch.object(job, "_plan", side_effect=switch):
            self.call(*self.fetch, *args, code=2)
        self.assertEqual(len(checks), 2)
        self.assertEqual(list(self.inbox.iterdir()), [])
