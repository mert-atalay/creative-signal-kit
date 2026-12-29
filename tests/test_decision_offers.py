"""Offline checks for a second reading and the limits of what it can change."""

import json
from base64 import b64encode
from copy import deepcopy
from unittest import TestCase
from unittest.mock import patch

import codes
import test_observed_offers as observed
from test_gemini import image
from test_repair_offers import Shop, ad, none


class SharedWording(Shop):
    def test_a_headline_repeated_inside_an_offer_does_not_erase_its_saving(self):
        self.enterContext(patch.object(codes, "fill", lambda *_: None))
        cases = {}
        for title in ("Evening courses", "Speak with confidence"):
            row = observed.reading("Save 20% on evening courses.", [("saving", "20%")])
            row["headline"] = title
            row["offer"]["not_terms"] = [title, observed.BUTTON]
            cases[title] = row, observed.COUNT
        self.every_route(cases)

# These choices come from the review protocol, independent of the payload builder.
CHOICES = {
    "creative": {"yes", "no", "unclear"},
    "commercial": {"supported", "incomplete", "none", "unclear"},
    "role": {"saving", "price", "gift", "none", "unclear"},
}
POSITIVE = dict(creative="yes", commercial="supported", role="saving")
ABSENT = dict(creative="no", commercial="none", role="none")


def response(choices):
    answers = {}
    for key, winner in choices.items():
        probabilities = {option: float(option == winner) for option in CHOICES[key]}
        answers[key] = dict(
            type="choice", choice=winner, confidence=1.0, probabilities=probabilities
        )
    return dict(answers=answers)


class SecondOpinion(TestCase):
    def setUp(self):
        from src.creative_signal import decision_offers

        self.reader = decision_offers

    def test_independent_choices_include_an_uncertain_option(self):
        raw = image()
        copy = {
            "headline": "Handmade plates",
            "primary": "Save 20% on orders over USD 95.",
            "cta": "Shop now",
            "host": "private-shop.example",
            "claim_refs": ["private-reference"],
        }
        payload = self.reader.request(copy, raw)
        self.assertEqual(set(payload), {"model", "input", "questions"})
        self.assertEqual(payload["model"], "gemini-decision-2")
        body = json.dumps(payload["input"])
        self.assertIn(b64encode(raw).decode(), body)
        for field in ("headline", "primary", "cta"):
            self.assertIn(copy[field], body)
        self.assertNotIn("private-", body)
        self.assertEqual(set(payload["questions"]), set(CHOICES))
        for name, item in payload["questions"].items():
            self.assertEqual(item["type"], "choice")
            self.assertEqual(set(item["criteria"]), CHOICES[name])
            self.assertTrue(item["instructions"])

    def test_valid_replies_can_express_uncertainty_and_absence(self):
        for choices in (POSITIVE, ABSENT, dict.fromkeys(CHOICES, "unclear")):
            with self.subTest(choices=choices):
                self.assertEqual(self.reader.parse(response(choices)), choices)

    def test_a_tied_choice_stays_uncertain(self):
        reply = response(POSITIVE)
        reply["answers"]["creative"].update(
            probabilities={"yes": 0.5, "no": 0.5, "unclear": 0.0}, confidence=0.5
        )
        self.assertEqual(self.reader.parse(reply)["creative"], "unclear")

    def test_invalid_replies_cannot_supply_an_opinion(self):
        good = response(POSITIVE)
        answers = good["answers"]
        for problem in (
            None,
            {},
            dict(answers=[]),
            dict(answers={"creative": answers["creative"]}),
            dict(answers=answers | {"other": answers["creative"]}),
            dict(error={"message": "safety"}),
        ):
            with self.subTest(problem=problem), self.assertRaises(ValueError):
                self.reader.parse(problem)
        for changed in (
            dict(type="noul"),
            dict(choice="approved"),
            dict(confidence=True),
            dict(confidence=float("nan")),
            dict(confidence=-1),
            dict(probabilities={"yes": 1.0}),
            dict(probabilities={"yes": 0.9, "no": 0.9, "unclear": 0.0}),
            dict(probabilities={"yes": 0.0, "no": 1.0, "unclear": 0.0}),
        ):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                bad = deepcopy(good)
                bad["answers"]["creative"].update(changed)
                self.reader.parse(bad)

    def assert_advice(self, label, opinion, category, supported):
        before = deepcopy((label, opinion))
        result = self.reader.reconcile(label, opinion)
        self.assertEqual((label, opinion), before)
        self.assertEqual(result["creative_offer"], category)
        self.assertIs(result["commercially_supported"], supported)
        self.assertTrue(result["reason"])

    def test_agreement_can_preserve_support_but_never_supply_it(self):
        label = dict(creative_offer="price_reduction", commercially_supported=True)
        self.assert_advice(label, POSITIVE, "price_reduction", True)
        gift = dict(creative_offer="gift", commercially_supported=True)
        self.assert_advice(gift, POSITIVE | {"role": "gift"}, "gift", True)
        for opinion in (
            None,
            ABSENT,
            POSITIVE | {"creative": "unclear"},
            POSITIVE | {"commercial": "unclear"},
            POSITIVE | {"commercial": "incomplete"},
            POSITIVE | {"role": "unclear"},
            POSITIVE | {"role": "price"},
        ):
            with self.subTest(opinion=opinion):
                self.assert_advice(label, opinion, "price_reduction", False)
        for category in ("price_reduction", None):
            held = dict(creative_offer=category, commercially_supported=False)
            self.assert_advice(held, POSITIVE, category, False)
            self.assert_advice(held, ABSENT, category, False)


class ReviewPreview(Shop):
    """Exercise the full review wrapper while replacing all network transport."""

    def setUp(self):
        super().setUp()
        from tools import review_offers

        self.review = review_offers.review
        self.post = self.enterContext(patch.object(review_offers, "_post"))
        self.post.return_value = json.dumps(response(POSITIVE)).encode()
        self.enterContext(patch.object(codes, "fill", lambda *_: None))
        limit = "on orders over USD"
        saving = ("saving", "20%")
        rows = {
            "first": observed.reading("Save 20% on all courses.", [saving]),
            "second": observed.reading(
                f"Save 20% {limit}.", [saving, ("minimum", None)], limit
            ),
            "third": ad(none()),
        }
        self.open(rows)
        self.read("assistant", rows)
        self.reload()
        self.media = self.ads / "media" / "shelf-1-1.png"

    def test_preview_and_unmatched_confirmations_cannot_send_data(self):
        unit = self.unit()
        before = deepcopy(unit)
        confirm = self.review(unit, self.media)["confirm"]
        self.assertTrue(confirm)
        self.assertEqual(unit, before)
        for options in (
            dict(allow_upload=True),
            dict(confirm=confirm),
            dict(allow_upload=True, confirm="not-the-confirmation"),
        ):
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.review(unit, self.media, **options)
        approved = dict(allow_upload=True, confirm=confirm)
        for change in (
            {"revision_id": "ad-999"},
            {"copy": unit["copy"] | {"primary": "Save 35% this week."}},
            {"checks": unit["checks"] | {"rights": "unknown"}},
            {"completeness": "partial"},
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.review(unit | change, self.media, **approved)
        with self.assertRaises(ValueError):
            self.review(unit, self.media.with_name("shelf-2-1.png"), **approved)
        self.post.assert_not_called()

    def test_a_review_never_changes_the_saved_record_or_supplies_missing_proof(self):
        for index, category, supported in (
            (1, "price_reduction", True),
            (2, "price_reduction", False),
            (3, None, False),
        ):
            with self.subTest(index=index):
                name = f"ad-{index:03d}"
                media = self.media.with_name(f"shelf-{index}-1.png")
                unit, original = self.unit(name), self.path(name).read_bytes()
                before = deepcopy(unit)
                confirm = self.review(unit, media)["confirm"]
                advice = self.review(unit, media, allow_upload=True, confirm=confirm)
                self.assertEqual(advice["opinion"], POSITIVE)
                self.assertEqual(advice["result"]["creative_offer"], category)
                self.assertIs(advice["result"]["commercially_supported"], supported)
                self.assertEqual(unit, before)
                self.assertEqual(self.path(name).read_bytes(), original)
                self.assertEqual(self.unit(name), before)
                self.assertEqual(self.post.call_count, index)
                sent = self.post.call_args.args[0]
                self.assertEqual(json.loads(sent)["model"], "gemini-decision-2")
                for private in (name, unit["copy"]["host"], str(media), "choose_clay"):
                    self.assertNotIn(private.encode(), sent)

    def test_bad_reply_is_rejected_without_echoing_private_text(self):
        unit = self.unit()
        confirm = self.review(unit, self.media)["confirm"]
        for raw in (b"private-text", b'{"answers":{"creative":"private-text"}}'):
            with self.subTest(raw=raw):
                self.post.return_value = raw
                with self.assertRaises(ValueError) as error:
                    self.review(unit, self.media, allow_upload=True, confirm=confirm)
                self.assertNotIn("private-text", str(error.exception))
                self.assertEqual(unit, self.unit())
        self.assertEqual(self.post.call_count, 2)
