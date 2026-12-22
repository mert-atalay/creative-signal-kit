"""Exercise the browser/CLI handoff, actual Gemini request assembly and readiness."""

import json
from copy import deepcopy
from datetime import datetime
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import kit
from src.creative_signal import campaign, context, gemini
from src.creative_signal.contracts import ROOT, read
from src.creative_signal.onboard import onboard
from src.creative_signal.readiness import readiness_report
from src.creative_signal.workspace import load_workspace


class CampaignTests(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.home = self.root / "studio"
        self.no_calls = self.enterContext(
            patch.object(gemini, "_post", side_effect=AssertionError("Network"))
        )
        answers = read(ROOT / "examples/brand-session.json")
        onboard(self.home, answers)
        self.assertEqual(
            (self.home / "campaign.html").read_bytes(),
            (ROOT / "examples/campaign.html").read_bytes(),
        )
        self.brand, self.tax, self.cfg, self.brief, _ = load_workspace(self.home)
        self.media = [ROOT / f"examples/board/art/frame-{n}.webp" for n in (0, 4)]
        self.target = self.root / "pair"
        self.plan = dict(
            schema=campaign.VERSION,
            settings=campaign._settings(self.brand, self.tax, self.brief),
            locale="en",
            ads=[
                dict(
                    revision=rid,
                    concept=rid,
                    digest=sha256(path.read_bytes()).hexdigest(),
                    headline="Which part can you change?",
                    primary="Explore the studio.",
                    cta=self.brand["allowed_ctas"][0],
                    rights=True,
                    reviewed=False,
                    need=None,
                    hook=None,
                    confidence=None,
                    evidence="headline",
                )
                for rid, path in zip(["one", "two"], self.media, strict=True)
            ],
        )

    def pair(self):
        return campaign.first_campaign(
            self.brand,
            self.tax,
            self.cfg,
            self.brief,
            self.plan,
            self.media,
            self.target,
        )

    def test_same_photo_two_hooks_and_different_rights(self):
        self.media[1] = self.media[0]
        self.plan["ads"][1].update(
            digest=self.plan["ads"][0]["digest"], headline="Start here."
        )
        self.pair()
        self.assertEqual(
            (self.target / "review.html").read_text().count('"preview":"'), 2
        )
        self.target = self.root / "mixed"
        self.plan["ads"][1]["rights"] = False
        self.pair()
        self.assertEqual(
            (self.target / "review.html").read_text().count('"preview":"'), 1
        )

    def test_content_and_settings_bound_no_silent_approval(self):
        self.media.reverse()
        with self.assertRaisesRegex(ValueError, "differs"):
            self.pair()
        self.media.reverse()
        self.brand["voice"].append("Use active verbs.")
        with self.assertRaisesRegex(ValueError, "workspace changed"):
            self.pair()
        self.assertFalse(self.target.exists())

    def test_manual_labels_require_confidence_and_are_not_imputed(self):
        self.plan["ads"][0]["hook"] = "question"
        with self.assertRaisesRegex(ValueError, "confidence"):
            self.pair()
        self.plan["ads"][0]["confidence"] = 0.9
        self.pair()
        a, b = read(self.target / "draft.json")["units"]
        self.assertIsNone(b["vision"])
        self.assertEqual(a["vision"]["source"], "human")
        self.assertEqual(a["vision"]["axes"]["need"]["value"], "unclear")
        self.assertEqual(a["checks"]["claim_review"], "needs_review")
        self.assertIsNone(a["checks"]["mark"])

    def test_only_scope_changes_and_confirmation_binds_the_actual_units(self):
        self.pair()
        batch = read(self.target / "draft.json")
        dest = self.root / "verified.json"

        def verify(token=None, at="now"):
            return campaign.verify_inventory(
                self.brand, self.tax, batch, at, token, dest
            )

        with self.assertRaisesRegex(ValueError, "active or recent"):
            verify()
        for u in batch["units"]:
            u["status"] = "active"
            u["last_delivery"] = batch["as_of"][:10]
        with self.assertRaisesRegex(ValueError, "current UTC"):
            verify(at="2000-01-01T00:00:00Z")
        token = verify()["confirmation"]
        batch["units"][0]["copy"]["headline"] = "Another question?"
        with self.assertRaisesRegex(ValueError, "changed"):
            verify(token)
        self.assertFalse(dest.exists())
        receipt = verify(verify()["confirmation"])
        self.assertFalse(receipt["approval"])
        self.assertEqual(read(dest)["units"], batch["units"])
        self.assertTrue(read(dest)["inventory"]["scope_verified"])
        self.assertFalse(batch["inventory"]["complete"])

    def test_live_request_builder_loads_skill_and_strategy_without_brief_or_metrics(
        self,
    ):
        self.tax = read(ROOT / "config/strategy.json")
        self.plan["settings"] = campaign._settings(self.brand, self.tax, self.brief)
        self.pair()
        original = gemini._request
        bodies = []

        def spy(*args, **kwargs):
            body, wire = original(*args, **kwargs)
            bodies.append(json.loads(body))
            return body, wire

        with patch.object(gemini, "_request", spy):
            args = kit.parser().parse_args(
                [
                    "--brand",
                    str(self.home / "brand.json"),
                    "--taxonomy",
                    str(ROOT / "config/strategy.json"),
                    "tag-batch",
                    str(self.target / "draft.json"),
                    "--media",
                    *map(str, self.media),
                    "--model",
                    "gemini-example",
                    "--output",
                    str(self.root / "preview"),
                ]
            )
            preview = kit.execute(args)
        self.assertEqual(preview["planned_calls"], 2)
        self.assertEqual(preview["attempted"], 0)
        self.no_calls.assert_not_called()
        self.assertEqual(len(bodies), 2)
        instruction = bodies[0]["systemInstruction"]["parts"][0]["text"]
        self.assertIn(
            (ROOT / "skills/evidence-tagging/SKILL.md").read_text(encoding="utf8"),
            instruction,
        )
        self.assertIn("Use these field definitions", instruction)
        fields = json.loads(bodies[0]["contents"][0]["parts"][-1]["text"])
        self.assertTrue(
            {
                "intent",
                "objective",
                "performance",
                "needs",
                "brand",
                "host",
                "hypothesis",
            }.isdisjoint(fields)
        )
        self.assertNotIn(self.brief["intent"]["hypothesis"], instruction)


class ReadinessTests(TestCase):
    def test_scope_diagnostics_and_volume_mode(self):
        snap = deepcopy(read(ROOT / "examples/context/context.json"))
        u = next(r for r in snap["revisions"] if r["scopes"])
        snap["revisions"] = [u]
        u.update(rights="unknown", inventory_verified=False)
        snap.update(primary_metric="impressions")
        report = readiness_report(snap)
        self.assertTrue(report["reporting_only"])
        reasons = report["checks"][0]["reasons"]
        self.assertIn("Verify rights for every file.", reasons)
        self.assertTrue(any("verify-inventory" in r for r in reasons))
        day = datetime.fromisoformat(snap["as_of"]).date()
        self.assertFalse(context._eligible(u, u["scopes"][0], "impressions", day))
