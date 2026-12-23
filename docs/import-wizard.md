# Turn a daily export into a performance board

Open the [offline import wizard](../examples/import.html) in your browser after extracting the project. Everything runs locally. The wizard reads your CSV, checks the numbers and downloads a new `delivery.csv`. It never writes to your workspace, contacts an ad platform or saves your column choices.

## Try two ads

1. Click **Try sample**, then **Choose columns**. The eight source columns map automatically. The fictional reporting details are already filled in.
2. Choose **Map versions**. Each source ID has one nickname and one version. Check the two matches and select **Review totals**.
3. Check for **14 daily rows**, **USD 599.94** in spend, **49,995 impressions**, **887 outbound clicks**, **110 inquiries** and **62 qualified inquiries**. These are the `field` and `detail` ads in the [fictional export](../examples/board/delivery.csv) from 20–26 April 2026, reported through 2 May.
4. Confirm the reconciliation and download the file. Put it in a private folder separate from real work. From the [installed project](commands.md#install-the-cli), use a fresh output path.

```sh
python kit.py board examples/board/batch.json private/delivery.csv --output private/sample.html
```

Open `private/sample.html` and compare the two versions. The source batch contains other ads too. Only the two supplied versions have delivery rows in this sample.

## Use your own results

**1. File.** In Ads Manager or your reporting tool, export at ad level with a daily breakdown. Include an exact ad ID, day, spend, impressions and outbound clicks. Remove totals, subtotal rows and breakdowns such as age or placement. If one ad delivered multiple versions or placements, reconcile each distinct use upstream. Never allocate a mixed day by guessing. Keep the ID as text so spreadsheets do not round it.

Use **Download blank CSV** for a starting template or **Download sample CSV** to inspect the fictional source. Save spreadsheets as comma-separated UTF-8 CSV. Strip contact data, customer rows, account numbers and credentials. You can select a local `draft.json` or `verified-batch.json` to check workspace, objective and revision IDs while mapping.

**2. Columns.** Review the suggested matches or select your own headers. The required click measure is **outbound clicks**. Leave inquiries and qualified inquiries blank unless you have reconciled, deduplicated outcomes assigned to the correct click day. Zero means you measured zero. Any missing outcome leaves that total unknown.

Use one workspace, platform, account alias, currency, objective, reporting timezone, attribution policy and cutoff per file. Use the objective from your brief. The cutoff is the last date your report covers. Choose a stable identifier for your actual attribution rules, such as `click7-v1` for a seven-day click policy. Change the ID when the policy changes.

**3. Versions.** For each source ad, enter a nickname and the exact `revision_id` from your batch. The nickname is the delivery alias in the file. It says where that version ran. Keep a private crosswalk and reuse each alias on later exports. A different ad running the same creative needs its own alias. For example, two ads might use `west-run-a` and `west-run-b` while both refer to `detail`. Source IDs stay in the tab. Only validated local fields go into the CSV.

If a version is unresolved, tick **Version unknown**. Its spend stays visible for reconciliation and the CSV keeps the row with a blank revision. Resolve it before using automated history. The learning inbox requires a verified assignment on every row.

**Compare within a campaign.** Map the campaign and ad set columns if present. Under each ad version, open **Campaign and comparison group**. Supply short local aliases, such as `spring`, `west` and `prospecting`. Original provider IDs stay in the browser. Different source groups need different aliases. An ad set always needs its campaign. Leave the fields blank for unassigned delivery. A pre-normalized CSV can already contain aliases. Check the generated file before saving.

Keep a stable assignment over time. When an ad is reused for a different audience, give the new assignment its own usage alias. Never import the same delivery twice under different names. For an [existing history](history-upgrades.md#moving-from-100-to-101), preserve the old assignment.

**4. Review.** Check dates, account, totals and spend by alias against your source. Save `delivery.csv` **outside** the learning inbox.

- With drafts, [preview the match](first-ad.md#use-a-real-ad) against the exact artwork and actual delivery status. Confirm only when the matches and exclusions are correct.
- With verified versions, [build your board](board.md#use-your-own-data). For recurring imports, send only reviewed CSVs and their matching inventory to the [performance inbox](performance-import.md). A team can automate the same conversion upstream using the [CSV contract](analytics.md#prepare-a-delivery-file).

## If a file is rejected

| Check | Correction |
|---|---|
| Date range instead of daily rows | Use YYYY-MM-DD. When present, reporting start and end must equal the same delivery day. |
| Amounts or counts | Use plain decimal spend without symbols or grouping separators, and whole counts. Keep known zeroes. If a cell for spend, impressions or outbound clicks is empty, look up that day in your ad account. Type 0 only if it shows none. |
| Duplicate ad and day | Remove duplicates or reconcile split rows before loading. The wizard rejects even exact repeats. |
| Mixed reporting details | Split by scope. The wizard can check only recognized columns. Verify any custom fields against your original report. |
| Unknown or incompatible ID | Check the workspace and objective. Split new drafts from existing assignments. Use lowercase local IDs beginning with a letter, then letters, digits, underscores or hyphens, up to 71 characters. |
| Large spreadsheet | Use at most 250 distinct source ads, 100,000 daily rows, 128 columns and two million cells. Each field is limited to 32,768 characters. Both input files and the output CSV must each fit in 32 MiB. For larger workflows prepare [warehouse exports](connectors.md#use-a-warehouse-export). |

The CLI checks the full contract again, including the local timezone database and exact creative bindings. A successful file conversion alone cannot verify the quality of the attribution or establish permission to use a creative.
