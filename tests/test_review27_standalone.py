"""A separate limit must come from the cited and relevant line."""

import test_followup_offers as evidence
import test_repair_offers as kit


class SeparateLimits(kit.Shop):
    def setUp(self):
        super().setUp()
        self.enterContext(kit.patch.object(kit.codes, "fill", lambda *_: None))

    def test_matching_limit_in_an_excluded_headline(self):
        claim = "Free apron today."
        other = "Free pencil. Orders over USD 85."
        limit = "Orders over USD 85."
        cases = {}
        for ref, want in (("body", (evidence.GIFT, limit)), ("title", kit.MENTION)):
            tag = kit.gift(
                claim, limit, cite=("title", "body"), not_terms=[other, "Learn more"],
                amounts=[evidence.term("minimum", "USD 85", ref)],
            )
            cases[ref] = kit.ad(tag, headline=other, text=f"{claim} {limit}"), want
        self.every_route(cases, routes=("assistant",))

    def test_matching_limit_in_an_excluded_video_scene(self):
        claim = "Free mug today."
        limit = "Orders over $85."
        other = "Pitcher: Orders over $85."
        notes = [
            kit.ocr("first", claim, span=(0, 2000)),
            kit.ocr("near", limit, span=(1000, 2500)),
            kit.ocr("late", other, span=(7500, 9500)),
        ]
        cases = {}
        for ref, want in (("near", (evidence.GIFT, limit)), ("late", kit.MENTION)):
            tag = kit.gift(
                claim, limit, kind="image", cite=("first", "near", "late"),
                not_terms=[other, "Learn more"],
                amounts=[evidence.term("minimum", "$85", ref)],
            )
            cases[ref] = kit.ad(tag, *notes, film=True), want
        self.every_route(cases, routes=("assistant",))
