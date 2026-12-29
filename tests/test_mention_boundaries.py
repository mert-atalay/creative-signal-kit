"""Fictional tea offers at the boundary between a mention and spend credit."""

from unittest import TestCase

from full_reading import amount
from test_offers_now import ad_with, offer

from src.creative_signal import ad_groups
from src.creative_signal.vision_audit import audit_unit


GIFT = "Free tea scoop."
CURRENT = ("evidence-v9", "evidence-v10-glossary-labels")


def tea_ad(version, post, sentence, **changes):
    tag = offer(value="gift", full_sentence=sentence, **changes)
    return ad_with(tag, post=post, note=f'"{post}"', version=version)


def questions(unit):
    version = dict(name="ad-001", labels=ad_groups.labels(unit, 0.8))
    return ad_groups.to_check([dict(versions=[version])], {}, {})


class MentionBoundaries(TestCase):
    def assert_no_credit(self, unit):
        self.assertNotIn("offer_type", audit_unit(unit, 0.8)["eligible_axes"])
        label = ad_groups.labels(unit, 0.8)["offer_type"]
        self.assertNotEqual(label["state"], "sure")
        self.assertEqual(questions(unit), [])
        # Previously saved answers must not bypass the same evidence boundary.
        agreed = {"offer_type": label.get("answer", label["value"])}
        saved = ad_groups.labels(unit, 0.8, agreed=agreed)["offer_type"]
        self.assertNotEqual(saved["state"], "sure")
        self.assertNotEqual(saved["offer_status"], "available")
        self.assertNotIn("offer", saved)

    def assert_available(self, unit):
        self.assertEqual(audit_unit(unit, 0.8)["eligible_axes"]["offer_type"], "gift")
        label = ad_groups.labels(unit, 0.8)["offer_type"]
        self.assertEqual(label["state"], "sure")
        self.assertEqual(label["offer_status"], "available")

    def test_unlocated_picture_does_not_establish_a_gift_or_its_minimum(self):
        for version in CURRENT:
            with self.subTest(version=version):
                unit = tea_ad(
                    version,
                    "Fresh tea.",
                    GIFT,
                    source_kind="image",
                    evidence_ids=["pixels"],
                    condition="Orders over 100",
                )
                spot = next(
                    e for e in unit["vision"]["evidence"] if e["id"] == "pixels"
                )
                spot.update(note="Blue bowl.", box=None)
                self.assert_no_credit(unit)

    def test_located_image_quote_includes_the_condition(self):
        sentence = "Free tea scoop with every tin."
        unit = tea_ad(
            "evidence-v9",
            "Fresh tea.",
            sentence,
            source_kind="image",
            evidence_ids=["ocr"],
            condition="with every tin",
            amounts=[amount("restriction", "with every tin", "ocr")],
        )
        spot = next(e for e in unit["vision"]["evidence"] if e["id"] == "ocr")
        spot.update(note=f'"{sentence}"', box=[0.1, 0.2, 0.9, 0.4])
        self.assert_available(unit)

    def test_unfinished_minimum_is_a_mention_even_if_condition_is_omitted(self):
        sentence = "Free tea scoop if the total is at least"
        for version in CURRENT:
            for condition in (None, "if the total is at least"):
                with self.subTest(version=version, condition=condition):
                    unit = tea_ad(version, sentence, sentence, condition=condition)
                    self.assert_no_credit(unit)
                    label = ad_groups.labels(unit, 0.8)["offer_type"]
                    self.assertEqual(label["offer_status"], "unverified")
                    self.assertEqual(label["descriptive_value"], "gift")

    def test_complete_minimum_and_unconditional_gift_can_count(self):
        minimum = amount("quantity", "3 tins", "words")
        for sentence, condition, amounts in (
            ("Free tea scoop if you buy 3 tins.", "if you buy 3 tins", [minimum]),
            (GIFT, None, []),
        ):
            with self.subTest(sentence=sentence):
                unit = tea_ad(
                    "evidence-v9",
                    sentence,
                    sentence,
                    condition=condition,
                    amounts=amounts,
                )
                self.assert_available(unit)

    def test_agreement_cannot_create_a_sentence_missing_from_the_ad(self):
        for version in ("assistant-v4", "evidence-v8", *CURRENT):
            with self.subTest(version=version):
                unit = tea_ad(version, "Fresh tea.", GIFT)
                self.assert_no_credit(unit)

    def test_nobody_reverses_a_no_with_a_yes(self):
        """Changed in 1.7.0: a clear no needs a new reading, and unclear needs a yes."""
        self.assert_no_credit(tea_ad("assistant-v4", GIFT, GIFT, offers_now="no"))

    def test_person_can_settle_an_open_answer_for_the_exact_words(self):
        unit = tea_ad("assistant-v4", GIFT, GIFT, offers_now="unclear")
        [question] = questions(unit)
        self.assertEqual(question["sentence"], GIFT)
        agreed = {"offer_type": question["answer"].split("=", 1)[1]}
        label = ad_groups.labels(unit, 0.8, agreed=agreed)["offer_type"]
        self.assertTrue(label["agreed"])
        self.assertEqual(label["offer_status"], "available")
