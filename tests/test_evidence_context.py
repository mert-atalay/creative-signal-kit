"""Regressions for reusable evidence, process recovery and contradictory minima."""

from copy import deepcopy
import json
from pathlib import Path
import subprocess
import sys
import unittest

from src.creative_signal import ad_groups, vision_audit
from test_offer_reread import BODY, still, reading, applied
import test_result_integrity as fixture


def offer(art, post="USD 75", qualifier="over", saving="USD 20"):
    unit = still(
        f"Save {saving} on orders over {post}.",
        f"On orders {qualifier} {art}.",
    )
    a = reading(unit)
    a["amounts"][0]["quote"] = saving
    a["amounts"][1]["quote"] = art
    a["amounts"].append(dict(id=BODY, role="minimum", quote=post))
    a["conditions"] = [dict(id=BODY, quote=f"on orders over {post}")]
    return applied(unit, a)


class Commercial(unittest.TestCase):
    def test_one_source_of_commercial_status(self):
        for u in (
            offer("CAD 75"),
            offer("USD 99"),
            offer("USD 75", qualifier="under"),
            offer("CAD 75", post="CAD 75", saving="USD 10"),
        ):
            original = deepcopy(u)
            row = ad_groups.labels(u, 0.75)["offer_type"]
            self.assertFalse(row["commercially_supported"])
            self.assertEqual(row["creative_offer"], "price_reduction")
            self.assertEqual(row["offer_status"], "unverified")
            self.assertTrue(row["needs_evidence"])
            self.assertIn("offer_type", vision_audit.audit_unit(u, 0.75)["axis_issues"])
            self.assertFalse(
                ad_groups.labels(u, 0.75, {"offer_type": row["answer"]})["offer_type"][
                    "commercially_supported"
                ]
            )
            self.assertEqual(original, u)

    def test_repeated_clause_requires_one_source_per_occurrence(self):
        unit = offer("USD 75")
        tag = unit["vision"]["axes"]["offer_type"]
        tag["condition"] = tag["condition"].replace("On orders", "on orders")
        for e in unit["vision"]["evidence"]:
            if e["id"] == "card":
                e["note"] = "on orders over USD 75."
        for op in ("duplicate", "removed", "same"):
            with self.subTest(operation=op):
                trial = deepcopy(unit)
                amounts = trial["vision"]["axes"]["offer_type"]["amounts"]
                if op == "duplicate":
                    amounts[2]["evidence_id"] = amounts[1]["evidence_id"]
                if op == "removed":
                    amounts.pop()
                label = ad_groups.labels(trial, 0.75)["offer_type"]
                self.assertEqual(label["commercially_supported"], op == "same")

    def test_same_terms_corroborate(self):
        for u in (offer("USD 75"), offer("CAD 75", post="CAD 75", saving="20%")):
            self.assertTrue(
                ad_groups.labels(u, 0.75)["offer_type"]["commercially_supported"]
            )


class Continuity(unittest.TestCase):
    def setUp(self):
        c = self.fixture = fixture.ResultIntegrity()
        c.setUp()
        self.addCleanup(c.doCleanups)
        c.load()
        self.workspace = c.case.workspace

    def test_exit_before_and_after_atomic_write_does_not_permanently_lock(self):
        c = self.fixture
        script = """
import sys, os
from src.creative_signal import brief_results as b
writer=b.write_current
def crash(path, contents):
    if sys.argv[3]=='after':
        writer(path,contents)
    os._exit(77)
b.write_current=crash
b.result(sys.argv[1],'brief-001','ad-003-v1','2026-10-17','2026-10-26',
         confirm=True,preview_code=sys.argv[2])
"""
        for when, count in (("before", 0), ("after", 1)):
            proc = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    "-c",
                    script,
                    str(self.workspace),
                    c.call()["preview_code"],
                    when,
                ],
                cwd=Path(__file__).resolve().parents[1],
                timeout=25,
            )
            self.assertEqual(proc.returncode, 77)
            self.assertEqual(len(c.call(history=True)["history"]), count)
        c.load(read_on="2026-11-24", counts=[1] * 10)
        c.save(c.call("--correct"), correction=True)
        self.assertEqual(c.latest()["observed"]["results"], 10)

    def test_replay_and_scope_without_writes(self):
        from src.creative_signal import evidence_context as ec

        c = self.fixture
        c.save(c.call())
        params = dict(
            workspace=self.workspace,
            brief_id="brief-001",
            assignment="flight-a",
            metric="cost_per_inquiry",
        )
        before = lambda: {
            str(p): p.read_bytes() for p in self.workspace.rglob("*") if p.is_file()
        }
        old = before()
        unlinked = ec.resolve_context(**params)
        preview = ec.link(**params)
        self.assertEqual(unlinked["observations"], [])
        self.assertEqual(old, before())
        ec.link(**params, confirm=preview["confirmation"])
        old = before()
        ctx = ec.resolve_context(**params)
        self.assertEqual(ctx["observations"][0]["results"], 40)
        for k, v in (
            ("assignment", "elsewhere"),
            ("metric", "inquiries"),
            ("as_of", "2026-10-19"),
            ("revision", "ad-003-v2"),
            ("objective", "conversion"),
        ):
            sub = ec.resolve_context(**{**params, k: v})
            self.assertEqual(sub["observations"], [])
        self.assertEqual(before(), old)
        c.load(read_on="2026-11-24", counts=[1] * 10)
        self.assertEqual(ec.resolve_context(**params)["observations"], [])
        c.save(c.call("--correct"), correction=True)
        current = ec.resolve_context(**params)
        self.assertNotEqual(current["snapshot"], ctx["snapshot"])
        self.assertEqual([x["results"] for x in current["observations"]], [10])
        self.assertEqual(current["observations"][0]["original_target_minor"], 568)

    def test_bound_criteria_on_packet_and_next_brief(self):
        from src.creative_signal import evidence_context as ec

        c = self.fixture
        cfg = self.workspace / "workspace.json"
        cfg.write_text(
            json.dumps(
                {**json.loads(cfg.read_bytes()), "primary_metric": "cost_per_inquiry"}
            ),
            encoding="utf8",
        )
        c.save(c.call())
        params = dict(
            workspace=self.workspace,
            brief_id="brief-001",
            assignment="flight-a",
            metric="cost_per_inquiry",
        )
        ec.link(**params, confirm=ec.link(**params)["confirmation"])
        pkt = self.workspace.parent / "packet.md"
        out = c.case.run_kit(
            "packet", "brief-synthesis", "--as-of", "2026-11-25", "--output", pkt
        )
        context = out["evidence_context"]
        self.assertEqual(context["observations"][0]["results"], 40)
        self.assertIn("evidence_context", pkt.read_text(encoding="utf8"))
        self.assertEqual(
            c.case.run_kit("next-briefs")["evidence_context"]["observations"],
            context["observations"],
        )
        self.assertFalse(out["network"])

    def test_link_does_not_duplicate_matching_ledger_or_choose_between_conflicts(self):
        from src.creative_signal import (
            evidence_context as ec,
            learning,
            ledger,
            workspace,
        )
        import csv

        c = self.fixture
        c.save(c.call())
        root = self.workspace
        brand, tax, *_ = workspace.load_workspace(root)
        files = learning.paths(root)
        batch = json.loads((root / "ads/batch.json").read_text(encoding="utf8"))
        source = root / "ads/delivery.csv"
        args = dict(
            workspace=root,
            brief_id="brief-001",
            assignment="ad-003",
            metric="cost_per_inquiry",
        )
        ec.link(**args, confirm=ec.link(**args)["confirmation"])
        ledger.ingest(files.db, brand, tax, batch, source)
        r = ec.resolve_context(**args)
        self.assertEqual([x["results"] for x in r["observations"]], [40])
        self.assertEqual(r["observations"][0]["corroboration"], "delivery_verified")
        self.assertEqual(
            ec.resolve_context(**args, campaign_id="winter")["observations"], []
        )
        with source.open(newline="", encoding="utf8") as stream:
            rows = list(csv.DictReader(stream))
        for row in rows:
            row["data_through"] = "2026-11-24"
            if row["usage_id"] == "ad-003":
                row["inquiries"] = "1"
        with source.open("w", newline="", encoding="utf8") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        ledger.ingest(files.db, brand, tax, batch, source)
        r = ec.resolve_context(**args)
        self.assertEqual(r["observations"], [])
        self.assertIn("measurement_conflict", r["excluded"])
        self.assertEqual(
            ec.resolve_context(**args, as_of="2026-11-22")["observations"], []
        )
        c.load(read_on="2026-11-24", counts=[1] * 10)
        c.save(c.call("--correct"), correction=True)
        self.assertEqual(
            [x["results"] for x in ec.resolve_context(**args)["observations"]], [10]
        )

    def test_dashboard_and_restricted_projection(self):
        from src.creative_signal import evidence_context as ec, learning

        c = self.fixture
        c.save(c.call())
        root = self.workspace
        args = dict(
            workspace=root,
            brief_id="brief-001",
            assignment="flight-a",
            metric="cost_per_inquiry",
        )
        ec.link(**args, confirm=ec.link(**args)["confirmation"])
        blind = ec.resolve_context(**args, purpose="blind")
        self.assertEqual(blind["observations"], [])
        self.assertNotIn("asset_digest", json.dumps(blind))
        cfg = root / "workspace.json"
        cfg.write_text(
            json.dumps(
                {**json.loads(cfg.read_bytes()), "primary_metric": "cost_per_inquiry"}
            ),
            encoding="utf8",
        )
        packet = c.case.run_kit(
            "packet", "brief-synthesis", "--output", root.parent / "test.md"
        )
        self.assertEqual(packet["evidence_context"]["observations"][0]["results"], 40)
        html = (root / "learning/index.html").read_text(encoding="utf8")
        self.assertIn("flight-a", html)
        payload = {}
        choice = dict(evidence_context=packet["evidence_context"])
        with self.assertRaises(ValueError):
            learning._writing_observations(choice, payload, True, False)
        learning._writing_observations(choice, payload, True, True)
        # These days were read before all results could come in. So it's no lesson yet,
        # and a reader without the numbers must not take it for one.
        (row,) = choice["evidence_context"]["observations"]
        self.assertEqual((row["outcome"], row["certainty"]["clear"]), ("worked", False))
        self.assertEqual(payload, {"prior_outcome": ["unclear"]})
        sure = dict(observations=[dict(row, certainty={"clear": True})])
        learning._writing_observations(dict(evidence_context=sure), payload, True, True)
        self.assertEqual(payload, {"prior_outcome": ["worked"]})
        inbox = root / "learning/inbox"
        inbox.mkdir(exist_ok=True)
        (inbox / "unprocessed.csv").write_text("pending", encoding="utf8")
        self.assertEqual(ec.resolve_context(**args)["observations"], [])


class PriorReading(unittest.TestCase):
    def test_replacing_a_reading_keeps_only_the_new_one_active(self):
        import ads_folder
        import test_many_ads

        case = test_many_ads.Command()
        case.setUp()
        self.addCleanup(case.doCleanups)
        ads_folder.write(case.ads, [ads_folder.ad(1)], ads_folder.days(1))
        case.confirm()
        job = case.run_kit("save-labels", "--with", "assistant")
        case.label(job)
        path = case.workspace / "ads/records/ad-001.json"
        first = json.loads(path.read_bytes())["versions"][0]["vision"]
        job = case.run_kit("save-labels", "--with", "assistant", "--replace")
        labels = case.home / "labels.json"
        update = json.loads(labels.read_bytes())
        update["ad-001"]["code"] = job["to_label"][0]["code"]
        update["ad-001"]["axes"]["need"]["value"] = "first_visit"
        labels.write_text(json.dumps(update), encoding="utf8")
        case.run_kit(
            "save-labels", "--labels", labels, "--assistant", "claude", "--replace"
        )
        (original,) = list((case.workspace / "ads/reading-history").glob("*.json"))
        self.assertEqual(json.loads(original.read_bytes())["vision"], first)
        self.assertEqual(
            json.loads(path.read_bytes())["versions"][0]["vision"]["axes"]["need"][
                "value"
            ],
            "first_visit",
        )
        self.assertNotIn("reading-history", case.page())


class ExplicitScope(unittest.TestCase):
    def test_requested_assignment_never_inherits_other_campaign_advice(self):
        import test_learning_flow

        c = test_learning_flow.LearningFlow()
        c.setUp()
        self.addCleanup(c.doCleanups)
        c.learn()
        out = c.root / "limited.md"
        a = c.cli(
            "packet",
            "brief-synthesis",
            "--assignment-id",
            "unknown-usage",
            "--output",
            out,
        )
        self.assertEqual(a["evidence_context"]["observations"], [])
        self.assertFalse(a["memory"]["evidence_ids"])
        self.assertNotIn(
            "Open with the observable action", out.read_text(encoding="utf8")
        )


class ScopedBriefing(unittest.TestCase):
    def test_openings_follow_the_working_brief_without_learning_database(self):
        import ads_folder as made
        import test_many_ads
        from src.creative_signal.pair_review import opening_history

        case = test_many_ads.Command()
        case.setUp()
        self.addCleanup(case.doCleanups)
        path = case.workspace / "brand.json"
        brand = json.loads(path.read_bytes())
        (here,) = brand["locations"]
        brand["locations"]["hillside"] = brand["locations"][here]
        path.write_text(json.dumps(brand), encoding="utf8")
        made.write(
            case.ads,
            [made.ad(n, Market=here if n < 3 else "hillside") for n in range(1, 5)],
            [day for n in range(1, 5) for day in made.days(n)],
        )
        case.confirm()
        case.label(case.run_kit("save-labels", "--with", "assistant"))
        for left, right in (("ad-001", "ad-002"), ("ad-003", "ad-004")):
            args = ["compare-ads", left, right]
            form = case.run_kit(*args, "--opening-only")
            values = dict(
                code=form["code"],
                visual="different",
                promise="similar",
                left=dict(
                    part=1, detail="Workshop entrance", gain="Plan a first visit"
                ),
                right=dict(part=1, detail="Studio doors", gain="Plan a first visit"),
            )
            file = case.home / "pair.json"
            file.write_text(json.dumps(values), encoding="utf8")
            self.assertTrue(
                case.run_kit(*args, "--openings", file, "--remember-opening")["saved"]
            )
        self.assertEqual(
            {r["market"] for r in opening_history(case.workspace)}, {here, "hillside"}
        )
        self.assertFalse((case.workspace / "learning/history.sqlite").exists())
        reply = case.run_kit("next-briefs")
        job = json.loads((case.workspace / "ads/to-brief.json").read_bytes())
        for packet in (reply, job):
            self.assertEqual(
                [r["market"] for r in packet["opening_comparisons"]], [here]
            )
        self.assertFalse((case.workspace / "learning/history.sqlite").exists())

    def test_explicit_history_does_not_lose_observation_warning(self):
        import os
        from unittest.mock import patch

        self.enterContext(
            patch.dict(os.environ, {"GEMINI_API_KEY": "offline-test-only"})
        )
        from src.creative_signal import evidence_context as ec

        c = fixture.ResultIntegrity()
        c.setUp()
        self.addCleanup(c.doCleanups)
        c.load()
        c.save(c.call())
        cfg = c.case.workspace / "workspace.json"
        cfg.write_text(
            json.dumps(
                {**json.loads(cfg.read_bytes()), "primary_metric": "cost_per_inquiry"}
            ),
            encoding="utf8",
        )
        params = dict(
            workspace=c.case.workspace,
            brief_id="brief-001",
            assignment="a-local-only-alias",
            metric="cost_per_inquiry",
        )
        ec.link(**params, confirm=ec.link(**params)["confirmation"])
        c.case.run_kit("learn", "sync")
        path = c.case.workspace / "learning/history.sqlite"
        self.assertTrue(path.exists())
        for name, opts in (("default", ()), ("explicit", ("--context-db", path))):
            with (
                self.subTest(name=name),
                patch(
                    "src.creative_signal.gemini.GeminiObserver.write",
                    return_value="Example draft",
                ) as send,
            ):
                args = (
                    "write",
                    "brief-synthesis",
                    "--output",
                    c.case.home / (name + ".md"),
                    "--as-of",
                    "2026-11-25",
                    "--allow-upload",
                    "--model",
                    "offline",
                    *opts,
                )
                with self.assertRaisesRegex(ValueError, "share-context"):
                    c.case.run_kit(*args)
                send.assert_not_called()
                c.case.run_kit(*args, "--share-context")
                body = send.call_args.kwargs["brief"]
                self.assertEqual(json.loads(body)["prior_outcome"], ["unclear"])
                for private in (
                    "a-local-only-alias",
                    "spend_minor",
                    "asset_digest",
                    "evidence_context",
                    "source_revision",
                ):
                    self.assertNotIn(private, body)
                self.assertIn(
                    "Do not infer a cause, approval or winning claim",
                    send.call_args.kwargs["instructions"],
                )
