"""Optional one-task SDK worker. Only trusted host configuration selects its runtime."""

import sys
import contextlib
import json
import uuid
from pathlib import Path


def process(req):
    sys.path.insert(0, str(Path(sys.argv[1])))
    from run_agent import AIAgent
    from tools.registry import registry

    reads = []

    def inspect(args, **kwargs):
        if args or reads:
            raise ValueError("This read has no parameters and runs once.")
        reads.append(req["tool"])
        return req["facts"]

    tool = req["tool"]
    registry.register(
        name=tool,
        toolset="pair_readonly",
        schema={
            "name": tool,
            "description": req["description"],
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
        handler=inspect,
    )
    agent = AIAgent(
        base_url=req["url"],
        api_key=req["local_ticket"],
        provider="custom",
        api_mode="chat_completions",
        model=req["model"],
        max_iterations=3,
        max_tokens=1024,
        enabled_toolsets=["pair_readonly"],
        quiet_mode=True,
        verbose_logging=False,
        save_trajectories=False,
        skip_context_files=True,
        skip_memory=True,
        skip_background_review=True,
        load_soul_identity=False,
        ephemeral_system_prompt=req["instruction"],
        session_id=uuid.uuid4().hex,
        run_budget_seconds=150,
        fallback_model={},
    )
    try:
        if set(agent.valid_tool_names) != {tool}:
            raise ValueError("Unexpected tools")
        r = agent.run_conversation(user_message=req["prompt"])
        if not r.get("completed"):
            raise ValueError("Run incomplete")
        return {"reads": reads, "reply": r["final_response"]}
    finally:
        agent.close()


if __name__ == "__main__":
    with contextlib.redirect_stdout(sys.stderr):
        result = process(json.loads(sys.stdin.read()))
    print(json.dumps(result, ensure_ascii=False))
