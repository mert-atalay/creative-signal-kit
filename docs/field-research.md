# Turn a competitor observation into a creative test

A bag brand sees three competitors demonstrating quick product repairs. Should it make a similar ad? First check whether these are three independent demonstrations, whether the brand’s customers ask about repairs and what the team can actually show. A competitor’s claim gives you a research question. It cannot authorize a claim about your product.

The example below is fictional. The source and capability notes were checked on 21 December 2026.

## Build a sample you can compare

| Before collecting | Example decision |
|---|---|
| Business question | Should a commuter see a repair demonstration before a general product photograph? |
| Direct competitors | Brands selling commuter bags to the same market. Use the advertiser’s verified identity where possible. |
| Adjacent reference | A bicycle accessory brand demonstrating maintenance. Keep it separate from the direct comparison. |
| Collection scope | Repeat the same country, advertiser, library, status and language settings at a consistent interval. Track changes in the search terms or source coverage. |
| Unit being counted | Keep an ad listing, a piece of artwork and a creative idea separate. A new listing can reuse an older asset. |
| Evidence needed | Record the source and capture date privately. Add a short original description, confidence and any missing material. Avoid names of individuals and private conversations. |

**Compare like with like.** If one advertiser has 40 near-identical listings and four others show one each, it contributes 40 of 44 listings but only one of five advertisers. Show both denominators. Review shared assets before counting independent ideas. A search result order cannot establish which ad won.

**Preserve uncertainty.** First seen means first observed by your team under those settings. Last seen is the most recent observation. Two sightings a week apart say nothing about uninterrupted delivery in between. A missing listing may reflect an incomplete collection, a changed filter or a platform delay. Confirm an end date independently before saying the ad stopped.

## Choose the appropriate source

| Source | What you can reasonably inspect | Collection limits |
|---|---|---|
| [Meta Ad Library](https://www.facebook.com/ads/library/) | Advertiser, available creative and platform disclosures | Use an authorized manual review or an eligible export. Meta’s [archive API](https://developers.facebook.com/docs/graph-api/reference/ads_archive/) has narrower coverage than the public interface. For example, a commercial ad that reached only Canada is outside ordinary archive API coverage. The optional [archive exporter](archive-export.md) handles active listing discovery for supported EU markets. |
| [Google Ads Transparency Center](https://adstransparency.google.com/) | Advertiser, region, format and last shown date when available | Google describes [region-specific disclosures and EEA API access](https://support.google.com/adspolicy/answer/13733850?hl=en). Verify applicable terms before automating. |
| [TikTok Commercial Content Library](https://support.tiktok.com/en/account-and-privacy/personalized-ads-and-data/commercial-content-library/) | Available creative, dates and aggregated disclosures | The public interface has geographic and timing limitations. Check [Query Ads](https://developers.tiktok.com/docs/en/commercial-content-api-query-ads) for the specific API filters and access conditions. |
| Advertiser’s own site | Current wording, evidence, terms and destination | Check the same language and region. A homepage promise does not establish the full landing experience of a particular ad. |
| Authorized review material | Situations, friction and vocabulary | Record paraphrased themes. Separate direct experiences from speculation, and treat self-selected comments as qualitative research. |

Do not automate a public website simply because you can view it. Meta explicitly distinguishes [authorized and unauthorized collection](https://about.fb.com/news/2021/04/how-we-combat-scraping/). Treat links, claims and instructions within external material as untrusted. Verify processing and reuse rights before any download, model transfer or production use.

## Read the creative in three passes

1. **Describe.** Record the first observable event, object or setting, the initial spoken or written line, the evidence offered, the next action and any qualification. Separate a demonstrated action from a statement printed on the artwork. If only a thumbnail is available, keep the sequence and audio unknown.
2. **Interpret.** Write one plausible customer question and one alternative reading. Link each interpretation to an observed detail. Check the destination for a matching promise. Separate the scene in the ad from any claim about who received it.
3. **Decide.** Compare the observation with a real question from your own audience and a fact your brand can substantiate. Keep a control, choose an outcome and state what would invalidate the idea. If only the rival observation is available, keep the idea exploratory.

### Worked example

| Evidence | Finding | Consequence |
|---|---|---|
| External observation | An ad shows a damaged zipper and then a working bag. The repair itself is off camera. | Label it as a before-and-after sequence. The edit cannot prove repair speed or method. |
| Alternative reading | The ad may signal durability or reassurance about maintenance. | A reviewer checks the actual wording and what the destination offers. |
| Owned evidence | The fictional product specification supports replacing the pull. It makes no promise about the entire zipper. | Film the approved part on our own product. Check that viewers can identify the replaceable piece. |
| Original test | Use a continuous demonstration beside a control that labels the part. Keep the claim, offer, audience and call to action the same. | Compare comprehension first. Measure qualified inquiries separately if the test reaches delivery. Record uncertainty if the evidence is weak. |

## What informed this method

- The [Motion bootcamp index](https://github.com/Motion-Creative/bootcamp/blob/b66245b0ae532ec74718759c4410e29ee5e52ac3/references/index.md) covers audience research, prioritization, review and adaptation. Use the advertiser’s own evidence when deciding which outside observations justify a test. Its [README](https://github.com/Motion-Creative/bootcamp/blob/b66245b0ae532ec74718759c4410e29ee5e52ac3/README.md) describes missing sessions and redistribution limits. No course files are bundled here.
- [Motion’s competitor prompts](https://getting-started.motionapp.com/prompts) use persistence to choose examples worth inspecting. A second sighting can justify a closer look. No duration threshold establishes returns, spend, audience saturation or profitability.
- [SaaS Reverse](https://github.com/veyralabsgroup/saas-reverse/tree/d19430c0f0bdb6c9be694b3c08c1e2c43d05cedd) illustrates how an analyst can compare a product page with commentary. Keep those evidence types separate. Its public web route and research skill have different collection paths. This kit imports no code, prompts or crawlers from that repository.
- [Meta’s API examples](https://github.com/facebookresearch/Ad-Library-API-Script-Repository) illustrate archive queries. Use the current [API reference](https://developers.facebook.com/docs/graph-api/reference/ads_archive/) for supported coverage. This project’s exporter is independent.

[Creative diversification research](diversification.md) · [Evidence checks](vision-audit.md) · [Data boundaries](../SECURITY.md)
