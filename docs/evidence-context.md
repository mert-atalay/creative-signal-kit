# Carry the right result into a new draft

An operator can link a measured ad to a delivery assignment and a cost metric. A new brief, local writing packet, compatible generation preview and learning dashboard can then read that observation. You keep the original target and correction history. A measurement describes one test. Evidence of a cause or a reusable lesson requires separate review.

## Read before linking

Use an authorized local workspace. These examples use a fictional studio with a chosen brief, an imported ad version and a confirmed result. See [what happened to this brief](brief-results.md) to prepare those records.

```sh
python kit.py --workspace private/studio evidence
python kit.py --workspace private/studio evidence --purpose blind
```

The first command reads the saved files and current ledger without polling the inbox, rebuilding a page or contacting a provider. The second intentionally withholds history. Keep it out of the first visual reading. A file on disk or a conversation summary can refer to an earlier version.

## Verify the link once

```sh
python kit.py --workspace private/studio link-evidence \
  --brief-id brief-001 --assignment ad-003 --metric cost_per_inquiry
```

Check the exact ad revision, assignment, measurement dates, market, objective, original target, currency, timezone, attribution and event definition in the preview. Name one assignment using an opaque local alias. If the same delivery is also in the learning ledger, use its exact `usage_id`. For a My ads export, the first version of `ad-003-v1` uses the delivery alias `ad-003`. Read the exported records to confirm. A local alias does not grant access.

Only when the event truly means an inquiry at that cost, repeat the command with `--confirm CODE` using the preview’s `confirmation` value. Use `cost_per_qualified_inquiry` only for an equivalent confirmed definition. Never assume a website lead and a CRM-qualified inquiry are interchangeable. A changed preview requires a fresh read. One assignment belongs to a single choice. An existing mapping cannot be silently repurposed for a different choice or ad.

```sh
python kit.py --workspace private/studio evidence --assignment ad-003 \
  --brief-id brief-001 --revision ad-003-v1 --metric cost_per_inquiry
python kit.py --workspace private/studio next-briefs --assignment-id ad-003
python kit.py --workspace private/studio packet brief-synthesis \
  --assignment-id ad-003 --output private/proposed-brief.md
```

The draft commands use the workspace’s configured primary metric. A consideration brief defaults to outbound click-through rate unless the workspace specifies another metric. Configure `primary_metric` when setting up the workspace if the planned question is cost per inquiry. Changing the current preference never rewrites the target that was frozen on the chosen brief. A targeted read with `evidence --metric` inspects an alternate supported scope without changing the workspace.

## How to use the result

- `observations` holds current records with source and earlier receipt IDs. Monetary fields ending in `_minor` use hundredths with the indicated currency. A measured zero has a result count of zero. A cost with no measured denominator is null.
- `confirmed_assignment` identifies an explicitly linked observation from the local chosen-result history. `delivery_verified` means the other ledger also matched the actual revision identity, assignment, scope, dates, spend, impressions and result counts. An observation that matches both stores counts once.
- `excluded` explains missing links, incompatible metrics, pending corrections, unprocessed inbox files, different scopes and conflicting measurements. Withhold those results. Check the named source, synchronize authorized files if needed and rerun the command. The lookup never refreshes a broken mapping by guessing.
- A named assignment cannot inherit a different experiment’s instructions. An unscoped request with multiple eligible assignment observations asks you to select one. The other groups in My ads remain workspace-wide context.
- `reviewed_guidance` belongs to the separate [learning process](learning.md). Keep operational hypotheses and observations separate from validated directions. A confirmed link creates no reviewed guidance by itself.

Before applying the link to a recommendation, check the complete outcome and source. After a corrected export the old observation is withheld. Confirm the correction through the existing brief result command. If the ad version, placement, measurement rule and assignment still match, the next read can use only the corrected observation. Any second delivery source must also agree. Link details live in `ads/evidence-links.json`. Measurements stay in `ads/brief-results.jsonl`. Reviewed instructions and generation receipts stay in the workspace learning database.

## Local and remote boundaries

A fresh local `packet` or `next-briefs` job, including `ads/to-brief.json`, may contain private outcome details. The saved opening comparisons in that job are restricted to the working brief’s market. Other workspace-wide report sections can span markets. Only use those local files with an assistant authorized to see the workspace. Do not paste a local job into a remote writing request. A `write` request can send a bounded outcome category only when sharing context is enabled and the normal upload requirements are met. Static generation keeps the measured observation local and binds it into the preview fingerprint. Existing approved learning directions have their own preview rules. Use `learn sync` to refresh the dashboard. Its linked result is a dated, fixed workspace summary. Dashboard filters apply to the records below it. Replacing a label archives the previous reading privately under `ads/reading-history/`. Apply the same retention and removal rules as for the source workspace.

The local result writer uses a persistent lock file and an operating-system lock that releases on process exit. After an interrupted save, first read the brief history to see whether the original result is already recorded. Do not remove a live lock. An older build may leave an exclusive marker. Follow the [read-only check and manual recovery steps](brief-results.md#recover-an-interrupted-result-on-one-computer) before resuming imports or updates. This mechanism targets a trusted single-host workspace.

## Check an offer before counting it

```sh
python kit.py --workspace private/studio review-offer --revision ad-003-v1
```

Use the current, complete, documented single still. An earlier response’s `code` can be supplied with `--expected` to reject changed evidence. The operation checks the saved reading and original bytes. It does not run OCR or approve a campaign. A missing field, conflicting monetary units, different cited minimums or incompatible qualifiers must stay out of confirmed totals. A discount may still count as a creative cue. For a fresh interpretation use [the offer reread workflow](offer-reread.md). If the reader omitted a condition entirely, a locally valid quote cannot establish what the reader missed. Always inspect the original for consequential terms.
