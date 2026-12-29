# What happened to this brief?

Ask your assistant to show the target for a chosen brief. After the ad runs, tell it which version came from that brief and the dates to check. Check the preview together before saving. Everything stays in the private [My ads](many-ads.md) workspace.

This is an observation about one ad. It cannot tell you why the result changed. Use [Learning](learning.md) for planned studies with a reviewer.

## Before the ad runs

Choose a brief that uses cost per result. The kit needs a named result with a counting rule and ads from one known market with one goal. The figures in the brief must still agree with what the kit would set today. For example, for a fictional studio you could choose a brief about the first visit.

```sh
python kit.py --workspace private/studio next-briefs --choose brief-001
python tools/brief_result.py --workspace private/studio brief-001
```

Look for the brief under `result_targets` after choosing it. The second command shows the promise and the original target. Until you save an observation, the outcome is `pending`. A later renewal of the brief leaves this target in place.

If the brief has no target here, start with a new cost-per-result brief before running a new ad. Older choices, clicks, video views and unclear goals cannot supply this record.

## Check the exact ad

Load the results as usual. Ask the person which version ran for this brief. Compare the actual ad with the promise. Matching labels alone cannot identify it. Include the version even for the first one, as in `ad-003-v1`.

```sh
python tools/brief_result.py --workspace private/studio brief-001 \
  --ad ad-003-v1 --from 2026-10-17 --to 2026-10-26
```

Use your own dates. Both ends count. Choose full days in the account time zone, after the day you chose the brief and after the data used to set the target. The version must have permission and complete details. Use an export after the last day, including the result column. The period cannot start before creation. Each day needs spend and a result count for this version alone. Avoid days when the ad changed.

| Outcome | What it means |
|---|---|
| `worked` | Cost per result met the original target. |
| `missed` | Cost reached the brief’s upper limit or there were no results. |
| `inconclusive` | Cost fell between the two limits. |
| `too_early` | Wait for the minimum spend and at least eight days of delivery. |
| `cannot_compare` | Check the dates, version, goal, market and counting rules. An empty count is unknown. |

The kit compares spend before rounding. Its displayed cost per result can be rounded. Results can still change when another export arrives. The suggestion in `next_test` is the brief writer’s original idea for what to change if the ad misses. It is separate from the figures.

Only after the person confirms the version, dates and preview, repeat with `--confirm --preview-code CODE`. The assistant copies CODE from the returned `preview_code`. A changed result needs a fresh preview. Only the first three outcomes can be saved. One brief can have one version and one date range. The same version cannot be assigned to another brief.

## Correct an observation

Import the corrected export. Review the same version and dates again.

```sh
python tools/brief_result.py --workspace private/studio brief-001 \
  --ad ad-003-v1 --from 2026-10-17 --to 2026-10-26 --correct
```

After confirmation, repeat with `--correct --confirm --preview-code CODE` from the correction preview. Run the command with just the workspace and brief to read the history, oldest first. The first result stays there.

## When you make the next brief

Run `next-briefs` again. Read `what_we_learned` for the latest record of each chosen brief. If the evidence changed, the kit withholds the old outcome until you review it. Use the promise, market and goal to decide what applies. Name the earlier version and dates. Label any explanation as a guess. Suggest one change and say what you would keep.

The private files are `ads/briefs.json`, `ads/brief-results.jsonl` and the refreshed `ads/to-brief.json`. Keep the workspace together and back it up. Avoid running imports and recording a result at the same time. Never edit or send the history. These files are local and unencrypted.

## Recover an interrupted result on one computer

New versions keep `ads/brief-results.writer` permanently. Its operating-system lock releases when the process exits. Leave that file in place. If a command was interrupted, reopen the brief history first. When the intended result is already recorded, use it. Otherwise obtain a fresh preview before saving.

An earlier build could leave an empty `ads/brief-results.lock` marker. Its presence blocks changes to measurements and assignment links. Even an import for a different ad can rewrite shared settings, daily results, or permissions. The current kit can still save a reading where the current record matches and only the vision field changes. An unexpected marker type or contents requires investigation.

1. Stop all old and new kit writers, watchers and scheduled jobs that can use this workspace. Keep them stopped through recovery. Work on a single local disk. Make a private backup of the entire workspace, including the marker and result history.
2. From the kit folder, run `python -m src.creative_signal.result_writer --workspace private/studio`, replacing the example folder with your own. This read-only check validates the receipt chains that are present. It cannot establish that all expected results exist or that writers have stopped. A null `writers_stopped` means unknown.
3. Compare the receipt count with your records and view each affected brief with `python tools/brief_result.py --workspace private/studio brief-001`. If the check fails, another writer may still be active, a receipt is unexpectedly missing or the history is incomplete, preserve all files and investigate the backup. Do not retry the save.
4. Only after confirming shutdown, backup and intact history, move **only** the old empty `ads/brief-results.lock` into your private backup under a new, unused name. Do this manually. Never edit the history, remove the permanent writer file or rely on marker age.
5. Run the read-only check again. Expect `legacy_marker` to be false and the receipt count unchanged. Reopen the relevant brief. Continue with the current kit only. Do not run the old and current versions together.
