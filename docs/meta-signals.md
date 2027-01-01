# What Meta says about your ads

Meta has signals of its own about how varied your ads are and which ones got tired. The kit can ask for them and show them next to what it sees itself. They are extra. No status, group, brief or cost in the kit uses them.

## Ask for them

You need your own Meta API access with the `ads_read` permission, the same as for [`load-ads --route api`](meta.md). Meta doesn’t say if a field needs more than that. The kit only reads.

```sh
python kit.py --workspace private/my-brand meta-signals
python kit.py --workspace private/my-brand load-ads --route api --meta-signals
python kit.py --workspace private/my-brand ask-ads meta
python kit.py --workspace private/my-brand ask-ads meta --ad ad-007
```

- `meta-signals` asks about ads that are already loaded. It loads no ads and no results. It looks at the last 30 days, or at `--days N`. Ads from your AI app or from files work too, if your token can see their ad account.
- `load-ads --meta-signals` asks in the same run that reads your ads. If every signal fails, your ads load as always.
- `ask-ads meta` only reads what is saved. The answers `ad` and `alike` show it too, once it’s there.

Without one of these, the kit never asks. In My ads, open **What Meta says**. The page of an ad shows what Meta said about that ad.

## What is known about each field

Checked on 31 December 2026, in Meta’s public [Python SDK](https://github.com/facebook/facebook-python-business-sdk) 27.0.2 and its reference pages for API version 27.0.

| Field | In the results report (`adsinsights`) | On the ad set (`adset`) |
|---|---|---|
| `creative_diversity_label` | text | list of texts |
| `creative_diversity_score` | text | list of texts |
| `creative_diversity_data` | list | not there |
| `creative_fatigue_summary` | list | not there |
| `creative_fatigued_ads` | list | not there |

Meta gives the names and the types. In the pages we could read, it doesn’t say:

- which words a label can be, or what a good score is
- what is inside the three lists
- if a field is filled for an ad, an ad set or the whole account
- which accounts have it.

So the kit asks at each level and shows Meta’s word as it is. It doesn’t turn a word into “good” or “bad”. A name in the SDK is no promise that your account gets an answer. Meta’s separate message about tired ads, the `creative_fatigue` webhook, has the levels low, medium and high. Nobody says that they also hold for these fields, so the kit doesn’t use them here.

## What an answer can be

| On the page | Meaning |
|---|---|
| Given by Meta | The value as Meta gave it, with its field, level, days and reading date |
| Zero | Meta gave the number 0 |
| No data | Nobody asked yet, or Meta gave nothing back |
| Not available | Meta refused this field at this level |
| Not permitted | Your access may not read it |
| Not read | Meta was busy, or its limit for questions was reached |
| Not usable | The answer was too long, or in a form the kit doesn’t know |
| Old | Your results are newer, or the signals were read more than 7 days ago |

One refused field doesn’t hide the others. At a limit the kit stops and doesn’t try again by itself. Signals of another ad account aren’t shown. The page works out “Old” when it’s made, so `python kit.py --workspace private/my-brand pages` brings it up to date.

The readings are in `ads/meta-signals.json` in your workspace, apart from your ads and results. The same answer twice is kept once. Older ones stay, and the newest counts. Links and anything that looks like a token are left out.

## Read both views together

Meta rates what it delivered, with a method it doesn’t publish. The kit compares the pictures, words and promises of the ads you loaded. So they can differ and both be right.

| | The kit finds pictures that are alike | The kit finds none |
|---|---|---|
| **Meta’s word means little variety** | Both point the same way. Try another promise in another look. | Meta can see things as alike that the kit keeps apart. Lay the ads side by side. |
| **Meta’s word means enough variety** | Meta can count something the kit doesn’t see. Decide if the shared picture is on purpose. | Both point the same way. The ads differ. That doesn’t say they work. |

You decide which row fits, because Meta doesn’t publish its words.

For a tired ad there are two separate facts: Meta lists it, and its cost went up. Meta’s warning alone isn’t the reason a cost went up. A cost that went up alone is no fatigue. Budget, audience, season and the page behind the ad can do that too.

## What it doesn’t say

- **An ad set’s rating isn’t about one of its ads.** The ad’s page links to its ad set and doesn’t take over the value.
- **A draft has none.** `check-ad` and `compare-ads` look at ads that Meta hasn’t delivered yet.
- **It doesn’t say if an ad works.** Your results do.
- **The kit’s tests use made-up answers.** They show what the kit does with an answer. They can’t show what your account gets.
