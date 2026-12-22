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

## Choose how to start

**Two ads, one minute.** [Type in spend and leads](https://mert-atalay.github.io/creative-signal-kit/#check) to see if your winner is real or just lucky. Your numbers stay in your browser.

**No code.** Try the demo, or give Claude or ChatGPT one of the [five core Markdown skills](skills/README.md#five-core-skills) and its sample inputs. [Download the five-skill pack](https://mert-atalay.github.io/creative-signal-kit/five-skills.zip) to keep a local copy.

**Your own ads and CSVs.** Follow [your first campaign](docs/first-campaign.md). Match real files and daily results locally, check the comparison, then record a reviewed outcome. Use [Claude Code or Codex](docs/agent-quickstart.md) for guided setup or run the CLI below.

![Switch from click rate to cost per qualified inquiry, check the gap for luck, then see the winner flip when campaigns are added together](docs/walkthrough.gif)

## Ask your assistant

Open this project in your assistant or install the plugin. Paste the following into a fresh conversation.

> Start Creative Signal Kit with the fictional bag ads. Show me how the decision changes when we count qualified inquiries. Check each campaign separately. Give me one test for the next brief and explain what to hold constant.

## Run locally

Extract the source ZIP and open `examples/index.html` to explore offline. With uv installed, run these commands from the project folder.

```sh
uv run --locked kit.py launch
uv run --locked kit.py --help
```

Use the [CSV wizard](docs/import-wizard.md) to map delivery to the exact versions that ran. The [learning dashboard](docs/learning.md) shows why an example qualifies, which sources informed the next draft and when the evidence needs review.

## What the kit can tell you

- **Compare.** See where results differ across matching campaigns, ad sets and audiences, and how often luck alone would do the same. A difference gives you a question to test. Establishing cause takes a controlled study.
- **Label.** An AI vision agent looks at one ad at a time and labels what it shows. Each label points to the part of the picture or text that supports it. The agent says “unclear” when it can’t tell, and it never sees the results. [How it works](docs/vision.md)
- **Remember.** A person records the outcome. A later brief can reuse that decision with its evidence. Corrections, conflicts and rejected imports can pause guidance.
- **Review.** Local labels help your team spot repeated arguments and missing proof. The kit never sends those labels to Meta or controls Andromeda targeting.
- **Stay in control.** Your files and history stay local unless you choose to share them. The kit does not buy or publish ads. Gemini and Meta integrations are tested with simulated replies. Verify access and calibrate on your own material before relying on them.

## Who made this

Designed and directed by [Yigit Mert Atalay](https://mertatalay.com). The [tests](tests) run on every change.

[All guides, optional modules and experiments](docs/index.md) · [Privacy](SECURITY.md) · [MIT licence](LICENSE)
