"""Campaign-aware ingestion, recommendations and transfers. Synthetic data only."""

import csv
import json
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import kit
from examples.learning.build import DAY, METRIC, inputs
from src.creative_signal import board, context, learning, metrics, retrieval
from src.creative_signal.contracts import ROOT


class CampaignGroups(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.home = self.root / "brand"
        self.files, self.brand, self.tax, self.batch = inputs(self.home)
        self.source = self.files.inbox / "april.csv"
        self.db = self.files.db
        self.enterContext(
            patch("src.creative_signal.learning.now", return_value=DAY + "T12:00:00Z")
        )
        with self.source.open() as f:
            rows = [
                r
                for r in csv.DictReader(f)
                if r["revision_id"] in {"detail", "opening-question"}
            ]
        self.rows = []
        for campaign, stats in [
            ("spring", {"detail": (100, 9), "opening-question": (1000, 80)}),
            ("summer", {"detail": (1000, 20), "opening-question": (100, 1)}),
        ]:
            for r in rows:
                impressions, clicks = stats[r["revision_id"]]
                self.rows.append(
                    dict(
                        r,
                        campaign_id=campaign,
                        adset_id="local",
                        comparison_group="new",
                        usage_id=r["usage_id"] + "-" + campaign,
                        impressions=str(impressions),
                        outbound_clicks=str(clicks),
                        inquiries="",
                        qualified_inquiries="",
                    )
                )
        self.write(self.rows)

    def write(self, rows, name=None):
        f = self.files.inbox / name if name else self.source
        with f.open("w", newline="") as fp:
            w = csv.DictWriter(fp, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
        return f

    def cli(self, *args):
        return kit.execute(
            kit.parser().parse_args(["--workspace", str(self.home), *map(str, args)])
        )

    def snap(self, day=DAY):
        return context.build(self.db, self.brand, self.tax, day, "northport")

    def test_reversed_pooled_order_is_never_taught(self):
        result = self.cli("learn", "sync")
        self.assertEqual(result["open_tests"], 2)
        s = self.snap()
        self.assertEqual(
            {x["comparison"]["reference"] for x in s["suggestions"]}, {"detail"}
        )
        self.assertEqual(
            {x["comparison"]["reference_value"] for x in s["suggestions"]}, {9, 2}
        )
        self.assertEqual(
            {x["comparison"]["peer_value"] for x in s["suggestions"]}, {8, 1}
        )
        self.assertTrue(all("reverses" in x["mix_warning"] for x in s["suggestions"]))
        self.assertIn("reverses", context.documents(s)["briefing.md"])
        self.assertNotIn("use-opening-question-spring", json.dumps(s))
        opts = (self.db, self.brand, self.tax)
        kw = dict(
            as_of=DAY,
            metric=METRIC,
            need="repair",
            location="northport",
            objective="consideration",
        )
        self.assertEqual(retrieval.retrieve(*opts, **kw)["status"], "abstain")
        self.assertEqual(
            retrieval.retrieve(*opts, **kw, campaign_id="absent")["status"], "abstain"
        )
        with self.assertRaises(ValueError):
            retrieval.retrieve(*opts, **kw, adset_id="local")
        m = retrieval.retrieve(*opts, **kw, campaign_id="spring")
        self.assertEqual(m["status"], "ready")
        self.assertEqual(len(m["items"]), 1)
        self.assertEqual(m["items"][0]["reference_revision"], "detail")
        self.assertIn("in use", str(m["guidance"]))
        self.assertNotIn("spring", str(m["guidance"]))
        self.assertNotIn("summer", str(m["guidance"]))
        board_data = board.snapshot(self.brand, self.tax, self.batch, self.source, [])
        self.assertEqual(len(board_data["scopes"]), 3)
        self.assertTrue(board_data["scopes"][-1]["overall"])
        self.assertEqual(len(board_data["scopes"][-1]["members"]), 2)
        groups = metrics.analyze(self.batch, self.source, "revision_id")["scopes"]
        self.assertEqual(len(groups), 2)
        self.assertEqual(sum(s["totals"]["rows"] for s in groups), len(self.rows))
        args = [
            "create-ad",
            self.files.inventory,
            ROOT / "examples/creation/gemini.json",
            "--source",
            "detail",
            "--copy-model",
            "test-copy",
            "--image-model",
            "test-image",
            "--output",
            self.root / "new.json",
        ]
        self.assertEqual(self.cli(*args)["memory"]["status"], "abstain")
        preview = self.cli(
            *args,
            "--campaign-id",
            "spring",
            "--adset-id",
            "local",
            "--comparison-group",
            "new",
        )
        self.assertEqual(preview["memory"]["status"], "ready")
        self.assertEqual(preview["requests_sent"], 0)
        self.assertNotIn("spring", str(preview["requests"]))

    def test_campaign_alias_in_multiple_accounts_needs_disambiguation(self):
        original = [row for row in self.rows if row["campaign_id"] == "spring"]
        other = [
            dict(
                row,
                account_ref="east",
                outbound_clicks="100"
                if row["revision_id"] == "opening-question"
                else "1",
            )
            for row in original
        ]
        self.write(original + other)
        self.assertEqual(self.cli("learn", "sync")["open_tests"], 2)
        options = dict(
            as_of=DAY,
            location="northport",
            objective="consideration",
            metric=METRIC,
            need="repair",
            campaign_id="spring",
        )

        def choose(**kwargs):
            return retrieval.retrieve(
                self.db, self.brand, self.tax, **options, **kwargs
            )

        self.assertEqual(choose()["status"], "abstain")
        self.assertEqual(
            choose(account_ref="regional")["items"][0]["reference_revision"], "detail"
        )
        self.assertEqual(
            choose(account_ref="east", platform="example")["items"][0][
                "reference_revision"
            ],
            "opening-question",
        )
        self.assertEqual(
            choose(account_ref="east", platform="meta")["status"], "abstain"
        )

    def test_scope_survives_decision_and_later_cutoff(self):
        self.cli("learn", "sync")
        s = self.snap("2026-05-03")
        choice = next(
            x
            for x in s["suggestions"]
            if x["delivery_group"]["campaign_id"] == "spring"
        )
        signal = choice["signal_id"]

        def apply(day, action, **extras):
            snap = self.snap(day)
            event = {
                k: snap[k]
                for k in (
                    "context_id",
                    "workspace_id",
                    "as_of",
                    "location_filter",
                    "objective_filter",
                    "primary_metric",
                )
            }
            event.update(
                schema="creative-signal/decision-v1",
                signal_id=signal,
                decision=action,
                recorded_on=day,
                reference=None,
            )
            event.update(extras)
            return learning.decision_import(self.files, self.brand, self.tax, event)

        apply("2026-05-03", "test")
        apply("2026-05-05", "supported", reference="study", direction="avoid_question")
        self.write([dict(r, data_through=DAY) for r in self.rows], "refresh.csv")
        self.assertEqual(self.cli("learn", "sync")["open_tests"], 1)
        refreshed = self.snap()
        self.assertIn(signal, [s["signal_id"] for s in refreshed["suggestions"]])
        self.assertEqual(
            refreshed["decisions"][0]["delivery_group"]["adset_id"], "local"
        )
        for campaign in ("spring", "summer"):
            result = self.cli(
                "packet",
                "brief-synthesis",
                "--campaign-id",
                campaign,
                "--output",
                self.root / f"{campaign}.md",
            )
            self.assertEqual(
                "Reviewer direction" in str(result["memory"]["summary"]),
                campaign == "spring",
            )

    def test_legacy_multiple_unassigned_uses_are_descriptive_only(self):
        self.write(
            [
                {k: v for k, v in r.items() if k not in metrics.GROUP_FIELDS}
                for r in self.rows
            ]
        )
        self.assertEqual(self.cli("learn", "sync")["open_tests"], 0)
        snap = self.snap()
        self.assertTrue(
            all(
                "unscoped_multiple_uses" in u["scopes"][0]["flags"]
                for u in snap["revisions"]
            )
        )
        self.assertIn(
            "Multiple delivery uses",
            (self.files.root / "index.html").read_text(encoding="utf8"),
        )

    def test_separate_adsets_or_groups_and_reject_changed_binding(self):
        for key in ("adset_id", "comparison_group"):
            rows = [
                dict(r, campaign_id="spring", **{key: r["campaign_id"]})
                for r in self.rows
            ]
            self.write(rows)
            self.assertEqual(
                len(metrics.analyze(self.batch, self.source, "revision_id")["scopes"]),
                2,
            )
        self.cli("learn", "sync")
        self.write(
            [dict(rows[0], comparison_group="changed", data_through=DAY)], "wrong.csv"
        )
        self.assertFalse(self.cli("learn", "sync")["valid"])
        for invalid in (
            dict(rows[0], campaign_id=""),
            dict(rows[0], campaign_id="123456"),
            dict(rows[0], comparison_group="bad value"),
        ):
            self.write([invalid])
            with self.assertRaises(ValueError):
                metrics._read(self.source, "demo")

    def test_both_decision_routes_refuse_a_partial_import(self):
        self.cli("learn", "sync")
        signal = self.snap()["suggestions"][0]["signal_id"]
        bad = self.files.inbox / "error.csv"
        bad.write_text("invalid\nrow\n")
        args = [
            "context",
            "decide",
            "--db",
            self.db,
            "--as-of",
            DAY,
            "--signal",
            signal,
            "--decision",
            "test",
            "--recorded-on",
            DAY,
        ]
        result = self.cli(*args)
        self.assertFalse(result["saved"])
        self.assertFalse(self.snap()["decisions"])
        with self.assertRaisesRegex(ValueError, "workspace"):
            kit.execute(
                kit.parser().parse_args(
                    [
                        "--brand",
                        str(self.home / "brand.json"),
                        "--taxonomy",
                        str(self.home / "taxonomy.json"),
                        *map(str, args),
                    ]
                )
            )
        bad.unlink()
        self.assertTrue(self.cli(*args)["saved"])
        self.assertEqual(len(self.snap()["decisions"]), 1)

    def test_drafts_match_preserves_group_aliases(self):
        batch = deepcopy(self.batch)
        for unit in batch["units"]:
            unit.update(status="draft", last_delivery=None)
        path = self.root / "pair.json"
        path.write_text(json.dumps(batch))
        target = self.root / "match"
        args = ["match", path, self.source, "--status", "active", "--output", target]
        preview = self.cli(*args)
        self.assertEqual(
            {u["campaign_id"] for u in preview["uses"]}, {"spring", "summer"}
        )
        self.cli(*args, "--confirm", preview["confirmation"])
        self.assertIn(
            "campaign_id", (target / "delivery.csv").read_text().splitlines()[0]
        )
