"""Golden paths for saved assessments, signed-off scopes and adviser isolation."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import json
import kit
from tools.review_walkthrough import demo
from src.creative_signal import (
    studio_run,
    studio_read,
    studio_cloud,
    hermes_bridge,
    operations,
)
from src.creative_signal.contracts import ROOT, read
from src.creative_signal.onboard import onboard


class Continuity(TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.ws = self.base / "demo/workspace"
        self.enterContext(
            patch("socket.socket.connect", side_effect=AssertionError("Offline test"))
        )
        self.enterContext(
            patch.object(studio_cloud, "now", return_value="2026-12-28T17:00:00+00:00")
        )

    def run_cmd(self, *args):
        return kit.execute(
            kit.parser().parse_args(
                ["--workspace", str(self.ws), "harness", *map(str, args)]
            )
        )

    def local(self):
        demo(self.ws.parent)
        self.log = operations.Ledger(self.ws)
        return self.log.status()["jobs"][0]["run"]

    def test_review_level_is_not_a_rule(self):
        key = self.local()
        orig = self.run_cmd("status", key)
        cfg = self.ws / "workspace.json"
        config = read(cfg)
        config["review_level"] = "agentic"
        cfg.write_text(json.dumps(config))
        later = self.run_cmd("status", key)
        self.assertEqual(later["state"], "completed")
        self.assertEqual(later["receipt"], orig["receipt"])
        self.assertEqual(self.run_cmd("capabilities")["vertex"], "not_configured")
        self.assertIn(
            "Distinct concept", Path(self.run_cmd("board")["file"]).read_text()
        )

    def test_code_update_preserves_history_only_after_completion(self):
        key = self.local()
        args = [
            ROOT / "examples/pair",
            "warm.png",
            "dry.png",
            "--permission",
            "yes",
            "--intent",
            "more",
        ]
        t = self.run_cmd("preview", *args)
        pending = self.run_cmd("enqueue", *args, "--confirm", t["confirm"])
        with patch.object(studio_read, "recipe", return_value="patched"):
            self.assertEqual(self.run_cmd("status", key)["state"], "completed")
            self.assertIn(
                "Distinct concept", Path(self.run_cmd("board")["file"]).read_text()
            )
            with self.assertRaises(ValueError):
                self.run_cmd("resume", pending["run"])
        with patch.object(studio_read, "comparison_contract", return_value="updated"):
            hist = self.run_cmd("status", key)
            self.assertFalse(hist["current_contract"])
            self.assertTrue(hist["receipt"])
            with self.assertRaises(ValueError):
                self.run_cmd("advice", key)
        self.run_cmd("revoke", key)
        self.assertNotIn("result", self.run_cmd("status", key))
        self.assertNotIn(
            "Distinct concept", Path(self.run_cmd("board")["file"]).read_text()
        )

    def test_time_views_are_distinct_and_raw_is_immutable(self):
        key = self.local()
        old = self.log.record(key)["result"]
        prior = json.loads(old)["memory"]
        updated = {
            **prior,
            "snapshot": "changed",
            "status": "review",
            "excluded": ["measurement_conflict"],
        }
        with patch.object(studio_run, "snapshot", return_value=updated):
            result = self.run_cmd("status", key)["result"]
            self.assertEqual(prior, result["review_time_memory"])
            self.assertEqual(updated, result["current_memory"])
            self.assertTrue(result["history_changed"])
            html = Path(self.run_cmd("board")["file"]).read_text()
            self.assertIn("At review time", html)
            self.assertIn("Current evidence", html)
            self.assertEqual(old, self.log.record(key)["result"])

    def test_client_without_hermes(self):
        key = self.local()
        self.assertFalse(self.run_cmd("advice", key)["network"])
        packet = self.run_cmd("advice", key)["packet"]
        self.assertNotIn("workspace", str(packet))
        answer = self.ws / "answer.json"
        a = packet["write"].copy()
        a.update(action="no_recommendation", focus="none")
        answer.write_text(json.dumps(a))
        self.assertTrue(self.run_cmd("advice", key, "--answer", answer)["saved"])
        self.assertFalse(self.run_cmd("advice", key, "--answer", answer)["saved"])
        tampered = dict(a, code="x" * 64)
        for bad in (tampered, dict(a, text="Launch a campaign")):
            answer.write_text(json.dumps(bad))
            with self.assertRaises(ValueError):
                self.run_cmd("advice", key, "--answer", answer)
        self.run_cmd("revoke", key)
        with self.assertRaises(ValueError):
            self.run_cmd("advice", key)

    def test_agent_failure_retains_review(self):
        self.ws = self.base / "study"
        onboard(self.ws, read(ROOT / "examples/onboarding.json"))
        self.run_cmd(
            "init",
            "--project",
            "river-sample",
            "--configuration",
            "fictional",
            "--service-account",
            "fictional",
            "--limit-usd",
            "1",
        )
        args = [
            ROOT / "examples/pair",
            "warm.png",
            "dry.png",
            "--permission",
            "yes",
            "--intent",
            "sample",
            "--advanced",
            "--hermes",
        ]
        with patch.object(hermes_bridge, "available", return_value=True):
            pre = self.run_cmd("preview", *args)
            key = self.run_cmd(
                "enqueue", *args, "--confirm", pre["confirm"], "--allow-upload"
            )["run"]
        sample = self.base / "baseline"
        demo(sample)
        x = sample / "workspace"
        first = read(x / "opening.json")
        full = read(x / "full.json")
        with (
            patch.object(hermes_bridge, "available", return_value=True),
            patch.object(hermes_bridge, "self_test"),
            patch.object(hermes_bridge, "suggest", side_effect=TimeoutError),
            patch.object(
                studio_read,
                "automatic",
                return_value=(
                    first,
                    full,
                    {},
                    None,
                    {},
                ),
            ) as read_core,
            patch.object(studio_read, "look_up", return_value=None),
        ):
            result = self.run_cmd("worker", "--allow-upload")
            # The review is complete. Only its advice failed.
            self.assertEqual(result["state"], "completed")
            self.assertEqual(result["advisory_status"], "failed")
            self.assertTrue(result["advice"]["manual_resume"])
            self.assertIsNone(result["result"]["coordinator"])
            self.assertEqual(
                result["result"]["diversity"]["overall_diversity"], "distinct_concept"
            )
            self.assertIn(
                "Distinct concept", Path(self.run_cmd("board")["file"]).read_text()
            )
            self.assertEqual(self.run_cmd("worker", "--allow-upload")["state"], "idle")
            self.assertEqual(read_core.call_count, 1)
        with patch.object(studio_read, "recipe", return_value="new-build"):
            self.assertFalse(self.run_cmd("status", key)["manual_resume"])
            with self.assertRaises(ValueError):
                self.run_cmd("resume", key, "--allow-upload")
            self.assertEqual(self.run_cmd("status", key)["receipt"], result["receipt"])
        self.assertTrue(self.run_cmd("status", key)["core_ready"])
        self.run_cmd("revoke", key)
        self.assertNotIn("result", self.run_cmd("status", key))

    def test_calendar_is_not_a_correction(self):
        key = self.local()
        previous = json.loads(self.log.record(key)["result"])["memory"]
        later = {
            **previous,
            "context_id": "later-reference",
            "scope": dict(previous["scope"], as_of="2027-01-01"),
            "snapshot": "later-digest",
        }
        with patch.object(studio_run, "snapshot", return_value=later):
            result = self.run_cmd("status", key)["result"]
            self.assertNotEqual(
                result["current_memory"]["snapshot"],
                result["review_time_memory"]["snapshot"],
            )
            self.assertFalse(result["history_changed"])

    def test_old_profile_remains_readable_without_allowing_new_actions(self):
        key = self.local()
        row = self.log.record(key)
        plan = json.loads(row["plan"])
        cfg = self.ws / "workspace.json"
        config = dict(read(cfg), review_level="agentic")
        cfg.write_text(json.dumps(config))
        plan["scope"] = studio_read.settings(self.ws, legacy=True)
        del plan["media"], plan["interpretation"]
        with self.log.tx() as db:
            db.execute(
                "UPDATE tasks SET plan=?,digest=? WHERE run=?",
                (operations.encode(plan), operations.digest(plan), key),
            )
        cfg.write_text(json.dumps(dict(config, review_level="easy")))
        saved = self.run_cmd("status", key)
        self.assertEqual(saved["state"], "completed")
        self.assertFalse(saved["current_contract"])
        self.assertEqual(saved["result"]["draft"]["status"], "historical")
        with self.assertRaises(ValueError):
            self.run_cmd("advice", key)
        brief = self.ws / "brief.json"
        brief.write_text(json.dumps(dict(read(brief), location_id="elsewhere")))
        self.assertNotIn("result", self.run_cmd("status", key))
