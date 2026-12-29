"""Offline fictional readings. A date, restriction or price cannot prove a threshold."""

from unittest.mock import patch

import codes
import test_offer_scope as scope
from test_observed_offers import DISCOUNT, reading
from test_repair_offers import Shop


def sale(condition, term=None, *, aside=None):
    claim = f"Save 20% {condition}."
    terms = [("saving", "20%")]
    if term:
        terms.append(term)
    row = reading(
        claim,
        terms,
        condition if term else None,
        post=f"{claim} {aside}" if aside else claim,
    )
    if aside:
        row["offer"]["not_terms"].append(aside)
    return row


class PurchaseEvidence(Shop):
    strict = True
    replay = scope.OfferScope.replay

    def setUp(self):
        super().setUp()
        self.enterContext(patch.object(codes, "fill", lambda *_: None))

    def test_no_price_or_date_can_fill_a_purchase_condition(self):
        aside = "The sample pack costs USD 75."
        cases = {
            "omitted amount": sale("on purchases of USD"),
            "restriction only": sale("on purchases of USD", ("restriction", "USD")),
            "price elsewhere": sale(
                "on purchases of USD", ("restriction", "USD"), aside=aside
            ),
            "ordinary price": sale(
                "with a minimum order of USD 75", ("price", "USD 75")
            ),
            "date as quantity": sale(
                "on orders over USD through May 5", ("quantity", "USD through May 5")
            ),
            "time as minimum": sale(
                "on orders over USD until 5 PM", ("minimum", "USD until 5 PM")
            ),
        }
        self.replay({k: (row, DISCOUNT, "unverified") for k, row in cases.items()})

    def test_real_threshold_and_plain_words_survive(self):
        aside = "The sample pack costs USD 75."
        cases = {
            "minimum": sale("on purchases of USD 50", ("minimum", "USD 50")),
            "minimum and list price": sale(
                "with a minimum order of USD 50", ("minimum", "USD 50"), aside=aside
            ),
            "normal wording": sale("on every pen", aside=aside),
            "nonfinancial restriction": sale(
                "for returning customers", ("restriction", "for returning customers")
            ),
        }
        self.replay({k: (row, DISCOUNT, "available") for k, row in cases.items()})


if __name__ == "__main__":
    import unittest

    unittest.main()
