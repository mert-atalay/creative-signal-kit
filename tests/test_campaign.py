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
from src.creative_signal import campaign, chat_labels, context, gemini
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
        self.brand["needs"]["parking"] = "Where do I park?"
        with self.assertRaisesRegex(ValueError, "other brand settings"):
            self.pair()
        self.assertFalse(self.target.exists())

    def test_colours_voice_and_names_can_change_after_the_form(self):
        """The start page suggests adding colours. That can't cost anyone their file."""
        self.brand["voice"].append("Use active verbs.")
        self.brand["palette"] = ["#112233"]
        self.brand["theme_labels"] = {self.brand["themes"][0]: "Another name"}
        self.pair()
        self.assertTrue((self.target / "draft.json").is_file())

    def test_a_form_from_an_earlier_version_still_works(self):
        everything = json.dumps([self.brand, self.tax, self.brief], sort_keys=True)
        self.plan["settings"] = sha256(everything.encode()).hexdigest()
        self.pair()
        self.assertTrue((self.target / "draft.json").is_file())

    def test_a_file_from_another_brand_says_so_first(self):
        """The sample form has a made-up brand, so its buttons can be missing here."""
        self.plan["settings"] = "0" * 64
        self.plan["ads"][0]["cta"] = "A button of the other brand"
        with self.assertRaisesRegex(ValueError, "other brand settings"):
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

    def chat(self, **changes):
        label = {
            "value": "question",
            "said": "Question",
            "sure": 90,
            "where": 'Headline: "Which part can you change?"',
            "from": ["headline"],
            "picked": False,
        }
        return {
            "model": "chat-chatgpt",
            "checked": False,
            "labels": {"hook_tactic": {**label, **changes}},
        }

    def test_a_chats_answer_becomes_the_ads_labels(self):
        self.plan["ads"][0]["chat"] = self.chat()
        self.plan["ads"][1]["chat"] = None
        self.pair()
        batch = read(self.target / "draft.json")
        a, b = batch["units"]
        self.assertEqual(
            [a["vision"][k] for k in ("source", "model_ref", "observed_at", "locale")],
            ["model", "chat-chatgpt", batch["as_of"], "en"],
        )
        self.assertEqual(a["vision"]["axes"]["hook_tactic"]["value"], "question")
        self.assertEqual(a["vision"]["axes"]["need"]["value"], "unclear")
        self.assertIsNone(b["vision"])
        # Knowing what a chat saw approves nothing.
        self.assertEqual(a["checks"]["claim_review"], "needs_review")
        self.assertIn("chat-chatgpt", (self.target / "review.html").read_text("utf8"))
        # Gemini would only be asked about the other ad.
        args = kit.parser().parse_args(
            ["--workspace", str(self.home), "tag-batch"]
            + [str(self.target / "draft.json"), "--model", "gemini-example", "--media"]
            + [*map(str, self.media), "--output", str(self.root / "preview")]
        )
        preview = kit.execute(args)
        self.assertEqual(preview["planned_calls"], 1)
        self.assertIn("already_tagged", json.dumps(preview))
        self.no_calls.assert_not_called()

    def test_an_ad_has_one_set_of_labels(self):
        self.plan["ads"][0].update(hook="question", confidence=0.9, chat=self.chat())
        with self.assertRaisesRegex(ValueError, "by hand or with a chat"):
            self.pair()
        self.assertFalse(self.target.exists())

    def test_a_chat_label_outside_the_workspace_is_refused(self):
        for changes, problem in (
            ({"value": "made_up"}, "value isn't one of the choices"),
            ({"from": ["somewhere"]}, "from 1 isn't one of the choices"),
            ({"sure": "90%"}, "sure should be a number or null"),
        ):
            self.plan["ads"][0]["chat"] = self.chat(**changes)
            with self.subTest(changes), self.assertRaisesRegex(ValueError, problem):
                self.pair()
        self.plan["ads"][0]["chat"] = {**self.chat(), "model": "gemini-example"}
        with self.assertRaisesRegex(ValueError, "model isn't one of the choices"):
            self.pair()
        self.assertFalse(self.target.exists())

    def test_the_form_carries_its_own_prompt_and_reader(self):
        page = (self.home / "campaign.html").read_text(encoding="utf8")
        settings = page.partition('id="settings">')[2].partition("</script>")[0]
        settings = json.loads(settings)
        self.assertEqual(settings["prompt"], chat_labels.prompt(self.brand, self.tax))
        self.assertEqual(
            settings["questions"], chat_labels.questions(self.brand, self.tax)
        )
        self.assertEqual(settings["floor"], self.brand["policy"]["minimum_confidence"])
        self.assertEqual(dict(settings["chats"]), chat_labels.CHATS)
        reader = (ROOT / "src/creative_signal/chat_labels.js").read_text("utf8")
        self.assertIn(reader.strip(), page)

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
        skill = (ROOT / "skills/evidence-tagging/SKILL.md").read_text(encoding="utf8")
        looking, saving = skill.split("## Save the labels")
        # Gemini gets the rules for looking. Saving files is for an assistant.
        self.assertIn(looking.strip(), instruction)
        self.assertNotIn(saving.strip().splitlines()[0], instruction)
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
        self.assertIn("Confirm the rights for every picture or video.", reasons)
        self.assertTrue(any("verify-inventory" in r for r in reasons))
        day = datetime.fromisoformat(snap["as_of"]).date()
        self.assertFalse(context._eligible(u, u["scopes"][0], "impressions", day))

    def test_an_ad_that_only_needs_time_has_nothing_to_do(self):
        snap = deepcopy(read(ROOT / "examples/context/context.json"))
        u = next(r for r in snap["revisions"] if r["scopes"])
        snap["revisions"] = [u]
        scope = u["scopes"][0]
        day = datetime.fromisoformat(snap["as_of"]).date()
        ready = readiness_report(snap)["checks"][0]
        self.assertEqual(ready["waiting"], [])
        scope["totals"].update(days=3, impressions=420)
        row = readiness_report(snap)["checks"][0]
        self.assertEqual(row["reasons"], [])
        self.assertEqual(
            row["waiting"],
            ["3 of 7 required days reported.", "420 of 1,000 required impressions."],
        )
        self.assertFalse(context._eligible(u, scope, "outbound_ctr_pct", day))
        # No inquiry yet means there is no cost for each yet. That needs time, too.
        snap["primary_metric"] = "cost_per_inquiry"
        for inquiries, cost in ((4, 330.05), (0, None)):
            scope["totals"].update(inquiries=inquiries, cost_per_inquiry=cost)
            row = readiness_report(snap)["checks"][0]
            self.assertEqual(row["reasons"], [])
            self.assertIn(f"{inquiries} of 10 required inquiries.", row["waiting"])
        scope["totals"]["inquiries"] = None
        row = readiness_report(snap)["checks"][0]
        self.assertEqual(
            row["reasons"],
            ["Cost per inquiry is unavailable. Check the underlying counts."],
        )
        # The same gap in an ad that ended won't close by itself.
        for status, ended in (("active", False), ("recent", True)):
            u["status"] = status
            row = readiness_report(snap)["checks"][0]
            self.assertEqual(row["ended"], ended)
            self.assertIn("3 of 7 required days reported.", row["waiting"])
        # An ad without results yet has one task, and no numbers to wait for.
        u["scopes"] = []
        row = readiness_report(snap)["checks"][0]
        self.assertEqual(row["reasons"], ["Match daily results to this ad version."])
        self.assertEqual(row["waiting"], [])

    def test_a_tie_is_nothing_to_fix(self):
        snap = deepcopy(read(ROOT / "examples/context/context.json"))
        u = next(r for r in snap["revisions"] if r["scopes"])
        other = deepcopy(u)
        other.update(revision_id="other", concept_id="another-idea")
        snap["revisions"] = [u, other]
        for row in readiness_report(snap)["checks"]:
            self.assertEqual(row["reasons"], [])
            self.assertEqual(
                row["waiting"],
                ["The measured values are tied. There is no stronger reference."],
            )
