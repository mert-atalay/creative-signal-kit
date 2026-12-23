"""Regression cases for existing histories, daily re-exports and reviewer actions."""

import csv
import json
import sqlite3
from contextlib import closing
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import kit
from examples.learning.build import DAY, METRIC, inputs, review_example
from src.creative_signal import context, ledger
from src.creative_signal.contracts import ROOT


class IntegrityTests(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.home = self.root / "shop"
        self.files, self.brand, self.tax, self.batch = inputs(self.home)
        self.source = self.files.inbox / "april.csv"
        self.enterContext(
            patch("src.creative_signal.learning.now", return_value=DAY + "T12:00:00Z")
        )

    def cli(self, *args):
        return kit.execute(
            kit.parser().parse_args(["--workspace", str(self.home), *map(str, args)])
        )

    def snap(self, day=DAY):
        return context.build(self.files.db, self.brand, self.tax, day, "northport")

    def learn(self, outcome="supported"):
        self.cli("learn", "sync")
        review_example(
            self.files, self.brand, self.tax, "northport", "test", "2026-05-03"
        )
        if outcome:
            review_example(
                self.files,
                self.brand,
                self.tax,
                "northport",
                outcome,
                "2026-05-07",
                "Private comment",
                "lead_with_demonstration"
                if outcome == "supported"
                else "avoid_question",
            )

    def reexport(self, date=DAY, change=None):
        with self.source.open(encoding="utf8", newline="") as f:
            rows = [dict(row, data_through=date) for row in csv.DictReader(f)]
        if change:
            change(rows)
        target = self.files.inbox / ("new-" + date + ".csv")
        with target.open("w", encoding="utf8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        return self.cli("learn", "sync")

    def preview(self):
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
            self.root / "next.json",
        )

    def test_unchanged_reexports_preserve_review_and_current_receipts(self):
        self.learn()
        before = self.snap()
        plan = self.preview()
        original = self.snap("2026-05-07")
        baseline = self.cli("learn", "sync")["open_tests"]
        for through in ("2026-05-09", DAY):
            result = self.reexport(through)
            self.assertEqual(result["open_tests"], baseline)
            now = self.snap()
            self.assertNotEqual(now["context_id"], before["context_id"])
            self.assertEqual(self.snap("2026-05-07"), original)
            (prior,) = before["decisions"]
            (decision,) = now["decisions"]
            self.assertNotIn("historical_evidence", decision)
            self.assertEqual(decision["signal_id"], prior["signal_id"])
            self.assertNotEqual(decision["evidence"], prior["evidence"])
            self.assertEqual(decision["evidence_through"], prior["evidence_through"])
            self.assertEqual(decision["evidence"], now["suggestions"][0]["evidence"])
            self.assertTrue(set(decision["evidence"]) <= now["evidence"].keys())
            self.assertEqual(
                {
                    fact["scope"]["data_through"]
                    for fact in now["evidence"].values()
                    if "scope" in fact
                },
                {through},
            )
            current = self.preview()
            self.assertEqual(current["memory"]["status"], "ready")
            self.assertEqual(current["requests"], plan["requests"])
            self.assertIn(
                "Open with the observable action", json.dumps(current["requests"])
            )
            self.assertNotIn("Private comment", json.dumps(current["requests"]))
            self.assertNotIn("use-detail", json.dumps(now))
            self.assertEqual(current["requests_sent"], 0)
        self.assertEqual(self.cli("learn", "sync")["imported_files"], 0)
        stored = context._lessons(self.files.db, self.brand, self.tax, DAY)
        self.assertEqual(stored[prior["signal_id"]]["evidence"], prior["evidence"])

    def test_cutoffs_backfilled_on_or_before_the_review_day(self):
        # Data often arrives days after its reporting cutoff. Looking up the
        # latest row on the decision date can now find a different export.
        self.cli("learn", "sync")
        review_example(
            self.files, self.brand, self.tax, "northport", "test", "2026-05-10"
        )
        review_example(
            self.files,
            self.brand,
            self.tax,
            "northport",
            "supported",
            "2026-05-11",
            "Private comment",
            "lead_with_demonstration",
        )
        key = self.snap()["decisions"][0]["signal_id"]
        for through in ("2026-05-09", "2026-05-10", DAY):
            self.reexport(through)
            self.assertEqual(self.snap()["suggestions"][0]["signal_id"], key)
            self.assertEqual(self.preview()["memory"]["status"], "ready")

    def test_negative_reviewer_direction_survives_refresh(self):
        self.learn("contradicted")
        self.reexport()
        self.assertIn("Use a statement", json.dumps(self.preview()["requests"]))
        self.assertEqual(
            self.snap()["suggestions"][0]["decision"]["decision"], "contradicted"
        )

    def test_reexport_does_not_reset_expiry_or_allow_mixed_cutoffs(self):
        self.learn()

        def one_arm(rows):
            rows[:] = [r for r in rows if r["revision_id"] == "detail"]

        self.reexport(change=one_arm)
        self.assertFalse(self.snap()["suggestions"])
        self.assertEqual(self.preview()["memory"]["status"], "review")
        self.reexport("2026-05-11")
        self.assertFalse(self.snap()["suggestions"])
        self.reexport()
        self.assertEqual(self.preview()["memory"]["status"], "ready")
        expired = self.snap("2026-06-15")
        self.assertFalse(expired["suggestions"])

    def test_equal_totals_with_changed_daily_values_require_a_review(self):
        self.learn()

        def adjust(rows):
            rows[0]["outbound_clicks"], rows[1]["outbound_clicks"] = (
                rows[1]["outbound_clicks"],
                rows[0]["outbound_clicks"],
            )

        before = self.snap()
        self.reexport(change=adjust)
        after = self.snap()
        self.assertEqual(
            before["suggestions"][0]["comparison"],
            after["suggestions"][0]["comparison"],
        )
        self.assertIsNone(after["suggestions"][0]["decision"])
        self.assertTrue(after["decisions"][0]["historical_evidence"])
        self.assertEqual(self.preview()["memory"]["status"], "review")
        self.assertNotIn(
            "Open with the observable action", json.dumps(self.preview()["requests"])
        )

    def test_attribution_change_requires_review_even_for_identical_values(self):
        self.learn()

        def attribution(rows):
            for row in rows:
                row["attribution"] = "revised-window"

        self.reexport(change=attribution)
        self.assertIsNone(self.snap()["suggestions"][0]["decision"])
        self.assertEqual(self.preview()["memory"]["status"], "review")

    def test_result_on_refreshed_test_remains_attached_in_both_interfaces(self):
        self.learn(outcome=None)
        original = self.snap()["decisions"][0]
        self.reexport("2026-05-09")
        after = self.snap()
        self.assertEqual(after["suggestions"][0]["decision"]["decision"], "test")
        with self.assertRaisesRegex(ValueError, "workspace"):
            context.decide(
                self.files.db,
                self.brand,
                self.tax,
                after,
                original["signal_id"],
                "supported",
                DAY,
                "fixture-trial",
            )
        self.assertTrue(
            self.cli(
                "context",
                "decide",
                "--db",
                self.files.db,
                "--as-of",
                DAY,
                "--location",
                "northport",
                "--signal",
                original["signal_id"],
                "--decision",
                "supported",
                "--recorded-on",
                DAY,
                "--reference",
                "fixture-trial",
            )["saved"]
        )
        self.reexport()
        self.assertEqual(
            self.snap()["suggestions"][0]["decision"]["decision"], "supported"
        )
        self.assertEqual(self.preview()["memory"]["status"], "ready")

    def test_safe_display_and_voice_edits_after_empty_setup(self):
        self.source.unlink()
        self.cli("learn", "sync")
        self.brand.update(
            audience_labels={"commuters": "People who commute"},
            theme_labels={"small_repairs": "Small repairs"},
            voice=["Use clear everyday words"],
            palette=["#0A3D62", "#F5F6FA"],
        )
        (self.home / "brand.json").write_text(json.dumps(self.brand))
        self.assertTrue(self.cli("learn", "sync")["valid"])
        output = self.root / "writing.md"
        self.cli("packet", "brief-synthesis", "--output", output)
        self.assertIn("Use clear everyday words", output.read_text(encoding="utf8"))
        self.assertNotIn(b"Use clear everyday words", self.files.db.read_bytes())
        for name in ("settings_digest", "policy_digest", "colours_digest"):
            self.assertNotIn(name, self.snap())

    def test_colours_can_change_after_one_sync_of_an_older_ledger(self):
        self.learn()
        original = self.snap()
        # Releases before 1.3.0 pinned the colours along with the policy.
        pinned = {k: v for k, v in self.brand.items() if k != "voice"}
        with closing(sqlite3.connect(self.files.db)) as con:
            old = json.loads(con.execute("SELECT config FROM settings").fetchone()[0])
            old["policy_digest"] = ledger._digest([pinned, self.tax])
            con.execute("UPDATE settings SET config=?", (json.dumps(old),))
            con.commit()
        prior = self.files.db.read_bytes()
        self.assertEqual(self.snap(), original)
        self.assertEqual(self.files.db.read_bytes(), prior)
        brand_path = self.home / "brand.json"
        changed = dict(self.brand, palette=["#0A3D62"])
        brand_path.write_text(json.dumps(changed))
        with self.assertRaisesRegex(ValueError, "history-upgrades"):
            self.cli("learn", "sync")
        brand_path.write_text(json.dumps(self.brand))
        self.cli("learn", "sync")
        brand_path.write_text(json.dumps(changed))
        self.assertTrue(self.cli("learn", "sync")["valid"])
        self.brand = changed
        self.assertEqual(self.snap(), original)

    def test_legacy_ledger_needs_original_for_first_upgrade_then_accepts_safe_edits(
        self,
    ):
        self.learn()
        original = self.snap()
        # Emulate the exact previous settings format, retaining real recorded decisions.
        with closing(sqlite3.connect(self.files.db)) as con:
            old = json.loads(con.execute("SELECT config FROM settings").fetchone()[0])
            old.pop("policy_digest")
            con.execute("UPDATE settings SET config=?", (json.dumps(old),))
            con.commit()
        prior = self.files.db.read_bytes()
        self.assertEqual(self.snap(), original)
        self.assertEqual(self.files.db.read_bytes(), prior)
        brand_path = self.home / "brand.json"
        changed = dict(
            self.brand, voice=["Speak simply"], audience_labels={"commuters": "Riders"}
        )
        brand_path.write_text(json.dumps(changed))
        with self.assertRaisesRegex(ValueError, "Restore the original.*learn sync"):
            self.cli("learn", "sync")
        self.assertEqual(self.files.db.read_bytes(), prior)
        brand_path.write_text(json.dumps(self.brand))
        self.cli("learn", "sync")
        brand_path.write_text(json.dumps(changed))
        self.brand = changed
        self.assertEqual(self.snap(), original)
        self.assertTrue(self.reexport()["valid"])
        plan = self.preview()
        self.assertEqual(plan["memory"]["status"], "ready")
        self.assertIn("Speak simply", json.dumps(plan["requests"]))

    def test_scope_policy_and_identifier_changes_stay_strict(self):
        self.learn()
        for field, value in [
            ("version", "different"),
            ("audiences", ["new-audience"]),
            ("needs", {"repair": "What does a warranty cover?"}),
            ("themes", ["changed-meaning"]),
            ("claims", {}),
            ("policy", {**self.brand["policy"], "recent_days": 21}),
        ]:
            with (
                self.subTest(field=field),
                self.assertRaisesRegex(ValueError, "history-upgrades"),
            ):
                context.build(
                    self.files.db, {**self.brand, field: value}, self.tax, DAY
                )
        altered = deepcopy(self.tax)
        altered["axes"]["hook_tactic"].append("new-technique")
        with self.assertRaisesRegex(ValueError, "settings"):
            context.build(self.files.db, self.brand, altered, DAY)

    def pending_decision(self):
        self.cli("learn", "sync")
        s = self.snap()
        event = dict(
            schema="creative-signal/decision-v1",
            workspace_id=self.brand["workspace_id"],
            context_id=s["context_id"],
            as_of=DAY,
            location_filter="northport",
            objective_filter=None,
            primary_metric=METRIC,
            signal_id=s["suggestions"][0]["signal_id"],
            decision="test",
            recorded_on=DAY,
            reference=None,
        )
        d = self.root / "decision.json"
        d.write_text(json.dumps(event))
        return d, s

    def test_failed_dashboard_write_reports_already_saved_decision(self):
        d, _ = self.pending_decision()
        with patch(
            "src.creative_signal.learning.refresh",
            side_effect=OSError("private context"),
        ):
            outcome = self.cli("learn", "decide", d)
        self.assertFalse(outcome["valid"])
        self.assertTrue(outcome["saved"])
        self.assertIn("learn sync", outcome["next"])
        self.assertNotIn("private context", json.dumps(outcome))
        self.assertEqual(self.cli("learn", "sync")["decisions"], 1)

    def test_bad_inbox_blocks_decision_until_fixed_then_one_valid_write(self):
        d, s = self.pending_decision()
        bad = self.files.inbox / "incomplete.csv"
        bad.write_text("bad header")
        rejected = self.cli("learn", "decide", d)
        self.assertFalse(rejected["saved"])
        self.assertFalse(rejected["valid"])
        self.assertEqual(rejected["rejected_files"], 1)
        self.assertIn("No decision saved", rejected["next"])
        self.assertFalse(self.snap()["decisions"])
        self.assertEqual(self.snap()["context_id"], s["context_id"])
        bad.unlink()
        saved = self.cli("learn", "decide", d)
        self.assertTrue(saved["saved"] and saved["valid"])
        with self.assertRaisesRegex(ValueError, "out of date"):
            self.cli("learn", "decide", d)
        self.assertEqual(len(self.snap()["decisions"]), 1)
