<p align="center">
  <img src="docs/wordmark.svg" width="440" alt="Creative Signal Kit">
</p>
<p align="center"><strong>Tag your ad portfolio, see which ideas repeat and turn the evidence into editable ads.</strong></p>
<p align="center">
  <a href="#quick-start">Try the demo</a> · <a href="docs/portfolio.md">Tag your ads</a> · <a href="docs/create-ad.md">Create an ad</a> · <a href="docs/setup.md">Integrations</a> · <a href="skills/README.md">AI skills</a> · <a href="CHANGELOG.md">Releases</a> · <a href="LICENSE">MIT</a>
</p>

## Quick start

**Try it offline.** Choose **Code → Download ZIP**, extract it and open `examples/index.html`. If you have the smaller demo ZIP, open `index.html` instead. No account or keys required.

**With uv**, run this in the project folder to open the demo with the CLI dependencies installed.

```sh
uv run kit.py launch
```

[Python 3.11+ installation](docs/commands.md#install-the-cli) · [Check your setup](docs/setup.md) · [See the workflow map](docs/workflow-preview.png)

## Two ads look tied. Which would you test next?

A bag brand shows the entire bag in one ad and a replaceable zipper pull in another. Click rates are almost identical. Yet the detail ad costs **28% less per qualified inquiry**.

[![The fictional campaign in action. Switch metrics, compare ads and edit a headline while keeping the original results intact.](docs/walkthrough.gif)](docs/case.md)

Both ads brought in inquiries for about USD 5.70 each. The difference came later. **67%** of the detail ad’s inquiries qualified, compared with **48%** for the whole bag.

Was it the photo? The headline? Both changed, along with the call to action. Open the detail ad as a draft and change only its headline. Keep the evidence attached to the original.

[Work through the numbers and see the stills](docs/case.md) · Fictional Northport campaign, 13–26 April 2026, data through 2 May 2026.

## What the vision agent does

When you authorize a tagging run, the vision agent sends the selected stills, carousels or videos and copy to Gemini. It records the customer need, message, opening, proof and visual treatment. Open a label to see the supporting headline, card or video interval. Unsupported labels stay out of comparisons. The kit keeps performance data and the intended answer out of that request.

**One photo can do two jobs.** In the demo a zipper close-up opens one ad and answers a question on the second card of another. The kit finds the shared photo, explains how the stories differ and shows where the evidence runs out.

[![The same photo used as a standalone opening and a second carousel card, with an explanation of what matches and what changes](docs/portfolio-comparison.png)](docs/portfolio.md)

Open **Portfolio & tags** in the demo. Search all supplied versions, including drafts without delivery. Group ads by topic, review uncertain labels and download a brief for a headline test or a different concept. The example uses authored tags. Your own ads can use human observations or [opt-in batch tagging](docs/tag-batch.md).

[How evidence is checked](docs/vision-audit.md) · [Calibrate your thresholds](docs/calibration.md) · [Research behind the method](docs/diversification.md)

## Why use it?

| When someone asks… | Show them |
|---|---|
| “Why is this ad on hold?” | The [specific rule](docs/workflow.md), location, claim or missing evidence. Change your rules in your own brand config. |
| “Are we repeating the same idea?” | [Compare artwork, message and both together](docs/andromeda.md). Separate a deliberate headline test from an accidental repeat in the same market. |
| “Can we trust that AI label?” | The supporting copy, card or video interval. [Test repeated labels](docs/benchmark.md) against your reviewers before relying on them. |
| “What changed since the original?” | An [editable draft](docs/design.md) with its own revision. Keep the original results attached to the ad that actually ran. |
| “Where did that recommendation come from?” | A [dated evidence trail](docs/context.md#trace-a-recommendation) people can read and an assistant can check. |

## Where it fits

Keep a project board like [Notion](https://www.notion.com/en-gb/help/guides/project-management-that-evolves-with-your-team) for owners and approvals. [Motion](https://help.motionapp.com/en/articles/8022621-getting-started-with-custom-tagging-in-motion) supports custom creative tags and reporting.

**The reason to run this kit is control over how a decision is made.** Define what “qualified” means in your data. Specify which markets can share a template. Inspect a model’s evidence, change the review rule, and rerun it against the same ads. Your team owns the files and maintains the data mapping. The [diversification guide](docs/diversification.md) explains what Meta publishes about Andromeda and why these checks cannot predict who will see an ad.

## Bring your own work

- [Generate an editable static ad](docs/create-ad.md) with your own photo, AI-generated copy or an optional AI background. Add the real logo and check the final export.
- [Start with a brief](docs/onboarding.md) or use any of the [eight standalone skills](skills/README.md).
- [Review one ad and match it to results](docs/first-ad.md). A warehouse export works. Scheduled synchronization needs your own connector.
- [Edit a batch](docs/design.md), optionally continue in Figma or Canva, then check the final artwork again.

The demo needs no credentials. Connected services are optional. The kit cannot approve rights, publish campaigns, train itself or predict a platform’s ranking decisions. Video workflows produce storyboards, tagging and review guidance. Final footage and publishing stay with your team.

[Command guide](docs/commands.md) · [Architecture and compatibility](docs/setup.md) · [Privacy](SECURITY.md) · [Contributing](CONTRIBUTING.md)

[MIT](LICENSE) covers the original code, documentation, skills and fictional examples. Service terms and third-party licenses apply separately. Independent project.
