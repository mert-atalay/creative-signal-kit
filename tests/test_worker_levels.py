"""No credentials, no real SDK, no external network."""

from pathlib import Path
from tempfile import TemporaryDirectory
import contextlib
import io
import json
import os
import unittest
from unittest.mock import patch
import kit
from src.creative_signal import studio_run, studio_cloud, operations
from src.creative_signal.contracts import ROOT, read
from src.creative_signal.onboard import onboard


class Levels(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.ws = self.home / "store"
        onboard(self.ws, read(ROOT / "examples/onboarding.json"))
        self.post = self.enterContext(
            patch.object(studio_cloud, "post", side_effect=AssertionError)
        )
        self.access = self.enterContext(
            patch.object(studio_cloud, "access", side_effect=AssertionError)
        )
        self.enterContext(
            patch.dict(os.environ, CSK_HERMES_ROOT="", CSK_HERMES_PYTHON="")
        )

    def cmd(self, *args):
        return kit.execute(
            kit.parser().parse_args(["--workspace", str(self.ws), "harness", *args])
        )

    def advanced(self):
        self.enterContext(
            patch.object(studio_cloud, "now", return_value="2026-12-28T00:00:00+00:00")
        )
        self.cmd(
            "init",
            "--adviser",
            "none",
            "--configuration",
            "sample",
            "--project",
            "river-sample",
            "--service-account",
            "review",
            "--limit-usd",
            "1",
        )

    def task(self, intent, *extra):
        args = [
            str(ROOT / "examples/pair"),
            "warm.png",
            "dry.png",
            "--permission",
            "yes",
            "--intent",
            intent,
            *extra,
        ]
        preview = self.cmd("preview", *args)
        return self.cmd(
            "enqueue", *args, "--allow-upload", "--confirm", preview["confirm"]
        )["run"]

    def test_default_local_and_optional(self):
        c = self.cmd("capabilities")
        self.assertEqual("easy", c["preference"])
        self.assertEqual("not_configured", c["vertex"])
        self.assertEqual("optional_not_configured", c["hermes"])
        self.cmd("init")
        self.assertEqual("stopped", self.cmd("health")["watcher"])
        with self.assertRaisesRegex(ValueError, "Hermes"):
            self.cmd("check-hermes")
        self.assertEqual("idle", self.cmd("worker")["state"])
        self.access.assert_not_called()

    def test_closed_has_precedence_over_expiry(self):
        self.advanced()
        self.assertEqual("configured", self.cmd("capabilities")["vertex"])
        with patch.object(studio_cloud, "now", return_value="2070-01-01"):
            self.assertEqual("expired", self.cmd("capabilities")["vertex"])
            self.cmd("close-cloud")
            self.assertEqual("closed", self.cmd("capabilities")["vertex"])

    def test_missing_sdk_cannot_spend_or_starve_easy(self):
        self.advanced()
        # Hermes is missing, and it was missing when the job was approved.
        run = self.task("cloud", "--advanced", "--hermes")
        local = self.task("simple")
        self.access.side_effect = ValueError("No sign-in here")
        with self.assertRaisesRegex(ValueError, "Job stopped"):
            self.cmd("worker", "--allow-upload")
        # The main review got its turn. It stopped at the sign-in, not at Hermes.
        self.access.assert_called_once()
        self.post.assert_not_called()
        self.assertEqual("failed", self.cmd("status", run)["state"])
        self.assertEqual(0, self.cmd("status", run)["reserved_usd"])
        self.assertEqual(local, self.cmd("worker")["run"])
        self.cmd("close-cloud")
        self.assertFalse(self.cmd("status", run)["manual_resume"])

    def test_approval_expires_during_auth(self):
        self.advanced()
        key = self.task("cloud", "--advanced")
        self.access.side_effect = lambda *_: setattr(
            studio_cloud.now, "return_value", "2070-01-01"
        )
        with self.assertRaises(ValueError):
            self.cmd("resume", key, "--allow-upload")
        self.assertEqual([], self.cmd("status", key)["steps"])
        self.post.assert_not_called()

    def test_meter(self):
        valid = studio_cloud.within_reserve
        for usage in (
            [],
            "missing",
            {
                "promptTokenCount": 100,
                "totalTokenCount": 180,
                "candidatesTokenCount": 64,
                "thoughtsTokenCount": 65,
            },
        ):
            self.assertFalse(valid({"usageMetadata": usage}, studio_cloud.MODEL, 55000))
        self.assertTrue(valid({}, studio_cloud.MODEL, 55000))
        self.assertTrue(
            valid(
                {
                    "usageMetadata": dict(
                        promptTokenCount=100,
                        totalTokenCount=180,
                        candidatesTokenCount=70,
                        thoughtsTokenCount=10,
                    )
                },
                studio_cloud.MODEL,
                55000,
            )
        )

    def test_watch_is_local_and_exclusive(self):
        self.advanced()
        self.task("remote", "--advanced")
        self.task("plain")
        state = []

        class Stop(BaseException):
            pass

        def tick(seconds):
            state.append(self.cmd("health"))
            with self.assertRaisesRegex(ValueError, "watch"):
                self.cmd("worker", "--watch")
            raise Stop

        out = io.StringIO()
        with (
            patch.object(studio_run.time, "sleep", tick),
            contextlib.redirect_stdout(out),
            self.assertRaises(Stop),
        ):
            self.cmd("worker", "--watch", "--interval", "4")
        self.assertEqual(state[0]["watcher"], "active")
        self.assertFalse(state[0]["worker_uploads"])
        self.assertFalse(state[0]["network"])
        self.assertNotIn(str(self.home), json.dumps(state))
        self.assertNotIn("plain", out.getvalue())
        self.assertEqual("stopped", self.cmd("health")["watcher"])
        self.assertEqual("queued", self.cmd("status")["jobs"][-1]["state"])
        self.access.assert_not_called()

    def test_status_after_crash_needs_live_lock(self):
        self.cmd("init")
        log = operations.Ledger(self.ws)
        operations.output(log.root / "watch.json", b'{"state":"active","uploads":true}')
        status = self.cmd("health")
        self.assertEqual(status["watcher"], "stopped")
        self.assertFalse(status["worker_uploads"])

    def test_idle_ignores_archived_results(self):
        self.cmd("init")
        with patch.object(
            operations.Ledger,
            "status",
            side_effect=AssertionError("No full scan while idle"),
        ):
            self.assertEqual("idle", self.cmd("worker")["state"])
