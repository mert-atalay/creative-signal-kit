# Create an editable static ad

> **In development.** Making ad pictures isn’t part of the main flow. [Pick a brief](strategy-workflows.md) first. The draft editor is off by default. To try it, add `--with-editor` when you build a board or portfolio.

Start with one existing still in a board or portfolio. Choose a local photo, request a generated background or use a type-only layout. Supply your own words or ask Gemini for a headline and post. The output is a [design file](../schemas/design.schema.json) you can edit locally. Your team reviews the finished artwork.

## Make the sample variation offline

After [installation](commands.md#install-the-cli), run from the project folder. The sample photo belongs to the fictional campaign and can be used for this example.

```sh
python kit.py create-ad examples/board/batch.json examples/creation/local.json \
  --source detail --photo examples/board/art/frame-4.webp --photo-rights \
  --output private/detail.json
python kit.py board --with-editor --output private/drafts.html
```

1. Open `private/drafts.html`. Choose **Import edits** and select `private/detail.json`.
2. Check the replacement headline, “Swap the pull. Keep the bag.” The post text, action and original photo remain the same. The editor composes a fresh layout. To isolate the headline, render both the control and challenger in that same layout.
3. Replace the brand text with your approved mark, inspect the crop and download the design. You can also [continue in Figma or Canva](design.md#optional-design-integrations).

For your own ad, start with [a local review](first-ad.md). Use the batch that produced that review, the same brand settings and the ID of a visible, complete static source. Add `--workspace private/my-brand` before `create-ad` for a configured workspace. Use a fresh output path. Only set `--photo-rights` when you have permission to use that exact file. The local photo stays on your machine. A thumbnail of its pixels is embedded in the private design.

## Decide what to generate

| Choice | Spec fields | Options | Provider requests |
|---|---|---|---|
| Existing copy | `copy` with `headline` and `primary` | None | 0 |
| Generate copy | `direction` and optional `claim_refs` | `--copy-model COPY_MODEL` | 1 |
| Local image | `layout` of `split` or `overlay` | `--photo FILE --photo-rights` | 0 |
| Generate background | Same layout options plus `background` | `--image-model IMAGE_MODEL` | 1 |
| Type only | `layout` of `type` | No photo or image model | 0 |

Pick one copy option and one visual option. Set `cta` to an allowed action. Use plain, single-line text. An assistant or another provider can prepare [the same JSON format](../examples/creation/local.json) for the offline route. Never put private customer information, links or credentials in these files.

## Preview Gemini requests without sending them

Replace the placeholders with available bare Google model IDs. The copy model must support structured JSON. The image model must support an image-only response and the requested aspect ratio through [generateContent](https://aistudio.google.com/api-reference/generate-content). Check [image generation capabilities](https://aistudio.google.com/docs/image-generation) for your account.

```sh
python kit.py create-ad examples/board/batch.json examples/creation/gemini.json \
  --source detail --copy-model COPY_MODEL --image-model IMAGE_MODEL \
  --output private/generated.json
```

This [sample spec](../examples/creation/gemini.json) plans two requests and sends zero. Inspect the models, request bodies and confirmation code. The fictional claim has an expiry date. If it expires, remove the reference and rewrite the direction around a current approved fact.

- **Copy** sends the creative direction, source customer question, brand voice, chosen CTA and the wording of explicitly selected claims that are valid in the source market today. The kit checks for forbidden phrases locally. A reviewer must verify the factual meaning of each line.
- **Image** sends your description, instructions for an unbranded photograph and an aspect ratio for the photo area. It receives no original image, logo, model-written copy or campaign metrics. Inspect the result for invented products, marks, people, text and misleading details before use.

Only after confirming permission, model access and costs, supply `GEMINI_API_KEY` through the process environment and repeat the reviewed command with **both** `--allow-upload` and `--confirm CODE`. Recheck the preview after changes. If either request fails, the command stops without retries or a partial design. Previous calls may incur charges. The test suite uses simulated replies. Live model availability, rates and output quality require your own verification.

## Return the artwork to review

[Import the final render](design.md#return-final-renders-to-review) using the same source batch. Each new revision starts without approval, media rights, tags or delivery history. Tag the actual exported pixels before comparing the new ad with earlier work. If the customer need or offer changes, create a separate brief with a new concept ID.

The editor supports one working draft per source in a snapshot. Apply the first export and rebuild the page before making another revision. This command creates static drafts only. For sequences use the [carousel](../skills/still-carousel/SKILL.md) or [video](../skills/video-storyboard/SKILL.md) skill.

## How memory affects an ad

A workspace `create-ad` checks for completed exports before selecting guidance. The selected source controls the market, objective, need, format and placement. The result contains a local `memory` receipt even when no match is available. The copy request can receive an opening direction. A background request can receive a framing suggestion. The request preview and confirmation cover that guidance. Recheck the preview when the underlying evidence changes.

A design composed from supplied words and a photo keeps those inputs unchanged. Review the local guidance and [memory use history](learning.md) when deciding what to edit. The saved design carries no memory metadata. Only the authorized operator can decide to share generated artwork.
