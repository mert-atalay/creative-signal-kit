"""Round-trip a local review, mocked tag run and explicitly scoped market transfer."""

import io
import json
import os
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from src.creative_signal.contracts import ROOT, read
from src.creative_signal.first_run import first_ad
from src.creative_signal.onboard import onboard
from src.creative_signal.tag_batch import tag_batch
from src.creative_signal.watch import watch
from src.creative_signal.workspace import load_workspace
from tools import watch_from_vision as tool


def mock_tag():
    observation = read(ROOT / "examples/board/batch.json")["units"][0]["vision"]
    for e in observation["evidence"]:
        e["note"] = "Private evidence note"
        if e["source"] in ("headline", "primary"):  # They need the exact words.
            words = {"headline": "Private headline", "primary": "Private post"}
            e["note"] += f": “{words[e['source']]}”"
    observation["axes"]["hook_tactic"]["confidence"] = 0.2

    def named(tags):
        return [dict(name=k, **v) for k, v in tags.items()]

    fields = dict(
        axes=named(observation["axes"]),
        evidence=observation["evidence"],
        segments=[dict(s, tags=named(s["tags"])) for s in observation["segments"]],
    )
    parts = [{"text": json.dumps(fields)}]
    return json.dumps(
        {"candidates": [{"finishReason": "STOP", "content": {"parts": parts}}]}
    ).encode()


class WatchVisionTests(TestCase):
    def setUp(self):
        home = Path(self.enterContext(TemporaryDirectory()))
        self.src = home / "research"
        self.dst = home / "brand"
        self.batch = self.src / "tagged/batch.json"
        self.map = self.src / "map.json"
        self.out = home / "research-snapshots/run.json"
        for root, key in ((self.src, "outside-study"), (self.dst, "my-brand")):
            answers = read(ROOT / "examples/onboarding.json")
            baseline = read(ROOT / "config/brand.example.json")
            for k in ("themes", "audiences", "needs"):
                answers[k] = baseline[k]
            answers.update(workspace_id=key, need="routine", brand_name=key)
            onboard(root, answers)
        self.brand, self.tax, *_ = load_workspace(self.dst)
        source, tax, _, brief, _ = load_workspace(self.src)
        brief["copy"].update(headline="Private headline", primary="Private post")
        photo = ROOT / "examples/board/art/frame-0.webp"
        first_ad(source, tax, brief, photo, self.src / "first", True)
        files = (
            source,
            tax,
            read(self.src / "first/draft.json"),
            [photo],
            "mock-vision",
            self.batch.parent,
        )
        plan = tag_batch(*files)
        with (
            patch("src.creative_signal.gemini._post", return_value=mock_tag()),
            patch.dict(os.environ, {"GEMINI_API_KEY": "offline"}),
        ):
            run = tag_batch(*files, allow_upload=True, confirm=plan["confirmation"])
        self.assertEqual(run["status"], "complete")
        self.mapping = {
            "schema": "creative-signal/research-review-v1",
            "research_id": "outside-study",
            "workspace_id": "my-brand",
            "competitor": "rival",
            "entries": [
                {
                    "revision_id": "draft-a",
                    "ad_alias": "ref-one",
                    "evidence_ref": "observation-a",
                    "rights_ref": "private-permission",
                    "state": "unknown",
                    "status_ref": None,
                    "fields": ["need", "framing", "hook_tactic"],
                }
            ],
        }
        template = (
            (ROOT / "docs/watch-from-vision.md")
            .read_text(encoding="utf8")
            .split("```json")[1]
            .split("```")[0]
        )
        self.assertEqual(self.mapping, json.loads(template))
        self.entry = self.mapping["entries"][0]
        self.args = [
            "--research",
            str(self.src),
            "--workspace",
            str(self.dst),
            "--batch",
            str(self.batch),
            "--mapping",
            str(self.map),
            "--competitor",
            "rival",
            "--country",
            "FR",
            "--scope-key",
            "fr-handles",
            "--source",
            "approved_export",
            "--observed-on",
            "2026-05-02",
            "--output",
            str(self.out),
        ]
        self.network = self.enterContext(patch("http.client.HTTPSConnection"))

    def invoke(self, *extras, fail=False):
        self.map.write_text(json.dumps(self.mapping), encoding="utf8")
        log = io.StringIO()
        with redirect_stdout(log), redirect_stderr(log):
            code = tool.main([*self.args, *extras])
        self.network.assert_not_called()
        self.assertEqual(code, 2 if fail else 0, log.getvalue()[:150])
        content = log.getvalue() + (
            self.out.read_text(encoding="utf8") if self.out.exists() else ""
        )
        for private in [
            "Private post",
            "Private headline",
            "Private evidence note",
            "private-permission",
            "draft-a",
            "frame-0",
            "outside-study",
            str(self.src),
            "sha256",
            "vectors",
            "hypothesis",
            "mock-vision",
        ]:
            self.assertNotIn(private, content)
        if not fail:
            return json.loads(log.getvalue())

    def test_preview_is_local_and_only_transfers_selected_supported_fields(self):
        preview = self.invoke()
        self.assertFalse(preview["saved"])
        self.assertFalse(self.out.exists())
        self.assertEqual(preview["withheld"], 1)
        self.assertEqual(preview["labels"], 2)
        self.invoke("--confirm", preview["confirmation"], fail=True)
        self.invoke("--reviewed", fail=True)
        self.assertFalse(self.out.exists())
        self.invoke("--reviewed", "--confirm", preview["confirmation"])
        self.assertEqual(read(self.out), preview["preview"])
        stream = watch(self.brand, self.tax, [self.out])["streams"][0]
        self.assertFalse(stream["complete"])
        self.assertFalse(stream["mix"])
        ad = stream["rows"][0]
        self.assertEqual(ad["state"], "unknown")
        self.assertEqual(ad["basis"], "reviewed_vision")
        self.assertEqual(ad["evidence_ref"], "observation-a")
        self.assertEqual(ad["tags"], {"framing": "wide", "need": "routine"})
        self.invoke("--reviewed", "--confirm", preview["confirmation"], fail=True)

    def test_separate_status_source_and_binding(self):
        code = self.invoke()["confirmation"]
        self.entry["state"] = "active"
        self.invoke(fail=True)
        self.entry["status_ref"] = "private-status"
        self.invoke("--reviewed", "--confirm", code, fail=True)
        self.invoke("--reviewed", "--confirm", self.invoke()["confirmation"])
        stream = watch(self.brand, self.tax, [self.out])["streams"][0]
        self.assertEqual(stream["active_count"], 1)
        self.assertNotIn("private-status", self.out.read_text(encoding="utf8"))

    def test_inputs_cannot_overlap_or_be_demo(self):
        self.invoke("--workspace", str(self.src), fail=True)
        self.invoke("--output", str(self.src / "wrong.json"), fail=True)
        self.invoke("--output", str(self.dst / "wrong.json"), fail=True)
        self.invoke("--source", "public_site", "--observed-on", "2099-01-01", fail=True)
        self.invoke("--country", "ca", fail=True)
        self.invoke("--competitor", "another", fail=True)
        self.invoke("--scope-key", "page-987654321", fail=True)
        p = self.dst / "brand.json"
        doc = read(p)
        doc["needs"]["routine"] = "A different definition"
        p.write_text(json.dumps(doc), encoding="utf8")
        self.invoke(fail=True)
        self.assertFalse(self.out.exists())

    def test_zero_supported_labels_and_higher_target_floor(self):
        p = self.dst / "brand.json"
        doc = read(p)
        doc["policy"]["minimum_confidence"] = 1
        p.write_text(json.dumps(doc), encoding="utf8")
        info = self.invoke()
        self.assertEqual(info["unlabelled"], 1)
        self.assertEqual(info["withheld"], 3)
        self.assertEqual(info["preview"]["captures"][0]["ads"][0]["tags"], {})

    def test_no_free_text_or_alias_injection(self):
        for field, value in [
            ("note", "Private evidence note"),
            ("ad_alias", "draft-a"),
            ("fields", ["headline"]),
            ("fields", ["need", "need"]),
            ("rights_ref", ""),
            ("evidence_ref", "page-12345678"),
            ("status_ref", "checked"),
        ]:
            with self.subTest(field=field), patch.dict(self.entry, {field: value}):
                self.invoke(fail=True)
        self.mapping["entries"] *= 2
        self.invoke(fail=True)

    def test_ineligible_source_rights_or_delivery_rejected(self):
        baseline = read(self.batch)
        for change in ("rights", "incomplete", "campaign", "mixed"):
            data = read(self.batch)
            unit = data["units"][0]
            if change == "rights":
                unit["checks"]["rights"] = "unknown"
            if change == "incomplete":
                unit["vision"] = None
            if change == "campaign":
                unit["status"] = "active"
            if change == "mixed":
                unit["vision"]["source"] = "synthetic"
            self.batch.write_text(json.dumps(data), encoding="utf8")
            self.invoke(fail=True)
            self.batch.write_text(json.dumps(baseline), encoding="utf8")

    def test_incompatible_receipt_cannot_be_reused(self):
        receipt = self.batch.with_name("receipt.json")
        data = read(receipt)
        data["model"] = "new-model"
        receipt.write_text(json.dumps(data), encoding="utf8")
        self.invoke(fail=True)

    def test_receipt_required_and_limited_to_the_right_files(self):
        p = self.batch.with_name("receipt.json")
        data = read(p)
        data["revisions"][0]["parts"][0]["sha256"] = "a" * 64
        p.write_text(json.dumps(data), encoding="utf8")
        self.invoke(fail=True)
        p.unlink()
        self.invoke(fail=True)
        self.assertFalse(self.out.exists())
