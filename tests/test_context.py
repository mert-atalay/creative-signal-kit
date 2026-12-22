from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import json, os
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
