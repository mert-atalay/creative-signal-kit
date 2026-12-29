"""Independent end-to-end checks of brief-linked results using only synthetic imports."""

import json
import subprocess
import sys
from datetime import date
from decimal import Decimal
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

import ads_folder as made
import test_next_briefs as fixtures


class BriefMemory(TestCase):
    def setUp(self):
        self.case = fixtures.Briefs()
        self.case.setUp()
        self.addCleanup(self.case.doCleanups)
        self.case.with_results()
        self.case.tag()
        with patch("src.creative_signal.ad_briefs._today", return_value="2026-10-16"):
            self.case.save(
                self.case.brief(
                    evidence="own_result", judge_by="result", format="static"
                )
            )
            self.case.run_kit("next-briefs", "--choose", "brief-001")
        self.reload_period(4, "2026-11-21")

    def reload_period(self, results, as_of):
        made.write(self.case.ads, [made.ad(1), made.ad(2), made.ad(3)])
        rows = made.days(3, 10, start=date(2026, 10, 17))
        made.table(
            self.case.ads / "results.csv",
            (*made.RESULTS, "Results (Website leads, 7-day click)"),
            [[*row, results] for row in rows],
        )
        self.case.confirm("--read-on", as_of)

    def invoke(
        self,
        *args,
        history=False,
        revision="ad-003-v1",
        start="2026-10-17",
        expect_error=False,
    ):
        cmd = [
            sys.executable,
            "-B",
            str(Path(__file__).resolve().parents[1] / "tools" / "brief_result.py"),
            "--workspace",
            str(self.case.workspace),
            "brief-001",
        ]
        if not history:
            cmd += ["--ad", revision, "--from", start, "--to", "2026-10-26"]
        p = subprocess.run(cmd + list(args), capture_output=True, text=True, timeout=20)
        self.assertNotIn("Traceback", p.stderr)
        if expect_error:
            self.assertNotEqual(p.returncode, 0, p.stdout[:500])
            return None
        self.assertEqual(p.returncode, 0, p.stderr + p.stdout[:300])
        return json.loads(p.stdout)

    def test_preview_save_correct_and_reuse(self):
        preview = self.invoke()
        self.assertEqual(preview["observed"]["results"], 40)
        self.assertEqual(Decimal(str(preview["observed"]["spend"])), Decimal("105"))
        self.assertEqual(self.invoke(history=True)["history"], [])
        first = self.invoke("--confirm", "--preview-code", preview["preview_code"])
        self.assertEqual(first["ad"], "ad-003-v1")
        self.assertEqual(first["target"]["chosen_on"], "2026-10-16")
        self.assertEqual(len(self.invoke(history=True)["history"]), 1)
        self.reload_period(1, "2026-11-24")
        correction = self.invoke("--correct")
        changed = self.invoke(
            "--correct", "--confirm", "--preview-code", correction["preview_code"]
        )
        self.assertEqual(changed["target"], first["target"])
        self.assertEqual(changed["observed"]["results"], 10)
        history = self.invoke(history=True)["history"]
        self.assertEqual([r["observed"]["results"] for r in history], [40, 10])
        learned = self.case.run_kit("next-briefs")["what_we_learned"]
        self.assertIn("brief-001", json.dumps(learned))
        self.assertIn("ad-003-v1", json.dumps(learned))
        self.assertTrue(changed["next_test"])

    def test_out_of_period_or_absent_revision_not_linked(self):
        for bad in [{"start": "2026-10-15"}, {"revision": "ad-003-v7"}]:
            with self.subTest(**bad):
                self.invoke("--confirm", expect_error=True, **bad)
        self.assertEqual(self.invoke(history=True)["history"], [])
