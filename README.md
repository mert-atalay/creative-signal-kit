<p align="center">
  <img src="docs/wordmark.svg" width="400" alt="Creative Signal Kit">
</p>

# See what your Meta ads say, and what to make next.

Say “Load my ads” to Claude Code or Codex. Creative Signal Kit puts your ads on one page with their pictures, words and results. Your assistant labels what each ad says and how it looks, and the page groups them by theme, hook, audience and more. Each group says if it works well, costs more, or if it’s too early to say. Then the page shows where your ads are too alike and suggests briefs for new ones. You choose which to make.

<h2 align="center"><a href="https://mert-atalay.github.io/creative-signal-kit/">Try the live demo →</a></h2>
<p align="center">Fictional ads and results. No installation, account or API key required.</p>

![My ads for a made-up pottery studio. The menu on the left opens the overview, the message themes, the hooks, one group, the variety check and the briefs.](docs/walkthrough.gif)

| In the menu | What you find there |
|---|---|
| **Themes, questions, audiences** | What your ads say and to whom, with the spend, results and cost of each group |
| **Hooks, headlines, formats** | What makes someone stop, how the ads look, and what you haven’t tried yet |
| **What moved** | Ads that are new, growing, dropping or stopped, and where cost and spend don’t fit together |
| **Variety check** | Ads that look or say almost the same, and a table of which questions and audiences have no ad yet |
| **Briefs** | Ideas for new ads, each based on ads you ran. Nothing gets made before you choose |

[Open this example yourself](https://mert-atalay.github.io/creative-signal-kit/my-ads.html), or [read how it works](docs/many-ads.md).

## What you need

| You want to | You need | API key? |
|---|---|---|
| [See all your Meta ads in groups](docs/many-ads.md) | A Meta ad account, the kit on your computer, and a coding assistant such as Claude Code or Codex | No, or a Meta token |
| [Check if a winner is real](https://mert-atalay.github.io/creative-signal-kit/#check) | Spend and leads for two ads | No |
| [See what’s in an ad](https://mert-atalay.github.io/creative-signal-kit/#own-ad) | The ad’s picture, and an AI chat that takes pictures, such as Claude or ChatGPT | No |
| [Compare your ads side by side](docs/first-campaign.md) | Your ads’ pictures and words, a CSV of their daily results, and the kit on your computer | No |
| [Label many ads](docs/vision.md#four-ways-to-run-it) | Your ads’ pictures and words, the kit on your computer, and a coding assistant such as Claude Code or Codex | No |

You can also use one of the [five core Markdown skills](skills/README.md#five-core-skills) in a chat, or [download all five](https://mert-atalay.github.io/creative-signal-kit/five-skills.zip). To set up the kit, ask [Claude Code or Codex](docs/agent-quickstart.md) or [install it yourself](docs/commands.md#install-the-cli).

**Two ways to get your ads from Meta.** In Claude Code you can take a quick look with Meta’s official connector (MCP): the 20 ads that spent the most, for 7 days. Your plan has to allow custom connectors, and not every ad account has it yet. Your own Meta developer access loads every ad for 30 days and also works in Codex. You save a token once in a private file on your computer. The connector was tried on a real ad account. The other way was only tested with simulated replies so far. [See each way and its limits](docs/meta.md).

## Why variety?

Meta’s ad system first [picks which ads could fit a person](https://engineering.fb.com/2024/12/02/production-engineering/meta-andromeda-advantage-automation-next-gen-personalized-ads-retrieval-engine/), and only then ranks them. That first step is called Andromeda. Ads that are really different give it more to pick from. The kit helps you plan them: another reason to care, or a reason that works shown in another way. It can’t see how Meta groups your ads, and it has no Meta score. [What Meta says, and what it doesn’t](docs/andromeda.md)

## Before you call an ad the winner

| What you see first | What changes the decision |
|---|---|
| **Clicks vs. qualified inquiries** · Outbound click rates are nearly tied at 1.76% and 1.74%. | The close-up costs **28% less per qualified inquiry**, USD 8.53 versus USD 11.91. |
| **A real gap vs. luck** · 28% less looks like a clear winner. | It’s too early to say. Two identical ads would show a gap that big about **8 times in 100**. The share that qualified, 67% versus 48%, is the safer difference. Luck does that less than 1 time in 100. |
| **Combined vs. by campaign** · The whole-bag ad looks cheaper overall, USD 13.77 versus USD 16.15. | The close-up costs less in **both** campaigns, USD 21.00 versus USD 33.60 and USD 8.40 versus USD 12.00. Most of the whole bag’s budget went to returning visitors, who cost less to win. |

Two separate made-up [worked examples](docs/case.md), 13–26 April 2026, reported through 2 May. [Check your own two ads](https://mert-atalay.github.io/creative-signal-kit/#check) in the browser, or open the [campaign breakdown](https://mert-atalay.github.io/creative-signal-kit/board/groups.html).

## What did the AI see, and where?

The numbers tell you which ad did better, but not what was in it. The vision agent looks at one ad at a time and never sees the results. Every label points to the spot it came from, so you can check it.

[![A bike ad with boxes around the bag and the hand on the handlebar, next to the labels the vision agent gave it. Two of the labels are marked Not sure.](docs/vision-agent.png)](https://mert-atalay.github.io/creative-signal-kit/#vision)

The ad is made up. The labels and quotes are from [a real AI reply](examples/vision/bike.json) on 22 December 2026. It gave 13 labels and wasn’t sure about 4, so the kit leaves those 4 out until a person checks them. An AI can be sure and still be wrong, so look at the spot and decide if you agree.

To try it on your own ad, paste [this prompt](examples/vision/prompt.txt) into an AI chat that takes pictures and attach the ad. No API key needed. To keep the labels, use [the prompt in the kit’s two-ad form](docs/vision.md#bring-a-chats-answer-into-the-kit) and paste the answer back. The form checks the quotes against your ad and leaves out what the chat wasn’t sure about.

## Ask your assistant

Open this project in your assistant or install the plugin. Paste the following into a fresh conversation.

> Load my ads

After that, say “Label my ads”, and then “Suggest my next briefs”. To look around first, paste this instead.

> Start Creative Signal Kit with the fictional bag ads. Show me how the decision changes when we count qualified inquiries. Check each campaign separately. Give me one test for the next brief and explain what to hold constant.

## Run locally

On this page, click the green **Code** button, then **Download ZIP**. Extract it and open `examples/index.html` to explore offline. To run the commands below from that folder, first install [uv](https://docs.astral.sh/uv/getting-started/installation/), a free tool that sets up Python for you.

```sh
uv run --locked kit.py launch
uv run --locked kit.py --help
```

In the guides and on the kit’s pages, type `uv run --locked kit.py` in place of `python kit.py`.

Use the [CSV wizard](docs/import-wizard.md) to map delivery to the exact versions that ran. The [learning dashboard](docs/learning.md) shows why an example qualifies, which sources informed the next draft and when the evidence needs review.

## What the kit can tell you

- **Group.** See which themes, hooks and audiences get your spend and what each one brings in. Groups ran in different places and at different times, so a lower cost is a hint for a test. Establishing cause takes a controlled study.
- **Label.** The vision agent labels what each ad shows and points to the part of the picture or text that supports it. It says “unclear” when it can’t tell. Use the assistant you already have, or bring your own agent, such as one you host in Google Cloud. [How it works](docs/vision.md)
- **Brief.** Your assistant suggests ads that say something new or show it in a new way. You choose. Making the picture with AI is [in development](docs/create-ad.md) and off by default.
- **Remember.** A person records the outcome of a test. A later brief can reuse that decision with its evidence.
- **Stay in control.** Your files stay on your computer unless you choose to share them. Your assistant’s provider sees the pictures and words it labels. The kit never sends those labels to Meta, and it doesn’t buy or publish ads. The Gemini route is tested with simulated replies.

## Who made this

Designed and directed by [Yigit Mert Atalay](https://mertatalay.com). The [tests](tests) run on every change.

[All guides, optional modules and experiments](docs/index.md) · [Privacy](SECURITY.md) · [MIT licence](LICENSE)
