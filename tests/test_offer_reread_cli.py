"""A second reading is a local preview until a person explicitly replaces labels."""

import json
import subprocess
import sys
from hashlib import sha256
from pathlib import Path
from unittest import TestCase

import ads_folder
import test_many_ads
from src.creative_signal.contracts import ROOT
from test_offer_reread import CTA, DISCOUNT, LIMIT, SAVE, TITLE, reading, still


class Preview(TestCase):
    def test_assistant_round_trip_in_a_fictional_workspace(self):
        case = test_many_ads.Command()
        case.setUp()
        self.addCleanup(case.doCleanups)
        ad = ads_folder.ad(1, Headline=TITLE, Button=CTA, **{"Post text": SAVE})
        ads_folder.write(case.ads, [ad], ads_folder.days(1))
        case.confirm()
        job = case.run_kit("save-labels", "--with", "assistant")
        source = job["to_label"][0]
        before = still()["vision"]
        before["axes"]["offer_type"] = dict(
            value="none", confidence=0.92, evidence_ids=["scene"]
        )
        before["segments"] = [dict(part=1, tags={})]
        name = source["ad"]
        path = case.home / "reply.json"
        prior = {k: before[k] for k in ("evidence", "axes", "segments", "inspection")}
        path.write_text(
            json.dumps({name: dict(prior, code=source["code"])}), encoding="utf8"
        )
        saved = case.run_kit("save-labels", "--labels", path, "--assistant", "offline")
        shared = saved["offers_to_reread"][0]["inventory"]

        def run(*options, fail=False):
            args = [
                sys.executable,
                str(ROOT / "tools/recheck_offer.py"),
                "--workspace",
                str(case.workspace),
                "--ad",
                name,
                *map(str, options),
            ]
            proc = subprocess.run(
                args, capture_output=True, encoding="utf8", timeout=30
            )
            if fail:
                self.assertNotEqual(proc.returncode, 0)
                self.assertNotIn("Traceback", proc.stderr)
                self.assertFalse(proc.stdout)
                return
            self.assertEqual(proc.returncode, 0, proc.stderr)
            result = json.loads(proc.stdout)
            for key in ("network", "saved", "approval"):
                self.assertIs(result[key], False)
            return result

        def snapshot():
            return {
                f: sha256(f.read_bytes()).digest()
                for f in case.workspace.rglob("*")
                if f.is_file()
            }

        unchanged = snapshot()
        preview = run()
        self.assertEqual(preview["inventory"], shared)
        self.assertEqual(
            [x["text"] for x in shared["lines"]], [TITLE, SAVE, CTA, LIMIT]
        )
        reply = reading(still(), code=shared["code"])
        path.write_text(json.dumps(reply), encoding="utf8")
        check = run("--reply", path)
        self.assertEqual(check["before"]["offer_status"], "unknown")
        self.assertTrue(check["after"]["commercially_supported"])
        draft = check["draft"]
        self.assertEqual(draft[name]["axes"]["offer_type"]["value"], DISCOUNT)
        self.assertEqual(
            draft[name]["axes"]["asset_type"], before["axes"]["asset_type"]
        )
        self.assertEqual(snapshot(), unchanged)

        path.write_text(json.dumps(dict(reply, code="stale")), encoding="utf8")
        run("--reply", path, fail=True)
        self.assertEqual(snapshot(), unchanged)
        path.write_text(json.dumps(draft), encoding="utf8")
        case.run_kit(
            "save-labels",
            "--replace",
            "--labels",
            path,
            "--assistant",
            "offline",
            "--locale",
            check["locale"],
        )
        self.assertEqual(run()["inventory"]["lines"], shared["lines"])
        Path(preview["original"]).write_bytes(b"different fictional still")
        run(fail=True)
