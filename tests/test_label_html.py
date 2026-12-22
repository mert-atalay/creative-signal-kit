"""The static explorer is a reference only. No private inputs are required."""

import re
from base64 import b64encode
from hashlib import sha256
from unittest import TestCase
from unittest.mock import patch

from src.creative_signal.contracts import ROOT, read
from src.creative_signal.label_html import render_labels


class LabelExplorerTests(TestCase):
    def test_snapshot_contains_all_labels_and_their_fields(self):
        guide = read(ROOT / "config/strategy-guide.json")
        page = render_labels()
        self.assertEqual(
            page, (ROOT / "examples/labels.html").read_text(encoding="utf8")
        )
        self.assertEqual(page.count('<article id="f-'), 41)
        self.assertEqual(page.count('data-group="brand"'), 3)
        self.assertEqual(page.count('<dt class="label">'), 436)
        self.assertIn("<code>unclear</code>", page)
        self.assertIn("<code>inapplicable</code>", page)
        for group in ("axes", "frames"):
            for field, item in guide[group].items():
                block = page.split(f'id="f-{field}"')[1].split("</article>")[0]
                for value in item["values"]:
                    self.assertIn(f"<code>{value}</code>", block)

    def test_only_embedded_resources(self):
        page = render_labels()
        self.assertIn("default-src 'none'", page)
        self.assertNotIn("unsafe-inline", page)
        self.assertNotRegex(page, r'(?:href|src|action)="')
        self.assertNotIn("innerHTML", page)
        for node in ("style", "script"):
            content = re.findall(f"<{node}>(.*?)</{node}>", page, re.DOTALL)
            self.assertEqual(len(content), 1)
            expected = b64encode(sha256(content[0].encode()).digest()).decode()
            self.assertIn(f"{node}-src 'sha256-{expected}'", page)

    def test_no_workspace_reads_and_descriptions_stay_inert(self):
        guide = read(ROOT / "config/strategy-guide.json")
        marker = "</script><img src=x>"
        guide["axes"]["angle"]["rule"] = marker
        guide["frames"]["role"]["values"]["action"] = marker
        with patch("src.creative_signal.label_html.read", return_value=guide) as reader:
            page = render_labels()
            reader.assert_called_once_with(ROOT / "config/strategy-guide.json")
        self.assertNotIn(marker, page)
        self.assertEqual(page.count("&lt;/script&gt;&lt;img src=x&gt;"), 2)
