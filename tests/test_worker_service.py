"""Generated examples are inert and keep uploads and Hermes off by default."""

from pathlib import Path
import plistlib
import tempfile
from unittest import TestCase
from unittest.mock import patch
import os
import sys


class Service(TestCase):
    def setUp(self):
        from tools import worker_service

        self.make = worker_service.build
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.ws = self.home / "sample brand"
        self.ws.mkdir()
        self.enterContext(
            patch.dict(os.environ, GOOGLE_API_KEY="private_dummy_ignored")
        )

    def test_local_mac(self):
        data = plistlib.loads(self.make(self.ws, "macos"))
        self.assertIn(str(self.ws), data["ProgramArguments"])
        self.assertIn(sys.executable, data["ProgramArguments"])
        self.assertIn("--watch", data["ProgramArguments"])
        self.assertNotIn("--allow-upload", data["ProgramArguments"])
        self.assertNotIn("private_dummy_ignored", str(data))
        self.assertNotIn("CSK_HERMES_ROOT", str(data))
        self.assertEqual(data["Umask"], 0o077)

    def test_hermes_environment(self):
        paths = {"CSK_HERMES_ROOT": str(self.home), "CSK_HERMES_PYTHON": sys.executable}
        with patch("tools.worker_service.sdk_paths", return_value=paths):
            d = plistlib.loads(self.make(self.ws, "macos", agent=True))
            self.assertIn("--check-hermes", d["ProgramArguments"])
            self.assertEqual(
                d["EnvironmentVariables"]["CSK_HERMES_ROOT"], str(self.home)
            )
            self.assertNotIn("--allow-upload", d["ProgramArguments"])

    def test_no_shell(self):
        unit = self.make(self.ws, "linux").decode()
        self.assertIn('"%s"' % self.ws, unit)
        self.assertIn("Restart=on-failure", unit)
        self.assertNotIn("sh -c", unit)
        self.assertNotIn("--allow-upload", unit)
        self.assertNotIn("private_dummy_ignored", unit)
        with self.assertRaises(ValueError):
            self.make(self.home / "x\nExecStart=true", "linux")

    def test_check_from_worker(self):
        from src.creative_signal import watcher, operations

        ledger = operations.Ledger(self.ws, {"cap": 0})

        def read(s):
            return watcher.health(s, {"vertex": "not_configured", "preference": "easy"})

        def wait(_):
            self.assertEqual(read(ledger)["hermes_probe"], "passed")
            raise KeyboardInterrupt

        with patch(
            "src.creative_signal.hermes_bridge.self_test",
            return_value={"hermes": "passed"},
        ) as check:
            with self.assertRaises(KeyboardInterrupt):
                watcher.watch(
                    ledger,
                    lambda *_: {"state": "idle"},
                    5,
                    False,
                    wait,
                    check_hermes=True,
                )
            check.assert_called_once()

    def test_cannot_replace_service(self):
        from tools.worker_service import create

        out = self.home / "example.plist"
        create(out, b"test")
        with self.assertRaises(FileExistsError):
            create(out, b"replaced")
        self.assertEqual(out.read_bytes(), b"test")
