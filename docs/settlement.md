# Check the review budget and resolve an uncertain charge

The [review desk](review-desk.md) reserves the maximum cost of a job before it starts. A reservation protects capacity. The provider bill is the authority on what you owe.

The rate table is part of the reviewed release. Its UTC deadline applies to cloud work and does not extend an earlier customer authorization. Review the model names, authority, current price sheet, expiry and per-step ceilings before adopting a later release. A changed sheet needs a new reviewed digest. Do not bypass expiry by changing the system clock or an existing profile.

### What the compact option changes

The [model table](../config/review-prices.json) binds each role to one model. The 29 December 2026 review uses [Google Cloud standard non-global rates](https://cloud.google.com/model-garden/pricing) for PNG and text requests. It keeps the higher January Flash rate during the December promotion. The next rate check is due by 1 April 2027 at 00:00 UTC. Existing authorizations still end on the earlier date stored in each workspace.

| Pair review step | Model | Maximum reservation per step |
|---|---|---:|
| Each individual opening, 2 steps | Flash | USD 0.052 |
| Each label, 2 steps | Flash or compact Flash-Lite | USD 0.052 or USD 0.011 |
| Opening comparison and full comparison, 2 steps | Flash or compact Flash-Lite | USD 0.055 or USD 0.011 |
| Each embedding, 6 steps | Embedding 2 | USD 0.005 |

One evidence-first pair reserves up to USD 0.348 or USD 0.178 with `--compact-reader`. Optional additions reserve up to USD 0.005 for the judge, USD 0.002 for a warehouse search and USD 0.16 for both agent turns. The lower ceiling alone says nothing about accuracy.

Keep the original ledger and receipts. A changed review recipe requires a fresh preview for work that has not started. Review interrupted jobs and outstanding reservations before retrying. A new price table does not reprice completed work. If the table expires, cloud work stops. The offline example remains available.

## Choose once for a new workspace

| Setting on `harness init` | What remains reserved when a job finishes |
|---|---|
| `--metering ceiling` (default) | The full ceiling for each attempted step, until a verified operator records a provider statement. Existing workspaces keep this behavior. |
| `--metering verified` (optional, cloud only) | A conservative estimate for each model step with complete validated counters. Other steps keep their ceilings. A confirmed statement supersedes the estimate. |

Add the setting to the [Advanced setup](review-desk.md#optional-advanced-setup) before initializing. A setup preference, additional workspace or fresh month does not authorize new spend. Keep the same ledger. Closing the workspace to cloud work stays in effect after reconciliation.

For example, 14 attempted steps with a combined ceiling of USD 0.411 consume USD 24.66 of a USD 25 local limit after 60 jobs at that ceiling. The next job will be held. This is an example of the local capacity check, not an invoice or a forecast.

The verified option uses [the reviewed rates](../config/review-prices.json). A complete generation record includes the model version, input, candidate and total token counts. They must balance, including any thinking tokens. A supported embedding or Decision reading needs an input total. The kit rounds up each step to a millionth of USD. A missing meter keeps the ceiling. An inconsistent provider reading can stop new cloud work. A query retains its ceiling because a scan count alone does not establish the charge. Neither option settles tax, currency conversion, discounts, storage, the hosting service or other applications.

## Read the amounts

Run from the kit folder. Use the exact workspace and replace RUN_ID with the identifier printed by the kit.

```sh
uv run --locked kit.py --workspace private/brand harness budget
uv run --locked kit.py --workspace private/brand harness budget RUN_ID
```

- `reserved_usd` includes provider lines recorded by an operator, estimates and remaining holds. The matching breakdown is `confirmed_usd`, `estimated_usd` and `held_usd`.
- `available_usd` is remaining workspace capacity, before any permission, expiry or access checks. A closed workspace shows zero.
- `steps` identifies each attempt in the selected job. `request` is its exact fingerprint. `response_receipt` identifies a received answer. The kit may retain its digest even when permission to use the content is withdrawn.
- `unresolved` counts uncertain deliveries and late responses awaiting investigation. An uncertain attempt holds the job’s full reserve. Avoid sending it again.

## Record one provider statement line

Use this only after a trusted operator matches a final provider invoice or provider support response to this specific attempt. A monthly aggregate, an estimate, an empty dashboard or a timeout cannot prove a charge or its absence. If the match is uncertain, leave the reserve in place.

Keep the original statement in your private finance records. The kit only accepts a short JSON attestation. It cannot independently authenticate a provider statement. The confirmation binds your decision to that one attempt and prevents accidental reuse of the same evidence within this workspace.

Save one record as `private/line.json` with exactly the following fields. This fictional example uses USD 0.001240. Replace all placeholders. Supply the actual digest of the single source record, separate from the request fingerprint. Never include raw invoices, customer data or tokens.

```json
{
  "run": "RUN_ID",
  "step": "opening",
  "request": "REQUEST_FINGERPRINT_FROM_BUDGET",
  "source": "provider_invoice",
  "entry_sha256": "LOWERCASE_SHA256_OF_THIS_PROVIDER_LINE",
  "currency": "USD",
  "amount_microusd": 1240,
  "outcome": "billed"
}
```

Use `provider_support` for a definitive written provider response. An explicit confirmation of no charge requires both `"outcome": "not_billed"` and `"amount_microusd": 0`. Use positive integer millionths of USD for a billed attempt. Do not allocate or convert aggregated charges yourself.

Preview first. No statement is saved by this command.

```sh
uv run --locked kit.py --workspace private/brand harness reconcile RUN_ID --evidence private/line.json
```

Check the run, step, fingerprint, source, previous amount, new job reserve and `closes_cloud`. If correct, repeat with the returned confirmation.

```sh
uv run --locked kit.py --workspace private/brand harness reconcile RUN_ID --evidence private/line.json --confirm CODE
uv run --locked kit.py --workspace private/brand harness budget RUN_ID
```

A matching repeat returns the original receipt. A conflicting line is refused. A charge above its step ceiling or resulting workspace limit stops new cloud work. Keep disputed lines and late conflicting responses for separate investigation.

## What happens to the ad?

A billing receipt settles money only. A missing answer remains missing. A job awaiting reconciliation becomes `reconciled` when its uncertain attempt is accounted for. It cannot be resent. Any still-valid core assessment remains available even if an optional suggestion never arrived. Cancellation and withdrawal stay in effect. A completed assessment remains completed.

For a local failure with verified replies, use [explicit recovery](review-desk.md#queue-and-recovery). The kit reuses exact matching replies and reserves the remaining steps. It never automatically retries uncertain delivery. Keep the ledger and original files together on one trusted host.
