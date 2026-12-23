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

Put every ad that ran in one batch file. You need each ad’s picture, its exact words and your own [workspace](onboarding.md), separate from the fictional example. A coding assistant can do this part for you. Ask it:

> Add my ads to one batch, as docs/portfolio.md explains. The pictures are in private/ads and their words are in private/words.csv. I have permission to use every picture.

**1. Write a brief for each ad.** Copy `private/my-brand/brief.json` once per ad and change these lines.

| In the file | What to write |
|---|---|
| `revision_id` | A name for this exact version, such as `spring-01`. Use the same name in your results. |
| `concept_id`, `execution_id` | A name for the idea, and for this take on it. Keep both when two versions share an idea. |
| `headline`, `primary`, `cta` | The ad’s exact words. The review flags a button that isn’t on your list in `brand.json`. |
| `need` | The customer question this ad was meant to answer. |
| `rights` | `documented` if you have permission to use the picture. Otherwise leave `unknown`. |

**2. Add them one at a time.** The first command starts the batch. Each one after that adds an ad and writes a new file.

```sh
python kit.py --workspace private/my-brand prepare private/ad-1.json \
  --media private/ad-1.png --output private/batch-1.json
python kit.py --workspace private/my-brand prepare private/ad-2.json \
  --media private/ad-2.png --append private/batch-1.json --output private/batch-2.json
```

**3. Look at them all together.** Use the last batch file here, for labels and for results.

```sh
python kit.py --workspace private/my-brand portfolio private/batch-2.json \
  --output private/all-ads.html
```

Next, [label them](#tag-what-is-missing) and [bring in their results](import-wizard.md).

A batch holds up to 500 versions. Supply stills, image cards in order or a video file per brief. Use separate batches for different access boundaries. Every version remains in the snapshot, including untagged work. Photos appear only for documented rights and explicit file matches. Use `--previews private/ad.png private/second.png` for cleared thumbnails. A missing thumbnail does not mean an ad is missing.

## Tag what is missing

**Without an API key**, [let an assistant label your ads](vision.md#let-an-assistant-label-many-ads). It looks at the pictures itself and saves its labels with `save-labels`. You can also provide human tags in the [observation format](vision.md).

**With a Gemini API key**, run the [batch preview](tag-batch.md) before authorizing any model calls. An offline file alone does not run a model.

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
