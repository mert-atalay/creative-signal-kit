# Compare artwork, copy and the combined ad

Use `embed` when you have permission to send one complete revision to Google's Gemini Developer API. The other revisions stay local. A successful run makes **three potentially billable requests**. You can run the demo, review and the tests without a key.

## Run one revision

1. Check your provider terms, retention requirements and rights for every image and the supplied copy. Document the approval privately. The adapter requires `checks.rights` to be `documented` and `completeness` to be `full`. These declarations cannot verify consent.
2. Supply your own `GEMINI_API_KEY` through the process environment using a secret manager. Keep it out of commands, JSON, logs and source control.
3. Use the exact files registered by `prepare`. Check the selected copy and pixels for sensitive content before authorizing upload.

```sh
python kit.py --brand private/brand.json embed private/batch.json \
  --revision draft-a --media private/ad.png \
  --output private/vectors.json --allow-upload

python kit.py --brand private/brand.json review private/vectors.json
```

The output is a **new private batch** with the selected revision's vectors. To compare two ads, run `embed` on the new batch with the peer's revision ID, media and a fresh output path. Run `review` on that result. Only eligible peers in matching spaces can produce a cosine score. Missing scores mean unknown.

## What leaves the machine

| View | Input sent to Google | Interpretation |
|---|---|---|
| Visual | All images in registered order, without supplied copy | Artwork similarity can include text visible in the image. |
| Message | Primary text, headline and CTA separated by line breaks, with the sentence similarity prefix | Supplied copy only. No OCR, translation or location masking. |
| Joint | The same copy without a task prefix, followed by all images in one content object | Gemini fuses the parts into one vector. Review individual cards separately for order changes and reuse. |

The adapter checks each file fingerprint, part order and display dimensions locally. It applies EXIF orientation and removes source metadata, including embedded color profiles. Opaque JPEG and WebP photos become RGB JPEG at their original dimensions. If an individual encoded photo exceeds the local cap, the encoder tries lower quality settings locally before rejecting it. PNG artwork stays PNG. Inputs with transparency become RGBA PNG, with hidden RGB values cleared on fully transparent pixels. Visible and partially transparent pixels may still contain sensitive information. Filenames, destination fields, tags, intent, identifiers and brand policy stay local.

Use one PNG, JPEG or WebP still, or two to six carousel cards listed after a single `--media` in order. Video, animations and partial sets are unsupported. Local caps are 40 million pixels per image, 10 MiB total before and after conversion, and 4,096 UTF-8 bytes of combined copy. All files are checked before any request. The model's 8,192-token input limit is separate. The adapter does not count tokens or verify provider-side coverage. [Google model limits](https://ai.google.dev/gemini-api/docs/models/gemini-embedding-2) · [Input formats and fusion](https://ai.google.dev/gemini-api/docs/embeddings)

## Comparison and failures

The adapter calls [embedContent](https://aistudio.google.com/api-reference/embeddings/embed-content) directly over HTTPS at `generativelanguage.googleapis.com`. It puts the key in a header, uses a 30-second socket timeout and follows no redirects. A failed request stops the run without automatic retries or partial vectors. Earlier requests may already have been processed.

**Moving from 1.0.0.** The image recipe changed. Visual and joint vectors now use `gemini-embedding-2-3072-l2-visual-v2` and `gemini-embedding-2-3072-l2-joint-v2`. The copy-only space stays `gemini-embedding-2-3072-l2-message-v1`. Older visual and joint scores remain unknown when compared with the new spaces. Keep the old vectors and re-embed the intended peers into fresh files before comparing. If your policy pins vector spaces, [calibrate](calibration.md) and [version your settings](history-upgrades.md) before updating them.

Each vector space identifies the model alias, default dimension, normalization, input view and recipe. The adapter validates 3,072 finite numbers, rejects zero norms and applies L2 normalization. Compare cosine scores within each view. Calibrate thresholds on reviewed local pairs. Similarity alone cannot establish duplicate intent or predict delivery. If the model or preprocessing changes, version the space and re-embed peers before comparing. The model alias does not pin backend weights.

Run `python -m unittest discover -s tests -p test_embeddings.py` for offline checks. A mock HTTPS transport exercises requests, response validation and the CLI. Live API availability and similarity quality require separate verification.
