# Choose a setup

Start with the task you have. Every example opens from the extracted repository. The offline demo package contains examples and selected references. Use the full source for the CLI and integrations.

![Four independent routes plus optional warehouse exports](workflow-preview.png)

## Check this machine

[Bring your first pair of ads](first-campaign.md) · [Map a daily CSV](import-wizard.md) · [Check individual connections](connections.md) · [Upgrade an older workspace](history-upgrades.md)

```sh
uv run --locked kit.py doctor --html private/setup.html
```

Open `private/setup.html` for a local checklist. Choose a fresh filename for each run. For terminal output alone, use `python kit.py doctor` after [installation](commands.md#install-the-cli). Add `--workspace private/my-brand` before `doctor` to validate the brand, taxonomy, workspace, brief and evaluation criteria together. A missing optional component leaves the other routes available.

The check reads local prerequisites and the presence of selected environment variables. It never prints values, uploads data or contacts a service. A present key does not establish permissions, scopes, model availability or cost.

![Example setup report with credentials unset](doctor-preview.png)

## Compatibility and verification

| Task | What you supply | What the project tests |
|---|---|---|
| [Workspace learning](learning.md) | A verified inventory, normalized performance drops and human outcomes | Local ingestion, correction handling, scoped recall, decision replay, editor guidance and receipt downloads |
| [Meta refresh](meta-refresh.md) | One verified mapping, date bounds and explicit read permissions | Simulated provider transfers only. Schedule separately for delivery metrics. |
| [Strategy labels](taxonomy.md) | Choose Strategy on setup | Vocabulary, glossary binding, field validation and example observations |
| [Competitor watch](watch.md) | Dated, approved files and optional separate reference tags | Baselines, missing data, scope, advertiser counts and local inbox updates |
| [EU listing discovery](archive-export.md) | Optional separate archive permission, eligible Page and country | Simulated requests and pagination. Live access untested |
| [Portfolio](portfolio.md) | A batch with any delivery status | Offline gallery, source checks, filters, scoped downloads and draft editing |
| [Batch vision](tag-batch.md) | Exact permitted files and a supported Gemini model | Local planning, simulated provider responses and interruption recovery |
| [Static creation](create-ad.md) | A static source, copy or direction, optional local photo or image generation | Real local design import, mocked AI copy and image generation |
| [Similarity](calibration.md) | Independently labelled pairs | Separate development and held-out measurements. No automatic policy changes |
| [Local review](first-ad.md) | A brief, rules and permitted stills | Real file intake, rights choices, review and preview binding |
| [Video review](workflow.md) | MP4, ffprobe and manual inspection | Metadata and review rules. Check motion and sound separately |
| [CSV or warehouse](connectors.md#use-a-warehouse-export) | Verified inventory and aggregate daily export | Matching, reporting scope and excluded rows. No automatic warehouse sync |
| [Gemini](gemini.md) | `GEMINI_API_KEY`, supported model and explicit upload approval | Simulated responses, input binding and output validation. Live account unverified |
| [Other vision providers](vision.md) | Implement the observer interface or supply manual observations | Schema checks. No universal API-key adapter |
| [Meta](meta.md) | `META_ACCESS_TOKEN`, `META_AD_ID` and an API version for the exporter | Mocked read-only export of one mapped ad. Live account unverified |
| [Figma](figma.md) | Development plugin and design JSON | Mocked editor. Confirm layout and fonts in your own file |
| [Canva](canva.md) | Import a local PPTX or explicitly authorize Connect with `CANVA_ACCESS_TOKEN` | Local deck creation and simulated upload. Check editability after import |
| [History and AI](context.md) | A batch, optional feedback and delivery, local SQLite | Dated exports, objective scoping, evidence references and selection validation |

If you want editorial help without a model integration, give your preferred assistant the [brand interview](../skills/brand-onboarding/SKILL.md) or a reviewed [writing packet](commands.md#one-workspace-for-the-whole-review). Check what the selected service may receive. Use environment variables only in the local process that needs them. A file upload or provider call requires separate permission.

## How data moves

```mermaid
flowchart TD
  brand["Brand rules, taxonomy and brief"] --> check["Local checks and review"]
  file["Ad export and copy"] --> check
  file -. approved media .-> vision["Optional model or human tags"]
  vision --> check
  check --> editor["Edit a draft or batch"]
  editor -. optional .-> design["Figma plugin or Canva deck"]
  design -. final artwork .-> file
  editor --> file
  check --> team["Team approval and launch outside the kit"]
  team --> map["Operator confirms the versions that ran"]
  csv["Daily CSV from an ad platform or warehouse"] --> map
  map --> board["Performance board"]
  board --> editor
  map -. approved exports .-> log["Dated local history"]
  log --> learn["Learning dashboard and human decisions"]
  learn --> log
  check -. reviewed feedback .-> log
  log --> brief["Evidence for people and AI"]
  brief -. human decision .-> brand
```

A designer can stop at a review. An analyst with verified exports can start at the board. A team can omit the entire history step. The runtime stores files on your machine. It has no shared authentication, automatic campaign activation or scheduled refresh.

## Where it fits

Use a project manager such as [Notion](https://www.notion.com/en-gb/help/guides/project-management-that-evolves-with-your-team) to assign work and track sign-off. Give the reviewer a private report and the version ID. This kit does not sync tasks to Notion.

[Motion supports creative insights and tags](https://help.motionapp.com/articles/3252331638-creative-insights-for-meta-tiktok). A managed service may fit better if you need hosted collaboration or automated reporting. The reason to run this kit is control over the decisions behind a report. You can inspect what counts as a repeat, see exactly how missing outcomes affect the numbers, and test your own tagging method before anyone relies on it.

[Return to the README](../README.md) · [All commands](commands.md) · [Data boundaries](../SECURITY.md)
