<p align="center">
  <img src="docs/wordmark.svg" width="400" alt="Creative Signal Kit">
</p>

# Stop letting cheap clicks and pooled dashboards pick your next ad.

Two ads can earn almost the same click rate and bring in very different customers. Creative Signal Kit connects each ad version to its results, checks whether a gap could be luck and whether it holds inside each campaign, and brings reviewed lessons into your next brief.

<h2 align="center"><a href="https://mert-atalay.github.io/creative-signal-kit/">Try the live demo →</a></h2>
<p align="center">Fictional ads and results. No installation, account or API key required.</p>

| What you see first | What changes the decision |
|---|---|
| **Clicks vs. qualified inquiries** · Outbound click rates are nearly tied at 1.76% and 1.74%. | The close-up costs **28% less per qualified inquiry**, USD 8.53 versus USD 11.91. |
| **A real gap vs. luck** · 28% less looks like a clear winner. | It’s too early to say. Two identical ads would show a gap that big about **8 times in 100**. The share that qualified, 67% versus 48%, is the safer difference. Luck does that less than 1 time in 100. |
| **Combined vs. by campaign** · The whole-bag ad looks cheaper overall, USD 13.77 versus USD 16.15. | The close-up costs less in **both** campaigns, USD 21.00 versus USD 33.60 and USD 8.40 versus USD 12.00. Most of the whole bag’s budget went to returning visitors, who cost less to win. |

Two separate [worked examples](docs/case.md), 13–26 April 2026, reported through 2 May. The [campaign breakdown](https://mert-atalay.github.io/creative-signal-kit/board/groups.html) lets you check the reversal yourself.

## What you need

| You want to | You need | API key? |
|---|---|---|
| [Check if a winner is real](https://mert-atalay.github.io/creative-signal-kit/#check) | Spend and leads for two ads | No |
| [See what’s in an ad](https://mert-atalay.github.io/creative-signal-kit/#own-ad) | The ad’s picture, and an AI chat that takes pictures, such as Claude or ChatGPT | No |
| [Compare your ads side by side](docs/first-campaign.md) | Your ads’ pictures and words, a CSV of their daily results, and the kit on your computer | No |
| [Label many ads](docs/vision.md#four-ways-to-run-it) | Your ads’ pictures and words, the kit on your computer, and a coding assistant such as Claude Code or Codex | No |

At minimum, you need a browser and the numbers for two ads. Those numbers stay in your browser, and you never have to connect your ad account.

**Want your results straight from Meta?** You need your own Meta developer access, and the kit’s reader takes one ad at a time. Or connect Meta’s official connector (MCP) to your AI app. Your AI plan has to allow custom connectors, and not every ad account has it yet. [See each way and its limits](docs/meta.md).

For the last two rows of the table, ask [Claude Code or Codex](docs/agent-quickstart.md) to set up the kit or [install it yourself](docs/commands.md#install-the-cli). For more help in a chat, use one of the [five core Markdown skills](skills/README.md#five-core-skills), or [download all five](https://mert-atalay.github.io/creative-signal-kit/five-skills.zip).

![Switch from click rate to cost per qualified inquiry, check the gap for luck, see what the vision agent found in an ad, then watch the winner flip when campaigns are added together](docs/walkthrough.gif)

## What did the AI see, and where?

The numbers tell you which ad did better, but not what was in it. The vision agent looks at one ad at a time and never sees the results. Every label points to the spot it came from, so you can check it.

[![A bike ad with boxes around the bag and the hand on the handlebar, next to the labels the vision agent gave it. Two of the labels are marked Not sure.](docs/vision-agent.png)](https://mert-atalay.github.io/creative-signal-kit/#vision)

The ad is made up. The labels and quotes are from [a real AI reply](examples/vision/bike.json) on 22 December 2026. It gave 13 labels and wasn’t sure about 4, so the kit leaves those 4 out until a person checks them. An AI can be sure and still be wrong, so look at the spot and decide if you agree.

To try it on your own ad, paste [this prompt](examples/vision/prompt.txt) into an AI chat that takes pictures and attach the ad. No API key needed. To keep the labels, use [the prompt in the kit’s two-ad form](docs/vision.md#bring-a-chats-answer-into-the-kit) and paste the answer back. The form checks the quotes against your ad and leaves out what the chat wasn’t sure about.

## Ask your assistant

Open this project in your assistant or install the plugin. Paste the following into a fresh conversation.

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

- **Compare.** See where results differ across matching campaigns, ad sets and audiences, and how often luck alone would do the same. A difference gives you a question to test. Establishing cause takes a controlled study.
- **Label.** The vision agent labels what each ad shows and points to the part of the picture or text that supports it. It says “unclear” when it can’t tell. [How it works](docs/vision.md)
- **Remember.** A person records the outcome. A later brief can reuse that decision with its evidence. Corrections, conflicts and rejected imports can pause guidance.
- **Review.** Local labels help your team spot repeated arguments and missing proof. The kit never sends those labels to Meta or controls Andromeda targeting.
- **Stay in control.** Your files and history stay local unless you choose to share them. The kit does not buy or publish ads. Gemini and Meta integrations are tested with simulated replies. Verify access and calibrate on your own material before relying on them.

## Who made this

Designed and directed by [Yigit Mert Atalay](https://mertatalay.com). The [tests](tests) run on every change.

[All guides, optional modules and experiments](docs/index.md) · [Privacy](SECURITY.md) · [MIT licence](LICENSE)
