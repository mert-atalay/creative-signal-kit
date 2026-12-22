# Start with Claude Code or Codex

## Install once

Use a client with plugin support and Git access to this repository. Replace `OWNER` with the GitHub account or organization shown above the repository. Run the two lines for **one** client. No advertising or model provider key is needed to try the example.

**Claude Code** · In its interactive prompt, enter each line separately.

```text
/plugin marketplace add OWNER/creative-signal-kit
/plugin install creative-signal-kit@creative-signal
```

Run `/reload-plugins` or restart Claude Code, then enter `/creative-signal-kit:start`. The terminal equivalents are `claude plugin marketplace add OWNER/creative-signal-kit` and `claude plugin install creative-signal-kit@creative-signal`.

**Codex** · In your terminal, run the following from outside the kit.

```sh
codex plugin marketplace add OWNER/creative-signal-kit
codex plugin add creative-signal-kit@creative-signal
```

Start a new session and select `$creative-signal-kit:start` or ask for Creative Signal Kit by name. Use `codex plugin list --marketplace creative-signal --json` to check that it is enabled. If your build lacks plugin commands, use the checkout route below. Install in the environment where the agent runs. A Windows shell and WSL may have different home directories.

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

## First conversation

> Start Creative Signal Kit with the fictional bag ads. Show me why the click rate and qualified inquiries tell different stories. Pick one change for the next test and tell me what to hold constant. Stay offline and leave my files alone.

The assistant can open the [tour](../examples/index.html) directly. If it cannot open local pages, it should provide an absolute link and explain the result using the [worked case](case.md). Only install dependencies when you need to process your own files.

| I want to… | Claude Code | Codex |
|---|---|---|
| Try it or set up a brand | `/creative-signal-kit:start` | `$creative-signal-kit:start` |
| Review an ad before launch | `/creative-signal-kit:preflight` | `$creative-signal-kit:preflight` |
| Check which ad did better | `/creative-signal-kit:compare` | `$creative-signal-kit:compare` |
| Plan the next test | `/creative-signal-kit:learn` | `$creative-signal-kit:learn` |

If you see a Claude validation warning about the root CLAUDE.md, the four actions still load the shared guide explicitly.

Use [specialist skills](../skills/README.md) directly for narrower questions. The two hosts read the same skill files. A project checkout loads [AGENTS.md](../AGENTS.md) through the host's project instructions. An installed plugin runs in someone else's project, so each Main Quest skill explicitly loads the shared guide.

## Running the kit from a plugin

The assistant resolves the following paths from the current session. Never ask the user to paste a credential or guess an installation directory.

- **KIT** is the parent of the `skills` folder containing the selected canonical `SKILL.md`. Verify `AGENTS.md`, `kit.py`, `pyproject.toml` and `uv.lock` there. Resolve guide links from that file, even when the current working directory is another project. For generated Codex shortcuts, first follow their link to the canonical file.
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

## Checkout without a plugin

Open a clean checkout in either host and ask it to follow `AGENTS.md`. For Codex builds that discover only project skills, run `python tools/codex_skills.py` in that checkout and reopen it. Search the skill picker for `csk-start` and select the displayed entry. A client that detects the root plugin manifest can show `$creative-signal-kit:csk-start`. Other builds can show `$csk-start`. This extra prefix applies only to generated checkout shortcuts. The generator creates small local pointers in `.agents/skills/` with relative links to the originals. Run it again after an update. Use `python tools/codex_skills.py --check` to detect drift. The shortcuts work without symlinks or administrator privileges. Choose this route or the native plugin to avoid redundant entries.

## Maintain the installation

For Git-backed installs, use `codex plugin marketplace upgrade creative-signal` or `claude plugin marketplace update creative-signal` followed by `claude plugin update creative-signal-kit@creative-signal`. Restart the session. A local checkout needs its own fresh release. To remove the plugin, use `codex plugin remove creative-signal-kit@creative-signal` or `claude plugin uninstall creative-signal-kit@creative-signal`. Your separate workspace stays where you put it.

For packaging details, see [OpenAI plugins](https://developers.openai.com/plugins/build/plugins), [Codex skills](https://developers.openai.com/codex/skills), [Claude plugins](https://code.claude.com/docs/en/plugins/manifest-reference) and the [Agent Skills specification](https://agentskills.io/specification).
