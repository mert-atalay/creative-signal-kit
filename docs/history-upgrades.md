# Keep learning history through a settings change

A corrected audience name should still point to the same past tests. A new definition of that audience needs a separate history. The kit uses stable IDs and checks policy compatibility before it opens a workspace ledger.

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
| Correct or translate `audience_labels` or `theme_labels` | Keep the underlying audience and theme IDs and meanings unchanged. The kit cannot tell whether a translation is accurate. |
| Choose a different primary metric in `workspace.json` | The dashboard uses that metric. Previous test guidance stays scoped to its original metric. Use the original metric to review an outcome. |

Regenerate any forms and reports you still need. The original HTML files are snapshots. Choose unused filenames for new exports.

```sh
python kit.py --workspace private/my-brand status --html private/updated-settings.html
python kit.py --workspace private/my-brand campaign-form --output private/updated-campaign.html
python kit.py --workspace private/my-brand learn sync
```

## Start a new version for a changed policy

Use a new workspace for changes to IDs, the meaning of a need or label, claims, destinations, placement rules, thresholds, the taxonomy or other brand settings. Finish these settings **before the first sync or draft**.

1. Preserve the old workspace, database and source files. Keep the watcher stopped until you have chosen the intended inbox.
2. Save reviewed [onboarding answers](onboarding.md) with a distinct workspace ID. Use a fresh directory.
3. Apply any custom policies, taxonomies and review criteria to the new files. Regenerate the campaign form after editing. Check the local overview and test the setup.
4. Supply only [verified inputs](first-campaign.md) prepared for the new workspace. Reassess applicability before reusing any earlier conclusion. Replaying data does not transfer study decisions.

```sh
python kit.py onboard private/my-brand-v2 --answers private/answers-v2.json
# Finish changes to the new files before continuing.
python kit.py --workspace private/my-brand-v2 status --html private/settings-v2.html
python kit.py --workspace private/my-brand-v2 campaign-form --output private/campaign-v2.html
python kit.py --workspace private/my-brand-v2 learn sync
```

The new workspace starts with an independent ledger and inbox. Keep the old folder intact for historical reports. Avoid editing SQLite records or changing an existing database binding.

## What a new daily export changes

- **Same days, same results, later reporting cutoff.** The dashboard shows the new cutoff. A still-eligible comparison stays linked to its reviewed test. Daily use IDs and values, reporting scope, both ad versions and observed evidence must match. The original decision remains in the [ledger](ledger.md).
- **Corrected counts, changed coverage or new evidence.** The kit rechecks the comparison. Matching totals alone cannot preserve a decision. An incomplete re-export can put the two ads in different reporting periods. Supply all relevant days at one cutoff before comparing. Later cutoffs do not reset the age of the last delivery.
- **An import was rejected.** Valid files can still land. `learn decide` returns `saved: false` for the decision. Fix the inputs, run `learn sync` and review the current dashboard before retrying. If you see `decision_saved_refresh_failed` instead, the decision was recorded. Check the report destination and run `learn sync` without resubmitting the decision.
