# Tag media or draft copy with Gemini

**Want labels for the ads in My ads?** Choose “your own vision agent” when the kit [asks how to label](many-ads.md#two-ways-to-label), and follow [these two commands](tag-batch.md#ads-you-loaded). This page is about how the Gemini route works.

## What powers the vision agent

The [adapter](../src/creative_signal/provider.py) reads the [evidence-tagging skill](../skills/evidence-tagging/SKILL.md) for each observation. It combines the instructions with the workspace vocabulary and [Gemini response contract](../src/creative_signal/gemini.py). The built-in Strategy taxonomy also includes its [field guide](../config/strategy-guide.json). The model gets one ad at a time, without its intended labels or performance. The host checks the response, evidence IDs, vocabulary and media coverage. Review the actual words and images to judge accuracy.

## Try it without a key

From an [installed checkout](commands.md#install-the-cli), run the following in a fresh folder under `private/`. The supplied asset is fictional. The demo alias `gemini-example` exercises the adapter locally. Replace it with a real bare model ID before checking access or planning a live run. No requests are sent.

```sh
python tools/check_connections.py
python kit.py first-ad examples/board/art/frame-0.webp --brief examples/board/first-ad.json --preview --output private/vision-practice
python kit.py tag-batch private/vision-practice/draft.json --media examples/board/art/frame-0.webp --model gemini-example --output private/vision-preview
```

Expect one planned request and zero attempts. The preview shows file and request fingerprints. The [batch guide](tag-batch.md) covers the explicit upload step and reading the output.

**Check access separately.** With the correct `GEMINI_API_KEY` in your process environment, `python tools/check_connections.py gemini --model MODEL_ID --allow-read` checks [model metadata](connections.md#gemini) only. If the key is rejected, verify it through your provider and replace it in the local environment. Never paste keys into the terminal command, a chat or a project file. A metadata check cannot verify output quality or permission to generate.

## Go from two ads to a reviewed label

1. Follow [First campaign](first-campaign.md). For the model route, leave manual tags blank for those ads. Confirm file rights independently.
2. Preview [tag-batch](tag-batch.md) with the reviewed files, selected revisions, locale and taxonomy. Confirm all provider costs and permissions before enabling an upload. Use the same options for the real run.
3. Open the new batch in the [portfolio](portfolio.md), review labels and evidence and keep observations separate from approvals. Check an independent sample using the [calibration playbook](calibration-playbook.md). Repeat with the same inputs and record disagreement before relying on tags.
4. Pass the reviewed batch to `match`. If a need is missing, disputed or does not match the brief, check the source before expecting the next draft to reuse it.

The single-ad `tag` and `write` examples below send content to Google and may incur charges. Use `review`, `packet` and the unconfirmed `tag-batch` for local work.

## With a brand workspace

Preview the text payload locally with `python kit.py --workspace private/my-brand packet brief-synthesis --output private/draft-packet.md`. Run the same skill and optional assignment through `write` only after checking it. The packet includes the product, decision, customer question, chosen message, CTA, voice, examples, visual guidance, reporting goal and confirmed wording referenced by this brief that is current and in scope. Source notes, unselected claim records and manual checks are excluded. You can still disclose sensitive material in an assignment or user-defined field. Review the entire packet before sharing.

The workspace writing packet includes the selected audience and theme display names when configured. For `tag`, the model sees allowed IDs by default. If those IDs are opaque, you can provide extra definitions after checking the contents and permissions.

- `--share-glossary` sends all customer questions keyed by need ID.
- `--share-labels` sends the audience and theme display names keyed by ID.

These switches are independent. Neither identifies the brief's target choices. Keep the same settings across repeated trials. The commands below use the standalone profile flags and show their data boundaries.

## Before sending anything

1. Confirm permission to send the exact content for this purpose. Review your provider account's terms, retention and billing settings. Remove private metadata, signed links and unnecessary personal information **before** preparing a revision. The adapter sends the original bytes, including embedded metadata and audio.
2. Have your secret manager supply `GEMINI_API_KEY` in the process environment. Keep it out of files, prompts and command arguments. The adapter reads only this variable and sends it in the `x-goog-api-key` header.
3. Replace `MODEL_ID` with a bare model ID available to your account. For tagging choose a model that supports the supplied media, system instructions and JSON Schema output through [generateContent](https://ai.google.dev/api/generate-content). A model alias can change over time. The CLI keeps short, lowercase IDs that fit the local reference format. For other IDs, including those with a period, it uses a readable `mref-` alias and a digest of the exact ID. This keeps `example-1.2` distinct from `example-1-2`. Batch receipts include the requested ID and its local reference. Keep older model trials separate when comparing consistency.

## Tag one prepared revision

Use the same brand, revision and files you used for local preparation. Set `checks.rights` to `documented` only when you have verified those rights. The command checks the bytes against each recorded digest and writes a new batch.

```sh
python kit.py --brand private/brand.json tag private/batch.json \
  --revision draft-a --model MODEL_ID --locale en \
  --media private/ad.png --output private/tagged.json --allow-upload

python kit.py --brand private/brand.json review private/tagged.json
```

The request includes the ordered files, headline, primary copy, CTA, part dimensions and durations, format, completeness, locale, tagging instructions and allowed label values. The CLI omits the target labels, destination field, past results and other revisions. Check the vocabulary for sensitive terms before upload.

| Input | Local checks and limits |
| --- | --- |
| Still | One JPEG, PNG or WebP. The displayed dimensions must match the manifest. Animated images and images over 40 million pixels are rejected. |
| Carousel | List every file after one `--media` flag, in original order. The batch limit is 128 parts. The chosen model can impose tighter limits. |
| Video | Use a short MP4. Preparation requires `ffprobe`. The adapter recognizes an initial `ftyp` box with major brand `isom`, `iso2`, `mp41`, `mp42`, `avc1` or `M4V `. This check does not establish codec support. |

The CLI accepts up to 15,000,000 raw bytes in total. The adapter caps the entire request at 20,000,000 bytes **after** base64 encoding and adding the instructions and schema. Leave room for this overhead. Prepare a new revision if you re-export the file. No file hosting or URL fetch is used. See Google's [image input](https://ai.google.dev/gemini-api/docs/image-understanding) and [video input](https://ai.google.dev/gemini-api/docs/video-understanding) guides.

The adapter asks for named rows to keep the [structured output schema](https://ai.google.dev/gemini-api/docs/structured-output) small. It rejects repeated names and reconstructs the kit's tag maps. The host checks the full vocabulary, evidence references, timing and coverage. These checks cannot establish whether an observation is true. Video processing can miss short overlays and speech. Verify claims, labels, time spans and audio against the original. See the [vision review guide](vision.md).

## Write a draft

```sh
python kit.py --brand private/brand.json write brief-synthesis private/assignment.txt \
  --model MODEL_ID --allow-upload --output private/brief.md
```

This sends the selected skill, assignment and brand context as text. Review the brand name, voice, needs, palette, allowed CTAs, forbidden terms and **entire claims register** first. Treat returned Markdown as untrusted draft text. Check claims, links, approval scope and expiry before using it.

## Handling errors

Each single-ad tagging or writing invocation makes at most one direct HTTPS request to `generativelanguage.googleapis.com`. It uses a 120-second socket timeout and a 2 MiB response cap. The client follows no redirects and performs no automatic retries. Blocked, truncated, malformed or ambiguous replies fail the run. A timeout can occur after Google receives the request. Record the failed attempt and check your account before deciding to retry.

For a text or structured reply, the adapter excludes parts explicitly marked `thought: true`. It requires one completed candidate and one nonempty answer. A summary without an answer, multiple competing answers, malformed data and blocked responses stop the run. See the [provider response format](https://aistudio.google.com/api-reference/generate-content).

Python callers should pass `GeminiObserver(model)` to `provider.annotate_unit` with an explicit authorization decision. Calling `observe` or `write` directly initiates a network request and bypasses CLI permission checks. The [offline tests](../tests/test_gemini.py) mock the transport. They do not establish live model compatibility or observation accuracy.

## Label definitions and prompt versions

The [tagging skill](../skills/evidence-tagging/SKILL.md) uses the active vocabulary. The `evidence-v6` tagging recipe includes definitions for the active angle choices in Compact and Full. It also asks for the ad’s exact words in quotation marks. For the customer question, the audience and the reason to care, the kit looks those words up in the ad and holds back a label that made them up. If a word such as “no” turns a quote around, the recipe asks for that word too, and the kit holds a label back without it. That check also covers labels you saved before. Only the selected IDs are allowed. Strategy sends its complete built-in guide, with fixed values listed once. The provider grammar names the fields and the kit validates every returned choice against the complete local contract. A custom version receives its IDs without an automatic guide. [Check the profile differences](taxonomy.md#choose-the-smallest-useful-set).

With `strategy-v1` or `strategy-v2`, tagging includes the [generic field definitions](../config/strategy-guide.json). The same guide is used for the model comparison harness. Account-specific display names and need descriptions remain opt-in. Check token limits, vocabulary choice and estimated charges before authorizing a batch. No live result is assumed.

## Workspace memory

Creative `packet` and `write` commands look up matching workspace memory automatically. Use `packet` first to inspect it locally. If the request would include creative guidance, `write` needs `--share-context` as well as `--allow-upload`. A connected `create-ad` uses the separate exact request preview and confirmation workflow. Its guidance is limited to controlled phrases. Free-text takeaways and the underlying delivery ledger stay local. A standalone explicit broader context request can include measurements and aliases. [Inspect the differences](learning.md).
