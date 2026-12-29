"""Additional controls for a missing draft and anomalous play counts."""

import json

import test_repair_sharing as studio
import test_repair_video as films


class Picture(studio.Pictures):
    def test_A6_draft_copy_must_exist_for_a_positive_match(self):
        name = self.draft(self.media / "mug.png", permission="yes")
        root = self.workspace / "ads/new"
        part = json.loads((root / f"{name}.json").read_text("utf8"))["parts"][0]
        stored = root / "media" / part["file"]
        original = stored.read_bytes()
        before = self.run_kit("check-ad", name)
        self.assertIn("Mug", before["because"])
        stored.unlink()
        report = self.run_kit("check-ad", name)
        self.assertNotEqual(report.get("because"), before["because"])
        self.assertFalse(report.get("to_label"))
        self.assertNotIn("--labels FILE", report.get("then", ""))
        self.assertRegex(str(report), r"(?i)missing|changed|restore|reload|unavailable")
        stored.write_bytes(original)
        self.assertEqual(self.run_kit("check-ad", name)["because"], before["because"])


class Counts(films.Films):
    def test_D3_plays_above_impressions_keep_count_without_a_rate(self):
        self.load(14_000, 1000, [[1400, 800, 300, 20, 0]])
        self.assertEqual(self.ask("lose")["watched"][0]["three_seconds"], 1400)
        ad = self.ask("ad", "--ad", "ad-001")
        page = films.view_of(self.page.read_text("utf8"))["steps"]["ad-001"]
        self.assertEqual(page["watched"], [1000, 1400, 800, 300, 20, 0])
        for step in ad["steps"]:
            if step["step"] == "First 3 seconds":
                self.assertIsNone(step["rate"])
        for step in page["steps"]:
            if step["key"] == "stop":
                self.assertIsNone(step["rate"])
        self.assertNotEqual(page["first"], "stop")
