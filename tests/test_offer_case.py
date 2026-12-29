"""Capitalization alone must not supply a missing purchase amount."""

from unittest.mock import patch

import codes
import test_offer_scope
from test_observed_offers import DISCOUNT, reading
from test_repair_offers import Shop


class OfferCase(Shop):
    strict = True
    replay = test_offer_scope.OfferScope.replay

    def setUp(self):
        super().setUp()
        self.enterContext(patch.object(codes, "fill", lambda *_: None))

    def test_same_purchase_threshold_and_same_ordinary_word_in_capitals(self):
        cases = {}
        for line, status in (
            ("Save 20% on purchases of USD.", "unverified"),
            ("Save 20% on orders over USD*.", "unverified"),
            ("Save 20% on every pen.", "available"),
        ):
            for claim in (line, line.upper()):
                row = reading(claim, [("saving", "20%")])
                cases[claim] = row, DISCOUNT, status
        self.replay(cases)


if __name__ == "__main__":
    import unittest

    unittest.main()
