# What the ad says and when it ran

An ad for a Saturday pottery class asks for applications. The customer may need weekend hours. The topic may be the class schedule. The invitation is to apply. None of that proves a discount, a seasonal campaign or which audience actually received the ad.

## Ask a local assistant

> Review the current ads in my workspace. Identify the decision each ad addresses, its main topic, the next step, any separate incentive and its timing cue. Show the evidence. Keep dates from the results file separate. Never infer actual ad targeting. Give me one reading if no second independent reader is available.

1. Start with a workspace from [Load my ads](many-ads.md). Run `python kit.py --workspace private/brand review-messages`. It returns a plan, ordered local media paths and a form. Only the latest eligible version of each ad enters this pass. Keep the files private. Permission to inspect a file does not itself authorize a remote upload.
2. To customize, copy the audience, theme and program dictionaries from `plan.vocabulary` into a private JSON file. Supply `--profile topics.json` when preparing and saving the review. The kit remembers the vocabulary after a successful save. Use audience codes for decisions, themes for messages and programs for named products. To change the vocabulary later, prepare a fresh review with the new profile.
3. Give the reviewer the plan and the permitted media without previous answers, performance, campaign names or intended labels. Review one ad at a time. Each reader returns the complete `form` only as a JSON file with the original binding and a distinct alias. A second reader must make a fresh reading without seeing the first. A different alias alone does not establish independence.
4. Check the proposed groups using `python kit.py --workspace private/brand review-messages --review first.json --review second.json`. Omit the second flag if only one reading exists. Repeat with `--save` to store the review and refresh the local **My ads** report. No command here calls an API. Only the assistant or model you separately use to read files may need a provider.
5. Open **What the ads say** on My ads. Filter by audience, topic, invitation, incentive or timing. Open an ad to check the supporting passage. A separate label section keeps historical performance groupings intact. This workflow never approves an offer, declares stock or changes targeting.

## Reading rules

- **Audience** describes a decision the reader is making. “Still looking for a weekend class?” supports a scheduling need. A town in a signature alone says little about motivation.
- **Topic** is the most prominent reason to choose. Inspect the main claim, visual story and opening copy. Do not let a repeated list or the final button override the main message.
- **Invitation** identifies the action or product presented. An application notice and a request to tour are different. A bare inquiry button can support only an inquiry.
- **Incentive** describes a mention. Separate a special discount from a standard price, ordinary availability or third-party funding. Keep monetary and eligibility checks in the standard [offer workflow](vision.md). Never treat these labels as clearance.
- **Timing** requires a reference in the creative itself. Distinguish dates, events, holidays and deadlines from a launch or a life milestone. A recurring schedule and “now available” alone cannot prove a season. “Not seen” means that two complete reviews found no such cue. It cannot guarantee year-round suitability.

Each message field takes `[code, source, excerpt]`. For example, `["booking", "text", "Book a tune-up."]` cites a service message. Use one continuous source passage, including key conditions. The kit resolves canonically equivalent Unicode spelling to the original excerpt and its offset. A button such as “Apply now” cannot prove that a program is accepting applications. Substantive words repeated in the post can still be evidence.

A carousel can have a separate headline under each image. Read every nonempty headline in `cards` and list its position in `inspection.cards`. Positions start at 1, including blank slots. If only the second card has a headline, use `"cards": [2]` in the inspection. Cite its words as `["discount", "card:2", "Save 25% by October 23"]`. Inspect the media separately. An unread headline keeps absence claims open. Recheck older carousels whose review omitted these headlines.

A profile can extend the short action list for your language. Here is a fictional repair shop profile.

```json
{
  "audience": {"commuting": "Riding to work", "recreation": "Weekend rides"},
  "theme": {"service": "Repairs", "rental": "Renting equipment"},
  "programs": {"tuneup": "Bike tune-up"},
  "actions": {"inquiry": ["En savoir plus"], "other": ["Réserver"]}
}
```

### What each reader saw

For a complete two-card carousel, include `"reviewed": "full"` and `"inspection": {"parts": [1, 2], "audio": []}`. If card 2 is a video, include 2 in `audio` only after checking its sound or verifying it has none. Numbering starts at one. For a single still, an older form with a full reading and no inspection field remains valid. Fill every new form explicitly.

Use `art:2` for wording printed on card 2, `visual:2` for an observed scene supporting a theme and `speech:2` for speech in an inspected video part. A media reference establishes which part the reader inspected. The reader remains responsible for the interpretation. Missing inspection, a skipped clip or an incomplete source cannot establish “not seen”. The separate vision field report can withhold a tag even if a message reader inspected the entire ad. The two checks answer different questions.

Use `"programs": [["tuneup", "headline", "Bike tune-up"]]` for visible product evidence. Plain codes such as `"programs": ["tuneup"]` remain accepted as reader observations. My ads shows single readings and disagreements. One ad can appear in several product groups. Do not add the groups to count unique ads.

### Moved workspaces and older reviews

New message reviews travel with the complete workspace. Preserve all source files and their order. Rebuild with `python kit.py --workspace private/brand pages`. If a review no longer matches, the command and the page explain why. Older reviews that still use a folder-bound fingerprint need a fresh review in the original location before moving. A change to the brand, vocabulary, permission or source can require another reading. Never copy a binding from a previous form into a new one.

The local file `ads/message-review.json`, any previous versions and exported pages can contain private excerpts. Rebuilding hides ineligible data in the current view. Old copies still need separate retention controls. This portability applies to message reviews. Do not move a live worker ledger.

## Observed delivery

Use **Season** or open an individual ad to see reported months. In the CLI run `python kit.py --workspace private/brand delivery-calendar`. Add `--ad ad-001-v2` for an exact revision. The account timezone and imported date window apply. A positive impression confirms a day of exposure. A missing date, a missing value and a reported zero are different.

The revision view excludes ambiguous days. The all-ads calendar can include versions running at different times. Only complete, comparable calendar months on the same revision can supply the prior-year impression figure. That is a volume comparison. Budget, targeting and the campaign schedule can change volume. To investigate seasonal response, compare the same objective, unit, market and attribution settings with enough repeated periods, spend and results. The calendar never writes a seasonal creative tag.


Once you explicitly set the reporting timezone, later imports must agree. If the first import only assumed UTC, correct it by supplying the complete unchanged report with the intended timezone and confirming the preview. Use separate workspaces for different account timezones. When a count is missing, a displayed lower bound includes only known impressions.
