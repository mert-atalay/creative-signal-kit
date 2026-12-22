# Tag media or draft copy with Gemini

Both commands below send content to Google and may incur charges. For local review, use `python kit.py review private/batch.json` instead.

## With a brand workspace

Preview the text payload locally with `python kit.py --workspace private/my-brand packet brief-synthesis --output private/draft-packet.md`. Run the same skill and optional assignment through `write` only after checking it. The packet includes the product, decision, customer question, chosen message, CTA, voice, examples, visual guidance, reporting goal and confirmed wording referenced by this brief that is current and in scope. Source notes, unselected claim records and manual checks are excluded. You can still disclose sensitive material in an assignment or user-defined field. Review the entire packet before sharing.

The workspace writing packet includes the selected audience and theme display names when configured. For `tag`, the model sees allowed IDs by default. If those IDs are opaque, you can provide extra definitions after checking the contents and permissions.

- `--share-glossary` sends all customer questions keyed by need ID.
- `--share-labels` sends the audience and theme display names keyed by ID.

These switches are independent. Neither identifies the brief's target choices. Keep the same settings across repeated trials. The commands below use the standalone profile flags and show their data boundaries.

## Before sending anything

1. Confirm permission to send the exact content for this purpose. Review your provider account's terms, retention and billing settings. Remove private metadata, signed links and unnecessary personal information **before** preparing a revision. The adapter sends the original bytes, including embedded metadata and audio.
2. Have your secret manager supply `GEMINI_API_KEY` in the process environment. Keep it out of files, prompts and command arguments. The adapter reads only this variable and sends it in the `x-goog-api-key` header.
3. Replace `MODEL_ID` with a bare model ID available to your account. For tagging choose a model that supports the supplied media, system instructions and JSON Schema output through [generateContent](https://ai.google.dev/api/generate-content). A model alias can change over time. The CLI records the requested ID with periods converted to hyphens.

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

Each invocation makes at most one direct HTTPS request to `generativelanguage.googleapis.com`. It uses a 120-second socket timeout and a 2 MiB response cap. The client follows no redirects and performs no automatic retries. Blocked, truncated, malformed or ambiguous replies fail the run. A timeout can occur after Google receives the request. Record the failed attempt and check your account before deciding to retry.

Python callers should pass `GeminiObserver(model)` to `provider.annotate_unit` with an explicit authorization decision. Calling `observe` or `write` directly initiates a network request and bypasses CLI permission checks. The [offline tests](../tests/test_gemini.py) mock the transport. They do not establish live model compatibility or observation accuracy.

## Strategy profile

With `strategy-v1`, tagging includes the [generic field definitions](../config/strategy-guide.json). The same guide is used for the model comparison harness. Account-specific display names and need descriptions remain opt-in. Check token limits, vocabulary choice and estimated charges before authorizing a batch. No live result is assumed.

## Workspace memory

Creative `packet` and `write` commands look up matching workspace memory automatically. Use `packet` first to inspect it locally. If the request would include creative guidance, `write` needs `--share-context` as well as `--allow-upload`. A connected `create-ad` uses the separate exact request preview and confirmation workflow. Its guidance is limited to controlled phrases. Free-text takeaways and the underlying delivery ledger stay local. A standalone explicit broader context request can include measurements and aliases. [Inspect the differences](learning.md).
