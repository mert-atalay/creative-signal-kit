"""Old releases may leave an exclusive marker after an interrupted result."""

import json
from pathlib import Path
import subprocess
import sys
from unittest import TestCase

import ads_folder as made
import test_many_ads as many
import test_result_integrity as fixtures
from src.creative_signal.result_writer import result_writer


class LegacyResultWriter(TestCase):
    def test_marker_allows_only_the_checked_reading_path(self):
        c = many.Command()
        c.setUp()
        self.addCleanup(c.doCleanups)
        made.write(c.ads, [made.ad(1)], made.days(1))
        c.confirm()
        root = c.workspace / "ads"
        label = c.run_kit("save-labels", "--with", "assistant")
        marker = root / "brief-results.lock"
        with result_writer(root):
            marker.touch()
            with self.assertRaisesRegex(ValueError, "Another result"):
                c.label(label)
        original = json.loads((root / "records/ad-001.json").read_bytes())
        c.label(label)
        after = json.loads((root / "records/ad-001.json").read_bytes())
        self.assertTrue(after["versions"][0]["vision"])
        after["versions"][0]["vision"] = None
        self.assertEqual(after, original)
        made.write(c.ads, [made.ad(1, Permission="no")], made.days(1, spend="15.50"))
        with self.assertRaisesRegex(ValueError, "result_writer"):
            c.confirm()
        self.assertEqual(marker.read_bytes(), b"")
        self.assertEqual(
            json.loads((root / "records/ad-001.json").read_bytes())["days"],
            original["days"],
        )

    def test_reading_path_rejects_rights_changes_and_unexpected_marker_data(self):
        import tempfile
        from src.creative_signal.result_writer import vision_writer

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            before = {"versions": [{"permission": "documented", "vision": None}]}
            different = {"versions": [{"permission": "restricted", "vision": None}]}
            marker = root / "brief-results.lock"
            marker.touch()
            with self.assertRaisesRegex(ValueError, "Only the reading"):
                with vision_writer(root, before, different):
                    self.fail("Rights cannot change while saving labels")
            marker.write_bytes(b"preserve")
            with self.assertRaisesRegex(ValueError, "Unexpected legacy"):
                with vision_writer(root, before, before):
                    self.fail("Only the original empty marker is supported")
            self.assertEqual(marker.read_bytes(), b"preserve")

    def test_read_only_check_and_operator_archival(self):
        import src.creative_signal.evidence_context as ec

        c = fixtures.ResultIntegrity()
        c.setUp()
        self.addCleanup(c.doCleanups)
        c.load()
        root = c.case.workspace / "ads"
        marker = root / "brief-results.lock"
        marker.touch()

        def inspect():
            return subprocess.run(
                [
                    sys.executable,
                    "-B",
                    "-m",
                    "src.creative_signal.result_writer",
                    "--workspace",
                    str(root.parent),
                ],
                cwd=Path(__file__).resolve().parents[1],
                text=True,
                capture_output=True,
                timeout=20,
            )

        from src.creative_signal.result_writer import inspect_history

        self.assertEqual(inspect_history(root.parent)["receipts"], 0)
        preview = c.call()
        c.save(preview, refuse=True)
        marker.rename(root / "marker-first")
        saved = c.save(preview)
        marker.touch()
        log = root / "brief-results.jsonl"
        before = log.read_bytes()
        proposal = ec.link(root.parent, "brief-001", "flight", "cost_per_inquiry")
        with self.assertRaisesRegex(ValueError, "result_writer"):
            ec.link(
                root.parent,
                "brief-001",
                "flight",
                "cost_per_inquiry",
                confirm=proposal["confirmation"],
            )
        files = lambda: {k: k.read_bytes() for k in root.rglob("*") if k.is_file()}
        state = files()
        run = inspect()
        self.assertEqual(run.returncode, 0, run.stderr)
        status = json.loads(run.stdout)
        self.assertTrue(status["legacy_marker"])
        self.assertIsNone(status["writers_stopped"])
        self.assertEqual(status["receipts"], 1)
        self.assertFalse(status["saved"])
        self.assertEqual(files(), state)
        log.write_bytes(before[:-1])
        self.assertNotEqual(inspect().returncode, 0)
        self.assertEqual(log.read_bytes(), before[:-1])
        self.assertTrue(marker.exists())
        log.write_bytes(before)
        marker.rename(root / "marker-archived")
        self.assertEqual(
            c.call(history=True)["history"][-1]["receipt"], saved["receipt"]
        )
        self.assertEqual(log.read_bytes(), before)
