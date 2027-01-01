"""A stand-in for the Hermes SDK, for offline examples and tests. No model and no internet.

It makes the same two local requests as the real SDK does for one review. The kit's own
gateway on this computer answers them, so an example runs the real bridge end to end.
"""

import json
from urllib.request import Request, urlopen

from tools.registry import registry


class AIAgent:
    def __init__(
        self,
        *,
        base_url,
        api_key,
        model,
        enabled_toolsets,
        ephemeral_system_prompt,
        **_,
    ):
        self.url = base_url + "/chat/completions"
        self.key = api_key
        self.model = model
        self.system = ephemeral_system_prompt
        self.tools = registry.named(enabled_toolsets)
        self.valid_tool_names = set(self.tools)

    def ask(self, messages):
        body = dict(
            model=self.model,
            messages=messages,
            tools=[
                dict(type="function", function=t["schema"]) for t in self.tools.values()
            ],
        )
        request = Request(
            self.url,
            json.dumps(body).encode(),
            {
                "Content-Type": "application/json",
                "Authorization": "Bearer " + self.key,
            },
        )
        with urlopen(request, timeout=30) as reply:
            return json.load(reply)["choices"][0]["message"]

    def run_conversation(self, *, user_message):
        messages = [
            dict(role="system", content=self.system),
            dict(role="user", content=user_message),
        ]
        answer = self.ask(messages)
        if calls := answer.get("tool_calls"):
            name = calls[0]["function"]["name"]
            facts = self.tools[name]["handler"]({})
            messages += [
                answer,
                dict(role="tool", tool_call_id=calls[0]["id"], content=facts),
            ]
            answer = self.ask(messages)
        return dict(completed=True, final_response=answer["content"])

    def close(self):
        pass
