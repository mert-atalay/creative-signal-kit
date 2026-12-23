# One ad from a file to a performance board

You can stop at the review. To see performance, you also need evidence of which version ran, where and when. No login, API calls or network access are required after [installation](commands.md#install-the-cli). Use a fresh output folder each time.

## Try it with the supplied files

**1. Make an image review.** The first example uses a fictional brand with a permitted product photo. `--preview` confirms documented rights to that exact image and permits a thumbnail in the local report.

```sh
python kit.py first-ad examples/board/art/frame-0.webp --brief examples/board/first-ad.json --preview --output private/first
```

Open `private/first/review.html`. You should see the bag beside “The everyday carry.” The sample has a square preview and a portrait placement. A dimension warning is expected. Check the actual production file before using it. The example deliberately leaves the mark, claim review and live inventory unconfirmed. The [review guide](workflow.md#why-an-unreviewed-batch-shows-refine) explains each input. A matching CSV never clears a review finding.

**2. Preview the match.** Here we treat one ended use as historical. The full example inventory is a separate snapshot of the campaign.

```sh
python kit.py match private/first/draft.json examples/board/delivery.csv --status archived --output private/result
```

No output folder is written yet. Look for these facts in the preview.

| Check | Expected for the sample |
|---|---|
| Revision, use and market | `field`, `use-field`, Northport |
| Account period | 30 March–26 April 2026, UTC, USD, data through 2 May |
| Matched | 28 daily rows, USD 1,365.18 |
| Excluded | 140 rows for five other revisions, USD 5,610.74 |
| Action | A confirmation code for these inputs |

All figures come from the [fictional daily export](../examples/board/delivery.csv). The sample joins the exact version, never a headline or filename. A single file with no matching rows produces an explanation and no code.

**3. Confirm only after checking.** Replace `CODE` with the code printed in step 2. If the batch, scope or daily data changes, preview again.

```sh
python kit.py match private/first/draft.json examples/board/delivery.csv --status archived --output private/result --confirm CODE --previews examples/board/art/frame-0.webp
```

Open `private/result/board.html`. Select the ad title to check daily results, then **Edit as draft**. The folder also contains `verified-batch.json`, the matched `delivery.csv` and `receipt.json`. Confirmed means the operator checked the mapping. This file does not certify a complete market inventory, rights, claims or eligibility to run.

## Use a real ad

For two images, use the [guided campaign](first-campaign.md). For a raw daily export, start with [column mapping](import-wizard.md).

1. Open `examples/start.html` locally, choose **Make a new ad**, set up your brand and download the answers. Save them as `private/answers.json`. If you already have a [workspace](onboarding.md), skip the first command. Until the ad exists, all you need is `private/my-brand/brief.html`. Hand that page to whoever designs it, then come back with the finished picture.
2. Replace the example dimensions, safe areas, claims and review rules with verified ones. Give the ad a unique `revision_id` in `private/my-brand/brief.json`. Check its destination, placement, objective and market. The command asks for missing headline and post text in a generated starter brief.
3. Confirm rights only if you have the documentation. Press Enter to keep the picture out of the report or supply `--no-preview`. Restricted files cannot be embedded. A local preview never authorizes an external upload.

```sh
python kit.py onboard private/my-brand --answers private/answers.json
python kit.py --workspace private/my-brand status
python kit.py --workspace private/my-brand first-ad private/ad.png --output private/review
```

For a carousel or video, use [prepare](workflow.md#bring-your-own-exports). To review your own data without the wizard use `--brand` and `--taxonomy` before the command and a completed `--brief` after `first-ad`.

**Match real delivery.** Prepare a [normalized daily CSV](analytics.md#prepare-a-delivery-file) with your workspace and exact revision IDs. Use one reporting scope at a time. Verify the ad, copy, market, placement, objective, dates and account against your platform records. A market comes from the supplied inventory. The CSV cannot independently validate the market.

```sh
python kit.py --workspace private/my-brand match private/review/draft.json private/daily.csv --status archived --output private/verified
```

Choose the actual status. Use `active` for verified live ads, `recent` for ended ads within your review window or `archived` for older history. All matched drafts in this operation must have that status. Split mixed batches before confirming. Repeat the command with `--confirm CODE` and optionally `--previews private/ad.png` to include an eligible thumbnail. Compare matched and excluded spend with the source. Keep reports and receipts private.

Already have a verified inventory? Go directly to [the board](board.md#use-your-own-data). To update results or compare many historical versions, keep one reconciled inventory and regenerate the board from a refreshed delivery file. [Warehouse example](connectors.md#use-a-warehouse-export) · [Preserve decisions](context.md)

### Automatic performance history

A confirmed `match` with `--workspace` also files the verified subset into workspace history. Inspect the `learning` receipt in the result and the [learning dashboard](learning.md). A preview never imports the proposed match. Partial inventory can supply measured delivery without being eligible to recommend a test. Do not reintroduce the same ad under another usage ID.
