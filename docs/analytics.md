# Compare creative performance

The [delivery dashboard](metrics-preview.png) shows the selected outcome beside its denominator and compares labelled groups on zero-based bars. Expand a group for weekly values.

Run these commands from the checkout with the project environment active. Both read local files and print JSON.

```sh
python kit.py analyze examples/driftloom.json examples/delivery.csv --split messaging_theme
python kit.py analyze examples/driftloom.json examples/delivery.csv --split location_id
```

Add `--html` with a new output path to save a self-contained report. Open the file locally and expand a group under **Weekly delivery** to see its Monday-to-Sunday comparisons.

```sh
python kit.py analyze examples/driftloom.json examples/delivery.csv --split messaging_theme --html private/metrics.html
```

The [fictional CSV](../examples/delivery.csv) covers March 16–29, 2026, UTC, with a reporting cutoff of April 30. Both revisions use the `small_repairs` theme. Try `--split headline_tactic` to separate the feature headline from the question.

| Week starting | Northport outbound CTR | Lakeside outbound CTR | Both locations, as delivered |
| --- | ---: | ---: | ---: |
| March 16 | 140 / 7,000 = 2% | 210 / 21,000 = 1% | 350 / 28,000 = 1.25% |
| March 23 | 105 / 7,000 = 1.5% | 315 / 21,000 = 1.5% | 420 / 28,000 = 1.50% |

Overall response rose by 0.25 percentage points while Northport’s rate fell. Lakeside received three quarters of the impressions. A simple average of the two local rates hides the change. Each headline ran in a different location, so the effect of changing the headline is unknown. A useful next test compares both headlines within each market.

## Prepare a delivery file

Use the header names from the example. You can add the grouping columns below and an optional <code>timezone</code> column with the same IANA identifier on every row. UTC is the default. Mixed reporting zones are rejected. The command accepts UTF-8 CSV up to 32 MiB and 100,000 data rows. Each row covers **one delivery use for one account day**. Supply a single reconciled export, excluding totals, breakdown subtotals, cards, individual events, contact details and credentials. Use local aliases for accounts. Keep both the JSON and HTML private. They include these aliases and creative labels.

| Fields | What to supply |
| --- | --- |
| `workspace_id`, `platform`, `account_ref`, `usage_id` | The batch workspace and stable local identifiers. A use refers to one delivery assignment. Two placements need separate uses. |
| `campaign_id`, `adset_id`, `comparison_group` | Optional local aliases. Use a campaign for each ad set. A comparison group identifies a comparable audience or test condition. It may also stand alone. Blank rows stay separate from named groups. |
| `day`, `data_through` | Reporting calendar dates in YYYY-MM-DD form. The reporting cutoff includes the delivery day or falls later. |
| `revision_id` | Exact batch revision at delivery. Leave blank for mixed or unresolved assignments. |
| `currency`, `spend` | Three uppercase letters and a nonnegative amount in currency units with at most 12 integer digits and six decimal places. |
| `objective`, `attribution` | Objective and versioned reporting policy. Change the policy label when the event, source, window or counting rules change. |
| `impressions`, `outbound_clicks` | Delivered impressions and eligible outbound clicks. These counts are required. |
| `inquiries`, `qualified_inquiries` | Optional deduplicated, closed-cohort counts attributed to this use and click day. Qualified inquiries are a subset of reported inquiries. Leave unavailable counts blank. |

Identifiers and policy names start with a lowercase ASCII letter and contain up to 71 lowercase letters, digits, underscores or hyphens. Counts are nonnegative whole numbers up to ten digits. The example policy `click7-qualified14-v1` assigns each inquiry to one eligible click within seven days and allows fourteen more days to qualify. The contributor checks cohort maturity, privacy, deduplication and control totals before export. The command reads the policy label and supplied counts. It has no access to underlying events or source controls.

Within the workspace, platform, account, usage and day identify a fact. Repeated equivalent facts count once and increment `duplicate_rows`. Conflicting records stop the report, even when the currency or reporting policy differs. Use a corrected replacement file for late changes. The importer cannot detect overlapping facts under different usage IDs. See the [connector guide](connectors.md) for source checks.

## Use a workspace

Pass `--workspace private/my-brand` before `analyze` to use the first configured reporting split and see the primary result for each scope. Use `--split` to override. The CLI applies the configured confidence floor, like the visual board. Drafts stay in a separate reconciliation bucket and never receive delivery credit under a guessed tag. A selected category without labels remains missing.

## Read the report

Each entry in `scopes` keeps one platform, account, currency, objective, attribution policy, cutoff and combination of grouping aliases together. Keep the same group assignment for a given usage alias across imports. Correcting an earlier ungrouped series requires an [isolated replay](history-upgrades.md#moving-from-100-to-101). The board also offers a combined view for reporting. The analytics JSON returns individual scopes to prevent double counting. Spend and costs use that scope’s currency. Dates describe the rows present. Missing days remain absent. Coverage is always `supplied_rows_only`.

Each scope has `totals` and a list of `groups`. Choose one split per run.

- Use `revision_id`, `execution_id`, `concept_id`, `format`, `location_id` or `placement` for batch metadata. Location and placement describe the version supplied in the batch. Check the historical assignment before using them to interpret delivery.
- Use an axis present in `vision.axes`, such as `messaging_theme`, `hook_tactic` or `proof_type`, for recorded observations. A tag describes the whole revision. Each carousel and video receives its delivery once.
- Groups with a null `value` retain the spend for `unmatched` revisions, `incomplete_revision` records, a `draft_revision` or a `missing_annotation`. Recorded `unclear` and `inapplicable` values stay distinct.

Group `weeks` start on Monday. A week is `balanced` when each observed usage and revision pair has seven daily records in that group. The report gives `outbound_ctr_change_pp` only for mapped groups in adjacent balanced weeks with identical pairs and defined rates. It subtracts the earlier rate from the later one in percentage points. A balanced week can still omit an entire usage from the source.

### Calculations

Every ratio uses sums across the relevant rows. Spend is an exact decimal string. JSON ratios round to six decimal places. The HTML tables use shorter display precision. A zero denominator yields JSON `null`. A missing outcome leaves its total and dependent rates null for that aggregation. An observed zero stays zero.

| Output | Calculation |
| --- | --- |
| `outbound_ctr_pct` | 100 × outbound clicks / impressions |
| `cpm` | 1,000 × spend / impressions |
| `cost_per_outbound_click` | Spend / outbound clicks |
| `inquiries_per_100_clicks` | 100 × inquiries / outbound clicks |
| `cost_per_inquiry` | Spend / inquiries |
| `qualification_pct` | 100 × qualified inquiries / inquiries |
| `cost_per_qualified_inquiry` | Spend / qualified inquiries |

The example spends USD 595.00 for 70 qualified inquiries, or USD 8.50 each. The report describes the supplied delivery. A difference can reflect allocation, timing, audience mix or an edit. Check those explanations before making a creative decision.
