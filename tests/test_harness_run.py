"""Public contracts and restart boundaries with only local fictional inputs."""

from pathlib import Path
import shutil
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
import kit
from src.creative_signal import operations, studio_cloud
from src.creative_signal.contracts import ROOT, read
from src.creative_signal.onboard import onboard


class Harness(unittest.TestCase):
    def setUp(self):
        self.d = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.w = self.d / "shop"
        onboard(self.w, read(ROOT / "examples/onboarding.json"))
        self.src = self.d / "source"
        shutil.copytree(ROOT / "examples/pair", self.src)
        self.api = self.enterContext(
            patch.object(
                studio_cloud, "post", side_effect=AssertionError("unexpected upload")
            )
        )
        self.args = [
            str(self.src),
            "warm.png",
            "dry.png",
            "--intent",
            "winter",
            "--permission",
            "yes",
        ]

    def call(self, *args):
        return kit.execute(
            kit.parser().parse_args(["--workspace", str(self.w), "harness", *args])
        )

    def enqueue(self):
        self.call("init")
        plan = self.call("preview", *self.args)
        self.assertFalse(plan["network"])
        self.assertEqual(0, self.call("status")["count"])
        return self.call("enqueue", *self.args, "--confirm", plan["confirm"])

    def test_no_hidden_effect(self):
        job = self.enqueue()
        self.assertEqual("queued", job["state"])
        self.assertEqual("awaiting_reading", self.call("resume", job["run"])["state"])
        self.assertEqual(self.call("status")["count"], 1)
        self.api.assert_not_called()

    def test_preview_change(self):
        self.call("init")
        pin = self.call("preview", *self.args)["confirm"]
        self.src.joinpath("copy.csv").write_text(
            self.src.joinpath("copy.csv").read_text().replace("map", "bag")
        )
        with self.assertRaises(ValueError):
            self.call("enqueue", *self.args, "--confirm", pin)
        self.assertEqual(self.call("status")["count"], 0)

    def test_untrusted_profile(self):
        self.call("init")
        with self.assertRaises(ValueError):
            self.call("preview", *self.args, "--advanced")
        with self.assertRaises(ValueError):
            self.call("init")

    def test_claim_once(self):
        job = self.enqueue()

        def claim(dummy):
            try:
                return bool(operations.Ledger(self.w).claim(job["run"]))
            except ValueError:
                return False

        with ThreadPoolExecutor(2) as pool:
            self.assertEqual(sorted(pool.map(claim, [1, 2])), [False, True])

    def test_queued_revision_is_immutable(self):
        job = self.enqueue()
        shutil.copyfile(self.src / "warm.png", self.src / "dry.png")
        with self.assertRaises(ValueError):
            self.call("resume", job["run"])
        self.assertEqual(self.call("status", job["run"])["state"], "stale")

    def test_overspend_before_call(self):
        self.call(
            "init",
            "--project",
            "example-customer",
            "--configuration",
            "team",
            "--service-account",
            "inference-worker",
            "--limit-usd",
            "0.000001",
        )
        with self.assertRaises(ValueError):
            self.call("preview", *self.args, "--advanced")

    def test_safe_permissions(self):
        self.call("init")
        with self.assertRaises((ValueError, SystemExit)):
            self.call("preview", *self.args[:-1], "no")

    def test_no_release_by_renaming(self):
        job = self.enqueue()
        new = self.call("preview", *self.args)
        self.assertEqual(
            job["run"],
            self.call("enqueue", *self.args, "--confirm", new["confirm"])["run"],
        )
        text = (self.src / "copy.csv").read_text().replace("map", "pouch")
        (self.src / "copy.csv").write_text(text)
        with self.assertRaises(ValueError):
            q = self.call("preview", *self.args)
            self.call("enqueue", *self.args, "--confirm", q["confirm"])

    def test_receipt_frozen_after_revoke(self):
        plan = {"intent": "offline-recheck", "limits": {"info": 1}}
        # Use a second isolated workspace with a bounded fictional task.
        q = self.d / "separate"
        q.mkdir()
        log = operations.Ledger(q, {"cap": 2})
        run = log.enqueue(plan, operations.digest(plan))
        lease = log.claim(run)

        def deliver():
            log.revoke(run)
            return {"msg": "red clay"}

        with self.assertRaises(ValueError):
            log.effect(run, lease, "info", {}, deliver, before=lambda: None)
        with log.tx() as db:
            self.assertIsNone(
                db.execute(
                    "SELECT response FROM effects WHERE run=?", (run,)
                ).fetchone()[0]
            )

    def test_approval_covers_reader(self):
        self.call("init")
        first = self.call("preview", *self.args)
        with patch("src.creative_signal.opening.GUIDE", "Changed instructions"):
            with self.assertRaises(ValueError):
                self.call("enqueue", *self.args, "--confirm", first["confirm"])

    def test_list_hides_stale(self):
        job = self.enqueue()
        self.call("resume", job["run"])
        (self.src / "warm.png").unlink()
        self.assertEqual(self.call("status")["jobs"][0]["state"], "stale")
