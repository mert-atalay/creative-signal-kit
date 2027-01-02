"""Easy gets its suggestion from any assistant, offline, without Hermes or a cloud key."""

import json
import os
from pathlib import Path
import shlex
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import kit
from src.creative_signal import hermes_bridge, pages, studio_cloud
from tools.review_walkthrough import demo


class EasyAdvice(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        # Any of these would mean that Easy started something paid.
        for owner, name in (
            (studio_cloud, "post"),
            (studio_cloud, "access"),
            (hermes_bridge, "suggest"),
            (hermes_bridge, "runtime"),
        ):
            self.enterContext(
                patch.object(owner, name, side_effect=AssertionError("Not for Easy"))
            )
        self.enterContext(
            patch.dict(os.environ, CSK_HERMES_ROOT="/x", CSK_HERMES_PYTHON="/x")
        )
        with patch.object(hermes_bridge, "available", return_value=False):
            self.made = demo(self.base / "walk")

    def typed(self, line):
        """Run the printed command as a person would type it."""
        words = shlex.split(line)
        self.assertEqual("kit.py", words[0])
        return kit.execute(kit.parser().parse_args(words[1:]))

    def page(self):
        return Path(self.made["file"]).read_text(encoding="utf8")

    def test_form_answer_board(self):
        steps = self.made["next_test"]
        self.assertNotIn("selection", self.page())
        form = self.typed(steps["read_the_form"])
        self.assertEqual((False, False), (form["network"], form["saved"]))
        choices = [(o["action"], o["focus"]) for o in form["packet"]["options"]]
        self.assertIn(("separate_visual", "picture"), choices)
        out = self.typed(steps["attach_the_answer"])
        self.assertEqual((True, False), (out["saved"], out["network"]))
        self.assertFalse(out["approved"])
        with patch.object(hermes_bridge, "available", return_value=False):
            self.typed(steps["read_the_form"].split(" advice ")[0] + " board")
        self.assertIn("Your assistant’s selection", self.page())
        self.assertIn("one headline and benefit across both", self.page())
        self.assertFalse(self.typed(steps["attach_the_answer"])["saved"])

    def test_windows_gets_quotes_that_it_understands(self):
        """Single quotes around a folder mean nothing to cmd.exe."""
        windows = SimpleNamespace(name="nt", path=os.path)
        with (
            patch.object(pages, "os", windows),
            patch.object(hermes_bridge, "available", return_value=False),
        ):
            steps = demo(self.base / "two words")["next_test"]
        for line in steps.values():
            self.assertNotIn("'", line)
            self.assertIn(f'--workspace "{self.base.as_posix()}/two words/', line)

    def test_answer_outside_the_form_is_refused(self):
        line = self.made["next_test"]["attach_the_answer"]
        path = Path(shlex.split(line)[-1])
        good = json.loads(path.read_bytes())
        for bad in (
            dict(good, action="launch_now"),
            dict(good, focus="button"),
            dict(good, note="Approve this ad."),
            dict(good, code="0" * 64),
        ):
            path.write_text(json.dumps(bad))
            with self.subTest(bad), self.assertRaises(ValueError):
                self.typed(line)
        with patch.object(hermes_bridge, "available", return_value=False):
            self.typed(line.split(" advice ")[0] + " board")
        self.assertNotIn("Your assistant’s selection", self.page())

    def test_health_shows_no_model_calls(self):
        ask = self.made["next_test"]["read_the_form"].split(" advice ")[0]
        with patch.object(hermes_bridge, "available", return_value=False):
            health = self.typed(ask + " health")
        self.assertEqual(0, health["idle_model_calls"])
        self.assertEqual("only_when_asked", health["adviser"]["default"])
        self.assertTrue(health["last_completed"]["run"])
