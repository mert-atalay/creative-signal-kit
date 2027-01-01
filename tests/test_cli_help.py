"""Exercise the CLI help and its existing entry points without running a command."""

import os
from contextlib import redirect_stdout
from io import StringIO
from unittest import TestCase
from unittest.mock import patch

import kit


CORE = "start launch load-ads onboard review board learn tag-batch".split()
ADVANCED = """
add-ads analyze apply-design ask-ads benchmark brand-rules calibrate campaign-form check-ad check-labels compare-ads consistency context create-ad
delivery-calendar demo desk doctor embed evidence first-ad first-campaign good-cost harness init inspect labels link-evidence match mcp meta-signals minimum-spend
next-briefs packet pages portfolio prepare report review-messages review-offer save-labels save-topics schemas status tag validate verify-inventory watch
watch-form watch-schema write
""".split()


class CommandHelp(TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {"NO_COLOR": "1", "COLUMNS": "80"}))
        self.cli = kit.parser()

    def help_text(self, *commands):
        output = StringIO()
        with redirect_stdout(output), self.assertRaises(SystemExit) as exit:
            self.cli.parse_args([*commands, "--help"])
        self.assertEqual(exit.exception.code, 0)
        return output.getvalue()

    def test_eight_core_commands_then_alphabetical_advanced_commands(self):
        intro, rest = self.help_text().split("Core commands (8)\n")
        self.assertIn(f"{self.cli.prog} [options] COMMAND ...", intro)
        self.assertIn("python kit.py launch", intro)
        self.assertIn("python kit.py COMMAND --help", intro)
        self.assertNotIn("{", intro)
        core, advanced = rest.split("Advanced / optional commands\n")
        for section, expected in ((core, CORE), (advanced, ADVANCED)):
            rows = section.split("\n\n")[0].splitlines()
            self.assertEqual([row.split()[0] for row in rows], expected)
            for row in rows:
                self.assertLessEqual(len(row), 80)
                self.assertRegex(row, r"^  [a-z-]+  +[A-Z]")
                self.assertNotIn("None", row)

    def test_each_command_has_its_own_usage_and_help(self):
        for name in CORE + ADVANCED:
            with self.subTest(name=name):
                self.assertIn(
                    f"{self.cli.prog} {name} ", self.help_text(name).splitlines()[0]
                )
        self.assertIn(f"{self.cli.prog} learn sync ", self.help_text("learn", "sync"))
        self.assertIn(
            f"{self.cli.prog} context ingest ", self.help_text("context", "ingest")
        )

    def test_demo_setup_and_upload_choices_are_explicit(self):
        text = self.help_text()
        self.assertRegex(text, r"launch +.*offline demo")
        self.assertRegex(text, r"onboard +.*agent skill \"start\"")
        self.assertRegex(text, r"demo +.*JSON")
        self.assertRegex(text, r"tag-batch +.*dry run by default")
        self.assertRegex(text, r"tag +.*live Gemini upload")
        self.assertIn("--allow-upload", self.help_text("tag"))
        self.assertIn("--confirm", self.help_text("tag-batch"))

    def test_tagging_defaults_remain_offline(self):
        args = "batch.json --media ad.png --model example --output result".split()
        preview = self.cli.parse_args(["tag-batch", *args])
        self.assertFalse(preview.allow_upload)
        self.assertIsNone(preview.confirm)
        single = self.cli.parse_args(["tag", *args, "--revision", "first"])
        self.assertFalse(single.allow_upload)
