"""A legacy reading must supply the missing comparison value in its own clause."""

from unittest.mock import patch

import codes
import test_offer_scope as scope
from test_observed_offers import DISCOUNT, reading
from test_repair_offers import Shop

SAVE = ("saving", "20%")


def discount(limit, term=None, *, aside=None):
    line = f"Save 20% {limit}."
    post = f"{line} {aside}" if aside else line
    row = reading(
        line, [SAVE, term] if term else [SAVE], limit if term else None, post=post
    )
    if aside:
        row["offer"]["not_terms"].append(aside)
    return row


class OfferOperands(Shop):
    strict = True
    replay = scope.OfferScope.replay

    def setUp(self):
        super().setUp()
        self.enterContext(patch.object(codes, "fill", lambda *_: None))

    def test_a_restriction_cannot_supply_the_missing_operand(self):
        cases = {}
        for short in ("USD", "USD*", "USD this Friday"):
            limit = f"on orders over {short}"
            row = discount(limit, ("restriction", short))
            cases[short] = row, DISCOUNT, "unverified"
        for limit in ("on orders over", "on orders ≥", "on orders over [USD]"):
            cases[limit] = discount(limit), DISCOUNT, "unverified"
        self.replay(cases)

    def test_real_minima_and_unrelated_text(self):
        aside = "The display model costs USD 90."
        cases = {}
        for limit in ("on styling gel", "on your first try"):
            row = discount(limit, ("restriction", limit), aside=aside)
            cases[limit] = row, DISCOUNT, "available"
        for amount in ("USD 90", "90 USD", "USD 90+"):
            row = discount(f"on orders over {amount}", ("minimum", amount), aside=aside)
            cases[amount] = row, DISCOUNT, "available"
        self.replay(cases)

    def test_the_ordinary_price_does_not_establish_the_minimum(self):
        aside = "The display model costs USD 90."
        limit = "on orders over USD"
        missing = discount(limit, ("restriction", "USD"), aside=aside)
        unrelated = discount(limit, ("minimum", "USD 90"), aside=aside)
        mistaken = discount("on orders over USD 90", ("price", "USD 90"))
        self.replay(
            {
                "unrelated number": (missing, DISCOUNT, "unverified"),
                "borrowed from next sentence": (unrelated, DISCOUNT, "unverified"),
                "misclassified as price": (mistaken, DISCOUNT, "unverified"),
            }
        )
