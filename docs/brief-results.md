# What happened to this brief?

Ask your assistant to show the target for a chosen brief. After the ad runs, tell it which version came from that brief and the dates to check. Check the preview together before saving. Everything stays in the private [My ads](many-ads.md) workspace.

This is an observation about one ad. It cannot tell you why the result changed. The results so far are in My ads under **What you learned**. Use [Learning](learning.md) for planned studies with a reviewer.

## Before the ad runs

Choose a brief that uses cost per result. The kit needs a named result with a counting rule and ads from one known market with one goal. The figures in the brief must still agree with what the kit would set today. For example, for a fictional studio you could choose a brief about the first visit.

```sh
python kit.py --workspace private/studio next-briefs --choose brief-001
python tools/brief_result.py --workspace private/studio brief-001
```

Look for the brief under `result_targets` after choosing it. The second command shows the promise and the original target. These stay fixed from now on, before the ad runs:

- the goal, and from how many results on the answer is clear, such as “At USD 200.00, 17 results or more are clearly good, 5 or fewer clearly bad”
- the spend and results behind the average it is compared with (`behind`), and how sure the answer has to be (`sure`, out of 100)
- what counts as a result, in which currency and time zone
- the days: from the first full day the ad runs until it has eight days and the minimum spend
- how many days to wait after that for late results (`wait`). It follows your attribution setting, such as 7 days for a 7-day click

Until you save an observation, the outcome is `pending`. A later renewal of the brief leaves this target in place.

If the brief has no target here, start with a new cost-per-result brief before running a new ad. Older choices, clicks, video views and unclear goals cannot supply this record.

## Check the exact ad

Load the results as usual. Ask the person which version ran for this brief. Compare the actual ad with the promise. Matching labels alone cannot identify it. Include the version even for the first one, as in `ad-003-v1`.

```sh
python tools/brief_result.py --workspace private/studio brief-001 \
  --ad ad-003-v1
```

The kit works out the days from the plan. You can still give other days with `--from` and `--to`. The kit then shows that result and saves it if you want, but it doesn’t count as clear, because days chosen afterwards can make any ad look good. A brief from before this version fixed no days, so it always needs both dates. Both ends count. Choose full days in the account time zone, after the day you chose the brief and after the data used to set the target. The version must have permission and complete details. Use an export after the last day, including the result column. The period cannot start before creation. Each day needs spend and a result count for this version alone. Avoid days when the ad changed.

**If the ad was paused for a day,** Meta leaves that day out. The kit counts it as a pause only if the same export has another ad on that day, and lists it under `paused`. Otherwise nobody can tell a pause from a day that is missing, and the answer is `cannot_compare`. Ask the person about a pause before you save.

| Outcome | What it means |
|---|---|
| `worked` | Cost per result met the original target, and luck alone would hardly do that. |
| `missed` | Cost reached the brief’s upper limit or there were no results, and luck alone would hardly do that. |
| `inconclusive` | Cost fell between the two limits, or there are too few results to be sure. |
| `too_early` | Wait for the minimum spend and at least eight days of delivery. |
| `cannot_compare` | Check the dates, version, goal, market and counting rules. An empty count is unknown. |

`clear` says if the outcome is a lesson. If it is false, `unclear` has the reason: too few results, other days than planned, or numbers that were read before late results could come in. A brief from before this version keeps its own rule for `worked` and `missed`, and `clear` tells you if luck could explain it.

The kit compares spend before rounding. Its displayed cost per result can be rounded. Results can still change when another export arrives. The suggestion in `next_test` is the brief writer’s original idea for what to change if the ad misses. It is separate from the figures.

Only after the person confirms the version, dates and preview, repeat with `--confirm --preview-code CODE`. The assistant copies CODE from the returned `preview_code`. A changed result needs a fresh preview. Only the first three outcomes can be saved. One brief can have one version and one date range. The same version cannot be assigned to another brief.

## Correct an observation

Import the corrected export. Review the same version and dates again.

```sh
python tools/brief_result.py --workspace private/studio brief-001 \
  --ad ad-003-v1 --from 2026-10-17 --to 2026-10-26 --correct
```

After confirmation, repeat with `--correct --confirm --preview-code CODE` from the correction preview. Run the command with just the workspace and brief to read the history, oldest first. The first result stays there.

## Take a result back

Was it the wrong ad, or did something else go wrong? Say so, and the result stops counting. Its history stays.

```sh
python tools/brief_result.py --workspace private/studio brief-001 --withdraw "This was the wrong ad"
```

Check the preview, then repeat with `--confirm --preview-code CODE`. Every brief that used this result says so from now on. To save the right ad afterwards, use `--ad` with `--correct`.

## When you make the next brief

Run `next-briefs` again. Read `what_we_learned` for the latest record of each chosen brief. A new brief names the tests it uses in `learned_from`, each with a reason. The kit takes only those with `can_use`: a clear result, for the same market and goal as the ads the brief is based on. If another test ended the other way for the same question, audience and reason, it is under `against`, and the brief has to name both. My ads shows with each brief what it learned from, and warns you if one of those results changes or is taken back. Your assistant reads this from the kit each time. It should not keep a copy in its own memory. Ask `ask-ads learned` for all tests at once.

If the evidence changed, the kit withholds the old outcome until you review it. Use the promise, market and goal to decide what applies. Name the earlier version and dates. Label any explanation as a guess. Suggest one change and say what you would keep.

The private files are `ads/briefs.json`, `ads/brief-results.jsonl` and the refreshed `ads/to-brief.json`. Keep the workspace together and back it up. Avoid running imports and recording a result at the same time. Never edit or send the history. These files are local and unencrypted.

## Recover an interrupted result on one computer

New versions keep `ads/brief-results.writer` permanently. Its operating-system lock releases when the process exits. Leave that file in place. If a command was interrupted, reopen the brief history first. When the intended result is already recorded, use it. Otherwise obtain a fresh preview before saving.

An earlier build could leave an empty `ads/brief-results.lock` marker. Its presence blocks changes to measurements and assignment links. Even an import for a different ad can rewrite shared settings, daily results, or permissions. The current kit can still save a reading where the current record matches and only the vision field changes. An unexpected marker type or contents requires investigation.

1. Stop all old and new kit writers, watchers and scheduled jobs that can use this workspace. Keep them stopped through recovery. Work on a single local disk. Make a private backup of the entire workspace, including the marker and result history.
2. From the kit folder, run `python -m src.creative_signal.result_writer --workspace private/studio`, replacing the example folder with your own. This read-only check validates the receipt chains that are present. It cannot establish that all expected results exist or that writers have stopped. A null `writers_stopped` means unknown.
3. Compare the receipt count with your records and view each affected brief with `python tools/brief_result.py --workspace private/studio brief-001`. If the check fails, another writer may still be active, a receipt is unexpectedly missing or the history is incomplete, preserve all files and investigate the backup. Do not retry the save.
4. Only after confirming shutdown, backup and intact history, move **only** the old empty `ads/brief-results.lock` into your private backup under a new, unused name. Do this manually. Never edit the history, remove the permanent writer file or rely on marker age.
5. Run the read-only check again. Expect `legacy_marker` to be false and the receipt count unchanged. Reopen the relevant brief. Continue with the current kit only. Do not run the old and current versions together.
