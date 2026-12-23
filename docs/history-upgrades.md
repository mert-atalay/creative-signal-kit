# Keep learning history through a settings change

A corrected audience name should still point to the same past tests. A new definition of that audience needs a separate history. The kit uses stable IDs and checks policy compatibility before it opens a workspace ledger.

## Moving from 1.0.0 to 1.0.1

1. Back up the workspace and retained original exports. Stop the watcher. Refresh with the new CLI and regenerate any local HTML reports you plan to use.
2. Earlier CSVs still work. Unassigned rows stay separate from named groups. If one revision ran through multiple unassigned uses in the same reporting scope, the total remains visible, but the kit withholds that comparison. Use [group aliases](analytics.md#prepare-a-delivery-file) on new assignments. To add aliases to old rows, replay the complete reconciled history into a separate clean workspace with the same reporting settings. Never rewrite the old ledger or give the same delivery another use ID there. Check earlier decisions independently before applying them in the new workspace.
3. Recheck stored video observations against the original clip. The current ledger withholds earlier video tags until it receives a new observation with a later timestamp. See [opening evidence](vision-audit.md#what-counts-as-the-opening).
4. The [embedding recipe](embeddings.md#comparison-and-failures) for visual and joint comparisons moved to v2. Compare only compatible vectors. Re-embed peers in fresh files if you need new comparisons. Copy-only embeddings stay on v1.
5. Preserve previous prompts and model references. Run a fresh [calibration](calibration-playbook.md) before treating a changed observer as equivalent. Private decisions and receipts stay in the original workspace.

## Upgrade an existing workspace before editing it

Stop the watcher. Back up the private workspace and any external database, settings or inventory it uses. With your original `brand.json` and `taxonomy.json` in place, use the new CLI once.

```sh
python kit.py --workspace private/my-brand learn sync
```

This also processes completed exports in the inbox. Check the result and the refreshed `learning/index.html`. The first compatible write adds a policy fingerprint to an older ledger. Existing measurements and decisions keep their recorded dates and identifiers. Use a backup to return to an older release.

**Already edited a pre-1.0 workspace?** Keep the edited files separately. Restore both original files, run the command above, then reapply only the compatible changes below. Earlier ledgers stored a single fingerprint of all settings. Without the original settings, the kit cannot verify what changed. Preserve the old history and start a separate workspace if you cannot recover them.

## What you can change in place

| Edit | Effect |
|---|---|
| Update `voice` in `brand.json` | New writing requests use the revised voice. Earlier results and decisions remain available. |
| Add or change `palette` in `brand.json` | New drafts use the colours. In a workspace from before 1.3.0, run `learn sync` once before the edit. |
| Correct or translate `audience_labels` or `theme_labels` | Keep the underlying audience and theme IDs and meanings unchanged. The kit cannot tell whether a translation is accurate. |
| Choose a different primary metric in `workspace.json` | The dashboard uses that metric. Previous test guidance stays scoped to its original metric. Use the original metric to review an outcome. |

Then build the workspace’s pages again. `learn sync` does this too.

```sh
python kit.py --workspace private/my-brand pages
python kit.py --workspace private/my-brand learn sync
```

A workspace from before 1.3.0 gets its new pages the same way: next steps on `index.html`, `brief.html` for a designer and `import.html` for results. Your earlier pages are kept in `earlier-pages`. A campaign file you saved before that still works if you haven’t changed your settings since. A file from the new form also works after the edits in the table above. To choose what the first button does, add `"start_with": "new_ad"` or `"start_with": "compare_ads"` to `workspace.json`.

Boards, portfolios and reviews are snapshots. Make a new one under an unused name if you still need it.

## Start a new version for a changed policy

Use a new workspace for changes to IDs, the meaning of a need or label, claims, destinations, placement rules, thresholds, the taxonomy or other brand settings. Finish these settings **before your first results or generated draft**. Until then, you can still change them in the same workspace.

1. Preserve the old workspace, database and source files. Keep the watcher stopped until you have chosen the intended inbox.
2. Save reviewed [onboarding answers](onboarding.md) with a distinct workspace ID. Use a fresh directory.
3. Apply any custom policies, taxonomies and review criteria to the new files. Build the pages again after editing. Check the start page and test the setup.
4. Supply only [verified inputs](first-campaign.md) prepared for the new workspace. Reassess applicability before reusing any earlier conclusion. Replaying data does not transfer study decisions.

```sh
python kit.py onboard private/my-brand-v2 --answers private/answers-v2.json
# Finish changes to the new files before continuing.
python kit.py --workspace private/my-brand-v2 pages
python kit.py --workspace private/my-brand-v2 learn sync
```

The new workspace starts with an independent ledger and inbox. Keep the old folder intact for historical reports. Avoid editing SQLite records or changing an existing database binding.

## What a new daily export changes

- **Same days, same results, later reporting cutoff.** The dashboard shows the new cutoff. A still-eligible comparison stays linked to its reviewed test. Daily use IDs and values, reporting scope, both ad versions and observed evidence must match. The original decision remains in the [ledger](ledger.md).
- **Corrected counts, changed coverage or new evidence.** The kit rechecks the comparison. Matching totals alone cannot preserve a decision. An incomplete re-export can put the two ads in different reporting periods. Supply all relevant days at one cutoff before comparing. Later cutoffs do not reset the age of the last delivery.
- **An import was rejected.** Valid files can still land. Both `learn decide` and workspace `context decide` refuse to record a decision. A current rejection pauses guidance for new drafts, including existing upload confirmations. Resolve the files under **Imports**, run `learn sync` and review the current dashboard before retrying.
- **A proposed test changed.** A new plan uses the current evidence even if its downloaded file carries an earlier date. Check the refreshed proposal. A previously planned test can still receive a study outcome on a later day. Its original evidence stays attached.
- **A dashboard refresh failed after saving.** The `decision_saved_refresh_failed` receipt means the decision is already recorded. Check the report destination and run `learn sync` without resubmitting the decision.
- **A receipt predates 1.0.1.** Preserve the original export for audit. New generation receipts retain all matching sources even when the short list ends after five. Earlier receipts cannot gain references that were never recorded.
