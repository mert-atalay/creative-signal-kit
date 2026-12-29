"""Keep decoding limits in local checks, outside the Gemini generation grammar."""

import json
from copy import deepcopy
from unittest import TestCase

from test_gemini import image, wire_reply
from src.creative_signal import gemini, provider
from src.creative_signal.contracts import ROOT, read, schemas
from src.creative_signal.review import validate


def keywords(node):
    if isinstance(node, dict):
        yield from node
        for child in node.values():
            yield from keywords(child)
    elif isinstance(node, list):
        for child in node:
            yield from keywords(child)


class TransportBudget(TestCase):
    def build(self, profile="taxonomy"):
        tax = read(ROOT / f"config/{profile}.json")
        schema = schemas(read(ROOT / "config/brand.example.json"), tax)["vision"]
        part = dict(part=1, media="image", width=8, height=6)
        body, wire = gemini._request(
            provider.instructions(tax), schema, (image(),), {"parts": [part]}
        )
        sent = json.loads(body)["generationConfig"]["responseJsonSchema"]
        return sent, wire, schema

    def test_only_the_sent_grammar_drops_nested_size_and_pattern_constraints(self):
        heavy = {"maxItems", "minItems", "maxLength", "minLength", "pattern", "uniqueItems"}
        for profile in ("taxonomy", "focus", "strategy"):
            with self.subTest(profile=profile):
                sent, wire, _ = self.build(profile)
                self.assertEqual(set(sent["properties"]), set(wire["properties"]))
                self.assertIn("amounts", set(keywords(sent)))
                self.assertIn("inspection", sent["properties"])
                self.assertEqual(heavy.intersection(keywords(sent)), set())

    def test_both_local_schemas_still_reject_bad_amounts(self):
        _, wire, schema = self.build()
        unit = read(ROOT / "examples/driftloom.json")["units"][0]
        local = unit["vision"]
        reply = wire_reply(deepcopy(unit))
        term = dict(role="saving", evidence_id="body", quote="20%")
        context = dict(
            offers_now="yes", condition=None, full_sentence="Save 20%.",
            source_kind="text", amounts=[term],
        )
        reply.update(offer_context=context, inspection=[])
        local["axes"]["offer_type"].update(deepcopy(context))
        validate(reply, wire)
        validate(local, schema)
        for invalid in ([term] * 65, [term | {"quote": "x" * 221}],
                        [term | {"quote": ""}], [term | {"evidence_id": "bad id"}]):
            with self.subTest(length=len(invalid), item=invalid[0]):
                reply["offer_context"]["amounts"] = invalid
                local["axes"]["offer_type"]["amounts"] = invalid
                with self.assertRaises(ValueError):
                    validate(reply, wire)
                with self.assertRaises(ValueError):
                    validate(local, schema)
