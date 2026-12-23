# Keep performance history up to date

Connect a private workspace to a folder of approved daily results. Your existing export job or the [optional single-ad Meta reader](meta-refresh.md) supplies finished files. The kit imports changed files, records what it accepted or rejected and updates local history. It never signs in to an ad account, edits a campaign or schedules a system service.

New here? [Prepare your first campaign](first-campaign.md) and [map the columns of a daily export](import-wizard.md) before putting data in the inbox. Moving an existing workspace to version 1.0? [Run the one-time compatibility check](history-upgrades.md) before editing your brand settings.

## Set up once

After [installation](commands.md#install-the-cli) and [brand setup](onboarding.md), run from the project folder. Replace `private/brand` with your own workspace.

```sh
python kit.py --workspace private/brand learn init
```

| Default path | Purpose |
|---|---|
| `private/brand/learning/inventory.json` | Your verified creative batch. Optional if every CSV has its own paired batch. |
| `private/brand/learning/inbox/` | The dedicated folder for daily exports. |
| `private/brand/learning/history.sqlite` | The local history database, including import receipts. |
| `private/brand/learning/index.html` | The generated learning dashboard. Reopen or reload after changes. |

If your existing export process writes elsewhere, choose the locations at setup. Custom paths are resolved from the working directory and saved as absolute paths for this workspace. Supply an existing inbox and a validated batch. Use `--db` only to adopt an existing, compatible Creative Signal Kit ledger. Omit it to create the default history file.

```sh
python kit.py --workspace private/brand learn init \
  --inventory private/inventory/verified-batch.json \
  --inbox private/exports \
  --db private/state/history.sqlite
```

The binding applies to this workspace only. Keep those paths available for later runs. Use a separate database for each workspace and policy version. Keep it outside the inbox. Store aggregate results under local aliases, with no customer, contact or credential fields. Protect the files and reports as private business records.

## Publish a completed export to the inbox

1. **Verify what ran.** Use the [matching workflow](first-ad.md) or a reviewed inventory in the [batch format](../schemas/batch.schema.json). Check each use, ad version, market, placement and objective against authorized records. The kit cannot independently certify these facts.
2. **Prepare the results.** Export [normalized daily CSV](analytics.md#prepare-a-delivery-file), one row per delivery use and calendar day. Use the actual reporting timezone and cutoff. Leave unavailable outcomes blank. A reported zero means zero.
3. **Choose the matching inventory.** Use the shared file above, or put `april.batch.json` beside `april.csv`. A paired batch takes precedence. It can contain only the revisions for that file. A broken paired batch causes rejection, even when the shared file is valid.
4. **Make the CSV visible last.** Write the pair outside the inbox or under temporary names on the same filesystem. Rename the completed batch first and the completed CSV last. Use a fresh name per export. Avoid writing directly into a visible CSV because a valid prefix of a file can look complete.

For example, after a [confirmed match](first-ad.md), publish the resulting `verified-batch.json` as `april.batch.json` and `delivery.csv` as `april.csv`. This establishes a mapping for the supplied ads. Broader coverage can still be unverified. [Suggestion eligibility](context.md#where-suggestions-come-from) is checked separately.

## Refresh and inspect

```sh
python kit.py --workspace private/brand learn sync
```

Every workspace draft checks the configured inbox before generation. Use `learn sync` when you want a fresh report independently of drafting. Standalone commands need their own explicit history or workspace configuration. Opening an HTML file does not start a scan. On a page built with `--with-editor`, which is in development, the draft editor shows a dated learning note when current, scoped guidance is available. It disappears if you change the selected market or placement. It stays out of design exports. Keep that page private because it embeds these notes.

For ongoing checks while the terminal stays open, run the following command. Stop with Ctrl+C.

```sh
python kit.py --workspace private/brand learn watch --interval 60
```

The listener checks the inbox every minute in this example. Only visible CSV files directly inside the folder are considered. The reader skips subfolders, hidden files and temporary extensions. Each CSV can contain up to 100,000 rows. Each file can be up to 32 MiB. Archive completed inputs before the inbox exceeds 1,024 CSV files.

## Understand the receipts

Every scan reports added records, duplicate rows within an export, skipped files and any rejected files. The database retains a timestamped receipt for each changed import or changed rejection. An unchanged valid file is skipped. A persistent rejection is still reported on each scan without adding a duplicate log entry. A receipt's UTC time records the import attempt. Its `data_through` is the latest reporting cutoff in the accepted CSV.

The scan status is `updated` after a new import, `unchanged` for a replay or `empty` with no CSV inputs. A `rejected` scan has only failed files. A `partial` scan includes failed files alongside accepted or unchanged ones. Check the errors before relying on incomplete evidence. If any file fails this scan, `learn decide` leaves the decision unsaved. Resolve the errors and run `learn sync` before reviewing the dashboard again.

A file's receipt alias stays stable when its contents change. To locate the matching file privately, calculate the alias from the original filename on your machine.

```sh
python -c "from src.creative_signal.performance_import import source_id; print(source_id('april.csv'))"
```

An invalid file contributes no revisions, annotations or delivery. Valid files in the same scan can still commit. The importer rejects unmapped, draft, incomplete, placeholder or wrong-objective revisions, missing media fingerprints, unexpected columns and conflicting uses. Resolve outstanding mappings with [the reconciliation report](analytics.md), then publish a corrected file. An empty inbox leaves prior history intact.

## Corrections and retention

- Repeating the same delivery records never adds their values twice. The tool cannot detect the same real delivery given two different use aliases.
- A later cutoff with otherwise identical daily evidence preserves an eligible reviewed comparison. [See when a lesson needs review](history-upgrades.md#what-a-new-daily-export-changes).
- Correct an existing day under the same usage and revision with a **later** `data_through` date. A conflicting value at the original cutoff rejects that file. Use a fresh use alias when the delivered ad changes.
- A revised inventory starts a new review state only if the batch timestamp changes. Keep prior versions in the shared inventory while their CSVs remain in the inbox, or pair each CSV with its own inventory.
- Archiving or removing an export from the inbox leaves accepted records in the ledger. A late backfill can change a previously calculated snapshot. Archive reviewed results if you need to reproduce them exactly.
- Feedback and human decisions have their own [reviewed history workflow](context.md). Importing performance never approves a creative, retrains a model or changes a budget.

[How history works](ledger.md) · [Export contract](connectors.md) · [Privacy](../SECURITY.md)
