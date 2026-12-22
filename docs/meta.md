# Export daily delivery for one Meta ad

`tools/meta_export.py` is an optional Python 3.11+ command. It reads daily delivery for **one ad** and checks its account metadata. It writes a new local CSV for [the analysis workflow](analytics.md). It has no write operations against Meta and uses only the Python standard library. The tests use simulated responses. Live access depends on your app, permissions and API version.

## Before connecting

1. Use a token authorized to read the chosen ad's insights and its account's reporting currency and time zone. Supply it as `META_ACCESS_TOKEN` and the numeric ad ID as `META_AD_ID` through your secret manager or a private process environment. Keep both out of arguments, shell history, version control and shared outputs. The tool does not load `.env` files.
2. Choose an API version supported by your app. Put the version string, including the leading `v`, in `META_API_VERSION` for the shell example below. The command requires `--api-version` explicitly.
3. In your own records verify the account, objective, ad, creative revision and dates. Use the workspace and revision aliases from your reviewed batch. Pick a stable private alias for the account and a unique usage alias for the ad. Never encode provider IDs in aliases or file names. Map only a period when one known revision and its reported dimensions apply to all delivery. Split at changes. Exclude mixed days and unresolved dynamic combinations.
4. Choose one to 31 completed account calendar days, inclusive. Pass the account’s exact IANA timezone with <code>--timezone America/Vancouver</code>, for example. Default UTC accepts only verified fixed UTC aliases. If the zone differs, the export stops. The output includes a timezone column.

## Run from the project root

Replace the fictional aliases and dates with the verified mapping. The confirmation flag records your intent for this invocation. The tool cannot infer the creative, placement, location or objective from the requested report.

```sh
mkdir -p private
python3 tools/meta_export.py \
  --api-version "${META_API_VERSION:?Select a supported Graph API version}" \
  --since 2025-02-01 --until 2025-02-07 \
  --workspace local --account-ref shop --usage bag-one \
  --revision draft-a --objective consideration --confirm-mapping \
  --output private/delivery.csv
```

After a successful export, clear the credentials from your session or exit the temporary environment. With a matching private batch and brand configuration, run the local analysis.

```sh
python3 kit.py --brand private/brand.json analyze private/batch.json private/delivery.csv --split revision_id
```

## What crosses the boundary

The first HTTPS GET requests the selected ad's Insights with daily increments, the inclusive date range, ad and account keys, currency, spend, impressions and outbound clicks. The second reads the returned account's ID, currency and time zone. Both use the fixed Graph API host and a bearer header. Local aliases, assets, copy and batch files stay local. See Meta's [ad Insights method](https://github.com/facebook/facebook-python-business-sdk/blob/main/facebook_business/adobjects/ad.py), [Insights fields](https://github.com/facebook/facebook-python-business-sdk/blob/main/facebook_business/adobjects/adsinsights.py) and [account fields](https://github.com/facebook/facebook-python-business-sdk/blob/main/facebook_business/adobjects/adaccount.py).

The CSV contains local aliases, daily delivery, account currency, `platform=meta` and `attribution=delivery-only`. Both inquiry fields stay blank. No provider IDs, tokens, raw payloads or pagination links are copied. Treat the CSV as sensitive business data. The `data_through` value is the last requested day with a returned daily row. It is a coverage cutoff, with no guarantee against later corrections.

## When an export stops

- A missing day, duplicate day, mismatched ad, account, currency or time zone blocks the entire export. Check delivery history and the selected scope. No zero rows are fabricated.
- A day needs a single explicit `outbound_click` action with a numeric count. A reported zero is valid. An omitted or ambiguous value is unknown. The current analyzer requires a click count, so the exporter stops instead of substituting all clicks or zero.
- The command refuses redirects, continuation links, oversized responses and unsuccessful reads. It never follows pagination URLs or retries. Check permissions and version support. For a paged result, select a shorter verified range.
- Use a fresh CSV path in an existing private directory. Publication requires local hard-link support. An existing file remains untouched.

Run the mocked checks with `python3 -m unittest discover -s tests -p 'test_meta.py' -v`. No credentials or network are needed.
