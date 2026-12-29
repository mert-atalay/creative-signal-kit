"""The guide's example works when somebody types it, word for word."""

import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless

from src.creative_signal.contracts import ROOT


def commands():
    text = (ROOT / "docs/many-ads.md").read_text(encoding="utf8")
    part = text.partition("## Try it with made-up ads")[2].partition("\n## ")[0]
    blocks = re.findall(r"```sh\n(.*?)```", part, re.S)
    lines = [line for block in blocks for line in block.splitlines()]
    return [shlex.split(line)[2:] for line in lines if line.startswith("python kit.py")]


class Example(TestCase):
    @skipUnless(shutil.which("ffprobe"), "The guide says that its video needs ffprobe.")
    def test_every_command_of_the_example(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        home, code, answers = Path(folder.name), "", []
        (home / "private").mkdir()
        shutil.copytree(ROOT / "examples", home / "examples")
        shutil.copytree(ROOT / "examples/many-ads/my-ads", home / "private/my-ads")
        for words in commands():
            words = [code if word == "CODE" else word for word in words]
            done = subprocess.run(
                [sys.executable, ROOT / "kit.py", *words],
                cwd=home,
                capture_output=True,
                env={**os.environ, "PYTHONUTF8": "1"},
            )
            self.assertEqual(done.returncode, 0, (words, done.stderr.decode()))
            answers.append(json.loads(done.stdout))
            code = answers[-1].get("confirmation", code)
        found = [a["answer"] for a in answers if "answer" in a]
        self.assertEqual(found[1], "Same picture, other words. The labels match")
        self.assertEqual(found[3], "No match in 10 of 12 ads")
