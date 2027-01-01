"""Fictional CLI and cold hosted acceptance of an explicitly split reader."""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import kit

from integrations.hosted import example, prepare
from src.creative_signal import studio_cloud as cloud, settlement
from src.creative_signal.contracts import ROOT, read
from src.creative_signal.onboard import onboard
from src.creative_signal.operations import Ledger, decode, encode

LITE = "gemini-3.1-flash-lite"
PRIMARY = "gemini-3.8-flash"
STEPS = {"opening", "reading", "label-left", "label-right"}


class Compact(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.ws = self.base / "demo"
        self.src = ROOT / "examples/pair"
        onboard(self.ws, read(ROOT / "examples/onboarding.json"))
        self.enterContext(
            patch.object(cloud, "now", return_value="2026-12-28T01:00:00+00:00")
        )
        self.enterContext(patch.object(cloud, "access", return_value=b"fiction"))
        self.seen = []
        self.fake = example.synthetic

        def reply(host, path, body, token, project):
            result = self.fake(host, path, body, token, project)
            if "generationConfig" in body:
                model = path.split("/models/")[1].split(":")[0]
                self.assertIn(model, (LITE, PRIMARY))
                self.assertTrue(path.endswith(":generateContent"))
                config = body["generationConfig"]
                self.assertNotIn("temperature", config)
                self.assertEqual(
                    config["thinkingConfig"]["thinkingLevel"],
                    "MINIMAL" if model == LITE else "LOW",
                )
                self.assertEqual(config["mediaResolution"], "MEDIA_RESOLUTION_MEDIUM")
                self.assertEqual(config["maxOutputTokens"], 2100)
                self.seen.append(model)
                result["modelVersion"] = model
            return result

        self.post = self.enterContext(patch.object(cloud, "post", side_effect=reply))
        self.enterContext(patch.object(example, "synthetic", side_effect=reply))
        self.call(
            "init",
            "--adviser",
            "none",
            "--configuration",
            "fiction",
            "--project",
            "studio-example",
            "--service-account",
            "review-worker",
            "--limit-usd",
            "5",
            "--metering",
            "verified",
        )

    def call(self, *args):
        return kit.execute(
            kit.parser().parse_args(["--workspace", str(self.ws), "harness", *args])
        )

    def options(self, name):
        return [
            str(self.src),
            "warm.png",
            "dry.png",
            "--permission",
            "yes",
            "--intent",
            name,
        ]

    def local(self, name, compact=True):
        args = (
            self.options(name)
            + ["--advanced", "--evidence-first"]
            + (["--compact-reader"] if compact else [])
        )
        view = self.call("preview", *args)
        self.assertEqual(LITE in view["provider"]["models"], compact)
        self.assertEqual(view["maximum_calls"], 12)
        job = self.call(
            "enqueue", *args, "--confirm", view["confirm"], "--allow-upload"
        )
        row = self.call("resume", job["run"], "--allow-upload")
        self.assertEqual(row["state"], "completed")
        return self.call("budget", job["run"])

    def test_explicit_option_and_stale_approval(self):
        args = self.options("trial")
        for mode in ([], ["--advanced"], ["--evidence-first"]):
            with self.assertRaises(ValueError):
                self.call("preview", *args, *mode, "--compact-reader")
        args += ["--advanced", "--evidence-first"]
        default = self.call("preview", *args)
        with self.assertRaises(ValueError):
            self.call(
                "enqueue",
                *args,
                "--compact-reader",
                "--allow-upload",
                "--confirm",
                default["confirm"],
            )
        self.post.assert_not_called()

    def test_cli_pinned_routes_and_model_partition(self):
        full = self.local("standard", False)
        self.assertEqual(self.seen, [PRIMARY] * 6)
        self.seen.clear()
        mixed = self.local("compact")
        self.assertEqual(self.seen, [PRIMARY] * 2 + [LITE] * 4)
        # Each synthetic response has 500 input and 130 output tokens.
        # Six embeddings are unchanged. Four generative steps use the compact rate.
        self.assertEqual(full["reserved_usd"], 0.012138)
        self.assertEqual(mixed["reserved_usd"], 0.005954)
        lite = [s for s in mixed["steps"] if s.get("model") == LITE]
        self.assertEqual({s["step"] for s in lite}, STEPS)
        self.assertTrue(
            all(
                s["rate_model"] == LITE
                and s["estimate_basis"] == "model_rate"
                and s["calculation"] == [[500, 0.275], [130, 1.65]]
                and s["amount_microusd"] == 352
                for s in lite
            )
        )
        self.seen.clear()
        repeat = self.local("again")
        self.assertEqual(self.seen, [LITE, LITE])
        self.assertEqual(len(repeat["steps"]), 8)

    def test_only_the_four_compact_steps_reserve_less(self):
        args = self.options("prices") + ["--advanced", "--evidence-first"]
        full = self.call("preview", *args)
        lite = self.call("preview", *args, "--compact-reader")
        self.assertEqual(full["limit_usd"], 0.348)
        self.assertEqual(lite["limit_usd"], 0.178)
        self.assertEqual(lite["maximum_calls"], full["maximum_calls"])
        self.assertEqual(lite["provider"]["readers"]["first-left"], PRIMARY)
        self.assertEqual(lite["provider"]["readers"]["label-left"], LITE)
        self.assertIn("Flash-Lite", lite["provider"]["estimate_basis"])
        self.assertNotEqual(lite["confirm"], full["confirm"])
        self.post.assert_not_called()

    def test_usage_and_ceiling_use_the_same_model(self):
        body = {"generationConfig": {"maxOutputTokens": 2100}}
        self.assertLess(cloud.bound(body, LITE), cloud.bound(body, PRIMARY))
        raw = dict(
            modelVersion=LITE,
            usageMetadata=dict(
                promptTokenCount=500,
                candidatesTokenCount=100,
                thoughtsTokenCount=30,
                totalTokenCount=630,
            ),
        )
        self.assertTrue(cloud.within_reserve(raw, LITE, 352))
        self.assertFalse(cloud.within_reserve(raw, LITE, 351))
        self.assertFalse(cloud.within_reserve(raw, PRIMARY, 352))
        self.assertEqual(
            settlement._estimate("opening", LITE, raw, 352)["amount_microusd"], 352
        )
        self.assertIsNone(settlement._estimate("first-left", LITE, raw, 352))
        self.assertIsNone(settlement._estimate("reading", LITE, {}, 11000))
        self.assertIsNone(
            settlement._estimate(
                "reading", LITE, dict(raw, modelVersion=PRIMARY), 11000
            )
        )

    def test_fractional_input_rates_do_not_add_a_phantom_microdollar(self):
        # With binary floats the exact 99 can become 99.00000000000001.
        raw = dict(
            modelVersion=LITE,
            usageMetadata=dict(
                promptTokenCount=252, candidatesTokenCount=18, totalTokenCount=270
            ),
        )
        self.assertTrue(cloud.within_reserve(raw, LITE, 99))
        self.assertFalse(cloud.within_reserve(raw, LITE, 98))
        item = settlement._estimate("label-left", LITE, raw, 99)
        self.assertEqual(item["amount_microusd"], 99)

    def test_no_model_substitution_before_dispatch(self):
        args = self.options("wrong-reader") + [
            "--advanced",
            "--evidence-first",
            "--compact-reader",
            "--judge",
        ]
        preview = self.call("preview", *args)
        run = self.call(
            "enqueue", *args, "--confirm", preview["confirm"], "--allow-upload"
        )["run"]
        log = Ledger(self.ws)
        worker = cloud.Cloud(log, run, log.claim(run), lambda: None)
        with (
            patch.object(log, "effect") as attempt,
            patch.object(cloud, "bound", return_value=1),
        ):
            for step, model in (
                ("left-message", PRIMARY),
                ("left-visual", cloud.DECISION),
                ("opinion", cloud.EMBED),
                ("right-joint", LITE),
                ("first-left", LITE),
                ("reading", PRIMARY),
                ("unknown-step", PRIMARY),
            ):
                with self.subTest(step=step), self.assertRaises(ValueError):
                    worker.dispatch(step, {}, model)
            attempt.assert_not_called()
        self.post.assert_not_called()

    def test_price_review_does_not_renew_existing_permission(self):
        old = dict(Ledger(self.ws).profile, expires="2027-01-31T00:00:00+00:00")
        with patch.object(cloud, "now", return_value=old["expires"]):
            with self.assertRaises(ValueError):
                cloud.scope(old)
            self.assertGreater(cloud.VALID_UNTIL, old["expires"])
            cloud.scope(dict(old, expires=cloud.VALID_UNTIL))
        with patch.object(cloud, "now", return_value=cloud.VALID_UNTIL):
            with self.assertRaises(ValueError):
                cloud.scope(dict(old, expires=cloud.VALID_UNTIL))
            self.assertEqual(cloud.limits(old, False, False, False), {})
        self.post.assert_not_called()

    def test_hosted_grant_binds_model_choice(self):
        system = example.site(self.base / "service", metering="verified")
        files = prepare.pair(
            self.src,
            "warm.png",
            "dry.png",
            "compact",
            system.binding,
            evidence_first=True,
            compact_reader=True,
        )
        for k, v in files.items():
            system.store.write(k, v)
        view = system.api.preview("compact")
        self.assertIn(LITE, view["provider"]["models"])
        system.api.submit("compact", view["confirm"], True)
        run = system.worker.process("compact")
        self.assertEqual(run["state"], "completed")
        self.assertEqual(system.worker.process("compact"), run)
        self.assertEqual(len(system.posts), 12)
        self.assertEqual(self.seen, [PRIMARY] * 2 + [LITE] * 4)
        key = "grants/compact.json"
        system.store.write(
            key, encode(dict(decode(files[key]), compact_reader=False)).encode()
        )
        with self.assertRaises(ValueError):
            system.worker.process("compact")
        self.assertEqual(len(system.posts), 12)

    def test_bad_hosted_mode(self):
        system = example.site(self.base / "service")
        key = "grants/pottery.json"
        record = decode(system.store.contents[key][0])
        for invalid in ("false", True):
            system.store.write(
                key, encode(dict(record, compact_reader=invalid)).encode()
            )
            with self.assertRaises(ValueError):
                system.api.preview("pottery")
        self.assertFalse(system.posts)

    def test_different_provider_model_cannot_fall_back(self):
        self.post.side_effect = self.fake
        with self.assertRaises(ValueError):
            self.local("wrong")
        self.assertEqual(self.post.call_count, 3)
        self.assertEqual(self.call("status")["jobs"][0]["state"], "reconcile")
