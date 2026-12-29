# Tag a portfolio without sending the whole folder

Use `tag-batch` to add observations to untagged ads with your own Gemini API key. Without a key, [let an assistant label them](vision.md#let-an-assistant-label-many-ads). Each request contains **one creative revision**. The default command prepares every eligible request locally and prints a checklist. It sends nothing, creates no files and requires no key.

The model receives the supplied copy, CTA, allowed tag values and original files. It never sees performance or the intended label. The optional `--share-glossary` flag includes all customer questions and `--share-labels` includes the complete theme and audience label dictionaries. Check their contents before allowing either. A changed option requires a fresh confirmation.

## Ads you loaded

Ads from [`load-ads` or `add-ads`](many-ads.md) need no batch file. This previews one request per ad and sends nothing. If an ad changes while the agent works, its labels aren’t saved, because they’re about the earlier one.

```sh
python kit.py --workspace private/my-brand tag-batch --model MODEL_ID --share-glossary --share-labels
```

If the preview is right, repeat it with `--allow-upload --confirm CODE`. The labels go straight to My ads. The two sharing options send Google your customer questions, audiences and themes, so the labels can use them. This route has been tested live with fictional ads. A completed observation can contain uncertain tags. Inspect each field in My ads before using it to guide a brief.

The kit remembers that you label with Gemini. [A new ad you check](many-ads.md#check-a-new-ad) goes first in the next run. To label only that one, add `--revision new-001`. To go back to your assistant, run `save-labels --with assistant`.

## Rehearse with a fictional ad

Run these commands from the project folder after [installation](commands.md#install-the-cli). Choose fresh output names. The included sample photo permits the local preview.

```sh
python kit.py first-ad examples/board/art/frame-0.webp --brief examples/board/first-ad.json --preview --output private/tag-practice
python kit.py tag-batch private/tag-practice/draft.json --model gemini-example --media examples/board/art/frame-0.webp --output private/tag-preview
```

Expect one eligible revision, `field`, one planned call and zero attempts. The example model name is a placeholder. Stop here to stay offline.

## Preview your files

Prepare a [batch](workflow.md#bring-your-own-exports) or use an existing verified inventory. The command includes every status, including historical ads. Select only the exact files you may process.

```sh
python kit.py --workspace private/my-brand tag-batch private/batch.json \
  --model your-model-id --locale en --media private/a.jpg private/b.png \
  --output private/tag-run
```

Replace `your-model-id` with your provider model ID before previewing. To narrow the set, repeat `--revision ID` for each chosen version. Supply up to 512 files explicitly. File hashes determine the matches and the batch determines card order. One source file may serve multiple revisions. Check each revision's rights separately.

- **Eligible** requires documented rights, a complete untagged revision and all matching original files. Verify the ad and copy in the source batch before authorizing anything.
- **Skipped** includes existing tags, unresolved or restricted rights, incomplete revisions and missing files. Skipped units stay in the output. Existing labels are preserved.
- **Limits** allow up to 20 eligible requests per run. An empty or over-limit set has no confirmation code. Use smaller groups as needed. Preview counts are calls, not a price estimate. [Media and request limits](gemini.md#tag-one-prepared-revision) apply per revision.

## Authorize only the reviewed requests

If authorized, supply `GEMINI_API_KEY` through your private process environment. Repeat the exact preview command and append `--allow-upload --confirm CODE` using its confirmation code. Provider charges may apply.

The preview identifies the model, prompt version and definition scope. Check `definitions` for `angle` (Compact or Full), `strategy` (full built-in guide) or `ids_only` (custom version). It also contains IDs, rights, file digests, match indicators and request fingerprints. An **authorized request** includes original media bytes with embedded metadata or audio, headline, primary copy, call to action, part information, locale, tagging instructions and allowed vocabulary. It omits delivery results and other ads. Display names and need definitions are excluded unless you explicitly select the corresponding sharing flags. [Single-ad tagging](gemini.md) uses the same opt-in choices.

The kit validates all planned inputs locally before the first call, then checks each request again before sending. A changed selection, request or batch requires a new preview. The code binds the inputs to your review. It cannot verify consent or account permissions.

## Review or recover

The new private folder contains `batch.json` with the full inventory and `receipt.json` with request fingerprints, attempts and completed IDs. Successful observations are checkpointed one at a time. A failure stops the run without retries. If it stops or you interrupt it, inspect both files and check provider activity for any in-flight ID before authorizing more calls. A failed or interrupted request may have been billed. Preview the saved `batch.json` again with a fresh output folder to skip completed observations.

```sh
python kit.py --workspace private/my-brand portfolio private/tag-run/batch.json --output private/portfolio.html
```

**Read token use.** In `receipt.json`, `token_usage` records only reported numeric counters from [Gemini usage metadata](https://aistudio.google.com/api-reference/generate-content). Each counter has its own sum and number of reporting calls. A reported zero counts. A missing counter stays unknown. Coverage is `complete` when every attempted call reported prompt, candidate and total tokens, and all present optional counters cover every call. Otherwise it is `partial` or `unreported`. A rejected response can still report usage. Do not add token categories to the provider total or treat this as a billing statement.

Open the portfolio locally. Inspect the [evidence for labels](vision-audit.md) and check disputed tags manually. To include images, supply only permitted files via `--previews`. For another group, always start from the most recent batch so you keep previous results.


## Inspect independent fields

Include `--review-fields` on both preview and submission when using Gemini. If the accepted request returns an unusable observation, the batch still stops. When the matching response can be inspected, check `receipt.json` for a link to the private `field-review.json` file. No second inference is made.

- `stock_valid` means the record passed its structural checks. Review the eligible fields and their evidence individually.
- `partial_diagnostic` lists separately supported observations and withheld fields. Never load this as a complete ad. An invalid shared source, coordinate or segment can affect multiple labels. Offers and derived commercial claims cannot be rescued through this route.
- `rejected` means the evidence could not be isolated safely. Treat missing results as unknown.

For a trusted archived response run `python -m src.creative_signal.field_recovery --help` in the checkout. Use the receipt digest from the original trusted intake, along with the same unit bytes, workspace taxonomy, processing scope and ordered files. An altered receipt and a freshly computed hash do not authenticate a provider. The command prints a private field report. It does not save a replacement observation, restore an approval, change performance or send the input to a provider.
