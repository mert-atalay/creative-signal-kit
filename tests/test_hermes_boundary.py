"""The optional assistant is restricted to the current pair."""

from unittest import TestCase
from src.creative_signal.hermes_bridge import Route, TOOL
from src.creative_signal.studio_cloud import MODEL


class Sandbox:
    def __init__(self):
        self.calls = []

    def dispatch(self, step, body, model):
        self.calls.append(step)
        self.body = body
        result = {"text": "Vary the headline and keep the image."}
        if step == "agent-request":
            result = {"functionCall": {"name": TOOL, "args": {}}}
        return {
            "candidates": [{"finishReason": "STOP", "content": {"parts": [result]}}]
        }


def request():
    return {
        "model": "google/" + MODEL,
        "messages": [
            {"role": "system", "content": "host metadata"},
            {"role": "user", "content": "read this"},
        ],
        "tools": [{"type": "function", "function": {"name": TOOL}}],
    }


class Agent(TestCase):
    def test_wrong_prompt_never_spends(self):
        c = Sandbox()
        with self.assertRaises(ValueError):
            Route(c, "different", "{}")(request())
        self.assertFalse(c.calls)

    def test_uses_only_bound_response(self):
        c = Sandbox()
        route = Route(c, "read this", "{}")
        reply = route(request())
        self.assertNotIn("host metadata", str(c.body))
        req = request()
        req["messages"].extend(
            [
                reply["choices"][0]["message"],
                {"role": "tool", "tool_call_id": "local", "content": "unrelated"},
            ]
        )
        with self.assertRaises(ValueError):
            route(req)
        self.assertEqual(c.calls, ["agent-request"])

    def test_no_other_capability(self):
        c = Sandbox()
        v = request()
        v["tools"].append({"function": {"name": "terminal"}})
        with self.assertRaises(ValueError):
            Route(c, "read this", "{}")(v)
        self.assertFalse(c.calls)
