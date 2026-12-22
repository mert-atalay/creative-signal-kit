"""Mock every provider call. The source files and case labels are fictional."""

import json
import os
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from src.creative_signal import gemini
from src.creative_signal.contracts import ROOT, read
from src.creative_signal.tag_batch import MAX_CALLS, tag_batch


def reply(vision):
    def rows(tags):
        return [dict(name=key, **item) for key, item in tags.items()]

    wire = dict(
        axes=rows(vision["axes"]),
        evidence=vision["evidence"],
        segments=[dict(s, tags=rows(s["tags"])) for s in vision["segments"]],
    )
    result = dict(finishReason="STOP", content={"parts": [{"text": json.dumps(wire)}]})
    return json.dumps({"candidates": [result]}).encode()


class PortfolioTests(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.folder = self.root / "results"
        self.brand = read(ROOT / "config/brand.example.json")
        self.tax = read(ROOT / "config/taxonomy.json")
        self.batch = read(ROOT / "examples/board/batch.json")
        self.units = self.batch["units"]
        self.observations = [u.pop("vision") for u in self.units]
        for u in self.units:
            u["vision"] = None
        self.media = sorted((ROOT / "examples/board/art").glob("*.webp"))
        self.post = self.enterContext(patch.object(gemini, "_post"))
        self.enterContext(patch.dict(os.environ, {"GEMINI_API_KEY": "fake-token"}))

    def run_batch(self, **kwargs):
        return tag_batch(
            self.brand,
            self.tax,
            self.batch,
            self.media,
            "gemini-test.0",
            self.folder,
            **kwargs,
        )

    def test_prompt_and_optional_glossary_are_bound_to_confirmation(self):
        default = self.run_batch(revisions=["field"])
        detailed = self.run_batch(revisions=["field"], share_glossary=True)
        self.assertNotEqual(default["requests"], detailed["requests"])
        self.assertFalse(default["share_glossary"])
        self.assertTrue(detailed["share_glossary"])
        with self.assertRaises(ValueError):
            self.run_batch(
                revisions=["field"],
                share_glossary=True,
                confirm=default["confirmation"],
                allow_upload=True,
            )
        self.post.assert_not_called()

    def test_preview_reports_exact_matches_without_paths_content_or_network(self):
        self.units[0]["checks"]["rights"] = "restricted"
        self.units[1]["checks"]["rights"] = "unknown"
        self.units[2]["vision"] = self.observations[2]
        self.units[3]["completeness"] = "partial"
        self.media.pop()
        with patch.dict(os.environ, {}, clear=True):
            result = self.run_batch()
        self.assertEqual(
            [r["state"] for r in result["revisions"]],
            [
                "rights_unresolved",
                "rights_unresolved",
                "already_tagged",
                "incomplete_revision",
                "eligible",
                "missing_media",
            ],
        )
        self.assertEqual((result["planned_calls"], result["skipped"]), (1, 5))
        self.assertFalse(result["network"] or self.folder.exists())
        self.assertFalse(result["revisions"][-1]["parts"][0]["matched"])
        self.assertEqual(list(result["requests"]), ["detail"])
        text = json.dumps(result)
        for marker in (
            "The everyday carry",
            "Change the pull",
            "frame-0.webp",
            "base64",
            "fake-token",
        ):
            self.assertNotIn(marker, text)
        self.post.assert_not_called()

    def test_real_request_constructor_and_authorized_subset_only(self):
        self.units[1]["checks"]["rights"] = "restricted"
        self.units[2]["vision"] = self.observations[2]
        original = deepcopy(self.batch)
        chosen = ["field", "bike", "pull", "pack"]
        preview = self.run_batch(revisions=chosen)
        self.media.reverse()
        self.post.side_effect = [reply(self.observations[i]) for i in (0, 3)]
        result = self.run_batch(
            revisions=chosen, allow_upload=True, confirm=preview["confirmation"]
        )
        self.assertEqual(result["completed"], ["field", "pack"])
        self.assertEqual(result["attempted"], 2)
        self.assertEqual(
            result["token_usage"],
            {"status": "unreported", "reported_calls": 0, "counts": {}},
        )
        self.assertEqual(result, read(self.folder / "receipt.json"))
        self.assertEqual(self.batch, original)
        saved = read(self.folder / "batch.json")["units"]
        self.assertEqual(saved[1:3], self.units[1:3])
        self.assertEqual(saved[4:], self.units[4:])
        for i, key in enumerate(("field", "pack")):
            model, body = self.post.call_args_list[i].args
            self.assertEqual(model, "gemini-test.0")
            self.assertEqual(sha256(body).hexdigest(), preview["requests"][key])
        self.assertEqual(
            saved[0]["vision"]["model_ref"], gemini.model_ref("gemini-test.0")
        )
        self.assertEqual(saved[0]["vision"]["model_ref"], result["model_ref"])
        self.assertEqual(saved[0]["vision"]["prompt_version"], result["prompt_version"])
        self.assertEqual(result["definitions"], "angle")
        with self.assertRaisesRegex(ValueError, "fresh output"):
            self.run_batch(
                revisions=chosen, allow_upload=True, confirm=preview["confirmation"]
            )
        self.assertEqual(self.post.call_count, 2)

    def test_partial_token_receipt_preserves_missing_and_excludes_provider_body(self):
        selected = ["field", "bike"]
        code = self.run_batch(revisions=selected)["confirmation"]
        first = json.loads(reply(self.observations[0]))
        first["usageMetadata"] = {
            "totalTokenCount": 25,
            "promptTokenCount": 20,
            "candidatesTokenCount": 5,
            "thoughtsTokenCount": 0,
            "cachedContentTokenCount": True,
            "toolUsePromptTokenCount": -1,
            "unrecognized": "private",
        }
        self.post.side_effect = [
            json.dumps(first).encode(),
            reply(self.observations[1]),
        ]
        result = self.run_batch(revisions=selected, allow_upload=True, confirm=code)
        self.assertTrue(result["valid"])
        self.assertEqual(
            result["token_usage"],
            {
                "status": "partial",
                "reported_calls": 1,
                "counts": {
                    k: {"sum": n, "calls": 1}
                    for k, n in [
                        ("totalTokenCount", 25),
                        ("promptTokenCount", 20),
                        ("candidatesTokenCount", 5),
                        ("thoughtsTokenCount", 0),
                    ]
                },
            },
        )
        self.assertEqual(result, read(self.folder / "receipt.json"))
        self.assertNotIn("private", json.dumps(result))

    def test_count_reported_usage_across_calls(self):
        selected = ["field", "bike"]
        code = self.run_batch(revisions=selected)["confirmation"]
        samples = []
        for i in (0, 1):
            response = json.loads(reply(self.observations[i]))
            response["usageMetadata"] = {
                "totalTokenCount": 27 + i,
                "promptTokenCount": 20 + i,
                "candidatesTokenCount": 7,
            }
            samples.append(json.dumps(response).encode())
        self.post.side_effect = samples
        result = self.run_batch(revisions=selected, allow_upload=True, confirm=code)[
            "token_usage"
        ]
        self.assertEqual(result["status"], "complete")
        self.assertEqual(result["counts"]["totalTokenCount"], {"sum": 55, "calls": 2})
        self.assertNotIn("thoughtsTokenCount", result["counts"])

    def test_partial_token_receipt_records_rejected_output_without_retry(self):
        code = self.run_batch()["confirmation"]
        self.post.side_effect = [
            reply(self.observations[0]),
            b'{"candidates":[],"usageMetadata":{"totalTokenCount":14}}',
        ]
        result = self.run_batch(allow_upload=True, confirm=code)
        self.assertFalse(result["valid"])
        self.assertEqual(result["attempted"], 2)
        self.assertEqual(
            result["token_usage"],
            {
                "status": "partial",
                "reported_calls": 1,
                "counts": {"totalTokenCount": {"sum": 14, "calls": 1}},
            },
        )

    def test_all_requests_checked_before_first_call(self):
        preview = self.run_batch()
        self.units[-1]["parts"][0]["width"] += 1
        with self.assertRaisesRegex(ValueError, "dimensions"):
            self.run_batch(allow_upload=True, confirm=preview["confirmation"])
        self.post.assert_not_called()
        self.assertFalse(self.folder.exists())

    def test_selection_and_confirmation_guards(self):
        preview = self.run_batch()
        code = preview["confirmation"]
        for args in (
            {"confirm": code},
            {"allow_upload": True},
            {"revisions": ["unknown"]},
            {"revisions": ["field", "field"]},
            {"confirm": code, "allow_upload": True, "locale": "fr"},
            {"confirm": code, "allow_upload": True, "revisions": ["field"]},
        ):
            with self.subTest(args=args), self.assertRaises(ValueError):
                self.run_batch(**args)
        with (
            patch.dict(os.environ, {}, clear=True),
            self.assertRaisesRegex(ValueError, "GEMINI_API_KEY"),
        ):
            self.run_batch(allow_upload=True, confirm=code)
        self.units[0]["copy"]["headline"] = "Different"
        with self.assertRaisesRegex(ValueError, "Preview again"):
            self.run_batch(allow_upload=True, confirm=code)
        self.assertFalse(self.folder.exists())
        self.post.assert_not_called()

    def test_call_limit_and_empty_sets_never_authorize(self):
        self.units[:] = [
            dict(self.units[0], revision_id=f"field-{i}") for i in range(MAX_CALLS + 1)
        ]
        self.assertNotIn("confirmation", self.run_batch())
        self.assertIn("confirmation", self.run_batch(revisions=["field-0"]))
        self.media.pop(0)
        self.assertNotIn("confirmation", self.run_batch())
        self.post.assert_not_called()

    def test_stop_after_first_remote_failure_and_resume_from_current_batch(self):
        self.post.side_effect = [
            reply(self.observations[0]),
            ValueError("private body"),
        ]
        code = self.run_batch()["confirmation"]
        result = self.run_batch(allow_upload=True, confirm=code)
        self.assertFalse(result["valid"])
        self.assertEqual(result["completed"], ["field"])
        self.assertEqual(result["failed"], "bike")
        self.assertEqual(self.post.call_count, 2)
        self.assertNotIn("private body", json.dumps(result))
        self.assertEqual(result, read(self.folder / "receipt.json"))
        self.batch = read(self.folder / "batch.json")
        self.folder = self.root / "retry"
        plan = self.run_batch()
        self.assertEqual(plan["planned_calls"], 5)
        self.assertEqual(plan["revisions"][0]["state"], "already_tagged")
        self.assertNotEqual(code, plan["confirmation"])

    def test_change_after_confirmation_cannot_upload_new_bytes(self):
        second = self.root / "different.webp"
        second.write_bytes(self.media[1].read_bytes())
        self.media[1] = second

        def replace_second(model, body):
            second.write_bytes(b"never send this")
            return reply(self.observations[0])

        self.post.side_effect = replace_second
        code = self.run_batch()["confirmation"]
        result = self.run_batch(allow_upload=True, confirm=code)
        self.assertEqual(self.post.call_count, 1)
        self.assertEqual(result["attempted"], 1)
        self.assertEqual(result["failed"], "bike")
        self.assertEqual(result["completed"], ["field"])
        self.assertIsNone(read(self.folder / "batch.json")["units"][1]["vision"])
