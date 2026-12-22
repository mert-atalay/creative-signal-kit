"""Exercise local polling with a generated private workspace and fictional records."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from src.creative_signal.contracts import ROOT, read
from src.creative_signal.onboard import onboard
from tools import watch_refresh as job


class Refresh(TestCase):
    def setUp(self):
        base = Path(self.enterContext(TemporaryDirectory()))
        self.workspace, self.inbox, self.reports = [
            base / d for d in ("brand", "captures", "out")
        ]
        onboard(self.workspace, read(ROOT / "examples/onboarding.json"))
        self.inbox.mkdir()
        self.file = self.inbox / "day.json"
        self.latest = self.reports / "latest.html"
        self.record = {
            "schema": "creative-signal/watch-v1",
            "workspace_id": "kilnleaf",
            "taxonomy": read(self.workspace / "taxonomy.json")["version"],
            "captures": [
                {
                    "competitor": "clay-art",
                    "country": "US",
                    "source": "approved_export",
                    "scope_key": "studio",
                    "observed_on": "2026-04-01",
                    "complete": True,
                    "ads": [{"ad_alias": "ad-one", "state": "active"}],
                }
            ],
        }
        self.enterContext(
            patch("socket.create_connection", side_effect=AssertionError("Network"))
        )

    def run_job(self, **extra):
        return job.refresh(self.workspace, self.inbox, self.reports, **extra)

    def put(self, indent=None):
        self.file.write_text(json.dumps(self.record, indent=indent), encoding="utf8")

    def test_empty_ignores_hidden_temporary_and_nested_files(self):
        (self.inbox / ".incoming.json").write_text("partial")
        (self.inbox / "a.json.tmp").write_text("partial")
        (self.inbox / "nested").mkdir()
        (self.inbox / "nested/test.json").write_text("partial")
        self.assertEqual(self.run_job()["status"], "empty")
        self.assertFalse(self.reports.exists())

    def test_only_changed_valid_reports_replace_the_pointer(self):
        self.put()
        first = self.run_job()
        self.assertEqual(first["status"], "updated")
        old = self.latest.read_text()
        self.assertIn(first["report"], old)
        self.put(2)
        self.assertEqual(self.run_job()["status"], "unchanged")
        self.file.write_text('{"captures":')
        with self.assertRaises(ValueError):
            self.run_job()
        self.assertEqual(old, self.latest.read_text())
        self.assertEqual(len(list(self.reports.glob("watch-*"))), 1)
        self.record["captures"][0]["observed_on"] = "2026-04-02"
        self.put()
        second = self.run_job(country="US")
        self.assertIn(second["report"], self.latest.read_text())
        self.assertTrue((self.reports / first["report"]).is_file())
        self.assertNotEqual(first["report"], second["report"])

    def test_write_failure_keeps_last_success(self):
        self.put()
        self.run_job()
        before = self.latest.read_bytes()
        self.record["captures"][0]["observed_on"] = "2026-05-03"
        self.put()
        with (
            patch.object(job, "write_report", side_effect=OSError("busy")),
            self.assertRaises(OSError),
        ):
            self.run_job()
        self.assertEqual(before, self.latest.read_bytes())
        self.assertFalse(list(self.reports.glob(".building-*")))

    def test_reject_overlapping_folders_and_unowned_pointer(self):
        self.put()
        with self.assertRaises(ValueError):
            job.refresh(self.workspace, self.inbox, self.inbox / "out")
        self.reports.mkdir()
        self.latest.write_text("unrelated")
        with self.assertRaises(ValueError):
            self.run_job()
        self.assertEqual(self.latest.read_text(), "unrelated")

    def test_mutating_inbox_during_render_cannot_replace_the_pointer(self):
        self.put()
        self.run_job()
        before = self.latest.read_bytes()
        self.record["captures"][0]["observed_on"] = "2026-05-04"
        self.put()
        build = job.write_report

        def moving(*args):
            build(*args)
            self.file.write_text("partial", encoding="utf8")

        with (
            patch.object(job, "write_report", side_effect=moving),
            self.assertRaises(ValueError),
        ):
            self.run_job()
        self.assertEqual(before, self.latest.read_bytes())
        self.assertEqual(len(list(self.reports.glob("watch-*"))), 1)

    def test_foreground_recovery_and_stop(self):
        self.file.write_text("unfinished")
        args = [
            "watch_refresh.py",
            "--workspace",
            str(self.workspace),
            "--inbox",
            str(self.inbox),
            "--reports",
            str(self.reports),
            "--interval",
            "5",
        ]
        pauses = iter([True, False])

        def sleep(seconds):
            self.assertEqual(seconds, 5)
            if not next(pauses):
                raise KeyboardInterrupt
            self.put()

        with (
            patch("sys.argv", args),
            patch("builtins.print") as output,
            patch.object(job.time, "sleep", side_effect=sleep),
            self.assertRaises(KeyboardInterrupt),
        ):
            job.main()
        self.assertEqual(
            [json.loads(x.args[0])["status"] for x in output.call_args_list],
            ["rejected", "updated"],
        )
        self.assertTrue(self.latest.exists())
