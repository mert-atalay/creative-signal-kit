# Discover public Meta listings for a competitor watch

This optional command reads listing identifiers for one advertiser and one eligible EU country. It saves local aliases and collection status. Use the aliases to match listings you independently review in the public library. Creative interpretation is a separate step.

**Check scope first.** Meta’s [Ads Archive reference](https://developers.facebook.com/docs/graph-api/reference/ads_archive/) says ads that reached no EU country are returned only for social issues, elections or politics. A selectable country does not guarantee ordinary commercial listings. This adapter deliberately supports EU countries only and searches all ad categories with the active filter. A Canadian brand tracking exclusively Canadian ads should use [reviewed public observations](field-research.md) or an authorized provider export. Do not change the country just to obtain results.

**Access is separate.** Check the [Ad Library API](https://www.facebook.com/ads/library/api/) for current eligibility and confirm that the intended use is permitted. Authorization for an advertiser’s own performance reports does not establish archive access. The kit uses simulated responses in tests. Live access and result coverage are unverified.

## Preview locally

From the source checkout, choose a neutral advertiser alias, an eligible country and an API version your app supports. The example uses France and an illustrative version. A preview makes no requests, requires no environment variables and writes no files.

```sh
python tools/archive_export.py --competitor bag-maker --country FR \
  --api-version v27.0 --max-pages 5 --output private/captures/first.json
```

The preview shows the fixed field list and maximum number of requests. The actual advertiser comes from the operator’s environment at fetch time. Verify the Page behind the advertiser, including regional accounts, before proceeding. The alias does not resolve or validate an advertiser name.

## Fetch only when authorized

1. Create a private folder such as `private/captures`. Keep one project’s inputs together. Keep credentials and annotation files outside that folder.
2. In the command’s private process environment, supply `META_ARCHIVE_PAGE_ID` with a numeric public advertiser Page ID and `META_ARCHIVE_TOKEN` with an authorized access token. Use a secret manager. Keep both out of commands, screenshots and version control.
3. After confirming the Page, permission and request limit, repeat the preview with `--fetch` appended. The tool reads the archive only. No scheduled task is installed. Use a new output filename for each observation day.

The exporter requests only the [Library ID and Page ID](https://developers.facebook.com/docs/marketing-api/reference/archived-ad/). It verifies the Page, substitutes stable aliases and discards the raw fields. It never saves access tokens, paging URLs, names, audience attributes, ad text or media. Deterministic aliases can be matched by anyone who already knows a public ID. Keep the file private.

A run sends up to five requests by default, bounded to ten with `--max-pages`. Each requests up to 100 listings. The tool reads [pagination cursors](https://developers.facebook.com/docs/graph-api/results/) against the original host and filters. It never follows provider URLs. An invalid response, unexpected advertiser, access error or network failure aborts without an output. No retries or scraping fallbacks occur. A fresh run can see a changed archive.

## Understand the receipt

| Field | Meaning |
|---|---|
| `competitor`, `country`, `scope_key` | Your local alias and requested country, with a fingerprint covering the Page, country, active filter and API version. A scope change starts a separate series. |
| `observed_on` | UTC date of this check. The kit records one snapshot per scope and day. |
| `pages`, `checked` | Responses read and distinct Library IDs observed. Several listings can share a creative idea. |
| `ads` | Each `ad_alias` is stable across observations. Its `active` state comes from the eligibility filter. Actual spend, impressions and outcomes remain unknown. |
| `complete` | True only when a nonempty query reached its last page cleanly. This describes a bounded query. It cannot establish full advertiser coverage. |

The `reason` field explains the boundary. `end` means the query finished. `empty_sample` signals no observed IDs and is deliberately inconclusive. `page_limit` means more pages were available. `cursor_error` means the next page could not be requested reliably. `truncated` flags a duplicate listing or a run spanning UTC dates. Review every partial capture before interpreting a change. A query cannot show an ad that appeared and disappeared between observations.

## Add an observation and compare

Find the public Library ID on a listing you reviewed yourself. Run the following locally, then enter that ID at the hidden prompt. It prints only the corresponding `ad_alias` and never contacts Meta.

```sh
python tools/archive_export.py --alias
```

Check that the result occurs in the relevant file. Keep the original reference in approved private storage. Record your own description and only labels supported by the ad. The example below illustrates the separate `private/notes.json` file. Replace all placeholder values with those for your own workspace, taxonomy and observation. Omit tags when unsure.

```json
{
  "schema": "creative-signal/watch-notes-v1",
  "workspace_id": "my-brand",
  "taxonomy": "signals-v1",
  "entries": [
    {
      "competitor": "bag-maker",
      "country": "FR",
      "scope_key": "scope-aaaaaaaaaaaaaaaaaaaaaaaa",
      "observed_on": "2026-05-02",
      "annotation": {
        "ad_alias": "ad-bbbbbbbbbbbbbbbbbbbbbbbb",
        "evidence_ref": "market-note-a",
        "basis": "creative",
        "format": "static",
        "note": "A product detail fills the frame. The photograph shows the part but does not demonstrate replacement.",
        "tags": {"subject": "product", "framing": "macro"}
      }
    }
  ]
}
```

From an [existing private workspace](onboarding.md), use the snapshots as positional inputs or point to a folder containing only captures. Leave out `--notes` for a listing-only comparison.

```sh
python kit.py --workspace private/my-brand watch \
  --inbox private/captures --notes private/notes.json --output private/market-review
```

Open `private/market-review/index.html` and inspect the coverage for each date. A changed tag can reflect a reviewer correction. Confirm the source before describing a change in the ad. Read [the field guide](field-research.md) for a worked example of turning the observation into your own original test.
