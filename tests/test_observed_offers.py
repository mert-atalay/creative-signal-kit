"""Fictional course ads. These are the reader's exact replies, including errors."""

import re
from unittest.mock import patch

import codes
import repair_browser
import test_repair_briefs as briefs
from test_repair_offers import ABSENT, LOADED, MENTION, UNKNOWN, Shop, ad, gift, none

TITLE = "Speak with confidence"
BUTTON = "Learn more"
DISCOUNT = "price_reduction"
COUNT = (DISCOUNT, None)


def reading(line, terms, condition=None, *, post=None, **more):
    """Never infer a quote, role, condition or other statement from the post."""
    amounts = [
        dict(role=role, quote=quote, evidence_id="body") for role, quote in terms
    ]
    label = gift(
        line,
        condition,
        amounts=amounts,
        value=DISCOUNT,
        not_terms=[TITLE, BUTTON],
        **more,
    )
    return ad(label, text=line if post is None else post, headline=TITLE, button=BUTTON)


class ObservedOffers(Shop):
    strict = True

    def setUp(self):
        super().setUp()
        self.enterContext(patch.object(codes, "fill", lambda *_: None))

    def test_complete_printed_discounts(self):
        rows = {
            line: reading(line, [("saving", q) for q in quotes])
            for line, quotes in (
                ("-20% on all evening courses.", ["-20%"]),
                ("Save 50%* on evening courses.", ["50%*"]),
                ("Jetzt 20%-Rabatt auf alle Kurse.", ["20%"]),
                ("Gratis 50€-Gutschein für alle.", ["50€"]),
                ("Take $50off any course.", ["$50off"]),
                ("Save 20% — this week.", ["20%"]),
                ("20% + 10% off courses.", ["20%", "10%"]),
                ("Save Rs. 500 on any course.", ["Rs. 500"]),
                ("Save 20% on evening courses.", ["20%"]),
            )
        }
        self.every_route({line: (row, COUNT) for line, row in rows.items()})

    def test_unpriced_limits_with_and_without_a_readers_condition(self):
        cases = {}
        for unit in ("USD", "kr", "TL"):
            limit = f"on orders over {unit}"
            line = f"Save 20% {limit}."
            for case, condition, extras in (
                ("wrong role", limit, [("restriction", limit)]),
                ("forgot limit", None, []),
            ):
                row = reading(line, [("saving", "20%"), *extras], condition)
                cases[f"{unit} {case}"] = row, MENTION
        self.every_route(cases)

    def test_keep_the_observation_without_moving_its_spend_to_confirmed(self):
        limit = "on orders over USD"
        line = f"Save 20% {limit}."
        saving = ("saving", "20%")
        rows = {
            "complete": reading("Save 20% this week.", [saving]),
            "unresolved": reading(line, [saving, ("minimum", None)], limit),
            "not given": reading(line, [saving], limit),
            "unchecked": ad(none("title")),
            "absent": ad(none()),
        }
        wants = {
            "complete": COUNT,
            "unresolved": MENTION,
            "not given": MENTION,
            "unchecked": UNKNOWN,
            "absent": ABSENT,
        }
        for route in LOADED:
            with self.subTest(route=route):
                self.open(rows)
                self.read(route, rows)
                self.follow(wants, rows)
                for case, name in self.names.items():
                    with self.subTest(case=case):
                        label = self.label(name)
                        observed = DISCOUNT if wants[case] in (COUNT, MENTION) else None
                        self.assertIn("creative_offer", label)
                        self.assertEqual(label["creative_offer"], observed)
                        self.assertIs(label.get("commercially_supported"), case == "complete")

    def test_exact_quantities_and_known_fine_print(self):
        decimal = "Save 12,5% today."
        pair = "Save 20% + 10% on weekends."
        star = "Save 50%* on evening courses."
        post = star + " *Minimum purchase USD 95."
        cases = {
            "comma decimal": (reading(decimal, [("saving", "12,5%")]), COUNT),
            "fraction only": (reading(decimal, [("saving", "5%")]), MENTION),
            "one saving missing": (reading(pair, [("saving", "20%")]), MENTION),
            "footnote ignored": (reading(star, [("saving", "50%*")], post=post), MENTION),
            "missing range end": (
                reading("Save $50–$ this weekend.", [("range", "$50–$")]),
                MENTION,
            ),
            "missing unit": (
                reading("Save 50–75 USD on courses.", [("range", "50–75")]),
                MENTION,
            ),
            "complete range": (
                reading("Save 50–75 USD on courses.", [("range", "50–75 USD")]),
                COUNT,
            ),
        }
        self.every_route(cases, routes=("assistant", "gemini"))

    def wrong_role(self):
        # The second term is really a minimum. No validation can certify the role.
        line = "Save 20% on orders over $85."
        row = reading(line, [("saving", "20%"), ("price", "$85")], "on orders over $85")
        rows = {"wrong": row}
        self.open(rows)
        self.read("assistant", rows)
        self.reload()
        self.assertEqual(
            self.version()["vision"]["axes"]["offer_type"]["amounts"],
            row["offer"]["amounts"],
        )
        return self.workspace / "ads/index.html"

    def test_generated_page_does_not_present_roles_as_verified_terms(self):
        html = self.wrong_role().read_text("utf8")
        self.assertFalse("Terms read from this ad" in html)
        attribution = (
            r"(?i)(?:amounts|roles|terms)[^\n]{0,90}(?:label|reader|assistant)|"
            r"(?:label|reader|assistant)[^\n]{0,90}(?:amounts|roles|terms)"
        )
        self.assertIsNotNone(re.search(attribution, html))

    def test_visible_amounts_attribute_the_wrong_role_to_the_reader(self):
        page = repair_browser.read(self.wrong_role(), "ad/ad-001")["ad/ad-001"]
        self.assertIn("Save 20% on orders over $85.", page)
        self.assertRegex(page, r"(?i)(label|reader|assistant)[^\n]*price\s+\$85")


class BriefCopies(briefs.Case):
    def test_invisible_mark_and_terminal_period_do_not_make_new_briefs(self):
        for copy in ("Hand\u200bmade mugs.", "Handmade mugs"):
            for together in (False, True):
                with self.subTest(copy=copy, together=together):
                    self.fresh()
                    first = self.brief(message="Handmade mugs.")
                    second = self.brief(message=copy, title="Mugs for two")
                    if together:
                        self.assertIn("Brief 1", self.repeat(first, second))
                    else:
                        self.keep(first)
                        self.assertIn("brief-001", self.repeat(second))

    def test_decimal_point_inside_the_promise_still_matters(self):
        first = self.brief(message="Save 1.5% on mugs.")
        second = self.brief(message="Save 15% on mugs.", title="Mugs for two")
        self.keep(first, second)
        self.assertEqual(len(self.on_disk()), 2)
