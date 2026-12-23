# The creative performance board

[Open the example file after download](../examples/board.html) · [Preview the layout](board-preview.png) · [Inspect the input data](../examples/board/delivery.csv)

The board puts the image, message, measured results and their supporting tags together. It runs as one offline HTML file in a modern browser. No credentials, remote fonts or analytics scripts are needed to open it. It is a snapshot. Regenerate it from the next approved delivery file to refresh it.

## A first walkthrough

The fictional Driftloom example contains six revisions, two markets and four weeks of daily activity. The pictures are original AI-generated product studies. The tags and numbers are authored test data, not observations of an advertiser. No campaign ran.

1. **Choose a metric.** Select Outbound CTR to rank the cards. Changing to Cost / qualified puts the lowest observed cost first. Unavailable results sort last. An ordinal is a sort position, never a statistical judgement.
2. **Open a creative.** Click the card to see its copy, all matched carousel images, daily measurements and the evidence for each assigned tag. The grid crops covers for browsing. Open the detail to check the full image.
3. **Compare two.** Press the plus control on two cards, then Compare. Review both the denominator and the message. The line under the chart says how often two identical ads would give a result this unusual. Below 5 times in 100 it says “Clear gap”, otherwise “Too close to call”. Selecting a third keeps all three for batch editing and disables Compare until exactly two are selected.
4. **Look for a pattern.** Select Patterns and group by headline tactic, hook, need, offer or another tagged property. Select a group label for the underlying revisions. Switch to Table to check the individual rows. A pattern that disappears when you filter by location deserves investigation.
5. **Check the trend.** The selected period ends at the last supplied delivery date in the reporting scope. The preceding period has equal length. Only identical usage coverage on every day in both windows earns a change label. The two lines in a comparison use the same vertical scale. Missing days and undefined rates break the line. Use the numbers for comparisons.

## When the overall ranking reverses

Open [the campaign comparison](../examples/board/groups.html) from the extracted project. It opens on **Cost / qualified**. The close-up costs less in the Discovery campaign (USD 21.00 vs USD 33.60) and in Returning (USD 8.40 vs USD 12.00). Choose **All groups**. Now the whole bag looks cheaper (USD 13.77 vs USD 16.15), because most of its budget went to returning visitors. The [daily file](../examples/board/groups.csv) uses fictional data for 13–26 April 2026 with a 2 May cutoff.

Rebuild the chart after installation with a fresh output path.

```sh
python kit.py board examples/board/batch.json examples/board/groups.csv --metric cost_per_qualified_inquiry --previews examples/board/art/frame-0.webp examples/board/art/frame-4.webp --output private/groups.html
```

The board checks pairs in the same location, placement and format. It looks for a strict reversal across two or more named groups with matching observed days in the selected date range. It checks rates and unit costs when both have denominators. Ties, missing groups or unmatched windows can prevent detection. Absence of a warning never establishes equivalent audiences.

Combined totals get no luck reading, because a different campaign mix can create a gap that has nothing to do with the ads. The board needs [campaign columns](analytics.md) to know that totals are combined. Without them it still gives a reading, and asks you to check that both ads ran in the same campaign.

All groups totals are for reporting within one account, objective, currency, attribution rule and reporting period. Do not add them to their component groups. The [learning workflow](learning.md#when-an-ad-runs-in-several-campaigns) uses the separate measurements.

## Reading the dashboard

Choose a metric to change the daily chart and reorder the cards. The solid line follows the selected dates. A dashed line compares the equivalent days of the preceding period when coverage matches. Point, tap or use the arrow keys to read daily values. Home and End jump to the first and last dates. The values beside the legend belong to that day. The large totals cover the full selection.

On a narrow range of percentages, a fitted axis makes movement legible. Choose **Start at zero** to check the absolute scale. Small charts start at zero and share a ceiling across the displayed cards or rows. Curves connect the daily observations without passing above or below adjacent points. They do not estimate activity between reports.

**Compare ads** identifies A with green circles and B with copper squares. Change the metric inside the comparison without reordering the board. The difference uses A as the reference. Share qualified is qualified inquiries divided by all inquiries. A zero or missing denominator gives an unavailable rate. The comparison table, daily rows and supporting tags remain available below the chart.

![Two ads on the same scale](comparison-preview.png)

[Phone layout](comparison-mobile.png) · [Dashboard audit](ui-audit.md)

Enable **Table** to select ads by checkbox. Selected ads retain an action bar when the top controls scroll away. Open an ad image to inspect it at a larger size.

![A fictional product card opened alongside its performance and tag evidence](board-detail.png)

## Regenerate locally

From the checkout with the [environment active](../README.md#run-locally), use a new output path.

```sh
python kit.py board --output private/board.html
```

To rebuild the bundled test inputs from the supplied original art and deterministic scenario, run `python examples/board/build.py`. This replaces only the fictional batch and the two CSV files in that folder. For the distributed example, run the board command with a new output path, inspect the result, then intentionally replace the sample HTML.

## Apply your setup

With a [workspace](onboarding.md), the board opens on your primary metric and your first selected pattern. Add `--metric` to open on another one. Low confidence and missing measurements remain visible. A missing primary outcome is shown as unavailable. Changing filters on the page leaves your workspace untouched.

## Use your own data

```sh
python kit.py --workspace private/my-brand \
  board private/verified-batch.json private/delivery.csv \
  --previews private/ad.png private/card-one.jpg private/card-two.jpg \
  --output private/board-may.html
```

Without a workspace, give `--brand FILE` and `--taxonomy FILE` instead of `--workspace`.

- Supply the [batch structure](../schemas/batch.schema.json) and [one-row-per-use-per-day CSV](analytics.md). Bind each revision to what actually ran. Status is as of the batch date. Use `active`, `recent` or `archived` for verified delivery history. Keep prepared drafts as drafts until you have external evidence. No dummy draft is needed. A location refers to the delivery assignment.
- Use the review before delivery and this board after delivery. A creative with no matching performance stays in the review workflow. Draft, incomplete and unknown mappings are excluded from ranking and appear as excluded spend for the scope and date range. Use `analyze` to reconcile all supplied rows.
- Omit `--previews` for metadata only. To embed images, supply permitted JPEG, PNG or WebP files bound to documented rights and exact digests in the batch. No folder scanning, remote fetching or inferred matches. If a visual is missing, the card keeps its measurements and shows a placeholder. Video rows retain metrics and tags. This board does not play clips or claim to measure retention.
- Use one account, objective, currency, attribution policy and reporting cutoff at a time. The scope picker appears when the CSV contains several compatible sets. Use a separate export per reporting timezone. Empty downstream columns stay unknown. When qualified inquiries are unavailable, the board offers clicks and cost per click in the summary.
- Count a ratio from summed numerators and denominators, never by averaging ad percentages. The response fields use the [same meanings as the CSV report](analytics.md). CTR and share-qualified changes use percentage points. Other changes are relative percentages. The previous value must exist, and relative changes require a nonzero base.
- Group labels use the supplied brand confidence floor. Low-confidence and missing tags are grouped as unclear. Tag membership is descriptive. A model’s confidence is not an observed accuracy rate.
- The example **Review trend** badge requires an active creative and two fully comparable windows, each with at least 1,000 impressions and 10 qualified inquiries. It appears only when outbound CTR drops at least 20% relative and cost per qualified inquiry rises at least 20%. These are illustrative screening rules, not fitted thresholds. No frequency, audience saturation or causal diagnosis is inferred. Review the destination and distribution mix first.

## Handling the file

The file contains every included scope, including content hidden by a filter. A filter is not an access control. Generate separate authorized exports before sharing. Do not expose real boards in Git. No data changes when a viewer switches filters or opens a card.

For the fictional dataset, [compare per-ad results](../examples/board.html) with a verified split:

```sh
python kit.py analyze examples/board/batch.json examples/board/delivery.csv \
  --split angle --html private/angles.html
```

## Loaded ads

For ads you brought in with [`load-ads`](many-ads.md), choose **Compare two ads** in the menu of My ads. The board opens on the campaign with the most ads and uses the real names of your campaigns, ad sets and ads.

## Choose what to compare

Press **+** on a card to select it. **Select all** picks every ad under the current filters. **Compare** needs exactly two.

Editing a copy of an ad is [in development](design.md) and off by default.
