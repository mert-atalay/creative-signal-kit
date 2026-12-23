# Read-only connector design

Use this integration contract when adding a data provider to Creative Signal Kit. The bundled CLI reads local files and produces standalone reports. The application host owns authorization, storage and scheduling. It makes no assumptions about which endpoints, permissions or report fields a particular provider offers. A connector must declare what it can actually read for the authorized scope.

The smallest useful integration can be a local delivery export and an authorized creative inventory. A live API and a downstream outcome feed are optional.

## Use a warehouse export

The kit can read a file export from a warehouse such as BigQuery. You can skip this step for planning or reviewing drafts. No warehouse credentials go into the kit.

1. **Identify the creative that ran.** Create a [verified inventory](board.md#use-your-own-data) with its workspace, markets and exact creative versions. A draft alone cannot establish delivery.
2. **Export daily results.** Match the [CSV fields](analytics.md#prepare-a-delivery-file). Keep one row per ad use per day. A single creative may run in several places. Give each distinct use its own `usage_id` and keep the same `revision_id` only when the creative is identical.
3. **Check the match.** In the [fictional CSV](../examples/board/delivery.csv), the use `use-field` points to revision `field` in the [inventory](../examples/board/batch.json). Match by verified identifiers. A similar headline is insufficient.
4. **Build a snapshot.** After [installation](../README.md#run-locally), try the file pair below. This version omits image previews. For your own files, also supply your brand settings as shown in the [board guide](board.md#use-your-own-data).

```sh
python kit.py board examples/board/batch.json examples/board/delivery.csv --output private/from-files.html
```

Check excluded spend and reconcile the totals before comparing ads. To refresh, export again and use a new output filename. Live queries and automatic refresh require a connector and scheduler that you supply. The rest of this document describes how to design that integration.

## Pick a source mode

| Mode | What enters the workspace | What to verify |
| --- | --- | --- |
| Fixture | Synthetic inventory, creative references and daily delivery | Fixed expected results and no network access |
| File import | An authorized export with a schema and scope manifest | File type, size, headers, date range, currency, time zone, grain, completeness and provenance |
| Provider API | Read-only inventory, creative metadata, delivery reports and optional permitted previews | Granted scope, supported fields, pagination, history and known reporting limits |
| Aggregate outcomes | Voluntarily supplied, verified counts from the contributing business | Attribution policy, cohort date, maturity, deduplication, privacy status, control totals and eligible join grain |

Implement the same normalized output for each mode. Keep source provenance on every row. Two imports for the same delivery are alternatives to reconcile. Never sum them as independent delivery. A workspace can designate one authoritative source per measure, account, time range and breakdown.

For file imports, reject unexpected personal fields, secret-bearing columns, malformed values and mixed grains before storing rows. Treat text as data. Never execute spreadsheet formulas or follow links found in a file automatically. An import with no declared scope is an unverified sample.

## Separate responsibilities

1. **The host** authenticates the operator, verifies workspace membership, binds the selected accounts to that workspace and creates a limited read session.
2. **The adapter** declares supported reports and translates authorized reads into typed pages. It has no method to edit campaigns, publish creative, change budgets, upload audiences or send outcomes back.
3. **The importer** validates the pages, checks coverage, maps identifiers, reconciles totals and commits a complete generation to local storage.
4. **The report layer** reads published generations through a workspace-scoped query boundary. It receives neither provider credentials nor arbitrary access to provider URLs.

### Example interface

Illustrative Python types express the contract. A production adapter should use a separate validated row type for each stream. The host binds each session to one workspace, provider connection and account.

```python
from dataclasses import dataclass
from datetime import date, datetime
from typing import Literal, Mapping, Protocol

Stream = Literal["inventory", "creative", "delivery", "outcomes"]
Value = str | int | bool | None  # Decimal amounts travel as exact strings.

@dataclass(frozen=True)
class Capability:
    stream: Stream
    fields: tuple[str, ...]
    breakdowns: tuple[tuple[str, ...], ...]  # Supported combinations
    history: Literal["current", "historical", "unknown"]
    pagination: Literal["cursor", "single", "other"]

@dataclass(frozen=True)
class Request:
    stream: Stream
    start: date
    end_exclusive: date
    timezone: str
    fields: tuple[str, ...]
    breakdown: tuple[str, ...]
    attribution_policy: str | None

@dataclass(frozen=True)
class Page:
    rows: tuple[Mapping[str, Value], ...]
    next_cursor: str | None
    terminal: bool
    coverage: Literal["complete", "partial", "unknown"]
    snapshot: str | None
    data_through: datetime | None
    warnings: tuple[str, ...]

class Reader(Protocol):
    def capabilities(self) -> tuple[Capability, ...]: ...
    def read(self, request: Request, cursor: str | None) -> Page: ...
```

Use half-open date ranges in the declared time zone. A current inventory snapshot still needs an observation time. It cannot prove historical coverage. Reject unsupported field combinations before reading. Requesting a different measure or a coarser breakdown requires an explicit change of report scope.

`terminal` means there are no more pages. `coverage` describes the source's ability to cover the requested scope, independently of page count. An unknown cutoff stays unknown. Exclude that stream from time-sensitive comparisons until the source confirms its cutoff. Normalize failures into actionable categories such as authorization lost, unavailable report, expired cursor, temporary limit, schema change and incomplete inventory. Error messages should name the affected stream and action without retaining raw response bodies.

## Bind authorization and content rights

Use the provider's supported consent mechanism and the least read access needed. Keep credentials in the host's secret store. Give adapters a scoped transport or an opaque session handle. Limit transport operations and destinations to approved reads, regardless of HTTP verb. Do not accept an arbitrary endpoint from a report, file or user-supplied cursor. Strip credentials from diagnostic messages.

- Verify membership and account grants at job start, on resume and before publication. Bind saved cursors to the connection, workspace, account and request. Protect cursors as secrets and keep them out of logs and exports.
- Isolate caches, object paths, queues, checkpoints, indexes and database keys by `workspace_id`. Validate every parent-child reference in the same workspace. Derive workspace scope from the authenticated session and reject conflicting input.
- Treat the right to read metadata, display a preview, cache a file, derive a thumbnail, analyze content and redistribute an asset as separate grants. Honor the most restrictive applicable grant and its expiry. An accessible URL alone proves none of these rights.
- Prefer authorized references over stored media. Never persist signed URLs as durable identifiers. Resolve previews on demand after checking permission. If a preview expires or rights are unclear, show a placeholder. Do not scrape a replacement.
- Keep only approved creative fields, limited source keys, reporting dimensions and aggregate measures. Exclude person-level events, contact information, audience membership, tracking parameters and raw authentication responses. Redact sensitive fields from telemetry, diagnostics and exports.

## Prove inventory coverage first

Define the expected inventory for each report. “Active now,” “delivered during the period” and “all historical creative” are different populations. Use a complete, authorized manifest for that population, or an equivalent independently verifiable enumeration. The manifest specifies the account scope, period, object types, filters, treatment of archived items, observation time and expected keys or control counts.

Reconcile returned keys to the manifest and delivery references to inventory. Verify that the expected accounts and pages were actually read. Check for dropped filters, unknown archived coverage, unsupported object types and access restrictions. A successful response or a matching count alone is insufficient if the key sets disagree.

| State | Required behavior |
| --- | --- |
| Complete and reconciled | Publish the requested scope with its coverage record. |
| Confirmed empty | Show empty inventory only when an authorized complete enumeration and its controls agree. Empty inventory does not establish zero spend or outcomes. |
| Partial, missing or unverifiable | Block complete-library claims, rankings, absence-based deletions and “unused creative” recommendations. Show affected scope, last verified cutoff and reason. |
| Preview unavailable, metadata verified | Retain the verified entry and any valid metrics. Suppress the preview and any analysis that requires it. |
| Authorization revoked | Stop reads and deny access to affected cached content immediately. Apply the agreed removal policy. |

For example, an active-only listing can omit ads that delivered earlier in the month. If a historical delivery key is missing, keep the unmatched amount in reconciliation and withhold the historical leaderboard. A clearly labelled diagnostic view can show permitted partial totals. Continue serving a previous verified snapshot only if access and retention still allow it, with the old cutoff visible.

## Read pages and publish safely

1. Freeze the request, capability version, schema version and scope. Create a run record and staging area. Use a stable source snapshot when offered. Otherwise record the observation interval and verify consistency with control totals or repeat reads.
2. Start at the first page. Validate its schema, ownership, dates, currency, units and breakdown. Keep nulls distinct from zero, suppressed, unsupported and pending. Represent money in exact decimal values with a currency code.
3. Stage the validated page and checkpoint together. Deduplicate identical repeated rows by their full natural key. Quarantine conflicting duplicates within one snapshot. Never increment totals just because a page was retried.
4. Follow opaque cursors until an explicit terminal page. Reject a repeated cursor, a missing continuation on a nonterminal page, a changed snapshot or a terminal page with a continuation. A page limit or timeout is an incomplete run.
5. Respect provider backoff instructions. Bound retries with jitter for temporary failures. On cursor expiry restart the affected snapshot in fresh staging unless consistent resumption is guaranteed. Stop on permission loss or incompatible schema.
6. Verify inventory, join cardinality, reporting coverage, source controls and freshness. Publish the validated generation and its manifest atomically. Keep failed runs out of normal reporting. A late older run must never replace a newer verified generation.
7. Re-read an agreed overlap for late changes. Replace corrected rows within the verified scope and recompute dependent reports. Record the revision time, old and new cutoff and affected ranges. Never append a second copy of corrected delivery.

## Store facts at their native grain

Use internal identifiers scoped to the workspace. Keep provider identifiers in a restricted mapping table keyed by workspace, connection, account, object type and source key. Never use a display name, media URL or content hash as the sole identity of a delivery use.

| Logical record | Key and purpose |
| --- | --- |
| Run and coverage manifest | Scope, source, request fingerprint, generation, schema, observation time, data-through time, expected and actual coverage, status and redacted warnings |
| Creative hierarchy | `concept_id` → `execution_id` → `revision_id`, with versioned metadata and provenance |
| Media membership | `revision_id`, slot or card position, role and `asset_id`. Repeated assets retain each position. Rights and expiry attach to the asset and its permitted uses. |
| Usage mapping | `usage_id`, effective interval, `revision_id` and `location_id` where known. Reject overlapping assignments that would duplicate credit. |
| Delivery fact | Usage, reporting day and time zone, report definition, breakdown dimensions and values, currency and source scope. Keep overall totals separate from breakdown rows. |
| Verified outcome fact | Authorized grouping key, cohort date, event, attribution policy, maturity, suppression state, count and source scope. Never manufacture finer-grained mappings. Carry suppression through derived totals, comparisons and exports. |

Include `workspace_id` in all keys and foreign keys. Keep generation history separate from the logical row key. Queries select one verified generation per scope. Compare spend and counts to source totals before joining to media membership. See [How to compare creative](analytics.md) for the corresponding reporting rules.

### Corrections, removal and retention

Set retention periods by data class and authorization before importing. Expire temporary files, staging rows, previews and diagnostic records independently. Restrict backups and apply the same deletion policy on restoration.

A source object going inactive is a delivery state. Preserve permitted historical facts and close the effective mapping when supported by evidence. A missing page, failed lookup or reduced permission cannot establish deletion. Accept explicit removal events or verified complete inventory differences only where the source defines absence as removal.

For a rights withdrawal or authorized deletion request, block access first. Remove affected originals, derivatives, caches, search entries and queued work. Rebuild or suppress dependent reports where required. Keep only permitted, minimal removal evidence and prevent stale jobs or restored backups from republishing removed content. Local removal never issues a provider delete.

## Acceptance scenarios

Run these against synthetic readers and disposable workspaces before connecting an authorized source.

| Simulated input | Expected result |
| --- | --- |
| Two workspaces share the same external account and creative keys | Queries, previews, resumptions and exports remain isolated. Cross-workspace references fail. |
| An active-only inventory omits a usage with historical spend | The affected historical ranking stays unavailable. The unresolved spend appears in reconciliation. |
| An empty first page has a continuation | The importer reads the next page and makes no empty-inventory claim. |
| A page repeats after a temporary limit, then its cursor loops | Identical facts count once. The loop stops the run. No partial generation replaces a verified one. |
| A cursor expires while a mutable report changes | Fresh staging starts. Rows from different snapshots never combine. |
| Two cards share one asset and the report contains an overall row plus placements | Both card positions survive. A selected report counts the delivery exactly once. |
| A corrected day arrives after publication | Reimport changes only the covered facts. Running it again produces the same totals. |
| An outcome file supplies location totals only, with one suppressed cell | No ad-level allocation or recovery of the suppressed value from totals. |
| A preview grant expires while metadata access remains | The preview and derivatives become unavailable. Authorized metadata survives. |
| Access is revoked during import or a deletion races a queued refresh | Publication fails closed. Cached content is blocked and stale work cannot restore it. |
| A file contains contact columns or a reader attempts an unsupported write | The host rejects the operation before persistence or dispatch. Logs contain no sensitive payload. |
