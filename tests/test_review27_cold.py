"""Independent checks for quantities in a fictional studio's ads."""

import test_followup_offers as evidence
import test_repair_offers as kit


def offer(text, *amounts, limit=None, value=evidence.SAVE):
    return evidence.sample(
        text, limit, value=value, amounts=[evidence.term(*one) for one in amounts]
    )


class Occurrences(kit.Shop):
    def setUp(self):
        super().setUp()
        self.enterContext(kit.patch.object(kit.codes, "fill", lambda *_: None))

    def check_readings(self, cases):
        self.every_route(cases, routes=("assistant",))

    def test_one_citation_does_not_prove_both_roles(self):
        limit = "on orders over $20"
        text = f"Save $20 {limit}."
        self.check_readings({
            "missing minimum": (offer(text, ("saving", "$20"), limit=limit), kit.MENTION),
            "missing saving": (offer(text, ("minimum", "$20"), limit=limit), kit.MENTION),
        })

    def test_equal_values_in_distinct_places_can_support_both_roles(self):
        limit = "on orders over $20"
        text = f"Save $20 {limit}."
        saving, minimum = ("saving", "$20"), ("minimum", "$20")
        self.check_readings({
            "saving first": (offer(text, saving, minimum, limit=limit), (evidence.SAVE, limit)),
            "minimum first": (offer(text, minimum, saving, limit=limit), (evidence.SAVE, limit)),
        })

    def test_inline_limit_needs_evidence_even_when_the_amount_list_is_empty(self):
        cases = {}
        for unit in ("USD", "kr"):
            limit = f"on orders over {unit}"
            text = f"Free gift {limit}."
            cases[unit] = offer(text, limit=limit, value=evidence.GIFT), kit.MENTION
        self.check_readings(cases)

    def test_complete_plus_and_currency_suffix(self):
        limit = "on orders of $50+"
        self.check_readings({
            "minimum": (offer(f"Free gift {limit}.", ("minimum", "$50+"),
                              limit=limit, value=evidence.GIFT), (evidence.GIFT, limit)),
            "suffix": (offer("Save $50 CAD today.", ("saving", "$50 CAD")),
                       (evidence.SAVE, None)),
        })

    def test_clipped_unit_and_open_range(self):
        self.check_readings({
            "clipped": (offer("Save $50 CAD today.", ("saving", "$50")), kit.MENTION),
            "open range": (offer("Save $50 – on selected kits.", ("saving", "$50")), kit.MENTION),
        })

    def test_controls(self):
        limit = "on orders over $100"
        self.check_readings({
            "unpriced": (offer("Free CAD check for your design.", value=evidence.GIFT),
                         (evidence.GIFT, None)),
            "limited": (offer(f"Save $20 {limit}.", ("saving", "$20"), ("minimum", "$100"),
                              limit=limit), (evidence.SAVE, limit)),
            "unresolved": (offer(f"Save $20 {limit}.", ("saving", "$20"), ("minimum", None),
                                 limit=limit), kit.MENTION),
            "separate line": (evidence.sample("Free mug. Members only.", "Members only.",
                                               stated="Free mug.", amounts=[]),
                              (evidence.GIFT, "Members only.")),
        })
