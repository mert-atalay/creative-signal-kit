"""Examples for rendering learning snapshots independently of live data or providers."""

import base64
from hashlib import sha256
import json
from unittest import TestCase

from src.creative_signal.contracts import ROOT, read
from src.creative_signal.learning_html import render_learning


def fixture():
    doc = read(ROOT / "examples/context/context.json")
    example = doc["suggestions"][1]
    decisions = []
    for index, state in enumerate(
        ("test", "supported", "contradicted", "inconclusive")
    ):
        decisions.append(
            dict(
                signal_id=f"idea-sample-{index}",
                market="northport",
                decision=state,
                recorded_on="2026-05-02",
                evidence_through="2026-05-01",
                reference=None if state == "test" else "fictional-test",
                question="Could a more precise opening help?",
                kind="compare_treatments",
                evidence=example["evidence"],
                metric=doc["primary_metric"],
                lesson=None if state == "test" else "Reviewed example conclusion.",
                revisions=["field", "detail"],
            )
        )
    decisions[1]["direction"] = "lead_with_demonstration"
    decisions[2]["direction"] = "avoid_question"
    at = "2026-05-02T09:00:00Z"
    receipt = dict(
        at=at,
        status="imported",
        source="file-example",
        added=dict(revisions=2, delivery=10),
        duplicate_rows=0,
        data_through="2026-05-02",
    )
    sample = dict(
        id="draft-a",
        at=at,
        operation="create-ad",
        source="field",
        revision="draft-b",
        market="northport",
        objective="consideration",
        metric="outbound_ctr_pct",
        need="routine",
        status="available",
        evidence_ids=example["evidence"],
        as_of="2026-05-01",
        context_id=doc["context_id"],
        summary=["Check the earlier test."],
        shared=False,
    )
    doc.update(
        brand="Driftloom",
        imports=[
            receipt,
            dict(receipt, status="rejected", reason="unmatched_revision", added={}),
        ],
        decisions=decisions,
        decision_log=[dict(decisions[0], recorded_on="2026-05-01"), *decisions],
        uses=[sample],
    )
    return doc


class LearningTemplateTests(TestCase):
    def test_inert_data_and_content_policy(self):
        data = fixture()
        data["decisions"][1]["lesson"] = "</script><script>outside()</script>@script@"
        page = render_learning(data)
        self.assertNotIn("outside()</script>", page)
        value = page.split('id="snapshot">', 1)[1].split("</script>", 1)[0]
        self.assertEqual(json.loads(value), data)
        for element in ("script", "style"):
            raw = page.split(f"<{element}>", 1)[1].split(f"</{element}>", 1)[0]
            digest = base64.b64encode(sha256(raw.encode()).digest()).decode()
            self.assertIn(f"{element}-src 'sha256-{digest}'", page)
        for fragment in (
            "unsafe-inline",
            "innerHTML",
            "localStorage",
            "sessionStorage",
            "fetch(",
            "XMLHttpRequest",
            "eval(",
        ):
            self.assertNotIn(fragment, page)

    def test_unusable_numeric_data(self):
        with self.assertRaises(ValueError):
            render_learning({"count": float("inf")})

    def test_context_only_and_empty_dashboard(self):
        doc = read(ROOT / "examples/context/context.json")
        self.assertIn('id="market"', render_learning(doc))
        doc.update(suggestions=[], evidence={}, revisions=[], decisions=[])
        self.assertIn('id="record"', render_learning(doc))
