# Edit a draft in Figma

> **In development.** Making ad pictures isn’t part of the main flow. [Pick a brief](strategy-workflows.md) first. You need a design file, which the [draft editor](design.md) makes. It’s off by default. To try it, add `--with-editor` when you build a board or portfolio.

This optional development plugin turns a [design handoff](design.md) into editable layers in a Figma Design file. Start with the fictional [Driftloom handoff](../examples/design.json) on a blank page.

**Check the destination before importing.** The plugin requests no network access. Reading a handoff shows a local summary. Choosing **Create frames** puts the supplied artwork and copy in the open file, where Figma can sync them and collaborators may see them. Use only assets and text cleared for that file. No access token, REST API or published plugin is needed.

## Install a private development copy

1. Open a design file in the Figma desktop app. Choose **Plugins → Development → New plugin**. Select **Figma Design**, name it **Creative Signal Kit**, choose **Custom UI** and save to a new local folder outside this repository. [Figma’s development quickstart](https://developers.figma.com/docs/plugins/plugin-quickstart-guide/) illustrates these steps.
2. In that new folder, keep the generated `manifest.json` open. Figma assigned your development plugin an `id`. Keep that exact field in your copy only.
3. Copy [code.js](../integrations/figma/code.js) and [ui.html](../integrations/figma/ui.html) over the generated starter files. Replace the other fields in the generated manifest with those in the [bundled manifest](../integrations/figma/manifest.json). Keep your `id` alongside these fields. The final file must be valid JSON. Keep `allowedDomains` set to `["none"]`. See [Figma’s manifest reference](https://developers.figma.com/docs/plugins/manifest/) for the field definitions.
4. Run **Plugins → Development → Creative Signal Kit**. The supplied JavaScript runs as written. Skip the TypeScript starter build, which can overwrite `code.js`.

## Try the example

1. Choose [design.json](../examples/design.json). Expand either row to check its headline, copy, CTA, destination, image count and layout. The hostname is for review. The plugin never opens it.
2. Verify the page name, then choose **Create 3 frames**. Closing the dialog before this step leaves the page unchanged.
3. Find `pull-v2-1` and `pull-v2-2` side by side and `bike-v2-1` on the next row. Primary copy sits below each draft in its own text layer. Existing objects stay in place. Repeating the import creates another set.
4. Select **Photo** or **Logo** and replace the image fill. Edit **Headline**, **CTA** and **CTA background** separately. A missing logo uses editable brand text. The split layout reserves the top 60% for a photo. Overlay adds a separate shade layer. The type layout gives the headline more room and uses a small inset if a photo is supplied.
5. Check crops, logo contrast, line breaks, placement safe areas and legibility at the final size. Long text may shrink. The plugin uses Inter and can substitute black or white for low-contrast text. Review any substitutions against your brand rules.
6. Export just the art frames at **1×** as PNG or JPG. Keep each frame name as the filename stem, for example `pull-v2-1.png`. Keep the handoff copy in sync with edits before [bringing exports back into the kit](design.md). Imported drafts still need human review.

## Limits and verification

Use trusted, validated handoffs. The plugin checks field types, identifiers, text lengths, image prefixes and signatures before enabling creation. It accepts up to 32 MiB per JSON, 80 frames total, 20 parts per draft and 320–4096 pixels per frame side. Photos use embedded JPEG, logos use embedded PNG. Each image is limited to 8 MiB. A null photo can be replaced later in split and overlay layouts. Type layouts omit the inset when a photo is absent.

After confirmation, Figma loads the fonts and parses the image bytes before the first frame is created. [Figma limits images to 4096 pixels per side](https://developers.figma.com/docs/plugins/api/properties/figma-createimage/). Use stills only. If the page changed or an image fails, inspect the file, correct it and select it again.

Run `node tests/test_figma.js` from the repository root for an offline mock of the Figma API. It checks the sample, validation, the confirmation step, layer separation and cleanup after errors. To verify actual font metrics and crops, run the example in Figma and inspect the three exports.
