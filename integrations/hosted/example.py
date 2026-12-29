"""Offline acceptance. Exercise API, queue, checkpoints and real kit code with simulated I/O."""

from pathlib import Path
import json
import tempfile
from unittest.mock import patch

from src.creative_signal import onboard, studio_cloud
from src.creative_signal.contracts import ROOT
from src.creative_signal.operations import digest, decode
from . import app, prepare


class MemoryObjects:
    def __init__(self):
        self.contents = {}
        self.fail = None
        self.counter = 0

    def version(self, key):
        return self.contents.get(key, (None, 0))[1]

    def write(self, key, raw):
        self.counter += 1
        self.contents[key] = (raw, self.counter)
        return self.counter

    def read(self, key, maximum):
        data, g = self.contents[key]
        if len(data) > maximum:
            raise ValueError("Fixture limit.")
        return data, g

    def cas(self, key, data, expected):
        if key == self.fail or self.version(key) != expected:
            raise app.Retry("Generation changed.")
        return self.write(key, data)


def synthetic(host, path, body, token, project):
    if token != b"fiction" or project != "studio-example":
        raise AssertionError("Fictional session required.")
    if "content" in body:
        return dict(
            embedding=dict(values=[0.25] + [0.0] * 3071),
            usageMetadata=dict(totalTokenCount=250),
        )
    keys = body["generationConfig"]["responseJsonSchema"]["properties"]
    if set(keys) == {"gain", "detail"}:
        record = dict(gain="Enjoy a warm drink", detail="Tea flask")
    elif set(keys) == {"promise", "visual"}:
        record = dict(visual="different", promise="similar")
    elif "promise" in keys and "visual" in keys:
        record = dict(
            visual="different",
            promise="different",
            left=dict(part=1, detail="Steam over a flask", gain="Hot tea"),
            right=dict(part=1, detail="Flask lying over a map", gain="No leaks"),
        )
    elif "layout" in keys:
        record = dict(
            layout="same",
            execution="different",
            promise="different",
            left="Steam over a flask.",
            right="A bottle tips over a map.",
            why="Keep drinks hot or prevent leaks.",
        )
    else:
        record = {
            k: f["enum"][0] if "enum" in f else "A flask" for k, f in keys.items()
        }
        record.update(source="unknown", quote="", confidence=0.9)
    if "left_support" in keys:
        record.update(left_support="supported", right_support="supported")
    return dict(
        modelVersion=studio_cloud.MODEL,
        usageMetadata=dict(
            promptTokenCount=500, candidatesTokenCount=130, totalTokenCount=630
        ),
        candidates=[
            dict(
                finishReason="STOP", content=dict(parts=[dict(text=json.dumps(record))])
            )
        ],
    )


class site:
    """Receipt storage and task delivery emulation. No credentials or HTTP client."""

    def __init__(self, root, *, metering="ceiling"):
        self.base = root
        self.store = MemoryObjects()
        self.outbox = []
        self.posts = []
        self.fail_tasks = False
        self.fail_after = None
        ws = root / "fiction"
        onboard.onboard(ws, decode((ROOT / "examples/onboarding.json").read_bytes()))
        files = prepare.bootstrap(
            ws, "studio-example", "review-worker", "1", metering=metering
        )
        self.binding = digest(decode(files["account.json"])["profile"])
        files.update(
            prepare.pair(
                ROOT / "examples/pair", "warm.png", "dry.png", "pottery", self.binding
            )
        )
        for key, value in files.items():
            self.store.write(key, value)
        self.api = app.Desk(
            root / "scratch", self.store, self.binding, queue=self.deliver
        )
        self.worker = app.Desk(
            root / "scratch", self.store, self.binding, access=lambda *_: b"fiction"
        )
        self.worker.process = self.wrap(self.worker.process)

    def wrap(self, process):
        def invoke(*a, **kw):
            with patch.object(studio_cloud, "post", side_effect=self.fake_post):
                return process(*a, **kw)

        return invoke

    def fake_post(self, *args):
        self.posts.append(digest(args[2]))
        if len(self.posts) == self.fail_after:
            raise TimeoutError("Synthetic failure")
        return synthetic(*args)

    def deliver(self, intent):
        if self.fail_tasks:
            raise app.Retry("Queue unavailable")
        self.outbox.append(intent)


def main():
    with (
        tempfile.TemporaryDirectory() as tmp,
        patch.object(studio_cloud, "now", return_value="2026-12-28T01:00:00+00:00"),
    ):
        system = site(Path(tmp).resolve())
        preview = system.api.preview("pottery")
        queued = system.api.submit("pottery", preview["confirm"], True)
        first = system.worker.process(system.outbox[0])
        count = len(system.posts)
        replay = system.worker.process(system.outbox[0])
        state = system.api.status("pottery")
        if (
            first != replay
            or len(system.posts) != count
            or state["state"] != "completed"
        ):
            raise ValueError("The fixture did not replay as expected.")
        print(
            json.dumps(
                dict(
                    network=False,
                    paid_calls=0,
                    transport="fictional",
                    submitted=queued["state"],
                    status=first["state"],
                    decision=state["result"]["diversity"]["overall_diversity"],
                    simulated_requests=count,
                    extra_requests_on_repeat=0,
                ),
                indent=2,
            )
        )


if __name__ == "__main__":
    main()
