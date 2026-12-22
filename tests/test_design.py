from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from PIL import Image
from src.creative_signal.contracts import ROOT, read
from src.creative_signal.design import (
    apply_design,
    design_schema,
    handoff,
    validate_design,
)


class DesignTests(TestCase):
    def setUp(self):
        self.directory = Path(self.enterContext(TemporaryDirectory()))
        self.sample = handoff(ROOT / "examples/design.json")
        self.br = read(ROOT / "config/brand.example.json")
        self.tax = read(ROOT / "config/taxonomy.json")
        self.source = read(ROOT / "examples/board/batch.json")

    def test_public_schema_and_data(self):
        self.assertEqual(design_schema(), read(ROOT / "schemas/design.schema.json"))
        for attr, value in [
            ("images", ["https://example.org/ad.jpg"]),
            ("layout", "oops"),
            ("headline", "  "),
            ("width", 99999),
            ("host", "javascript:alert"),
            ("revision", "pull"),
            ("primary", ""),
        ]:
            with self.assertRaises(ValueError):
                validate_design(
                    {
                        **self.sample,
                        "drafts": [dict(self.sample["drafts"][0], **{attr: value})],
                    }
                )

    def test_requires_exports(self):
        with self.assertRaises(ValueError):
            apply_design(self.br, self.tax, self.source, self.sample, self.directory)

    def test_no_transfer_of_evidence_or_permissions(self):
        for n in ("pull-v2-1", "pull-v2-2", "bike-v2-1"):
            Image.new("RGB", (1080, 1350), "green").save(self.directory / (n + ".png"))
        updated = apply_design(
            self.br, self.tax, self.source, self.sample, self.directory
        )
        self.assertEqual(updated["units"][:-2], self.source["units"])
        child = updated["units"][-2]
        self.assertEqual(child["parent_revision_id"], "pull")
        self.assertEqual(child["status"], "draft")
        self.assertIsNone(child["vision"])
        self.assertFalse(any(child["vectors"].values()))
        self.assertEqual(child["checks"]["rights"], "unknown")
        self.assertIsNone(child["last_delivery"])
        with self.assertRaises(ValueError):
            apply_design(self.br, self.tax, updated, self.sample, self.directory)

    def test_duplicate_sources(self):
        self.sample["drafts"][0]["revision"] = self.sample["drafts"][1]["revision"]
        with self.assertRaises(ValueError):
            validate_design(self.sample)
