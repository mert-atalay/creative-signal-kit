"""The same amount in a line the reader excluded cannot prove an offer."""

import test_followup_offers as evidence
import test_repair_offers as kit


def text_offer(reference):
    title = "Starter class costs $20."
    body = "Save $20 today."
    tag = kit.gift(
        body, cite=["title", "body"], not_terms=[title, "Learn more"],
        value=evidence.SAVE, amounts=[evidence.term("saving", "$20", reference)]
    )
    return kit.ad(tag, headline=title, text=body)


def video_offer(reference):
    claim, limit = "Free mug today.", "Orders over $85."
    notes = [
        kit.ocr("first", claim, span=(0, 2000)),
        kit.ocr("near", limit, span=(1000, 2500)),
        kit.ocr("late", "Pitcher $85.", span=(7500, 9500)),
    ]
    tag = kit.gift(
        claim, limit, kind="image", cite=("first", "near", "late"),
        not_terms=["Pitcher $85.", "Learn more"],
        amounts=[evidence.term("minimum", "$85", reference)],
    )
    return kit.ad(tag, *notes, film=True)


class Sources(kit.Shop):
    def setUp(self):
        super().setUp()
        self.enterContext(kit.patch.object(kit.codes, "fill", lambda *_: None))

    def test_same_quantity_in_unrelated_source(self):
        cases = {
            "body": (text_offer("body"), (evidence.SAVE, None)),
            "other price": (text_offer("title"), kit.MENTION),
            "matching time": (video_offer("near"), (evidence.GIFT, "Orders over $85.")),
            "another scene": (video_offer("late"), kit.MENTION),
        }
        self.every_route(cases, routes=("assistant",))
