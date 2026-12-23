from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from src.creative_signal import board, ledger, metrics
from src.creative_signal.contracts import ROOT, read
from src.creative_signal.diversity import overlap
from src.creative_signal.portfolio import portfolio, render
from src.creative_signal.review import compare, review


class PortfolioTest(TestCase):
    def setUp(self):
        self.brand = read(ROOT / "config/brand.example.json")
        self.tax = read(ROOT / "config/taxonomy.json")
        self.batch = read(ROOT / "examples/board/batch.json")
        self.units = self.batch["units"]
        self.drafts = read(ROOT / "examples/driftloom.json")
        self.path = ROOT / "examples/board/delivery.csv"
        self.cfg = self.brand["policy"]
        self.control, self.hook = self.drafts["units"][:2]

    def snapshot(self):
        return portfolio(self.brand, self.tax, self.batch)

    def test_all_revisions_even_when_unmeasured_and_unannotated(self):
        self.units[0].update(vision=None, status="draft")
        self.units[1]["status"] = "archived"
        snap = self.snapshot()
        self.assertEqual(len(snap["names"]), 6)
        x = snap["names"]["field"]
        self.assertEqual(x["tags"], {})
        self.assertEqual(x["tag_status"], "untagged")
        self.assertEqual(x["opening"], {})
        self.assertEqual(snap["names"]["bike"]["eligible_peers"], 0)
        self.assertNotIn("sha256", json.dumps(snap))
        self.assertNotIn('"vectors":', json.dumps(snap))
        self.assertNotIn('"covers":', json.dumps(snap))

    def test_private_data_cannot_use_synthetic_evidence(self):
        self.units[0]["vision"]["source"] = "human"
        self.assertTrue(self.snapshot()["simulated"])
        self.brand["workspace_id"] = self.batch["workspace_id"] = "custom"
        with self.assertRaisesRegex(ValueError, "synthetic"):
            self.snapshot()

    def test_legacy_labels_are_not_reused_without_audit(self):
        import sqlite3

        with TemporaryDirectory() as tmp:
            db = Path(tmp) / "old.sqlite"
            ledger.ingest(db, self.brand, self.tax, self.batch)
            conn = sqlite3.connect(db)
            try:
                with conn:
                    conn.execute(
                        "UPDATE history SET payload=json_remove(payload,'$.audit_version') WHERE kind='observation'"
                    )
            finally:
                conn.close()
            ledger.ingest(db, self.brand, self.tax, self.batch)
            row = ledger.snapshot(db, "demo", "2026-05-02")["revisions"][0]
            self.assertIn("needs_evidence_reaudit", row["flags"])
            self.assertEqual(row["tags"], {})

    def test_declared_absence_is_browsable_but_never_counts_as_shared_style(self):
        record = self.snapshot()["names"]["field"]
        self.assertEqual(record["opening"]["brand_mark"], "absent")
        pair = record["comparisons"][0]["diagnosis"]
        self.assertNotIn("brand_mark", pair["lenses"]["treatment"]["same"])

    def test_scope_and_shared_parts(self):
        rows = self.snapshot()["names"]
        target = rows["detail"]["comparisons"][0]
        self.assertEqual(target["revision_id"], "pull")
        self.assertEqual(target["diagnosis"]["pattern"], "shared_part")
        self.assertFalse(target["diagnosis"]["same_opening_file"])
        for k, r in rows.items():
            self.assertEqual(r["eligible_peers"], 2)
            self.assertTrue(
                all(
                    rows[p["revision_id"]]["location"] == r["location"]
                    for p in r["comparisons"]
                )
            )
        self.batch["inventory"]["complete"] = False
        self.assertTrue(
            all(not r["eligible_peers"] for r in self.snapshot()["names"].values())
        )

    def test_related_concepts_keep_observations_separate_from_intent(self):
        field, bike = self.units[:2]
        self.assertNotEqual(field["intent"]["need"], "repair")
        field["intent"]["need"] = "repair"
        row = self.snapshot()["names"]["field"]
        self.assertEqual(row["intended_need"], "repair")
        self.assertEqual(row["tags"]["need"], "routine")
        self.assertEqual(row["tags"]["messaging_theme"], "daily_carry")
        self.assertEqual(row["opening"]["framing"], "wide")

    def test_no_opening_inference_on_partial_media(self):
        unit = self.units[0]
        unit["completeness"] = "partial"
        for t in unit["vision"]["axes"].values():
            t.update(value="unclear", confidence=None, evidence_ids=[])
        row = self.snapshot()["names"]["field"]
        self.assertFalse(row["opening"])
        self.assertTrue(row["audit"]["segments"][0]["eligible_tags"])
        self.assertEqual(row["tag_status"], "check_evidence")

    def test_unsupported_need_is_unavailable_in_all_views(self):
        field = self.units[0]
        evidence = field["vision"]["evidence"]
        ref = field["vision"]["axes"]["need"]["evidence_ids"][0]
        for item in evidence:
            if item["id"] == ref:
                item.update(source="platform_cta", part=None, box=None)
        field["vision"]["axes"]["need"]["evidence_ids"] = [ref]
        before = deepcopy(field)
        row = self.snapshot()["names"]["field"]
        self.assertEqual(row["audit"]["axis_issues"]["need"], "needs_content")
        self.assertNotIn("need", row["tags"])
        self.assertEqual(metrics._group(field, "need", 0.8), ("mapped", "unclear"))
        self.assertEqual(
            board.snapshot(self.brand, self.tax, self.batch, self.path, [])["names"][
                "field"
            ]["tags"]["need"],
            "unclear",
        )
        with TemporaryDirectory() as td:
            db = Path(td) / "hist.sqlite"
            ledger.ingest(db, self.brand, self.tax, self.batch)
            entry = next(
                r
                for r in ledger.snapshot(db, "demo", "2026-05-02")["revisions"]
                if r["revision_id"] == "field"
            )
            self.assertEqual(entry["tags"]["need"]["value"], "unclear")
        self.assertEqual(field, before)

    def test_intentional_changes_match_their_actual_control(self):
        self.assertEqual(
            compare(self.hook, self.control, self.cfg)["diagnosis"]["pattern"],
            "controlled_headline",
        )
        self.hook["experiment"] = "visual_test"
        self.hook["copy"] = deepcopy(self.control["copy"])
        self.assertNotEqual(
            compare(self.hook, self.control, self.cfg)["relationship"],
            "declared_visual_test",
        )
        self.hook["parts"][0]["sha256"] = "e" * 64
        self.assertNotEqual(
            compare(self.hook, self.control, self.cfg)["relationship"],
            "declared_visual_test",
        )
        self.hook["parts"][0]["dhash64"] = "aabbccdd1122eeff"
        self.hook["vectors"]["visual"] = None
        self.assertEqual(
            compare(self.hook, self.control, self.cfg)["relationship"],
            "declared_visual_test",
        )
        self.hook["copy"]["cta"] = "Different"
        self.assertNotEqual(
            compare(self.hook, self.control, self.cfg)["relationship"],
            "declared_visual_test",
        )

    def test_different_executions_and_a_shared_need(self):
        a, b = self.units[0], self.units[4]
        for k in ("need", "messaging_theme", "angle"):
            b["vision"]["axes"][k]["value"] = a["vision"]["axes"][k]["value"]
        result = compare(a, b, self.cfg)
        self.assertEqual(result["diagnosis"]["pattern"], "same_idea_signals")
        self.assertIn("framing", result["diagnosis"]["lenses"]["treatment"]["changed"])
        self.assertNotIn("offer_type", result["diagnosis"]["lenses"]["message"]["same"])
        self.assertIsNone(overlap({}, {}, ("proof_type",))["jaccard"])
        self.assertAlmostEqual(
            overlap({"a": "x", "b": "y"}, {"a": "x", "b": "z"}, ["a", "b", "c"])[
                "jaccard"
            ],
            1 / 3,
            places=4,
        )

    def test_flat_hash_and_wrong_recipe_do_not_create_matches(self):
        a, b = self.units[0], self.units[4]
        a["parts"][0]["dhash64"] = b["parts"][0]["dhash64"] = "0" * 16
        self.assertIsNone(compare(a, b, self.cfg)["min_dhash_distance"])
        a["vectors"]["message"] = b["vectors"]["message"] = {
            "space": "unexpected",
            "values": [1, 0],
        }
        self.assertIn("message", compare(a, b, self.cfg)["threshold_hits"])
        self.cfg["similarity_spaces"] = {
            "message": "locked",
            "visual": "other",
            "joint": "other",
        }
        r = compare(a, b, self.cfg)
        self.assertIsNone(r["scores"]["message"])
        self.assertNotIn("message", r["threshold_hits"])

    def test_private_art_is_not_embedded_and_text_stays_data(self):
        self.units[0]["checks"]["rights"] = "restricted"
        self.units[0]["copy"]["headline"] = "</script>escaped-marker"
        snap = self.snapshot()
        # The same bytes have a permitted use in another market. Bind previews per use.
        shared = render(
            self.brand, self.batch, snap, [ROOT / "examples/board/art/frame-0.webp"]
        )
        names = json.loads(shared.split('id="snapshot">')[1].split("</script>")[0])[
            "names"
        ]
        self.assertEqual(names["field"]["covers"], [None])
        self.assertTrue(names["studio"]["covers"][1])
        with self.assertRaises(ValueError):
            render(
                self.brand,
                self.batch,
                snap,
                [ROOT / "examples/board/art/frame-5.webp.nonexistent"],
            )
        self.units[5]["checks"]["rights"] = "unknown"
        reason = "- Picture 1: The rights of field and studio aren't documented"
        with self.assertRaisesRegex(ValueError, reason):
            render(
                self.brand, self.batch, snap, [ROOT / "examples/board/art/frame-0.webp"]
            )
        html = render(self.brand, self.batch, snap)
        self.assertNotIn("</script>escaped-marker", html)
        self.assertIn(r"\u003c/script\u003eescaped-marker", html)
        self.assertNotIn("innerHTML", html)

    def test_two_human_declared_views_can_share_assets_without_becoming_duplicates(
        self,
    ):
        a, b = self.units[0], self.units[5]
        r = compare(a, b, self.cfg)
        self.assertEqual(r["diagnosis"]["shared_parts"], [[1, 2]])
        self.assertFalse(r["diagnosis"]["same_opening_file"])
        self.assertNotEqual(r["diagnosis"]["pattern"], "same_export")

    def test_unsupported_brand_evidence_returns_to_review(self):
        segment = self.hook["vision"]["segments"][0]
        key = segment["tags"]["brand_mark"]["evidence_ids"][0]
        for e in self.hook["vision"]["evidence"]:
            if e["id"] == key:
                e["source"] = "ocr"
        feedback = review(self.brand, self.tax, self.drafts)["results"][0]
        self.assertEqual(feedback["grade"], "Refine")
        self.assertIn("vision_evidence", {f["code"] for f in feedback["issues"]})
