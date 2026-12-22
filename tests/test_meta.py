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

    def test_confirmed_sparse_export_preserves_provenance_and_scope(self):
        omitted = row(FIRST)
        del omitted["outbound_clicks"]
        self.argv.extend(
            [
                "--campaign-id",
                "spring",
                "--adset-id",
                "west",
                "--comparison-group",
                "new-buyers",
                "--confirmed-zero-day",
                LAST,
                "--confirmed-zero-clicks",
                FIRST,
                "--zero-reference",
                "panel-check",
                "--zero-through",
                LAST,
            ]
        )
        log = self.run_export(reply({"data": [omitted]}), reply(INFO), status=0)
        self.assertIn(".zeros.json", log)
        first, last = csv.DictReader(io.StringIO(self.path.read_text()))
        self.assertEqual(
            (first["spend"], first["impressions"], first["outbound_clicks"]),
            ("2.30", "25", "0"),
        )
        self.assertEqual(
            (last["spend"], last["impressions"], last["outbound_clicks"]),
            ("0", "0", "0"),
        )
        for item in (first, last):
            self.assertEqual(item["campaign_id"], "spring")
            self.assertEqual(item["adset_id"], "west")
            self.assertEqual(item["comparison_group"], "new-buyers")
            self.assertEqual(item["inquiries"], "")
            self.assertEqual(item["qualified_inquiries"], "")
        from hashlib import sha256

        receipt = json.loads(self.path.with_suffix(".zeros.json").read_text())
        self.assertEqual(receipt["zero_delivery_days"], [LAST])
        self.assertEqual(receipt["zero_outbound_clicks"], [FIRST])
        self.assertEqual(
            receipt["csv_sha256"], sha256(self.path.read_bytes()).hexdigest()
        )
        self.assertEqual(receipt["reference"], "panel-check")
        self.assertEqual(receipt["comparison_group"], "new-buyers")
        for secret in (AD, ACCOUNT, TOKEN):
            self.assertNotIn(secret, self.path.read_text() + json.dumps(receipt))
        for call in self.conn.request.call_args_list:
            for local in ("spring", "new-buyers", "panel-check"):
                self.assertNotIn(local, call.args[1])
        from src.creative_signal.metrics import _read

        records, duplicates, zone = _read(self.path, "demo")
        self.assertEqual((len(list(records)), duplicates, zone), (2, 0, "UTC"))

    def test_missing_counts_have_no_blanket_override(self):
        original = self.argv[:]
        options = ["--zero-through", LAST, "--zero-reference", "source-review"]
        flags = ["--confirmed-zero-clicks", LAST]
        for extra in [
            flags,
            options,
            ["--confirmed-zero-day", FIRST],
            flags + ["--zero-reference", "source-review", "--zero-through", FIRST],
            flags + options + ["--confirmed-zero-day", LAST],
            flags + options + ["--confirmed-zero-clicks", LAST],
            options + ["--confirmed-zero-day", "2025-01-31"],
            ["--adset-id", "west"],
            ["--campaign-id", "12345"],
            ["--comparison-group", "ad/one"],
        ]:
            with self.subTest(flags=extra):
                self.argv = original + extra
                self.run_export()
                self.https.assert_not_called()
        self.argv = original + flags + options
        missing = row(LAST)
        del missing["outbound_clicks"]
        for data in [
            [row(FIRST), row(LAST)],
            [row(FIRST), row(LAST, outbound_clicks=[])],
            [row(FIRST), row(LAST, outbound_clicks=None)],
            [row(FIRST), row(LAST, outbound_clicks=[{"value": "3"}])],
            [row(FIRST), dict(missing, spend="")],
            [missing, missing],
            [row(FIRST)],
            [],
        ]:
            with self.subTest(data=data):
                self.run_export(reply({"data": data}), reply(INFO))
                self.assertFalse(self.path.exists())
        self.run_export(
            reply({"data": [row(FIRST), missing], "paging": {"next": "ignored"}})
        )
        self.assertEqual(self.https.call_count, 1)
        self.run_export(reply(b'{"data":[],"data":[]}'))
        self.assertFalse(self.path.exists())

    def test_confirmed_clicks_never_zero_a_whole_missing_day(self):
        self.argv.extend(
            [
                "--confirmed-zero-clicks",
                LAST,
                "--zero-reference",
                "source-review",
                "--zero-through",
                LAST,
            ]
        )
        self.assertIn("Missing dates", self.run_export(reply({"data": [row(FIRST)]})))
        self.assertFalse(self.path.exists())

    def test_duplicate_response_keys_and_empty_report_block_even_confirmed_zeros(self):
        self.argv.extend(
            [
                "--confirmed-zero-day",
                FIRST,
                "--confirmed-zero-day",
                LAST,
                "--zero-reference",
                "source-review",
                "--zero-through",
                LAST,
            ]
        )
        self.run_export(reply({"data": []}))
        self.assertFalse(self.path.exists())
        self.assertEqual(self.https.call_count, 1)

    def test_synthetic_confirmation_receipt_is_present_before_csv_and_rolled_back_on_failure(
        self,
    ):
        self.argv.extend(
            [
                "--confirmed-zero-day",
                LAST,
                "--zero-reference",
                "source-review",
                "--zero-through",
                LAST,
            ]
        )
        original = os.link
        receipt = self.path.with_suffix(".zeros.json")

        def competing_writer(source, dest):
            if dest == self.path:
                self.assertTrue(receipt.is_file())
                raise OSError("busy")
            original(source, dest)

        with patch.object(os, "link", side_effect=competing_writer):
            self.run_export(reply({"data": [row(FIRST)]}), reply(INFO))
        self.assertFalse(receipt.exists())
        self.assertFalse(self.path.exists())
