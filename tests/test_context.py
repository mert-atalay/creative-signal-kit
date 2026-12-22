from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import csv
import json
import os
import kit
from src.creative_signal import context, ledger
from src.creative_signal.contracts import ROOT, read


class ContextTests(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.db = self.root / "data.sqlite"
        self.b = read(ROOT / "config/brand.example.json")
        self.t = read(ROOT / "config/taxonomy.json")
        self.batch = read(ROOT / "examples/board/batch.json")
        ledger.ingest(
            self.db, self.b, self.t, self.batch, ROOT / "examples/board/delivery.csv"
        )

    def snap(self, at="2026-05-02", **kw):
        return context.build(self.db, self.b, self.t, at, **kw)

    def test_golden_and_replay(self):
        self.assertEqual(self.snap(), read(ROOT / "examples/context/context.json"))
        self.assertEqual(
            self.snap()["context_id"],
            context.build(self.db, self.b, self.t, "2026-05-02")["context_id"],
        )
        self.assertEqual(len(self.snap()["suggestions"]), 2)
        self.assertFalse(self.snap("2026-04-01")["suggestions"])
        self.assertFalse(self.snap("2026-08-01")["suggestions"])
        self.assertFalse(self.snap(metric="inquiries")["suggestions"])

    def test_private_scope(self):
        s = self.snap(location="northport")
        o = json.dumps(context.agent_packet(s))
        for hidden in [
            "lakeside",
            self.batch["units"][0]["copy"]["primary"],
            "image/jpeg",
            "file_sha",
            "evidence note",
            "https://",
        ]:
            self.assertNotIn(hidden, o)
        self.assertEqual(len(s["suggestions"]), 1)
        self.assertEqual(len(self.snap(objective="awareness")["revisions"]), 0)

    def add_use(self, db, **changes):
        with (ROOT / "examples/board/delivery.csv").open(newline="") as stream:
            row = next(csv.DictReader(stream))
        row.update(changes)
        delivery = self.root / "update.csv"
        with delivery.open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(row))
            writer.writeheader()
            writer.writerow(row)
        ledger.ingest(db, self.b, self.t, self.batch, delivery)

    def mixed_delivery(self, db):
        self.add_use(db, usage_id="broad", spend="88765.01", objective="awareness")

    def test_filter_before_exporting_any_evidence(self):
        scope = dict(location="northport", objective="consideration")
        before = self.snap(**scope)
        self.mixed_delivery(self.db)
        # Both sets of results must remain available to the unfiltered analyst.
        self.assertIn("88765.01", json.dumps(self.snap()))
        self.assertIn("88765.01", json.dumps(self.snap(location="northport")))
        selected = self.snap(**scope)
        self.assertEqual(selected, before)
        self.assertEqual(self.snap(objective="awareness")["revisions"], [])
        for filename, contents in context.documents(selected).items():
            with self.subTest(filename=filename):
                self.assertNotIn("awareness", contents)
                self.assertNotIn("88765.01", contents)
        facts = [e for e in selected["evidence"].values() if "scope" in e]
        self.assertEqual(len(facts), 3)
        self.assertTrue(all(e["scope"]["objective"] == "consideration" for e in facts))

    def test_unrelated_delivery_does_not_hide_missing_results(self):
        db = self.root / "awareness.sqlite"
        ledger.ingest(db, self.b, self.t, self.batch)
        args = db, self.b, self.t, "2026-05-02", "northport", "consideration"
        prior = context.build(*args)
        self.mixed_delivery(db)
        s = context.build(*args)
        self.assertEqual(s, prior)
        self.assertTrue(s["revisions"])
        for row in s["revisions"]:
            self.assertEqual(row["scopes"], [])
            self.assertIn("missing_delivery", row["flags"])
        self.assertFalse(s["suggestions"])
        self.assertTrue(all("scope" not in v for v in s["evidence"].values()))

    def test_latest_correction_applies_before_objective_filter(self):
        db = self.root / "corrected.sqlite"
        self.add_use(db, objective="consideration")
        self.add_use(db, objective="awareness", data_through="2026-05-03")
        old, new = [
            context.build(db, self.b, self.t, day, "northport", "consideration")
            for day in ("2026-05-02", "2026-05-03")
        ]
        self.assertTrue(any(u["scopes"] for u in old["revisions"]))
        self.assertFalse(any(u["scopes"] for u in new["revisions"]))

    def assert_stream(self, snap):
        lines = context.documents(snap)["records.jsonl"].splitlines()
        rows = [json.loads(line) for line in lines]
        self.assertEqual(rows[0]["kind"], "snapshot")
        self.assertEqual(rows[0]["stream_version"], "records-v1")
        self.assertTrue(all(r["workspace_id"] == snap["workspace_id"] for r in rows))
        self.assertTrue(all(r["context_id"] == snap["context_id"] for r in rows))
        # Reconstruct the complete snapshot without a companion file.
        restored = rows[0]["record"]
        restored.update(
            revisions=[], evidence={}, unmatched=[], suggestions=[], decisions=[]
        )
        for row in rows[1:]:
            kind, record = row["kind"], row["record"]
            if kind == "evidence":
                key = row["evidence_id"]
                self.assertNotIn(key, restored["evidence"])
                restored["evidence"][key] = record
            else:
                if kind in ("suggestions", "decisions"):
                    self.assertTrue(
                        set(record["evidence"]) <= restored["evidence"].keys()
                    )
                restored["revisions" if kind == "revision" else kind].append(record)
        self.assertEqual(restored, snap)

    def test_stream_includes_full_evidence_and_scope(self):
        self.assert_stream(self.snap())
        self.assert_stream(self.snap(objective="awareness"))
        self.assert_stream(self.snap(location="northport", objective="consideration"))
        self.assertEqual(
            context.documents(self.snap())["records.jsonl"],
            (ROOT / "examples/context/records.jsonl").read_text(encoding="utf-8"),
        )

    def test_stream_distinguishes_previous_evidence_after_an_update(self):
        s = self.snap(location="northport")
        key = s["suggestions"][0]["signal_id"]
        context.decide(self.db, self.b, self.t, s, key, "hold", "2026-05-03")
        prior = self.snap("2026-05-03", location="northport")
        self.assert_stream(prior)
        # Even a very small packet must include the facts cited by a decision.
        compact = context.agent_packet(prior, limit=1)
        self.assertTrue(
            set(compact["decisions"][0]["evidence"]) <= compact["evidence"].keys()
        )
        # A source correction changes the current measurement. A prior decision
        # still points to the earlier evidence, never to the corrected value.
        self.add_use(self.db, spend="84.50", data_through="2026-05-04")
        updated = self.snap("2026-05-04", location="northport")
        self.assert_stream(updated)
        (decision,) = updated["decisions"]
        self.assertTrue(decision["historical_evidence"])
        self.assertTrue(
            set(decision["historical_evidence"]).isdisjoint(updated["evidence"])
        )
        self.assertEqual(
            set(decision["evidence"] + decision["historical_evidence"]),
            set(prior["decisions"][0]["evidence"]),
        )
        self.assertEqual(prior, self.snap("2026-05-03", location="northport"))

    def test_evaluate(self):
        s = self.snap()
        x = json.loads(context.documents(s)["selection.json"])
        self.assertTrue(context.evaluate(s, x)["abstained"])
        x["choices"][0]["action"] = "test"
        self.assertTrue(context.evaluate(s, x)["valid"])
        x["choices"][0]["evidence"].pop()
        self.assertIn("wrong_evidence", context.evaluate(s, x)["errors"])
        x["choices"][0]["signal_id"] = "unknown"
        self.assertFalse(context.evaluate(s, x)["valid"])
        x["context_id"] = "old"
        self.assertIn("different_snapshot", context.evaluate(s, x)["errors"])
        with self.assertRaises(ValueError):
            context.evaluate(s, {**x, "approve": True})

    def test_decide(self):
        s = self.snap()
        key = s["suggestions"][0]["signal_id"]
        args = (self.db, self.b, self.t, s, key)
        with self.assertRaises(ValueError):
            context.decide(*args, "supported", "2026-05-03")
        context.decide(*args, "test", "2026-05-03")
        self.assertFalse(self.snap()["decisions"])
        self.assertEqual(
            len(context.agent_packet(self.snap("2026-05-03"))["suggestions"]), 1
        )
        context.decide(*args, "contradicted", "2026-05-04", "trial-one")
        self.assertEqual(
            self.snap("2026-05-04")["decisions"][0]["decision"], "contradicted"
        )
        self.assertEqual(self.snap("2026-05-03")["decisions"][0]["decision"], "test")

    def test_no_silent_network(self):
        self.mixed_delivery(self.db)
        command = [
            "--context-db",
            str(self.db),
            "--as-of",
            "2026-05-02",
            "--location",
            "northport",
            "--objective",
            "consideration",
            "--output",
            str(self.root / "draft.md"),
        ]
        rest = [
            "concept-diversification",
            str(ROOT / "examples/assignment.txt"),
            *command,
        ]
        with (
            patch.dict(os.environ, {"GEMINI_API_KEY": "fake-do-not-send"}),
            patch(
                "src.creative_signal.gemini.GeminiObserver.write", return_value="draft"
            ) as call,
        ):
            with self.assertRaises(ValueError):
                kit.execute(
                    kit.parser().parse_args(
                        ["write", *rest, "--model", "mock", "--allow-upload"]
                    )
                )
            call.assert_not_called()
            kit.execute(
                kit.parser().parse_args(
                    [
                        "write",
                        *rest,
                        "--model",
                        "mock",
                        "--allow-upload",
                        "--share-context",
                    ]
                )
            )
            obj = json.loads(call.call_args.kwargs["brief"])
            for hidden in ("awareness", "88765.01", "lakeside"):
                self.assertNotIn(hidden, json.dumps(obj["creative_context"]))
            kit.execute(
                kit.parser().parse_args(
                    ["packet", *rest[:-1], str(self.root / "preview.md")]
                )
            )
            preview = (self.root / "preview.md").read_text(encoding="utf-8")
            self.assertNotIn("88765.01", preview)
            self.assertIn(call.call_args.kwargs["brief"], preview)
            self.assertEqual(
                obj["creative_context"],
                context.agent_packet(
                    self.snap(location="northport", objective="consideration")
                ),
            )

    def test_manual_warning_cannot_trigger_test(self):
        bad = self.batch["units"][0]
        bad["vision"]["axes"]["need"]["value"] = "repair"
        bad["vision"]["observed_at"] = "2026-05-02T11:30:00Z"
        ledger.ingest(self.db, self.b, self.t, self.batch)
        s = self.snap()
        x = json.loads(context.documents(s)["selection.json"])
        i = next(
            i for i, a in enumerate(s["suggestions"]) if a["classification"] == "review"
        )
        x["choices"][i]["action"] = "test"
        self.assertIn("requires_review", context.evaluate(s, x)["errors"])
