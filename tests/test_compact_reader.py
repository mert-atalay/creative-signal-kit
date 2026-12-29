"""Fictional CLI and cold hosted acceptance of an explicitly split reader."""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import kit

from integrations.hosted import example, prepare
from src.creative_signal import studio_cloud as cloud
from src.creative_signal.contracts import ROOT, read
from src.creative_signal.onboard import onboard
from src.creative_signal.operations import decode, encode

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
        self.assertEqual(full["reserved_usd"], mixed["reserved_usd"])
        lite = [s for s in mixed["steps"] if s.get("model") == LITE]
        self.assertEqual({s["step"] for s in lite}, STEPS)
        self.assertTrue(
            all(
                s["rate_model"] == PRIMARY
                and s["estimate_basis"] == "conservative_upper"
                for s in lite
            )
        )
        self.seen.clear()
        repeat = self.local("again")
        self.assertEqual(self.seen, [LITE, LITE])
        self.assertEqual(len(repeat["steps"]), 8)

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
