"""Adversarial and ordinary cases for the offline evidence audit."""

import json
from copy import deepcopy
from unittest import TestCase

from src.creative_signal.contracts import ROOT, read
from src.creative_signal.review import validate_inventory
from src.creative_signal.vision_audit import audit_unit


def label(value, *anchors, confidence=0.91):
    return {"value": value, "evidence_ids": list(anchors), "confidence": confidence}


class VisionAuditTests(TestCase):
    def setUp(self):
        self.batch = read(ROOT / "examples/driftloom.json")
        units = {u["revision_id"]: u for u in self.batch["units"]}
        self.video = units["local-video"]
        self.still = units["control"]
        self.carousel = units["sequence"]

    def checked(self, unit):
        # Confirm the semantic guard can catch defects that pass structural checks.
        validate_inventory(
            read(ROOT / "config/brand.example.json"),
            read(ROOT / "config/taxonomy.json"),
            self.batch,
        )
        before = deepcopy(unit)
        result = audit_unit(unit, 0.80)
        self.assertEqual(unit, before)
        self.assertEqual(result, json.loads(json.dumps(result, allow_nan=False)))
        self.assertEqual(set(result["withheld_axes"]), set(result["axis_issues"]))
        return result

    def retime(self, windows):
        v = self.video["vision"]
        for segment, (start, end) in zip(v["segments"], windows):
            for e in v["evidence"]:
                if e["source"] == "pixels" and e["start_ms"] == segment["start_ms"]:
                    e.update(start_ms=start, end_ms=end)
            segment.update(start_ms=start, end_ms=end)

    def test_annotation_union_is_not_sample_coverage(self):
        report = self.checked(self.video)
        (clip,) = report["coverage"]
        self.assertEqual(clip["annotated_ms"], 6000)
        self.assertEqual(clip["gaps_ms"], [])
        self.assertIsNone(clip["sampled_ms"])
        self.assertTrue(clip["opening_annotated"] and clip["ending_annotated"])
        self.assertTrue(any("sampling" in line for line in report["warnings"]))
        self.assertEqual(report["segments"][1]["start_ms"], 2000)
        self.assertEqual(report["segments"][1]["end_ms"], 6000)

    def test_one_millisecond_of_annotations_cannot_establish_story_arc(self):
        vision = self.video["vision"]
        vision["segments"].pop()
        vision["evidence"] = [e for e in vision["evidence"] if e["start_ms"] != 2000]
        self.retime([(800, 801)])
        vision["axes"]["story_structure"] = label("tutorial", "part-1-0")
        report = self.checked(self.video)
        (clip,) = report["coverage"]
        self.assertEqual(clip["annotated_ms"], 1)
        self.assertEqual(clip["gaps_ms"], [[0, 800], [801, 6000]])
        self.assertFalse(clip["opening_annotated"] or clip["ending_annotated"])
        self.assertEqual(report["axis_issues"]["story_structure"], "annotation_gap")
        self.assertNotIn("story_structure", report["eligible_axes"])
        self.assertEqual(report["eligible_axes"]["headline_tactic"], "question")
        self.assertEqual(report["segments"][0]["eligible_tags"]["subject"], "product")

    def test_internal_gap_with_annotated_edges(self):
        self.retime([(0, 1500), (2000, 6000)])
        (clip,) = self.checked(self.video)["coverage"]
        self.assertTrue(clip["opening_annotated"] and clip["ending_annotated"])
        self.assertEqual(clip["gaps_ms"], [[1500, 2000]])
        self.assertEqual(clip["annotated_ms"], 5500)

    def test_on_screen_or_supplied_text_is_not_a_soundtrack(self):
        v = self.video["vision"]
        v["axes"]["audio_role"] = label("voiceover", "h")
        v["axes"]["sound_off"] = label("complete", "part-1-0")
        report = self.checked(self.video)
        self.assertEqual(report["axis_issues"]["audio_role"], "needs_speech")
        self.assertEqual(report["axis_issues"]["sound_off"], "needs_audio")
        v["evidence"].append(
            {
                "id": "spoken",
                "source": "speech",
                "note": "Look closely.",
                "part": 1,
                "box": None,
                "start_ms": 0,
                "end_ms": 1300,
            }
        )
        v["axes"]["audio_role"] = label("voiceover", "spoken")
        v["axes"]["sound_off"] = label("complete", "part-1-0", "spoken")
        outcome = self.checked(self.video)["eligible_axes"]
        self.assertEqual(outcome["sound_off"], "complete")
        self.assertEqual(outcome["audio_role"], "voiceover")
        v["axes"]["audio_role"] = label("silent", "h")
        self.assertEqual(
            self.checked(self.video)["axis_issues"]["audio_role"], "needs_sound"
        )

    def test_headline_cta_and_visual_sources_are_separate(self):
        axes = self.still["vision"]["axes"]
        axes["headline_tactic"] = label("question", "p")
        axes["need"] = label("repair", "cta")
        axes["visual_format"] = label("macro_demo", "h")
        axes["audio_role"] = label("music", "p")
        result = self.checked(self.still)
        self.assertEqual(result["eligible_axes"]["call_to_action"], "learn")
        self.assertEqual(result["axis_issues"]["headline_tactic"], "needs_headline")
        self.assertEqual(result["axis_issues"]["need"], "needs_content")
        self.assertEqual(result["axis_issues"]["visual_format"], "needs_visual")
        self.assertEqual(result["axis_issues"]["audio_role"], "needs_video")
        self.assertTrue(result["warnings"])

    def test_ocr_words_do_not_establish_button_geometry(self):
        v = self.still["vision"]
        v["evidence"].append(
            {
                "id": "text",
                "source": "ocr",
                "note": "Shop",
                "part": 1,
                "box": None,
                "start_ms": None,
                "end_ms": None,
            }
        )
        tags = v["segments"][0]["tags"]
        tags["visible_cta"] = label("button", "text")
        tags["subject"] = label("text", "text")
        (segment,) = self.checked(self.still)["segments"]
        self.assertEqual(segment["tag_issues"]["visible_cta"], "needs_pixels")
        self.assertEqual(segment["eligible_tags"]["subject"], "text")
        self.assertNotIn("visible_cta", segment["eligible_tags"])
        tags["visible_cta"] = label("button", "text", "part-1-0")
        self.assertEqual(
            self.checked(self.still)["segments"][0]["eligible_tags"]["visible_cta"],
            "button",
        )

    def test_a_last_card_alone_cannot_establish_an_opening_hook(self):
        v = self.carousel["vision"]
        card_two = next(e["id"] for e in v["evidence"] if e["part"] == 2)
        v["axes"]["hook_tactic"] = label("question", card_two)
        self.assertEqual(
            self.checked(self.carousel)["axis_issues"]["hook_tactic"], "needs_opening"
        )
        v["axes"]["hook_tactic"] = label("question", "h", card_two)
        self.assertEqual(
            self.checked(self.carousel)["eligible_axes"]["hook_tactic"], "question"
        )

    def test_confidence_floor_retains_unknown_states_and_each_card(self):
        v = self.carousel["vision"]
        v["axes"]["need"]["confidence"] = 0.79
        v["axes"]["angle"]["confidence"] = 0.80
        v["segments"][0]["tags"]["brand_mark"]["confidence"] = 0.79
        report = self.checked(self.carousel)
        self.assertEqual(report["issue_counts"]["low_confidence"], 2)
        self.assertIn("angle", report["eligible_axes"])
        self.assertEqual(report["axis_issues"]["need"], "low_confidence")
        self.assertEqual(report["axis_issues"]["asset_type"], "unclear")
        self.assertNotIn("brand_mark", report["segments"][0]["eligible_tags"])
        self.assertIn("brand_mark", report["segments"][1]["eligible_tags"])
        self.assertIsNone(report["coverage"][1]["annotated_ms"])

    def test_untagged_is_unknown(self):
        self.video["vision"] = None
        result = self.checked(self.video)
        self.assertEqual(result["eligible_axes"], {})
        self.assertEqual(result["segments"], [])
        self.assertIsNone(result["coverage"][0]["sampled_ms"])
        self.assertEqual(result["coverage"][0]["gaps_ms"], [[0, 6000]])
        self.assertTrue(any("No vision" in warning for warning in result["warnings"]))

    def test_inapplicable_differs_from_ambiguous(self):
        audit = self.checked(self.still)
        self.assertEqual(audit["axis_issues"]["audio_role"], "inapplicable")
        self.assertEqual(audit["axis_issues"]["objection"], "unclear")
        self.assertEqual([], audit["warnings"])

    def test_unknown_evidence_and_invalid_floors(self):
        self.still["vision"]["axes"]["need"] = label("repair", "missing")
        self.assertEqual(
            audit_unit(self.still, 0.8)["axis_issues"]["need"], "missing_evidence"
        )
        for floor in [None, True, -0.01, 1.2, float("nan")]:
            with self.assertRaises(ValueError):
                audit_unit(self.still, floor)
