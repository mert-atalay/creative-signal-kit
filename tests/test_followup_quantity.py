"""A cited amount has to stand together, with its original symbols and both ends."""

import test_followup_offers as amounts
import test_repair_offers as kit


def saving(source, quote, role="saving"):
    return amounts.sample(
        source, value=amounts.SAVE, amounts=[amounts.term(role, quote)]
    )


class Quantities(kit.Shop):

    def setUp(self):
        super().setUp()
        self.enterContext(kit.patch.object(kit.codes, "fill", lambda *_: None))

    def test_B1_prose_and_dangling_symbols_cannot_make_one_saving(self):
        cases = {}
        for source, quote in (
            ("Save $50–$ on pottery kits.", "$50–$"),
            ("Until May 5th $ off pottery kits.", "5th $"),
            ("Save $50 on purchases over $", "$50 on purchases over $"),
            ("Buy 2 sets and get $ off.", "2 sets and get $"),
        ):
            cases[source] = saving(source, quote), kit.MENTION
        self.every_route(cases, routes=("assistant", "gemini"))

    def test_B3_keep_the_whole_qualified_unit(self):
        cases = {
            "currency": (saving("Save US$20 on pottery kits.", "$20"), kit.MENTION),
            "plus": (saving("Save 20%+ on pottery kits.", "20%"), kit.MENTION),
            "decimal": (saving("Save $50–$75.90 on kits.", "$50–$75", "range"), kit.MENTION),
            "different unit": (saving("Save USD 20 on kits.", "CAD 20"), kit.MENTION),
        }
        self.every_route(cases, routes=("assistant",))

    def test_B1_full_citations_survive(self):
        offered = amounts.SAVE, None
        date = amounts.sample(
            "Until May 5th $9 off pottery kits.", value=amounts.SAVE,
            amounts=[amounts.term("context", "May 5th"), amounts.term("saving", "$9")],
        )
        cases = {
            "date": (date, offered),
            "currency": (saving("Save US$20 on pottery kits.", "US$20"), offered),
            "range": (saving("Save $50–$75.90 on kits.", "$50–$75.90", "range"), offered),
            "percent": (saving("Save 20+% on pottery kits.", "20+%"), offered),
        }
        self.every_route(cases, routes=("assistant", "gemini"))
