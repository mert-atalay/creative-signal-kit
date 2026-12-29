# Optional second reading of an offer

Use this private check when you want another opinion on one labelled still ad. The usual label workflow runs without it. The check prints a result and leaves saved labels, groups, spending totals and briefs unchanged.

## Preview locally

Choose a loaded ad with a complete revision, documented processing rights and its exact original PNG or JPEG. Redact sensitive material before importing the ad. The original file can contain hidden metadata. A different file needs its own revision. Missing material or undocumented rights stop the check.

Run the following from the kit folder, replacing the example workspace, revision and file with yours.

```sh
python tools/review_offers.py private/my-brand ad-001 private/my-brand-ads/media/course.png
```

The preview runs offline. It prints the revision, image and request fingerprints, destination, model, planned call count and a `confirm` code. Review the ad, all copy, permission to share with Google, provider terms, retention and cost. Keep the output private.

## Request the second reading

Only after approval for that exact request, set `GEMINI_API_KEY` in your environment. Keep it out of chat and files. Repeat the preview command with both `--allow-upload` and `--confirm CODE`, using the displayed code. A changed revision, label, file, request or label threshold needs a new preview. The code identifies the reviewed input. It cannot grant permission. Each confirmed run can incur a charge.

One request goes to Google's [Decisions API](https://aistudio.google.com/docs/decisions-api) using `gemini-decision-2`. It contains the original image, headline, post, button and three fixed questions. The prior labels, account, workspace, file path, destination field and performance figures stay local. Check the actual words and image for private details. There are no automatic retries or fallback models. If a call fails or its reply is invalid, the tool stops without a second reading.

## Read the result

- **Creative** asks if the ad presents an incentive. A clearly intended discount can survive a cut-off minimum. Denied or expired offers and ordinary prices alone do not qualify.
- **Commercial** asks if the stated conditions are complete and consistent across the words and image. The model can flag an incomplete amount, a missing minimum or a restriction in small print.
- **Role** distinguishes a saving, ordinary selling price or extra benefit. Each question has an unclear option. A tie also stays unclear.

`result.creative_offer` keeps the first observation. `result.commercially_supported` can stay true only if the kit already found support and the second reader sees a current, complete incentive of a compatible kind. A reduction needs a saving. A gift, trial, service, consultation, resource or event needs an extra benefit. Other categories stay open because these questions cannot confirm them.

The check compares broad categories. It cannot verify the exact amount or decide whether a business will honour an offer today. Two readers can miss the same restriction. If they disagree, inspect the original picture and words before using the offer.
