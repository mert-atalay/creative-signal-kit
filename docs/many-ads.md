# Bring in many ads at once

See all your ads on one page called **My ads**, with their pictures, words and results. It groups them by what they say and how they look, and helps you choose what to make next. You don’t write code or type commands.

Say these four things to your assistant, in this order:

1. “Load my ads”
2. “Label my ads”
3. “Suggest my next briefs”
4. “Check my new ad”, before you publish one

In between, [ask your ads](#ask-your-ads) anything, such as “Which ads should I stop?”.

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
- **A number that nobody gave is never 0.** If some days have no number, the rest is “at least” that much. If all of them have none, it’s “Not known”. A share then counts only the known spend, and an ad or a group with a day missing has no share. A share is always a part of all the spend you chose, also on days that belong to no version of an edited ad.
- **One open day leaves the ad out of the average.** If a day has no number of results, or no spend, nobody knows the ad’s true cost. So the page names the days that are missing. Load them again, or [choose days](#choose-the-days-and-the-ads) without them.
- **The last days can still rise.** Someone can click today and become a lead next week.

Say “count purchases instead” to change it. The kit then loads the earlier days again, up to 90 days back, and drops the old numbers. Days it can’t reach stay without a number.

### When a week is all you have

Seven days are too short to pick a winner, so My ads and the board say that. They name no winner. Only days that have a number of the result you count now are in those seven. So after you choose another result, it can start over. Load again later, and the days add up.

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
python kit.py --workspace private/my-brand next-briefs --approve private/approved.json
python kit.py --workspace private/my-brand next-briefs --sheet brief-001 --output private/brief-001.html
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
| `--read-on 2026-10-31` | You use your own files, and you exported them on that day, not today. If you forgot it or it was wrong, run it again with the same files. If you loaded other files for those days too, the kit can’t tell which file said what. Then it changes nothing and says so. |
| `--open-token-file` | The person is ready to paste a token |

</details>

## What’s on the page

Open **My ads** from your workspace’s start page. The menu on the left has these parts. On a phone, press **Menu**.

| Part | Pages | What they answer |
|---|---|---|
| **Overview** | The first page | How are your ads doing, and what’s the next step? |
| **Your ads** | Top ads, What moved, New ads, All ads, Campaigns, Over time | Which ads got the spend, what came of it, and what changed? You can sort and search. |
| **What’s next** | Variety check, Check a new ad, Briefs | Where are your ads too alike, is a new one really different, and what could you make next? |
| **Set up** | Labels, Needs something, Compare two ads | What still needs your answer? |
| **What they say** | Themes, Customer questions, Audiences, Reasons to care, Offers, Proof | What are your ads about, and who are they for? |
| **How they look** | Hooks, Headlines, Picture types, Visual formats, Image or video, Season | What makes someone stop, and how is the ad made? |
| **More** | What people know, Story, Who speaks, On the screen, Landing pages | How much does the ad expect people to know, who tells it, and where does it lead? |

Each group shows how many ads it has, its share of your spend, its results and what one cost. Choose a group to see its ads, and an ad to see why it has a label. At the end of a page, **Not tried yet** lists what none of your ads does, with a sentence for each. You don’t have to try them all.

A group’s own page also splits its ads by hook, visual format, theme and audience, each with its cost, so you see what goes well with it. Below that, it counts the ads you started in this group, month by month.

**A lower cost in a group is a hint, not proof.** Its ads ran in different places and at different times. A group with one ad says so.

**Landing pages** are the web addresses your ads lead to. The kit doesn’t save what comes after a `?` or `#`, because that part can follow a person. Ads you loaded with an earlier version show only the site until you load them again.

### Choose the days and the ads

Every page with numbers has the same bar at the top. Choose the last 7, 14 or 30 days or your own dates, one campaign, one kind of ad, or only the ads that are running. The kind can also be mixed or by placement. All the numbers and answers on the page follow. **Show everything** goes back.

**Which ads run now** comes from the `Status` in your files, so it’s only as new as those. If your numbers go to a later day than the status, the page says from which day the status is. If the kit doesn’t know a word that stands there, it asks you and doesn’t guess. An older file never makes a stopped ad run again.

**Two campaigns or ads with the same name** stay apart. The page adds a number to the campaign, such as “Autumn (1)”, and the kit’s own name to the ad, such as “Mug (ad-007)”.

When you choose days, the overview puts them next to the same number of days before. If those aren’t all loaded, it says so and compares nothing. The same goes for a gap of three days or more in between, and the page names the missing days. If no ad ran then, that’s fine. A week or less gets no answer about what works, unless you set [your own amount](#what-works-well).

Your choice stays in the page while it’s open. It changes nothing in your workspace or in Meta.

### What works well

Each group gets one of four answers. They compare what a result cost with the average of the ads you see. That’s all your ads, or the ones you [chose](#choose-the-days-and-the-ads). The page says which.

| Answer | When |
|---|---|
| **Works well** | A result cost at least 20% less |
| **About average** | A result cost within 20% of it |
| **Costs more** | A result cost at least 20% more, or none came |
| **Too early to say** | The group spent too little, a number is missing, there is no other ad to compare with, or a week or less has a number of results |

“Too little” is less than what five results cost on average. Spend on days without a number of results doesn’t count. You can choose the amount yourself. Tell your assistant “A group needs to spend 250 before you judge it”, or run:

```sh
python kit.py --workspace private/my-brand minimum-spend 250
python kit.py --workspace private/my-brand minimum-spend auto
```

The second one goes back to the rule. If you set an amount, it also counts for a short load.

Do you know what a result may cost you? Say “A booking may cost 40”, or run this. Then **Works well** means 40 or less, and up to 20% more is **Near your goal**:

```sh
python kit.py --workspace private/my-brand good-cost 40
python kit.py --workspace private/my-brand good-cost auto
```

A goal belongs to one kind of result. If you count another one later, it goes away. There are no answers until you’ve picked [which result counts](#leads-purchases-and-what-one-costs).

### What to change first

Each ad’s page follows people through four steps and names the weakest one.

| Step | What it counts | If it’s the weakest |
|---|---|---|
| **First 3 seconds** | 3-second plays, of all times it was shown | Change the first 3 seconds |
| **Watch** | Plays to the middle, of those 3-second plays | Say the main point earlier |
| **Click** | Clicks to your page, of all times it was shown | Say clearly what people get, or try another picture or headline |
| **Result** | What you count, of those who clicked | Look at the page first. If it works for your other ads, compare what this ad promises with what the page says |

An image or a carousel has only the last two. If you edited an ad and it changed its kind, its page or its length, only the days of the version that ran last count here. Each step stands next to the middle of **your own** other ads with the same goal and of the same kind. It takes three of them. A step is lower or better only if it’s at least 20% away and chance alone would hardly do that. Otherwise the page says that there isn’t enough yet.

Videos also show how far people watched: five points, and no guess in between. How well people keep watching is only compared for videos of a similar length, from 6 seconds up. The kit takes the length from the file in your folder.

**It shows where to look first, not why.** An ad can also lose people because of who sees it, or because of the page behind it.

### New ads

This page counts the ads you started, week by week: how many got enough spend to judge, and how many of those cost your average or less per result. If you set a goal, it counts your goal or less.

An ad is new if its first day with spend is after the first day you loaded. A day with an empty spend cell proves nothing, so it isn’t a start. If the ad already ran on the first loaded day, nobody can tell when it began, so the page doesn’t count it. There is one exception: the day it was made settles it. The API gives the day an ad was made, which settles most of these. For your own files, add a **Created** column to ads.csv, with the day where your ad account is. An ad that was made more than four weeks before it ran was probably switched on again, so it isn’t new either.

### What moved

With 14 days or more, it compares the last 7 days with the 7 before. If you [choose days](#choose-the-days-and-the-ads), it compares those with the same number of days before. It lists ads whose spend grew or dropped by 20% or more, ads that are new, ads that stopped, and ads whose cost per result changed by 20% or more. With few results, luck alone can move a cost, so an ad needs three in both periods.

Two more lists look at all the days you chose: ads with a low cost that got little spend, and ads with a high cost that got a lot. More spend doesn’t mean a better ad. Meta often decides where the money goes.

### Two ways to label

Before the first labels, the kit asks who makes them. You can change it at any time.

| | You need | Good for | Limits |
|---|---|---|---|
| **Easy: your AI assistant** | The assistant you already use, such as Claude Code or Codex. No extra key. | Getting started, and up to a few dozen ads | It works while you’re in the chat. If you change the assistant or its model, labels can turn out differently. |
| **Advanced: your own vision agent** | [A Gemini API key](tag-batch.md#ads-you-loaded), or [an agent you host yourself](vision.md#bring-your-own-vision-agent), such as in Google Cloud | Many ads, with the same model and instructions each time | The provider may charge you. The Gemini way was only tested with simulated replies. To an agent you host, you pass one file, `ads/to-label.json`, with the pictures it names, and bring one back. |

Both get the same lists and the same checks, and neither sees your results. Nobody has measured which one is right more often. To switch, tell your assistant, or run `save-labels --with assistant`, `gemini` or `hosted`. Ads that have labels keep them. Add `--replace` to label them all again with one labeller.

### Labels you check

There are 42 hooks, 34 visual formats and many more labels to choose from, each with a plain sentence. [See them all](../examples/labels.html). A workspace that `load-ads` made gets this list. An older one keeps its own list, and leaves out the pages its list can’t fill.

**The exact words.** The customer question, the audience and the reason to care decide which ads are alike. So a label for one of them has to quote the ad’s own words, or point to the picture. The kit looks up every quote in the ad, as whole words in their order, and an amount with its sign. If one isn’t there, the label waits for you.

**Labels belong to one version.** Each ad in the list has a short code for its words and pictures, and the answer has to bring it back. If the ad changed in between, the kit refuses the old labels. If you correct an ad, its labels and your yes to them go away too.

If you said yes to a label, the ad’s page shows the labeller’s reason next to it, and says that it isn’t yours.

Your assistant says how sure it is. Below 80%, the label waits on the **Labels** page with the ads’ pictures, and no group uses it. If it’s right, say so, and it counts for every ad in that box. If nothing in an ad points to an answer, the label stays empty.

**A quote needs the word that turns it.** “Free trial” stands in “No free trial available”, but the ad says the opposite. If a label only quotes that part, it waits on the **Labels** page with the whole sentence, and no group uses it until you agree. The kit looks for English words such as “no”, “not” and “without” in the same part of the sentence. It doesn’t understand the ad, so it can miss one, or ask about a label that is right.

**Look-alike ads should have the same labels.** An AI can call one picture a photo and its twin a drawing. The **Labels** page shows where nearly the same ads got different labels. You choose once, and it counts for all of them. The page names the words that differ between them. If that’s the reason for the other label, say so, and the kit doesn’t ask again. It compares labels about words only if the words are nearly the same too.

### Ask your ads

Say a question to your assistant as you would to a colleague:

- “Which ads should I stop?” or “Which ads could get more money?”
- “What changed in the last days?” or “How are my new ads doing?”
- “Where do my ads lose people?” or “What should I change in the mug ad?”
- “Which messages and looks work?” or “What should I make next?”
- “Which of my ads are too much alike?”

You can add days, a campaign or a kind, such as “in the last 14 days” or “only videos”. The kit works out every number and your assistant puts the answer in words. So it doesn’t add up a long table by itself, where mistakes happen. The numbers are the same as on the page for the same days. It only reads, and it never stops an ad for you.

Is your best ad getting tired? Ask about that one ad. The answer shows its last days next to the days before.

**Stop or give more money?** An answer is about what was spent so far. It doesn’t say what the next result costs if you move money. If you edited an ad, only the version that runs now counts here. If that one is too young, the answer says so and leaves the ad out of the list. **What to change first** is also about the newest version only. A weak step of an earlier one is no advice for now, and the answer says that it was there. If you ask about days before the edit, or about `ad-001-v1`, you see what was weak then. If your files don’t say which ads run, the kit asks that first and names none to stop.

<details>
<summary>The commands behind it</summary>

```sh
python kit.py --workspace private/my-brand ask-ads
python kit.py --workspace private/my-brand ask-ads stop --days 14
python kit.py --workspace private/my-brand ask-ads works --from 2026-10-05 --to 2026-10-18 --campaign "Autumn"
python kit.py --workspace private/my-brand ask-ads ad --ad ad-007 --days 14
python kit.py --workspace private/my-brand ask-ads ad --ad ad-001-v2
python kit.py --workspace private/my-brand ask-ads stop --running yes
```

The first one lists the questions. `--kind` takes `image`, `carousel`, `video`, `mixed` or `by-placement`. `--running` takes `yes` or `no`. For an ad you edited, `ad-001` is the whole ad, and `ad-001-v1` and `ad-001-v2` are its versions, each with only its own days. `--workspace` is the workspace, not the folder with your files.

</details>

### Variety check

It checks two things apart.

- **Do your ads look different?** It compares the first picture of each ad and shows the ones that are nearly the same. This works without labels. Ads are in one group only if each picture is near all the others, whatever the order of your ads. If a picture is close to a group but not to all of it, the page names the pair and you look. It does so for every card. Carousels that share a later card are listed apart, because they start with different pictures. A plain picture, such as one flat color, only counts as the same if the file is the same.
- **Do they say something different?** This needs labels. A message is the question an ad answers and who it speaks to. Ten ads can have ten pictures and still say two things.

A table shows your customer questions next to your audiences, with the share of spend, and how much the ads expect people to know already. Each ad counts with its newest version, so what earlier versions spent isn’t in these shares. An empty box means that none of your ads with clear labels does that. If ads run in several places, the page says where the ones in a group ran. The same ad in two towns is no repeat, unless the same people see both, and the kit can’t check that. This isn’t a score from Meta, and your labels never go to Meta. [What Meta says about it](andromeda.md)

**Which message works with which look?** A second table shows your themes next to your visual formats, with what a result cost. An empty box next to one that works well becomes an idea: the same message in another look, or the same look for another message. It keeps the message or the look of an ad that did well and changes the other. If that look or message has only cost more so far, the page says so and puts the idea last. That’s a reason to try it, not a promise.

### The same words

The **Headlines** page also lists ads that share a headline or a post text, or say nearly the same, such as for two towns. Their numbers are added up, so you see how the words did across several pictures. If some words differ, the row names them, such as “$200” instead of “$20”. Then look at those ads on their own, because the result may come from the other offer.

### Check a new ad

Do this before you publish. Say “Check my new ad”, and give your assistant the picture, the headline and the post text. The kit compares it with every ad you loaded, and shows the closest ones with what they cost.

| Answer | What it means |
|---|---|
| **Same picture and nearly the same words. But check “20%” here and “$20” in “Mug”** | The words are nearly the same, and these differ. It can be one idea with two offers, or a promise that isn’t right. Read both ads before you combine them or drop one. |
| **… But the labels disagree** | The words are nearly the same and the labels aren’t, or the other way round. The kit shows both and doesn’t choose. |
| **Same picture, other words. The labels match** | The question, the audience and the reason are the same. The kit didn’t check if both ads promise the same. |
| **Almost the same ad** | One ad you have has nearly the same picture and the same words. |
| **Almost the same ad. Look at both pictures** | The words are the same, but the kit sees a change in the picture. It can be as small as a price. |
| **“Mug” has these words too. Look at both** | Meta swaps the words or pictures of that ad, so some people may see the same thing already. |
| **The same idea again** | It says the same, and looks alike or is made the same way. |
| **New look, same message** | You say the same thing in another way. |
| **The same message** | It says the same. If it also looks new isn’t clear, and the answer says why. For a video that isn’t the same file, it adds **The look wasn’t compared**. |
| **The same question. The rest isn’t clear** | An ad you have answers the same question. It takes more labels to tell if it’s the same idea. If that ad also looks alike, the title says that too. |
| **New message, same look** | You use a look you have for something else. |
| **New message, some cards reused** | Your new carousel has cards from an ad you have. |
| **New message, picture reused** | The picture is a card of a carousel you have. |
| **New in Harbour. Also look at “Mug” in Hillside** | Your ads in Harbour don’t have this yet. An ad somewhere else has the picture or the idea. |
| **Your first ad in Harbour. It’s like “Mug” in Hillside** | No ad ran in this place yet, and one somewhere else is nearly the same. |
| **New message. Look at both pictures** | It says something new. But a picture may be the same one in another size, and the kit can’t tell. |
| **A test of the headline, next to “Mug”** | You said what you test, and only that differs. If words differ, check that both are right. |
| **New mix** | You have the look and the message, but in two different ads. |
| **New idea** | Every ad of yours was checked, and none looks like it or says this. |
| **No match in 10 of 12 ads** | Ten ads were checked, and none says this. The page names the other two. Label them for a full answer. |
| **New message. The look wasn’t compared** | It’s a video, and the kit can’t see if two video files look alike. |
| **Not clear yet** | The new ad doesn’t show which question it answers, or fewer than half of your loaded ads could be checked and none of them says or asks the same. |

A message is the question an ad answers, who it speaks to and the reason to care. So your loaded ads need labels first, and the new ad gets them the same way. Two ads say something different if one of the three is clear on both and not the same. They count as the same message if all three are clear on both and equal. Nearly the same words are a second kind of evidence, and the picture is a third. If two of them don’t fit together, the first line says so, and none wins on its own. It names the words that differ, such as “20%” here and “$20” there, because one word can change an offer. If you test two prices on purpose, keep both ads. One shared question isn’t enough. If a part isn’t clear, the page says **Not known** there. If it’s one of the first two and you want a new idea, the page lists customer questions and audiences that no ad of yours covers yet.

**Four checks stand on their own.** If an ad you have is close, the answer shows them next to that ad. None of them decides for the others.

| Check | What it says |
|---|---|
| **Picture** | If it’s the same, close, or another one. If the file is another one, the kit looks for a change, such as another price in the picture. It can miss small print, so look at both. |
| **Words** | Which of the headline, the post text and the button differ. If nobody gave the button, it says so. |
| **Proof** | If both ads show the same kind of proof, by their labels. A new layout can still show the old proof. |
| **As a test** | If one thing differs, or more. The kit can’t know what you plan, so say it with `--testing headline`. |

**It’s only a test if the rest holds still.** With `--testing`, the kit looks for the ad that fits best as the other half. Everything else has to be the same: the picture, the other words and the place. For a test, a capital or a sign in the text counts as a change too. The other ad also has to be what people see now, and not one where Meta swaps the words or pictures. If one of these fails, the answer says which. The kit doesn’t look for the other half among your other new ads.

**Where it runs counts.** If your workspace has several places, say which one with `--market`. Then the answer is about your ads there, and an ad that ran somewhere else is only named. Without it, the answer covers all of them, and a repeat comes with a note about that. For now the kit takes your word for the place. It can’t see if the same people get both ads.

**Two new ads can be alike too.** If another ad you checked is nearly the same, the answer starts with that. The two only count as one idea if no word differs and no label disagrees. Each pair is compared once, so both ads say the same about each other. If two new ads only share their words, a note says that.

**The answer is always today’s.** It’s worked out again each time you load ads or labels. If your last check said something else, the page shows that with its date. It compares with all the ads you uploaded, also those that don’t run now, and says for each close one if it runs.

**It’s about your own ads, not a score from Meta.** Meta [advises ads that really differ](https://www.facebook.com/business/news/demystifying-creative-diversification), but it doesn’t publish how it decides that two ads are alike. So nobody can promise that Meta will see yours as different. And different doesn’t mean better. A test shows that.

What it can’t see:

- **Videos.** It only knows if it’s the same file. Whether two videos look alike is for you to see.
- **Another shape.** It finds most square and tall versions of one picture. Ads made from the same template can look like another size too, so it says “may” and you look.
- **Ads you didn’t load.** It only knows the ones in My ads.

<details>
<summary>The commands behind it</summary>

```sh
python kit.py --workspace private/my-brand check-ad private/new.png --headline "…" --text "…" --permission yes
python kit.py --workspace private/my-brand check-ad new-001 --labels private/new-labels.json --assistant claude
python kit.py --workspace private/my-brand check-ad new-001 private/new-2.png
python kit.py --workspace private/my-brand check-ad new-001 --market harbour --testing headline
python kit.py --workspace private/my-brand check-ad
python kit.py --workspace private/my-brand check-ad --remove new-001
```

The first one compares the picture and the words, and lists what to label. The second one saves the labels and gives the answer. The third one checks a changed picture. The fourth one says where the ad runs and the one thing you test: `picture`, `headline`, `text`, `button`, or `none` to take it back. Without a picture, it lists your new ads. Several pictures are the cards of one carousel, in order. The kit compares every card. Write `none` if there’s no headline or post text. `--permission yes` means that you may use the picture, so the assistant may look at it and the page may show it.

</details>

### Briefs

Say “Suggest my next briefs”. Your assistant reads your groups, what works well, what moved and what nobody tried. Then it writes three to five ideas. Each one names its question, audience, hook and format, what people see, the ads it’s based on, and the facts to check first. The kit refuses an idea that says and shows the same as an ad you ran. It can’t check that for ads without labels, so it names those. A brief also keeps how many ads had clear labels when it was written, such as 10 of 12. “Not seen in your ads yet” is about those ten.

**The best reason comes first.** An idea that builds on something that works for you stands above one that no ad of yours has tried. Then comes what your customers say, and last what another brand does. The kit checks the first one: your assistant can’t say that something works if your numbers don’t show it. The brief names what works, with its cost.

**Each brief has a finish line.** It says which number the idea should move, when to look at it, what is good, and what to change first if it fails. The kit works out these numbers from your own ads and keeps them with the brief. So you can’t move the line after you see the result. It asks for eight days, and for the spend that about ten results cost. Between good and not good, wait or test again, because with few results luck can decide. If you have only one or two ads like it, the number is a hint, and the brief says so.

- **A cost belongs to one result.** The brief keeps which result it counted, the rule, the currency and the amount. If you count another one later, the brief warns you and changes nothing.
- **A click target needs one goal.** People click for other reasons in a sales campaign than in one for visits. So the kit refuses a click target from ads with different goals.
- **A target for the middle of a video is provisional.** It depends on the length, and nobody knows that yet. Write the number down once you do, before the ad runs.

Then you choose.

**Give it to your designer.** A chosen brief has two buttons: **Download the brief** saves it as one small page, and **Copy as text** is for a message. Don’t send My ads itself, because it holds all your ads and results. The file has the idea, the exact words, what to show, the format and what to check. It doesn’t have pixel sizes, so agree on those with your designer. It has no list of your ads, results or costs. If a sentence in the brief has the name of an ad or a campaign, a Meta ID, a path on your computer or a cost with your currency code, such as USD 9.57, the kit refuses to save the file and says which. It can’t catch every way to say such a thing, such as “our best ad cost $9”. So read the brief before you send it. Your approved headline, post text, button and offer can hold a price, a link or a phone number.

An idea from your assistant isn’t an approval. So the file says **Missing** for a headline, an offer or a proof until you give it. Tell your assistant what you approve, and it saves that with `--approve`:

```json
{"brief-001": {"headline": "Give an afternoon with clay.", "offer": "A gift card for $45", "pictures": ["ad-001"]}}
```

You can approve `headline`, `text`, `button`, `offer`, `proof`, `keep`, `change`, `next` and up to three `pictures` from your own ads. A picture only goes along if you may use it.

**If your numbers change later,** the brief keeps its first line and says what differs. If the ad hasn’t run yet, `next-briefs --renew brief-001` takes today’s numbers. The first line stays below it.

Your assistant can also write the headline and post text from the brief. Making the picture with AI is [in development](create-ad.md) and never starts on its own.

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

Ask which ads to stop, or look at one ad.

```sh
python kit.py --workspace private/pottery ask-ads stop
python kit.py --workspace private/pottery ask-ads ad --ad Mug
```

Now check two new ads for the studio. The first command for each compares the picture. The second one adds its labels and gives the answer.

```sh
python kit.py --workspace private/pottery check-ad examples/many-ads/new-ads/vase-new.png --headline "Tall vases need grog." --text "Ground, fired clay helps a tall wall stand up." --permission yes
python kit.py --workspace private/pottery check-ad new-001 --labels examples/many-ads/new-labels.json --assistant example
python kit.py --workspace private/pottery check-ad examples/many-ads/new-ads/gift.png --headline "Give them an afternoon with clay." --text "One class, one bowl, wrapped for you." --permission yes
python kit.py --workspace private/pottery check-ad new-002 --labels examples/many-ads/new-labels.json --assistant example
```

The vase has the same picture as an ad that ran, in other words, and their labels match. The present matches none of the 10 ads that could be checked. The other two, Shelf and Three pots, still need something.

## With your own folder

1. [Set up your brand](onboarding.md) if you haven’t yet. With `load-ads` you can skip this.
2. Make the folder, [by hand](#make-the-folder-yourself) or [with Meta’s connector](#let-metas-connector-make-the-folder).
3. Run `add-ads`, or ask your coding assistant: “Add the ads in private/my-ads to my workspace.”
4. Compare the dates, spend, impressions and clicks it shows with Ads Manager. If they’re right, confirm.
5. Open **My ads**. If something is missing, fill it in in `to-fix.csv`, which the kit puts in your folder. Then run `add-ads` again. If you wrote customer questions in the setup, every ad needs one under `Question`. One answer counts for its whole campaign. Permission doesn’t hold an ad back. It decides if a page may show the picture and if it may go to whoever labels it.
6. Ask your assistant to label the ads. It uses [`save-labels`](vision.md#let-an-assistant-label-many-ads).
7. Look through [the groups](#whats-on-the-page), and say “Suggest my next briefs”. To compare two ads closely, open **Compare two ads** from the menu. That’s the [board](board.md).

These results are what happened. They show which ads to look at, but they aren’t a lesson by themselves. A lesson for later ads needs a [test that a person reviewed](learning.md), and the kit never makes one out of a CSV.

If it stops halfway, run the same command again. It carries on, and never adds an ad twice. An old file doesn’t undo a newer one.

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
| `Files` | The file names in `media`, exactly as they are there. If only a similar name is there, the kit takes it, but not if two files fit. For a carousel, put them in card order with <code>&#124;</code> between them. You can leave this empty if each file is named after its ad ID, such as `123.png`, or `123-1.png` and `123-2.png` for cards. |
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

For videos, you can add how far people watched, by Meta’s own names: `3-second video plays` and `Video plays at 25%`, `50%`, `75%` and `100%`. The API brings them by itself. Whether Meta’s connector gives them isn’t known.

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

ads.csv: Ad ID, Ad name, Campaign, Ad set, Status, Headline, Post text, Button, Link, Files, Other placements, Card headlines, Format, Goal, Created
results.csv: Ad ID, Day, Amount spent (USD), Impressions, Outbound clicks, Results (NAME, 7-day click)

For ads.csv:
- Write one row per ad. Copy the words exactly as people see them. Don’t fix or translate them.
- Button is what the button says, such as Learn more. Write none if the ad has no button, no headline or no link.
- Format is image, carousel, video or mixed. Use mixed if Meta itself picks which words or pictures go together. Use by placement if the words differ between feed, stories and other places.
- Goal is the campaign’s objective.
- Created is the day the ad was made, such as 2026-10-31. Leave it empty if you can’t see it.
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
| **An older file** | It can add an ad, an earlier version or what was still empty. It changes no name, campaign, goal, link, placement or result that a newer file gave. |
| **The same picture and words in two ads** | They stay two ads, because Meta gives them two IDs. |

A workspace holds up to 500 ad versions. Use one workspace per currency.

### Ads you edited while they ran

If you add the folder again with new words or a new picture, the kit keeps the old version and adds a second one. It can’t see an edit from before your first import, so it asks you.

A new picture counts as an edit too, even while its file is still missing. The days between your last import and the one that shows the edit count in the total only, because nobody can tell which version ran.

Give each version its own row in `ads.csv`, with the same ad ID, oldest first. In the newer row, write the day it started in `Version start date`. Results before that day go to the old version and later ones to the new. The day itself counts in the total only.

If an ad goes back to earlier words, that is a new version too. So the results in between never go to the wrong one.

Did you only correct a typing mistake? Add a row in `to-fix.csv` with the ad, the version number and the right words, and it stays one version. You can correct `ads.csv` as well. A link you correct there stays, whatever links your files had until that day. It changes only if an `ads.csv` from a later day brings one that is new since then. A name, a campaign, an ad set or a creation date you correct there also holds against every file until that day. After that, a newer `ads.csv` counts again, so correct it in Ads Manager too.

**An apostrophe at the start of a cell** in `to-fix.csv` is from the kit. A spreadsheet would run a text that starts with `=`, `+`, `-` or `@` as a formula. Leave it there. The kit takes it off when it reads the sheet, and never touches one in a file of your own. `load-ads` does the same in the `ads.csv` it writes. If you change the text of such a cell there, take the apostrophe out too.

## Where it’s kept

Everything is in the `ads` folder in your workspace. Meta’s ad IDs are in one file there, `ids.json`, and in the folder you brought in. The pages and the batch use names such as `ad-001`. The pages hold your ads and your spend, so keep them private.

The results go to My ads and the board. They don’t go into the [learning history](learning.md), which takes tests you planned.

| Option | Use it when |
|---|---|
| `--permission yes` | You may use every picture that has no answer yet |
| `--zeros-checked` | You looked up the empty clicks and all of them are 0 or a dash, and the totals of leads or purchases it shows match Ads Manager. It never fills an empty spend or impressions cell. Load that day again |
| `--same-idea yes` | Pictures that look different are versions of the same ad idea. Give ad names instead of `yes` for only some ads, or `no` |
| `--read-on 2026-10-31` | You exported the files on another day than the kit says |
| `--currency USD` | The spend column doesn’t name the currency |
| `--timezone America/Vancouver` | Your ad account isn’t on UTC |
| `--attribution click7-v1` | You want your own name for how leads are counted |
