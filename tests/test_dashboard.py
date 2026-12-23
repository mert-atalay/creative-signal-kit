"""Offline export boundaries, using only synthetic data."""

import base64
import hashlib
import json
from unittest import TestCase

from src.creative_signal.contracts import ROOT, read
from src.creative_signal.dashboard import render
from src.creative_signal.review import review


def snapshot(html):
    payload = html.split('<script type="application/json" id="snapshot">', 1)[1]
    return json.loads(payload.split("</script>", 1)[0])


class DashboardTests(TestCase):
    def setUp(self):
        self.brand = read(ROOT / "config/brand.example.json")
        self.batch = read(ROOT / "examples/driftloom.json")
        self.tax = read(ROOT / "config/taxonomy.json")

    def export(self, **options):
        report = review(self.brand, self.tax, self.batch)
        return render(self.brand, self.batch, report, **options)

    def test_export_keeps_review_evidence_in_scope(self):
        html = self.export()
        data = snapshot(html)
        self.assertTrue(data["demo"])
        self.assertEqual(data["report"], read(ROOT / "examples/review.json"))
        units = {u["revision_id"]: u for u in data["units"]}
        self.assertEqual(
            set(units), {"control", "headline-test", "sequence", "local-video"}
        )
        self.assertEqual(len(units["sequence"]["parts"]), 2)
        segments = units["local-video"]["vision"]["segments"]
        self.assertEqual(segments[1]["start_ms"], 2000)
        self.assertNotIn('"vectors"', html)
        self.assertNotIn('"sha256"', html)
        self.assertNotIn("forbidden_terms", html)

    def test_overlap_does_not_create_local_coverage(self):
        self.batch["units"][2]["revision_id"] = "control-v2"
        self.batch["overlaps"] = [
            dict(
                locations=["northport", "lakeside"],
                valid_from="2026-01-01",
                valid_to="2026-04-03",
                evidence_ref="fixture",
            )
        ]
        data = snapshot(self.export(editor=True))
        remote = next(u for u in data["units"] if u["revision_id"] == "control-v2")
        self.assertEqual(data["design"]["draft_ids"]["control"], "control-v3")
        self.assertNotIn("control-v2", data["design"]["draft_ids"])
        self.assertFalse(remote["local"])
        self.assertNotIn("vision", remote)
        self.assertNotIn("parts", remote)
        self.assertNotIn("host", remote["copy"])

    def test_incomplete_inventory_and_missing_observations(self):
        self.batch["inventory"]["complete"] = False
        for unit in self.batch["units"]:
            unit["vision"] = None
        data = snapshot(self.export())
        self.assertEqual(data["report"]["inventory"], "batch_only")
        self.assertTrue(all(u["status"] == "draft" for u in data["units"]))
        self.assertTrue(
            all(r["angle"] == "unclear" for r in data["report"]["coverage"])
        )

    def test_untrusted_fields_stay_inert_and_round_trip(self):
        value = '</sCrIpT><script>alert("test")</script><img src=x>&\u2028@script-hash@'
        self.brand["brand_name"] = value
        self.batch["units"][1]["copy"]["headline"] = value
        self.batch["units"][1]["vision"]["evidence"][0]["note"] = value
        html = self.export()
        self.assertEqual(html.lower().count("</script>"), 2)
        self.assertNotIn("<img", html)
        self.assertNotIn("innerHTML", html)
        data = snapshot(html)
        self.assertEqual(data["brand"], value)
        self.assertEqual(data["units"][1]["copy"]["headline"], value)
        self.assertEqual(data["units"][1]["vision"]["evidence"][0]["note"], value)

    def test_only_embedded_code_is_allowed(self):
        html = self.export()
        self.assertIn("default-src 'none'", html)
        self.assertNotIn("unsafe-inline", html)
        for tag in ("style", "script"):
            content = html.split(f"<{tag}>", 1)[1].split(f"</{tag}>", 1)[0]
            digest = base64.b64encode(
                hashlib.sha256(content.encode()).digest()
            ).decode()
            self.assertIn(f"{tag}-src 'sha256-{digest}'", html)
