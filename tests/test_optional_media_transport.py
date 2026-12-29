"""Fictional observations. No external transport or user media."""

from copy import deepcopy
from hashlib import sha256
from unittest import TestCase

import test_gemini_observations as fixture
from test_repair_offers import Shop, ad, none


class OptionalTiming(TestCase):
    setUp = fixture.GeminiObservations.setUp
    observe = fixture.GeminiObservations.observe

    def test_all_zero_still_times_are_equivalent_to_null(self):
        reply = deepcopy(self.vision)
        for entry in [*reply["evidence"], *reply["segments"]]:
            entry.update(start_ms=0, end_ms=0)
        self.assertEqual(self.observe(reply), self.vision)

    def test_nonzero_or_half_timed_still_cannot_be_repaired(self):
        for field, index in (("evidence", 0), ("evidence", -1), ("segments", 0)):
            for start, end in ((0, 1), (2, 2), (0, None)):
                with self.subTest(field=field, index=index, start=start, end=end):
                    reply = deepcopy(self.vision)
                    reply[field][index].update(start_ms=start, end_ms=end)
                    with self.assertRaises(ValueError):
                        self.observe(reply)

    def test_real_video_times_stay_intact_and_bad_intervals_fail(self):
        clip = b"\x00\x00\x00\x14ftypisom\x00\x00\x00\x00mp42fixture"
        self.args["media"] = (clip,)
        unit = self.args["unit"]
        unit["format"] = "video"
        unit["parts"][0].update(
            media="video", duration_ms=1000, sha256=sha256(clip).hexdigest()
        )
        reply = deepcopy(self.vision)
        reply["segments"][0].update(start_ms=0, end_ms=1000)
        reply["evidence"][-1].update(start_ms=100, end_ms=900)
        self.assertEqual(self.observe(reply), reply)
        for field, index, end in (
            ("segments", 0, 0), ("segments", 0, 800),
            ("evidence", -1, 0), ("evidence", -1, 1001),
        ):
            with self.subTest(field=field, end=end):
                bad = deepcopy(reply)
                bad[field][index].update(start_ms=0, end_ms=end)
                with self.assertRaises(ValueError):
                    self.observe(bad)


class ExplicitDenial(Shop):
    sentence = "We do not offer free trials."

    def wire(self, row):
        reply = super().wire(row)
        reply["offer_context"] = dict(
            offers_now="no", condition=None, source_kind="text",
            full_sentence=self.sentence, ending="complete", amounts=[], not_terms=[],
        )
        return reply

    def test_explicit_denial_preserves_other_labels_and_never_creates_a_sale(self):
        for name, tag in (("whole", none()), ("one line", none("body"))):
            with self.subTest(reading=name):
                rows = {name: ad(tag, text=self.sentence)}
                self.open(rows)
                self.read("gemini", rows)
                self.reload()
                self.assertEqual(self.label(key="need")["value"], "choose_clay")
                self.assertEqual(self.label(key="visual_format")["value"], "still_scene")
                label = self.label()
                self.assertNotEqual(label["offer_status"], "available")
                self.assertFalse(label.get("commercially_supported"))
                if name == "one line":
                    self.assertNotEqual(label["offer_status"], "not_offered")
                saved = self.version()["vision"]
                self.assertEqual(saved["evidence"], self.reply(rows[name])["evidence"])
                cited = saved["axes"]["offer_type"]["evidence_ids"]
                self.assertTrue(set(cited) <= set(tag["evidence_ids"]))
                offers = self.run_kit("next-briefs")["groups"]["Offers"]
                self.assertTrue(all(group["id"] in (None, "none") for group in offers))


class InvalidContext(TestCase):
    setUp = fixture.GeminiObservations.setUp
    observe = fixture.GeminiObservations.observe

    def reply(self):
        reply = deepcopy(self.vision)
        reply["axes"]["offer_type"] = fixture.tag("none", 0.99, "body")
        reply["offer_context"] = dict(
            source_kind="text", condition=None, offers_now="no",
            full_sentence="No free trials.", amounts=[],
        )
        return reply

    def test_contradictory_positive_is_rejected_or_unknown(self):
        reply = self.reply()
        reply["offer_context"].update(offers_now="yes", full_sentence="Free trial.")
        try:
            result = self.observe(reply)
        except ValueError:
            return
        self.assertEqual(result["axes"]["offer_type"]["value"], "unclear")

    def test_malformed_context_cannot_be_discarded_to_obtain_a_valid_label(self):
        for change in (dict(offers_now="sometimes"), dict(amounts=[{"bad": 1}])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                reply = self.reply()
                reply["offer_context"].update(change)
                self.observe(reply)
