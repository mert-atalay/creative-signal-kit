"""An observation can survive a missing quantity without entering confirmed totals.

These fixtures send fictional readings verbatim. Transport is always mocked.
"""

import json
from unittest.mock import patch

import codes
import test_repair_offers as kit

SAVE = "price_reduction"
GIFT = "gift"
HELD = kit.MENTION
BUTTON = "Learn more"


def term(role, quote, source="body"):
    return dict(role=role, quote=quote, evidence_id=source)


def sample(text, condition=None, *, value=GIFT, stated=None, amounts=None, **kwargs):
    offer = kit.gift(stated or text, condition, value=value, not_terms=[BUTTON], **kwargs)
    if amounts is not None:
        offer["amounts"] = amounts
    return kit.ad(offer, text=text)


def arabic(number, given, **kwargs):
    text = f"كوب مجاني للطلبات فوق {number} دولار."
    return sample(text, f"فوق {given}", **kwargs)


def bridge(start):
    claim, limit = "Free mug today.", "Members only."
    notes = [kit.ocr("first", claim, span=(0, 2500)),
             kit.ocr("logo", "Our Studio", span=(0, 10000)),
             kit.ocr("last", limit, span=(start, 10000))]
    offer = kit.gift(claim, limit, kind="image", cite=("first", "logo", "last"),
                     not_terms=["Our Studio", BUTTON], amounts=[])
    return kit.ad(offer, *notes, film=True)


class Offers(kit.Shop):
    def setUp(self):
        super().setUp()
        self.enterContext(patch.object(codes, "fill", lambda *_: None))

    def reply(self, row):
        # Replay the same readings on historical kits that cannot parse amounts.
        # A separate contract test ensures current kits really accept and store them.
        reply = super().reply(row)
        if "amounts" not in json.dumps(kit.schemas(*self.settings())["vision"]):
            reply["axes"]["offer_type"].pop("amounts", None)
        return reply

    def test_B1_older_reader_cannot_vouch_for_missing_amounts(self):
        prefix = "Free gift on orders over "
        cases = {
            "no symbol in reply": (sample(prefix + "$", stated=prefix.strip()), HELD),
            "date": (sample("Until May 5th $ off pottery kits.", value=SAVE), HELD),
            "open range": (sample("Save $50–$ on pottery kits.", value=SAVE), HELD),
            "one of two": (sample("Save 20% on orders over kr.", "on orders over kr",
                                  value=SAVE), HELD),
        }
        for unit in ("kr", "TRY", "USD"):
            cases[unit] = sample(prefix + unit + ".", "on orders over " + unit), HELD
        self.every_route(cases, routes=("assistant", "hosted", "gemini"))

    def test_B1_supported_amounts_and_unpriced_offers(self):
        threshold = "on orders over 500 kr"
        good = {
            "unpriced": (sample("Free apron today.", amounts=[]), (GIFT, None)),
            "design": (sample("Free CAD check for your design.", amounts=[]), (GIFT, None)),
            "saving": (sample("Save 20+% on pottery kits.", "20+%", value=SAVE,
                              amounts=[term("saving", "20+%")]), (SAVE, "20+%")),
            "minimum": (sample(f"Save 20% {threshold}.", threshold, value=SAVE,
                               amounts=[term("saving", "20%"), term("minimum", "500 kr")]),
                        (SAVE, threshold)),
            "range": (sample("Save $50–$75 on pottery kits.", value=SAVE,
                             amounts=[term("range", "$50–$75")]), (SAVE, None)),
            "two savings": (sample("Save 20% on brushes and 30% on clay.", value=SAVE,
                                   amounts=[term("saving", "20%"), term("saving", "30%")]),
                            (SAVE, None)),
        }
        self.every_route(good, routes=("assistant", "hosted", "gemini"))

    def test_B1_amounts_reach_saved_records_on_every_route(self):
        amount = term("minimum", "USD 85")
        row = sample("Free apron on orders over USD 85.", "on orders over USD 85",
                     amounts=[amount])
        for route in kit.LOADED:
            with self.subTest(route=route):
                rows = {"one": row}
                self.open(rows)
                self.read(route, rows)
                self.reload()
                saved = self.version()["vision"]["axes"]["offer_type"]
                self.assertEqual(saved.get("amounts"), [amount])
                self.assert_label(self.label(), (GIFT, "on orders over USD 85"))

    def test_B1_a_required_term_must_have_its_own_complete_evidence(self):
        text = "Save 20% on orders over 500 kr."
        saving = term("saving", "20%")
        minimum = term("minimum", "500 kr")
        cases = {}
        for key, amounts in (
            ("null", [saving, term("minimum", None)]),
            ("one of two", [saving]),
            ("wrong source", [saving, term("minimum", "500 kr", "title")]),
            ("reused saving", [saving, term("minimum", "20%")]),
            ("missing unit", [saving, term("minimum", "500")]),
            ("reversed", [term("minimum", "20%"), term("saving", "500 kr")]),
        ):
            cases[key] = sample(text, "on orders over 500 kr", value=SAVE, amounts=amounts), HELD
        for label, claim, amount in (
            ("half range", "Save $50–$75 on clay.", term("range", "$50")),
            ("exact vs at least", "Save 20+% on clay.", saving),
            ("declared minimum", "Free kit on orders over USD 85.", minimum),
            ("date", "Until May 5th $ off kits.", term("saving", "5")),
            ("open end", "Save $50–$ on clay.", term("range", "$50–$")),
        ):
            cases[label] = sample(claim, value=SAVE, amounts=[amount]), HELD
        self.every_route(cases, routes=("assistant", "gemini"))

    def test_B2_unexplained_buttons_and_unrelated_video_logo(self):
        claim = "Free mug today."
        cases = {
            button: (kit.ad(kit.gift(claim, amounts=[]), text=claim, button=button), HELD)
            for button in ("New members only", "On orders over $", "Over $55", "Pickup only")
        }
        cases["disjoint"] = bridge(8000), HELD
        self.every_route(cases, routes=("assistant", "hosted", "gemini"))

    def test_B2_directly_linked_limit_and_accounted_button(self):
        claim, limit = "Free mug today.", "New members only"
        cited = kit.gift(claim, limit, cite=("body", "button"), amounts=[])
        cases = {
            "button": (kit.ad(cited, text=claim, button=limit), (GIFT, limit)),
            "adjacent": (sample(f"{claim} {limit}", limit, stated=claim, amounts=[]), (GIFT, limit)),
            "overlap": (bridge(1000), (GIFT, "Members only.")),
        }
        self.every_route(cases, routes=("assistant",))

    def test_B3_legacy_partial_decimal_and_grouped_values_stay_out(self):
        cases = {num: (arabic(num, "٧"), HELD) for num in ("٧٬٥٠٠", "٧٫٥٠")}
        self.every_route(cases)

    def test_B3_clipped_amount_never_gets_an_agreement(self):
        row = arabic("٧٬٥٠٠", "٧", confidence=0.51)
        self.open({"one": row})
        self.read("assistant", {"one": row})
        self.assert_no_yes("ad-001")
        self.reload()
        self.assert_label(self.label(), HELD)

    def test_B3_draft_cannot_approve_a_truncated_minimum(self):
        for route in ("assistant", "gemini"):
            with self.subTest(route=route):
                self.assert_draft(self.draft(arabic("٧٬٥٠٠", "٧"), route), HELD)

    def test_B3_complete_minimum_and_corrected_reading(self):
        text = "Free apron on orders over USD 75."
        right = sample(text, "on orders over USD 75", amounts=[term("minimum", "USD 75")])
        wrong = sample(text, "on orders over USD 7", amounts=[term("minimum", "USD 7")])
        self.open({"one": wrong})
        self.read("assistant", {"one": wrong})
        self.assert_label(self.label(), kit.OUT)
        self.read("assistant", {"one": right})
        self.follow({"one": (GIFT, "on orders over USD 75")}, {"one": right})

    def test_B3_agreement_is_tied_to_the_cited_amount_on_reload(self):
        text = "Free apron on orders over USD 75."
        limit = "on orders over USD 75"
        valid = sample(text, limit, amounts=[term("minimum", "USD 75")], confidence=0.55)
        stale = sample(text, limit, amounts=[term("minimum", "USD 7")], confidence=0.55)
        self.open({"one": valid})
        self.read("assistant", {"one": valid})
        ticket, = (r["answer"] for r in self.data()["check"] if r["key"] == "offer_type")
        self.run_kit("save-labels", "--agree", ticket)
        self.assert_label(self.label(), (GIFT, limit))
        self.read("assistant", {"one": stale})
        kit.B4.assert_gone(self, ticket)

    offers = kit.B4.offers

    def test_B3_complete_versus_clipped_localized_amounts(self):
        cases = {}
        for number in ("٧٬٥٠٠", "٧٫٥٠"):
            exact = f"{number} دولار"
            full = term("minimum", exact)
            short = term("minimum", "٧")
            cases[number] = arabic(number, exact, amounts=[full]), (GIFT, f"فوق {exact}")
            cases[number + " short quote"] = arabic(number, exact, amounts=[short]), HELD
            cases[number + " short condition"] = arabic(number, "٧", amounts=[full]), HELD
        self.every_route(cases, routes=("assistant", "gemini"))

    def test_B1_explicit_no_amount_cannot_erase_a_visible_gap(self):
        cases = {
            "bare minimum": (sample("Free gift on orders over $", amounts=[]), HELD),
            "omitted ending": (sample("Free gift on orders over $",
                                       stated="Free gift on orders over", amounts=[]), HELD),
            "unmentioned threshold": (sample("Save 20% on orders over kr.", "on orders over kr",
                                               value=SAVE, amounts=[term("saving", "20%")]), HELD),
            "old gift": (sample("Free apron today."), HELD),
        }
        self.every_route(cases, routes=("assistant", "hosted"))
