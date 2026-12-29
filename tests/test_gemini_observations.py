"""Exercise Gemini's wire format with generated observations and no live transport."""

import json
from copy import deepcopy
from hashlib import sha256
from unittest import TestCase
from unittest.mock import Mock, patch

from test_gemini import image, message, wire_reply

from src.creative_signal import gemini
from src.creative_signal.contracts import ROOT, read
from src.creative_signal.provider import annotate_unit


def tag(value="unclear", confidence=None, *ids):
    return dict(value=value, confidence=confidence, evidence_ids=list(ids))


def anchor(key, source, note, part=None, box=None):
    return dict(
        id=key, source=source, note=note, part=part, box=box, start_ms=None, end_ms=None
    )


class GeminiObservations(TestCase):
    def setUp(self):
        self.post = self.enterContext(patch.object(gemini, "_post"))
        raw = image()
        taxonomy = read(ROOT / "config/taxonomy.json")
        unit = dict(
            revision_id="bag",
            parent_revision_id=None,
            status="draft",
            last_delivery=None,
            copy=dict(headline="Need a new bag?", primary="Carry more.", cta="Shop"),
            format="static",
            completeness="full",
            checks=dict(rights="documented"),
            parts=[
                dict(
                    part=1,
                    media="image",
                    width=8,
                    height=6,
                    duration_ms=None,
                    regions=[],
                    sha256=sha256(raw).hexdigest(),
                )
            ],
            vectors={},
        )
        self.args = dict(
            unit=unit,
            brand=read(ROOT / "config/brand.example.json"),
            taxonomy=taxonomy,
            media=(raw,),
            model_ref="model-test",
            prompt_version="test-v1",
            locale="en",
            observed_at="2026-04-03T10:00:00Z",
            processing_authorized=True,
        )
        axes = {name: tag() for name in taxonomy["axes"]}
        axes.update(
            headline_tactic=tag("question", 0.93, "title"),
            angle=tag("benefit", 0.88, "body"),
            call_to_action=tag("shop", 0.77, "button"),
        )
        frames = {name: tag() for name in taxonomy["frames"]}
        frames.update(
            layout=tag("full_bleed", 0.95, "ink"), text_density=tag("zero", 0.9, "ink")
        )
        self.vision = dict(
            axes=axes,
            segments=[dict(part=1, start_ms=None, end_ms=None, tags=frames)],
            evidence=[
                anchor("title", "headline", '"Need a new bag?"'),
                anchor("body", "primary", '"Carry more."'),
                anchor("button", "platform_cta", '"Shop"'),
                anchor("ink", "pixels", "Navy field", 1, [0, 0.1, 1, 0.9]),
            ],
        )

    def observe(self, vision):
        wire = {**vision, **wire_reply({"vision": vision})}
        self.post.return_value = message(json.dumps(wire))
        result = annotate_unit(
            observer=gemini.GeminiObserver("gemini-test"), **self.args
        )
        return {key: result[key] for key in self.vision}

    def test_valid_observation_round_trips_including_low_confidence(self):
        self.assertEqual(self.observe(self.vision), self.vision)

    def test_only_the_unsupported_tag_abstains(self):
        for group, name in (("axes", "angle"), ("frames", "layout")):
            for confidence, ids in (
                (None, []),
                (0.91, []),
                (None, ["body" if group == "axes" else "ink"]),
            ):
                with self.subTest(group=group, confidence=confidence, ids=ids):
                    reply = deepcopy(self.vision)
                    rows = (
                        reply["axes"]
                        if group == "axes"
                        else reply["segments"][0]["tags"]
                    )
                    rows[name].update(confidence=confidence, evidence_ids=ids)
                    observed = self.observe(reply)
                    rows[name] = tag()
                    self.assertEqual(observed, reply)

    def test_whole_ad_copy_keeps_source_and_exact_quote(self):
        for i in range(3):
            reply = deepcopy(self.vision)
            reply["evidence"][i]["part"] = 1
            with self.subTest(source=reply["evidence"][i]["source"]):
                self.assertEqual(self.observe(reply), self.vision)

    def test_non_normalized_box_is_omitted_without_inventing_coordinates(self):
        reply = deepcopy(self.vision)
        reply["evidence"][-1]["box"] = [100, 80, 950, 1000]
        observed = self.observe(reply)
        reply["evidence"][-1]["box"] = None
        self.assertEqual(observed, reply)

    def test_mixed_scale_pixels_keep_the_picture_without_the_region(self):
        reply = deepcopy(self.vision)
        reply["evidence"][-1]["box"] = [0.33, 412, 0.65, 715]
        observed = self.observe(reply)
        reply["evidence"][-1]["box"] = None
        self.assertEqual(observed, reply)

    def test_image_offer_loses_support_when_its_region_is_dropped(self):
        reply = deepcopy(self.vision)
        reply["evidence"].append(
            anchor("gift", "ocr", '"Free pouch."', 1, [0.12, 0.21, 0.73, 0.86])
        )
        reply["segments"][0]["tags"]["text_density"] = tag("light", 0.94, "gift")
        reply["axes"]["offer_type"] = tag("gift", 0.92, "gift")
        reply["offer_context"] = dict(
            source_kind="image",
            offers_now="yes",
            full_sentence="Free pouch.",
            amounts=[],
            not_terms=["Need a new bag?", "Carry more.", "Shop"],
            condition=None,
        )
        expected = deepcopy(reply)
        expected["axes"]["offer_type"].update(expected.pop("offer_context"))
        self.assertEqual(self.observe(reply), expected)

        reply["evidence"][-1]["box"] = [120, 0.21, 730, 0.86]
        expected["evidence"][-1]["box"] = None
        expected["axes"]["offer_type"] = tag()
        self.assertEqual(self.observe(reply), expected)

    def test_copy_cannot_establish_a_frame_tag(self):
        for ref in ("title", "body", "button"):
            with self.subTest(ref=ref):
                reply = deepcopy(self.vision)
                tags = reply["segments"][0]["tags"]
                tags["visible_cta"] = tag("text", 0.92, ref)
                self.assertEqual(self.observe(reply), self.vision)

    def test_copy_cannot_hide_an_unknown_frame_reference(self):
        for ids in (("unknown",), ("body", "unknown"), ("unknown", "body")):
            reply = deepcopy(self.vision)
            reply["segments"][0]["tags"]["layout"] = tag("sparse", 0.89, *ids)
            with self.subTest(ids=ids), self.assertRaises(ValueError):
                self.observe(reply)

    def test_frame_cannot_borrow_pixels_from_another_card(self):
        unit = self.args["unit"]
        unit["format"] = "carousel"
        second = image("JPEG")
        self.args["media"] += (second,)
        unit["parts"].append(
            dict(unit["parts"][0], part=2, sha256=sha256(second).hexdigest())
        )
        reply = deepcopy(self.vision)
        reply["evidence"].append(anchor("second", "pixels", "Navy backdrop", 2))
        card = deepcopy(reply["segments"][0])
        card["part"] = 2
        card["tags"]["layout"] = tag("full_bleed", 0.95, "second")
        card["tags"]["text_density"] = tag("zero", 0.9, "second")
        reply["segments"].append(card)
        self.assertEqual(self.observe(reply), reply)
        for ids in (("ink",), ("title", "ink")):
            card["tags"]["layout"] = tag("full_bleed", 0.95, *ids)
            with self.subTest(ids=ids), self.assertRaises(ValueError):
                self.observe(reply)

    def test_frame_cannot_borrow_pixels_from_another_interval(self):
        clip = b"\x00\x00\x00\x14ftypisom\x00\x00\x00\x00mp42fixture"
        self.args["media"] = (clip,)
        unit = self.args["unit"]
        unit["format"] = "video"
        unit["parts"][0].update(
            media="video", duration_ms=1000, sha256=sha256(clip).hexdigest()
        )
        reply = deepcopy(self.vision)
        segment = reply["segments"][0]
        segment.update(start_ms=0, end_ms=600)
        reply["evidence"][-1].update(start_ms=0, end_ms=600)
        late = anchor("late", "pixels", "Closing shot", 1)
        late.update(start_ms=600, end_ms=1000)
        reply["evidence"].append(late)
        self.assertEqual(self.observe(reply), reply)
        for ids in (("late",), ("button", "late")):
            segment["tags"]["layout"] = tag("full_bleed", 0.95, *ids)
            with self.subTest(ids=ids), self.assertRaises(ValueError):
                self.observe(reply)

    def test_invalid_anchors_cannot_be_cleaned_into_valid_ones(self):
        for index, change in (
            (0, dict(part=2)),
            (0, dict(part=1, start_ms=0, end_ms=1)),
            (0, dict(part=1, box=[0, 0, 1, 1])),
            (0, dict(part=1, box=[0, 0, 1000, 1000])),
            (0, dict(id="body")),
            (-1, dict(part=None)),
            (-1, dict(part=2)),
            (-1, dict(box=[0, 0, 500])),
            (-1, dict(box=[0, 0, 1001, 500])),
            (-1, dict(box=[100, 20, 50, 90])),
            (-1, dict(box=[-1, 0, 100, 100])),
        ):
            reply = deepcopy(self.vision)
            reply["evidence"][index].update(change)
            with (
                self.subTest(index=index, change=change),
                self.assertRaises(ValueError),
            ):
                self.observe(reply)

    def test_untrusted_references_and_bad_inventory_still_fail(self):
        for problem in (
            "foreign",
            "unknown",
            "duplicate",
            "missing",
            "empty",
            "vocabulary",
        ):
            reply = deepcopy(self.vision)
            if problem == "foreign":
                reply["revision_id"] = "other"
            elif problem == "unknown":
                reply["axes"]["angle"] = tag("benefit", None, "other")
            elif problem == "duplicate":
                reply["axes"]["angle"] = tag("benefit", None, "body", "body")
            elif problem == "missing":
                del reply["segments"][0]["tags"]["layout"]
            elif problem == "empty":
                reply["segments"] = []
            elif problem == "vocabulary":
                reply["axes"]["angle"] = tag("unlisted")
            with self.subTest(problem=problem):
                if problem in ("missing", "vocabulary"):
                    saved = self.observe(reply)
                    expected = deepcopy(self.vision)
                    if problem == "missing":
                        expected["segments"][0]["tags"]["layout"] = tag()
                    else:
                        expected["axes"]["angle"] = tag()
                    self.assertEqual(saved, expected)
                else:
                    with self.assertRaises(ValueError):
                        self.observe(reply)

    def test_other_observers_still_require_a_valid_observation(self):
        for problem in ("tag", "part", "box"):
            reply = deepcopy(self.vision)
            if problem == "tag":
                reply["axes"]["angle"] = tag("benefit")
            elif problem == "part":
                reply["evidence"][0]["part"] = 1
            else:
                reply["evidence"][-1]["box"] = [0, 0, 1000, 1000]
            observer = Mock()
            observer.observe.return_value = reply
            with self.subTest(problem=problem), self.assertRaises(ValueError):
                annotate_unit(observer=observer, **self.args)
