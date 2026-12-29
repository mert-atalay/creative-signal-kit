"""Fictional offer and a separate line of small print, checked as a typed reread."""

import unittest

from test_offer_reread import ART, reading, status, still


class PurchaseReread(unittest.TestCase):
    def test_small_print_must_support_the_threshold_itself(self):
        for condition, role, quote, supported in (
            ("On purchases of USD.", "restriction", "USD", False),
            ("With a minimum order of USD 75.", "price", "USD 75", False),
            (
                "On orders over USD through May 5.",
                "quantity",
                "USD through May 5",
                False,
            ),
            ("On orders over USD until 5 PM.", "minimum", "USD until 5 PM", False),
            ("On purchases of USD 75.", "minimum", "USD 75", True),
            (
                "For returning customers.",
                "restriction",
                "For returning customers",
                True,
            ),
        ):
            with self.subTest(condition=condition, role=role):
                unit = still(art=condition)
                reply = reading(unit, minimum="stated" if role == "minimum" else "none")
                reply["amounts"][-1] = dict(id=ART, role=role, quote=quote)
                label = status(unit, reply)
                self.assertIs(label["commercially_supported"], supported)
                self.assertEqual(label["creative_offer"], "price_reduction")


if __name__ == "__main__":
    unittest.main()
