"""Source checks for fictional ads. All four readers submit the same evidence offline."""

from unittest.mock import patch

import codes
from test_followup_offers import GIFT, sample, term
from test_observed_offers import DISCOUNT, TITLE, reading
from test_repair_offers import LOADED, Shop, ad, none

SAVING = ("saving", "20%")


class OfferScope(Shop):
    strict = True

    def setUp(self):
        super().setUp()
        # No fixture may invent an omitted quantity, condition or button.
        self.enterContext(patch.object(codes, "fill", lambda *_: None))

    def replay(self, cases):
        rows = {key: case[0] for key, case in cases.items()}
        for route in LOADED:
            with self.subTest(route=route):
                self.open(rows)
                self.read(route, rows)
                self.reload()
                versions = {
                    v["name"]: v for one in self.loaded()[2] for v in one["versions"]
                }
                asks = [q for q in self.data()["check"] if q["key"] == "offer_type"]
                self.assertEqual(
                    asks, [], "A missing source is not an approval decision"
                )
                for case, name in self.names.items():
                    with self.subTest(case=case):
                        row, hook, status = cases[case]
                        version = versions[name]
                        label = version["labels"]["offer_type"]
                        self.assertEqual(
                            version["vision"]["axes"]["offer_type"],
                            self.reply(row)["axes"]["offer_type"],
                        )
                        self.assertIs(
                            label["commercially_supported"],
                            status == "available",
                            label,
                        )
                        self.assertEqual(label["offer_status"], status, label)
                        self.assertEqual(label["creative_offer"], hook, label)
                        if status in ("unverified", "unknown"):
                            self.assertTrue(label.get("needs_evidence"))
                            self.assertTrue(label.get("why"))

    def test_ordinary_words_and_nonfinancial_scope(self):
        cases = {}
        for limit in ("on every pen", "on it all", "when you sign up"):
            line = f"Save 20% {limit}."
            cases[f"{limit} inline"] = reading(line, [SAVING]), DISCOUNT, "available"
            terms = [SAVING, ("restriction", limit)]
            cases[f"{limit} explicit"] = (
                reading(line, terms, limit),
                DISCOUNT,
                "available",
            )
        cases["design"] = (
            sample("Free CAD check for your design.", amounts=[]),
            GIFT,
            "available",
        )
        self.replay(cases)

    def test_missing_limit_survives_punctuation_and_extra_words(self):
        cases = {}
        for tail in ("USD*", "USD this week", "USD", "kr"):
            limit = f"on orders over {tail}"
            line = f"Save 20% {limit}."
            for name, condition, amounts in (
                ("omitted", None, [SAVING]),
                ("wrong role", limit, [SAVING, ("restriction", limit)]),
                ("declared missing", limit, [SAVING, ("minimum", None)]),
            ):
                cases[f"{tail} {name}"] = (
                    reading(line, amounts, condition),
                    DISCOUNT,
                    "unverified",
                )
        self.replay(cases)

    def test_literal_amounts_with_their_own_units_and_qualifiers(self):
        cases = {}
        for amount, fragment in (
            ("PEN 75", "PEN 7"),
            ("1000 ALL", "1000"),
            ("USD 79.95", "USD 79"),
            ("1,250 kr", "250 kr"),
        ):
            limit = f"on orders over {amount}"
            line = f"Save 20% {limit} this week."
            for value, status in ((amount, "available"), (fragment, "unverified")):
                terms = [SAVING, ("minimum", value)]
                cases[f"{amount} as {value}"] = (
                    reading(line, terms, limit),
                    DISCOUNT,
                    status,
                )
        for amount, fragment in (("50%*", "50%"), ("-20%", "20%"), ("12,5%", "5%")):
            line = f"Save {amount} on notebooks."
            for value, status in ((amount, "available"), (fragment, "unverified")):
                cases[f"{amount} as {value}"] = (
                    reading(line, [("saving", value)]),
                    DISCOUNT,
                    status,
                )
        self.replay(cases)

    def test_an_unclassified_button_remains_open_until_the_reader_accounts_for_it(self):
        line = "Save 20% on notebooks."
        missing = reading(line, [SAVING])
        missing["offer"]["not_terms"] = [TITLE]
        corrected = reading(line, [SAVING])
        limited = dict(missing, button="Only on orders over USD 80")
        self.replay(
            {
                "unclassified": (missing, DISCOUNT, "unverified"),
                "explained": (corrected, DISCOUNT, "available"),
                "qualifying": (limited, DISCOUNT, "unverified"),
                "negative needs the button": (
                    ad(none("title", "body", "look-1")),
                    None,
                    "unknown",
                ),
                "negative inspected": (ad(none()), None, "not_offered"),
            }
        )
        self.open({"same": missing})
        self.read("assistant", {"same": missing})
        self.reload()
        self.assertRegex(self.label()["why"].lower(), r"button|learn more")
        self.assert_no_yes("ad-001")
        self.read("assistant", {"same": corrected})
        self.follow({"same": (DISCOUNT, None)}, {"same": corrected})

    def test_a_repeated_denial_cannot_back_an_active_gift(self):
        denied = "No free refill."
        repeated = f"{denied} {denied}"
        active = "Free refill with every fountain pen."
        limit = "with every fountain pen"
        self.replay(
            {
                "no offer": (ad(none(), text=repeated), None, "not_offered"),
                "denied": (
                    sample(repeated, stated=denied, offers_now="no", amounts=[]),
                    None,
                    "unverified",
                ),
                "active": (
                    sample(active, limit, amounts=[term("restriction", limit)]),
                    GIFT,
                    "available",
                ),
            }
        )
        # The reader clips the same denial twice. Neither occurrence is a full claim.
        clipped = sample(repeated, stated="free refill", amounts=[])
        for route in LOADED:
            with self.subTest(route=route):
                self.open({"clipped": clipped})
                self.read(route, {"clipped": clipped})
                self.reload()
                self.assertIs(self.label()["commercially_supported"], False)
                self.assert_no_yes("ad-001")
