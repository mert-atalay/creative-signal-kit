<p align="center"><img src="docs/wordmark.svg" width="400" alt="Creative Signal Kit"></p>

# See what your Meta ads say, and what to make next.

**Which bag ad deserves another test?** In our [fictional example](docs/case.md), two ads drew almost the same click rate, 1.76% and 1.74%. But a qualified inquiry cost USD 11.91 with the full bag and USD 8.53 with the close-up. That’s 28% less, and still too early to call a winner. Try changing just the close-up’s headline next.

The kit compares a new ad with your own ads before you publish, says which results are clear and which can be luck, and brings what you learned into the next brief.

<h2 align="center"><a href="https://mert-atalay.github.io/creative-signal-kit/">Try the live demo →</a></h2>
<p align="center">Fictional ads and results. No installation, account or API key required.</p>

## Start with your own ads

You don’t need a terminal. Click the green **Code** button on this page, then **Download ZIP**, and extract it. Open that folder in the Claude Code or Codex app and say **“Start”**. Your assistant installs what’s missing and asks what you want to do.

| Say this | You find out | You need |
|---|---|---|
| **“Compare these ads”** | If 2 to 5 pictures are different ideas, or one idea in new colors | The pictures and their words |
| **“Load my ads”** | How each ad does, and what your ads are about | A Meta ad account, or files from Ads Manager |
| **“Check my new ad”** | If it’s really different, which of your ads it’s like and why, what to change, what to keep and what to test. Also which prices and promises need a source | The draft, in the chat or [dropped on the page](docs/many-ads.md#drop-a-new-ad-on-the-page), and your loaded ads |
| **“What needs a look this week?”** | At most five lines: what changed, one ad to look at, a test that’s due, and what to make | Your loaded ads |
| **“Which ads should I stop?”** | What is clearly too expensive, and what isn’t clear yet | Your loaded ads |
| **“Suggest my next briefs”** | What to make next, with what speaks for it and when it counts as good | Your loaded ads |
| **“Add my brand rules”** | If a draft says something it may not | Your forbidden words and approved promises |

Prefer a chat? Use one of the [five core Markdown skills](skills/README.md#five-core-skills), or [compare two ads in your browser](docs/first-campaign.md).

![My ads for a made-up pottery studio. The menu on the left opens the overview, the message themes, one group, what to change first in one ad, the new ads week by week, which message works with which look, a new ad that was checked, and the briefs.](docs/walkthrough.gif)

**All of this works with [Easy](docs/levels.md#easy)**, where your assistant reads the ads and you need no extra key. **[Advanced](docs/levels.md#advanced)** is for teams that compare ads again and again. AI models in your own Google Cloud project read them, with a spending limit you set and a [queue that stays ready](docs/always-on.md#keep-the-queue-ready). An idle queue makes no model calls.

## What you need

| You want to | You need | API key? |
|---|---|---|
| [See all your Meta ads in groups](docs/many-ads.md) | A Meta ad account, the kit on your computer, and a coding assistant such as Claude Code or Codex | No, or a Meta token |
| [Check a new ad before you publish it](docs/many-ads.md#check-a-new-ad) | The ad’s picture and words, and your loaded ads with labels | No |
| [Check if a winner is real](https://mert-atalay.github.io/creative-signal-kit/#check) | Spend and leads for two ads | No |
| [See what’s in an ad](https://mert-atalay.github.io/creative-signal-kit/#own-ad) | The ad’s picture, and an AI chat that takes pictures, such as Claude or ChatGPT | No |
| [Compare your ads side by side](docs/first-campaign.md) | Your ads’ pictures and words, a CSV of their daily results, and the kit on your computer | No |
| [Label many ads](docs/vision.md#four-ways-to-run-it) | Your ads’ pictures and words, the kit on your computer, and a coding assistant or [your own vision agent](#two-ways-to-label-your-ads) | No, or a Gemini key |

**Two ways to get your ads from Meta.** In Claude Code you can take a quick look with Meta’s official connector (MCP): the 20 ads that spent the most, for 7 days. Your plan has to allow custom connectors, and not every ad account has it yet. Your own Meta developer access loads every ad for 30 days and also works in Codex. You save a token once in a private file on your computer. The connector was tried on a real ad account. The other way was only tested with simulated replies so far. [See each way and its limits](docs/meta.md).

## Two ways to label your ads

Labels say what each ad is about, so the kit can find similar ones. Your assistant can write them, or [your own vision agent](docs/vision.md#four-ways-to-run-it) with a Gemini key or a hosted model. Each label needs a quote or a spot in the picture. An unclear one stays open, and no group uses it. [See the full board](https://mert-atalay.github.io/creative-signal-kit/my-ads.html) · [Measure how often your labels are right](docs/evaluation.md#measure-your-own-labels)

## When is an ad different?

People can see the same photo with a new promise, or the same promise in a new photo. The kit keeps the two apart and gives one of [five answers](docs/many-ads.md#check-a-new-ad): **close variation**, **message variation**, **visual refresh**, **distinct concept** or **insufficient evidence**. Only a reading of both ads decides. A label or a similar file never does.

Meta’s ad system [picks which ads could fit a person](https://engineering.fb.com/2024/12/02/production-engineering/meta-andromeda-advantage-automation-next-gen-personalized-ads-retrieval-engine/) before it ranks them, and ads that really differ give it more to pick from. Meta doesn’t publish how it decides that two ads are alike, so these answers are about your own ads and never a Meta score. If Meta shows [its own signals](docs/meta-signals.md) for your account, you see them next to the kit’s answer. [What Meta says, and what it doesn’t](docs/andromeda.md)

## When is an ad a winner?

An ad “works well” only if its cost is at least 20% better and luck alone would hardly do that. Otherwise the kit says “Not clear yet”, and which way it leans. In the bag example, a gap this big would still appear about **8 times in 100** if both ads were equal. [Check your own two ads](https://mert-atalay.github.io/creative-signal-kit/#check).

A total can also mislead. In a [campaign breakdown](https://mert-atalay.github.io/creative-signal-kit/board/groups.html), the full bag looks cheaper overall, USD 13.77 versus USD 16.15. Yet the close-up costs less in both campaigns.

**Each test teaches the next one.** A chosen brief fixes its goal, days and numbers before the ad runs. Then the kit says worked, missed or not clear. A corrected or withdrawn result changes every brief that used it. [How that works](docs/brief-results.md)

## What did the AI see, and where?

[![A bike ad with boxes around the bag and the hand on the handlebar, next to the labels the vision agent gave it. Two of the labels are marked Not sure.](docs/vision-agent.png)](https://mert-atalay.github.io/creative-signal-kit/#vision)

The ad is made up. The labels and quotes are from [a real AI reply](examples/vision/bike.json) on 22 December 2026. It wasn’t sure about 4 of its 13 labels, so the kit leaves those out until a person checks them. An AI can be sure and still be wrong, so look at the spot yourself. To try it on your own ad, paste [this prompt](examples/vision/prompt.txt) into an AI chat that takes pictures. No API key needed.

## Run locally

To look around offline, open `examples/index.html` from the **Download ZIP** folder. To type the commands yourself, first install [uv](https://docs.astral.sh/uv/getting-started/installation/), a free tool that sets up Python for you. In the guides and on the kit’s pages, type `uv run --locked kit.py` in place of `python kit.py`.

```sh
uv run --locked kit.py start
uv run --locked kit.py launch
```

[All commands](docs/commands.md) · [Connect an app that only reads](docs/connections.md#an-app-without-a-terminal) · [Use it as a plugin](docs/agent-quickstart.md#install-once) · [Set up a brand without ads](docs/onboarding.md)

<details>
<summary>For teams that use Advanced</summary>

A new Advanced setup comes with [Hermes](docs/levels.md#agentic), which suggests a next test after each saved review. If it fails, you keep the review. You can turn it off once, or for one job. Easy users can ask [their own assistant](docs/agent-advice.md) for the same kind of suggestion.

Reopen the [original and current evidence](docs/review-desk.md#what-is-sent-and-kept). Check [held amounts and measured usage](docs/settlement.md). To work with the computer off, there is a private [hosted worker](docs/hosted.md). It has an offline demonstration and was never run in a real cloud project, so treat it as a pilot.

</details>

## What it can’t tell you

- **Why an ad did better.** Groups ran in different places and at different times, so a lower cost is a hint for a test. Establishing cause takes a controlled study. A new ad that’s different isn’t always better.
- **How Meta sees your ads.** Nobody outside Meta can promise it will see yours as different.
- **What to publish.** You choose the briefs, and a person records what a test showed. Making the picture with AI is [in development](docs/create-ad.md) and off by default.

**Your files stay on your computer** unless you choose to share them. The company behind your assistant or agent sees the pictures and words it labels. The kit never sends those labels to Meta, and it doesn’t buy or publish ads.

## Who made this

Designed and directed by [Yigit Mert Atalay](https://mertatalay.com). The [tests](tests) run on every change. [All guides, optional modules and experiments](docs/index.md) · [Privacy](SECURITY.md) · [MIT licence](LICENSE)
