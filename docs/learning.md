# Make the next brief remember the last test

A designer needs to know which idea to keep, which one failed and whether the lesson applies here. The kit connects the exact creative version to the results, a reviewer's decision and the guidance considered the next time someone drafts an ad.

[Open the offline example](../examples/learning/index.html) after extracting the project. The example contains fictional observations and simulated reviewer decisions.

![Learning dashboard showing next tests and reviewed outcomes](learning-preview.png)

## Try the story

1. Open **Outcomes**. In Northport, the reviewer asked to open with a demonstration. The Lakeside test resulted in a different instruction. Hillcrest was inconclusive.
2. Open **Memory use**. Inspect the Northport draft. Its receipt names the source, guidance and evidence. No model received the fictional input.
3. Open **Performance** to inspect the underlying ad versions. The numbers are observations. A human records the outcome of a separate test.
4. Open **Next tests**, choose a proposed test and download a decision. A download alone changes nothing. Import it explicitly into the matching workspace.

This lab represents a separate campaign exercise from the main performance board. The data covers 13–26 April 2026 with a reporting cutoff of 2 May. The example includes decisions through 12 May. The synthetic outcomes are teaching examples, not evidence of an effect.

[See reviewed outcomes](learning-outcomes.png) · [Inspect the generation receipt](learning-memory.png)

## Rehearse the entire local loop

Use an [installed project](commands.md#install-the-cli). Choose a new destination. This command creates a private, fictional workspace with real SQLite history. It does not contact a provider.

```sh
python examples/learning/build.py private/lab
python kit.py --workspace private/lab learn sync --as-of 2026-05-12
python kit.py --workspace private/lab packet brief-synthesis \
  --as-of 2026-05-12 --output private/northport.md
```

Find `creative_memory` in the packet. It includes the approved opening direction. The other markets’ tests and private takeaway sentences are absent. Use the fixed date above only to reproduce the teaching case. Current runs ask you to recheck older evidence.

To inspect exactly how each generation request changes, run the following local preview. Replace model placeholders only after checking the provider and costs. The fictional example uses no claim on behalf of a real advertiser.

```sh
python kit.py --workspace private/lab create-ad \
  private/lab/learning/inventory.json examples/creation/gemini.json \
  --source detail --as-of 2026-05-12 \
  --copy-model COPY_MODEL --image-model IMAGE_MODEL \
  --output private/new-design.json
```

The preview sends nothing. Read the two request bodies and the separate local `memory` receipt. The request to write copy can include the approved creative direction. The background request gets visual guidance. No internal test IDs, financial figures or reviewer prose from memory go to either provider. The kit still sends the other [explicit creation inputs](create-ad.md) if authorized. Reconfirm after changes to relevant evidence or to the request.

## Set it up for your team

If you already have history, [upgrade safely](history-upgrades.md) before changing settings. For a new brand, follow [your first campaign](first-campaign.md) with the [CSV wizard](import-wizard.md). Under **Next tests** or **Performance**, expand **Readiness** for each ad’s reporting window, eligibility checks and any missing evidence needed for a future draft. The report uses the same eligibility rules as the recommendation engine.

Start from a [brand workspace](onboarding.md). New workspaces include `learning/inbox/`. Existing workspaces can use the same commands. The default paths are local. If you already have a **compatible** history database, use `learn init --db PATH` before creating another history. Keep settings and history versioned together.

```sh
python kit.py --workspace private/brand learn init \
  --inventory private/verified-batch.json
python kit.py --workspace private/brand learn watch --interval 60
```

Point an approved export job at the inbox. Supply normalized CSVs and the verified inventory that maps them to the exact creative versions. Alternatively, pair each CSV with a matching `.batch.json`. See [input validation and corrections](performance-import.md) and [optional read-only Meta refresh](meta-refresh.md). The local watcher runs until stopped. It installs no scheduler.

Without the watcher, workspace ad generation checks the inbox on demand. Use `learn sync` to refresh independently. A confirmed workspace `match` also submits its matched rows to the history. Confirmed delivery does not establish full inventory coverage. Resolve outstanding brand, rights, review and coverage checks before expecting test proposals.

### Where to look

| File under the workspace | Contents |
|---|---|
| `learning/index.html` | Learning dashboard. Open or reload after a successful refresh. |
| `learning/history.sqlite` | Default event history for revisions, source observations, delivery versions, feedback, decisions, studies, imports and generation use. |
| `learning/briefing.md` | Current human-readable summary of comparisons and decisions. |
| `learning/agent.json` | Current compact evidence packet for a trusted local assistant. It can contain aggregate results. |
| `learning/settings.json` | Optional local path bindings created when you supply custom inputs. |

The HTML files are snapshots. A browser cannot read the local ledger or run a job. Keep earlier [full context exports](context.md) if you need to reproduce past evidence after corrections. The dashboard shows recent import receipts. The underlying history retains earlier events.

## Record a real test

**First choose the outcome you need.** A cost or click-rate comparison can generate an eligible hypothesis. Volume alone cannot distinguish more effective creative from more delivery. Use the workspace's selected primary metric for actual generation. To inspect a different metric on its own, export a separate report.

```sh
python kit.py --workspace private/brand learn dashboard \
  --metric cost_per_qualified_inquiry --output private/cost-review.html
```

Select **Test**, **Hold** or **Discard** from a suggestion. Download the file and check the decision, date and evidence. An authorized operator records it locally.

```sh
python kit.py --workspace private/brand learn decide private/decision.json
```

Open the refreshed dashboard before the next decision. A stale or unrelated snapshot will be rejected. To close a planned test, use **Review outcome** with the original metric on a later date. Choose **Supported**, **Contradicted** or **Inconclusive**. Supply an opaque reference to the actual study. A person is responsible for validating the study. The kit checks the reference and scope, not the truth of the conclusion.

For a supported or contradicted result, choose an optional future direction. For example, if a question opening failed, choose **Avoid a question opening**. Free-text takeaways stay local. A choice from the controlled vocabulary can inform a future matching request. Multiple conflicting instructions are flagged for review. The dashboard records one decision per test per day.

## What is automatic

| Workflow | How history is used |
|---|---|
| `create-ad` with a workspace | Imports pending files, checks the selected source, adds eligible guidance to the copy and background requests, and records successful output. Local supplied copy remains unchanged. |
| Creative `packet` or `write` | Uses the active brief's scope. Packet preparation stays local. A connected writing request with relevant history also requires `--share-context` and `--allow-upload`. |
| Offline editor | Displays dated guidance bundled when a workspace report was built. Switching markets or placements hides it. Manual edits do not write to SQLite. |
| Vision and calibration | Remain blind to performance and reviewer outcomes. |
| Competitor watch | Stays separate. A competitor appearance never becomes a first-party result. |

**Inspect before transferring.** The kit filters by workspace, settings, market, objective, metric, need and compatible placement or format. Matching versions and concepts take precedence. An approved outcome can suggest a direction. Holds, contradictory findings, disputed labels and changed evidence require care. Stale data can prompt a review. Unavailable evidence stays unknown. See [the selection logic](../src/creative_signal/retrieval.py).

The kit does not silently search other workspaces. Standalone commands have no implicit history. Use a workspace for recurring imports and generation receipts. The explicit historical `--context-db` option selects a ledger for that invocation. A one-off database override does not rebind the workspace. Earlier standalone writing workflows can still request the broader [context packet](context.md).

There is no automatic retraining, claim approval, spend adjustment or publication. Store the workspace on trusted storage. A view filter is not an access boundary. Check [privacy and retention](../SECURITY.md) before sharing any report.
