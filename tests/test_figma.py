"""Run the bundled offline Figma mock when Node is present."""

from pathlib import Path
from shutil import which
from subprocess import run
from unittest import TestCase, skipUnless


class FigmaTest(TestCase):
    @skipUnless(which("node"), "Optional Figma mock needs Node.js")
    def test_offline_importer(self):
        run(["node", str(Path(__file__).with_suffix(".js"))], check=True, timeout=30)
