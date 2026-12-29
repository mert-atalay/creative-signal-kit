"""Even an identical minimum on another offer needs the right citation."""

import test_followup_offers as evidence
import test_repair_offers as kit


class ExcludedSources(kit.Shop):
    def test_matching_condition_on_an_excluded_line(self):
        self.enterContext(kit.patch.object(kit.codes, "fill", lambda *_: None))
        claim = "Free apron on orders over USD 85."
        other = "Free pencil on orders over USD 85."
        limit = "on orders over USD 85"
        cases = {}
        for source, want in (("body", (evidence.GIFT, limit)), ("title", kit.MENTION)):
            tag = kit.gift(
                claim, limit, cite=("title", "body"), not_terms=[other, "Learn more"],
                amounts=[evidence.term("minimum", "USD 85", source)],
            )
            cases[source] = kit.ad(tag, headline=other, text=claim), want
        self.every_route(cases, routes=("assistant",))
