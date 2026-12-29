# Get your results from Meta

You never have to connect your ad account. If you want your ads on one page without exporting anything, open the kit in your coding assistant and say “Load my ads”. It runs [`load-ads`](many-ads.md), which asks how you want to connect. Every way is read-only on the kit’s side.

| Way | You need | Limits |
|---|---|---|
| **[Meta’s connector (MCP)](#use-metas-connector)** in your AI app | Claude, ChatGPT or Perplexity, the Facebook login that has the ad account, and an AI plan that allows custom connectors. No developer account and no token. | Not every ad account has it yet. It can also create and change ads, so allow only the read-only tools. Your AI app sees the data, and loading it counts towards your AI plan. |
| **[Your own Meta developer access](#use-your-own-meta-api-access)** | A Meta app and a token that can read your ad account | Making the token takes a few minutes. You add videos yourself. |
| **A CSV from Ads Manager** | Access to your ads | You export it yourself each time, for up to 250 ads. [See what to export](import-wizard.md#use-your-own-results). |

Each way gives you daily rows for each ad. To bring in the words and pictures of many ads as well, [put everything in one folder](many-ads.md). Each way can fill it. The facts about Meta come from [its help page for advertisers](https://www.facebook.com/business/help/1456422242197840) and its [developer guide](https://developers.facebook.com/documentation/ads-commerce/marketing-api/get-started/authorization), read on 22 and 23 December 2026.

## Use Meta’s connector

1. In your AI app, add a custom connector with the address `https://mcp.facebook.com/ads` and sign in with Facebook. [Meta’s help page](https://www.facebook.com/business/help/1456422242197840) covers Claude, Claude Code, ChatGPT and Perplexity. Codex and other apps need a Meta app of your own, so [use your own API access](#use-your-own-meta-api-access) there.
2. In Claude Code, use [these two commands](many-ads.md#let-metas-connector-make-the-folder). If your app lets you choose, turn off every tool that creates or changes ads.
3. To get the ads and their pictures too, use [the longer prompt](many-ads.md#let-metas-connector-make-the-folder). For results only, paste this with your own account name, dates and currency.

   > Read my Meta ads for ACCOUNT NAME from START to END. Don’t create, change or pause anything. Make a CSV with one row per ad per day and these columns: Ad ID, Day, Amount spent (USD), Impressions, Outbound clicks. If Meta gives no value, leave the cell empty. Don’t estimate and don’t add total rows. Then tell me the total spend, impressions and outbound clicks.

4. Check those totals against Ads Manager. If a cell is empty, look up that day there and type the number it shows. Type 0 only if it shows none. Meta can leave a number out, and that isn’t always a zero.
5. Open the file in [Import results](import-wizard.md). It stops at an empty cell and says which one.

To count leads too, name the exact result and the rule, such as “leads within 7 days of a click”, and ask for a column called Inquiries. In [a folder with many ads](many-ads.md#what-goes-in-the-folder) that column says it too, such as `Results (Website leads, 7-day click)`. Meta’s default rule can count more.

To get your ads too, let `load-ads` guide you. You start this connection in your AI app. The kit doesn’t include it, and its tests don’t cover it.

## Use your own Meta API access

Choose this way in `load-ads`, or run it with `--route api`. The kit reads your ads, their pictures and their daily results from one ad account. It makes only read requests.

### Get a token

You need to be an admin of the Meta business that has the ad account, or ask one.

1. If the business has no app yet, [create one](https://developers.facebook.com/apps/) and pick that business. The app only has to exist. You don’t build anything.
2. In [Meta Business settings](https://business.facebook.com/settings), open **Users → System users**. A system user is a login for tools. Add one, or pick one you have.
3. Choose **Assign assets**. Give it your app, and your ad account with only the permission to view performance.
4. Choose **Generate token**. Pick your app and `ads_read`. For how long, 60 days is the safer choice, and never saves you doing this again. Copy the token.

Meta has [the full steps](https://developers.facebook.com/docs/marketing-api/system-users/install-apps-and-generate-tokens). A token from your own login works too. For your own ad account, [standard access is enough](https://developers.facebook.com/documentation/ads-commerce/marketing-api/get-started/authorization). Meta has to approve your app before it can read other people’s ad accounts.

### Save it once

The kit makes a file for it, `~/.creative-signal/meta-token.txt`. Paste the token there, save and close. Your assistant can open the file for you with `--open-token-file`. **Never paste a token in a chat.**

Only your user account can read the file. It’s outside the kit and your ad folders, so it can’t end up in a commit with them. The kit sends the token only to Meta and never prints or copies it. The file isn’t encrypted, so don’t use this way on a shared login. If you use a secret manager, set `META_ACCESS_TOKEN` instead. That one is used first, and no file is made.

### How long a token lasts

It depends on the kind. You can see the date for yours in [Meta’s token debugger](https://developers.facebook.com/tools/debug/accesstoken).

| Token | How long |
|---|---|
| System user | You choose. It lasts 60 days or doesn’t expire. |
| Your own login, long-lived | [About 60 days](https://developers.facebook.com/docs/facebook-login/guides/access-tokens/get-long-lived/). With standard access to the Marketing API, it [doesn’t expire by date](https://developers.facebook.com/docs/facebook-login/guides/access-tokens/). |
| Your own login, short-lived | An hour or two |

Any token can stop earlier, for example when you change your password or remove the app. The kit then asks for a new one.

### What it reads

- The names, currency and timezone of the ad accounts the token can see
- Daily spend, impressions and outbound clicks for each ad that ran
- Which leads, purchases and conversions of your own the account has, and the daily number of [the one you choose](many-ads.md#leads-purchases-and-what-one-costs)
- Those ads’ words, status, campaign, ad set and pictures, and the day each one was made
- For videos, how often they were played at 3 seconds, and at 25%, 50%, 75% and 100%

It asks for the last 30 completed days in your account’s timezone. Use `--days` for up to 90. Meta leaves a number out when it’s zero. The kit writes 0 only if the ad’s other days already add up to Meta’s own total for that ad. For leads and purchases, the total of the whole account can prove it too. Otherwise the cell stays empty and you decide.

It also compares the ads it found with the total of the whole account. If Meta’s total is higher, for example because of deleted ads, it tells you how much is missing.

If Meta doesn’t give a picture, or the ad is a video, My ads says so and the other ads go on. The kit’s tests use simulated replies. It hasn’t been run on a real ad account yet, and Meta’s pages don’t say if `ads_read` alone is enough for every picture.

## Read one ad with your own access

`tools/meta_export.py` is an optional Python 3.11+ command. It reads daily delivery for **one ad** and checks its account metadata. It writes a new local CSV for [the analysis workflow](analytics.md). It has no write operations against Meta and uses only the Python standard library. The tests use simulated responses. Live access depends on your app, permissions and API version. For many ads, use [`load-ads`](#use-your-own-meta-api-access).

You need an app and [a token](#get-a-token) with `ads_read`. This command reads the token only from `META_ACCESS_TOKEN`.

### Before connecting

1. Use a token authorized to read the chosen ad's insights and its account's reporting currency and time zone. Supply it as `META_ACCESS_TOKEN` and the numeric ad ID as `META_AD_ID` through your secret manager or a private process environment. Keep both out of arguments, shell history, version control and shared outputs. The tool does not load `.env` files.
2. Choose an API version supported by your app. Put the version string, including the leading `v`, in `META_API_VERSION` for the shell example below. The command requires `--api-version` explicitly.
3. In your own records verify the account, objective, ad, creative revision and dates. Use the workspace and revision aliases from your reviewed batch. Pick a stable private alias for the account and a unique usage alias for the ad. Never encode provider IDs in aliases or file names. Map only a period when one known revision and its reported dimensions apply to all delivery. Split at changes. Exclude mixed days and unresolved dynamic combinations.
4. Choose one to 31 completed account calendar days, inclusive. Pass the account’s exact IANA timezone with <code>--timezone America/Vancouver</code>, for example. Default UTC accepts only verified fixed UTC aliases. If the zone differs, the export stops. The output includes a timezone column.

### Run from the project root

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

### Keep the right comparisons together

Add `--campaign-id spring --adset-id west --comparison-group new-customers` to the command above when those aliases describe this assignment. These are local names. Keep provider IDs and personal details out. A campaign can stand alone, an ad set requires its campaign, and a comparison group can stand alone. Omit these flags for a legacy export. Preserve the same grouping on every refresh of an existing use.

### Resolve a sparse report

By default an omitted field is unknown. The exporter identifies missing dates or missing click fields and stops before saving a CSV. Check the same ad, timezone, dates, reporting window and currency against independent reporting. If verification is unavailable, keep the gap. A lack of activity in a response alone cannot establish zero.

For example, suppose a separate account report confirms zero outbound clicks on February 3 and no delivery at all on February 5. For the example above, add these flags to that **one** approved invocation.

```sh
--confirmed-zero-clicks 2025-02-03 --confirmed-zero-day 2025-02-05 \
  --zero-reference panel-review --zero-through 2025-02-07
```

- `--confirmed-zero-clicks` supplies only a confirmed zero for an absent field. The provider’s spend and impressions must still be present and valid.
- `--confirmed-zero-day` requires independent confirmation of zero spend, impressions **and** outbound clicks for a missing calendar day.
- Repeat the appropriate flag for each date. The two sets must exactly match the omissions and cannot overlap. The `--zero-through` date must equal the requested cutoff. If the report changes, stop and verify the dates again.
- `--zero-reference` is a local alias for the evidence you retained. Keep the source record separately. The software checks scope and consistency. Only the operator can confirm the underlying evidence.
- Empty reports, partial pages, malformed or ambiguous arrays, null values, duplicates, an explicit value where a field was declared absent and mismatched metadata still stop the export. If every day is missing, reconcile the full period separately. Both downstream inquiry fields remain unknown.

For an approved reconciliation, the tool writes a private sibling file such as `delivery.zeros.json` with the dates, reason, aliases, source reference, reporting period, currency, timezone and SHA-256 of the completed CSV. The receipt appears first. Keep it with the CSV and protect both. The learning inbox reads the CSV only. An operator-confirmed zero participates in comparisons as a measured zero.

### What crosses the boundary

The first HTTPS GET requests the selected ad's Insights with daily increments, the inclusive date range, ad and account keys, currency, spend, impressions and outbound clicks. The second reads the returned account's ID, currency and time zone. Both use the fixed Graph API host and a bearer header. Local aliases, assets, copy and batch files stay local. See Meta's [ad Insights method](https://github.com/facebook/facebook-python-business-sdk/blob/main/facebook_business/adobjects/ad.py), [Insights fields](https://github.com/facebook/facebook-python-business-sdk/blob/main/facebook_business/adobjects/adsinsights.py) and [account fields](https://github.com/facebook/facebook-python-business-sdk/blob/main/facebook_business/adobjects/adaccount.py).

The CSV contains local aliases, daily delivery, account currency, `platform=meta` and `attribution=delivery-only`. Both inquiry fields stay blank. No provider IDs, tokens, raw payloads or pagination links are copied. Treat the CSV as sensitive business data. The `data_through` value is the last requested day covered by the verified export. It is a coverage cutoff, with no guarantee against later corrections.

### When an export stops

- An unresolved day, duplicate day, mismatched ad, account, currency or time zone blocks the entire export.
- A reported day needs a single explicit `outbound_click` action with a numeric count or the exact missing-field confirmation above. A reported zero is valid. All clicks and link clicks cannot substitute for outbound clicks.
- The command refuses redirects, continuation links, oversized responses and unsuccessful reads. It never follows pagination URLs or retries. Check permissions and version support. For a paged result, select a shorter verified range.
- Use a fresh CSV path in an existing private directory. Publication requires local hard-link support. An existing file remains untouched.

Run the mocked checks with `python3 -m unittest discover -s tests -p 'test_meta.py' -v`. No credentials or network are needed.
