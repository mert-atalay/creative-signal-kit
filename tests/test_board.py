import base64
import csv
import hashlib
import json
import sys
from pathlib import Path
from subprocess import run
from tempfile import TemporaryDirectory
from unittest import TestCase
from src.creative_signal.board import board, snapshot
from src.creative_signal.contracts import ROOT, read
from src.creative_signal.metrics import analyze
from src.creative_signal.benchmark_html import show
from src.creative_signal.benchmark import benchmark
from src.creative_signal.onboard import onboard
from src.creative_signal.benchmark import validate_criteria


class BoardTests(TestCase):
    def setUp(self):
        self.root = ROOT / "examples/board"
        self.batch = read(self.root / "batch.json")
        self.delivery = self.root / "delivery.csv"
        self.brand = read(ROOT / "config/brand.example.json")
        self.tax = read(ROOT / "config/taxonomy.json")
        self.tmp = Path(self.enterContext(TemporaryDirectory()))

    def snap(self, files=()):
        return snapshot(self.brand, self.tax, self.batch, self.delivery, files)

    def test_eligible_art_and_totals(self):
        s = self.snap(sorted((self.root / "art").glob("*.webp")))
        self.assertEqual(len(s["names"]), 6)
        self.assertTrue(s["synthetic"])
        self.assertEqual(len(s["names"]["pull"]["covers"]), 2)
        raw = s["scopes"][0]["series"]
        self.assertEqual(len(raw), 6)
        self.assertTrue(all(len(v) == 28 for v in raw.values()))
        records = [r for v in raw.values() for r in v]
        actual = analyze(self.batch, self.delivery, "revision_id")["scopes"][0][
            "totals"
        ]
        for n, k in enumerate(
            [
                "spend",
                "impressions",
                "outbound_clicks",
                "inquiries",
                "qualified_inquiries",
            ],
            1,
        ):
            self.assertAlmostEqual(
                sum(float(r[n]) for r in records), float(actual[k]), places=5
            )

    def test_board_command_opens_on_the_chosen_metric(self):
        page = self.tmp / "board.html"
        command = [sys.executable, "kit.py", "board", "--output", str(page)]
        run(
            [*command, "--metric", "cost_per_qualified_inquiry"],
            cwd=ROOT,
            check=True,
            capture_output=True,
        )
        text = page.read_text(encoding="utf8")
        data = json.loads(text.split('id="snapshot">')[1].split("</script>")[0])
        self.assertEqual(data["preferences"]["sort"], "cpq")
        wrong = run([*command, "--metric", "likes"], cwd=ROOT, capture_output=True)
        self.assertNotEqual(wrong.returncode, 0)

    def test_drafts_bad_links_and_partial_assets(self):
        self.batch["units"][0]["status"] = "draft"
        self.batch["units"][1].update(completeness="dynamic_pool", vision=None)
        s = self.snap()
        self.assertNotIn("field", s["names"])
        self.assertNotIn("bike", s["names"])
        self.assertEqual(len(s["scopes"][0]["series"][""]), 28)

    def test_unverified_art_and_unmatched_files(self):
        self.batch["units"][2]["checks"]["rights"] = "unknown"
        with self.assertRaises(ValueError):
            self.snap([self.root / "art/frame-2.webp"])
        with self.assertRaises(ValueError):
            self.snap([self.root / "batch.json"])

    def test_unmeasured_drafts_reserve_ids_without_entering_the_board(self):
        private = dict(
            self.batch["units"][0],
            status="draft",
            revision_id="field-v2",
            parent_revision_id="field",
            last_delivery=None,
            vision=None,
        )
        self.batch["units"].append(private)
        html = board(self.brand, self.tax, self.batch, self.delivery)
        payload = html.split('<script type="application/json" id="snapshot">', 1)[1]
        data = json.loads(payload.split("</script>", 1)[0])
        self.assertEqual(data["design"]["draft_ids"]["field"], "field-v3")
        self.assertEqual(set(data["design"]["draft_ids"]), set(data["names"]))
        self.assertNotIn("field-v2", html)

    def test_no_private_storage_fields(self):
        p = self.batch["units"][0]
        p["copy"]["headline"] = "</script><img src=x onerror=prompt()>"
        html = board(self.brand, self.tax, self.batch, self.delivery)
        self.assertNotIn(p["copy"]["headline"], html)
        self.assertNotIn(p["parts"][0]["sha256"], html)
        self.assertNotIn("use-field", html)
        self.assertNotIn("innerHTML", html)
        for tag in ["script", "style"]:
            raw = html.split("<" + tag + ">", 1)[1].split("</" + tag + ">", 1)[0]
            self.assertIn(
                base64.b64encode(hashlib.sha256(raw.encode()).digest()).decode(), html
            )

    def test_missing_counts_and_scope_isolation(self):
        with self.delivery.open() as f:
            rows = list(csv.DictReader(f))
        rows[0].update(qualified_inquiries="", currency="CAD")
        self.delivery = self.tmp / "rows.csv"
        with self.delivery.open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=rows[0].keys())
            w.writeheader()
            w.writerows(rows)
        s = self.snap()
        self.assertEqual(len(s["scopes"]), 2)
        self.assertIsNone(
            next(i for i in s["scopes"] if i["currency"] == "CAD")["series"]["field"][
                0
            ][5]
        )

    def test_incompatible_workspace_rejected(self):
        self.batch["workspace_id"] = "another"
        with self.assertRaises(ValueError):
            self.snap()

    def test_weak_label(self):
        self.batch["units"][0]["vision"]["axes"]["angle"]["confidence"] = 0.2
        self.assertEqual(self.snap()["names"]["field"]["tags"]["angle"], "unclear")

    def test_setup_criteria_match_both_modes(self):
        for mode in ("full", "compact"):
            home = self.tmp / mode
            onboard(home, {**read(ROOT / "examples/onboarding.json"), "tag_mode": mode})
            validate_criteria(
                read(home / "criteria.json"),
                read(home / "brand.json"),
                read(home / "taxonomy.json"),
            )

    def test_benchmark_html(self):
        import runpy
        from unittest.mock import patch
        import sys

        out = self.tmp / "samples"
        script = ROOT / "examples/benchmark/build.py"
        with patch.object(sys, "argv", [str(script), str(out)]):
            runpy.run_path(str(script), run_name="__main__")
        result = benchmark(out / "manifest.json")
        result["criteria"]["fields"]["frames.visible_cta"]["goal"] = (
            "<script>bad()</script>"
        )
        page = show(result)
        self.assertIn("Synthetic trial", page)
        self.assertIn("Pending", page)
        self.assertNotIn("<script>", page)
        self.assertIn("66.7%", page)
