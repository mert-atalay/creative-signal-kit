# Start with an assistant

Choose one route. You can try the fictional ads without Python, ad account access or a provider key.

| Where you work | How to start |
|---|---|
| ChatGPT or Claude chat | [Give the assistant a single Markdown file](#chatgpt-or-claude) and an example. |
| Claude Code or Codex in this repository | [Open the checkout](#checkout-without-a-plugin) and ask about the fictional campaign. |
| Claude Code or Codex in another project | [Install the plugin](#install-once) for that client. |

## ChatGPT or Claude

Copy the full text of one file below, or attach it with the inputs in the [skills menu](../skills/README.md#five-core-skills). Supply the contents of any referenced files the assistant cannot open. Use only material authorized for that chat.

- [Performance diagnosis](../skills/performance-diagnosis/SKILL.md) explains a change in results.
- [Controlled iteration](../skills/controlled-iteration/SKILL.md) turns one proposed edit into a test.
- [Brief synthesis](../skills/brief-synthesis/SKILL.md) turns brand rules and an objective into a brief.
- [Evidence selection](../skills/evidence-selection/SKILL.md) selects from a dated packet using the [JSON contract](../schemas/selection.schema.json).
- [Evidence tagging](../skills/evidence-tagging/SKILL.md) describes what is visible or audible with the supplied vocabulary.

For a first try, paste **Performance diagnosis** and [the fictional two-ad results](../examples/strategy/performance-diagnosis.txt). Ask why similar click rates can go with different costs per qualified inquiry. Check the [worked answer](case.md). A chat can help interpret the supplied evidence. Local validation, workspace changes and exports require the kit.

## Checkout without a plugin

Open the root of a clean clone or an extracted **source ZIP**. Start a new session there. The [project instructions](../AGENTS.md) point both clients to the same [assistant guide](assistant-guide.md).

- **Claude Code** loads [CLAUDE.md](../CLAUDE.md), which imports the project instructions. Ask for the fictional example or name a skill from the [menu](../skills/README.md).
- **Codex** can discover all 22 entries in [`.agents/skills/`](../.agents/skills/) immediately. Search the skill picker for `csk-start`. Use the displayed name, such as `$csk-start` or `$creative-signal-kit:csk-start`. No generator, symlink or plugin install is needed. If your client lacks project skill discovery, ask it to follow [start](../skills/start/SKILL.md) directly.

The `csk-` entries are short links to the original skill files. An installed plugin and an open checkout can show two entries for the same skill. Use the checkout entries here or the installed plugin from another folder. Choose one per task.

For a persistent task with a local board, [open the review desk](review-desk.md). Use [current observations](evidence-context.md) and [separate opening comparisons](opening.md).

## First conversation

For recurring reviews, try this instead of the one-off sample.

> Help me choose Easy, Advanced or Agentic for two PNG ads. Check the local setup first. If I already have a job, show its status and the next safe step. Keep uploads and background services off while we explore.

[Compare the options](levels.md) · [Optional Hermes and queue setup](always-on.md)

For a first look at performance, try this.

> Start Creative Signal Kit with the fictional bag ads. Show me why the click rate and qualified inquiries tell different stories. Pick one change for the next test and tell me what to hold constant. Stay offline and leave my files alone.

The assistant can open the [tour](../examples/index.html) directly. If it cannot open local pages, it should provide a local link and explain the result using the [worked case](case.md).

| I want to… | Claude Code plugin | Codex plugin | Codex checkout |
|---|---|---|---|
| Try it or set up a brand | `/creative-signal-kit:start` | `$creative-signal-kit:start` | `$csk-start` |
| Review an ad before launch | `/creative-signal-kit:preflight` | `$creative-signal-kit:preflight` | `$csk-preflight` |
| Check which ad did better | `/creative-signal-kit:compare` | `$creative-signal-kit:compare` | `$csk-compare` |
| See what each of my ads shows | `/creative-signal-kit:evidence-tagging` | `$creative-signal-kit:evidence-tagging` | `$csk-evidence-tagging` |
| Plan the next test | `/creative-signal-kit:learn` | `$creative-signal-kit:learn` | `$csk-learn` |

The assistant [saves its labels](vision.md#let-an-assistant-label-many-ads) for as many ads as you give it, without an API key. The other four actions read the [assistant guide](assistant-guide.md) directly. This also covers installed plugins where the host skips the kit’s root project instructions.

## Install once

Use a client with plugin support and Git access to this repository. The commands use this repository. For a fork, substitute its GitHub owner and repository name. Run the two lines for **one** client.

**Claude Code** · In its interactive prompt, enter each line separately.

```text
/plugin marketplace add mert-atalay/creative-signal-kit
/plugin install creative-signal-kit@creative-signal
```

Run `/reload-plugins` or restart Claude Code, then enter `/creative-signal-kit:start`. The terminal equivalents are `claude plugin marketplace add mert-atalay/creative-signal-kit` and `claude plugin install creative-signal-kit@creative-signal`.

**Codex** · In your terminal, run the following from outside the kit.

```sh
codex plugin marketplace add mert-atalay/creative-signal-kit
codex plugin add creative-signal-kit@creative-signal
```

Start a new session and select `$creative-signal-kit:start` or ask for Creative Signal Kit by name. Use `codex plugin list --marketplace creative-signal --json` to check that it is enabled. If your build lacks plugin commands, use the [checkout](#checkout-without-a-plugin). Install in the environment where the agent runs. A Windows shell and WSL may have different home directories.

**Clean ZIP alternative** · Extract the full source ZIP in a fresh folder. Open a terminal there. Use the matching pair below. Keep the trailing slash in Claude’s command.

**Claude Code from the extracted folder**

```sh
claude plugin marketplace add ./
claude plugin install creative-signal-kit@creative-signal
```

**Codex from the extracted folder**

```sh
codex plugin marketplace add .
codex plugin add creative-signal-kit@creative-signal
```

Keep that folder available. Local installers can copy the entire directory, including ignored files. Never register a working directory containing client data, .env files, credentials or local databases. The smaller demo ZIP contains no plugin or CLI.

## Running the kit from a plugin

The assistant resolves the following paths from the current session. Never ask the user to paste a credential or guess an installation directory.

- **KIT** is the parent of the `skills` folder containing the selected canonical `SKILL.md`. Verify `docs/assistant-guide.md`, `kit.py`, `pyproject.toml` and `uv.lock` there. Resolve guide links from that file, even when the current working directory is another project. For Codex checkout entries, first follow their link to the canonical file.
- **PRIVATE** is an approved private working folder outside KIT, outside plugin caches and separate from any published repository. **WORKSPACE** is a brand folder under PRIVATE. Use absolute paths. Choose fresh filenames and never overwrite client inputs.
- Treat `python kit.py` in the skills as shorthand. From the user's working directory, use the prefix below. Resolve relative **input** paths against that working directory. Keep the plugin tree read-only. The example runs a local setup check.

macOS and Linux, with the paths above set as shell variables

```sh
UV_PROJECT_ENVIRONMENT="$PRIVATE/.kit-env" uv run --locked --project "$KIT" python -B "$KIT/kit.py" doctor
```

Windows PowerShell, with the paths above set as variables

```powershell
$env:UV_PROJECT_ENVIRONMENT = Join-Path $PRIVATE ".kit-env"
uv run --locked --project "$KIT" python -B (Join-Path $KIT "kit.py") doctor
```

Set the environment only for the child process or a temporary shell. Replace `doctor` with the skill's arguments. uv may fetch dependencies on first use. For Python without uv, create a private environment and install the [hashed requirements](commands.md#install-the-cli) from KIT. Invoke the environment's interpreter with `-B` and the absolute path to `kit.py`. If execution is unavailable, give a local command and describe the remaining step.

Workspace reports, boards, ad previews and writing packets can scan the approved performance inbox and refresh local history. Review the source before using a real workspace. Delivery mapping, inventory verification, outcome recording and external uploads are separate operator decisions. The plugin has no startup hook, persistent server or automatic provider connection.

## Maintain the installation

For Git-backed installs, use `codex plugin marketplace upgrade creative-signal` or `claude plugin marketplace update creative-signal` followed by `claude plugin update creative-signal-kit@creative-signal`. Restart the session. A local checkout needs its own fresh release. To remove the plugin, use `codex plugin remove creative-signal-kit@creative-signal` or `claude plugin uninstall creative-signal-kit@creative-signal`. Your separate workspace stays where you put it.

For maintainers, `python tools/codex_skills.py --check` reports checkout entries that need attention. Edit the source in `skills/`, then run `python tools/codex_skills.py` to refresh the pointers. See [Contributing](../CONTRIBUTING.md).

For packaging details, see [OpenAI plugins](https://developers.openai.com/plugins/build/plugins), [Codex skills](https://developers.openai.com/codex/skills), [Claude plugins](https://code.claude.com/docs/en/plugins/manifest-reference) and the [Agent Skills specification](https://agentskills.io/specification).
