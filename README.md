<p align="center">
  <img src="docs/wordmark.svg" width="400" alt="Creative Signal Kit">
</p>

# Stop letting cheap clicks and pooled dashboards pick your next ad.

Two ads can earn almost the same click rate and bring in very different customers. Creative Signal Kit connects each ad version to its results, checks whether the comparison holds inside each campaign and brings reviewed lessons into your next brief.

<h2 align="center"><a href="https://mert-atalay.github.io/creative-signal-kit/">Try the live demo →</a></h2>
<p align="center">Fictional ads and results. No installation, account or API key required.</p>

| What you see first | What changes the decision |
|---|---|
| **Clicks vs. qualified inquiries** · Outbound click rates are nearly tied at 1.76% and 1.74%. | The close-up costs **28% less per qualified inquiry**, USD 8.53 versus USD 11.91. |
| **Combined vs. by campaign** · The whole-bag ad leads 7.36% to 2.64% overall. | The close-up leads in **both** campaigns, 9% to 8% and 2% to 1%. Different delivery volumes reverse the ranking. |

Two separate [worked examples](docs/case.md), 13–26 April 2026, reported through 2 May. The [campaign breakdown](https://mert-atalay.github.io/creative-signal-kit/board/groups.html) lets you check the reversal yourself.

## Choose how to start

**No code.** Try the demo, or give Claude or ChatGPT one of the [five core Markdown skills](skills/README.md#five-core-skills) and its sample inputs. [Download the five-skill pack](https://mert-atalay.github.io/creative-signal-kit/five-skills.zip) to keep a local copy.

**Your own ads and CSVs.** Follow [your first campaign](docs/first-campaign.md). Match real files and daily results locally, check the comparison, then record a reviewed outcome. Use [Claude Code or Codex](docs/agent-quickstart.md) for guided setup or run the CLI below.

![Switch from click rate to cost per qualified inquiry, then see the ranking reverse when campaigns are combined](docs/walkthrough.gif)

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

- **Compare.** See where results differ across matching campaigns, ad sets and audiences. A difference gives you a question to test. Establishing cause takes a controlled study.
- **Remember.** A person records the outcome. A later brief can reuse that decision with its evidence. Corrections, conflicts and rejected imports can pause guidance.
- **Review.** Local labels help your team spot repeated arguments and missing proof. The kit never sends those labels to Meta or controls Andromeda targeting.
- **Stay in control.** Your files and history stay local unless you choose to share them. The kit does not buy or publish ads. Gemini and Meta integrations are tested with simulated replies. Verify access and calibrate on your own material before relying on them.

[All guides, optional modules and experiments](docs/index.md) · [Privacy](SECURITY.md) · [MIT licence](LICENSE)
