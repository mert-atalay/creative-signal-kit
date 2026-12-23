# Edit one ad or adapt a batch

> **In development.** Making ad pictures isn’t part of the main flow. [Pick a brief](strategy-workflows.md) first. The draft editor is off by default. To try it, add `--with-editor` when you build a board or portfolio.

```sh
python kit.py board --with-editor --output private/drafts.html
```

The board has the ads that ran. For ads that haven’t run yet, use `portfolio --with-editor`. The editor works on copies. It never writes to an ad platform.

![Editing two drafts in a local creative board](editor-preview.png)

## Try it in the browser

1. Open a card and select **Edit as draft**. For several ads, use the **+** on their cards or **Select all**, then **Edit drafts**. In a board’s **Patterns**, open a group first. **Select all** picks only the ads in that group.
2. The editor starts with a new revision ID. Select a draft from the dropdown. Change the headline, post copy, CTA, market, placement, layout, photo or logo. Open the other carousel parts with the arrows. The primary text is the accompanying post, so it stays off the artwork.
3. For a batch, turn on **Apply my next changes to all**. Only subsequent edits carry across. A photo swap applies to the same part number on each draft. Missing parts stop that change. A market change updates the configured hostname and clears any prior logo. A shared logo requires a single market. Check the CTA and all copy again after localization.
4. Use **Undo** for recent edits or **Reset draft** for the current item. **Keep in tab** retains a local working copy until reload. **Preview PNG** downloads the current part. **Download design** saves all drafts open in this editor. Use **Import edits** on the same page to continue from the JSON file.
5. Save the file before leaving. Neither your edits nor your private images are sent anywhere by the browser. Give the downloaded file the same protection as your source material. It contains embedded images and post copy.

**What is editable?** The kit composes a fresh layout with separate photo, headline, action and brand elements. It cannot separate text or logos already flattened into a JPEG. Use clean high-resolution originals before production. Board thumbnails are reduced for sharing. A missing photo is a placeholder. Video is represented by a cover or storyboard frame only. No change here edits an actual movie.

## Optional design integrations

| Destination | Input | What the designer gets |
|---|---|---|
| [Figma Design](figma.md) | Load the [development plugin](../integrations/figma/) and choose the JSON file | A new native frame per part, named layers, editable text and replaceable fills |
| [Canva](canva.md) | Create an editable PPTX locally, then import manually or authorize the optional Connect upload | One slide per part with text, image and shape objects. Check layer fidelity after import. |
| Local review | [Example design file](../examples/design.json) or [PowerPoint](../examples/design.pptx) | Two fictional drafts covering three pages. No account or network is needed to inspect the deck. |

```sh
python -m pip install -r requirements-design.txt
python tools/canva_import.py examples/design.json --output private/example.pptx
```

Use an existing private folder and a new filename. See [the design contract](../schemas/design.schema.json). The deck requires one size per export. Create separate decks for different placements. The Figma plugin handles mixed sizes. Layouts are approximate across renderers. Inspect crops, line breaks and contrast. Logo fallback is editable brand text.

## Return final renders to review

Download final artwork from the design tool. Keep the edited headline, primary text, market and CTA in the handoff JSON synchronized with any further edits. The JSON is the source of these fields. The kit never infers them from exported pixels. If design tools change the number of cards or the media type, use a new brief via `prepare`.

Name each completed export `<revision>-<part>`, starting at part 1. Use PNG, JPEG or WebP for stills and MP4 for an original video part. In the [sample](../examples/design.json) the expected files are `pull-v2-1.png`, `pull-v2-2.png` and `bike-v2-1.png`. Put them directly inside a private renders folder.

```sh
python kit.py apply-design examples/board/batch.json examples/design.json \
  --renders private/renders --output private/revised.json
python kit.py report private/revised.json --output private/revised.html
```

For an actual workspace point both commands at your own files and pass `--workspace private/my-brand` before the command. The importer requires an existing source, unique revision names, the expected number of parts, configured location and placement, a compatible size and actual local files. It measures the rendered files again. Technical or copy issues can still appear on review.

The new draft keeps its source link and intended concept. It does not inherit approval, rights, logo confirmation, evidence of claims, placement bounds, vision labels, embeddings or performance. Check these again. The kit never overwrites the original batch or changes campaign state. New performance belongs to a new verified use after a human releases the revision. Use the [context layer](context.md) to track those stages.

**For another round**, rebuild the board from the updated batch and the same delivery file, again with `--with-editor`. Each editor reserves IDs against every revision in the batch, including drafts without results. If the batch already contains `pull-v2`, editing `pull` again offers `pull-v3` when available. Include earlier versions in the batch. Separate snapshots cannot see each other's unsaved work or later changes.

## Boundaries

The editor operates on one version per source at a time. It uses the brand palette, available destinations and configured actions embedded in the local page. It never verifies the logo pixels or the meaning of the edited text automatically. The next preflight uses the current brand policy. Downloadable draft assets are not permission to share, launch or spend. Use prior versions to inspect what changed.
