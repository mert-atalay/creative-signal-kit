"""Optional one-task SDK worker. Only trusted host configuration selects its runtime."""

import sys
import contextlib
import json
import uuid
from pathlib import Path


LOOPBACK = ("127.0.0.1", "::1", "localhost")


def only_loopback(event, args):
    """The adviser talks to the kit's gateway on this computer and to nothing else.

    An audit hook can't be taken off again, and it covers every Python library here. It is
    a guard for a trusted SDK, not a sandbox. Native code and other programs don't pass it.
    """
    if event in ("socket.connect", "socket.sendto", "socket.sendmsg"):
        place = args[1]
        if place is not None and not (
            isinstance(place, tuple) and place[0] in LOOPBACK
        ):
            raise PermissionError("Only the local gateway is allowed.")
    elif event in ("socket.getaddrinfo", "socket.gethostbyname"):
        name = (
            args[0].decode("ascii", "replace")
            if isinstance(args[0], bytes)
            else args[0]
        )
        if name not in (None, "", *LOOPBACK):
            raise PermissionError("Only the local gateway is allowed.")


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
    sys.addaudithook(only_loopback)
    with contextlib.redirect_stdout(sys.stderr):
        result = process(json.loads(sys.stdin.read()))
    print(json.dumps(result, ensure_ascii=False))
