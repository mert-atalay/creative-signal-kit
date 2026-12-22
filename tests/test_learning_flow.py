"""Exercise one local workspace through the public CLI with a synthetic trial."""

from contextlib import redirect_stdout
import io
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import kit
from examples.learning.build import inputs, review_example, DAY, METRIC
from src.creative_signal import learning, ledger
from src.creative_signal.contracts import ROOT, read


class LearningFlow(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.home = self.root / "my-brand"
        self.files, self.brand, self.tax, self.batch = inputs(self.home)
        self.api = self.enterContext(
            patch(
                "src.creative_signal.gemini._post",
                side_effect=AssertionError("Unexpected remote call"),
            )
        )
        self.enterContext(
            patch.dict(os.environ, {"GEMINI_API_KEY": "offline-test-only"})
        )
        self.source = self.files.root / "inventory.json"
        self.ai = ROOT / "examples/creation/gemini.json"
        self.photo = ROOT / "examples/board/art/frame-4.webp"
        self.day = self.enterContext(
            patch("src.creative_signal.learning.now", return_value=DAY + "T18:00:00Z")
        )

    def cli(self, *args):
        parser = kit.parser()
        return kit.execute(
            parser.parse_args(["--workspace", str(self.home), *map(str, args)])
        )

    def state(self):
        return learning.dashboard_data(self.files, self.brand, self.tax, DAY, METRIC)

    def decision(self, action, day, *, market="northport", **extras):
        s = self.state()
        proposal = next(p for p in s["suggestions"] if p["market"] == market)
        return dict(
            schema="creative-signal/decision-v1",
            workspace_id="demo",
            context_id=s["context_id"],
            as_of=s["as_of"],
            location_filter=None,
            objective_filter=None,
            primary_metric=METRIC,
            signal_id=proposal["signal_id"],
            decision=action,
            recorded_on=day,
            reference=None,
            **extras,
        )

    def learn(self):
        self.cli("learn", "sync")
        review_example(
            self.files, self.brand, self.tax, "northport", "test", "2026-05-03"
        )
        review_example(
            self.files,
            self.brand,
            self.tax,
            "northport",
            "supported",
            "2026-05-07",
            "Local reviewer note for people only.",
            "lead_with_demonstration",
        )

    def preview(self, source="detail", *args):
        return self.cli(
            "create-ad",
            self.source,
            self.ai,
            "--source",
            source,
            "--copy-model",
            "fixture-copy",
            "--image-model",
            "fixture-image",
            "--output",
            self.root / "generated.json",
            *args,
        )

    def test_generation_automatically_syncs_without_initialization_or_provider(self):
        self.assertFalse(self.files.db.exists())
        plan = self.preview()
        self.assertEqual(plan["memory"]["performance_import"]["imported_files"], 1)
        self.assertEqual(plan["memory"]["status"], "ready")
        self.assertIn("creative_memory", json.dumps(plan["requests"][0]))
        self.assertIn("Earlier artwork", json.dumps(plan["requests"][1]))
        self.assertFalse(self.state()["uses"])
        self.assertNotIn("lakeside", json.dumps(plan["requests"]))
        self.assertEqual(plan["confirmation"], self.preview()["confirmation"])
        self.assertTrue((self.files.root / "index.html").is_file())
        self.assertFalse((self.root / "generated.json").exists())
        self.api.assert_not_called()

    def test_human_decision_changes_next_request_and_stale_approval_stops_before_transfer(
        self,
    ):
        plan = self.preview()
        self.learn()
        new = self.preview()
        self.assertNotEqual(new["confirmation"], plan["confirmation"])
        request = json.dumps(new["requests"])
        self.assertIn("Open with the observable action", request)
        for term in (
            "Local reviewer note",
            "sample-northport",
            "fact-",
            "lakeside",
            "USD",
        ):
            self.assertNotIn(term, request)
        with self.assertRaisesRegex(ValueError, "Preview"):
            self.preview("detail", "--allow-upload", "--confirm", plan["confirmation"])
        self.api.assert_not_called()
        self.assertIn(
            "Local reviewer note",
            (self.files.root / "index.html").read_text(encoding="utf8"),
        )
        self.assertNotIn(
            "Local reviewer note",
            (self.files.root / "agent.json").read_text(encoding="utf8"),
        )

    def test_controlled_negative_direction_is_applied_only_in_the_same_market(self):
        self.cli("learn", "sync")
        review_example(
            self.files, self.brand, self.tax, "lakeside", "test", "2026-05-04"
        )
        review_example(
            self.files,
            self.brand,
            self.tax,
            "lakeside",
            "contradicted",
            "2026-05-06",
            "Reviewer prefers a wider scene.",
            "use_wide_view",
        )
        spec = read(self.ai)
        spec.pop("claim_refs")
        self.ai = self.root / "ai.json"
        self.ai.write_text(json.dumps(spec))
        a = self.preview("lakeside-detail")
        self.assertIn("Use a wide view", json.dumps(a["requests"][1]))
        self.assertIn("contradicted", json.dumps(a["requests"][0]))
        self.assertNotIn("Use a wide view", json.dumps(self.preview()["requests"]))
        self.assertNotIn("Reviewer prefers", json.dumps(a["requests"]))

    def test_confirmed_stub_receives_both_channels_and_writes_one_receipt(self):
        from base64 import b64encode

        self.learn()

        def response(part):
            return json.dumps(
                {"candidates": [{"finishReason": "STOP", "content": {"parts": [part]}}]}
            ).encode()

        before = self.preview()
        self.api.side_effect = [
            response(
                {
                    "text": json.dumps(
                        {
                            "headline": "Replace the pull",
                            "primary": "Look at the detail.",
                        }
                    )
                }
            ),
            response(
                {
                    "inlineData": {
                        "mimeType": "image/webp",
                        "data": b64encode(self.photo.read_bytes()).decode(),
                    }
                }
            ),
        ]
        saved = self.preview(
            "detail", "--allow-upload", "--confirm", before["confirmation"]
        )
        self.assertEqual(self.api.call_count, 2)
        for request, call in zip(before["requests"], self.api.call_args_list):
            self.assertEqual(json.loads(call.args[1]), request["body"])
        self.assertFalse(saved["approval"] or saved["published"])
        receipts = learning._log(
            self.files.db, self.brand, self.tax, "generation", "2099-01-01"
        )
        self.assertEqual(len(receipts), 1)
        self.assertTrue(receipts[0]["shared"])
        self.assertEqual(receipts[0]["revision"], saved["draft"])
        self.assertEqual(receipts[0]["evidence_ids"], before["memory"]["evidence_ids"])

    def test_local_design_preserves_copy_and_receipt(self):
        self.learn()
        file = self.root / "design.json"
        r = self.cli(
            "create-ad",
            self.source,
            ROOT / "examples/creation/local.json",
            "--source",
            "detail",
            "--photo",
            self.photo,
            "--photo-rights",
            "--output",
            file,
        )
        self.assertFalse(r["network"])
        self.assertNotIn("memory", read(file))
        self.assertEqual(
            read(file)["drafts"][0]["headline"], "Swap the pull. Keep the bag."
        )
        stamp = r["memory"]["receipt_id"]
        records = learning._log(
            self.files.db, self.brand, self.tax, "generation", "2099-01-01"
        )
        self.assertEqual(records[0]["id"], stamp)
        self.assertFalse(records[0]["shared"])
        self.assertTrue(records[0]["evidence_ids"])
        self.assertNotIn("Swap the pull", json.dumps(records))

    def test_workspace_writing_is_automatic_and_network_stays_explicit(self):
        self.learn()
        output = self.root / "packet.md"
        packet = self.cli("packet", "brief-synthesis", "--output", output)
        self.assertIn(
            "Open with the observable action", output.read_text(encoding="utf8")
        )
        self.assertTrue(packet["memory"]["receipt_id"])
        with patch(
            "src.creative_signal.gemini.GeminiObserver.write",
            return_value="Example copy",
        ) as call:
            args = (
                "write",
                "brief-synthesis",
                "--model",
                "mock",
                "--allow-upload",
                "--output",
                self.root / "draft.md",
            )
            with self.assertRaisesRegex(ValueError, "share-context"):
                self.cli(*args)
            call.assert_not_called()
            self.cli(*args, "--share-context")
            rendered = call.call_args.kwargs["brief"]
            self.assertIn(rendered, output.read_text(encoding="utf8"))
            self.assertNotIn("Local reviewer note", rendered)
            self.assertNotIn("lakeside", rendered)
        for extra in ([], ["--context-db", self.files.db, "--as-of", DAY]):
            path = self.root / "foreign.txt"
            path.write_text(
                json.dumps(
                    dict(
                        workspace="demo",
                        market="lakeside",
                        question_basis="observed",
                        reference_revision="lakeside-detail",
                    )
                )
            )
            with self.assertRaisesRegex(ValueError, "scope|Align"):
                self.cli(
                    "packet",
                    "brief-synthesis",
                    path,
                    "--output",
                    self.root / "reject.txt",
                    *extra,
                )

    def test_review_file_requires_exact_context_and_reference(self):
        self.cli("learn", "sync")
        d = self.root / "decision.json"
        event = self.decision("test", DAY)

        def apply(payload):
            d.write_text(json.dumps(payload))
            return self.cli("learn", "decide", d)

        for changed in [
            dict(workspace_id="other"),
            dict(context_id="wrong"),
            dict(decision="supported"),
            dict(direction="avoid_close_view"),
            dict(lesson="Some test"),
            dict(approval=True),
            dict(signal_id="fake"),
            dict(recorded_on="2039-01-01"),
        ]:
            with self.assertRaises(ValueError):
                apply({**event, **changed})
        self.assertEqual(apply(event)["decision"], "test")
        with self.assertRaises(ValueError):
            apply(event)
        later = "2026-05-13"
        after = self.decision("supported", later)
        with self.assertRaisesRegex(ValueError, "study alias"):
            apply(after)
        self.day.return_value = later + "T12:00:00Z"
        self.assertFalse(
            apply(
                {
                    **after,
                    "reference": "test-one",
                    "direction": "use_close_view",
                    "lesson": "Use a visible demonstration.",
                }
            )["approval"]
        )
        scoped = self.root / "scoped.html"
        self.cli("learn", "dashboard", "--location", "northport", "--output", scoped)
        page = scoped.read_text(encoding="utf8")
        self.assertIn("Use a visible demonstration.", page)
        self.assertNotIn("lakeside", page)
        self.assertNotIn("csv-", page)

    def test_static_portfolio_reference_cannot_override_video_scope(self):
        self.learn()
        path = self.root / "assignment.txt"
        path.write_text(
            json.dumps(
                dict(
                    workspace="demo",
                    market="northport",
                    policy=self.brand["version"],
                    taxonomy=self.tax["version"],
                    need="repair",
                    reference_revision="detail",
                    reference_placement="portrait",
                    objective="consideration",
                    reference_format="static",
                    question_basis="observed",
                )
            )
        )
        for skill in ["video-storyboard", "creator-script"]:
            out = self.root / (skill + ".md")
            result = self.cli("packet", skill, path, "--output", out)
            self.assertFalse(result["memory"]["evidence_ids"])
            self.assertNotIn("creative_memory", out.read_text(encoding="utf8"))

    def test_rejections_block_filtered_exports(self):
        self.learn()
        (self.files.inbox / "unmatched.csv").write_text("unknown fields")
        out = self.root / "safe.html"
        result = self.cli(
            "learn", "dashboard", "--output", out, "--location", "northport"
        )
        self.assertFalse(result["valid"])
        self.assertFalse(out.exists())

    def test_watch_once_then_repeat_then_stop(self):
        out = io.StringIO()
        with (
            patch(
                "src.creative_signal.learning.time.sleep",
                side_effect=[None, KeyboardInterrupt],
            ),
            redirect_stdout(out),
        ):
            result = self.cli("learn", "watch", "--interval", "2")
        self.assertEqual(result["status"], "stopped")
        self.assertEqual(len(self.state()["imports"]), 1)
        self.assertFalse(result["network"])
        self.assertIn("updated", out.getvalue())

    def test_untrusted_file_does_not_replace_valid_history(self):
        self.learn()
        bad = self.files.inbox / "bad.csv"
        bad.write_text("unexpected fields and raw notes")
        result = self.cli("learn", "sync")
        self.assertFalse(result["valid"])
        self.assertTrue(result["rejected_files"])
        self.assertEqual(self.preview()["memory"]["status"], "review")
        self.assertNotIn("creative_memory", json.dumps(self.preview()["requests"]))
        self.assertIn("Some files were rejected", self.preview()["memory"]["warning"])
        self.assertNotIn(
            "raw notes", (self.files.root / "index.html").read_text(encoding="utf8")
        )
        self.assertEqual(self.cli("learn", "sync")["dashboard_changed"], False)

    def test_external_ledger_and_inbox_can_be_bound_once(self):
        inbox = self.root / "inbox"
        self.files.inbox.rename(inbox)
        old = self.root / "existing.sqlite"
        ledger.ingest(old, self.brand, self.tax, self.batch)
        result = self.cli(
            "learn", "init", "--inventory", self.source, "--db", old, "--inbox", inbox
        )
        self.assertEqual(result["imported_files"], 1)
        self.assertEqual(learning.paths(self.home).db, old)
        self.assertEqual(
            self.preview()["memory"]["performance_import"]["status"], "unchanged"
        )
        with self.assertRaises(ValueError):
            self.cli("learn", "init", "--inbox", self.root)
        with self.assertRaises(ValueError):
            self.cli("learn", "dashboard", "--location", "northport")

    def test_new_workspace_starts_with_no_fabricated_memory(self):
        workspace = self.root / "new"
        kit.execute(
            kit.parser().parse_args(
                [
                    "onboard",
                    str(workspace),
                    "--answers",
                    str(ROOT / "examples/onboarding.json"),
                ]
            )
        )
        self.assertTrue((workspace / "learning/inbox").is_dir())
        r = kit.execute(
            kit.parser().parse_args(
                [
                    "--workspace",
                    str(workspace),
                    "packet",
                    "brief-synthesis",
                    "--output",
                    str(self.root / "new.md"),
                ]
            )
        )
        self.assertIn(r["memory"]["status"], ("cold_start", "abstain"))
        self.assertFalse(r["memory"]["evidence_ids"])
        self.assertNotIn(
            "creative_memory", (self.root / "new.md").read_text(encoding="utf8")
        )
