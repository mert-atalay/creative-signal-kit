# Which ad deserves another test?

A creative team has one slot for a new ad. One image shows the bag, the other shows a replaceable part. Their goal is to attract qualified inquiries. The example uses fictional products, AI-generated pictures, authored tags and simulated results.

![The two Northport ads with cost per qualified inquiry selected](case-preview.png)

Open `examples/index.html` locally, switch the metric and choose **Compare both ads**. From the general board, choose Northport and Last 14 days, then select the two stills. A third ad in this market is a carousel. Keep it out of this pair.

## Start with the decision

| Northport · 13–26 April 2026 | The everyday carry. | Change the pull. |
|---|---:|---:|
| Spend | USD 678.87 | USD 520.32 |
| Impressions | 56,572 | 43,361 |
| Outbound clicks | 994 | 755 |
| Outbound click rate | 1.76% | 1.74% |
| Inquiries | 119 | 91 |
| Cost per inquiry | USD 5.70 | USD 5.72 |
| Qualified inquiries | 57 | 61 |
| Share of inquiries that qualified | 47.9% | 67.0% |
| Cost per qualified inquiry | USD 11.91 | USD 8.53 |

Source for all figures is the [fictional daily CSV](../examples/board/delivery.csv) matched to [ad inventory](../examples/board/batch.json), data through 2 May 2026. Sum counts for the selected dates before calculating rates. For each ad, divide total spend by qualified inquiries. The relative difference is approximately 1 − 8.53 / 11.91, or 28%.

**What changed?** Click rates and cost per inquiry are close. The gap appears in the share of inquiries that qualified. Check that both ads used the same definition and follow-up window. Counts alone cannot explain why people qualified.

## Give the designer a specific test

Select **Edit the detail ad**. Use “Change the pull.” as the control. Try “Swap the pull. Keep the bag.” as the challenger. Keep the photo, post text, action, placement, audience and delivery conditions the same. Agree on a test duration and required outcome volume before launch. If the result is inconclusive, keep that in the review record.

![Headline editing on the creative board](editor-preview.png)

Download the editable design and review the new export. An edit carries no performance or approval history of its own. The kit never launches the test.

## Check a recommendation before using it

Open the [history example](../examples/context/index.html) locally and find Northport. It covers **four weeks** and asks about **click rate**. The two-week cost comparison above answers a different question. An assistant should flag that difference when asked which ad to use. [Trace the evidence IDs](context.md#trace-a-recommendation) or [test a tagging method](benchmark.md) before reusing a recommendation.

For a review before launch, open `examples/demo.html`. The headline-only change can go to a reviewer. The carousel needs a crop check. The video points to the wrong market. Each finding has a different remedy.

[Use your own ad](first-ad.md) · [See the full board](board-preview.png) · [Workflow map](workflow-preview.png)

## Why the combined result reverses

Use the [separate campaign exercise](../examples/board/groups.html). Select **All groups**, then check Discovery and Returning separately. The [fictional daily export](../examples/board/groups.csv) covers 13–26 April 2026, reported through 2 May.

| Campaign | Whole bag · outbound clicks / impressions | Close-up · outbound clicks / impressions |
|---|---:|---:|
| Discovery | 1,120 / 14,000 = 8% | 126 / 1,400 = 9% |
| Returning | 14 / 1,400 = 1% | 280 / 14,000 = 2% |
| Combined | 1,134 / 15,400 = 7.36% | 406 / 15,400 = 2.64% |

The whole-bag ad received most of its impressions in Discovery, where both ads had higher click rates. The close-up led in both campaigns. Compare versions within each audience before choosing a control. This second exercise contains no qualification results. Keep the cost example above separate.
