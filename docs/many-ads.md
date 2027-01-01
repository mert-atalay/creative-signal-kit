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
- **A partial click rate covers fewer days.** If impressions or outbound clicks are missing, the report shows the rate for days with both values separately. The full rate stays unknown. Incomplete rates cannot set the benchmark.
- **One open day leaves the ad out of the average.** If a day has no number of results, or no spend, nobody knows the ad’s true cost. So the page names the days that are missing. Load them again, or [choose days](#choose-the-days-and-the-ads) without them.
- **The last days can still rise.** Someone can click today and become a lead next week.

Say “count purchases instead” to change it. The kit then loads the earlier days again, up to 90 days back, and drops the old numbers. Days it can’t reach stay without a number.

### When a week is all you have

Seven days are too short to pick a winner, so My ads and the board say that. They name no winner. Only days that have a number of the result you count now are in those seven. So after you choose another result, it can start over. Load again later, and the days add up.

### Load again

Say “Load my ads” again for newer results. It goes back to the last day you have, up to 90 days through the API. To change how you connect, just say so. Each ad account gets its own page. If neither way fits, [make the folder yourself](#make-the-folder-yourself).

**Want labels?** Say “Label my ads”. Your assistant first suggests customer questions, audiences and themes from your ads, and saves the ones you agree with. It also asks once [how you want to label](#two-ways-to-label). After the labels, it asks you about the ones it isn’t sure of, in [one short message](#labels-you-check). [See what you get](#whats-on-the-page).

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
| **What’s next** | Variety check, [What Meta says](meta-signals.md), Check a new ad, Briefs | Where are your ads too alike, what does Meta say about that, is a new one really different, and what could you make next? |
| **Set up** | Labels, Needs something, Compare two ads | What still needs your answer? |
| **What they say** | Themes, Customer questions, Audiences, Reasons to care, Offers, Proof | What are your ads about, and who are they for? |
| **How they look** | Hooks, Headlines, Picture types, Visual formats, Image or video, Season | What makes someone stop, and how is the ad made? |
| **More** | What people know, Story, Who speaks, On the screen, Landing pages | How much does the ad expect people to know, who tells it, and where does it lead? |

Each group shows how many ads it has, its share of your spend, its results and what one cost. Choose a group to see its ads, and an ad to see why it has a label. At the end of a page, **Not tried yet** lists what none of your ads does, with a sentence for each. You don’t have to try them all.

A group’s own page also splits its ads by hook, visual format, theme and audience, each with its cost, so you see what goes well with it. Below that, it counts the ads you started in this group, month by month.

**A lower cost in a group is a hint, not proof.** Its ads ran in different places and at different times. Each group says how many of its ads [work well by themselves](#what-works-well).

**Landing pages** are the web addresses your ads lead to. The kit doesn’t save what comes after a `?` or `#`, because that part can follow a person. Ads you loaded with an earlier version show only the site until you load them again.

### Choose the days and the ads

Every page with numbers has the same bar at the top. Choose the last 7, 14 or 30 days or your own dates, one campaign, one kind of ad, or only the ads that are running. The kind can also be mixed or by placement. All the numbers and answers on the page follow. **Show everything** goes back.

**Which ads run now** comes from the `Status` in your files, so it’s only as new as those. If your numbers go to a later day than the status, the page says from which day the status is. If the kit doesn’t know a word that stands there, it asks you and doesn’t guess. An older file never makes a stopped ad run again.

**Two campaigns or ads with the same name** stay apart. The page adds a number to the campaign, such as “Autumn (1)”, and the kit’s own name to the ad, such as “Mug (ad-007)”.

When you choose days, the overview puts them next to the same number of days before. If those aren’t all loaded, it says so and compares nothing. The same goes for a gap of three days or more in between, and the page names the missing days. If no ad ran then, that’s fine. A week or less gets no answer about what works, unless you set [your own amount](#what-works-well).

Your choice stays in the page while it’s open. It changes nothing in your workspace or in Meta.

### What works well

**Each ad gets one of five answers.** They compare what a result cost with the other ads you see. That’s all your ads, or the ones you [chose](#choose-the-days-and-the-ads).

| Answer | When |
|---|---|
| **Works well** | A result cost at least 20% less than in your other ads, and it’s at least 90% sure that the ad really is cheaper |
| **About average** | A result cost within 20% of theirs, with enough results to say so |
| **Costs more** | A result cost at least 20% more or none came, and that’s at least 90% sure |
| **Not clear yet** | There are too few results to tell luck from a real gap. If it leans one way, the answer says so, such as “Looks cheaper, 72 in 100” |
| **Too early to say** | The ad spent too little, a number is missing, there is no other ad to compare with, or a week or less has a number of results |

An ad that only leans one way is one to watch. **All ads** has a button for these, next to the ones that work well. Wait for more results before you move money.

**A group gets no such answer.** One big ad can carry the total of a group while its other ads cost a lot. So each group counts how its ads do by themselves, such as “8 ads: 3 work well, 1 costs more, 4 not clear yet”. Next to it, it says if its ads show something together:

| Together | When |
|---|---|
| **Worth a test** | At least five of its ads can be compared, most of them are in the cheaper half of all ads, and together they cost at least 20% less than the others. Random labels would do that 5 times in 100 or less |
| **Often costs more** | The same in the dearer half, with a cost at least 20% higher |
| **No pattern** | Luck gives this often, or the gap is small |
| **Too few ads** | Fewer than five can be compared, or every ad has the label |

**Worth a test is an idea, no lesson.** You have many groups, so one of them can look good by luck. Meta chose who saw each ad. Make one new ad with that label, and judge the new ad. Ads with the same picture and the same words count as one here, also if they run in several places.

“Too little” is less than what five results cost on average. Spend on days without a number of results doesn’t count. You can choose the amount yourself. Tell your assistant “An ad needs to spend 250 before you judge it”, or run:

```sh
python kit.py --workspace private/my-brand minimum-spend 250
python kit.py --workspace private/my-brand minimum-spend auto
```

The second one goes back to the rule. If you set an amount, it also counts for a short load.

Do you know what a result may cost you? Say “A booking may cost 40”, or run this. Then **Works well** means 40 or less, if the ad is at least 90% sure to stay below 48, which is 20% more. In between is **Near your goal**. The goal changes the answer of each ad. It doesn’t change what a group shows:

```sh
python kit.py --workspace private/my-brand good-cost 40
python kit.py --workspace private/my-brand good-cost auto
```

A goal belongs to one kind of result. If you count another one later, it goes away. There are no answers until you’ve picked [which result counts](#leads-purchases-and-what-one-costs).

### What to change first

Each ad’s page follows people through up to three steps and names the weakest one.

| Step | What it counts | If it’s the weakest |
|---|---|---|
| **First 3 seconds** | 3-second plays, of all times it was shown | Change the first 3 seconds |
| **Click** | Clicks to your page, of all times it was shown | Say clearly what people get, or try another picture or headline |
| **Result** | What you count, of those who clicked | Look at the page first. If it works for your other ads, compare what this ad promises with what the page says |

An image or a carousel has only the last two. If you edited an ad and it changed its kind or its page, only the days of the version that ran last count here. Each step stands next to the middle of **your own** other ads with the same goal and of the same kind. It takes three of them. A step is lower or better only if it’s at least 20% away and chance alone would hardly do that. Otherwise the page says that there isn’t enough yet.

Videos also show how often they were played at five points, from 3 seconds to the end. These are five separate counts from Meta. Someone who jumps ahead counts at the later point only, so a later number can be higher than an earlier one. They don’t say how many people stayed or left, so the kit gives no advice from them and sets no goal.

Each play count includes every day that reported it. My ads, `ask-ads lose` and `ask-ads ad` show the dates for each count. A missing value stays unknown. The 3-second rate uses only days with both counts and no more 3-second plays than impressions. A day left out of that rate still contributes its known play counts.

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
| **Advanced: your own vision agent** | [A Gemini API key](tag-batch.md#ads-you-loaded), or [an agent you host yourself](vision.md#bring-your-own-vision-agent), such as in Google Cloud | Many ads, with the same model and instructions each time | The provider may charge you. The Gemini route was tested live with fictional ads. A missing citation can leave a tag unresolved. To an agent you host, you pass one file, `ads/to-label.json`, with the pictures it names, and bring one back. |

Both get the same lists and the same checks, and neither sees your results. Nobody has measured which one is right more often. To switch, tell your assistant, or run `save-labels --with assistant`, `gemini` or `hosted`. Ads that have labels keep them. Add `--replace` to label them all again with one labeller.

### Labels you check

There are 42 hooks, 34 visual formats and many more labels to choose from, each with a plain sentence. [See them all](../examples/labels.html). A workspace that `load-ads` made gets this list. An older one keeps its own list, and leaves out the pages its list can’t fill.

**The exact words.** The customer question, the audience and the reason to care decide which ads are alike. So a label for one of them has to quote the ad’s own words, or point to the picture. The kit looks up every quote in the ad, as whole words in their order, and an amount with its sign. If one isn’t there, the label waits for you.

**Check carousel headlines separately.** If your export includes `Card headlines`, keep them in order and separate them with `|`. Use an empty slot for a card without a headline. For example, `|Save 25% by October 23` puts the offer on the second card. In `save-labels`, cite the full title with source `headline` and its card number in `part`. Leave `part` empty for the main headline. Reread older carousels that were labelled without these titles. Their original readings stay on disk.

**Labels belong to one version.** Each ad in the list has a short code for its words and pictures, and the answer has to bring it back. If the ad changed in between, the kit refuses the old labels. If you correct an ad, its labels and your yes to them go away too.

**One answer fills the groups.** A careful labeller is often less than 80% sure, and then a label stays out of its group. So your assistant asks you one short question after the labels: do these ads answer this customer question, speak to these people and have this theme? One yes counts for all of them. If one ad doesn’t fit, or a label is wrong for all of them, name the ads and only those change. A yes is only about the ads you were asked about. If one more ad has joined them since, the kit saves nothing for that row and asks again. Until you answer, My ads says for how many ads it isn’t clear, and doesn’t count what they say. Hooks and the other kinds can wait. They’re all on **Labels**. Your assistant asks about at most twelve labels at once, and says what comes after them. If you said yes to a label, the ad’s page shows the labeller’s reason next to it, and says that it isn’t yours.

**If you don’t know,** say so. The label then stays open and out of its group, and nobody asks for it again. **Labels** keeps a list of these, and a later yes still counts. For one ad of a group, the value `unclear` in the command below does the same.

Some ads don’t show who they’re for. No yes changes that, and those ads stay open.

My ads groups supported tags immediately. The overview links to themes, audiences, hooks, headlines, picture types, visual formats, offers and seasonality.

**Correct one tag.** Open a group, choose an ad and expand **Correct one tag**. Select a value and give the displayed command to your assistant. The offline page creates a command. Running it updates the local report. It changes one revision and preserves the original observation. For example, change a hook and restore it with these commands.

```sh
python kit.py --workspace private/my-brand save-labels --correct ad-001-v2:hook_tactic=question
python kit.py --workspace private/my-brand save-labels --correct ad-001-v2:hook_tactic=original
```

Use a supported tag and the exact revision shown on your page. A label that waits for your yes can get another value right away, so a “no” needs no yes first. A label without evidence needs another look at the ad. Offers use the existing offer checks below. If the ad makes no such offer, run `if_unknown` of that question, and the ad counts for no offer.

**Present, absent or unknown.** A missing label never means the creative lacks that feature. When the evidence supports a negative answer, the ad shows which sources were checked. A field without sufficient support stays out of its named group. “No offer” needs evidence for every field the ad has: the headline, the post text, the button and each picture or card. If one is missing, the label names it and stays out of the group.

**Offer mentions.** On the Offers page, expand **Offer mentions with unverified terms** to see creative examples with uncertain availability. They can inform the design. Their results stay out of the specific offer group.

**Offer evidence.** The assistant records the complete sentence, any conditions, whether the offer applies now and where it appeared. A clipped or unrelated quote cannot qualify the offer on its own. If a field ends right after the quote, without a full stop, the assistant also says whether the sentence is complete. Without that, the offer waits. An offer inside a picture needs the words of the picture as evidence, with their place. A change to the cited claim, terms or image location invalidates an earlier answer. Unsupported offers stay separate from spending attributed to a particular offer. A model can still misunderstand a complete sentence.

**An offer in the creative and an offer in the results.** The first tells you what the reader saw. The second needs the evidence to support the terms. For example, “20% off on orders over USD” still uses a discount hook. The missing minimum prevents its spend entering the confirmed discount group. Other supported labels and the account total stay available. The amount’s role is attributed to the reader. The kit cannot certify the meaning of every phrase in every language.

For a second reading of one supported still, see [the optional Decisions API check](decision-offers.md). Its result is advisory and leaves the saved report unchanged.

**Discounts and minimum orders.** In “Save 20% when you spend USD 85”, the saving and the minimum are separate. If the minimum is missing, you can still see the mention. It stays out of the confirmed offer group. Other supported labels and the ad’s total spend stay available. Older incentive labels without [amount evidence](vision.md#amount-evidence) need a fresh reading before they count. Rebuild your local pages after upgrading. Original observations stay on disk. A previous confirmation cannot fill a missing term.

**Similar ads.** The Labels page shows look-alike ads with different labels. You can leave them alone, keep the difference or apply a common label. Offers remain specific to each ad.

### Ask your ads

Say a question to your assistant as you would to a colleague:

- “Which ads should I stop?” or “Which ads could get more money?”
- “What changed in the last days?” or “How are my new ads doing?”
- “Where do my ads lose people?” or “What should I change in the mug ad?”
- “Which messages and looks work?” or “What should I make next?”
- “Which of my ads are too much alike?” or “What does Meta say about my ads?”
- “What did my tests show so far?”

You can add days, a campaign or a kind, such as “in the last 14 days” or “only videos”. The kit works out every number and your assistant puts the answer in words. So it doesn’t add up a long table by itself, where mistakes happen. The numbers are the same as on the page for the same days. It only reads, and it never stops an ad for you.

Is your best ad getting tired? Ask about that one ad. The answer shows its last days next to the days before.

“Which messages and looks work?” names the labels that are worth a test and the ads that work well by themselves, with their labels. If there is no pattern, it says so.

**Many ads, more luck.** With ten ads or more, luck alone often puts one in the list of what to stop or what could get more money. So the answer checks each of them once more as the most striking one of them all. It says which ones hold up, and that you should only watch the others for now. If none holds up, that is the first sentence. Sometimes a list is much longer than luck makes it. Then the answer says about how many of its ads luck alone can put there. The list as a whole means something, but it still can’t say which of these ads are the lucky ones.

**This week.** Say “What needs a look this week?”. You get at most five lines, and they also stand at the top of the Overview: what clearly changed in cost, one ad to look at for stopping and one that could get more money, a test whose days are over or a lesson that no longer holds, one thing to make next, and what your numbers lack. Each line names its ad or brief and says why. The lines come from the other answers, with one rule more. This note picks one ad out of all of them, and the more ads you have, the more often luck alone makes one stand out. So here an ad has to be clearer the more ads there are. If none is, the note says “Nothing is clear enough to stop” and names the one that comes closest. An ad whose cost turned lately has to wait too. The note says which days it is about, and that your numbers are old if they end more than a week ago. The kit sends it to nobody and doesn’t make it by itself.

**Stop or give more money?** An answer is about what was spent so far. It doesn’t say what the next result costs if you move money. If you edited an ad, only the version that runs now counts here. If that one is too young, the answer says so and leaves the ad out of the list. **What to change first** is also about the newest version only. A weak step of an earlier one is no advice for now, and the answer says that it was there. If you ask about days before the edit, or about `ad-001-v1`, you see what was weak then. If your files don’t say which ads run, the kit asks that first and names none to stop.

<details>
<summary>The commands behind it</summary>

```sh
python kit.py --workspace private/my-brand ask-ads
python kit.py --workspace private/my-brand ask-ads week
python kit.py --workspace private/my-brand ask-ads stop --days 14
python kit.py --workspace private/my-brand ask-ads works --from 2026-10-05 --to 2026-10-18 --campaign "Autumn"
python kit.py --workspace private/my-brand ask-ads ad --ad ad-007 --days 14
python kit.py --workspace private/my-brand ask-ads ad --ad ad-001-v2
python kit.py --workspace private/my-brand ask-ads stop --running yes
python kit.py --workspace private/my-brand ask-ads meta
python kit.py --workspace private/my-brand ask-ads learned
```

The first one lists the questions. `--kind` takes `image`, `carousel`, `video`, `mixed` or `by-placement`. `--running` takes `yes` or `no`. For an ad you edited, `ad-001` is the whole ad, and `ad-001-v1` and `ad-001-v2` are its versions, each with only its own days. `--workspace` is the workspace, not the folder with your files.

</details>

### Variety check

It checks two things apart.

- **Do your ads look different?** It compares the first picture of each ad and shows the ones that are nearly the same. This works without labels. Ads are in one group only if each picture is near all the others, whatever the order of your ads. If a picture is close to a group but not to all of it, the page names the pair and you look. It does so for every card. Carousels that share a later card are listed apart, because they start with different pictures. A plain picture, such as one flat color, only counts as the same if the file is the same. Two videos can have different preview pictures and still start the same way. If both have stills, the page names them, so that you watch both.
- **Do they say something different?** This needs labels. A message is the question an ad answers and who it speaks to. Ten ads can have ten pictures and still say two things.

A table shows your customer questions next to your audiences, with the share of spend, and how much the ads expect people to know already. Each ad counts with its newest version, so what earlier versions spent isn’t in these shares. An empty box means that none of your ads with clear labels does that. If ads run in several places, the page says where the ones in a group ran. The same ad in two towns is no repeat, unless the same people see both, and the kit can’t check that. This isn’t a score from Meta, and your labels never go to Meta. [What Meta says about it](andromeda.md)

**Which message works with which look?** A second table shows your themes next to your visual formats, with what a result cost. An empty box next to an ad that works well becomes an idea: the same message in another look, or the same look for another message. It names that ad, keeps its message or its look and changes the other. If that look or message has only cost more so far, the page says so and puts the idea last. That’s a reason to try it, not a promise.

### The same words

The **Headlines** page also lists ads that share a headline or a post text, or say nearly the same, such as for two towns. Their numbers are added up, and the row says how each of these ads does by itself, so you see how the words did across several pictures. If some words differ, the row names them, such as “$200” instead of “$20”. Then look at those ads on their own, because the result may come from the other offer.

### Check a new ad

Do this before you publish. Say “Check my new ad”, and give your assistant the picture, the headline and the post text. Or [drop it on the page](#drop-a-new-ad-on-the-page). The page answers six questions, in this order:

| Question | Where the answer comes from |
|---|---|
| **Is it really different?** | One of five answers: Close variation, Message variation, Visual refresh, Distinct concept or Insufficient evidence |
| **What is it like?** | The ads that somebody read next to it, and the other new ads you saved |
| **Why?** | The reader’s own words, and what the files and labels show |
| **What to change, what to keep** | Follows from the answer. If you keep something from an ad, it also says how that ad does by itself |
| **What to test next** | One test, or the next thing to read if it isn’t clear yet |

| Answer | People see first | It promises |
|---|---|---|
| **Close variation** | Nearly the same | The same |
| **Message variation** | Nearly the same | Something else |
| **Visual refresh** | Something new | The same |
| **Distinct concept** | Something new | Something else |
| **Insufficient evidence** | Nobody read the two closely enough, or the reading left it open | |

**Only a reading decides.** Labels, words and a comparison of the files find the ads to read. They can’t tell if two ads promise the same, so they never give one of the four answers. There is one exception: the same picture file with the same words is a close variation, and nobody has to read that. If the two share only one of several cards, or the same cards in another order, somebody has to read them. If a longer post text is all that changed, people still see the same opening, so it doesn’t become a new concept.

**What a reader left open stays open.** Someone saw the two openings and couldn’t tell if the promise is the same, or two readers disagree? Then a reading of the whole ads doesn’t fill that in. And as long as an ad with the same start, a shared card, the same photo or nearly the same words waits for a reader, the kit doesn’t call the new one a distinct concept. That also goes for the ads that somebody who saw all your pictures named as the closest. It names that ad instead. If the labels say that other ads have the same message, it asks for up to three of them too. If a fresh look doesn’t help either, the pair can stay open. The kit doesn’t ask for the same reading again.

**A picture without words leaves nothing open.** A photo shows no promise by itself, and the reader can say so. Then the look decides what people meet first, and the whole ads say if the promise is the same. A new promise counts as new only if the new ad shows it at once. Is it only in the post text? Then an ad with a familiar picture is a close variation, and one with a new picture stays open until the picture shows the promise too.

**Two readings that don’t agree stay open.** If one reader saw the same photo in both ads and another says that they look different, that pair is open. Two readers then fill in the form of [the openings](opening.md#save-a-workspace-comparison), each without the answer of the other, and both are saved together. If both say that the two look different, that counts. If the same photo was named by mistake, save the reading of the sheets again without it. It’s the same with the sound of a video. If a reading with the sound and one without it don’t agree on how close two ads are, the pair stays open.

**An answer about a pair is only about that pair.** “Close variation”, “Message variation” and “Visual refresh” name the ad they are about. Only “Distinct concept” is about all your ads, so somebody has to read at least one of your loaded ads for it. Whoever looked at all your pictures also has to say which ones come closest, or the answer stays open. If nobody looked at them yet, the answer is only about the ads that were read, and the card names that look as the next step. Another new ad alone isn’t enough. The kit needs three ads read before it calls an ad new whose labels are open, because those labels can’t find the ads with the same message. It’s the same if most of the ads that ran have no clear labels. Under the answer, each ad that somebody read has a line of its own. If a line still waits for something, such as a promise that only the post text makes, it says what for.

**Your assistant reads in three steps.**

1. It looks at all your pictures once. `check-ad new-001 --look-at-all` puts them on numbered sheets, without names or results. A video is there too once it has stills. The assistant says which pictures show the same photo, which have the same layout, and which one to three come closest as a whole, such as the same collection in another room. Ads that use the very same picture file are named above the sheets and need no look. The answer comes back with `--looked FILE`, and the page says how many of your pictures were looked at. If there are several sheets, you can save one after the other. The answers add up, and the kit names the sheets that are still open.
2. It reads the closest ads next to yours, one at a time, with `compare-ads new-001 ad-007`. The ones it named come first. If nobody can read one of them, such as an ad whose pictures Meta mixes, the kit says so and goes on with the next one. An ad that you edited is read in its newest version. The kit adds ads that seem to show [the same photo](#one-photo-in-two-ads), and ads that share words with yours that few others have, such as the name of a product. It doesn’t get labels, costs or results. `--review FILE --remember` keeps the reading. Without `--remember` nothing is saved.
3. If the whole ads promise different things, it also reads [only the openings](opening.md). That settles if people notice it at once. Once that is settled, the other ads with another look and another promise need no reading of their openings, unless something about them looks close. A reading without the openings stays as it is. The kit doesn’t guess the missing part.

The page says how many of your ads were read, and names the next one to read. Each new answer is kept with its date, its reason and the next test. If the ad, the other ad or a picture changes, an old reading no longer counts.

**Several new ads at once.** The kit also compares them with each other, and says how many ideas they are once every pair was read.

#### One photo in two ads

Many new ads use a photo that already ran, in another cut, mirrored, in other colors, with other words or in another design. The kit looks for most of each picture inside the others, and names an ad that “seems to show the same photo”. Somebody then reads the two before the new ad counts as new. It works for the cards of a carousel too, and for the first still of a video once it has stills.

It’s a hint and never an answer. In a trial with 36 pictures of real ads, it found 94 of 100 such copies. Among about 9,800 pairs of different photos, it named 3. It misses a picture with few things in it, such as a product on a white background that was cut a lot, and a photo that lies under large boxes of words in both ads. So your assistant still looks at all your pictures. The number of different pictures in **Variety check** doesn’t use this search.

**Many ads with one design.** A busy pattern or one set can look like the same photo, although each ad shows another product. If more than three of your ads seem to share it, that is your design. Then the kit says so, and three readings of them are enough, starting with the ones whose words come closest.

### Drop a new ad on the page

Say “Open My ads to drop a new ad”, or run this and leave it open:

```sh
python kit.py --workspace private/my-brand desk
```

**Check a new ad** then has a place for the pictures or a video, the words and the place it runs. Put the cards of a carousel in order with **Earlier** and **Later**. It runs the same check as `check-ad`. Then it says what your assistant does next, such as “Go on with new-001”. You can also change the words of a saved draft or replace its picture.

The page runs on your computer only and has a new secret address each time. It can’t delete anything or ask a provider. It stops after an hour without a visit, or with Ctrl+C. The saved page `ads/index.html` still works without it, but it can’t take files.

#### The first look

Before anybody reads, the kit compares the files, the words and the labels with every ad you loaded. This first look is under the six answers, with the closest ads and what they cost:

| First look | What it means |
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
| **New message. The look wasn’t compared** | It’s a video file you don’t have yet. Whether it looks new is for somebody to see. |
| **Not clear yet** | The new ad doesn’t show which question it answers, or fewer than half of your loaded ads could be checked and none of them says or asks the same. |

The Variety page groups ads by customer question and audience. A group may contain several distinct promises. A new angle alone cannot establish a new message. Matching words can hide a change in eligibility or price.

**Check a new ad** names each reference and compares four things. Expand the evidence to see why it matched. The closest visual and closest message can be different ads.

| Check | What to look for |
|---|---|
| Look | If the picture itself is new, and apart from that, if the design looks alike |
| Offer | Actual incentive and conditions, including differences within a single offer type |
| Proof | Whether the evidence changed, such as a demonstration replacing a claim |
| Audience | Who the ad addresses and whether that is clear on both sides |

**What the answer covers.** Files and words can show a repeat without any label. They don’t show if both ads promise the same. So the answer counts the message and the offer apart, and says if nobody compared them. Then it gives you the command that lists what to label. A copy is still named at once.

#### What people see first

A carousel starts with one card, and a video with three seconds. Say “Read my new ad in order”. Your assistant goes through it step by step, and the page shows what it saw next to each picture.

- **A carousel, card by card.** What does each card add? Does card 1 alone give a reason to swipe, and does a later card keep what it promises? Where do the offer and the proof first appear? Does a card repeat the one before?
- **The first 3 seconds of a video.** The kit makes stills at 0, 0.5, 1, 2 and 3 seconds and one sheet of the whole video. This needs [ffmpeg](https://ffmpeg.org/download.html) on your computer. Without it, somebody can watch the video and [save what they saw](opening.md#save-a-workspace-comparison). Once a video has stills, My ads shows one of them as its picture.
- **The same start.** If another ad starts with the same picture, or another video shows the same stills, the page names it. That’s a reason to look at both, not an answer. The same start can have another ending, and it can also be one video saved again.
- **The spoken words.** Give the kit a transcript with times: an `.srt` or `.vtt` file, or a `.txt` file with lines such as `0:02 Make your own bowl`. The page shows what people hear in the first 3 seconds, and if the start also works with the sound off. The kit doesn’t listen to the video, so it can’t check the words against the sound. If one line goes on long after the start, nobody knows which of its words people hear first, and the page says that. If the times run past the end of the video, it asks if the file belongs to another one.

You get one thing to test next, such as “Move the proof from card 4 to card 2”. That’s your assistant’s suggestion, and nobody checked what it saw.

**What nobody saw or heard is named**, such as “Nobody listened to this video”. As long as such a part is open, the kit doesn’t call the ad a distinct concept. Stills never show movement, cuts or sound.

The answer belongs to exactly these files in this order. If you swap two cards, it asks for a new reading. Stills, words and answers stay in `ads/in-order` in your workspace. They go when no ad uses the files any more.

The detailed test view lists which words or pictures changed. With `--testing picture`, a different file calls for a check. Compare the subjects, prices and words inside both pictures before deciding what the test isolates. Missing evidence stays unknown. These comparisons cannot predict delivery or reveal a platform's internal classification.

**It’s only a test if the rest holds still.** With `--testing`, the kit looks for the ad that fits best as the other half. Everything else has to be the same: the picture, the other words and the place. For a test, a capital or a sign in the text counts as a change too. The other ad also has to run now with the words and picture you compare, and not be one where Meta swaps them. What nobody said doesn’t count as a yes: if the kit doesn’t know whether the other ad runs, where one of them runs or which button it has, it doesn’t call them a test. If one of these fails, the answer says which. The kit doesn’t look for the other half among your other new ads.

**Where it runs counts.** If your workspace has several places, say which one with `--market`. Then the answer is about your ads there, and an ad that ran somewhere else is only named. Without it, the answer covers all of them, and a repeat comes with a note about that. For now the kit takes your word for the place. It can’t see if the same people get both ads.

**Two drafts can share a picture without sharing a message.** Check the first line for the other draft’s name. “Same picture” means the files match. “Nearly the same picture” means the images look very close. A shared layout alone does not trigger this warning. Compare what each draft promises before counting a new concept. The separate answer about loaded ads covers only the ads you imported.

Both drafts show the match. Drafts assigned to different markets are kept separate. If the words alone match, a note says so.

**The answer is always today’s.** It’s worked out again each time you load ads or labels. If your last check said something else, the page shows that with its date. It compares with all the ads you uploaded, also those that don’t run now, and says for each close one if it runs.

**It’s about your own ads, not a score from Meta.** Meta [advises ads that really differ](https://www.facebook.com/business/news/demystifying-creative-diversification), but it doesn’t publish how it decides that two ads are alike. So nobody can promise that Meta will see yours as different. And different doesn’t mean better. A test shows that.

What it can’t see:

- **Videos.** It knows if it’s the same file, and with [stills](#what-people-see-first) also if two start with the same pictures. Whether two videos feel alike is for you to see.
- **Another shape.** It finds most square and tall versions of one picture. Ads made from the same template can look like another size too, so it says “may” and you look.
- **Ads you didn’t load.** It only knows the ones in My ads.

#### Offers and claims

The check also reads the words of your new ad for prices, discounts, deadlines, superlatives and promises. Next to each one it shows the exact sentence and one of three answers:

- **Approved words.** An approved claim in your brand file has exactly these words, and its proof hasn’t run out. The answer names it.
- **Ask for a source.** No approved claim has these words. If one is close, the answer says what is left out or why it doesn’t count.
- **Against a brand rule.** You said that no ad may use this word, or the button isn’t one of yours.

It also shows a date or a season that is over, an offer that differs from the one in the closest ad, and a star or an amount that may lack its condition. Without approved claims you get no list. Then the answer names the words that need a proof, and says how to add approved claims.

The kit finds exact words, and it knows the usual English ones, not all of them. In German, French, Spanish, Italian, Portuguese, Dutch and Turkish it knows the usual words for a saving, a gift and a last day, such as “Rabatt”, “gratuit” or “indirim”. Prices and percentages written with digits count in every language, and C$20 isn’t $20. A word your brand never says also counts with an ending, so “cure” finds “cures”, but not “secure”. What the picture or a sentence says between the lines is a question for your assistant and for you. The kit never says that a claim is true or that a law or Meta allows it.

<details>
<summary>The commands behind it</summary>

```sh
python kit.py --workspace private/my-brand check-ad private/new.png --headline "…" --text "…" --permission yes
python kit.py --workspace private/my-brand check-ad new-001 --labels private/new-labels.json --assistant claude
python kit.py --workspace private/my-brand check-ad new-001 private/new-2.png
python kit.py --workspace private/my-brand check-ad new-001 --market harbour --testing headline
python kit.py --workspace private/my-brand check-ad new-001 --to-label
python kit.py --workspace private/my-brand check-ad new-001 --in-order
python kit.py --workspace private/my-brand check-ad new-001 --transcript private/words.srt
python kit.py --workspace private/my-brand check-ad new-001 --seen private/seen.json
python kit.py --workspace private/my-brand check-ad
python kit.py --workspace private/my-brand check-ad --remove new-001
```

The first one compares the picture and the words, and lists what to label. The second one saves the labels and gives the answer. The third one checks a changed picture. The fourth one says where the ad runs and the one thing you test: `picture`, `headline`, `text`, `button`, or `none` to take it back. The fifth one lists what to label, also if the ad has an answer from its picture and words. `--in-order` lists the cards, or makes the stills of a video. `--transcript` saves the spoken words, and `--seen` what the assistant saw. Each of the three is a command of its own, and they also take an ad you loaded, such as `ad-002`. Without a picture, it lists your new ads. Several pictures are the cards of one carousel, in order. The kit compares every card. Write `none` if there’s no headline or post text. `--permission yes` means that you may use the picture, so the assistant may look at it and the page may show it.

</details>

### Compare the ads directly

A photo and a walkthrough can both sell the same class. A shared layout can also carry two different promises. Say “Compare these ads” to your assistant. It checks the actual words and creative files separately from the group labels.

```sh
python kit.py --workspace private/my-brand compare-ads new-001 ad-002
python kit.py --workspace private/my-brand compare-ads new-001 ad-002 --review private/pair.json
```

Use two saved draft or ad version IDs. The first command lists the authorized local media and copy, plus the requested response shape. It leaves out labels, spend and results. The assistant reads the assets and saves its response locally. Each side needs an exact quote from that field or a visible detail tied to a card or video interval. The second command validates the ordered pair, source files, quotes and part numbers. A change to the material requires a fresh review.

- **Promise.** Compare what the customer would get. Gaining access to a class differs from learning a skill in that class. The button alone cannot decide this. A change in format or persuasion style alone cannot establish a new outcome.
- **Template.** Compare layout and hierarchy. The local image check looks for repeated graphic regions even with different photos. A shared colour or logo is weak evidence. The reply says in `layout_check` if it found one, found none, or didn’t check, and why not. Video sequences and busy backgrounds still need a direct read.
- **Decision.** The assistant supplies an interpretation. If it conflicts with a clear tag verdict, the result stays open. Inspect the two offers and their conditions separately. No labels, budgets, saved ad decisions or live settings change.

#### Three to five ads in one folder

For a first look you need no workspace, no topics and no results. Put 3 to 5 PNG pictures in a folder, with a file `copy.csv` that has the columns `file`, `headline`, `primary` and `button`. Then say “Compare these ads. Which promise repeats? What really changed? Give me one thing worth testing next.”

```sh
python kit.py compare-ads private/my-pictures --permission yes
python kit.py compare-ads private/my-pictures --permission yes --review private/reading.json
```

`--permission yes` means that you may use every picture in the folder. The assistant opens them, which sends them to the company behind it. The kit itself sends nothing and writes nothing into the folder.

The first command says what the files show about each pair: which picture and words differ, and if that could be a clean test. Only one changed text next to the same picture can be one. A new picture file can change several things at once. The second one checks the assistant’s reading. Every quote has to be in its ad, and the reading has to be about these exact files. When a phrase occurs in different sentences, include enough of the original punctuation and wording to identify the right one. A suggested change needs a known start and a visible difference. Then it gives a short answer: one promise that repeats, one that differs, and one next test, or none if nothing supports one. What the assistant saw and suggests is marked as not checked. Its reasons are kept apart, under `commentary`. Add `--output FILE` to save the short answer outside of the folder.

- **An empty cell isn’t known.** Write `none` if the ad has no headline, text or button. A next test can’t change something nobody knows.
- **A quote has to be clear.** If the same words stand in two sentences, the kit asks for a longer quote, because one can say yes and the other no.
- **No row, no comparison.** If a file is missing, has a second row or got another name, the kit names the row and stops.
- **It keeps nothing.** These ads don’t become part of My ads, and without results nobody can say which one works better.

After labelling a draft, `check-ad` can suggest up to three direct comparisons. It considers shared wording, similar designs, existing matches and common themes. The first pass is a shortlist, and the answer says how many of your ads it has. You can compare another pair explicitly. A replacement file needs its own media permission. The kit never calls a model or uploads an ad for these commands. Your assistant may process the files you open.

### Briefs

Say “Suggest my next briefs”. Your assistant reads your groups, what works well, what moved and what nobody tried. Then it writes three to five ideas. Each one names its question, audience, hook and format, what people see, the ads it’s based on, and the facts to check first. Labels help to find ideas, but they decide nothing: two different promises can have the same labels, and so can two openings you want to test on purpose. The kit saves both and names the ads next to them. The kit flags repeats by comparing the message, what people see and the format. A new title, label, capitalization or space beside a currency or percent sign leaves the same brief. A comma or an emoji may change the meaning, so compare those versions yourself. If an ad you ran has the same labels, look at both yourself. Ads without labels are named too. A brief also keeps how many ads had clear labels when it was written, such as 10 of 12. “Not seen in your ads yet” is about those ten.

**The best reason comes first.** An idea that builds on something that works for you stands above one that no ad of yours has tried. Then comes what your customers say, and last what another brand does. The kit checks the first one: your assistant can’t say that something works if your numbers don’t show it. It takes an ad that works well, or a label that is worth a test. The brief names which one, with the numbers.

**Each brief has a finish line.** It says which number the idea should move, when to look at it, what is good, and what to change first if it fails. The kit works out these numbers from your own ads and keeps them with the brief. So you can’t move the line after you see the result. It asks for eight days, and for the spend that about ten results cost. Between good and not good, wait or test again, because with few results luck can decide. If you have only one or two ads like it, the number is a hint, and the brief says so.

- **A cost belongs to one result.** The brief keeps which result it counted, the rule, the currency and the amount. If you count another one later, the brief warns you and changes nothing.
- **A click target needs one goal.** People click for other reasons in a sales campaign than in one for visits. So the kit refuses a click target from ads with different goals.
- **There is no target for the middle of a video.** Plays at 3 seconds and at the middle are two counts, not one group of people. A brief from before that has such a target says so now. Judge that ad by its clicks or results.

Then you choose.

**Sharing a brief is on hold.** The kit makes no file and no text for your designer for now. A brief can say something about your account in many ways, such as “our best ad cost $9”, and no check caught all of them. So the page shows a chosen brief to you alone. Tell your designer in your own words what to make, and don’t send My ads or a copy of the brief.

An idea from your assistant isn’t an approval. So the brief lists only what you gave under **What you approved so far**. Tell your assistant what you approve, and it saves that with `--approve`:

```json
{"brief-001": {"headline": "Give an afternoon with clay.", "offer": "A gift card for $45", "pictures": ["ad-001"]}}
```

You can approve `headline`, `text`, `button`, `offer`, `proof`, `keep`, `change`, `next`, `question`, `audience` and up to three `pictures` from your own ads. The brief shows exactly these words and pictures to you. A picture is only shown if you may use it and its saved file is still the one you approved.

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

For videos, you can add how often they were played at five points, by Meta’s own names: `3-second video plays` and `Video plays at 25%`, `50%`, `75%` and `100%`. The API brings them by itself. Whether Meta’s connector gives them isn’t known.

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
| **Other pictures for stories and other places** | It’s one ad, however many shapes it has. My ads shows the feed picture and lists the others. If one clearly isn’t the same picture in another shape, nobody can tell which one people saw, so the ad isn’t compared. The assistant asks once if they’re versions of the same ad idea. If you say yes, the kit compares it, and remembers that until a picture changes. If the kit isn’t sure, it says so and shows them all. Whoever labels that ad or looks at all your pictures is told to open the others too, because no label covers them. |
| **Other words in stories or other places** | Write `by placement`. The ad shows in My ads and its spend counts, but it isn’t compared. |
| **Carousel** | It needs every card, in order. Labels use the post text and the ad’s own headline. |
| **Video** | It needs the MP4. A still never stands in for it. |
| **Meta picks which words or pictures go together** | Write `mixed`. The ad shows in My ads and its spend counts, but it isn’t compared. Nobody can tell which mix people saw. |
| **Words from your product catalog** | If all of a headline or post text is a field such as `{{product.name}}`, Meta fills it in for each person, and your files don’t have those words. The kit says so, treats that part as empty and goes by the picture and the other words. So two such ads don’t count as ads with the same words. |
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
