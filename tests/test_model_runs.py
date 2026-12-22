"""Only tiny generated media and mock observations. No external traffic."""

import json
import os
import tempfile
from hashlib import sha256
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch

from PIL import Image

from src.creative_signal import gemini
from src.creative_signal.benchmark import benchmark
from src.creative_signal.contracts import ROOT, read
from tools.compare_models import compare


class ModelRunTests(TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.output = self.folder / "runs"
        self.post = self.enterContext(patch.object(gemini, "_post"))
        self.enterContext(patch.dict(os.environ, {"GEMINI_API_KEY": "dummy-key"}))
        media = self.folder / "local-only.png"
        Image.new("RGB", (8, 6), "navy").save(media)
        batch = read(ROOT / "examples/driftloom.json")
        unit = batch["units"][0]
        batch["units"] = [unit]
        unit["parts"][0].update(
            width=8, height=6, sha256=sha256(media.read_bytes()).hexdigest()
        )
        self.ref = unit["revision_id"]
        original = unit["vision"]
        unit["vision"] = None
        self.reply = {k: original[k] for k in ("axes", "evidence", "segments")}
        self.plan = dict(
            batch="batch.json",
            brand=str(ROOT / "config/brand.example.json"),
            taxonomy=str(ROOT / "config/taxonomy.json"),
            criteria="criteria.json",
            labels="sealed.json",
            split="development",
            cases=[dict(revision_id=self.ref, split="development", family="a")],
        )
        self.config = read(ROOT / "examples/model-run.json")
        self.config["media"] = {self.ref: [media.name]}
        self.methods = {
            "base": {"model": "gemini-test.1"},
            "alt": {"model": "gemini-test.2"},
        }
        self.config["methods"] = self.methods
        self.write("batch.json", batch)
        self.write(
            "criteria.json",
            dict(
                fields={
                    "axes.need": dict(kind="judged", goal="Match the visible need")
                },
                gates=dict(
                    min_families=2,
                    coverage=0.90,
                    supported_accuracy=0.95,
                    stability=0.95,
                    justified_abstention=0.95,
                    correct_skip=0.99,
                ),
            ),
        )

    def write(self, name, data):
        (self.folder / name).write_text(json.dumps(data), encoding="utf8")

    def run_plan(self, upload=True, cap=6):
        self.write("plan.json", self.plan)
        self.write("run.json", self.config)
        return compare(
            self.folder / "run.json",
            allow_upload=upload,
            output=self.output,
            max_calls=cap,
        )

    def test_preview_needs_no_labels_key_or_output(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}):
            preview = self.run_plan(upload=False, cap=None)
        self.assertEqual(preview["planned_calls"], 6)
        self.assertEqual(preview["attempted"], 0)
        self.post.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_fail_closed_before_upload(self):
        for cap in (None, 5):
            with self.assertRaises(ValueError):
                self.run_plan(cap=cap)
        with (
            patch.dict(os.environ, {"GEMINI_API_KEY": ""}),
            self.assertRaises(ValueError),
        ):
            self.run_plan()
        self.plan["comparison"] = "prompt"
        with self.assertRaises(ValueError):
            self.run_plan()
        self.plan["comparison"] = "model"
        (self.folder / "local-only.png").write_bytes(b"different")
        with self.assertRaises(ValueError):
            self.run_plan()
        self.post.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_changed_media_stays_local_and_original_trials_are_preserved(self):
        def change_after_first(**kwargs):
            (self.folder / "local-only.png").write_bytes(b"changed")
            return self.reply

        with patch.object(
            gemini.GeminiObserver, "observe", side_effect=change_after_first
        ) as send:
            summary = self.run_plan()
        self.assertEqual(send.call_count, 1)
        self.assertEqual((summary["attempted"], summary["failed"]), (1, 5))
        log = (self.output / "attempts.jsonl").read_text(encoding="utf8")
        self.assertEqual(log.count("input_error"), 5)

    def test_reject_prompt_link_to_reference_file(self):
        self.methods["alt"]["examples"] = self.plan["labels"]
        with self.assertRaisesRegex(ValueError, "answer key"):
            self.run_plan()
        self.post.assert_not_called()

    def test_prompt_comparison_holds_model_fixed(self):
        (self.folder / "examples.txt").write_text(
            "A reviewed fictional example.", encoding="utf8"
        )
        self.methods["alt"]["examples"] = "examples.txt"
        with self.assertRaises(ValueError):
            self.run_plan()
        self.post.assert_not_called()
        self.plan["comparison"] = "prompt"
        self.methods["alt"]["model"] = self.methods["base"]["model"]
        with patch.object(
            gemini.GeminiObserver, "observe", return_value=self.reply
        ) as send:
            summary = self.run_plan()
        self.assertEqual(summary["failed"], 0)
        self.assertEqual(send.call_count, 6)
        prompts = [c.kwargs["instructions"] for c in send.call_args_list]
        self.assertNotIn("reviewed fictional", prompts[0])
        self.assertIn("reviewed fictional", prompts[1])
        self.assertEqual(prompts, prompts[:2] * 3)
        self.assertTrue(
            all("intent" not in c.kwargs["text"] for c in send.call_args_list)
        )

    def test_missing_is_recorded_once_and_scored(self):
        with patch.object(
            gemini.GeminiObserver,
            "observe",
            side_effect=[ValueError("private-error")] + [self.reply] * 5,
        ) as send:
            summary = self.run_plan()
        self.assertEqual(send.call_count, 6)
        self.assertEqual((summary["attempted"], summary["failed"]), (6, 1))
        self.assertTrue(
            all(c.kwargs == send.call_args_list[0].kwargs for c in send.call_args_list)
        )
        manifest = read(self.output / "manifest.json")
        first = self.output / manifest["methods"]["base"]["runs"][0]
        self.assertIsNone(read(first)["units"][0]["vision"])
        self.write(
            "sealed.json",
            [
                dict(
                    revision_id=self.ref,
                    field="axes.need",
                    state="answerable",
                    value="repair",
                )
            ],
        )
        score = benchmark(self.output / "manifest.json")
        result = score["methods"]["base"]["fields"]["axes.need"]["static"]
        self.assertEqual(result["incomplete"], 1)
        self.assertEqual(result["runs"][0]["missing"], 1)
        self.assertEqual(result["runs"][1]["matching"], 1)
        log = (self.output / "attempts.jsonl").read_text(encoding="utf8")
        self.assertEqual(log.count("observation_error"), 1)
        self.assertEqual(log.count("accepted"), 5)
        for private in ("dummy-key", "private-error", "local-only.png"):
            self.assertNotIn(private, json.dumps(summary) + log)
        if os.name == "posix":
            self.assertEqual(self.output.stat().st_mode & 0o077, 0)
            self.assertTrue(
                all((p.stat().st_mode & 0o077) == 0 for p in self.output.iterdir())
            )
        with self.assertRaises(FileExistsError):
            self.run_plan()
        self.post.assert_not_called()
