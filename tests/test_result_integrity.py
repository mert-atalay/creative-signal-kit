"""External acceptance checks for a local fictional brief and its measured ad."""

import json
import subprocess
import sys
from datetime import date
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

import ads_folder as made
import kit
import test_next_briefs as fixtures


class ResultIntegrity(TestCase):
    def setUp(self):
        case = self.case = fixtures.Briefs()
        with patch("src.creative_signal.ad_import._today", return_value="2026-10-15"):
            case.setUp()
            self.addCleanup(case.doCleanups)
            case.with_results()
            case.tag()
        with patch("src.creative_signal.ad_briefs._today", return_value="2026-10-16"):
            case.save(
                case.brief(evidence="own_result", judge_by="result", format="static")
            )
            selection = case.run_kit("next-briefs", "--choose", "brief-001")
        self.original = selection["result_targets"]["brief-001"]
        self.assertEqual(self.original["chosen_on"], "2026-10-16")

    def load(
        self,
        *,
        read_on="2026-11-21",
        details=None,
        counts=None,
        metric="Website leads, 7-day click",
        spend="10.50",
    ):
        folder = self.case.ads
        made.write(folder, [made.ad(1), made.ad(2), made.ad(3, **(details or {}))])
        days = made.days(3, 10, start=date(2026, 10, 17), spend=spend)
        if metric:
            header = (*made.RESULTS, f"Results ({metric})")
            rows = [
                [*day, count]
                for day, count in zip(days, counts or [4] * 10, strict=True)
            ]
        else:
            header, rows = made.RESULTS, days
        made.table(folder / "results.csv", header, rows)
        self.case.confirm("--read-on", read_on)

    def call(self, *args, history=False, refuse=False):
        script = Path(kit.__file__).resolve().parent / "tools" / "brief_result.py"
        cmd = [
            sys.executable,
            "-B",
            str(script),
            "--workspace",
            str(self.case.workspace),
            "brief-001",
        ]
        if not history:
            cmd.extend(
                ["--ad", "ad-003-v1", "--from", "2026-10-17", "--to", "2026-10-26"]
            )
        reply = subprocess.run(
            [*cmd, *args], capture_output=True, text=True, timeout=20
        )
        self.assertNotIn("Traceback", reply.stderr)
        if refuse:
            self.assertNotEqual(reply.returncode, 0, reply.stdout[:500])
            return
        self.assertEqual(reply.returncode, 0, reply.stderr)
        return json.loads(reply.stdout)

    def save(self, preview, *, correction=False, refuse=False):
        self.assertTrue(
            preview.get("preview_code"), "Need a code for the preview a person saw"
        )
        extra = ["--correct"] if correction else []
        return self.call(
            *extra,
            "--confirm",
            "--preview-code",
            preview["preview_code"],
            refuse=refuse,
        )

    def latest(self):
        rows = self.case.run_kit("next-briefs")["what_we_learned"]
        self.assertEqual(len(rows), 1)
        return rows[0]

    def assert_withheld(self, row):
        self.assertEqual(row["outcome"], "cannot_compare")
        self.assertIsNone(row.get("observed"))

    def test_no_observation_before_ad_creation(self):
        self.load(details={"Created": "2026-11-01"})
        self.assert_withheld(self.call())
        self.assertEqual(self.call(history=True)["history"], [])

    def test_later_creation_date_correction_invalidates_next_brief(self):
        self.load()
        self.assertEqual(self.save(self.call())["outcome"], "worked")
        self.load(read_on="2026-11-24", details={"Created": "2026-11-01"})
        self.assert_withheld(self.latest())
        current = self.call(history=True)
        self.assert_withheld(current)
        self.assertEqual([r["outcome"] for r in current["history"]], ["worked"])

    def test_final_day_read_before_close_needs_fresh_export(self):
        self.load(read_on="2026-10-26")
        self.assert_withheld(self.call())
        self.load(read_on="2026-10-27", counts=[4] * 9 + [5])
        saved = self.save(self.call())
        self.assertEqual(saved["observed"]["results"], 41)

    def test_newer_spend_alone_cannot_complete_a_partial_result_count(self):
        self.load(read_on="2026-10-26")
        self.load(read_on="2026-11-21", metric=None, spend="11.00")
        self.assert_withheld(self.call())

    def test_today_cost_preference_cannot_invalidate_a_frozen_target(self):
        self.load(details={"Created": "2026-10-17"})
        self.case.run_kit("good-cost", "1")
        preview = self.call()
        self.assertEqual(preview["outcome"], "worked")
        self.assertEqual(preview["target"], self.original)
        self.save(preview)
        self.case.run_kit("good-cost", "20")
        self.assertEqual(self.latest()["outcome"], "worked")
        self.load(read_on="2026-11-24", counts=[1] * 10, spend="21.00")
        self.assert_withheld(self.latest())
        corrected = self.save(self.call("--correct"), correction=True)
        self.assertEqual(corrected["target"], self.original)
        self.assertEqual(corrected["outcome"], "missed")
        self.assertEqual(self.latest()["outcome"], "missed")
        self.assertEqual(
            [row["observed"]["results"] for row in self.call(history=True)["history"]],
            [40, 10],
        )

    def test_a_high_cost_with_few_results_is_no_miss_yet(self):
        """10.50 is over the line of 8.52. With 10 results, luck can still do that."""
        self.load(counts=[1] * 10)
        found = self.call()
        self.assertEqual(found["observed"]["results"], 10)
        self.assertEqual(found["outcome"], "inconclusive")
        self.load(read_on="2026-11-24", counts=[1] * 10, spend="21.00")
        self.assertEqual(self.call()["outcome"], "missed")

    def test_different_counting_rule_still_invalidates_observation(self):
        self.load()
        self.save(self.call())
        self.load(read_on="2026-11-24", metric="Website leads, 1-day click")
        self.assert_withheld(self.latest())
        self.assert_withheld(self.call("--correct"))

    def test_unconfirmed_or_stale_preview_cannot_save_another_result(self):
        self.load()
        old = self.call()
        self.assertEqual(old["outcome"], "worked")
        self.call("--confirm", refuse=True)
        self.load(read_on="2026-11-24", counts=[1] * 10, spend="21.00")
        self.save(old, refuse=True)
        self.assertEqual(self.call(history=True)["history"], [])
        fresh = self.call()
        self.assertNotEqual(old["preview_code"], fresh["preview_code"])
        self.assertEqual(self.save(fresh)["outcome"], "missed")

    def test_stale_correction_rejected_even_with_equal_new_totals(self):
        self.load()
        self.save(self.call())
        self.load(read_on="2026-11-24", counts=[1] * 10, spend="21.00")
        old = self.call("--correct")
        self.load(read_on="2026-11-25", counts=[2, 0] + [1] * 8, spend="21.00")
        self.save(old, correction=True, refuse=True)
        self.assertEqual(len(self.call(history=True)["history"]), 1)
        new = self.call("--correct")
        self.assertEqual(new["observed"], old["observed"])
        self.assertEqual(self.save(new, correction=True)["outcome"], "missed")
        self.assertEqual(self.latest()["observed"]["results"], 10)
