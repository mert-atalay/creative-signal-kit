"""Only pre-filtered, displayable local guidance can enter an offline editor."""

import json
from copy import deepcopy
from unittest import TestCase

from src.creative_signal import board, dashboard, portfolio
from src.creative_signal.contracts import ROOT, read
from src.creative_signal.review import review


def embedded(html):
    body = html.split('<script type="application/json" id="snapshot">', 1)[1]
    return json.loads(body.split("</script>", 1)[0])["design"]


class EditorAdviceTests(TestCase):
    def setUp(self):
        self.brand = read(ROOT / "config/brand.example.json")
        self.tax = read(ROOT / "config/taxonomy.json")
        self.batch = read(ROOT / "examples/board/batch.json")
        self.csv = ROOT / "examples/board/delivery.csv"
        self.hint = dict(
            status="ready",
            summary=["Check the previous opening against the approved benefit."],
            as_of="2026-05-02",
        )
        self.private = dict(self.hint, summary=["do-not-share"])

    def test_board_omits_unmeasured_and_draft_guidance(self):
        self.batch["units"][1]["status"] = "draft"
        hints = {
            "field": {**self.hint, "unrelated": "do-not-share"},
            "bike": self.private,
            "missing": self.private,
        }
        args = (self.brand, self.tax, self.batch, self.csv)
        page = board.board(*args, advice=hints, editor=True)
        self.assertEqual(embedded(page)["advice"], {"field": self.hint})
        self.assertNotIn("do-not-share", page)
        self.assertNotIn("advice", embedded(board.board(*args, editor=True)))

    def test_review_never_includes_nonlocal_hints_even_with_verified_overlap(self):
        batch = read(ROOT / "examples/driftloom.json")
        batch["overlaps"] = [
            dict(
                locations=["lakeside", "northport"],
                valid_from="2026-04-01",
                valid_to="2026-04-10",
                evidence_ref="scope-confirmed",
            )
        ]
        hints = {"remote": self.private, "sequence": self.hint}
        page = dashboard.render(
            self.brand,
            batch,
            review(self.brand, self.tax, batch),
            advice=hints,
            editor=True,
        )
        self.assertIn('"remote"', page)
        self.assertNotIn("do-not-share", page)
        self.assertEqual(embedded(page)["advice"], {"sequence": self.hint})

    def test_no_mutation_or_injected_markup_in_portfolio(self):
        snapshot = portfolio.portfolio(self.brand, self.tax, self.batch)
        original = deepcopy(snapshot)
        hint = dict(self.hint, status="review", summary=["</script><img>review</img>"])
        page = portfolio.render(
            self.brand,
            self.batch,
            snapshot,
            advice={"field": hint, "unknown": self.private},
            editor=True,
        )
        self.assertNotIn("</script><img>", page)
        self.assertNotIn("do-not-share", page)
        self.assertEqual(embedded(page)["advice"], {"field": hint})
        self.assertEqual(snapshot, original)

    def test_refuse_unrecognized_status_or_empty_hint(self):
        for fields in (
            dict(status="approved"),
            dict(as_of="invalid"),
            dict(summary=[]),
        ):
            hint = {**self.hint, **fields}
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                board.board(
                    self.brand,
                    self.tax,
                    self.batch,
                    self.csv,
                    advice={"field": hint},
                    editor=True,
                )
