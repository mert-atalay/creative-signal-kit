"""Exercise the public CLI against private, fictional workspaces. No model calls."""

import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import kit
from examples.learning.build import DAY, METRIC, inputs
from src.creative_signal import context, learning, retrieval
from src.creative_signal.contracts import ROOT, read


class LearningSafeguards(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.home = self.root / "shop"
        self.files, self.brand, self.tax, _ = inputs(self.home)
        self.source = self.files.inbox / "april.csv"
        with self.source.open(encoding="utf8", newline="") as f:
            self.rows = [
                r
                for r in csv.DictReader(f)
                if r["revision_id"] in {"opening-question", "detail"}
            ]
        self.write(self.source, self.rows)
        self.enterContext(
            patch("src.creative_signal.learning.now", return_value=DAY + "T12:00:00Z")
        )
        self.post = self.enterContext(
            patch(
                "src.creative_signal.gemini._post",
                side_effect=AssertionError("Network"),
            )
        )
        self.enterContext(patch.dict("os.environ", {"GEMINI_API_KEY": "fictional"}))

    @staticmethod
    def write(path, rows):
        with path.open("w", encoding="utf8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)

    def cli(self, *args):
        return kit.execute(
            kit.parser().parse_args(["--workspace", str(self.home), *map(str, args)])
        )

    def state(self, day=DAY):
        return context.build(self.files.db, self.brand, self.tax, day, "northport")

    def dashboard(self):
        html = (self.files.root / "index.html").read_text(encoding="utf8")
        return json.loads(html.split('id="snapshot">', 1)[1].split("</script>", 1)[0])

    def event(self, snap, key, recorded_on, action="test", direction=None):
        event = {
            k: snap[k]
            for k in (
                "workspace_id",
                "context_id",
                "as_of",
                "location_filter",
                "objective_filter",
                "primary_metric",
            )
        }
        event.update(
            schema="creative-signal/decision-v1",
            signal_id=key,
            decision=action,
            recorded_on=recorded_on,
            reference=None,
        )
        if action == "supported":
            event.update(reference="test-reference", lesson="Local text stays here")
        if direction:
            event["direction"] = direction
        return event

    def submit(self, event):
        path = self.root / "decision.json"
        path.write_text(json.dumps(event), encoding="utf8")
        return self.cli("learn", "decide", path)

    def preview(self, *extra):
        return self.cli(
            "create-ad",
            self.files.inventory,
            ROOT / "examples/creation/gemini.json",
            "--source",
            "detail",
            "--copy-model",
            "fixture-copy",
            "--image-model",
            "fixture-image",
            "--output",
            self.root / "remote.json",
            *extra,
        )

    def correction(self):
        changed = [
            dict(
                r,
                data_through="2026-05-06",
                outbound_clicks=80 if r["revision_id"] == "opening-question" else 20,
            )
            for r in self.rows
        ]
        self.write(self.files.inbox / "correction.csv", changed)

    def test_backdating_a_new_plan_cannot_restore_a_superseded_suggestion(self):
        self.cli("learn", "sync")
        s = self.state("2026-05-03")
        original = s["suggestions"][0]
        self.assertEqual(original["comparison"]["reference"], "detail")
        self.correction()
        with self.assertRaisesRegex(ValueError, "current evidence"):
            self.submit(self.event(s, original["signal_id"], "2026-05-03"))
        snap = self.dashboard()
        self.assertEqual(
            snap["suggestions"][0]["comparison"]["reference"], "opening-question"
        )
        self.assertEqual(snap["decisions"], [])
        fresh = self.state()
        self.assertTrue(
            self.submit(self.event(fresh, fresh["suggestions"][0]["signal_id"], DAY))[
                "saved"
            ]
        )

    def test_direct_python_decision_checks_inbox_and_live_evidence(self):
        self.cli("learn", "sync")
        s = self.state("2026-05-03")
        event = self.event(s, s["suggestions"][0]["signal_id"], "2026-05-03")
        bad = self.files.inbox / "bad.csv"
        bad.write_text("broken")
        with self.assertRaisesRegex(ValueError, "rejected imports"):
            learning.decision_import(self.files, self.brand, self.tax, event)
        bad.unlink()
        self.correction()
        with self.assertRaisesRegex(ValueError, "current evidence"):
            learning.decision_import(self.files, self.brand, self.tax, event)
        self.assertFalse(self.state()["decisions"])

    def test_existing_study_can_close_without_endorsing_an_obsolete_treatment(self):
        self.cli("learn", "sync")
        old = self.state("2026-05-03")
        key = old["suggestions"][0]["signal_id"]
        self.submit(self.event(old, key, "2026-05-03"))
        self.correction()
        self.cli("learn", "sync")
        payload = self.event(self.state(), key, DAY, "supported", "lead_with_benefit")
        self.assertTrue(self.submit(payload)["saved"])
        result = self.preview()
        self.assertEqual(result["memory"]["status"], "review")
        self.assertNotIn(
            "Lead with the specific approved benefit", json.dumps(result["requests"])
        )
        self.assertTrue(
            set(self.state()["decisions"][0]["historical_evidence"])
            <= set(result["memory"]["evidence_ids"])
        )

    def test_rejection_survives_newer_receipts_and_clears_when_file_leaves(self):
        bad = self.files.inbox / "000-broken.csv"
        bad.write_text("invalid")
        for i in range(101):
            self.write(self.files.inbox / f"valid-{i}.csv", self.rows[:1])
        for _ in range(2):
            self.assertEqual(self.cli("learn", "sync")["rejected_files"], 1)
            page = self.dashboard()
            self.assertEqual(page["pending_imports"], 1)
            self.assertTrue(page["imports"][0]["active"])
            self.assertNotIn(bad.name, json.dumps(page))
        bad.unlink()
        self.assertEqual(self.cli("learn", "sync")["rejected_files"], 0)
        self.assertEqual(self.dashboard()["pending_imports"], 0)
        self.assertEqual(
            learning.dashboard_data(self.files, self.brand, self.tax, DAY, METRIC)[
                "pending_imports"
            ],
            0,
        )

    def test_rejected_correction_pauses_memory_across_preview_packet_editor_and_write(
        self,
    ):
        before = self.preview()
        self.assertEqual(before["memory"]["status"], "ready")
        bad = self.files.inbox / "bad.csv"
        bad.write_text("broken\nmust-not-leak\n")
        blocked = self.preview()
        self.assertNotEqual(before["confirmation"], blocked["confirmation"])
        self.assertEqual(blocked["memory"]["status"], "review")
        self.assertNotIn("creative_memory", json.dumps(blocked["requests"]))
        with self.assertRaisesRegex(ValueError, "rejected"):
            self.preview("--allow-upload", "--confirm", before["confirmation"])
        with self.assertRaisesRegex(ValueError, "rejected"):
            self.cli(
                "write",
                "brief-synthesis",
                "--allow-upload",
                "--share-context",
                "--model",
                "fake",
                "--output",
                self.root / "bad.md",
            )
        self.post.assert_not_called()
        packet = self.root / "local.md"
        result = self.cli("packet", "brief-synthesis", "--output", packet)
        self.assertEqual(result["memory"]["status"], "review")
        self.assertNotIn("creative_memory", packet.read_text(encoding="utf8"))
        self.assertEqual(read(self.files.root / "agent.json")["suggestions"], [])
        self.assertEqual(read(self.files.root / "agent.json")["status"], "review")
        report = self.root / "portfolio.html"
        self.cli("portfolio", self.files.inventory, "--with-editor", "--output", report)
        html = report.read_text(encoding="utf8")
        self.assertIn("Some files were rejected", html)
        self.assertNotIn("must-not-leak", html)
        self.assertNotIn("A historical comparison suggests", html)
        bad.unlink()
        self.assertEqual(self.preview()["memory"]["status"], "ready")
        page = self.dashboard()
        self.assertEqual(page["pending_imports"], 0)
        self.assertFalse(
            next(i for i in page["imports"] if i["status"] == "rejected")["active"]
        )

    def test_post_commit_type_error_returns_saved_state(self):
        self.cli("learn", "sync")
        snap = self.state()
        event = self.event(snap, snap["suggestions"][0]["signal_id"], DAY)
        with patch.object(learning, "refresh", side_effect=TypeError("private detail")):
            receipt = self.submit(event)
        self.assertTrue(receipt["saved"])
        self.assertEqual(receipt["status"], "decision_saved_refresh_failed")
        self.assertNotIn("private detail", json.dumps(receipt))
        self.assertEqual(len(self.state()["decisions"]), 1)

    def reviewed_accounts(self, conflict=False):
        self.write(
            self.source,
            [dict(r, account_ref=f"region-{i}") for i in range(6) for r in self.rows],
        )
        self.cli("learn", "sync")
        ids = sorted(s["signal_id"] for s in self.state()["suggestions"])
        self.assertEqual(len(ids), 6)
        for action, day in (("test", "2026-05-08"), ("supported", "2026-05-09")):
            for key in ids:
                direction = None
                if action == "supported":
                    if key == ids[0]:
                        direction = "lead_with_benefit"
                    elif key == ids[-1] and conflict:
                        direction = "lead_with_question"
                event = self.event(self.state(day), key, day, action, direction)
                learning.decision_import(self.files, self.brand, self.tax, event)
        return ids

    def test_sixth_lesson_has_full_receipt_even_when_only_five_cards_show(self):
        ids = self.reviewed_accounts()
        choice = retrieval.retrieve(
            self.files.db,
            self.brand,
            self.tax,
            as_of=DAY,
            location="northport",
            objective="consideration",
            metric=METRIC,
            need="repair",
        )
        self.assertTrue(choice["more_available"])
        self.assertEqual(len(choice["items"]), 5)
        self.assertNotIn(ids[0], [row["signal_id"] for row in choice["items"]])
        packet = self.root / "brief.md"
        self.cli("packet", "brief-synthesis", "--output", packet)
        body = packet.read_text(encoding="utf8")
        self.assertIn("Lead with the specific approved benefit", body)
        self.assertNotIn(ids[0], body)
        self.assertNotIn("Local text stays here", body)
        record = learning._log(
            self.files.db, self.brand, self.tax, "generation", "2099-01-01"
        )[0]
        self.assertEqual(record["signals"], ids)
        self.assertEqual(len(record["trace"]), 6)
        trace = next(row for row in record["trace"] if row["signal_id"] == ids[0])
        self.assertEqual(trace["direction"], "lead_with_benefit")
        evidence = next(
            r for r in self.state()["decisions"] if r["signal_id"] == ids[0]
        )["evidence"]
        self.assertTrue(set(evidence) <= set(record["evidence_ids"]))
        self.assertNotIn("Local text stays here", json.dumps(record))

    def test_conflicting_sixth_lesson_blocks_and_preserves_both_signals(self):
        ids = self.reviewed_accounts(conflict=True)
        result = self.preview()
        self.assertEqual(result["memory"]["status"], "review")
        self.assertEqual(result["memory"]["signals"], ids)
        self.assertIn("Several reviewed directions", str(result["requests"]))
        self.assertNotIn(
            "Lead with the specific approved benefit", str(result["requests"])
        )
        self.assertNotIn("Open with a single concrete", str(result["requests"]))
        self.post.assert_not_called()
