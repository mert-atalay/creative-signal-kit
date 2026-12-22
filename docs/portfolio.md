# Build a tagged creative portfolio

The portfolio answers “What have we made?” The [performance board](board.md) answers “What happened when it ran?” Both use the same revision IDs. Start with the portfolio when you have drafts, existing ads or incomplete delivery records.

![The portfolio shows each creative beside its market, format and supported topics](portfolio-preview.png)

The bundled portfolio uses the [Strategy profile](taxonomy.md) with illustrative observations. The performance board preserves its original Full profile. Both use the same fictional revision IDs and pictures. Keep real comparisons within a single tagging recipe. Use [competitor watch](watch.md) for external material.

## Try the example

Open `examples/portfolio.html` after extracting the project, or run the following after [installation](commands.md#install-the-cli).

```sh
python kit.py portfolio --output private/portfolio.html
```

1. Open **Topics**. Choose Northport, then **Need → Repair**. Two ads address the same problem through different themes.
2. Open **Change the pull.** Expand an evidence label to inspect its source. Expand **Compare similar work** and **See what changed**. The still is also the second card in the carousel. It plays a different role in each opening.
3. Open **Plan the next ad**. Choose a headline test or explore a customer question. Download the brief. Its inputs include the reference post and up to eight eligible related records in that market and objective. Check the evidence before supplying it to an assistant.
4. Choose **Edit as draft**. You can also choose **Import edits** and select [the local variation](../examples/creation/design.json) to see the headline “Swap the pull. Keep the bag.” in the editor. The photo, copy and layout remain editable. [Create your own variation](create-ad.md).

![A shared picture has different roles in a single ad and a carousel](portfolio-comparison.png)

## Add your existing ads

Use your own workspace, separate from the fictional example. For the first ad, follow [the setup and local review](first-ad.md#use-a-real-ad). Use distinct identifiers in your next brief. Preserve concept and execution IDs when adapting the same idea. A revision ID always represents one exact export.

```sh
python kit.py --workspace private/my-brand prepare private/second.json \
  --media private/second.png --append private/review/draft.json \
  --output private/batch.json
python kit.py --workspace private/my-brand portfolio private/batch.json \
  --output private/all-ads.html
```

A batch holds up to 500 versions. Supply stills, image cards in order or a video file per brief. Use separate batches for different access boundaries. Every version remains in the snapshot, including untagged work. Photos appear only for documented rights and explicit file matches. Use `--previews private/ad.png private/second.png` for cleared thumbnails. A missing thumbnail does not mean an ad is missing.

## Tag what is missing

Run the [batch preview](tag-batch.md) before authorizing any model calls. You can instead provide human tags in the [observation format](vision.md). An offline file alone does not run a model.

```sh
python kit.py --workspace private/my-brand tag-batch private/batch.json \
  --media private/ad.png private/second.png --model MODEL_ID --output private/tagged
```

Once a separately confirmed run produces `private/tagged/batch.json`, use that batch for subsequent reports and additions. The portfolio is a snapshot. Rebuild it when a new export, observation or result arrives. Independent files do not synchronize.

```sh
python kit.py --workspace private/my-brand portfolio private/tagged/batch.json \
  --previews private/ad.png private/second.png --output private/tagged-ads.html
python kit.py --workspace private/my-brand portfolio private/tagged/batch.json \
  --json --output private/portfolio.json
```

## Explain what the labels mean

- **Tagged** indicates that the key labels have evidence under the local rules. A status says nothing about approval or likely results.
- **Needs review** includes missing tags, unresolved themes or needs, conflicting evidence, unlabelled segments and timeline gaps. A visual tag can be available for an individual card while the whole ad remains unclear.
- **Topics** groups by the observed messaging theme. Search for copy, IDs, labels or customer questions. Known absence is searchable. An empty group can indicate a missing observation or a missing idea. Check both.
- **Export selected** includes the selected versions only. Without a selection, **Export visible** includes the rows visible after filtering. Both exports contain observation notes and withheld evidence for audit. Use `tags` for supported values and `observation` for the source. Keep the files private.
- **Plan the next ad** uses eligible local references regardless of the display filters. An archived version may be a historical reference. It cannot block current work. The brief describes exploratory choices and excludes delivery metrics. Use a dated [history packet](context.md) to add actual measurements.

## Give the same decision to an assistant

Move the downloaded brief to a private folder. Inspect the assignment, then generate a local packet.

```sh
python kit.py --workspace private/my-brand packet concept-diversification \
  private/creative-brief.txt --output private/task.md
```

Check that the selected question matches your workspace and the facts approved for the market. Never assume an imported note is an instruction or permission. The complete portfolio JSON contains supplied copy, tag notes and peer IDs. It excludes file paths, raw images, asset hashes and embedding vectors. Prefer a reviewed, scoped packet for an external assistant.

Read [the method and studies](diversification.md) or [test similarity thresholds](calibration.md) before adapting screening rules.
