"""The fictional My ads page shows the same workspace on every system."""

import json
import sys
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from page_numbers import data_of
from src.creative_signal import ad_import, pages
from src.creative_signal.contracts import ROOT


class PortableExample(TestCase):
    def test_commands_use_only_the_example_folder(self):
        with patch.object(sys, "path", [str(ROOT / "examples/many-ads"), *sys.path]):
            import page

        def build(home):
            # Use the real command formatter without processing the example media.
            command = ad_import._command(home)
            data = dict(
                ads=[],
                briefs=[],
                fresh=[],
                windows=pages.os.name == "nt",
                commands=dict(labels=command("save-labels")),
                next=dict(command=command("next-briefs")),
            )
            (home / "ads").mkdir(parents=True)
            (home / "ads/index.html").write_text(
                f'<script id="data">{json.dumps(data)}</script>', encoding="utf8"
            )
            return home

        for system, folder in (
            ("nt", "C:/Temp/demo/my-brand"),
            ("nt", "D:/Sample Folder/demo/my-brand"),
            ("posix", "/tmp/Studio's folder/demo/my-brand"),
            ("posix", "/tmp/demo/my-brand"),
        ):
            with (
                self.subTest(system=system, folder=folder),
                patch.object(pages, "shown", return_value=folder),
                patch.object(pages, "os", SimpleNamespace(name=system)),
                patch.object(page, "build", build),
            ):
                original = ad_import._command(folder)("save-labels")
                data = data_of(page.page())
                prefix = "python kit.py --workspace private/my-brand "
                self.assertEqual(data["commands"]["labels"], prefix + "save-labels")
                self.assertEqual(data["next"]["command"], prefix + "next-briefs")
                self.assertIs(data["windows"], False)
                self.assertEqual(ad_import._command(folder)("save-labels"), original)
