"""Offline contract tests. All Meta responses use fabricated identifiers."""

import csv
import io
import json
import os
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlsplit

from src.creative_signal.metrics import analyze
from tools import meta_export as meta

AD, ACCOUNT, TOKEN = "98765123", "67890123", "fake-token-never-send"
FIRST, LAST = "2025-02-01", "2025-02-02"
INFO = {"id": "act_" + ACCOUNT, "currency": "USD", "timezone_name": "Etc/UTC"}


def row(day, **changes):
    record = dict(
        ad_id=AD,
        account_id=ACCOUNT,
        account_currency="USD",
        date_start=day,
        date_stop=day,
        spend="2.30",
        impressions="25",
        outbound_clicks=[{"action_type": "outbound_click", "value": "0"}],
    )
    return {**record, **changes}


def reply(body, status=200):
    result = Mock(status=status)
    result.read.return_value = (
        body if isinstance(body, bytes) else json.dumps(body).encode()
    )
    return result


class MetaTests(TestCase):
    def setUp(self):
        directory = self.enterContext(TemporaryDirectory())
        self.path = Path(directory) / "delivery.csv"
        self.argv = [
            "--api-version",
            "v99.0",
            "--since",
            FIRST,
            "--until",
            LAST,
            "--workspace",
            "demo",
            "--account-ref",
            "store",
            "--usage",
            "unit-one",
            "--revision",
            "control",
            "--objective",
            "traffic",
            "--confirm-mapping",
            "--output",
            str(self.path),
        ]
        self.enterContext(
            patch.dict(os.environ, {"META_AD_ID": AD, "META_ACCESS_TOKEN": TOKEN})
        )
        self.https = self.enterContext(
            patch.object(meta.http.client, "HTTPSConnection")
        )
        self.conn = self.https.return_value

    def run_export(self, *responses, status=2):
        self.https.reset_mock()
        self.conn.getresponse.side_effect = responses
        log = io.StringIO()
        with redirect_stdout(log), redirect_stderr(log):
            self.assertEqual(meta.main(self.argv), status)
        for secret in (AD, ACCOUNT, TOKEN):
            self.assertNotIn(secret, log.getvalue())
        if status and not self.path.exists():
            self.assertEqual(list(self.path.parent.iterdir()), [])
        return log.getvalue()

    def test_delivery_round_trip_and_transport(self):
        actions = [{"action_type": "outbound_click", "value": "2"}]
        body = {
            "data": [row(LAST, outbound_clicks=actions), row(FIRST)],
            "paging": {"cursors": {"after": TOKEN}},
        }
        self.run_export(reply(body), reply(INFO), status=0)
        self.assertEqual(self.https.call_count, 2)
        self.assertEqual(self.conn.close.call_count, 2)
        paths = []
        for call, request in zip(
            self.https.call_args_list, self.conn.request.call_args_list
        ):
            self.assertEqual(call.args, ("graph.facebook.com",))
            self.assertEqual(request.args[0], "GET")
            self.assertEqual(
                request.kwargs["headers"]["Authorization"], "Bearer " + TOKEN
            )
            self.assertNotIn(TOKEN, request.args[1])
            paths.append(urlsplit(request.args[1]))
        self.assertEqual(paths[0].path, f"/v99.0/{AD}/insights")
        self.assertEqual(paths[1].path, f"/v99.0/act_{ACCOUNT}")
        query = parse_qs(paths[0].query)
        self.assertEqual(query["time_increment"], ["1"])
        self.assertEqual(query["level"], ["ad"])
        self.assertEqual(
            json.loads(query["time_range"][0]), {"since": FIRST, "until": LAST}
        )
        text = self.path.read_text()
        for secret in (AD, ACCOUNT, TOKEN):
            self.assertNotIn(secret, text)
        first, last = csv.DictReader(io.StringIO(text))
        self.assertEqual(first["day"], FIRST)
        self.assertEqual(last["day"], LAST)
        self.assertEqual(first["outbound_clicks"], "0")
        self.assertEqual(first["qualified_inquiries"], "")
        batch = {
            "workspace_id": "demo",
            "units": [{"revision_id": "control", "completeness": "full"}],
        }
        (scope,) = analyze(batch, self.path, "revision_id")["scopes"]
        self.assertEqual(scope["totals"]["outbound_ctr_pct"], 4)
        self.assertEqual(scope["totals"]["spend"], "4.60")
        self.assertIsNone(scope["totals"]["inquiries"])

    def test_local_zone_verified_and_mixed_refused(self):
        self.argv.extend(["--timezone", "America/Vancouver"])
        body = {"data": [row(FIRST), row(LAST)]}
        self.run_export(reply(body), reply(INFO))
        self.run_export(
            reply(body), reply(dict(INFO, timezone_name="America/Vancouver")), status=0
        )
        batch = {
            "workspace_id": "demo",
            "units": [{"revision_id": "control", "completeness": "full"}],
        }
        result = analyze(batch, self.path, "revision_id")
        self.assertEqual(result["timezone"], "America/Vancouver")
        from src.creative_signal.metrics_html import render_metrics

        self.assertIn("America/Vancouver", render_metrics(result))
        self.path.write_text(
            self.path.read_text().replace("America/Vancouver", "UTC", 1)
        )
        with self.assertRaises(ValueError):
            analyze(batch, self.path, "revision_id")

    def test_invalid_coverage_or_fields(self):
        missing = row(LAST)
        del missing["outbound_clicks"]
        bad = [
            missing,
            row(FIRST),
            row(LAST, date_stop=FIRST),
            row("2025-02-03"),
            row(LAST, ad_id=ACCOUNT),
            row(LAST, account_id=AD),
            row(LAST, account_currency="CAD"),
            row(LAST, spend="-1"),
            row(LAST, impressions="=PRIVATE"),
            row(LAST, outbound_clicks=[]),
            row(LAST, outbound_clicks=[{"action_type": "link_click", "value": "3"}]),
            row(LAST, outbound_clicks=row(LAST)["outbound_clicks"] * 2),
        ]
        for rows in ([], [row(FIRST)], *([row(FIRST), b] for b in bad)):
            with self.subTest(rows=rows):
                self.run_export(reply({"data": rows}), reply(INFO))
                self.assertFalse(self.path.exists())

    def test_account_checks(self):
        for change in (
            {"timezone_name": "Europe/London"},
            {"timezone_name": None},
            {"currency": "CAD"},
            {"id": "act_" + AD},
        ):
            self.run_export(
                reply({"data": [row(FIRST), row(LAST)]}), reply(INFO | change)
            )
            self.assertFalse(self.path.exists())

    def test_no_redirect_no_retry_no_next_page(self):
        body = {"data": [row(FIRST), row(LAST)], "paging": {"next": TOKEN}}
        for failed in (
            reply(body),
            reply({}, 302),
            reply({}, 429),
            reply({"error": TOKEN}),
            reply(TOKEN.encode()),
            reply(b"x" * (meta.MAX_BYTES + 1)),
            OSError(TOKEN),
        ):
            self.run_export(failed)
            self.assertEqual(self.https.call_count, 1)
            self.assertFalse(self.path.exists())

    def test_refuse_before_network(self):
        original = self.argv.copy()
        for key, value in (
            ("--api-version", "v11.0/other"),
            ("--since", LAST + "Z"),
            ("--since", "2025-01-01"),
            ("--since", "2025-02-03"),
            ("--workspace", "=private"),
            ("--until", "9999-01-01"),
        ):
            self.argv = original.copy()
            self.argv[self.argv.index(key) + 1] = value
            self.run_export()
            self.https.assert_not_called()
        self.argv = original.copy()
        self.argv.remove("--confirm-mapping")
        self.run_export()
        self.https.assert_not_called()
        self.argv = original
        for bad in ({"META_ACCESS_TOKEN": ""}, {"META_AD_ID": "../bad"}):
            with patch.dict(os.environ, bad):
                self.run_export()
                self.https.assert_not_called()
        self.path.write_text("existing")
        self.run_export()
        self.https.assert_not_called()
        self.assertEqual(self.path.read_text(), "existing")
