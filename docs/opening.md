# Is the opening a different idea?

Think of two travel flask ads. One shows steam to promise hot tea. The other shows a tipped flask over a map to promise a dry bag. The headline and picture can occupy exactly the same spaces. The action and the reason to buy both change. A second picture of the same steaming flask with a similar slogan may still be a useful edit, without adding much variety.

The kit reports how the opening looks, what it promises and what those two judgments mean together. It keeps the full ad reading, file differences and test eligibility separate. This is an editorial comparison. It cannot tell how an ad platform will rank a pair or whether people are tired of it.

## Try two images

Run the commands in the installed project. Use `uv run --locked` in place of `python` if needed. The first step works without a key or a workspace. Use only material you have permission to process. A chat assistant may send what it reads to its provider.

1. Prepare the [two original PNGs and copy.csv](creative-pair.md). Use the example below to try the flow with fictional ads.
2. Ask your assistant to inspect just the two images in order. Keep later copy and past decisions out of this first look. Use a fresh conversation if it already saw those details. The command returns only a version code, a form, viewing conditions and opening references. It makes no provider call.
3. Fill in the returned `write` object and save just that object in a private JSON file. Preserve its code. Say what you can actually see on each side and which benefit that evidence supports. Use `unclear` when you cannot tell. If the gain is absent, give it a JSON null.
4. Ask for the full reading separately. Apply both to see whether the rest of the ad gives a different emphasis.

```sh
python tools/creative_pair.py examples/pair warm.png dry.png --permission yes --opening-only
python tools/creative_pair.py examples/pair warm.png dry.png --permission yes --opening private/opening.json
```

Here is an example opening form. Replace the illustrative code with the actual one. Your observation can differ from this example.

```json
{
  "code": "copy the code from the opening form",
  "visual": "different",
  "promise": "different",
  "left": {"part": 1, "detail": "Steam rising from the flask", "gain": "Keep tea hot"},
  "right": {"part": 1, "detail": "A flask tipped over a map", "gain": "Keep belongings dry"}
}
```

To include a full review, add `--assessment private/full.json` from the [full pair reader](creative-pair.md). Add `--second-opening private/other.json` for an independently completed first-look form using the same code. Each reader needs evidence on both sides of each axis. A disagreement, a missing observation or an unclear reading withholds that axis regardless of reader order. If one opening shows no benefit, the promise is unclear. A form that compares two promises and names only one contradicts itself, and the kit asks for another look. Later body copy can qualify the claim or explain another use. It cannot increase the opening class.

By default, the basis is `asset_only`. For a real placement test supply two rendered PNG previews captured under matching viewing conditions and add `--basis placement_preview` to both commands. Include prominently visible leading words. Never assume the order or visibility of the long copy. A different crop, source revision, sound setting, file order or text needs its own read. The binding verifies which inputs the form belongs to. It cannot certify that a human, assistant or model read the artwork correctly.

## Read the result

| Visual treatment | Opening benefit | Result | What to consider next |
|---|---|---|---|
| Similar | Similar | Close variation | Keep useful local edits. Show the same benefit in action for a different look. |
| Similar | Different | Message variation | Keep both reasons to care. Check which other elements also changed. |
| Different | Similar | Visual refresh | Keep the benefit stable to compare ways to show it. |
| Different | Different | Distinct concept | Compare the complete approaches. Separate their effects in later tests. |
| Unclear on either axis | | Opening not established | Get the missing evidence or inspect the disagreement. |

Look for the dominant treatment and the focal action. A new setting, placement, age, name, colour or format on its own rarely proves a different opening. A shared grid can still carry a different demonstration. Neither a match score nor a count of changed tags selects the class.

The JSON object `diversity` has contract `creative_diversity.v1`. Its key fields are `visual_diversity`, `semantic_diversity.opening_promise`, `semantic_diversity.full_message` and `overall_diversity`. A missing class is null with `status=needs_evidence` and a reason under `blockers`. The old layout and full-story answers are still available separately. They never substitute for an opening observation. Old records stay unassessed until you read their openings.

Add `--testing headline`, `text`, `button` or `picture` to the local opening comparison to check the file changes for a proposed test. The local commands return `not_requested`, `not_isolated` or `unknown`. The internal evaluator reserves `eligible` for a trusted integration that independently verifies an active control, placement, audience, terms and all altered surfaces. No opening form or command-line declaration can supply those checks. If a headline changes in the picture as well as the separate text field, it is one idea on two changed surfaces. An input folder by itself does not establish a live control, stable terms, audience or placement. A changed file hash alone cannot show whether the visible contents differ. The [new ad check](many-ads.md) can compare saved ads and show which control is actually running.

Specify `--scope overlap` only when verified. Use `--scope disjoint` for confirmed independent markets. The default `unknown` leaves overlap unestablished. Market relationships affect reuse advice, never the opening class. A duplicate review flag requires overlapping audiences, a close opening, the same full benefit and no outstanding warning, unknown field or declared test. Two similar posters can answer different customer needs. Keep the opening class and compare both full ads. The flag never removes an ad. No flag establishes availability, a safe reuse right, fatigue or a publishing decision.

### Check classification quality before relying on it

A useful independent study includes unseen product families, markets and visual templates. One suggested starting design is 72 held-out pairs, 18 per opening class, across a physical product, local service and software. Include at least 12 video and 12 carousel pairs in the appropriate full-media workflow. Keep their results separate from the two-still command. Show the openings before the captions. Have two readers judge independently, then use a third to resolve disputes.

Report the number of distinct creatives and repeated text families, each class's recall, false merges and splits, missing decisions and the most common class as a baseline. Check especially for similar openings with different benefits. One wrong duplicate warning on this control is a reason to investigate. Never tune on the holdout or use these counts as a platform threshold.

## Save a workspace comparison

```sh
python kit.py --workspace private/studio compare-ads new-001 ad-002 --opening-only
python kit.py --workspace private/studio compare-ads new-001 ad-002 --openings private/opening.json --remember-opening
```

Use names from your own workspace. The reply to the first line has the form under `write` and the exact command that saves it under `then`. Both parts must have documented permission. For a carousel inspect the first card and document the rest in the separate full reading. For video record the observed interval beginning at zero, in milliseconds. Use `--sound on` for a sound-on reading on both calls. A muted result covers only that condition. Record a separate assessment when speech changes the message. Missing source files cannot be used.

For a video the reply lists stills under `video_moments` if you [made them](many-ads.md#what-people-see-first) before. With `--sound on` it also gives the words from your transcript for the first 3 seconds. They help a reader who cannot play the video. They are not part of the form, so an earlier reading stays valid. A still shows one moment. It is no evidence of movement, cuts or sound.

Use `--review FILE` if you also completed the ordinary workspace comparison. This is a separate form. You can also save it without an opening form, with `compare-ads new-001 ad-002 --review FILE --remember`. Then the opening stays open, and the kit doesn’t derive it. Saved later in the same order, both halves stay together. Without `--remember` (or `--remember-opening`, the older name) the comparison does not write to the workspace. With it, the kit keeps a local record in `ads/openings.sqlite` and rebuilds My ads. A fresh reading of the same pair in the same sound condition supersedes its display while preserving earlier observations. Repeating the same current submission adds nothing. With and without sound are two readings of one pair. If they differ, the closer class counts. A reader who couldn’t tell can say `unclear`. Then the answer says that, and the pair stays open. In a workspace with several places, a new ad without `--market` can be read next to any ad. That reading helps the check of the new ad, but no brief for one place uses it. Rights withdrawal, missing or changed media and edited copy prevent the old observation from being used as current. The database is private and unencrypted. Keep it with its workspace and include it in the customer's backup and deletion process.

Open **My ads → Variety check → Reviewed openings**. Only current, supported same-market records appear there. The new-ad view and applicable subsequent brief requests use the same resolved decisions. In Check a new ad, the opening stays separate from missing-file warnings, changes in terms and the control check. An opening review can clarify a tag-only guess for the same pair. A saved comparison has no performance evidence and does not approve either ad.

## Compare several ads or review a portfolio

```sh
python kit.py compare-ads private/pictures --permission yes --opening-only
python kit.py compare-ads private/pictures --permission yes --openings private/readings.json
python kit.py portfolio --opening-only --output private/forms.json
python kit.py portfolio --openings private/readings.json --output private/portfolio.html
```

The first two commands are for [folders of three to five PNGs](many-ads.md#three-to-five-ads-in-one-folder). The other two use the fictional portfolio by default. Start with the same eligible batch for both commands when using your own workspace. Use a separate readings file for each input. The portfolio form refers to source material by revision ID and digest. Open the corresponding originals before replying. No original media is embedded in the form.

For each pair you inspected return a filled `write` object inside one JSON array. Omit pairs you could not inspect. For two readings of a pair put both filled objects under `first` and `second` in a single array item. Do not put two separate items with the same code. An empty array records no readings. A folder review refuses stale codes.

### Reusing readings after a portfolio refresh

The portfolio checks eligibility again at the new snapshot date. Moving the date by itself keeps the reading for an unchanged, eligible pair. Preserve the same workspace, market, policy, revisions, left and right order, sound setting and media order. The source copy, placement, permissions and original content hashes must still match. Update the inventory with the actual current export. Never change dates just to keep a comparison eligible.

A portfolio can accept an old readings list when some pairs still match. It excludes unmatched codes from decisions and reports the number in the coverage note and in JSON under `opening_coverage.unmatched`. This count combines changed, retired, unauthorized and otherwise unrecognized bindings. It cannot determine the cause from a code alone. Check the new form to see which current pairs still need readings. The count under `read` includes only matching pairs. Malformed or duplicate entries and files with no matching readings are refused. Never paste an old observation under a fresh code. Older date-bound forms require a fresh first read once when upgrading.

The portfolio shows measured opening coverage and the candidate list. Visual search and message search can return different peers. Scores order candidates for inspection only. The number of opening families is unknown when the compared set is incomplete or inconsistent. If A looks like B and B looks like C, the kit will not infer that A looks like C. A re-pairing of well-supported existing treatments and benefits is identified as a recombination. The overall count applies to the supplied snapshot, including revisions hidden by a filter.

Keep each report private. The first-look procedure is separate from [portfolio tags and their evidence](portfolio.md), [historical similarity descriptors](diversification.md) and [the outcome of a chosen brief](brief-results.md).
