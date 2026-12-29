"""Fictional discounts, exact source text and intentionally incomplete readings."""

from unittest.mock import patch

import codes
from test_followup_offers import GIFT, sample
from test_observed_offers import DISCOUNT, reading
from test_repair_offers import MENTION, Shop


class CurrencyContext(Shop):
    strict = True

    def setUp(self):
        super().setUp()
        self.enterContext(patch.object(codes, "fill", lambda *_: None))

    def test_missing_minimum_is_still_missing(self):
        cases = {}
        for limit in ("on orders over usd", "on orders over USD, this week"):
            line = f"Save 20% {limit}."
            # Neither omitting the minimum nor calling it a restriction supplies it.
            saving = [("saving", "20%")]
            cases[f"{line} omitted"] = reading(line, saving), MENTION
            terms = saving + [("restriction", limit)]
            cases[f"{line} wrong role"] = reading(line, terms, limit), MENTION
        self.every_route(cases)

    def test_short_words_at_the_end_are_not_missing_amounts(self):
        cases = {}
        for limit in ("when you sign up", "when you order from us"):
            line = f"Save 20% {limit}."
            # The full sentence includes the condition in both readings.
            saving = [("saving", "20%")]
            cases[f"{line} inline"] = reading(line, saving), (DISCOUNT, None)
            terms = saving + [("restriction", limit)]
            cases[f"{line} explicit"] = reading(line, terms, limit), (DISCOUNT, limit)
        self.every_route(cases)

    def test_complete_minimum_and_unpriced_design_service(self):
        limit = "on orders over $50"
        terms = [("saving", "20%"), ("minimum", "$50")]
        minimum = reading(f"Save 20% {limit}.", terms, limit)
        # CAD is a design tool here. The service has no printed amount.
        design = sample("Free CAD check for your design.", amounts=[])
        self.every_route({
            "minimum": (minimum, (DISCOUNT, limit)),
            "design": (design, (GIFT, None)),
        })
