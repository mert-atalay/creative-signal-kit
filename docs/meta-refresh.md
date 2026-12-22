# Schedule a read-only Meta refresh

Use this optional command when one known ad has a verified creative, placement and reporting period. It reads the ad's daily delivery and verifies the account currency and timezone through the [existing Meta exporter](meta.md). It writes a completed CSV to the configured [learning inbox](performance-import.md). Running a draft, briefing or dashboard never initiates a Meta request.

**Outcome limits.** The file contains spend, impressions and outbound clicks. Inquiries and qualified inquiries stay blank. Use your own reconciled export for downstream outcomes. Do not give the same delivery a second usage alias to add conversions. That would count the delivery twice. Choose one authoritative feed for each use and day.

## Preview the mapping

Use the installed Python environment and a private workspace. Run `learn init` with your operator-reviewed shared inventory and an existing inbox. The inventory must contain the exact fully bound, non-draft revision. A first-time [confirmed match](first-ad.md) can supply a verified batch. Pair-only inboxes need a shared inventory before this source can run. Check the actual media, account, market, objective, attribution policy, dates and relevant permissions independently.

```sh
python tools/meta_refresh.py --workspace private/brand \
  --account-ref paid-local --usage use-one --revision version-one \
  --objective consideration --currency CAD --timezone America/Vancouver \
  --api-version vXX.0 --since YYYY-MM-DD --valid-until YYYY-MM-DD
```

Replace the aliases, version, dates, reporting timezone and currency with verified values. The command defaults to a **local preview**. It displays the planned window and requests without connecting, writing a file or needing a key. The default endpoint is the previous completed day in the selected account timezone. The mapping start and validity end are inclusive. The command stops outside that period. A first run must cover at most 31 completed days, including any missed period and overlap. Reconcile older history separately.

For campaign-level comparisons, keep the same [local grouping aliases](meta.md#keep-the-right-comparisons-together) on previews and authorized reads. The job binds those aliases to the usage alongside the ad and creative. Regrouping a continuing series blocks the next fetch.

## Authorize one invocation

Only with permission to read the ad and its account metadata, provide `META_ACCESS_TOKEN` and `META_AD_ID` in a private process environment. Follow the [access and alias requirements](meta.md#before-connecting). Never put either value in arguments, scheduler logs or source control. Supply a supported API version explicitly.

Repeat the reviewed command with **both** `--fetch` and `--confirm-mapping`. This is the operator's confirmation that the ad ID, account alias and creative really match. Provider metadata alone cannot establish the creative mapping. The command uses read-only requests, never changes campaigns and never retries errors automatically. A failed request, unresolved day, uncertain click count, unexpected account currency, timezone mismatch or changed local inputs block publication.

## When a scheduled report has gaps

Pause the schedule. Check [which missing fields can be independently confirmed](meta.md#resolve-a-sparse-report). If verified, preview once with the relevant `--confirmed-zero-day` or `--confirmed-zero-clicks` dates, `--zero-reference` and `--zero-through` set to the exact preview cutoff. Check the date list and repeat with both authorization flags. A private `.zeros.json` receipt accompanies any reconciled CSV. Resuming a schedule requires removing all four reconciliation options. A later cutoff needs fresh evidence for any recurring gap, even in an overlapping reporting period. A changed confirmation cannot silently carry forward.

## Repeat daily

Have an authorized operator run that same bounded command once per account day using their own scheduler. Use the environment’s Python executable, project working directory and secure credential injection. The kit installs no job. A successful file is picked up by `learn watch`, the next `learn sync` or workspace drafting. No automatic fetch occurs inside those paths.

- **Latest export.** Keep the newest generated CSV for that use in the inbox. Its cutoff and file fingerprint are the local watermark. An unchanged cutoff with a matching mapping skips the request. Do not rename, edit or replace generated exports. The file system must support local hard links. The scheduler should run a single writer per use.
- **Corrections.** Each new cutoff re-reads up to seven earlier completed days by default. Use `--overlap-days` from 1 to 30 to change this. A later cutoff replaces matching daily facts in history. The ledger keeps earlier source cutoffs as distinct reporting groups. Compare like periods and review [how corrections work](ledger.md).
- **Changes.** Changing the provider ad or the approved binding stops a continuing series. Retain the latest file. Stop the old job, verify the real effective dates and start a separate non-overlapping use only when a new assignment actually began. Stop scheduling immediately if the original mapping is no longer valid.
- **No output** means no established data for a new day. Check the exit status, the account, any data gaps and source eligibility. Never replace a failed lookup with zero.

The release tests use fictional records and mocked responses. Live availability, account authorization and reporting semantics require separate verification.
