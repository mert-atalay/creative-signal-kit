"""Inspect the encoded request locally. No network or provider credentials."""

import json
from copy import deepcopy
from unittest import TestCase

from jsonschema import Draft202012Validator

from src.creative_signal import gemini, offer_reread
from src.creative_signal.contracts import arr, obj


class RereadWire(TestCase):
    def encoded(self, schema):
        original = deepcopy(schema)
        payload = json.loads(gemini._encode("Read this fictional ad.", [], schema))
        self.assertEqual(schema, original)
        return payload["generationConfig"]["responseJsonSchema"]

    def test_minimum_is_a_required_reread_field(self):
        local = offer_reread.schema()
        wire = self.encoded(local)
        self.assertEqual(wire["required"], local["required"])
        self.assertEqual(set(wire["properties"]), set(wire["required"]))
        self.assertEqual(wire["properties"]["minimum"], local["properties"]["minimum"])
        self.assertEqual(wire["properties"]["confidence"], {"type": "number"})
        self.assertEqual(local["properties"]["confidence"]["minimum"], 0)

    def test_nested_property_names_survive_their_own_constraints(self):
        row = obj(
            pattern=dict(type="string", pattern="^[A-Z]+$", minLength=1, maxLength=4),
            maximum=dict(type="integer", minimum=1, maximum=9),
        )
        local = obj(rows=arr(row, 1, 3, True))
        wire = self.encoded(local)
        expected = obj(pattern=dict(type="string"), maximum=dict(type="integer"))
        self.assertEqual(wire["properties"]["rows"], dict(type="array", items=expected))
        for item in (dict(pattern="lower", maximum=2), dict(pattern="OK", maximum=10)):
            with self.subTest(item=item):
                data = dict(rows=[item])
                self.assertTrue(Draft202012Validator(wire).is_valid(data))
                self.assertFalse(Draft202012Validator(local).is_valid(data))
