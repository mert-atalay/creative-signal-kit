<p align="center">
  <img src="docs/wordmark.svg" width="440" alt="Creative Signal Kit">
</p>
<p align="center"><strong>Which ad should you make next?</strong></p>

An ad can lead overall and lose in every campaign. Creative Signal Kit lets you check the artwork, compare the ads where they ran and bring the evidence into your next brief. Use Claude Code, Codex or the local CLI.

**[Open the offline demo](examples/index.html)** · [Get the single-file board](examples/board.html?raw=true) · [Start with an agent](#start-with-claude-code-or-codex) · [MIT](LICENSE)

On GitHub, download the board and open the HTML locally. For the full tour, extract **Code → Download ZIP** and open `examples/index.html`. The fictional campaign works without Python, an account or an API key.

## Main Quest

| Step | What you do | What you get |
|---|---|---|
| 1 · Set up | [Start](skills/start/SKILL.md) with a customer question and your brand rules. | A private workspace and one testable brief. |
| 2 · Review | [Preflight](skills/preflight/SKILL.md) the actual ads. | A short list of fixes, missing evidence and checks for a reviewer. |
| 3 · Compare & learn | [Compare](skills/compare/SKILL.md) daily results by campaign. [Learn](skills/learn/SKILL.md) from a reviewed test. | A recommendation for the next ad, with its sources and limitations. |

## How it works

Each version of an ad has its own ID. The kit matches that version to daily results, keeps different audiences separate when you supply their group aliases, and shows the supporting evidence. A reviewer records the study outcome. When several campaigns match, choose one before reusing its lessons.

**Try this first.** In the demo, switch from click rate to cost per qualified inquiry. The two ads draw similar click rates, but the close-up costs **28% less per qualified inquiry**. Which part of the ad would you isolate in the next test?

[![Compare the fictional ads, inspect their evidence and edit a draft](docs/walkthrough.gif)](docs/case.md)

[Reproduce the calculation](docs/case.md) · Fictional Northport results, 13–26 April 2026, reported through 2 May.

## Start with Claude Code or Codex

Install once using the commands for your client, or open the extracted repository in either agent. Paste this into a fresh conversation.

```text
Start Creative Signal Kit with the fictional bag campaign. Show me both ads,
explain what changes when we count qualified inquiries, and suggest one
thing to test next. Stay offline and leave my own files alone.
```

**Claude Code** · Enter these lines one at a time inside Claude Code. Replace `OWNER` with the GitHub account or organization shown at the top of this repository.

```text
/plugin marketplace add OWNER/creative-signal-kit
/plugin install creative-signal-kit@creative-signal
```

Run `/reload-plugins`, then `/creative-signal-kit:start`.

**Codex** · Use the same owner in your terminal.

```sh
codex plugin marketplace add OWNER/creative-signal-kit
codex plugin add creative-signal-kit@creative-signal
```

Start a fresh session and use `$creative-signal-kit:start`. Both clients offer the same four actions and [18 specialist skills](skills/README.md). Installing the plugin adds instructions for using the local tools. It grants no provider access.

**Already downloaded the source?** [Local installation, Windows, older Codex builds and all four commands](docs/agent-quickstart.md). Use a pristine extraction for local installs. A plugin cache can include ignored files. Keep private data in a separate working folder.

## Quick start

| I have… | Open |
|---|---|
| Two real ads | [First campaign](docs/first-campaign.md) to bind the files and copy to their exact versions. |
| An ad-level CSV | [Import guide](docs/import-wizard.md) to map columns, review totals and export a checked file. |
| An older workspace | [Upgrade guide](docs/history-upgrades.md) before changing settings or reusing evidence. |

Use the CLI to process real files and record decisions. With uv installed, run this in the extracted project to open the tour. The first run may download dependencies.

```sh
uv run --locked kit.py launch
```

[Python 3.11+ setup](docs/commands.md#install-the-cli) · [Connection checks](docs/connections.md) · [Workflow map](docs/workflow-preview.png) · [Release notes](CHANGELOG.md)

## When the overall result points the wrong way

In this fictional example, **“Change the pull.” earns a higher outbound click rate in both campaigns**. Most impressions for the other ad came from the easier campaign. Combining the numbers reverses the ranking.

| Ad | Discovery | Returning | Combined |
|---|---:|---:|---:|
| Change the pull. | **9%** | **2%** | 2.64% |
| The everyday carry. | 8% | 1% | **7.36%** |

Open `examples/board/groups.html` after download. Switch the reporting scope to **All groups** to see the warning. The board keeps totals for reporting. The learning engine compares within groups and asks you to select one when several match a draft.

[Reproduce the example](docs/board.md#when-the-overall-ranking-reverses) · [Daily rows](examples/board/groups.csv) · Fictional activity from 13–26 April 2026, reported through 2 May.

## The next ad remembers your last test

A new designer joins the team. Should they start with a question or show the product in use? In the fictional **Learning** example, Northport’s reviewer chose a demonstration. Lakeside’s team recorded that a question failed. A third market had no clear result. Each decision stays with the evidence behind it.

**Your advantage is the history you build.** A new designer or AI assistant can use the same reviewed lessons and see where they came from. The kit keeps that history in your workspace.

1. **Import results.** Map ad versions and daily results in the [CSV wizard](docs/import-wizard.md). The local watcher imports normalized files while running. New drafts check the inbox again. An optional Meta reader handles one mapped ad per run. Supply reconciled inquiry data separately.
2. **Record what held up.** Review the data and log a supported, contradicted or inconclusive outcome with a study reference. Choose what a future draft should repeat or avoid.
3. **Inspect the next draft.** The kit looks for compatible evidence, flags conflicts and shows which guidance it used. Private reviewer notes stay local. With no relevant evidence it starts from the brief alone.

[![Learning dashboard with evidence, reviewed outcomes and suggestions for the next test](docs/learning-preview.png)](docs/learning.md)

**Readiness** shows what each comparison still needs. Re-exporting unchanged results keeps the lesson. A correction prompts another check, even when totals stay the same. Rejected files pause workspace guidance and decisions until resolved.

**Memory use** records the sources considered for each saved draft, including decisions beyond the five shown in the short list. The kit keeps campaign aliases, reviewer notes and evidence references local when sending workspace guidance. Check the [standalone history-sharing rules](docs/context.md) before sharing an explicit historical packet.

Open **Learning → Outcomes**, then **Memory use**. The demo runs offline. For your own work, [set up performance imports](docs/performance-import.md), [try the complete learning loop](docs/learning.md) or [configure a read-only Meta source](docs/meta-refresh.md). This is human-reviewed memory. No model retraining, spending or publishing happens in the background.

## What the vision agent does

The adapter reads the [evidence-tagging skill](skills/evidence-tagging/SKILL.md) on each run. Strategy mode adds the [field definitions](config/strategy-guide.json). The kit checks the resulting labels against your vocabulary and their evidence before using them. [See the code](src/creative_signal/provider.py) · [Check a connection](docs/connections.md) · [Try a local rehearsal](docs/tag-batch.md#rehearse-with-a-fictional-ad)

When you authorize a tagging run, the agent sends selected ads and copy to Gemini. It looks for the customer question, how the ad earns attention, the argument it makes and the evidence it shows. It sees neither campaign results nor the intended answer from the brief.

**One photograph can do two jobs.** The zipper close-up opens one ad and answers a question on the second card of another. Inspect the shared file and see which ideas, proof and opening cues differ.

[![A shared photo in two ads with different openings and persuasion techniques](docs/portfolio-comparison.png)](docs/portfolio.md)

Open **Portfolio & tags** to search all supplied versions, including drafts. Each supported tag points to a source such as a headline, card or video interval. Uncertain labels stay visible for review. The demo uses authored observations. [Add your own ads](docs/first-ad.md) · [Tag a batch](docs/tag-batch.md) · [Check the evidence](docs/vision-audit.md)

For video, an opening cue needs evidence within the first segment and the first three seconds. Later details remain available for review. This rule describes creative content. Viewer retention requires separate data. [Video evidence rules](docs/vision-audit.md#what-counts-as-the-opening) · [Image and copy similarity](docs/embeddings.md)

The optional **Strategy** profile separates 26 ad-level fields from 15 visual fields per card or interval. Browse the [field guide](docs/taxonomy.md) and [test similarity thresholds](docs/calibration.md) on independent examples. These are local review rules. [Meta’s published guidance](docs/diversification.md) gives no universal Andromeda cutoff.

Upgrading from 1.0.0? [Read the migration notes](docs/history-upgrades.md#moving-from-100-to-101) before reusing video observations or comparing new visual embeddings with earlier ones.

## Optional Add-ons

Choose only what your team needs. External integrations require separate authorization. Automated provider tests use simulated replies. Check access, pricing and output quality before sending anything.

| Add-on | Use it for |
|---|---|
| [Figma](docs/figma.md) | Import the draft into a design file with editable layers through the development plugin. |
| [Canva](docs/canva.md) | Import an editable presentation or authorize a Connect transfer. |
| [PPTX](docs/design.md#optional-design-integrations) | Export a local slide deck for review. |
| [Ad Generation](docs/create-ad.md) | Combine your own photo and copy, or preview optional Gemini requests for copy and backgrounds. |
| [Competitor Watch](docs/watch.md) | Compare dated, authorized observations and turn a technique into an original test. Rival results remain unknown. |
| [Gemini Vision](docs/gemini.md) | Tag one ad or a batch, then check the labels and evidence. |
| [Meta delivery](docs/meta-refresh.md) | Refresh one verified ad mapping at a time. Supply downstream outcomes separately. |

## Where it fits

Use [Notion](https://www.notion.com/help/views-filters-and-sorts) to manage the work or [Motion](https://help.motionapp.com/articles/7915043376-getting-started-with-ai-tagging-in-motion) for managed creative analytics. The reason to run this kit is control over **how a decision is made**.

- Define what counts as a qualified inquiry. Reproduce the numbers from [your own exports](docs/analytics.md).
- Change the labels, inspect a disputed assessment and [measure agreement](docs/benchmark.md) against your reviewers.
- [Generate an editable static ad](docs/create-ad.md) with local inputs or optional AI copy and backgrounds. [Edit in batches](docs/design.md) or continue in Figma or Canva.
- Give a person and an AI assistant the same [dated evidence](docs/context.md). Choose from [four core workflows and 18 specialist skills](skills/README.md).

Your team controls permissions, approvals and publishing. Live connections require separate access. The kit does not run ad accounts, render finished videos or predict platform ranking.

[Capability comparison](docs/motion-review.md) · [Integration guide](docs/setup.md) · [Privacy](SECURITY.md) · [Contributing](CONTRIBUTING.md)

[MIT](LICENSE) covers original code, documentation, skills and fictional examples. Independent project. Other providers and materials retain their own terms.
