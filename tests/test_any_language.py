"""An assistant reads the answers as UTF-8. Windows would write them in its own old code.

There an ad in another language stopped the command, and every “quote” arrived broken.
All of it is made up. The setting below stands for Windows.
"""

import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase, main

import ads_folder as made
import test_many_ads as many
from src.creative_signal.contracts import ROOT

WINDOWS = os.environ | dict(PYTHONIOENCODING="cp1252")
SAID = "Şık kupa – Ωμέγα ≥ 2 → 30 zł “şimdi”"


def run(*words, **more):
    return subprocess.run(
        [sys.executable, "-B", *map(str, words)],
        capture_output=True,
        env=WINDOWS,
        cwd=ROOT,
        timeout=120,
        **more,
    )


class AnyLanguage(TestCase):
    def loaded(self):
        case = many.Command("run_kit")
        case.setUp()
        self.addCleanup(case.doCleanups)
        ad = made.ad(1, **{"Ad name": SAID, "Headline": SAID, "Post text": SAID})
        made.write(case.ads, [ad], made.days(1))
        case.confirm()
        return case

    def test_the_answer_arrives_whole(self):
        words = ("--workspace", self.loaded().workspace, "ask-ads", "ad", "--ad", "ad-001")
        done = run("kit.py", *words)
        self.assertEqual(done.returncode, 0, done.stderr)
        found = json.loads(done.stdout.decode("utf8"))
        self.assertIn(SAID, str(found))

    def test_a_refusal_and_the_help_arrive_whole(self):
        done = run("kit.py", "check-ad", "none", "--headline", SAID, "--nothing-like", SAID)
        self.assertEqual(done.returncode, 2)
        self.assertIn(SAID, done.stderr.decode("utf8"))
        self.assertEqual(run("kit.py", "--help").stdout.decode("utf8")[:6], "usage:")

    def test_the_tools_that_answer_in_words(self):
        code = "import sys; sys.argv[1:] = ['--help']; from {0} import main; main()"
        for tool in (
            "tools.brief_result",
            "tools.compare_assistants",
            "tools.creative_pair",
            "tools.pilot",
            "tools.recheck_offer",
            "src.creative_signal.message_review",
        ):
            with self.subTest(tool):
                caught = f"try:\n {code.format(tool)}\nexcept SystemExit: print({SAID!r})"
                done = run("-c", caught)
                self.assertEqual(done.returncode, 0, done.stderr)
                self.assertIn(SAID, done.stdout.decode("utf8"))

    def test_hermes_gets_and_gives_every_sign(self):
        """The bridge sends and reads UTF-8, whatever this computer uses for itself."""
        with TemporaryDirectory() as folder:
            home = Path(folder)
            (home / "tools").mkdir()
            (home / "tools/__init__.py").write_text("")
            (home / "tools/registry.py").write_text(
                "class registry:\n    register = staticmethod(lambda **k: None)\n"
            )
            (home / "run_agent.py").write_text(
                "class AIAgent:\n"
                "    valid_tool_names = ['look']\n"
                "    def __init__(self, **k): pass\n"
                "    def close(self): pass\n"
                "    def run_conversation(self, *, user_message):\n"
                "        return dict(completed=True, final_response=user_message)\n"
            )
            names = ("description", "url", "local_ticket", "model", "instruction", "facts")
            asked = dict.fromkeys(names, "x") | dict(tool="look", prompt=SAID)
            raw = json.dumps(asked, ensure_ascii=False).encode("utf8")
            done = run(ROOT / "tools/hermes_reader.py", home, input=raw)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertEqual(json.loads(done.stdout.decode("utf8"))["reply"], SAID)


if __name__ == "__main__":
    main()
