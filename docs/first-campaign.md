# From two ads to your next brief

Use two stills that ran for one customer need in the same market, placement and objective. Bring their exact copy and a daily CSV. You can complete the whole exercise locally. A reporting comparison can suggest a test. A reviewer decides what a completed study supports.

**Exploring first?** Try the [example campaign form](../examples/campaign.html), [CSV sample](../examples/import.html) or [learning lab](learning.md#rehearse-the-entire-local-loop). These are separate fictional exercises. Keep them out of real workspaces.

## 1 · Set up a brand

[Install the CLI](commands.md#install-the-cli). Open [Brand setup](../examples/start.html) from the extracted checkout. Save the answers as `private/answers.json`. Choose outbound click-through rate if measuring clicks, or cost per inquiry if you have verified inquiries. A volume such as impressions is useful for reporting only.

```sh
python kit.py onboard private/my-brand --answers private/answers.json
```

Open `private/my-brand/index.html`. Check the brief, destination, placement dimensions, safe areas and review policy against your actual requirements. Replace example settings before creating history. If you changed settings, or already have an [upgraded workspace](history-upgrades.md), generate a fresh form and open that file instead.

```sh
python kit.py --workspace private/my-brand campaign-form --output private/current-form.html
```

## 2 · Prepare the two ads

Choose **Prepare two ads** on the workspace page, or open its `campaign.html`. Select the original files and enter the exact headlines, post copy and calls to action. Use local names for each version, such as `question-v1` and `instruction-v1`. Use different concept IDs only for genuinely different ideas. Two versions of one idea belong together. They still appear on the board.

- To work offline, open **Label the message by hand**. Identify the customer need and opening technique only when the selected line supports them. A need can differ from the brief. Leave uncertain fields blank. Give the confidence you can defend.
- For Gemini, leave the manual labels blank on the ads you want the model to review. Each ad can have one current observation. A manually labelled ad is skipped in batch tagging.
- Record documented rights and copy checks only when verified for each ad. Leave pending decisions unchecked. This starter supports simple static ads sharing a brief and destination. For different briefs, special claims, restricted rights, video or carousels use [prepare](workflow.md#bring-your-own-exports).

Save the download as `private/campaign.json`. Replace the image paths below with the exact files you selected, in order. Each output needs an unused name.

```sh
python kit.py --workspace private/my-brand first-campaign private/campaign.json --media private/a.png private/b.png --output private/pair
```

Check `private/pair/review.html`. The kit binds the file fingerprints to your copy. It leaves the logo and full inventory unverified. If the file or copy was wrong, correct the form and make a fresh pair.

**Optional vision preview.** This plans the requests without sending the media. Use the rehearsal alias below offline. Choose a real model and preview again before any approved upload. Use files up to 15 MB each for tagging and 25 MB for local review. Read the [Gemini checklist](gemini.md) and [batch guide](tag-batch.md) for permission, model selection, cost and validation. If you complete an authorized run, use its reviewed `private/tag-run/batch.json` in place of `private/pair/draft.json` below.

```sh
python kit.py --workspace private/my-brand tag-batch private/pair/draft.json --model gemini-example --media private/a.png private/b.png --output private/tag-run
```

## 3 · Map results and check which versions ran

Open [Import results](../examples/import.html). Choose your raw daily CSV and the pair’s `draft.json`. Check the column mapping, one local alias for each ad use, the exact version IDs, dates, currency and totals. [Import guide](import-wizard.md). Save the download as `private/delivery.csv` outside the inbox.

```sh
python kit.py --workspace private/my-brand match private/pair/draft.json private/delivery.csv --status active --output private/result
```

Use the correct status. Use `recent` for recently ended versions. Split different statuses before matching. Use `archived` for historical reporting only. Compare every mapping and exclusion with your source. If correct, repeat the command with `--confirm CODE` using the displayed code. Add `--previews private/a.png private/b.png` only for permitted thumbnails.

Open `private/result/board.html` to reconcile totals. Check **Learning → Next tests → Readiness** in `private/my-brand/learning/index.html`. A match records delivery. It leaves market coverage open for review.

## 4 · Verify coverage separately

**Stop here if the pair is only a sample.** Keep the board. For learning, prepare the [complete inventory](workflow.md#why-an-unreviewed-batch-shows-refine) for the relevant market, including other active and recent versions. Never certify a subset to enable a suggestion.

When the file covers the full scope, compare it against the current source. Use `now` only for an inventory you are checking now. For an earlier capture supply its actual UTC timestamp, such as `2026-04-26T18:30:00Z`. The capture must still be within the brand’s freshness window.

```sh
python kit.py --workspace private/my-brand verify-inventory private/result/verified-batch.json --captured-at now --output private/my-brand/learning/inventory.json
```

Check every listed ad. If complete and correct, repeat with `--confirm CODE` using this preview’s new code. It records the coverage check only. Rights, claim reviews and observed tags stay as supplied. Existing inventories are never overwritten. For a later snapshot use the [paired-file method](performance-import.md).

Copy `private/result/delivery.csv` into `private/my-brand/learning/inbox/` as `baseline.csv`. Publish the finished file before starting the watcher.

```sh
python kit.py --workspace private/my-brand learn sync
```

Open or reload `private/my-brand/learning/index.html`. The same daily rows from the match count once. Readiness explains missing evidence, volume-only metrics, repeated concepts and mismatched windows. Each comparison needs seven or more observed days, 1,000 impressions, a sufficient denominator and [compatible conditions](context.md#where-suggestions-come-from). An evidence-backed need matching the brief is also required for reuse in a new draft.

## 5 · Carry a reviewed result into the next draft

1. Under **Next tests**, choose **Record decision** for a real proposed test. If planning it, select **Test**, download the decision and save it as `private/decision.json`. An authorized reviewer records it locally.
2. After completing the study on a later date, choose **Review outcome**, supply the study alias and mark the outcome. For a supported or contradicted result, choose the specific direction a future draft should consider. Save the new download separately and import that file with the same command.
3. Check **Outcomes**, then preview the next brief. Look for `creative_memory` in the file and the returned status. Weak, stale or disputed evidence can leave a draft without a recommendation. Private takeaway text stays local.

```sh
python kit.py --workspace private/my-brand learn decide private/decision.json
python kit.py --workspace private/my-brand packet brief-synthesis --output private/next-brief.md
```

To make an [editable next ad](create-ad.md), use the reviewed inventory, your own version ID and an allowed CTA. Check the guidance in **Memory use** after saving. The team controls final artwork, publishing and spend.
