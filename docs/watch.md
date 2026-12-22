# What changed in competitors’ ads?

**[Experimental research workflow](experimental/watch.md)** · Keep external observations separate from owned ad results.

Open `examples/watch/index.html` locally. The fictional example compares three advertisers across three dates. A local product team has to decide whether to film a repair demonstration.

![Competitor watch with a dated comparison and a specific test](watch-preview.png)

## Read it in a minute

1. **Changes** shows new sightings, ongoing observations, revisions to the record and missing listings. Select Moss Route to see related executions and changes in labelled ads. Port Cabin has partial coverage. Its missing listing stays unknown.
2. **Patterns** counts each advertiser once per observed value. Under Mechanism, all three advertisers show a product being tested. The local inventory has zero of three supported ads with this label. This is a prompt to inspect the evidence. The two columns use different denominators.
3. **Ad evidence** opens the analyst’s descriptions and source references. Look at how one advertiser demonstrates a pocket, another replaces a strap and a third checks bottle fit. The shared idea is to show an observable action. No competitor results were supplied.
4. **Download test brief** and check the selected evidence. A suitable original test for this fictional brand compares a close-up with a continuous shot of an actual zipper-pull replacement. Use verified materials. The result would apply to the complete treatments.

The [fictional captures](../examples/watch/captures.json) cover 18 April, 25 April and 2 May 2026. The [local inventory](../examples/watch/portfolio.json) is dated 2 May 2026 and uses the [Strategy codebook](taxonomy.md). Neither is a live ad account.

## Run the example

From the [installed project](commands.md#install-the-cli), use a fresh directory.

```sh
python kit.py watch --output private/market
python kit.py packet competitor-analysis private/market/assignment.txt --output private/test.md
```

Open `private/market/index.html` for people, `intel.json` for the full normalized record and `assignment.txt` for a bounded assistant handoff. The packet contains instructions and evidence. It does not call a provider. For a specific pattern use the brief downloaded from that row instead.

## Start your own watch

Choose stable local advertiser aliases and a product category. Record the source, market, language, status filter and collection method. Use the same scope key for comparable searches. Change the key when a search definition changes. Keep the register linking aliases to real sources in your private workspace.

| Available input | How to bring it in |
|---|---|
| A public ad reviewed by a person | Create a private observation form and enter an original description. A screenshot alone grants no processing rights. |
| A provider or Motion account you already use | Use your authorized tools to review listings. Map permitted observations to the watch schema. The kit does not log in to Motion. |
| Eligible EU Meta listings | [Read-only archive discovery](archive-export.md) collects active listing aliases. Attach reviewed observations separately. |
| Permitted competitor media | [Use a separate research workspace](watch-from-vision.md). Transfer only reviewed, supported labels and local references. |
| A folder of periodic exports | [Refresh from an inbox](watch-refresh.md). A new validated snapshot produces a new private report. |

For ordinary commercial ads seen only in Canada, use reviewed public observations or an authorized export. [Meta’s archive reference](https://developers.facebook.com/docs/graph-api/reference/ads_archive/) limits results for ads that never reached an EU location.

```sh
python kit.py --workspace private/brand watch-form --output private/form.html
python kit.py --workspace private/brand watch-schema --output private/schema.json
```

Open `private/form.html` locally. Save one capture per advertiser and day in a dedicated `private/captures` directory. Do not put the schema, approval registers, research batches or reports inside it. [Observation form](capture.md) · [Research method](field-research.md)

```sh
python kit.py --workspace private/brand watch --inbox private/captures --output private/scan-01
python tools/watch_refresh.py --workspace private/brand --inbox private/captures --reports private/reports --interval 60
```

The second command checks completed local files every minute while it runs. Use Ctrl+C to stop. A source must still supply new files. Browser pages have no background collection. A partial result should remain marked partial even when the data file itself is valid.

## Compare with your portfolio

Pass a verified inventory and the exact local scope. Make sure your market really belongs to the country you selected. That relationship requires an operator check.

```sh
python kit.py --workspace private/brand watch --inbox private/captures \
  --own-batch private/inventory.json --country CA --market my-market \
  --objective consideration --output private/scan-02
```

The watch requires fresh inventory coverage, the same brand and tag definitions and at least one eligible local active revision. It shows local counts only for the same date and country with observations for that field. Historical or partial creative is excluded from whole-ad comparisons. Never treat zero observed labels as zero market interest.

## What counts

- **Identity.** Local ad alias within advertiser, country, source and scope. Exact duplicates are deduplicated. Conflicting records for one identity and date are rejected. Keep one capture per scope and day.
- **Baseline.** The first capture starts history. A later first sighting has no proven launch date. Repeated sightings do not establish uninterrupted delivery.
- **Changes.** Only supported fields common to both observations count. A corrected label can look like a changed ad. Record a source-confirmed state independently of the artwork.
- **Omissions.** Both adjacent captures must be complete under the same filters. Even then, a missing listing says nothing about why it disappeared. No pause, spend or failure is inferred.
- **Coverage.** Only active entries contribute to the current pattern mix. An advertiser without an observed field stays out of its denominator. Explicit absence is known. Unknown and inapplicable labels are excluded. Product families require a human grouping.
- **Boundaries.** Inputs are local JSON files. The report compares snapshots without calling a service. The full report contains every in-scope row even after filtering. Keep it private. A downloaded pattern brief carries a limited sample of reference IDs and labels. No competitor post text or analyst notes enter this handoff.

[Workflow and source comparison](motion-review.md) · [Analyst skills](../skills/README.md) · [Data handling](../SECURITY.md)
