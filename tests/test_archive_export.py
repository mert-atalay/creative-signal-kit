"""Archive discovery contract. All records, tokens and responses are fictional."""

import io
import json
import os
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlsplit

from src.creative_signal.contracts import ROOT, read
from src.creative_signal.watch import ARCHIVE, watch
from src.creative_signal.review import validate
from tools import archive_export as archive

PAGE, A, B, TOKEN = "92177531", "852218285", "875395963", "offline-test-value"
CURSOR = "fictional-continuation=="


def item(ad_id=A, page=PAGE):
    return {
        "id": ad_id,
        "page_id": page,
        "ad_snapshot_url": "private-placeholder",
        "page_name": "do-not-store",
    }


def response(payload, status=200):
    reply = Mock(status=status)
    reply.read.return_value = (
        payload if isinstance(payload, bytes) else json.dumps(payload).encode()
    )
    return reply


def with_next(rows, cursor=CURSOR):
    return response(
        {
            "data": rows,
            "paging": {
                "next": "https://other.invalid/?token=" + TOKEN,
                "cursors": {"after": cursor},
            },
        }
    )


class ArchiveExportTests(TestCase):
    def setUp(self):
        target = self.enterContext(TemporaryDirectory())
        self.output = Path(target) / "watch.json"
        self.args = [
            "--competitor",
            "maker-b",
            "--api-version",
            "v99.0",
            "--country",
            "FR",
            "--output",
            str(self.output),
        ]
        self.env = self.enterContext(
            patch.dict(
                os.environ,
                {"META_ARCHIVE_PAGE_ID": PAGE, "META_ARCHIVE_TOKEN": TOKEN},
                clear=True,
            )
        )
        self.tls = self.enterContext(
            patch.object(archive.http.client, "HTTPSConnection")
        )
        self.conn = self.tls.return_value
        self.date = self.enterContext(
            patch.object(archive, "_today", return_value="2026-05-02")
        )

    def run_cli(self, *replies, code=0, args=None):
        self.tls.reset_mock()
        self.conn.getresponse.side_effect = replies
        sink = io.StringIO()
        with redirect_stdout(sink), redirect_stderr(sink):
            self.assertEqual(
                archive.main(self.args + ["--fetch"] if args is None else args), code
            )
        log = sink.getvalue()
        doc = self.output.read_text(encoding="utf-8") if self.output.is_file() else ""
        for private in (
            PAGE,
            A,
            B,
            TOKEN,
            CURSOR,
            "other.invalid",
            "do-not-store",
            "private-placeholder",
            str(self.output),
        ):
            self.assertNotIn(private, log + doc)
        if doc and not code:
            validate(json.loads(doc), ARCHIVE)
        return log

    def saved(self):
        return json.loads(self.output.read_text(encoding="utf-8"))

    def test_preview_no_environment_or_network_required(self):
        self.env.clear()
        preview = json.loads(self.run_cli(args=self.args))
        self.assertTrue(preview["preview"])
        self.assertEqual(preview["max_requests"], 5)
        self.assertFalse(preview["saved"] or preview["network"] or self.output.exists())
        self.tls.assert_not_called()
        self.run_cli(code=2)
        self.tls.assert_not_called()

    def test_scope_guards_before_any_transfer(self):
        for target in ("US", "CA", "GB", "ALL", "CH", "None", "FR,ES"):
            with self.subTest(target=target):
                self.run_cli(args=[*self.args, "--country", target, "--fetch"], code=2)
                self.tls.assert_not_called()
        for pair in [
            ("--api-version", "v2.0?private"),
            ("--max-pages", "0"),
            ("--max-pages", "11"),
            ("--competitor", "person@example.invalid"),
            ("--competitor", "name-" + PAGE),
        ]:
            self.run_cli(args=[*self.args, *pair, "--fetch"], code=2)
            self.tls.assert_not_called()

    def test_alias_from_hidden_or_piped_input(self):
        with patch.object(archive.sys, "stdin", io.StringIO(A + "\n")):
            name = self.run_cli(args=["--alias"]).strip()
        self.assertRegex(name, r"^ad-[0-9a-f]{24}$")
        self.assertEqual(name, archive.archive_alias(A))
        with patch.object(archive.sys, "stdin", io.StringIO(TOKEN)):
            self.run_cli(args=["--alias"], code=2)
        self.tls.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_output_matches_watch_schema_and_fixed_transport(self):
        final = response(
            {"data": [item(B)], "paging": {"cursors": {"after": "ignored"}}}
        )
        summary = json.loads(self.run_cli(with_next([item()]), final))
        doc = self.saved()
        self.assertEqual(
            (doc["checked"], doc["pages"], doc["scope"], doc["reason"]),
            (2, 2, "active", "end"),
        )
        self.assertTrue(doc["complete"] and summary["complete"])
        self.assertEqual(doc["observed_on"], "2026-05-02")
        self.assertEqual(doc["source"], "meta_ad_library")
        self.assertEqual(
            {a["ad_alias"] for a in doc["ads"]},
            {archive.archive_alias(A), archive.archive_alias(B)},
        )
        self.assertEqual(doc["competitor"], "maker-b")
        self.assertEqual(self.tls.call_count, 2)
        self.assertEqual(self.conn.close.call_count, 2)
        for connection in self.tls.call_args_list:
            self.assertEqual(connection.args[0], "graph.facebook.com")
        for i, call in enumerate(self.conn.request.call_args_list):
            method, endpoint = call.args
            self.assertEqual(method, "GET")
            self.assertNotIn(TOKEN, endpoint)
            self.assertEqual(call.kwargs["headers"]["Authorization"], "Bearer " + TOKEN)
            url = urlsplit(endpoint)
            self.assertEqual(url.path, "/v99.0/ads_archive")
            params = parse_qs(url.query)
            self.assertEqual(params["fields"], ["id,page_id"])
            self.assertEqual(json.loads(params["ad_reached_countries"][0]), ["FR"])
            self.assertEqual(json.loads(params["search_page_ids"][0]), [int(PAGE)])
            self.assertEqual(params["ad_active_status"], ["ACTIVE"])
            self.assertEqual(params["ad_type"], ["ALL"])
            self.assertEqual(params.get("after"), [CURSOR] if i else None)
        if os.name == "posix":
            self.assertEqual(self.output.stat().st_mode & 0o077, 0)

    def test_alias_is_stable_but_scope_separates_filters(self):
        self.run_cli(response({"data": [item()]}))
        before = self.saved()
        for country, version, same in (
            ("FR", "v99.0", True),
            ("DE", "v99.0", False),
            ("FR", "v98.0", False),
        ):
            self.output.unlink()
            self.date.return_value = "2026-05-09"
            self.run_cli(
                response({"data": [item()]}),
                args=[
                    *self.args,
                    "--country",
                    country,
                    "--api-version",
                    version,
                    "--fetch",
                ],
            )
            after = self.saved()
            self.assertEqual(after["ads"], before["ads"])
            self.assertEqual(before["scope_key"] == after["scope_key"], same)
        self.output.unlink()
        self.env["META_ARCHIVE_PAGE_ID"] = B
        self.run_cli(response({"data": [item(A, B)]}))
        self.assertNotEqual(self.saved()["scope_key"], before["scope_key"])

    def test_empty_or_incomplete_pages_never_assert_absence(self):
        tests = [
            ("empty_sample", 0, [response({"data": []})], []),
            ("page_limit", 1, [with_next([item()])], ["--max-pages", "1"]),
            ("cursor_error", 1, [with_next([item()], None)], []),
            ("cursor_error", 2, [with_next([item()]), with_next([item(B)])], []),
            ("truncated", 1, [with_next([item()]), response({"data": [item()]})], []),
        ]
        for reason, count, pages, extras in tests:
            with self.subTest(reason=reason):
                self.output.unlink(missing_ok=True)
                self.run_cli(*pages, args=[*self.args, *extras, "--fetch"])
                doc = self.saved()
                self.assertEqual(
                    (doc["checked"], doc["reason"], doc["complete"]),
                    (count, reason, False),
                )
                self.assertEqual(self.tls.call_count, len(pages))

    def test_empty_intermediate_page_is_not_the_end(self):
        self.run_cli(with_next([]), response({"data": [item()]}))
        self.assertTrue(self.saved()["complete"])
        self.assertEqual(self.saved()["checked"], 1)

    def test_day_boundary_marks_partial(self):
        self.date.side_effect = ["2026-05-02", "2026-05-03"]
        self.run_cli(response({"data": [item()]}))
        self.assertEqual(
            (self.saved()["complete"], self.saved()["reason"]), (False, "truncated")
        )

    def test_malformed_rows_and_provider_errors_write_nothing(self):
        for bad in (
            response({}, 302),
            response({"error": {"message": TOKEN}}),
            response({"data": [item(A, B)]}),
            response({"data": [{}]}),
            response({"data": [item(TOKEN)]}),
            response({"data": "bad"}),
            response({"data": [], "paging": 1}),
            response(b'{"data":[],"data":[]}'),
            response(b"X" * (archive.MAX_BYTES + 1)),
            OSError(TOKEN),
        ):
            with self.subTest(kind=type(bad).__name__):
                self.run_cli(with_next([item()]), bad, code=2)
                self.assertFalse(self.output.exists())
                self.assertEqual(self.tls.call_count, 2)
                self.assertEqual(self.conn.close.call_count, 2)

    def test_join_observations_only_to_the_exact_report_and_date(self):
        self.run_cli(response({"data": [item()]}))
        sample = self.saved()
        doc = (ROOT / "docs/archive-export.md").read_text(encoding="utf8")
        notes = json.loads(doc.split("```json")[1].split("```")[0])
        record = notes["entries"][0]
        record.update(competitor="maker-b", scope_key=sample["scope_key"])
        record["annotation"]["ad_alias"] = archive.archive_alias(A)
        brand = read(ROOT / "config/brand.example.json")
        brand["workspace_id"] = notes["workspace_id"]
        tax = read(ROOT / "config/taxonomy.json")
        file = self.output.parent / "annotations.json"
        file.write_text(json.dumps(notes), encoding="utf8")
        result = watch(brand, tax, [self.output], notes=file)
        stream = result["streams"][0]
        self.assertEqual(stream["rows"][0]["tags"]["framing"], "macro")
        self.assertEqual(stream["rows"][0]["state"], "active")
        self.assertFalse(result["network"])
        self.assertEqual(self.saved(), sample)
        record["observed_on"] = "2026-05-01"
        file.write_text(json.dumps(notes), encoding="utf8")
        with self.assertRaises(ValueError):
            watch(brand, tax, [self.output], notes=file)

    def test_existing_exports_cannot_be_replaced(self):
        self.output.write_text("original", encoding="utf-8")
        self.run_cli(code=2)
        self.tls.assert_not_called()
        self.assertEqual(self.output.read_text(encoding="utf-8"), "original")
