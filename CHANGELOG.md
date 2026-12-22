# Changelog

## 1.2.0 · 2026-12-22

- See what the [vision agent](https://mert-atalay.github.io/creative-signal-kit/#vision) found in an ad, and where. The front page shows a real AI reply for one made-up ad, with boxes on the picture, a quote for each label and a mark on the ones it wasn’t sure about. The [saved reply](examples/vision/bike.json) passes the kit’s own checks.
- Try it on your own ad without an API key. [Copy one prompt](examples/vision/prompt.txt) into an AI chat that takes pictures. It asks for the same 13 labels, and a test keeps its choices the same as the kit’s. The five-skill pack includes it.
- The front page and README list [what you need](README.md#what-you-need) for four ways to use the kit. Three of them need no API key.

## 1.1.0 · 2026-12-22

- Check two ads for luck on the [front page](https://mert-atalay.github.io/creative-signal-kit/#check). Type in spend, leads and qualified leads to see how often two identical ads would give a result that unusual, and how many leads would settle it. Everything is calculated in the browser.
- The compare window shows the same reading under its chart. It gives no verdict on combined campaigns or on ads from different locations, where luck is not the only other explanation. It says so when the export names no campaign or the ads ran on different days.
- The [campaign example](docs/case.md#why-the-combined-result-reverses) now uses realistic costs per qualified inquiry. The lead inside each campaign passes the luck check. `python examples/board/build.py` rebuilds it.
- Choose the metric a board opens on with `board --metric`, for example `cost_per_qualified_inquiry`. The [comparison](skills/compare/SKILL.md) and [diagnosis](skills/performance-diagnosis/SKILL.md) skills ask for a luck reading before naming a winner.
- Links to the demo show a title and a picture when shared. The demo and README say who made the kit.

## 1.0.3 · 2026-12-22

- [Try the demo](https://mert-atalay.github.io/creative-signal-kit/) to compare qualified inquiries, see a ranking reversal and trace a reviewed decision. The site uses reviewed fictional examples only.
- Start with [five Markdown skills](skills/README.md#five-core-skills) or [your own CSV](docs/first-campaign.md). Four installed actions and 13 extended skills remain available. Codex checkout discovery includes all 22 shortcuts.
- Route usage requests to the [assistant guide](docs/assistant-guide.md), organize the [documentation](docs/index.md) and show six core commands first in CLI help. Existing command names and engine behaviour are unchanged.
- Validate demo folder and archive permissions, links, skill discovery and both marketplace manifests. Keep the demo deployment separate from private workspaces.

## 1.0.2 · 2026-12-22

- Install Creative Signal Kit from one repository in [Claude Code or Codex](docs/agent-quickstart.md). Both load the same 22 canonical skills.
- Open the offline case or follow four actions across three steps, from brand setup through preflight and campaign comparisons to the next brief.
- Generate optional, checkout-local Codex shortcuts without symbolic links. Validate the shared instructions, plugin metadata, skill headers and release versions together.
- Existing workspaces, CLI commands, provider permissions and engine behaviour remain unchanged. No MCP service or startup hook is installed.

## 1.0.1 · 2026-12-22

- Separate campaign, ad-set and comparison groups at ingestion and in evidence, reporting and memory. The [campaign example](docs/board.md#when-the-overall-ranking-reverses) shows how pooled totals can reverse the order.
- Preserve sources beyond the five visible memory matches. Check active inbox problems and stale decisions across workspace routes. Report saved decisions separately from dashboard failures.
- Validate Gemini multipart answers, retain reported token counts and apply the active vocabulary. Keep late video evidence out of opening labels and recommendations.
- Support JPEG, PNG and WebP stills with new visual and joint embedding spaces. [Upgrade guidance](docs/history-upgrades.md#moving-from-100-to-101) covers older vectors, video records and ungrouped exports.
- Handle sparse Meta exports with explicit date-specific evidence. Preserve missing values as unknown by default.
- Mark synthetic portfolios consistently and make the demo ZIP readable under shared hosting. Add a project lockfile, hashed pip exports, lint, dependency and release checks. See the [dependency advisory and update procedure](CONTRIBUTING.md).

## 1.0.0 · 2026-12-22

- Start a [two-ad campaign](docs/first-campaign.md) with original files, manual evidence or optional Gemini tagging. Review coverage separately from delivery. Inspect missing evidence on the learning dashboard.
- [Map daily CSVs](docs/import-wizard.md) locally, reconcile totals and inspect excluded rows before importing. [Check connections](docs/connections.md) without generating creative.
- Retain reviewed guidance across unchanged re-exports. Daily corrections, stale evidence and differing scopes still require review. Rejected imports block decision writes. Receipts distinguish a saved decision from a failed dashboard refresh.
- Correct display labels and voice without invalidating history. [Upgrade an earlier workspace](docs/history-upgrades.md) before editing its original settings.
- Check offline demo links and verify packaged content against a reviewed manifest. Existing local HTML files need regeneration to display new controls.

## 0.9.0 · 2026-12-21

- Automatically import daily exports from a local workspace folder, deduplicate repeated inputs and preserve source corrections. A separate optional read-only Meta command can feed verified delivery.
- Apply relevant memory to creative briefs, copy and background requests. Preserve customer inputs and log which guidance was considered. Existing dashboards need regeneration to show editor guidance.
- Review next tests, human outcomes, decisions, memory use, performance and imports in a new learning dashboard. Download a decision, verify it and import it into the matching workspace.
- Keep existing SQLite history with a matching workspace and settings snapshot. [Read the upgrade and setup guide](docs/learning.md).

## 0.8.0 · 2026-12-21

- Compare two ads on one chart, inspect individual days with a pointer, touch or keyboard and change the metric inside the comparison. Percentage charts offer a zero baseline when the range is fitted.
- Show selected and prior periods together. Align totals and keep missing observations separate from zero.
- Improve editing on smaller devices, make table rows selectable and keep selected-ad actions accessible while scrolling.
- Update delivery, evidence history and benchmark reports with labelled bars and responsive layouts. Add browser regression and automated accessibility checks.

Regenerate old HTML exports to get these improvements. Existing inputs and reporting contracts are unchanged.

## 0.7.0 · 2026-12-21

- Explore a Strategy vocabulary with 26 whole-ad fields, 15 visual fields and definitions for hooks, mechanisms, voice and creative treatment. Existing Compact and Full workspaces retain their vocabulary.
- Compare competitor snapshots, inspect observations and report unknown coverage. Build independent challenges from supported patterns without importing external ads into your own results.
- Add a local capture form, a foreground inbox listener, a scoped EU listing exporter and a reviewed transfer for permitted external creative labels.
- Add ten original planning and research skills. The full library now contains 18. Review the [capability comparison](docs/motion-review.md) for provider boundaries.
- For existing teams, preserve the original batches and plan a separate evaluation before re-tagging with Strategy.

## 0.6.0 · 2026-12-21

- Browse all supplied ads by topic, opening and market. Inspect evidence, export a selection and create a scoped brief before an ad has delivery data.
- Check observations for missing intervals and incompatible evidence. Compare the actual message, proof, opening and reused cards. Test thresholds on labelled pairs without changing policy.
- Preview and confirm opt-in Gemini tagging for a batch. Create editable static designs from local inputs or optional generated copy and backgrounds.
- Rebuild old reports to use the current evidence checks. For legacy observation history [replay original inputs into a new database](docs/ledger.md#reading-a-history-created-before-06). Keep synthetic observations in the demo workspace.

## 0.5.0 · 2026-12-21

### Try it

- Start with an offline decision about two fictional ads. Switch the outcome, compare both versions and edit the detail ad. The workflow map also opens each task separately.
- Run `uv run kit.py launch` or check local tooling with `uv run kit.py doctor --html private/setup.html`.
- Review one permitted image with `first-ad`. Use `match` to inspect exact delivery links, excluded rows, dates, currency and timezone before confirming a new board.

### Trust the result

- Group selection now edits only the visible ads. Draft IDs reserve space for all existing revisions in the supplied inventory, including unmeasured versions.
- Objective filters apply to actual delivery as well as intent. JSONL includes snapshot metadata, evidence and versioned references.
- Repeated tagging trials accept a complete, active-only inventory. Stable identifiers preserve multilingual audience and theme labels. Sending display labels to vision requires an explicit choice.
- Browser regression tests, a cross-platform test workflow and a separate synthetic demo package accompany the release.

### Updating from earlier versions

Regenerate old HTML reports to pick up editor fixes. Re-export scoped history and rebuild any downstream index that used older packets. JSONL readers should handle `snapshot` and `evidence` records and use `stream_version`. Retain earlier snapshots for historical references. Existing brand IDs remain valid.

## 0.4.0

Added a bulk draft editor, design handoffs and dated history for humans and assistants.

## 0.3.0

Connected the brand interview to brief preparation, review and reporting.

## 0.2.0

Added performance comparisons, onboarding examples and model calibration tools.

## Initial release

Local preflight, vision observations and daily delivery analysis.
