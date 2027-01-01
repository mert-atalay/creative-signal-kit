"""Write one inspectable, user-owned service definition. Never install or start it."""

import argparse
import os
from pathlib import Path
import plistlib
import re
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
from src.creative_signal.adviser import HERMES, choice, installed
from src.creative_signal.operations import Ledger, require
from src.creative_signal.studio_run import capabilities


def sdk_paths():
    from src.creative_signal.hermes_bridge import runtime

    python, src = runtime()
    return {"CSK_HERMES_ROOT": src, "CSK_HERMES_PYTHON": python}


def hermes_chosen(workspace):
    return choice(Ledger(workspace).profile.get("adviser")) == HERMES


def build(workspace, system, *, agent=False, upload=False, name="review", interval=15):
    require(re.fullmatch("[a-z][a-z0-9-]{0,39}", name), "Pick a simple service name.")
    require(1 <= interval <= 86400, "Choose an interval in seconds.")
    require(
        workspace.is_absolute() and workspace.is_dir() and not workspace.is_symlink(),
        "Choose a local workspace.",
    )
    # Preserve the selected virtual environment. Resolving the interpreter symlink loses it.
    python = sys.executable
    args = [
        python,
        "-E",
        "-s",
        "-B",
        str(ROOT / "kit.py"),
        "--workspace",
        str(workspace),
        "harness",
        "worker",
        "--watch",
        "--interval",
        str(interval),
    ]
    folders = ["/usr/bin", "/bin", "/usr/sbin", "/sbin"]
    if upload:
        require(
            capabilities(workspace)["vertex"] == "configured",
            "Review cloud settings and expiry before enabling uploads.",
        )
        gcloud = shutil.which("gcloud")
        require(
            gcloud and os.path.isabs(gcloud), "Choose an approved gcloud installation."
        )
        parent = str(Path(gcloud).parent)
        require(":" not in parent, "Use a standard gcloud path.")
        folders.append(parent)
        args.append("--allow-upload")
    env = {"PATH": ":".join(folders)}
    if agent:
        env.update(sdk_paths())
        args.append("--check-hermes")
    elif upload and hermes_chosen(workspace) and installed() == "present":
        # The setup asks for advice, so its worker needs the paths. No extra switch.
        env.update(sdk_paths())
    require(
        all(s.isprintable() for s in [*args, *env.values()]),
        "Remove control characters from local paths.",
    )
    if system == "macos":
        return plistlib.dumps(
            dict(
                Label="org.creativesignalkit." + name,
                ProgramArguments=args,
                WorkingDirectory=str(ROOT),
                EnvironmentVariables=env,
                RunAtLoad=True,
                KeepAlive=True,
                ThrottleInterval=30,
                Umask=0o077,
            )
        )
    require(system == "linux", "Use macos or linux.")

    def quote(s):
        return (
            '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("%", "%%") + '"'
        )

    # systemd's ':' prefix turns off environment-variable expansion in ExecStart.
    lines = [
        "[Unit]",
        "Description=Creative Signal Kit review queue",
        "StartLimitIntervalSec=180",
        "StartLimitBurst=4",
        "",
        "[Service]",
        "Type=simple",
        "Restart=on-failure",
        "RestartSec=30",
        "UMask=0077",
        "NoNewPrivileges=yes",
        *["Environment=" + quote(k + "=" + v) for k, v in env.items()],
        "ExecStart=:" + " ".join(map(quote, args)),
        "",
        "[Install]",
        "WantedBy=default.target",
        "",
    ]
    return "\n".join(lines).encode()


def create(path, body):
    with os.fdopen(
        os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb"
    ) as f:
        f.write(body)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("system", choices=("linux", "macos"))
    p.add_argument("--workspace", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--name", default="review")
    p.add_argument("--interval", type=int, default=15)
    p.add_argument(
        "--hermes",
        action="store_true",
        help="Include SDK paths and use fictional replies to check at startup.",
    )
    p.add_argument(
        "--allow-upload",
        action="store_true",
        help="Generate a cloud-enabled worker for explicitly authorized queued jobs.",
    )
    args = p.parse_args()
    try:
        log = Ledger(args.workspace)
        if args.hermes:
            from src.creative_signal.hermes_bridge import self_test

            self_test()
        data = build(
            log.workspace,
            args.system,
            agent=args.hermes,
            upload=args.allow_upload,
            interval=args.interval,
            name=args.name,
        )
        create(args.out, data)
    except (OSError, ValueError) as exc:
        p.error(str(exc))
    print(
        "Local definition written. No service installed. Upload setting:",
        "enabled" if args.allow_upload else "off",
    )
    if hermes_chosen(log.workspace) and args.allow_upload:
        print(
            "Hermes paths included."
            if b"CSK_HERMES_ROOT" in data
            else "Hermes isn’t set up, so this worker runs main reviews without advice. "
            "Set it up with docs/always-on.md and write a new definition."
        )


if __name__ == "__main__":
    main()
