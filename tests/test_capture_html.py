"""The manual form and the offline competitor reader share the same contract."""

import json
import re
from base64 import b64encode
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from src.creative_signal.capture_html import render_capture
from src.creative_signal.contracts import ROOT, read, vocab
from src.creative_signal.watch import watch, watch_schema


def settings(page):
    return json.loads(page.split('id="data">')[1].split("</script>")[0])


class CaptureTests(TestCase):
    def setUp(self):
        self.brand = read(ROOT / "config/brand.example.json")
        self.tax = read(ROOT / "config/strategy.json")

    def test_example_contains_only_fictional_sources_and_checked_local_code(self):
        page = render_capture(self.brand, self.tax)
        self.assertEqual(
            page, (ROOT / "examples/capture.html").read_text(encoding="utf8")
        )
        self.assertEqual(settings(page)["sources"], ["fictional"])
        self.assertIn("default-src 'none'", page)
        self.assertIn("form-action 'none'", page)
        self.assertIn('id="complete">', page)
        for item in (
            "unsafe-inline",
            "localStorage",
            "sessionStorage",
            "innerHTML",
            "fetch(",
            'type="password"',
            'type="file"',
            "XMLHttpRequest",
        ):
            self.assertNotIn(item, page)
        for tag in ("style", "script"):
            body = re.search(f"<{tag}>(.*?)</{tag}>", page, re.DOTALL)[1]
            digest = b64encode(sha256(body.encode("utf8")).digest()).decode()
            self.assertIn(f"{tag}-src 'sha256-{digest}'", page)

    def test_form_uses_configured_ids_and_excludes_unrelated_brand_content(self):
        self.brand.update(
            workspace_id="test-group",
            brand_name="Hidden Brand",
            audiences=["team"],
            audience_labels={"team": "グループ"},
            themes=["repair"],
            theme_labels={"repair": "إصلاح"},
            needs={"trip": "A private question"},
        )
        for tax in (
            self.tax,
            read(ROOT / "config/focus.json"),
            read(ROOT / "config/taxonomy.json"),
        ):
            page = render_capture(self.brand, tax)
            cfg = settings(page)
            self.assertEqual(cfg["workspace"], "test-group")
            self.assertEqual(cfg["taxonomy"], tax["version"])
            self.assertFalse(cfg["demo"])
            self.assertNotIn("fictional", cfg["sources"])
            self.assertIn("meta_library", cfg["sources"])
            self.assertEqual(
                cfg["tags"],
                {
                    k: v
                    for group in vocab(self.brand, tax).values()
                    for k, v in group.items()
                },
            )
            self.assertEqual(
                "mechanism" in cfg["tags"], tax["version"] == "strategy-v1"
            )
            for value in (
                "Hidden Brand",
                "グループ",
                "إصلاح",
                "A private question",
                self.brand["voice"][0],
                self.brand["locations"]["northport"]["host"],
                self.brand["claims"]["pull"]["text"],
            ):
                self.assertNotIn(value, json.dumps(cfg, ensure_ascii=False))

    def test_markup_like_label_is_inert(self):
        self.tax["axes"]["angle"].append("</script>marker")
        page = render_capture(self.brand, self.tax)
        self.assertNotIn("</script>marker", page)
        self.assertIn("</script>marker", settings(page)["tags"]["angle"])

    def test_generated_options_are_consumed_by_watch(self):
        self.brand["workspace_id"] = "local"
        cfg = settings(render_capture(self.brand, self.tax))
        payload = {
            "schema": watch_schema(self.brand, self.tax)["properties"]["schema"][
                "const"
            ],
            "workspace_id": cfg["workspace"],
            "taxonomy": cfg["taxonomy"],
            "captures": [
                {
                    "source": cfg["sources"][0],
                    "competitor": "rival-a",
                    "country": "US",
                    "scope_key": "bags-en",
                    "observed_on": "2026-04-18",
                    "complete": False,
                    "ads": [
                        {"ad_alias": "first", "state": "unknown"},
                        {
                            "ad_alias": "second",
                            "state": "active",
                            "format": cfg["format"][0],
                            "basis": cfg["basis"][0],
                            "evidence_ref": "record-a",
                            "note": "A product photograph shows a zipper pull.",
                            "tags": {"mechanism": cfg["tags"]["mechanism"][0]},
                        },
                    ],
                }
            ],
        }
        with TemporaryDirectory() as d:
            file = Path(d) / "capture.json"
            file.write_text(json.dumps(payload), encoding="utf8")
            report = watch(self.brand, self.tax, [file])
            self.assertFalse(report["network"])
            self.assertFalse(report["streams"][0]["complete"])
            payload["captures"][0]["source"] = "fictional"
            file.write_text(json.dumps(payload), encoding="utf8")
            with self.assertRaises(ValueError):
                watch(self.brand, self.tax, [file])
