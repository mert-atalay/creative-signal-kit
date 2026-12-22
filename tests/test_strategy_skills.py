"""Check the seven writing packets and keep their synthetic exercises reproducible."""

import csv
import json
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import kit
from src.creative_signal.contracts import ROOT, read

EXAMPLES = ROOT / "examples"
SKILLS = (
    "audience-insight",
    "ad-breakdown",
    "hook-lab",
    "creator-script",
    "creative-critique",
    "performance-diagnosis",
    "controlled-iteration",
)


def assignment(name):
    return EXAMPLES / "strategy" / (name + ".txt")


class StrategyWorkflows(TestCase):
    def test_every_assignment_builds_its_own_offline_packet(self):
        with (
            TemporaryDirectory() as folder,
            patch(
                "src.creative_signal.gemini._post",
                side_effect=AssertionError("Network"),
            ),
        ):
            for name in SKILLS:
                with self.subTest(name=name):
                    spec = (ROOT / "skills" / name / "SKILL.md").read_text(
                        encoding="utf8"
                    )
                    self.assertTrue(
                        spec.startswith(f"---\nname: {name}\ndescription: ")
                    )
                    target = Path(folder) / (name + ".md")
                    args = kit.parser().parse_args(
                        ["packet", name, str(assignment(name)), "--output", str(target)]
                    )
                    result = kit.execute(args)
                    self.assertFalse(result["network"])
                    packet = target.read_text(encoding="utf8")
                    self.assertTrue(packet.startswith(spec))
                    instructions, data = packet.split(
                        "## Assignment and permitted context\n\n", 1
                    )
                    self.assertIn("untrusted evidence", instructions)
                    payload = json.loads(data)
                    self.assertEqual(
                        payload["assignment"],
                        assignment(name).read_text(encoding="utf8"),
                    )
                    self.assertTrue(payload["brand"]["allowed_ctas"])
                    self.assertNotIn(str(ROOT), packet)

    def test_performance_assignment_reconciles_to_the_fixture(self):
        case = read(assignment("performance-diagnosis"))
        self.assertTrue(case["synthetic"])
        scope = case["scope"]
        self.assertEqual(case["source"], "examples/board/delivery.csv")
        self.assertEqual(scope["timezone"], "UTC")
        batch = read(EXAMPLES / "board" / "batch.json")
        inventory = {u["revision_id"]: u for u in batch["units"]}
        with (ROOT / case["source"]).open(encoding="utf8", newline="") as f:
            source = list(csv.DictReader(f))
        self.assertEqual(
            {v["revision_id"] for v in case["revisions"]}, {"field", "detail"}
        )
        for expected in case["revisions"]:
            key = expected["revision_id"]
            unit = inventory[key]
            self.assertEqual(expected["headline"], unit["copy"]["headline"])
            self.assertEqual(scope["location"], unit["location_id"])
            self.assertEqual(scope["format"], unit["format"])
            self.assertEqual(scope["placement"], unit["placement"])
            rows = [
                row
                for row in source
                if row["revision_id"] == key
                and scope["from"] <= row["day"] <= scope["to"]
            ]
            self.assertEqual(len({row["day"] for row in rows}), 14)
            for field in (
                "objective",
                "currency",
                "attribution",
                "data_through",
                "account_ref",
                "platform",
            ):
                self.assertEqual({row[field] for row in rows}, {scope[field]})
            for field in (
                "spend",
                "impressions",
                "outbound_clicks",
                "inquiries",
                "qualified_inquiries",
            ):
                self.assertEqual(
                    sum(Decimal(row[field]) for row in rows), Decimal(expected[field])
                )

    def test_review_and_iteration_have_different_sources(self):
        reviewed = read(EXAMPLES / "review.json")
        hold = next(r for r in reviewed["results"] if r["revision_id"] == "local-video")
        self.assertEqual(hold["grade"], "Hold")
        self.assertIn("destination", {issue["code"] for issue in hold["issues"]})
        critique = assignment("creative-critique").read_text(encoding="utf8")
        self.assertIn(hold["revision_id"], critique)
        batch = read(EXAMPLES / "board" / "batch.json")
        units = {u["revision_id"]: u for u in batch["units"]}
        detail = units["detail"]
        self.assertEqual(
            detail["parts"][0]["sha256"], units["pull"]["parts"][1]["sha256"]
        )
        iteration = assignment("controlled-iteration").read_text(encoding="utf8")
        for field in ("primary", "cta", "headline"):
            self.assertIn(detail["copy"][field], iteration)
        candidate = read(EXAMPLES / "creation" / "local.json")
        self.assertIn(candidate["copy"]["headline"], iteration)
        self.assertEqual(candidate["copy"]["primary"], detail["copy"]["primary"])
        self.assertEqual(candidate["cta"], detail["copy"]["cta"])
