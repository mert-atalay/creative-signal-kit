from unittest import TestCase
from src.creative_signal.contracts import ROOT, read
from src.creative_signal.provider import annotate_unit


class LocalFixture:
    def __init__(self, unit):
        self.calls = 0
        self.response = {k: unit["vision"][k] for k in ["axes", "evidence", "segments"]}

    def observe(self, *, instructions, schema, media, text):
        self.calls += 1
        assert "evidence" in instructions and set(schema["required"]) == set(
            ["axes", "evidence", "segments"]
        )
        assert "intent" not in text and "host" not in text and "location_id" not in text
        assert media == (b"fictional-pull",)
        return self.response


class AdapterTests(TestCase):
    def setUp(self):
        unit = read(ROOT / "examples/driftloom.json")["units"][0]
        self.observer = LocalFixture(unit)
        self.args = dict(
            observer=self.observer,
            unit=unit,
            brand=read(ROOT / "config/brand.example.json"),
            taxonomy=read(ROOT / "config/taxonomy.json"),
            media=(b"fictional-pull",),
            model_ref="fictional",
            prompt_version="demo-v1",
            observed_at="2026-04-03T10:00:00Z",
            locale="en",
            synthetic=True,
        )

    def test_local_response(self):
        self.assertEqual(
            annotate_unit(processing_authorized=True, **self.args),
            self.args["unit"]["vision"],
        )

    def test_requires_authorization(self):
        with self.assertRaises(ValueError):
            annotate_unit(**self.args)
        self.assertEqual(self.observer.calls, 0)

    def test_only_approved_bytes(self):
        self.args["media"] = (b"other",)
        with self.assertRaises(ValueError):
            annotate_unit(processing_authorized=True, **self.args)
        self.assertEqual(self.observer.calls, 0)

    def test_provider_cannot_set_scope(self):
        self.observer.response["checks"] = {"rights": "documented"}
        with self.assertRaises(ValueError):
            annotate_unit(processing_authorized=True, **self.args)
