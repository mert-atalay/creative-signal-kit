"""End-to-end checks use fictional inputs and never call a provider."""

import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import kit
from src.creative_signal.contracts import ROOT, read
from src.creative_signal.onboard import onboard
from src.creative_signal.workspace import load_workspace, drafting_context
from src.creative_signal.provider import annotate_unit
from src.creative_signal.metrics import analyze


class WorkspaceTests(TestCase):
    def setUp(self):
        self.tmp = Path(self.enterContext(TemporaryDirectory()))
        self.work = self.tmp / "studio"
        self.answers = read(ROOT / "examples/brand-session.json")
        onboard(self.work, self.answers)

    def call(self, *argv):
        return kit.execute(
            kit.parser().parse_args(["--workspace", str(self.work), *map(str, argv)])
        )

    def replace(self, name, **values):
        p = self.work / name
        o = read(p)
        o.update(values)
        p.write_text(kit.encoded(o), encoding="utf8")

    def prepare(self):
        self.batch = self.tmp / "batch.json"
        self.call(
            "prepare",
            "--media",
            ROOT / "examples/board/art/frame-0.webp",
            "--output",
            self.batch,
        )
        return read(self.batch)

    def test_status_uses_bound_configuration(self):
        result = self.call("status")
        self.assertEqual(
            result["focus"]["question"], self.answers["needs"]["first_visit"]
        )
        self.assertEqual(result["reporting"]["primary_metric"], "inquiries")
        self.assertIn("axes.need", result["benchmark_fields"])
        self.assertIn("axes.intended_audience", result["benchmark_fields"])
        self.assertFalse(result["approval"])
        self.assertFalse(result["network"])
        self.assertEqual(
            (ROOT / "examples/workspace.html").read_bytes(),
            (self.work / "index.html").read_bytes(),
        )
        with self.assertRaises(ValueError):
            self.call("--brand", self.work / "brand.json", "status")
        self.replace("workspace.json", workspace_id="different")
        with self.assertRaises(ValueError):
            self.call("status")

    def test_references_not_approvals(self):
        for k, v in [
            ("theme", "unknown"),
            ("audience", "unknown"),
            ("product", "Bearer private-text"),
            ("references", [self.answers["references"][0]] * 2),
            ("references", [dict(self.answers["references"][0], as_of="not-a-date")]),
        ]:
            with self.subTest(k=k), self.assertRaises(ValueError):
                onboard(self.tmp / "broken", {**self.answers, k: v})
            self.assertFalse((self.tmp / "broken").exists())
        self.assertFalse(read(self.work / "brand.json")["claims"])

    def test_current_workspace_flows_to_writing_but_not_internal_notes(self):
        msg = "Demonstrate a different first step."
        self.replace("workspace.json", message=msg)
        packet = self.tmp / "context.md"
        self.call("packet", "brief-synthesis", "--output", packet)
        with (
            patch.dict(os.environ, {"GEMINI_API_KEY": "fake-only"}),
            patch(
                "src.creative_signal.gemini.GeminiObserver.write", return_value="fake"
            ) as out,
        ):
            self.call(
                "write",
                "brief-synthesis",
                "--model",
                "mock",
                "--allow-upload",
                "--output",
                self.tmp / "brief.md",
            )
            prompt = out.call_args.kwargs["brief"]
            self.assertIn(prompt, packet.read_text())
            self.assertIn(msg, prompt)
            self.assertIn("first_time_visitors", prompt)
            self.assertIn("studio_orientation", prompt)
            self.assertNotIn(self.answers["manual_checks"][0], prompt)
            self.assertNotIn(self.answers["references"][0]["note"], prompt)
            self.assertNotIn("fake-only", prompt)

    def test_claim_handling(self):
        brand, tax, cfg, brief, _ = load_workspace(self.work)
        rec = dict(
            text="Example text.",
            locations=["harbour"],
            expires="2099-12-31",
            evidence_ref="doc",
        )
        brand["claims"] = {
            "old": dict(rec, expires="2000-02-01"),
            "other": dict(rec, locations=["elsewhere"]),
            "use": rec,
            "unselected": rec,
        }
        brief["copy"]["claim_refs"] = ["old", "other", "use"]
        self.assertFalse(drafting_context(cfg, brand, brief)["approved_wording"])
        brief["checks"]["claim_review"] = "confirmed"
        self.assertEqual(
            drafting_context(cfg, brand, brief)["approved_wording"],
            {"use": "Example text."},
        )

    def test_local_review(self):
        self.prepare()
        self.replace(
            "workspace.json",
            references=[
                dict(
                    self.answers["references"][0],
                    basis="conflict",
                    note="private conflicting note",
                )
            ],
        )
        result = self.call("review", self.batch)["results"][0]
        self.assertIn("source_conflict", [e["code"] for e in result["issues"]])
        self.assertIn("placeholder", [e["code"] for e in result["issues"]])
        self.assertIn(self.answers["manual_checks"][0], result["human_checks"])
        dest = self.tmp / "report.html"
        self.call("report", self.batch, "--output", dest)
        self.assertNotIn("private conflicting note", dest.read_text())
        self.assertIn("Brand checks for a person", dest.read_text())

    def test_visual_observer_receives_only_opted_in_complete_glossary(self):
        unit = read(ROOT / "examples/driftloom.json")["units"][0]
        brand = read(ROOT / "config/brand.example.json")
        brand["audience_labels"] = {"commuters": "通勤客", "existing_owners": "所有者"}
        brand["theme_labels"] = {"daily_carry": "النقل اليومي"}
        original = unit["vision"]
        with patch("src.creative_signal.provider.Observer") as client:
            client.observe.return_value = {
                k: original[k] for k in ("segments", "axes", "evidence")
            }
            for consent, labels in [
                (False, False),
                (True, False),
                (False, True),
                (True, True),
            ]:
                annotate_unit(
                    unit=unit,
                    brand=brand,
                    taxonomy=read(ROOT / "config/taxonomy.json"),
                    observer=client,
                    media=(b"fictional-pull",),
                    model_ref="synthetic",
                    prompt_version="local",
                    observed_at="2026-11-02T00:00:00Z",
                    locale="en",
                    processing_authorized=True,
                    share_glossary=consent,
                    share_labels=labels,
                )
                request = client.observe.call_args.kwargs["text"]
                for key in ("audience_labels", "theme_labels"):
                    self.assertEqual(request.get(key), brand[key] if labels else None)
                self.assertEqual(
                    request.get("need_definitions"), brand["needs"] if consent else None
                )
                self.assertFalse(
                    {"intent", "hypothesis", "manual_checks", "theme", "audience"}
                    & request.keys()
                )

    def test_reporting_follows_preferences_and_explicit_override(self):
        batch = self.prepare()
        unit = batch["units"][0]
        unit["status"] = "active"
        self.batch.write_text(kit.encoded(batch))
        path = self.tmp / "delivery.csv"
        original = (ROOT / "examples/delivery.csv").read_text().splitlines()
        path.write_text(
            original[0]
            + "\n"
            + original[1]
            .replace("demo,", "kilnleaf,")
            .replace(",control,", ",draft-a,")
            + "\n"
        )
        result = self.call("analyze", self.batch, path)
        self.assertEqual(result["split"], "need")
        self.assertEqual(
            result["scopes"][0]["groups"][0]["status"], "missing_annotation"
        )
        self.assertEqual(result["scopes"][0]["primary_result"]["value"], 4)
        self.assertEqual(
            self.call("analyze", self.batch, path, "--split", "format")["split"],
            "format",
        )
        out = self.tmp / "board.html"
        self.call("board", self.batch, path, "--output", out)
        html = out.read_text()
        self.assertIn('"sort":"leads"', html)
        self.assertNotIn(self.answers["voice_examples"][0], html)
        self.assertNotIn(self.answers["manual_checks"][0], html)

    def test_alignment_exceptions_are_scoped(self):
        from src.creative_signal.workspace import matching_guidance

        _, _, cfg, brief, _ = load_workspace(self.work)
        u = self.prepare()["units"][0]
        u["vision"] = {
            "axes": {
                "intended_audience": {"value": "returning_makers", "confidence": 0.95},
                "messaging_theme": {"value": "material_choices", "confidence": 0.95},
            }
        }
        issues, _ = matching_guidance(cfg, brief, u, 0.8)
        self.assertTrue(
            {"check_audience", "check_theme"} <= {i["code"] for i in issues}
        )
        u["location_id"] = "another"
        issues, checks = matching_guidance(cfg, brief, u, 0.8)
        self.assertFalse(checks)
        self.assertFalse(
            {"check_audience", "check_theme"} & {i["code"] for i in issues}
        )

    def test_drafts_and_untrusted_labels(self):
        demo = read(ROOT / "examples/driftloom.json")
        demo["units"][0]["status"] = "draft"
        demo["units"][2]["vision"]["axes"]["angle"]["confidence"] = 0.1
        out = analyze(demo, ROOT / "examples/delivery.csv", "angle", minimum=0.8)
        self.assertIn("draft_revision", str(out["scopes"][0]["groups"]))
        self.assertIn("unclear", str(out["scopes"][0]["groups"]))
        self.assertEqual(out["scopes"][0]["totals"]["impressions"], 56000)
