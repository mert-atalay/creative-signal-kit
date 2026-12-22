"""Keep the self-contained interview page in sync with the local wizard."""

import base64
import hashlib
import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from src.creative_signal.contracts import ROOT, read
from src.creative_signal.onboard import onboard


class StartPage(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = (ROOT / "examples/start.html").read_text(encoding="utf-8")
        cls.script = cls.html.split("<script>", 1)[1].split("</script>", 1)[0]
        cls.answers, _ = json.JSONDecoder().raw_decode(
            cls.script.split("const example = ", 1)[1]
        )

    def test_offline_and_content_hashes(self):
        self.assertIn("default-src 'none'", self.html)
        self.assertIn("form-action 'none'", self.html)
        self.assertIn("base-uri 'none'", self.html)
        for tag in ("style", "script"):
            body = self.html.split(f"<{tag}>", 1)[1].split(f"</{tag}>", 1)[0]
            digest = base64.b64encode(hashlib.sha256(body.encode()).digest()).decode()
            self.assertIn(f"{tag}-src 'sha256-{digest}'", self.html)
        for term in ("innerHTML", "localStorage", "sessionStorage", "fetch("):
            self.assertNotIn(term, self.script)

    def test_pottery_example(self):
        fixture = read(ROOT / "examples/onboarding.json")
        self.assertEqual({key: self.answers[key] for key in fixture}, fixture)
        self.assertIn(self.answers["audience"], self.answers["audiences"])
        self.assertIn(self.answers["theme"], self.answers["themes"])
        with TemporaryDirectory() as tmp:
            target = Path(tmp) / "studio"
            self.assertFalse(onboard(target, self.answers)["network"])
            self.assertEqual(read(target / "brand.json")["claims"], {})
            self.assertEqual(read(target / "brief.json")["checks"]["rights"], "unknown")

    def test_choices_work_in_either_tag_set(self):
        split_group = self.html.split('<fieldset id="report_by">', 1)[1].split(
            "</fieldset>", 1
        )[0]
        choices = re.findall(r'value="(.*?)"', split_group)
        self.assertTrue(set(self.answers["report_by"]) <= set(choices))
        for name in ("taxonomy", "focus"):
            axes = read(ROOT / "config" / f"{name}.json")["axes"]
            self.assertTrue(set(choices) <= set(axes) | {"revision_id"})
