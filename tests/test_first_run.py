"""Run the documented starter path against the same files the offline demo uses."""

import csv
import json
import os
import tempfile
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from kit import execute, parser
from src.creative_signal.contracts import ROOT, read
from src.creative_signal.metrics import _read, _totals


class FirstRun(TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        self.base = ROOT / "examples/board"
        self.photo = self.base / "art/frame-0.webp"
        self.review = self.directory / "review"
        self.results = self.directory / "report"
        self.draft = self.review / "draft.json"
        self.csv = self.base / "delivery.csv"

    def cli(self, *argv):
        return execute(parser().parse_args(list(map(str, argv))))

    def first(self, *flags):
        return self.cli(
            "first-ad",
            self.photo,
            "--brief",
            self.base / "first-ad.json",
            "--output",
            self.review,
            *flags,
        )

    def match(self, *flags):
        return self.cli(
            "match",
            self.draft,
            self.csv,
            "--status",
            "archived",
            "--output",
            self.results,
            *flags,
        )

    def test_try_demo_and_doctor_without_external_calls_or_credential_values(self):
        with patch("webbrowser.open") as launch:
            self.cli("launch")
            self.assertTrue(launch.call_args.args[0].startswith("file:"))
        with patch.dict(
            os.environ, {"GEMINI_API_KEY": "secret-placeholder"}, clear=True
        ):
            path = self.directory / "setup.html"
            data = self.cli("doctor", "--html", path)
            receipt = path.read_text(encoding="utf8")
            self.assertIn("Access untested", receipt)
            self.assertNotIn("secret-placeholder", receipt)
            self.assertNotIn("<script", receipt)
            self.assertNotIn("https://", receipt)
            self.assertFalse(data["network"])
            self.assertIn("untested", data["optional_settings"]["gemini"]["state"])
            self.assertNotIn("secret-placeholder", json.dumps(data))
            self.assertIn(
                "META_ACCESS_TOKEN", data["optional_settings"]["meta"]["missing"]
            )

    def test_actual_workspace_prompts_for_copy_and_defaults_to_no_thumbnail(self):
        workspace = self.directory / "workspace"
        self.cli("onboard", workspace, "--answers", ROOT / "examples/onboarding.json")
        with patch(
            "builtins.input", side_effect=["Check the entrance", "Try a class", ""]
        ):
            r = self.cli(
                "--workspace",
                workspace,
                "first-ad",
                self.photo,
                "--output",
                self.review,
            )
        self.assertFalse(r["local_preview"])
        u = read(self.draft)["units"][0]
        self.assertEqual(u["copy"]["primary"], "Try a class")
        self.assertEqual(u["checks"]["rights"], "unknown")
        self.assertNotIn(
            '"preview":"', (self.review / "review.html").read_text(encoding="utf8")
        )

    def test_confirm_only_reviewed_subset(self):
        with patch("builtins.input", return_value="yes"):
            self.first()
        before = self.draft.read_bytes()
        self.assertIn("/9j/", (self.review / "review.html").read_text(encoding="utf8"))
        plan = self.match()
        self.assertFalse(self.results.exists())
        self.assertEqual(
            (plan["matched_rows"], plan["excluded_rows"], plan["timezone"]),
            (28, 140, "UTC"),
        )
        self.assertEqual(plan["uses"][0]["market"], "northport")
        with self.assertRaisesRegex(ValueError, "confirmation"):
            self.match("--confirm", "incorrect")
        self.match("--confirm", plan["confirmation"], "--previews", self.photo)
        self.assertEqual(self.draft.read_bytes(), before)
        out = read(self.results / "verified-batch.json")
        self.assertEqual(out["units"][0]["status"], "archived")
        self.assertFalse(out["inventory"]["complete"])
        self.assertFalse(read(self.results / "receipt.json")["approval"])
        html = (self.results / "board.html").read_text(encoding="utf8")
        self.assertIn("/9j/", html)
        self.assertNotIn("Change the pull.", html)
        rows, _, _ = _read(self.results / "delivery.csv", "demo")
        self.assertEqual({r["revision_id"] for r in rows}, {"field"})
        self.assertEqual(len(rows), 28)
        with self.assertRaisesRegex(ValueError, "new output"):
            self.match("--confirm", plan["confirmation"])

    def change(self, key, value, index=0):
        with self.csv.open(newline="", encoding="utf8") as f:
            rows = list(csv.DictReader(f))
        rows[index][key] = value
        self.csv = self.directory / "edited.csv"
        with self.csv.open("w", newline="", encoding="utf8") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)

    def test_changes_in_delivery_expire_confirmation(self):
        self.first("--no-preview")
        plan = self.match()
        self.change("spend", "200.22")
        with self.assertRaisesRegex(ValueError, "confirmation"):
            self.match("--confirm", plan["confirmation"])
        self.assertFalse(self.results.exists())

    def test_no_matches_no_confirmation(self):
        self.first("--no-preview")
        draft = read(self.draft)
        draft["units"][0]["revision_id"] = "no-match"
        self.draft.write_text(json.dumps(draft))
        plan = self.match()
        self.assertFalse(plan["valid"])
        self.assertNotIn("confirmation", plan)
        self.assertFalse(self.results.exists())

    def test_mixed_scope_or_reused_usage_rejected(self):
        self.first("--no-preview")
        self.change("currency", "CAD")
        with self.assertRaisesRegex(ValueError, "one platform"):
            self.match()
        self.change("currency", "USD")
        self.change("revision_id", "different")
        with self.assertRaisesRegex(ValueError, "multiple revisions"):
            self.match()

    def test_mismatched_objective_and_no_permission_for_board_cover(self):
        self.first("--no-preview")
        with self.assertRaisesRegex(ValueError, "preview|documented"):
            self.match(
                "--confirm", self.match()["confirmation"], "--previews", self.photo
            )
        batch = read(self.draft)
        batch["units"][0]["intent"]["objective"] = "awareness"
        self.draft.write_text(json.dumps(batch))
        with self.assertRaisesRegex(ValueError, "Objective"):
            self.match()
        self.assertFalse(self.results.exists())

    def test_restricted_rights_stay_restricted(self):
        spec = read(self.base / "first-ad.json")
        spec["checks"]["rights"] = "restricted"
        src = self.directory / "brief.json"
        src.write_text(json.dumps(spec))
        with self.assertRaisesRegex(ValueError, "Restricted"):
            self.cli(
                "first-ad",
                self.photo,
                "--brief",
                src,
                "--preview",
                "--output",
                self.review,
            )
        self.assertFalse(self.review.exists())

    def test_published_example_uses_rates_from_the_same_window(self):
        rows, _, _ = _read(self.csv, "demo")
        for rev, expected in [
            ("field", (1.76, 11.91, 57)),
            ("detail", (1.74, 8.53, 61)),
        ]:
            values = _totals(
                [
                    r
                    for r in rows
                    if r["revision_id"] == rev
                    and "2026-04-13" <= str(r["day"]) <= "2026-04-26"
                ]
            )
            self.assertEqual(
                (
                    round(values["outbound_ctr_pct"], 2),
                    round(values["cost_per_qualified_inquiry"], 2),
                    values["qualified_inquiries"],
                ),
                expected,
            )
