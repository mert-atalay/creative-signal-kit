# Keep a review queue ready

**For repeated Advanced reviews, keep one worker watching an approved workspace.** In a new Advanced setup the worker also asks Hermes for a next test after each saved review. Install Hermes once for that. For occasional work, run `harness resume RUN_ID` instead. You can stop the worker and keep the workspace.

**Before you update the kit, let waiting reviews finish.** A review that was approved with the older version doesn’t run in the newer one. It sends nothing, and you approve it again under a new name.

The worker checks its local task list. It makes no model call while idle. An explicit SDK check runs a fictional exchange on this computer. Advice on a real review uses the configured cloud project and adds up to two paid requests. The worker runs on a single trusted host. It has no public address, chat bot, ad publishing tool or personal Hermes memory.

## Install Hermes

Skip to [the queue](#keep-the-queue-ready) for Easy or for the main review only. Without Hermes, Advanced reviews still run. Each one then says that Hermes isn’t set up. Use a trusted, separate copy of the SDK. The following macOS and Linux example uses [Hermes Agent v1.1.2](https://github.com/NousResearch/hermes-agent/releases/tag/v1.1.2) and its [locked Python environment](https://github.com/NousResearch/hermes-agent/blob/v1.1.2/uv.lock). Run in a terminal at the kit root. You need Git, uv and network access for installation. This does not start a Hermes gateway.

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

For advice, set the two SDK variables in the shell that starts the worker. The shell that queues a job doesn’t need them. If your setup chose Hermes, the watcher checks it once at the start. Before each suggestion it checks again with fictional answers, after the main review is saved and before the first paid advice request. Hermes can inspect the changed fields once and propose one test. The kit keeps the decision and the job history.

## Start on login

Use a stable source folder and a local disk. Stop the terminal watcher. Generate **one** definition and inspect it. By default it carries no upload permission or SDK settings. With `--allow-upload` it includes the two SDK paths if your setup chose Hermes and the paths are set in this shell. It tells you if they are missing. `--hermes` includes them in any case and checks the SDK first. Only append `--allow-upload` if this worker has explicit authorization to handle the workspace’s queued cloud jobs. Inspect the entire queue first. Run under a trusted local user with the intended gcloud configuration.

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
| `hermes_probe: failed` | Check the installed runtime. Easy and main reviews go on. [Repeat the missing suggestions](#check-the-suggestion) after the repair. |
| `closed` or `expired` | New cloud requests are blocked. Keep the existing ledger. |
| `awaiting_reading` | Return the requested [local form](review-desk.md#try-the-review-desk-with-an-assistant). |
| `failed` | Fix the cause. Resume the same run explicitly. Saved, validated replies can be reused. |
| `reconcile` | Delivery is uncertain. Inspect the provider receipt. Keep the reserve and avoid repeating the request. |

`health` also counts `idle_model_calls`, which must be 0, and names the last job that worked under `last_completed` and `last_advice`.

### Check the suggestion

`harness status`, `harness health` and the board use the same words for Hermes.

| `adviser.state` | Meaning |
|---|---|
| `ready` | Installed, checked and permitted here |
| `not_checked` | Installed. Run `harness check-hermes`. |
| `not_configured` | Never set up in this shell or service |
| `unreachable` | Set up, but missing or not answering |
| `not_permitted` | Cloud work is closed, expired or not approved |

One job has its own state in `advice.state`. The main review is complete in every one of these cases.

| `advice.state` | What to do |
|---|---|
| `waiting`, `running` | Nothing. The worker does it. |
| `attached` | Read the suggestion on the board. |
| `not_configured`, `unreachable`, `failed` | Repair Hermes. Then run `harness resume RUN_ID --allow-upload`. It repeats only the missing step and uses saved replies again. An empty or cut answer stays as it is. If `manual_resume` is false, the reason says why. |
| `not_permitted` | The approval, sources or kit changed. Restore them, or start a new review. |
| `reconcile` | A request may have been charged. It isn’t sent again. [Settle the charge](settlement.md). |
| `cancelled` | You stopped the suggestion with `harness cancel RUN_ID`. The review stays. |

An answer outside the permitted options is thrown away and not asked for again. Use [your own assistant](agent-advice.md#use-your-own-assistant) for that review. A worker that dies three times during one suggestion stops trying.

`harness status RUN_ID` lists each step under `trace`. It shows the model, tokens, the amount on hold, the settled amount, the time, the state and why it stopped. It contains no ad text.

Use `harness status RUN_ID` for each job and `harness board` to refresh a local snapshot. Stopping a watcher does not cancel queued tasks. Never remove a live lock. For an uncertain charge follow the [operator reconciliation procedure](settlement.md). Never use a new intent to replay an uncertain provider call. Keep the job ledger for the life of that workspace, including when you update a service file. [Spending, expiry, recovery and revocation](review-desk.md#queue-and-recovery)
