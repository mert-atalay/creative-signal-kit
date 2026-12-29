"""A complete saving includes its printed unit, even across a range."""

import test_followup_offers as evidence
import test_repair_offers as kit


class PrintedUnits(kit.Shop):
    def setUp(self):
        super().setUp()
        self.enterContext(kit.patch.object(kit.codes, "fill", lambda *_: None))

    def test_all_parts_of_the_unit_belong_to_the_quote(self):
        cases = {}
        for role, printed, clipped in (
            ("range", "50–75 USD", "50–75"),
            ("saving", "USD $75", "$75"),
        ):
            text = f"Save {printed} today."
            for quote, want in ((printed, (evidence.SAVE, None)), (clipped, kit.MENTION)):
                cases[quote] = evidence.sample(
                    text, value=evidence.SAVE, amounts=[evidence.term(role, quote)]
                ), want
        self.every_route(cases, routes=("assistant",))

    def test_standalone_conditions_keep_their_own_evidence(self):
        claim = "Free mug today."
        cases = {}
        for limit, amounts, want in (
            ("On orders over USD.", [], kit.MENTION),
            ("On orders over kr.", [], kit.MENTION),
            ("On orders over USD 75.", [evidence.term("minimum", "USD 75")],
             (evidence.GIFT, "On orders over USD 75.")),
            ("On orders over 75 kr.", [evidence.term("minimum", "75 kr")],
             (evidence.GIFT, "On orders over 75 kr.")),
            ("New members only.", [], (evidence.GIFT, "New members only.")),
        ):
            cases[limit] = evidence.sample(
                f"{claim} {limit}", limit, stated=claim, amounts=amounts
            ), want
        self.every_route(cases, routes=("assistant",))
