<p align="center"><img src="docs/wordmark.svg" width="400" alt="Creative Signal Kit"></p>

# See what your Meta ads say, and what to make next.

**Which bag ad deserves another test?** In our [fictional example](docs/case.md), the full bag and the close-up drew almost identical click rates, 1.76% and 1.74%. A qualified inquiry cost USD 11.91 for the full bag and USD 8.53 for the close-up. That’s **28% less** in this sample, but it’s too early to call a winner. Try changing just the close-up’s headline next.

Creative Signal Kit helps you compare ads before launch, see which messages brought qualified inquiries and use those results in your next brief.

<h2 align="center"><a href="https://mert-atalay.github.io/creative-signal-kit/">Try the live demo →</a></h2>
<p align="center">Fictional ads and results. No installation, account or API key required.</p>

## Choose how to review two ads

- **[Easy](docs/levels.md#easy)** · Start here. Give Claude Code or Codex two PNGs and their copy. Ask what looks different, what each ad promises and what to test. No extra model key needed. [Try the offline example](#run-locally) with prepared readings.
- **[Advanced](docs/levels.md#advanced)** · For repeated comparisons, use your own US Vertex AI project to tag ads and find similar work. Check permissions and set a spending limit first.

Already running ads? Open the project in [Claude Code or Codex](docs/agent-quickstart.md) and say **“Load my ads”**. Once your ads are labelled, say **“Check my new ad”** and give it the draft image, headline and post text.

![My ads for a made-up pottery studio. The menu on the left opens the overview, the message themes, one group, what to change first in one ad, the new ads week by week, which message works with which look, a new ad that was checked, and the briefs.](docs/walkthrough.gif)

## What you need

| You want to | You need | API key? |
|---|---|---|
| [See all your Meta ads in groups](docs/many-ads.md) | A Meta ad account, the kit on your computer, and a coding assistant such as Claude Code or Codex | No, or a Meta token |
| [Check a new ad before you publish it](docs/many-ads.md#check-a-new-ad) | The ad’s picture and words, and your loaded ads with labels | No |
| [Check if a winner is real](https://mert-atalay.github.io/creative-signal-kit/#check) | Spend and leads for two ads | No |
| [See what’s in an ad](https://mert-atalay.github.io/creative-signal-kit/#own-ad) | The ad’s picture, and an AI chat that takes pictures, such as Claude or ChatGPT | No |
| [Compare your ads side by side](docs/first-campaign.md) | Your ads’ pictures and words, a CSV of their daily results, and the kit on your computer | No |
| [Label many ads](docs/vision.md#four-ways-to-run-it) | Your ads’ pictures and words, the kit on your computer, and a coding assistant or [your own vision agent](#two-ways-to-label-your-ads) | No, or a Gemini key |

You can also use one of the [five core Markdown skills](skills/README.md#five-core-skills) in a chat, or [download all five](https://mert-atalay.github.io/creative-signal-kit/five-skills.zip). To set up the kit, ask [Claude Code or Codex](docs/agent-quickstart.md) or [install it yourself](docs/commands.md#install-the-cli).

**Two ways to get your ads from Meta.** In Claude Code you can take a quick look with Meta’s official connector (MCP): the 20 ads that spent the most, for 7 days. Your plan has to allow custom connectors, and not every ad account has it yet. Your own Meta developer access loads every ad for 30 days and also works in Codex. You save a token once in a private file on your computer. The connector was tried on a real ad account. The other way was only tested with simulated replies so far. [See each way and its limits](docs/meta.md).

## Two ways to label your ads

Bulk labels in **My ads** use a separate setting. Choose your assistant for **Easy**, or a Gemini API key or hosted vision agent for **Advanced**. [See the full board](https://mert-atalay.github.io/creative-signal-kit/my-ads.html).

In **My ads**, inspect the evidence for each label, flag reader disagreements and see when an ad actually ran. [Check a new ad](docs/many-ads.md) explains changes in the look, offer, proof and audience for each match. The optional [Gemini route](docs/gemini.md) separates confirmed absence from missing evidence. A discount can still be a [creative cue](docs/vision.md#amount-evidence) while a missing minimum keeps it out of offer results. [Gemini Decision 2](docs/decision-offers.md) is an optional second opinion for one still. If a term is unresolved, [read the relevant lines again](docs/offer-reread.md). In My ads, [compare the audience, message, invitation and incentive](docs/message-review.md), then check the timing cue against the delivery calendar.

## Why variety?

Meta’s ad system first [picks which ads could fit a person](https://engineering.fb.com/2024/12/02/production-engineering/meta-andromeda-advantage-automation-next-gen-personalized-ads-retrieval-engine/), and only then ranks them. That first step is called Andromeda. Ads that are really different give it more to pick from. The kit helps you plan them: another reason to care, or a reason that works shown in another way. It can’t see how Meta groups your ads, and it has no Meta score. When it calls a new ad different, it means different from your own ads. [What Meta says, and what it doesn’t](docs/andromeda.md)

## Before you call an ad the winner

The [fictional bag ads](docs/case.md) ran 13–26 April 2026, with results through 2 May. If their true cost per qualified inquiry were equal, a gap this big would still appear about **8 times in 100**. The clearer difference is the share of inquiries that qualified, 67% for the close-up and 48% for the full bag. [Check your own two ads](https://mert-atalay.github.io/creative-signal-kit/#check).

In a [separate campaign breakdown](https://mert-atalay.github.io/creative-signal-kit/board/groups.html), the full bag looks cheaper overall, USD 13.77 versus USD 16.15. Yet the close-up costs less in both campaigns. Most of the full bag’s spend went to returning visitors, who cost less to win.

## What did the AI see, and where?

The numbers tell you which ad did better, but not what was in it. The vision agent looks at one ad at a time and never sees the results. Every label points to the spot it came from, so you can check it.

[![A bike ad with boxes around the bag and the hand on the handlebar, next to the labels the vision agent gave it. Two of the labels are marked Not sure.](docs/vision-agent.png)](https://mert-atalay.github.io/creative-signal-kit/#vision)

The ad is made up. The labels and quotes are from [a real AI reply](examples/vision/bike.json) on 22 December 2026. It gave 13 labels and wasn’t sure about 4, so the kit leaves those 4 out until a person checks them. An AI can be sure and still be wrong, so look at the spot and decide if you agree. To try it on your own ad, paste [this prompt](examples/vision/prompt.txt) into an AI chat that takes pictures and attach the ad. No API key needed. To keep the labels, use [the prompt in the kit’s two-ad form](docs/vision.md#bring-a-chats-answer-into-the-kit) and paste the answer back. The form checks the quotes against your ad and leaves out what the chat wasn’t sure about.

## Ask your assistant

Use the [review desk](docs/review-desk.md) to compare [first impressions](docs/opening.md) before seeing the full ad. [Correct the evidence](docs/evidence-context.md) if the reader missed a detail. After loading your ads, say “Label my ads”, then “Suggest my next briefs”. Ask “Which ads should I stop?” or “What changed?” at any time. To separate a new promise from a new layout, [compare two pictures](docs/creative-pair.md) or [check saved ads](docs/many-ads.md#compare-the-ads-directly). After a test, [link its exact ad and results to the brief](docs/brief-results.md). Your next brief can use that history. To look around first, paste this instead.

> Start Creative Signal Kit with the fictional bag ads. Show me how the decision changes when we count qualified inquiries. Check each campaign separately. Give me one test for the next brief and explain what to hold constant.

## Run locally

On this page, click the green **Code** button, then **Download ZIP**. Extract it and open `examples/index.html` to explore offline. To run the kit from that folder, first install [uv](https://docs.astral.sh/uv/getting-started/installation/), a free tool that sets up Python for you. In the guides and on the kit’s pages, type `uv run --locked kit.py` in place of `python kit.py`.

```sh
uv run --locked kit.py launch
uv run --locked python tools/review_walkthrough.py private/walkthrough
```

## For teams

[Choose a preference in onboarding](docs/onboarding.md) or [keep a review queue ready](docs/always-on.md#keep-the-queue-ready). An idle queue makes no model calls. For a larger set, [review each opening separately](docs/evidence-first.md) or [check individual fields](docs/tag-batch.md#inspect-independent-fields).

<details>
<summary>Optional test suggestions and team setup</summary>

Your [existing assistant](docs/agent-advice.md) can suggest a next test from a saved review. For selected Advanced jobs, [install and check Hermes](docs/always-on.md) to add an automatic suggestion. This optional [Agentic setting](docs/levels.md#agentic) leaves the original comparison intact, even if the suggestion fails.

Reopen the [original and current evidence](docs/review-desk.md#what-is-sent-and-kept). Check [held amounts and measured usage](docs/settlement.md) separately. The optional [hosted worker](docs/hosted.md) has an offline demonstration. It remains a pilot. Read the [recovery and upgrade notes](docs/hosted.md#checkpoint-compatibility) before deploying it privately.

</details>

## What it can’t tell you

- **Why an ad did better.** Groups ran in different places and at different times, so a lower cost is a hint for a test. Establishing cause takes a controlled study. A new ad that’s different isn’t always better.
- **How Meta sees your ads.** Meta doesn’t publish how it decides that two ads are alike, so nobody can promise it will see yours as different.
- **What to publish.** You choose the briefs, and a person records what a test showed. Making the picture with AI is [in development](docs/create-ad.md) and off by default.

**Your files stay on your computer** unless you choose to share them. The company behind your assistant or agent sees the pictures and words it labels. The kit never sends those labels to Meta, and it doesn’t buy or publish ads.

## Who made this

Designed and directed by [Yigit Mert Atalay](https://mertatalay.com). The [tests](tests) run on every change. [All guides, optional modules and experiments](docs/index.md) · [Privacy](SECURITY.md) · [MIT licence](LICENSE)
