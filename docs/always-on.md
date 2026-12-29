# Keep a review queue ready

**For repeated Advanced reviews, keep one worker watching an approved workspace.** For Agentic, install Hermes separately and use it only when a job requests its help. For occasional work, run `harness resume RUN_ID` instead. You can stop the worker and keep the workspace.

The worker checks its local task list. It makes no model call while idle. An explicit SDK check runs a fictional exchange on this computer. A real Agentic review uses the configured cloud project and can add up to two paid requests. The worker runs on a single trusted host. It has no public address, chat bot, ad publishing tool or personal Hermes memory.

## Install Hermes only if you want it

Skip to [the queue](#keep-the-queue-ready) for Easy or Advanced. Use a trusted, separate copy of the SDK. The following macOS and Linux example uses [Hermes Agent v1.1.2](https://github.com/NousResearch/hermes-agent/releases/tag/v1.1.2) and its [locked Python environment](https://github.com/NousResearch/hermes-agent/blob/v1.1.2/uv.lock). Run in a terminal at the kit root. You need Git, uv and network access for installation. This does not start a Hermes gateway.

```sh
export CSK_HERMES_ROOT="$HOME/.local/share/csk/hermes-1.1.2"
mkdir -p "$HOME/.local/share/csk"
git clone --depth 1 --branch v1.1.2 https://github.com/NousResearch/hermes-agent.git "$CSK_HERMES_ROOT" &&
  test "$(git -C "$CSK_HERMES_ROOT" rev-parse HEAD)" = d8778557d325ba4ad5c7da02ec9717c7e7b72e66 &&
  (cd "$CSK_HERMES_ROOT" && unset VIRTUAL_ENV UV_PROJECT_ENVIRONMENT && uv sync --locked --python 3.14 --no-dev)
```

Stop on an installation error. Do not replace an existing checkout or install into your personal agent. Set these two variables again in each new shell. The kit and the SDK have separate Python environments.

```sh
export CSK_HERMES_ROOT="$HOME/.local/share/csk/hermes-1.1.2"
export CSK_HERMES_PYTHON="$CSK_HERMES_ROOT/.venv/bin/python"
uv run --locked kit.py --workspace private/brand harness check-hermes
```

Expect `hermes: passed`, `tool: inspect_revision` and `provider_calls: 0`. This runs the SDK with a simulated response over loopback. It checks the tool name, one read and the follow-up response. It does not check Google access. If it fails, check the interpreter, source folder and local loopback rules. The local check passed with SDK 1.1.2 and 0.21.1. The earlier cloud demonstration used 0.21.1. Only run SDK code you trust.

## Keep the queue ready

First [prepare a workspace](levels.md). Replace `private/brand` throughout with the same initialized workspace. For cloud jobs, follow the [Advanced setup](review-desk.md#optional-advanced-setup) **before** initializing that workspace. Do not initialize it twice.

**Try in a terminal first.** Use one command at a time. The first runs local jobs only. Stop it with Ctrl+C between jobs. The second also checks the SDK at startup.

```sh
uv run --locked kit.py --workspace private/brand harness worker --watch --interval 15
```

```sh
uv run --locked kit.py --workspace private/brand harness worker --watch --check-hermes --interval 15
```

**In another terminal**, run the following. `active` means a watcher holds the operating system lock and has checked in recently. Verify `worker_uploads` is false on a local-only worker. With the SDK check enabled, look for `hermes_probe` set to `passed`.

```sh
uv run --locked kit.py --workspace private/brand harness health
```

**For authorized cloud jobs only**, stop the local watcher first. Adding `--allow-upload` to the worker lets it process eligible paid jobs in this workspace, including ones already waiting. Review the queue first. The worker cannot create an authorization. Preview and enqueue still require the same job options, confirmation code, current sources and upload permission.

```sh
uv run --locked kit.py --workspace private/brand harness status
uv run --locked kit.py --workspace private/brand harness worker --watch --allow-upload --interval 15
```

For Agentic, set the SDK variables for the worker and the person queuing work. Use `--advanced --hermes` on both preview and enqueue. An Agentic job runs a local SDK check before the first provider request even if the watcher started without a probe. The model can inspect the changed fields once and propose one experiment. The kit keeps the decision and the job history.

## Start on login

Use a stable source folder and a local disk. Stop the terminal watcher. Generate **one** definition and inspect it. By default it carries no upload permission or SDK settings. Append `--hermes` to the generator command to check and include the two SDK paths. Only append `--allow-upload` if this worker has explicit authorization to handle the workspace’s queued cloud jobs. Inspect the entire queue first. Run under a trusted local user with the intended gcloud configuration.

### macOS

```sh
mkdir -p "$HOME/Library/LaunchAgents"
FILE="$HOME/Library/LaunchAgents/org.creativesignalkit.review.plist"
uv run --locked python tools/worker_service.py macos --workspace private/brand --out "$FILE"
plutil -p "$FILE"
```

The file at this location will be picked up on the next login. To start now, run the following after inspection.

```sh
launchctl bootstrap "gui/$(id -u)" "$FILE"
uv run --locked kit.py --workspace private/brand harness health
```

To stop and prevent startup on the next login, first finish active jobs. In the same terminal, unload the service and move its file outside LaunchAgents.

```sh
launchctl bootout "gui/$(id -u)/org.creativesignalkit.review"
mv -n "$FILE" "$HOME/org.creativesignalkit.review.plist.disabled"
```

A [macOS user agent](https://developer.apple.com/library/archive/documentation/MacOSX/Conceptual/BPSystemStartup/Chapters/CreatingLaunchdJobs.html) needs a signed-in session. Polling pauses while the computer sleeps. Use an approved always-awake machine for overnight coverage.

### Linux with systemd

```sh
mkdir -p "$HOME/.config/systemd/user"
FILE="$HOME/.config/systemd/user/creative-review.service"
uv run --locked python tools/worker_service.py linux --workspace private/brand --out "$FILE"
cat "$FILE"
```

After inspection, start the user service and check it. A [systemd user service](https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html) depends on the user manager being available. Verify the host policy before relying on it overnight.

```sh
systemctl --user daemon-reload
systemctl --user enable --now creative-review.service
uv run --locked kit.py --workspace private/brand harness health
```

Stop after work has finished with `systemctl --user disable --now creative-review.service`. For Windows, run the foreground worker from the kit environment. No Windows startup file is included.

## Check progress

| What you see | What to do |
|---|---|
| `stopped` | No live watcher lock. Start a worker or use one explicit resume. |
| `unverified` or `check_progress` | Inspect job status. A slow operation can delay a poll. Check the service before restarting. |
| `restart_required` | Stop between jobs and restart with the reviewed folder. Never edit a running installation. |
| `hermes_probe: failed` | Check the installed runtime. Easy remains available. Affected paid jobs wait for repair and explicit resume. |
| `closed` or `expired` | New cloud requests are blocked. Keep the existing ledger. |
| `awaiting_reading` | Return the requested [local form](review-desk.md#try-the-review-desk-with-an-assistant). |
| `failed` | Fix the cause. Resume the same run explicitly. Saved, validated replies can be reused. |
| `reconcile` | Delivery is uncertain. Inspect the provider receipt. Keep the reserve and avoid repeating the request. |

Use `harness status RUN_ID` for each job and `harness board` to refresh a local snapshot. Stopping a watcher does not cancel queued tasks. Never remove a live lock. For an uncertain charge follow the [operator reconciliation procedure](settlement.md). Never use a new intent to replay an uncertain provider call. Keep the job ledger for the life of that workspace, including when you update a service file. [Spending, expiry, recovery and revocation](review-desk.md#queue-and-recovery)
