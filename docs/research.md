# From report to design decision

We studied visible workflows in Motion and its public documentation, then designed independent requirements. This is a product benchmark. It contains no customer exports, ad examples from the service, screen captures, private links, proprietary weights or reconstructed scores. Products and names belong to their owners. No affiliation or certification is implied.

**What we want to do better** is make each recommendation traceable from a customer question to a specific creative detail, its local eligibility and the result of changing it. Measure the difference in a blind trial. A feature list cannot establish which product works better.

## What we examined

The following is a functional map of an authorized project review on 21 December 2026. Report names, defaults and availability can change. We read the exposed controls and representative details. We did not run the paid AI assistant, save report changes, inspect private endpoints or test every combination of filters.

### Twelve report questions

| Question a strategist asks | Split or observation to retain | Requirement for this design |
|---|---|---|
| What performed best? | Creative, objective, metric, reporting period | Show sample size, mix and the exact revision. Explain rank eligibility. |
| What is active? | Effective status, last delivery and placement | Distinguish enabled, delivering, recent, paused and unknown. Surface stale records. |
| Which launches merit attention? | Launch cohort, target, time in market | Compare at equal maturity. Preserve untested and low-delivery work. |
| What kept viewers past the opening? | Opening tactic, early play and impression denominator | Link the first claim, visible action and audible opening to precise time windows. |
| What earned a click? | Outbound versus other clicks | Inspect destination visits separately. Never call every click a lead. |
| Which copy did the work? | Primary text, title and common artwork | Detect single-variable tests and unresolved combinations. Keep copy language and version. |
| Which ad type worked here? | Still, sequence, video and placement | Compare within the same objective. Control for placement and local mix. |
| Was it the landing experience? | Destination, message and observed conversion | Match the promised action to the version of the destination. Report broken continuity separately. |
| Where does video lose people? | Attention, retention, response and outcome | Align the retention curve with edits, speech and product reveal. Flag hypotheses for a recut. |
| What is working in still images? | Layout, headline, traffic, outcome | Pin a visible detail. Is the value legible without the post copy? |
| Is a shorter cut worth testing? | Length buckets and normalized play milestones | Compare the same story across cuts at equal elapsed time and percentage. |
| What changed since last week? | Equal intervals and movements in exposure | Separate launches, pauses, edited revisions and continuing ads. Show incomplete days. |

Motion documents how to group and filter reports and how to review a launch using configured outcomes. [Report setup](https://help.motionapp.com/articles/8117337346-building-your-first-report-in-motion) · [Launch analysis](https://help.motionapp.com/articles/4269658766-understanding-launch-analysis-signals)

### Eight creative pattern splits

Motion separates creative properties into visual, audience, message and opening categories. Its documentation describes brand-relevant values that can adapt to an account. [AI tagging](https://help.motionapp.com/articles/7915043376-getting-started-with-ai-tagging-in-motion)

| Observed split | Field here | Extra question for this kit |
|---|---|---|
| Asset type | `asset_type` | What was produced, independent of file extension? |
| Visual format | `visual_format` | Does the opener use the same composition as the rest? |
| Messaging theme | `messaging_theme` | Which need, benefit, objection and evidence sustain it? |
| Hook tactic | `hook_tactic` | Which precise words or action create the opening? |
| Headline tactic | `headline_tactic` | Is it a different mechanism from the opening? |
| Intended audience | `intended_audience` | Is the intended situation actually signalled? Never infer demographics from a face. |
| Seasonality | `seasonality` | Does the message expire in this market? |
| Offer type | `offer_type` | Can the referenced offer be substantiated here today? |

Show these alongside objective, location and format. Custom groupings should be versioned mappings with an owner. A revised category cannot silently change a historical report.

### Other surfaces

- **Home and discovery.** Reviewed the top and recently introduced theme filters, inspiration previews, organic and saved views, following, trends and creator discovery. Require an inspiration record to distinguish an idea someone observed from material licensed for use. A popular example is a research lead.
- **Leaderboard.** Reviewed the scaling, declining, newly launched and recently paused states. Pair each movement with its timing and coverage limitations during analysis. Distribution change and effectiveness change are separate.
- **Theme detail.** Reviewed summaries and drill-downs for live examples and historical performance. A theme can span multiple placements. Count each use once in overall totals and disclose the qualification rule behind any hit rate.
- **Single creative.** Reviewed overview, performance, comments, transcript and notes panels on a video. Keep comments access-controlled, aggregate them before analysis and separate a timecoded observation from a reviewer's hypothesis. Keep placement and permitted aggregate audience breakdowns separate from visual inference. [Creative detail guide](https://help.motionapp.com/articles/3252331638-creative-insights-for-meta-tiktok)
- **AI workspace.** Reviewed the entry surface only. No conversations, uploads, agents, account settings, billing or external actions were initiated. The [LLM skills](../skills/README.md) are original templates for users to run with their own providers.

## Product decisions

A reviewer should be able to answer “Why this finding?”, “What would change the decision?” and “Who can clear it?” Pair the exact asset or time span with an explanation, an evidence state, and a suggested next test. Missing evidence earns an explicit unknown. A campaign owner can challenge the tool without silently retraining it. These checks guide evaluation. See the [benchmark protocol](evaluation.md) and [metric definitions](analytics.md).

## How the reference repositories informed this kit

The comparison below reflects the public repositories reviewed on 21 December 2026. These are independent implementations of workflow ideas. No reference source, sample advertisements, logos or vendor screenshots are included.

| Reference | What was useful | How to try the corresponding idea here |
|---|---|---|
| [Google Marketing Solutions · ABCDs Detector](https://github.com/google-marketing-solutions/abcds-detector) | The README distinguishes computed features from model judgements and uses an architecture diagram to explain how they fit. The feature repository separates the criteria from the runner. | Change one [field goal](../examples/benchmark/criteria.json), then inspect the measured geometry separately from the model comparison in [the benchmark](benchmark.md). |
| [Creative Asset Generator](https://github.com/itallstartedwithaidea/creative-asset-generator) | A navigable module catalogue and a placement-validation workflow make a large tool easier to approach. Its README identifies the project as proprietary. | Set independent placement dimensions and safe rectangles in [your brand profile](workflow.md). Decoded facts, supplied geometry and estimates are treated differently. No rules or code from this project are bundled. |
| [GoMarble · AI Ads OS](https://github.com/gomarble-ai/ai-ads-os) | Natural-language entry points and individual tasks are a good way to help a first-time user. The [fatigue workflow](https://github.com/gomarble-ai/ai-ads-os/blob/main/commands/meta-creative-fatigue-detection.md) considers more than one indicator. | Start with the [interview](../skills/brand-onboarding/SKILL.md). Look for a paired-window review flag on the [board](board.md). The flag uses signals available here and cannot identify the cause of a decline. |
| [Ads Creative Analyzer](https://github.com/harshal-nelge/Ads-Creative-Analyzer) | A short setup path and an explicit distinction between prompts and analysis logic help developers attach another model. | Use the [observer interface](../src/creative_signal/provider.py). Inspect the evidence behind individual tags rather than relying on a single overall score. |

The kit adds original screenshots from working reports. Everything shown in this repository uses fictional examples. The [creative board](board.md) and the [calibration guide](calibration-playbook.md) are the shortest paths to reproduce those reports.
