"""A private, recoverable two-picture workflow with opt-in providers."""

from pathlib import Path


def register(actions):
    parser = actions.add_parser(
        "harness",
        description="Compare two ads, inspect evidence and resume a private job",
    )
    commands = parser.add_subparsers(dest="operation", required=True)
    commands.add_parser(
        "health", help="Check the queue and worker without sending any data."
    )
    commands.add_parser(
        "check-hermes",
        help="Exercise your trusted SDK using local fictional responses. No paid requests.",
    )
    commands.add_parser(
        "capabilities", help="Check the installed paths without network access"
    )
    commands.add_parser(
        "close-cloud",
        help="Close this workspace to further paid processing. Keep local history.",
    )
    init = commands.add_parser(
        "init", help="Initialize private local state with optional US Vertex AI"
    )
    from . import settlement
    from .adviser import CHOICES

    init.add_argument(
        "--adviser",
        choices=CHOICES,
        help="Advanced only, decided once. Hermes suggests a next test after each saved "
        "review (default), or none for the main review only.",
    )
    settlement.register(commands, init)
    adv = commands.add_parser(
        "advice",
        help="Give an assistant a bounded review and save a valid proposal locally.",
    )
    adv.add_argument("run")
    adv.add_argument("--answer", type=Path, help="A completed action form. No network.")
    for f in (
        "project",
        "configuration",
        "service-account",
        "warehouse-configuration",
        "dataset",
        "limit-usd",
        "expires",
    ):
        init.add_argument("--" + f)
    for name in ("preview", "enqueue"):
        sub = commands.add_parser(
            name,
            help="Review inputs"
            if name == "preview"
            else "Save a bound task without running it",
        )
        sub.add_argument("folder", type=Path)
        sub.add_argument("left")
        sub.add_argument("right")
        sub.add_argument("--permission", choices=["yes", "no"], required=True)
        sub.add_argument("--intent", required=True)
        sub.add_argument("--assignment-id")
        sub.add_argument(
            "--request",
            help="A private creative comparison question for the optional coordinator",
        )
        sub.add_argument("--testing", choices=["headline", "text", "picture", "button"])
        sub.add_argument(
            "--scope", choices=("unknown", "disjoint", "overlap"), default="unknown"
        )
        for f in ("advanced", "judge", "hermes", "evidence-first", "compact-reader"):
            sub.add_argument("--" + f, action="store_true")
        sub.add_argument(
            "--main-only",
            action="store_true",
            help="Leave out the advice step that this workspace adds to Advanced jobs.",
        )
        if name == "enqueue":
            sub.add_argument("--confirm", required=True)
            sub.add_argument("--allow-upload", action="store_true")
    for name in ("status", "resume", "cancel", "revoke", "answer", "worker", "board"):
        sub = commands.add_parser(
            name,
            help={
                "worker": "Claim the next eligible job. Exit by default.",
                "answer": "Bind a local assistant reading to its exact sources.",
            }.get(name, "Inspect or manage a local task."),
        )
        if name not in ("worker", "board"):
            sub.add_argument("run", nargs="?" if name == "status" else None)
        if name in ("worker", "resume"):
            sub.add_argument("--allow-upload", action="store_true")
        if name == "worker":
            sub.add_argument(
                "--check-hermes",
                action="store_true",
                help="Use fictional SDK replies to test the bridge once at watch startup.",
            )
            sub.add_argument("--watch", action="store_true")
            sub.add_argument("--interval", type=int, default=10)
        if name == "answer":
            sub.add_argument("--opening", type=Path)
            sub.add_argument("--assessment", type=Path)


def run(args):
    from .studio_run import execute

    return execute(args)
