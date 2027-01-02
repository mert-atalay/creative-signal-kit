"""A workspace with Advanced reviews, a fictional provider and a Hermes that can misbehave.

The real bridge, its gateway and its separate process run. Only the SDK and the provider
are stand-ins. Nothing here signs in, costs money or reaches the internet.
"""

from contextlib import contextmanager
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

import kit
from integrations.hosted.example import advice_turn, synthetic
from src.creative_signal import hermes_bridge, operations, studio_cloud
from src.creative_signal.contracts import ROOT, read
from src.creative_signal.onboard import onboard

GOOD = ROOT / "examples/adviser"
NOW = "2026-12-28T12:00:00+00:00"
# Each one passes or fails the local check like a real fault would. Code for one method.
FAULTS = {
    "broken": "raise RuntimeError('The SDK is broken.')",
    "raises": "if not local: raise RuntimeError('Stopped.')",
    "slow": "if not local: import time; time.sleep(60)",
    "slow_after_request": "\n        if not local:\n            self.ask([dict(role='system', content=self.system), dict(role='user', content=user_message)])\n            import time; time.sleep(60)",
    "raises_after_request": "\n        if not local:\n            self.ask([dict(role='system', content=self.system), dict(role='user', content=user_message)])\n            raise RuntimeError('Stopped.')",
    "changes_answer": "\n        if not local:\n            done = super().run_conversation(user_message=user_message)\n            return dict(done, final_response='Launch both ads now.')",
}
# Only a slow one has to run out of time. A busy computer needs seconds to start it.
PATIENCE = {"slow": 1.5, "slow_after_request": 8}


def sdk(folder, fault):
    """A copy of the stand-in with one fault, next to the unchanged tool registry."""
    home = Path(folder) / fault
    (home / "tools").mkdir(parents=True)
    for name in ("__init__.py", "registry.py"):
        (home / "tools" / name).write_bytes((GOOD / "tools" / name).read_bytes())
    (home / "base_agent.py").write_bytes((GOOD / "run_agent.py").read_bytes())
    (home / "run_agent.py").write_text(
        "from base_agent import AIAgent as Good\n\n\n"
        "class AIAgent(Good):\n"
        "    def run_conversation(self, *, user_message):\n"
        "        local = 'Check a fictional pair.' in user_message\n"
        f"        {FAULTS[fault]}\n"
        "        return super().run_conversation(user_message=user_message)\n"
    )
    return home


class AdvancedCase(unittest.TestCase):
    """Approve one pair, run the worker and read what a person would read."""

    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.ws = self.base / "brand"
        onboard(self.ws, read(ROOT / "examples/onboarding.json"))
        self.clock = self.enterContext(
            patch.object(studio_cloud, "now", return_value=NOW)
        )
        self.enterContext(
            patch.object(studio_cloud, "access", side_effect=lambda *_: b"fiction")
        )
        self.sent = []
        self.reply = {}
        self.enterContext(patch.object(studio_cloud, "post", side_effect=self.post))
        self.enterContext(
            patch.dict(os.environ, CSK_HERMES_ROOT="", CSK_HERMES_PYTHON="")
        )

    def post(self, host, path, body, token, project):
        """Count by part. `reply` swaps in a fault for one of the two advice requests."""
        rules = body.get("systemInstruction", {}).get("parts", [{}])[0].get("text")
        if rules != hermes_bridge.GUIDE:
            self.sent.append("main")
            return synthetic(host, path, body, token, project)
        step = "agent-request" if "tools" in body else "agent-reply"
        self.sent.append(step)
        answer = advice_turn(body)
        change = self.reply.get(step)
        return change(answer) if change else answer

    def counts(self):
        return [self.sent.count(k) for k in ("main", "agent-request", "agent-reply")]

    @contextmanager
    def hermes(self, fault=None):
        home = GOOD if fault is None else self.base / "sdk" / fault
        if not home.exists():
            sdk(self.base / "sdk", fault)
        with (
            patch.dict(
                os.environ, CSK_HERMES_ROOT=str(home), CSK_HERMES_PYTHON=sys.executable
            ),
            patch.object(hermes_bridge, "ASK_SECONDS", PATIENCE.get(fault, 60)),
        ):
            yield

    def cmd(self, *args):
        return kit.execute(
            kit.parser().parse_args(
                ["--workspace", str(self.ws), "harness", *map(str, args)]
            )
        )

    def setup_advanced(self, *extra, limit="2"):
        return self.cmd(
            *("init", "--configuration", "sample", "--project", "studio-example"),
            *("--service-account", "review", "--limit-usd", limit, *extra),
        )

    def pair(self, intent, *extra):
        return [
            *(ROOT / "examples/pair", "warm.png", "dry.png"),
            *("--permission", "yes", "--intent", intent, "--advanced", *extra),
        ]

    def approve(self, intent="pair", *extra):
        args = self.pair(intent, *extra)
        code = self.cmd("preview", *args)["confirm"]
        return self.cmd("enqueue", *args, "--allow-upload", "--confirm", code)["run"]

    def work(self):
        return self.cmd("worker", "--allow-upload")

    def log(self):
        return operations.Ledger(self.ws)

    def expire_leases(self):
        """What a restart after a crash sees once the old lease has run out."""
        with self.log().tx() as db:
            db.execute("UPDATE tasks SET until=1 WHERE until IS NOT NULL")
            if operations.table_exists(db, "advice_runs"):
                db.execute("UPDATE advice_runs SET until=1 WHERE until IS NOT NULL")

    def stored(self, run):
        row = self.log().record(run)
        return row["artifact"], json.loads(row["result"])["diversity"]


def text(body):
    """A provider answer with this text in place of the scripted choice."""

    def change(answer):
        answer["candidates"][0]["content"]["parts"] = [dict(text=body)]
        return answer

    return change


def stop(error):
    def change(answer):
        raise error

    return change
