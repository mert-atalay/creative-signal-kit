"""Single-asset evidence, feed isolation and separate field support."""

import unittest
import json
from src.creative_signal import benefit_cards as cards
from src.creative_signal import studio_read, studio_cloud


class Facts(unittest.TestCase):
    def test_art_only(self):
        image = dict(inlineData=dict(mimeType="image/png", data="AA=="))
        req = cards.first_body(image)
        self.assertEqual(req["contents"][0]["parts"], [image])
        with self.assertRaises(ValueError):
            cards.first_body(dict(text="a full post"))
        with self.assertRaises(ValueError):
            cards.first_body(dict(image, text="a full post"))
        with self.assertRaises(ValueError):
            cards.first_body(dict(inlineData=dict(image["inlineData"], text="later")))
        with self.assertRaises(ValueError):
            cards.first_body(dict(inlineData=dict(mimeType="video/mp4", data="ab")))
        with self.assertRaises(ValueError):
            cards.first_body(
                dict(
                    inlineData=dict(mimeType="video/mp4", data="ab"),
                    videoMetadata=dict(startOffset="0s", endOffset="10s"),
                )
            )

    def test_missing_opening_is_not_filled_by_reader(self):
        left = dict(detail="Green sign", gain="")
        right = dict(detail="Flask beside a clock", gain="Hot for hours")
        result = cards.bind_opening(
            dict(visual="different", promise="different"), left, right
        )
        self.assertEqual(result["promise"], "unclear")
        self.assertEqual(result["right"]["gain"], right["gain"])
        with self.assertRaises(ValueError):
            cards.bind_opening(
                dict(visual="different", promise="different", left=right), left, right
            )

    def test_frozen_claim_and_literal_support(self):
        label = dict(
            gain="Keeps drinks warm",
            detail="Red flask",
            quote="Made-up",
            source="text",
            source_matched=False,
            confidence=0.95,
        )
        card = cards.whole_card(label)
        self.assertNotIn("Made-up", json.dumps(card))
        self.assertIsNone(card["gain"])
        good = dict(label, source_matched=True, quote="Keeps tea hot.")
        self.assertEqual(cards.whole_card(good)["gain"], good["gain"])
        self.assertEqual(cards.whole_card(good)["quote"], good["quote"])

    def test_money_reserved_before_upload(self):
        p = {
            "region": "us",
            "project": "fictional-sample",
            "service_account": "review-worker",
            "configuration": "workspace",
            "dataset": None,
            "expires": studio_cloud.VALID_UNTIL,
            "cap": 1000000,
        }
        from unittest.mock import patch

        with patch.object(
            studio_cloud, "now", return_value="2026-12-28T19:00:00+00:00"
        ):
            a = studio_cloud.limits(p, True, False, False)
            b = studio_cloud.limits(p, True, False, False, evidence_first=True)
            self.assertEqual(set(b) - set(a), {"first-left", "first-right"})
            self.assertTrue(all(v > 0 for v in b.values()))
            with self.assertRaises(ValueError):
                studio_cloud.limits(p, False, False, False, evidence_first=True)

    def test_hook_rubric_and_safe_quote(self):
        body = studio_read.label_body(
            {"axes": {"angle": ["benefit"]}}, [{"text": "tea"}]
        )
        self.assertIn("lead outcome", body["systemInstruction"]["parts"][0]["text"])
        self.assertEqual(body["contents"][0]["parts"], [{"text": "tea"}])

    def test_return_exact_source_including_whitespace(self):
        line = "The first workshop is \nopen to members."
        quoted = "The first workshop is open to members."
        self.assertEqual(cards.literal_sentence(quoted, line), line)
        for wrong in [
            quoted.lower(),
            "open to members.",
            quoted[:-1],
            "open to everyone.",
        ]:
            self.assertIsNone(cards.literal_sentence(wrong, line))
        self.assertIsNone(cards.literal_sentence(quoted, line + " " + line))
        self.assertIsNone(
            cards.literal_sentence(
                quoted, "No. The first workshop is not open to members."
            )
        )

    def test_buttons_and_unverified_or_contradicted_claims(self):
        label = dict(
            source_matched=True,
            source="text",
            quote="An evening class.",
            detail="Flask",
            gain="Evening class",
            confidence=0.93,
        )
        for changes in (
            dict(source="button"),
            dict(confidence=0),
            dict(confidence=True),
            dict(source_matched=False),
        ):
            self.assertIsNone(cards.whole_card(dict(label, **changes))["gain"])
        base = dict(
            promise="different",
            why="Different needs.",
            left_support="unsupported",
            right_support="supported",
        )
        self.assertEqual(
            cards.supported(base, dict(left=label, right=label))["promise"], "unclear"
        )

    def test_conflicting_claims_are_withheld_on_same_inputs(self):
        ad = dict(
            headline="Try",
            text="Try this.",
            button="Go",
            format="static",
            parts=[dict(sha256="f" * 64)],
        )
        answer = dict(
            promise="different",
            execution="different",
            layout="different",
            left={"detail": "x"},
            right={"detail": "y"},
        )
        result = cards.identity_guard(dict(left=ad, right=ad), answer)
        self.assertEqual(
            [result[n] for n in ("promise", "execution", "layout")], ["unclear"] * 3
        )
        new = dict(ad, text="Another idea.")
        result = cards.identity_guard(dict(left=ad, right=new), answer)
        self.assertEqual(
            (result["promise"], result["execution"]), ("different", "unclear")
        )
