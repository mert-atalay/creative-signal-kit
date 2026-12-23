# Editable slides for Canva

> **In development.** Making ad pictures isn’t part of the main flow. [Pick a brief](strategy-workflows.md) first. You need a design file, which the [draft editor](design.md) makes. It’s off by default. To try it, add `--with-editor` when you build a board or portfolio.

Generate a PowerPoint file locally, then choose whether to import it into Canva. The local export works without an account. Each draft gets one slide per card, in input order. The [fictional example](../examples/design.json) gives you a two-card carousel and a single ad.

## Try the offline export

Complete the [quick start](../README.md#run-locally). Install the optional slide dependency with `python -m pip install -r requirements-design.txt`. You can also open the [sample deck](../examples/design.pptx). Run these commands from the project folder. Choose an existing private directory and a fresh output name.

```sh
python tools/canva_import.py examples/design.json --output private/sample.pptx
python tools/canva_import.py private/design.json --output private/ads.pptx
```

Use the second command when you have your own `creative-signal/design-v1` file. Keep each file to one width and height. PowerPoint uses a single page size across the deck. The exporter converts the requested dimensions at 96 pixels per inch. Check the final image dimensions when exporting from your editor.

- **Split** places the photo above the headline and CTA. **Overlay** adds a separate translucent tint over a full-page photo. **Type** leads with the headline and places any photo in a narrow strip.
- The photo, supplied logo, headline, CTA and destination are separate PowerPoint objects. Replace a picture or change its crop in the editor. Without a logo, the brand appears as editable text. Missing photos show an “Add photo” prompt in split and overlay. Replace the prompt before sharing.
- The first three palette entries set background, text and accent in that order. Review contrast and readability, especially with long copy. The revision, card number and primary ad copy are in the speaker notes.

## Import the deck

For a manual handoff, upload the reviewed PPTX through Canva's file importer. Canva supports [PowerPoint design imports](https://www.canva.dev/docs/apps/rest-apis/reference/design-imports/). This route also works if you edit the presentation locally first.

For an automated import, verify the target account and obtain permission to send the **entire presentation**. It includes speaker notes, uncropped image bytes and any embedded metadata. Remove sensitive material from the source first. The command builds a fresh deck from JSON and sends that deck. It does not read edits from an earlier PPTX.

Supply `CANVA_ACCESS_TOKEN` through a secret manager or protected environment. For a user-authorized integration, request the `design:content:write` scope. See Canva's [authorization and import requirements](https://www.canva.dev/docs/apps/rest-apis/reference/design-imports/create-design-import-job/). The kit does not handle OAuth sign-in or token renewal. Keep credentials out of command lines and files.

```sh
python tools/canva_import.py private/design.json --output private/to-canva.pptx --allow-upload --confirm-rights --receipt private/canva.json
```

Both flags are required to upload. The optional receipt stores temporary editor links in `edit_urls`. Keep that file private. The CLI never opens links, accepts remote source URLs or logs editor links. It saves the local deck first, sends one binary import to Canva, then makes up to 15 status checks with a two-second pause before each. It follows no redirects and never retries the upload.

A successful import creates one or more designs named **Creative Signal drafts**. See Canva’s [job results and temporary links](https://www.canva.dev/docs/apps/rest-apis/reference/design-imports/get-design-import-job/). If the request fails, times out or cannot save a receipt, check Canva Projects before running it again. A second upload can create duplicates.

## Check before use

Open every page in Canva. Try editing the headline and replacing a photo. Check the crop, layer order, tint, line breaks, fonts, brand mark, CTA and final size. An import can change or flatten objects, and notes may be lost. Keep the JSON and PPTX for comparison. Export the finished cards in order and review the new revision before use. Importing creates drafts only. The tool cannot publish ads or confer approval.
