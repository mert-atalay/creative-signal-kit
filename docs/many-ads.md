# Bring in many ads at once

See all your ads on one page called **My ads**, with their pictures, words and results. It groups them by what they say and how they look, and helps you choose what to make next. You don’t write code or type commands.

Say these four things to your assistant, in this order:

1. “Load my ads”
2. “Label my ads”
3. “Suggest my next briefs”
4. “Check my new ad”, before you publish one

[Open a finished example](https://mert-atalay.github.io/creative-signal-kit/my-ads.html) with 12 ads of a made-up pottery studio.

## Load your Meta ads

Open the kit in Claude Code, Codex or another coding assistant that can run commands, and say:

> Load my ads

It asks how you want to connect.

| | You need | Limits |
|---|---|---|
| **Connect through your AI app (MCP)** | Claude, ChatGPT or Perplexity, if it can save files on your computer, and a plan that allows custom connectors. Claude Code can do both. You sign in to Meta there. No token. | It’s a quick look: the 20 ads that spent the most, for 7 days. Not every ad account has it yet, and you add videos yourself. Your AI app sees the ads and results. |
| **Use your own Meta API access** | Any assistant that can run the kit, also Codex. [A Meta access token](meta.md#get-a-token) that can read your ads. An admin of your Meta business can make one. You save it once in a file on your computer. | It loads every ad that ran, for 30 days. Making the token takes some steps in Meta’s settings. You add videos yourself. |

**Using Codex?** Choose your own Meta API access. Meta [names Claude, ChatGPT and Perplexity](https://www.facebook.com/business/help/1456422242197840) for its connector. Any other app needs a Meta app of your own to connect.

The connector was tried on one real ad account, in Claude Code. Pictures, daily results and labels all came in. Your own Meta API access was only tested with simulated replies so far.

You connect once. Then the assistant shows how many ads it found, and their spend, impressions and clicks. Compare those with Ads Manager. When you say they’re right, it saves them and opens My ads. You don’t have to set up your brand first.

### Leads, purchases and what one costs

The assistant shows which results your account has, such as website leads or purchases, with their totals. It asks once which one counts. My ads and the board then show how many each ad got, and what one cost.

- **One result, one rule.** The kit counts one type, within 7 days after a click. The page names both. It never adds two types together, because one lead can be in several of them.
- **Ads Manager can show more.** It can also count people who only saw the ad. Choose the 7-day click column there to compare.
- **No number isn’t zero.** Meta leaves zeros out. The kit writes 0 only if Meta’s own totals prove it. If they can’t, it shows you the totals and asks if Ads Manager says the same. Until then that ad has no cost per result.
- **The last days can still rise.** Someone can click today and become a lead next week.

Say “count purchases instead” to change it. The kit then loads the earlier days again, up to 90 days back, and drops the old numbers. Days it can’t reach stay without a number.

### When a week is all you have

Seven days are too short to pick a winner, so My ads and the board say that. They name no winner. Load again later, and the days add up.

### Load again

Say “Load my ads” again for newer results. It goes back to the last day you have, up to 90 days through the API. To change how you connect, just say so. Each ad account gets its own page. If neither way fits, [make the folder yourself](#make-the-folder-yourself).

**Want labels?** Say “Label my ads”. Your assistant first suggests customer questions, audiences and themes from your ads, and saves the ones you agree with. It also asks once [how you want to label](#two-ways-to-label). [See what you get](#whats-on-the-page).

<details>
<summary>The commands behind it</summary>

```sh
python kit.py --workspace private/my-brand load-ads
python kit.py --workspace private/my-brand load-ads --route api
python kit.py --workspace private/my-brand load-ads --confirm CODE
python kit.py --workspace private/my-brand save-topics private/topics.json
python kit.py --workspace private/my-brand save-labels --with assistant
python kit.py --workspace private/my-brand save-labels --labels private/labels.json --assistant claude
python kit.py --workspace private/my-brand next-briefs
python kit.py --workspace private/my-brand next-briefs --briefs private/briefs.json --assistant claude
python kit.py --workspace private/my-brand next-briefs --choose brief-001 --drop brief-002
python kit.py --workspace private/my-brand check-ad private/new.png --headline "…" --text "…"
```

The answer always says what to do next. The ads are first put in a folder beside the workspace, such as `private/my-brand-ads`, in [the format below](#what-goes-in-the-folder). Your choice of connection and account is in `source.json` there.

| Option | Use it when |
|---|---|
| `--route mcp`, `api` or `files` | You chose or changed how to connect |
| `--account "NAME"` | You have several ad accounts |
| `--days 60` | You want another number of days than 30, or 7 through the connector. Up to 90 |
| `--result "NAME"` | You chose which result counts. `list` shows them again, and `none` counts none |
| `--use-folder` | You changed a file in the ads folder yourself, such as adding a row for an earlier version |
| `--open-token-file` | The person is ready to paste a token |

</details>

## What’s on the page

Open **My ads** from your workspace’s start page. The menu on the left has these parts. On a phone, press **Menu**.

| Part | Pages | What they answer |
|---|---|---|
| **Your ads** | Top ads, What moved, All ads, Campaigns, Week by week | Which ads got the spend, and what came of it? You can sort, filter and search. |
| **What they say** | Themes, Customer questions, Audiences, Reasons to care, Offers, Proof | What are your ads about, and who are they for? |
| **How they look** | Hooks, Headlines, Picture types, Visual formats, Image or video, Season | What makes someone stop, and how is the ad made? |
| **More** | What people know, Story, Who speaks, On the screen, Landing pages | How much does the ad expect people to know, who tells it, and where does it lead? |
| **What’s next** | Variety check, Check a new ad, Briefs | Where are your ads too alike, is a new one really different, and what could you make next? |
| **Set up** | Labels, Needs something, Compare two ads | What still needs your answer? |

Each group shows how many ads it has, its share of your spend, its results and what one cost. Choose a group to see its ads, and an ad to see why it has a label. At the end of a page, **Not tried yet** lists what none of your ads does, with a sentence for each. You don’t have to try them all.

**A lower cost in a group is a hint, not proof.** Its ads ran in different places and at different times. A group with one ad says so.

**Landing pages** are the web addresses your ads lead to. The kit doesn’t save what comes after a `?` or `#`, because that part can follow a person. Ads you loaded with an earlier version show only the site until you load them again.

### What works well

Each group gets one of four answers. They compare what a result cost with the average of all your ads.

| Answer | When |
|---|---|
| **Works well** | A result cost at least 20% less |
| **About average** | A result cost within 20% of it |
| **Costs more** | A result cost at least 20% more, or none came |
| **Too early to say** | The group spent too little, a number is missing, or you have a week or less |

“Too little” is less than what five results cost you on average. You can choose the amount yourself. Tell your assistant “A group needs to spend 250 before you judge it”, or run:

```sh
python kit.py --workspace private/my-brand minimum-spend 250
python kit.py --workspace private/my-brand minimum-spend auto
```

The second one goes back to the rule. If you set an amount, it also counts for a short load. There are no answers until you’ve picked [which result counts](#leads-purchases-and-what-one-costs).

### What moved

With 14 days or more, it compares the last 7 days with the 7 before. It lists ads whose spend grew or dropped by 20% or more, ads that are new, and ads that stopped. It also lists ads with a good cost that got little spend, and ads with a high cost that got a lot. More spend doesn’t mean a better ad. Meta often decides where the money goes.

### Two ways to label

Before the first labels, the kit asks who makes them. You can change it at any time.

| | You need | Good for | Limits |
|---|---|---|---|
| **Easy: your AI assistant** | The assistant you already use, such as Claude Code or Codex. No extra key. | Getting started, and up to a few dozen ads | It works while you’re in the chat. If you change the assistant or its model, labels can turn out differently. |
| **Advanced: your own vision agent** | [A Gemini API key](tag-batch.md#ads-you-loaded), or [an agent you host yourself](vision.md#bring-your-own-vision-agent), such as in Google Cloud | Many ads, with the same model and instructions each time | The provider may charge you. The Gemini way was only tested with simulated replies. To an agent you host, you pass one file, `ads/to-label.json`, with the pictures it names, and bring one back. |

Both get the same lists and the same checks, and neither sees your results. Nobody has measured which one is right more often. To switch, tell your assistant, or run `save-labels --with assistant`, `gemini` or `hosted`. Ads that have labels keep them. Add `--replace` to label them all again with one labeller.

### Labels you check

There are 42 hooks, 34 visual formats and many more labels to choose from, each with a plain sentence. [See them all](../examples/labels.html). A workspace that `load-ads` made gets this list. An older one keeps its own list, and leaves out the pages its list can’t fill.

Your assistant says how sure it is. Below 80%, the label waits on the **Labels** page with the ads’ pictures, and no group uses it. If it’s right, say so, and it counts for every ad in that box. If nothing in an ad points to an answer, the label stays empty.

**Look-alike ads should have the same labels.** An AI can call one picture a photo and its twin a drawing. The **Labels** page shows where nearly the same ads got different labels. You choose once, and it counts for all of them. If the ads differ for a reason, say so, and the kit doesn’t ask again. It compares labels about words only if the words are nearly the same too.

### Variety check

It checks two things apart.

- **Do your ads look different?** It compares the first picture of each ad and shows the ones that are nearly the same.
- **Do they say something different?** A message is the question an ad answers and who it speaks to. Ten ads can have ten pictures and still say two things.

A table shows your customer questions next to your audiences, with the share of spend, and how much the ads expect people to know already. An empty box means no ad does that yet. This isn’t a score from Meta, and your labels never go to Meta. [What Meta says about it](andromeda.md)

### Check a new ad

Do this before you publish. Say “Check my new ad”, and give your assistant the picture, the headline and the post text. The kit compares it with every ad you loaded, and shows the closest ones with what they cost.

| Answer | What it means |
|---|---|
| **Almost the same ad** | One ad you have has nearly the same picture and says the same. |
| **The same idea again** | It says the same, and looks alike or is made the same way. |
| **New look, same message** | You say the same thing in another way. |
| **New message, same look** | You use a look you have for something else. |
| **New mix** | You have the look and the message, but in two different ads. |
| **New idea** | No ad of yours looks like it or says this. |
| **Not clear yet** | The new ad doesn’t show which question it answers, or fewer than half of your loaded ads do. |

A message is the question an ad answers, who it speaks to and the reason to care. So your loaded ads need labels first, and the new ad gets them the same way. The question matters most. Many ads never say who they’re for. Then the kit compares the rest, and tells you. If it’s one of the first two and you want a new idea, the page lists customer questions and audiences that no ad of yours covers yet.

**It’s about your own ads, not a score from Meta.** Meta [advises ads that really differ](https://www.facebook.com/business/news/demystifying-creative-diversification), but it doesn’t publish how it decides that two ads are alike. So nobody can promise that Meta will see yours as different. And different doesn’t mean better. A test shows that.

What it can’t see:

- **Videos.** It only knows if it’s the same file. The labels have to show the rest.
- **Another shape.** It finds most square and tall versions of one picture. Ads made from the same template can look like another size too, so it says “may” and you look.
- **Ads you didn’t load.** It only knows the ones in My ads.

<details>
<summary>The commands behind it</summary>

```sh
python kit.py --workspace private/my-brand check-ad private/new.png --headline "…" --text "…" --permission yes
python kit.py --workspace private/my-brand check-ad new-001 --labels private/new-labels.json --assistant claude
python kit.py --workspace private/my-brand check-ad new-001 private/new-2.png
python kit.py --workspace private/my-brand check-ad
python kit.py --workspace private/my-brand check-ad --remove new-001
```

The first one compares the picture and the words, and lists what to label. The second one saves the labels and gives the answer. The third one checks a changed picture. Without a picture, it lists your new ads. Several pictures are the cards of one carousel. Write `none` if there’s no headline or post text. `--permission yes` means that you may use the picture, so the assistant may look at it and the page may show it.

</details>

### Briefs

Say “Suggest my next briefs”. Your assistant reads your groups, what works well, what moved and what nobody tried. Then it writes three to five ideas. Each one names its question, audience, hook and format, what people see, the ads it’s based on, and the facts to check first. The kit refuses an idea that says and shows the same as an ad you ran.

Then you choose. Give a chosen brief to whoever makes your ads. Your assistant can also write the headline and post text from it. Making the picture with AI is [in development](create-ad.md) and never starts on its own.

## Try it with made-up ads

You need the [kit on your computer](commands.md#install-the-cli) and Python 3.11 or newer. The example includes a video, so it also needs `ffprobe`, which comes with ffmpeg.

```sh
mkdir -p private
cp -R examples/many-ads/my-ads private/my-ads
python kit.py onboard private/pottery --answers examples/many-ads/studio.json
python kit.py --workspace private/pottery add-ads private/my-ads
```

The last command saves nothing yet. It counts 12 ads, 10 of them ready, and shows a code. Run it again with that code to save them.

```sh
python kit.py --workspace private/pottery add-ads private/my-ads --confirm CODE
```

Then open `private/pottery/index.html` and choose **Open My ads**. The example also has topics, labels and briefs, so you can fill the groups without an assistant.

```sh
python kit.py --workspace private/pottery save-topics examples/many-ads/topics.json
python kit.py --workspace private/pottery save-labels --with assistant
python kit.py --workspace private/pottery save-labels --labels examples/many-ads/labels.json --assistant example
python kit.py --workspace private/pottery next-briefs --briefs examples/many-ads/briefs.json --assistant example
```

Now check two new ads for the studio. The first command for each compares the picture. The second one adds its labels and gives the answer.

```sh
python kit.py --workspace private/pottery check-ad examples/many-ads/new-ads/vase-new.png --headline "Tall vases need grog." --text none --permission yes
python kit.py --workspace private/pottery check-ad new-001 --labels examples/many-ads/new-labels.json --assistant example
python kit.py --workspace private/pottery check-ad examples/many-ads/new-ads/gift.png --headline "Give them an afternoon with clay." --text none --permission yes
python kit.py --workspace private/pottery check-ad new-002 --labels examples/many-ads/new-labels.json --assistant example
```

The vase is almost the same ad as one that ran. The present is a new idea.

## With your own folder

1. [Set up your brand](onboarding.md) if you haven’t yet. With `load-ads` you can skip this.
2. Make the folder, [by hand](#make-the-folder-yourself) or [with Meta’s connector](#let-metas-connector-make-the-folder).
3. Run `add-ads`, or ask your coding assistant: “Add the ads in private/my-ads to my workspace.”
4. Compare the dates, spend, impressions and clicks it shows with Ads Manager. If they’re right, confirm.
5. Open **My ads**. If something is missing, fill it in in `to-fix.csv`, which the kit puts in your folder. Then run `add-ads` again.
6. Ask your assistant to label the ads. It uses [`save-labels`](vision.md#let-an-assistant-label-many-ads).
7. Look through [the groups](#whats-on-the-page), and say “Suggest my next briefs”. To compare two ads closely, open the [board](board.md) from the menu.

If it stops halfway, run the same command again. It carries on, and never adds an ad twice.

## What goes in the folder

```
my-ads/
  ads.csv        one row per ad, with its exact words
  results.csv    one row per ad per day
  media/         the pictures and videos
```

You can start without `results.csv` and add it later. The kit leaves out every column it doesn’t know, including targeting.

**`ads.csv`**

| Column | What to write |
|---|---|
| `Ad ID` | The number from Ads Manager. Keep it as text, so a spreadsheet doesn’t round it. |
| `Headline`, `Post text` | The exact words |
| `Button` | What the button says, or `none` |
| `Link` | The web address, or `none` |
| `Files` | The file names in `media`. For a carousel, put them in card order with <code>&#124;</code> between them. You can leave this empty if each file is named after its ad ID, such as `123.png`, or `123-1.png` and `123-2.png` for cards. |
| `Other placements` | Optional. The file names of other pictures of the same ad, such as the tall one for stories |
| `Card headlines` | Optional, for a carousel. Same order, with <code>&#124;</code> between them. |
| `Format` | `image`, `carousel`, `video`, `mixed` or `by placement`. The kit guesses from the files if you leave it empty. |
| `Permission` | `yes` if you may use the picture, `no` if you may not |
| `Question`, `Market` | A customer question and market from your setup |
| `Goal` | `awareness`, `consideration`, `conversion` or `retention`, or Meta’s own campaign objective |
| `Ad name`, `Campaign`, `Ad set`, `Status` | Optional. An answer for one ad counts for the other ads in its campaign, unless they have their own or the campaign has two different answers. |
| `Layout` | Optional. The kit picks the closest one from the picture’s shape. |
| `Version start date` | Only for [an ad you edited](#ads-you-edited-while-they-ran) |

**`results.csv`** needs `Ad ID`, `Day`, `Amount spent (USD)` with your own currency, `Impressions` and `Outbound clicks`. For leads or purchases, add one column that says what it counts and how, such as `Results (Website leads, 7-day click)`. Meta’s own `Results` column can hold another result for each ad, so the kit leaves that one out. `Leads` and `Qualified leads` work too.

## Make the folder yourself

1. In Ads Manager, export your ads. The kit knows Meta’s names for the words, `Title` and `Body`. Save the file as `ads.csv`.
2. Meta’s [list of export columns](https://www.facebook.com/business/help/1471948569691450) has no button text. Add a `Button` column, or fill it in later in `to-fix.csv`.
3. Make a second export at ad level with a daily breakdown and the columns above. Leave out breakdowns such as age or placement. Save it as `results.csv`.
4. Put the pictures and videos in `media`.

## Let Meta’s connector make the folder

`load-ads` guides you through this and fills in the prompt. Here is what it does.

Meta has a [connector (MCP) for AI apps](meta.md#use-metas-connector). You add it in your AI app and sign in there. It isn’t part of the kit, and the kit never sees your sign-in. Not every ad account has it yet, and your AI app has to be able to save files.

**In Claude Code**, do this once.

1. In a terminal, in the kit’s folder, add the connector. No Meta app or token is needed.

   ```sh
   claude mcp add-json meta-ads '{"type": "http", "url": "https://mcp.facebook.com/ads", "oauth": {"scopes": "ads_read ads_mcp_management"}}' --scope local
   ```

2. In the same terminal, [sign in](https://code.claude.com/docs/en/mcp). A browser opens.

   ```sh
   claude mcp login meta-ads
   ```

3. Open a new chat in the same folder and say “Load my ads”. A chat that was already open may not see the new tools.

That command leaves out the permission to manage ads. Still allow only the tools below.

**First, allow reading only.** The connector can also create and change ads. In your AI app, turn off every tool except these. In Claude Code, say no when it asks for another one.

- `ads_get_ad_accounts`
- `ads_get_ad_entities`
- `ads_get_creatives` and `ads_get_creative_ads`
- `ads_get_ad_images` and `ads_get_ad_videos`
- `ads_get_ad_preview`

The names may change, so check [Meta’s list](https://developers.facebook.com/documentation/ads-commerce/ads-ai-connectors/ads-mcp-server/ads-mcp-server-tools-ad-creation-and-management). For some accounts you can also block the rest at Meta, in Meta Business Suite under **Settings → Integrations → Ads MCP server**.

**Then paste this prompt** with your own account name, dates and currency. It’s also in [a text file](../examples/many-ads/connector-prompt.txt).

```text
Read my Meta ads for ACCOUNT NAME for START to END. Take the 20 ads that spent the most in those days, or all of them if there are fewer. Only read. Don’t create, change, pause or delete anything.

First show me which results people had after they clicked, such as website leads or purchases, by plain name with their totals. Then ask me once which one counts.

Make a folder called my-ads with these two files and a folder called media.

ads.csv: Ad ID, Ad name, Campaign, Ad set, Status, Headline, Post text, Button, Link, Files, Other placements, Card headlines, Format, Goal
results.csv: Ad ID, Day, Amount spent (USD), Impressions, Outbound clicks, Results (NAME, 7-day click)

For ads.csv:
- Write one row per ad. Copy the words exactly as people see them. Don’t fix or translate them.
- Button is what the button says, such as Learn more. Write none if the ad has no button, no headline or no link.
- Format is image, carousel, video or mixed. Use mixed if Meta itself picks which words or pictures go together. Use by placement if the words differ between feed, stories and other places.
- Goal is the campaign’s objective.
- To get the pictures, take every image hash from each ad’s own creative, also for each carousel card and each placement. The account’s first list of images can leave some out. Then ask for those hashes, and name the field download_url, or you won’t get the full size. Links stop working after a while, so save each file straight away.
- Save each picture at full size in media, named after the ad ID, such as 123.jpg. For a carousel, use 123-1.jpg, 123-2.jpg and so on, in card order.
- Write those file names in Files, in card order with | between them. If you can’t save a file, still write its name there, and tell me which ones are missing. For a video, write 123.mp4, and I’ll add the file myself. Never use its still instead.
- Many ads have a picture of their own for the feed, stories and other places. That’s one ad. Put the feed picture in Files, such as 123.jpg. Save all the others as 123-other-1.jpg, 123-other-2.jpg and so on, and write them in Other placements with | between them.
- For a carousel, write each card’s headline in Card headlines, in the same order with | between them.

For results.csv:
- Write one row per ad per day, for all placements together. Use outbound clicks, not link clicks or all clicks.
- In the title of the last column, NAME is the result I chose. Count only that one, within 7 days after a click. Don’t add other results, or people who only saw the ad. If Meta can’t count it that way, write the rule it used in the title instead of 7-day click. If I say no result counts, leave the column out.
- If Meta gives no value, leave the cell empty. Don’t estimate, and don’t write 0 yourself.
- Don’t add total rows.

Keep every Ad ID as text, with all its digits. If you couldn’t read an ad, say which one.

Then tell me the ad account’s timezone, the number of ads, the first and last day, and the total spend, impressions, outbound clicks and results. Tell me which ads were edited while they ran, if you can see it. Don’t guess.
```

**What to expect.** We tested this in Claude Code, on one ad account. It saved the daily results, and the pictures at full size, also the carousel cards and other placements. It didn’t save the video, so add videos yourself. Other apps weren’t tested. If a file is missing, My ads says which one. Save it in `media` and run `add-ads` again. The kit’s own tests use made-up folders and simulated replies.

## What the kit does with each ad

| Case | What happens |
|---|---|
| **You didn’t say if you may use a picture** | The ad counts as ready, but its picture stays hidden. If you may use every picture in the folder, add `--permission yes`. A `no` in the file stays a no. |
| **An ad runs in several placements** | Its results stay together, for all placements. |
| **Other pictures for stories and other places** | It’s one ad, however many shapes it has. My ads shows the feed picture and lists the others. If one clearly isn’t the same picture in another shape, nobody can tell which one people saw, so the ad isn’t compared. The assistant asks once if they’re versions of the same ad idea. If you say yes, the kit compares it, and remembers that until a picture changes. If the kit isn’t sure, it says so and shows them all. |
| **Other words in stories or other places** | Write `by placement`. The ad shows in My ads and its spend counts, but it isn’t compared. |
| **Carousel** | It needs every card, in order. Labels use the post text and the ad’s own headline. |
| **Video** | It needs the MP4. A still never stands in for it. |
| **Meta picks which words or pictures go together** | Write `mixed`. The ad shows in My ads and its spend counts, but it isn’t compared. Nobody can tell which mix people saw. |
| **An empty cell in the results** | The ad waits and the others go on. Look the day up in Ads Manager. If Ads Manager shows 0 or a dash for all the empty clicks, add `--zeros-checked`. Empty days of leads or purchases don’t hold an ad back. It only gets no cost per result. |
| **Newer results** | They replace older ones for the same day. An older file never replaces newer results. Meta can change a day’s results for 28 days, so My ads says how many days can still change. |
| **The same picture and words in two ads** | They stay two ads, because Meta gives them two IDs. |

A workspace holds up to 500 ad versions. Use one workspace per currency.

### Ads you edited while they ran

If you add the folder again with new words or a new picture, the kit keeps the old version and adds a second one. It can’t see an edit from before your first import, so it asks you.

A new picture counts as an edit too, even while its file is still missing. The days between your last import and the one that shows the edit count in the total only, because nobody can tell which version ran.

Give each version its own row in `ads.csv`, with the same ad ID, oldest first. In the newer row, write the day it started in `Version start date`. Results before that day go to the old version and later ones to the new. The day itself counts in the total only.

Did you only correct a typing mistake? Add a row in `to-fix.csv` with the ad, the version number and the right words, and it stays one version. You can correct `ads.csv` as well.

## Where it’s kept

Everything is in the `ads` folder in your workspace. Meta’s ad IDs are in one file there, `ids.json`, and in the folder you brought in. The pages and the batch use names such as `ad-001`. The pages hold your ads and your spend, so keep them private.

The results go to My ads and the board. They don’t go into the [learning history](learning.md), which takes tests you planned.

| Option | Use it when |
|---|---|
| `--permission yes` | You may use every picture that has no answer yet |
| `--zeros-checked` | You looked up the empty clicks and all of them are 0 or a dash, and the totals of leads or purchases it shows match Ads Manager |
| `--same-idea yes` | Pictures that look different are versions of the same ad idea. Give ad names instead of `yes` for only some ads, or `no` |
| `--read-on 2026-10-31` | You exported the files on another day than the kit says |
| `--currency USD` | The spend column doesn’t name the currency |
| `--timezone America/Vancouver` | Your ad account isn’t on UTC |
| `--attribution click7-v1` | You want your own name for how leads are counted |
