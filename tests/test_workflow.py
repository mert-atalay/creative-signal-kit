"""Smoke the paths in the getting-started guide using only synthetic pixels."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from PIL import Image
import json
from kit import parser, execute
from src.creative_signal.contracts import ROOT


class Workflow(TestCase):
    def setUp(self):
        ctx = TemporaryDirectory()
        self.addCleanup(ctx.cleanup)
        self.d = Path(ctx.name) / "private"
        execute(parser().parse_args(["init", str(self.d)]))
        self.image = self.d / "test.png"
        Image.new("RGB", (1080, 1350), "#173A39").save(self.image)
        self.src = self.d / "brief.json"
        self.batch = self.d / "batch.json"

    def cmd(self, *args):
        return execute(
            parser().parse_args(
                ["--brand", str(self.d / "brand.json"), *map(str, args)]
            )
        )

    def prep(self):
        self.cmd("prepare", self.src, "--media", self.image, "--output", self.batch)

    def test_report(self):
        self.prep()
        self.assertEqual(
            self.cmd("review", self.batch)["results"][0]["grade"], "Refine"
        )
        report = self.d / "out.html"
        self.cmd("report", self.batch, "--output", report)
        self.assertIn("Batch only", report.read_text())
        self.assertNotIn(str(self.d), report.read_text())
        with self.assertRaises(ValueError):
            self.cmd("report", self.batch, "--output", report)

    def test_optional_thumbnails(self):
        self.prep()
        out = self.d / "report.html"
        b = json.loads(self.batch.read_text())
        name = b["units"][0]["revision_id"]
        reason = f"- Picture 1: The rights of {name} aren't documented in this batch."
        with self.assertRaisesRegex(ValueError, reason):
            self.cmd("report", self.batch, "--output", out, "--previews", self.image)
        b["units"][0]["checks"]["rights"] = "documented"
        self.batch.write_text(json.dumps(b))
        # The same picture twice is no mistake.
        twice = [self.image, self.image]
        self.cmd("report", self.batch, "--output", out, "--previews", *twice)
        self.assertIn('"preview":', out.read_text())

    def test_csv_html(self):
        path = self.d / "metrics.html"
        obj = execute(
            parser().parse_args(
                [
                    "analyze",
                    str(ROOT / "examples/driftloom.json"),
                    str(ROOT / "examples/delivery.csv"),
                    "--html",
                    str(path),
                    "--split",
                    "headline_tactic",
                ]
            )
        )
        self.assertTrue(path.exists())
        self.assertEqual(len(obj["scopes"][0]["groups"]), 2)

    def test_write_local_mock(self):
        with (
            patch.dict("os.environ", {"GEMINI_API_KEY": "synthetic"}),
            patch(
                "src.creative_signal.gemini.GeminiObserver.write", return_value="Draft"
            ) as writer,
        ):
            args = [
                "write",
                "brief-synthesis",
                self.d / "assignment.txt",
                "--model",
                "mock",
                "--output",
                self.d / "draft.md",
            ]
            with self.assertRaises(ValueError):
                self.cmd(*args)
            writer.assert_not_called()
            self.cmd(*args, "--allow-upload")
            self.assertEqual((self.d / "draft.md").read_text(), "Draft")
            self.assertIn("needs", writer.call_args.kwargs["brief"])
            self.assertNotIn("GEMINI_API_KEY", writer.call_args.kwargs["brief"])

    def test_append(self):
        self.prep()
        brief = json.loads(self.src.read_text())
        brief["revision_id"] = "draft-b"
        self.src.write_text(json.dumps(brief))
        target = self.d / "pair.json"
        self.cmd(
            "prepare",
            self.src,
            "--media",
            self.image,
            self.image,
            "--append",
            self.batch,
            "--output",
            target,
        )
        result = self.cmd("review", target)
        self.assertEqual(len(result["results"]), 2)
        self.assertEqual(
            result["results"][0]["comparisons"][0]["relationship"], "shared_asset"
        )
