"""Offline Gemini observations for a fictional map shop, from wire to eligibility."""

import json
from copy import deepcopy
from hashlib import sha256
from unittest import TestCase
from unittest.mock import patch

from full_reading import looked_at
from test_gemini import image, message, wire_reply
from test_gemini_observations import anchor, tag

from src.creative_signal import gemini
from src.creative_signal.contracts import ROOT, read
from src.creative_signal.provider import annotate_unit
from src.creative_signal.vision_audit import audit_unit


class MapShop(TestCase):
    def setUp(self):
        self.tax = read(ROOT / "config/taxonomy.json")
        self.media = (image(),)
        self.copy = dict(
            headline="Folded maps?", primary="Explore our maps.", cta="Shop"
        )
        self.unit = dict(
            revision_id="map",
            parent_revision_id=None,
            status="draft",
            last_delivery=None,
            copy=self.copy,
            format="static",
            completeness="full",
            checks=dict(rights="documented"),
            vectors={},
            parts=[
                dict(
                    part=1,
                    media="image",
                    width=8,
                    height=6,
                    duration_ms=None,
                    regions=[],
                    sha256=sha256(self.media[0]).hexdigest(),
                )
            ],
        )
        self.axes = {name: tag() for name in self.tax["axes"]}
        self.axes.update(
            headline_tactic=tag("question", 0.94, "title"),
            call_to_action=tag("shop", 0.87, "button"),
        )
        self.frames = {name: tag() for name in self.tax["frames"]}
        self.frames.update(
            layout=tag("full_bleed", 0.96, "page"),
            text_density=tag("zero", 0.93, "page"),
        )
        self.segments = [dict(part=1, start_ms=None, end_ms=None, tags=self.frames)]
        self.evidence = [
            anchor("title", "headline", '"Folded maps?"'),
            anchor("body", "primary", '"Explore our maps."'),
            anchor("button", "platform_cta", '"Shop"'),
            anchor("page", "pixels", "Plain navy background", 1),
        ]

    def observe(self, context=None):
        payload = dict(axes=self.axes, evidence=self.evidence, segments=self.segments)
        payload["inspection"] = looked_at(self.unit["parts"])
        wire = wire_reply(dict(vision=payload)) | dict(offer_context=context)
        with patch.object(gemini, "_post", return_value=message(json.dumps(wire))):
            vision = annotate_unit(
                unit=self.unit,
                media=self.media,
                brand=read(ROOT / "config/brand.example.json"),
                taxonomy=self.tax,
                observer=gemini.GeminiObserver("gemini-test"),
                model_ref="gemini-test",
                prompt_version=gemini.PROMPT_VERSION,
                locale="en",
                observed_at="2026-06-15T10:00:00Z",
                processing_authorized=True,
            )
        audit = audit_unit(dict(self.unit, vision=vision), 0.8)
        return vision, audit

    def assert_unknown(self, audit, name):
        self.assertNotIn(name, audit["eligible_axes"])
        self.assertNotIn(name, audit["descriptive_axes"])
        self.assertEqual(audit["evidence_states"][name], "unknown")

    def test_one_invalid_or_omitted_axis_preserves_siblings(self):
        for bad in (
            tag("bargain", 0.96, "body"),
            tag("bargain"),
            tag("benefit", -0.1, "body"),
            tag("benefit", 94, "body"),
            tag("benefit", None, "body"),
            tag("benefit", 0.95),
            None,
        ):
            with self.subTest(row=bad):
                if bad is None:
                    del self.axes["angle"]
                else:
                    self.axes["angle"] = bad
                vision, audit = self.observe()
                self.assertEqual(vision["axes"]["angle"], tag())
                self.assertEqual(audit["eligible_axes"]["headline_tactic"], "question")
                self.assertEqual(
                    audit["segments"][0]["eligible_tags"]["layout"], "full_bleed"
                )
                self.assert_unknown(audit, "angle")

    def test_an_unlisted_frame_value_is_local_to_that_tag(self):
        self.frames["layout"] = tag("wallpaper", 0.91, "page")
        vision, audit = self.observe()
        self.assertEqual(vision["segments"][0]["tags"]["layout"], tag())
        self.assertEqual(
            audit["segments"][0]["eligible_tags"], {"text_density": "zero"}
        )
        self.assertEqual(audit["eligible_axes"]["call_to_action"], "shop")

    def test_wrong_field_quote_cannot_support_a_headline(self):
        self.evidence[0]["note"] = '"Explore our maps."'
        self.axes["headline_tactic"] = tag("command", 0.99, "title")
        _, audit = self.observe()
        self.assertEqual(audit["eligible_axes"]["call_to_action"], "shop")
        self.assert_unknown(audit, "headline_tactic")

    def test_invented_quote_supports_neither_a_mention_nor_complete_review(self):
        invention = "Every visitor gets a free ribbon."
        self.evidence[1]["note"] = f'"{invention}"'
        self.axes["offer_type"] = tag("gift", 0.97, "body")
        self.axes["seasonality"] = tag("evergreen", 0.92, "page")
        _, audit = self.observe(
            dict(
                source_kind="text",
                offers_now="yes",
                full_sentence=invention,
                condition=None,
            )
        )
        self.assertEqual(audit["eligible_axes"]["headline_tactic"], "question")
        self.assert_unknown(audit, "seasonality")
        self.assert_unknown(audit, "offer_type")

    def test_bad_value_does_not_hide_an_unknown_evidence_id(self):
        self.axes["angle"] = tag("bargain", 0.94, "missing")
        with self.assertRaises(ValueError):
            self.observe()

    def cited(self, value, sure, *ids):
        """An absence names each place it looked at itself."""
        return tag(value, sure) | dict(evidence_ids=list(ids))

    def test_an_absence_never_borrows_the_evidence_of_other_tags(self):
        """The whole ad was read for other tags. That doesn't say what for."""
        values = dict(offer_type="none", proof_type="none", seasonality="evergreen")
        for ids in ((), ("page",), ("title", "body")):
            with self.subTest(ids):
                for name, value in values.items():
                    self.axes[name] = self.cited(value, 0.89, *ids)
                vision, audit = self.observe()
                self.assertEqual(audit["eligible_axes"]["headline_tactic"], "question")
                for name in values:
                    self.assertEqual(vision["axes"][name]["evidence_ids"], list(ids))
                    self.assert_unknown(audit, name)

    def test_explicit_absences_can_use_a_complete_review_without_a_new_quote(self):
        values = dict(offer_type="none", proof_type="none", seasonality="evergreen")
        for name, value in values.items():
            self.axes[name] = self.cited(value, 0.89, "title", "body", "button", "page")
        vision, audit = self.observe()
        self.assertEqual(vision["evidence"], self.evidence)
        for name, value in values.items():
            with self.subTest(axis=name):
                self.assertEqual(audit["eligible_axes"][name], value)
                self.assertEqual(audit["evidence_states"][name], "absent")
                self.assertEqual(vision["axes"][name]["confidence"], 0.89)

    def test_coverage_alone_never_supplies_a_label_or_confidence(self):
        for observation in (tag(), tag("none"), tag("none", 0.79, "page")):
            with self.subTest(row=observation):
                self.axes["offer_type"] = observation
                vision, audit = self.observe()
                self.assertEqual(
                    vision["axes"]["offer_type"]["confidence"],
                    observation["confidence"],
                )
                self.assert_unknown(audit, "offer_type")

    def test_no_offer_requires_review_of_each_supplied_copy_field(self):
        everywhere = ("title", "body", "button", "page")
        self.axes["headline_tactic"] = self.axes["call_to_action"] = tag()
        original = self.evidence
        for missing in ("title", "body", "button"):
            with self.subTest(missing=missing):
                self.evidence = [e for e in original if e["id"] != missing]
                ids = [e["id"] for e in self.evidence]
                self.assertEqual({*everywhere} - {*ids}, {missing})
                self.axes["offer_type"] = self.cited("none", 0.98, *ids)
                _, audit = self.observe()
                self.assert_unknown(audit, "offer_type")

    def test_headline_absence_is_scoped_to_the_headline(self):
        self.copy["headline"] = "Map Loom"
        self.evidence[0]["note"] = '"Map Loom"'
        self.evidence = [e for e in self.evidence if e["id"] != "body"]
        self.axes["headline_tactic"] = tag("none", 0.9, "title")
        self.axes["seasonality"] = tag("evergreen", 0.9, "title")
        _, audit = self.observe()
        self.assertEqual(audit["eligible_axes"]["headline_tactic"], "none")
        self.assert_unknown(audit, "seasonality")

    def test_a_blank_segment_cannot_stand_in_for_a_reviewed_second_card(self):
        self.unit["format"] = "carousel"
        second = image("JPEG")
        self.media += (second,)
        self.unit["parts"].append(
            dict(self.unit["parts"][0], part=2, sha256=sha256(second).hexdigest())
        )
        card = deepcopy(self.segments[0])
        card.update(part=2, tags={name: tag() for name in self.frames})
        self.segments.append(card)
        self.axes["proof_type"] = self.cited("none", 0.91, "title", "body", "page")
        _, audit = self.observe()
        self.assert_unknown(audit, "proof_type")
        self.evidence.append(anchor("back", "pixels", "Navy background", 2))
        self.axes["proof_type"]["evidence_ids"].append("back")
        card["tags"]["layout"] = tag("full_bleed", 0.92, "back")
        _, audit = self.observe()
        self.assertEqual(audit["eligible_axes"]["proof_type"], "none")

    def test_video_needs_visual_and_sound_coverage_through_the_last_frame(self):
        clip = b"\x00\x00\x00\x14ftypisom\x00\x00\x00\x00mp42mapshop"
        self.media = (clip,)
        self.unit["format"] = "video"
        self.unit["parts"][0].update(
            media="video", duration_ms=900, sha256=sha256(clip).hexdigest()
        )
        written = ("title", "body", "button", "page")
        audio = anchor("track", "sound", "Quiet room tone", 1)
        base = self.evidence
        for segment, visual, sound in (
            (650, 650, 900),
            (900, 650, 900),
            (900, 900, 0),
            (900, 900, 650),
            (900, 900, 900),
        ):
            with self.subTest(segment=segment, visual=visual, sound=sound):
                self.segments[0].update(start_ms=0, end_ms=segment)
                base[-1].update(start_ms=0, end_ms=visual)
                self.evidence = base + (
                    [dict(audio, start_ms=0, end_ms=sound)] if sound else []
                )
                heard = ("track",) if sound else ()
                self.axes["offer_type"] = self.cited("none", 0.93, *written, *heard)
                _, audit = self.observe()
                coverage = audit["coverage"][0]
                self.assertEqual(coverage["annotated_ms"], segment)
                self.assertIsNone(coverage["sampled_ms"])
                if visual == sound == 900:
                    self.assertEqual(audit["eligible_axes"]["offer_type"], "none")
                else:
                    self.assert_unknown(audit, "offer_type")

    def gift(self, sentence, now, condition=None, extra=""):
        self.copy["primary"] = sentence + extra
        self.evidence[1]["note"] = f'"{sentence}"'
        self.axes["offer_type"] = tag("gift", 0.97, "body")
        _, audit = self.observe(
            dict(
                source_kind="text",
                offers_now=now,
                full_sentence=sentence,
                condition=condition,
                amounts=[dict(role="restriction", evidence_id="body", quote=condition)]
                if condition
                else [],
                not_terms=["Folded maps?", "Shop"],
            )
        )
        return audit

    def test_current_fully_quoted_gift_can_receive_credit(self):
        audit = self.gift("Receive a free cloth with each map.", "yes", "with each map")
        self.assertEqual(audit["eligible_axes"]["offer_type"], "gift")
        self.assertEqual(audit["descriptive_axes"]["offer_type"], "gift")
        self.assertEqual(audit["evidence_states"]["offer_type"], "present")

    def test_unconditional_gift_does_not_require_an_invented_condition(self):
        audit = self.gift("Get your free ribbon.", "yes")
        self.assertEqual(audit["eligible_axes"]["offer_type"], "gift")

    def test_a_second_unquoted_condition_blocks_current_offer_credit(self):
        audit = self.gift(
            "Receive a free cloth with each map.",
            "yes",
            "with each map",
            extra=" Only for orders over 25 maps.",
        )
        self.assertNotIn("offer_type", audit["eligible_axes"])
        self.assertEqual(audit["eligible_axes"]["headline_tactic"], "question")

    def test_uncertain_ending_cannot_turn_into_a_confirmed_gift(self):
        audit = self.gift("Get a free cloth if you order…", "yes")
        self.assertNotIn("offer_type", audit["eligible_axes"])
        self.assertEqual(audit["eligible_axes"]["call_to_action"], "shop")

    def test_expired_or_uncertain_gifts_remain_descriptive_only(self):
        for sentence, now in (
            ("Our free cloth promotion ended last week.", "no"),
            ("You might receive a free cloth with your map.", "unclear"),
        ):
            with self.subTest(now=now):
                audit = self.gift(sentence, now)
                self.assertNotIn("offer_type", audit["eligible_axes"])
                self.assertEqual(audit["descriptive_axes"]["offer_type"], "gift")
                self.assertEqual(audit["evidence_states"]["offer_type"], "present")
