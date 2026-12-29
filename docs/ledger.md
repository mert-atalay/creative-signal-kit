# How the local ledger handles updates

Use the [context commands](context.md) to import a batch, daily delivery and reviewer events, then read the history as of a date. The SQLite file belongs in a private directory. Every import includes a validated batch. Resubmit the same batch when adding only delivery or feedback. A batch may also contain just the revisions you want to add or update. Omitting a revision leaves its history intact.

## What counts as a change

| Record | Identity | How to update |
|---|---|---|
| Workspace | Workspace ID plus a fingerprint of the policy and taxonomy | Voice and stable-ID display edits are compatible. For other changes follow the [upgrade guide](history-upgrades.md). Keep the old files for audit. |
| Revision | Revision ID | Assign a new revision for changed copy, intent, concept, execution, market, parent, experiment, format, placement, completeness or ordered media. Reusing a file or execution must agree with its earlier metadata. Missing parents are flagged and cycles are rejected. |
| Review state | Revision and batch timestamp | Use a later batch for status, last delivery date, rights, claim review or verified inventory state. Verification applies at that batch time. |
| Observation | Revision and observation timestamp | Supply a new observation time for a different assessment. The latest eligible observation supplies all labels together. Missing vision in a later batch leaves prior observations intact. |
| Delivery version | Platform, account alias, usage, day and reporting cutoff | Submit later cutoffs for corrected days. Each account keeps a stable reporting timezone. |
| Feedback | Event ID | Append a distinct event for each response. Repeated events count once. |

For any existing key, identical content is a replay. A conflict rejects the **entire import**, including valid rows in that increment. The receipt reports new versions under `added`. The `duplicate_rows` field counts repeated identical daily facts within the supplied CSV. The [daily CSV reader](analytics.md) expects one reconciled version per use and day per file. Submit two different reporting cutoffs in separate imports.

The ledger checks event shape, revision existence at the recorded time, workspace and version bindings. The operator must verify the finding and reviewer before import. Feedback counts include all declared roles. An event never grants approval, edits a rule or changes a tag.

## Reconstruct a day

Use an inclusive calendar date in `YYYY-MM-DD` form. UTC applies to batch, observation and feedback timestamps. Delivery uses the reporting calendar supplied by the exporter. Only a revision with an eligible batch state appears. A snapshot takes the latest eligible state and observation independently, and counts events through that day. Source dates drive visibility. A late import with an earlier source date can change an earlier snapshot. Save the original output privately when you need the exact report available at a particular time.

In the [fictional delivery](../examples/delivery.csv), March rows carry an April 30 reporting cutoff. An April 29 export has no eligible delivery. If a May 1 correction covers just March 16, a May 1 snapshot takes the corrected row for that use and day. It retains earlier versions of the other days. The two cutoffs appear in separate scopes. No daily fact counts twice.

Delivery groups keep platform, account, currency, objective, attribution, cutoff and timezone together. Rates use the [same denominators as the daily report](analytics.md#calculations). Unresolved, draft and incomplete assignments appear under `unmatched` with a reason. A later eligible revision can resolve a previously unknown alias. Check placement history at source. The ledger cannot verify the real delivery mapping or detect a duplicate under another usage ID.

## Read the evidence

- `intent` records the brief's need and objective. `tags` describe the whole revision. `segments` preserve per-card or timed labels. Delivery belongs to the revision once.
- Look up each tag's `evidence_ids` within that observation's `evidence` list. Pointers identify the source, part, interval and box where available. The original notes stay in the private batch.
- Low-confidence values become `unclear` in the export with their scores preserved. Explicit abstentions retain null confidence. A revision flag can refer to a single segment, so inspect the specific label before comparing examples.
- Missing outcomes yield null totals and dependent rates. A reported zero remains zero. A gap flag only detects missing dates between the first and last supplied days in that group. No flag establishes full coverage.
- `mixed_cutoffs` means several reporting cutoffs remain in the result. Compare like scopes and periods. Supplied delivery describes performance and cannot establish a creative effect.

## Keep the data private

The database stores aliases, normalized metadata, assessment labels, evidence pointers, daily aggregate facts, event references and fingerprints. It omits ad copy, free-text hypotheses, evidence notes, reviewer aliases, raw media and vectors. Use sanitized opaque identifiers throughout. Fingerprints and aliases can still link records. The file has no built-in encryption or user authentication. Use trusted local storage and restrict access to the database, temporary files, backups and exports. Handle withdrawal by rebuilding from permitted sources and retiring affected copies under your retention rules. See [privacy and responsible use](../SECURITY.md).

## Reading a history created before 0.6

Older observation rows lack the evidence audit marker. Their tags are withheld from new summaries and suggestions. Look for `needs_evidence_reaudit`. Keep the old database and snapshots for reference. Use a **new SQLite file** and replay your permitted original batches, delivery and feedback in time order. Importing an unchanged observation into its original database is idempotent and will not replace that record. Check the resulting evidence and decisions before using them again.

An offer from before 1.7.0 is different. The history never kept the sentence it came from, so nobody can check it again. A new summary leaves out that one label, marks the row with `needs_offer_reaudit` and keeps all others. Label the ad again and import it to get its offer back.

## Automatic imports and receipts

[Workspace learning](learning.md) adds performance import receipts, usage bindings, optional decision details and generation receipts to the same SQLite event history. Free-text takeaways are private local dashboard notes. They are excluded from the compact AI packet and the standard machine export. A generation receipt records the scope, evidence identifiers, guidance and sharing status. It is not a copy of the generated ad or a certificate that a model followed the suggestion.
