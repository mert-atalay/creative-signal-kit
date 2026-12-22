<p align="center">
  <img src="docs/wordmark.svg" width="440" alt="Creative Signal Kit">
</p>
<p align="center"><strong>Tag your ads, track competitors and decide what your designer should test next.</strong></p>
<p align="center">
  <a href="#quick-start">Try the demo</a> · <a href="docs/portfolio.md">Portfolio</a> · <a href="docs/taxonomy.md">Labels</a> · <a href="docs/watch.md">Competitors</a> · <a href="docs/create-ad.md">Create an ad</a> · <a href="skills/README.md">Skills</a> · <a href="LICENSE">MIT</a>
</p>

## Quick start

Choose **Code → Download ZIP**, extract it and open `examples/index.html`. In the smaller demo ZIP, open `index.html`. The fictional examples run offline without an account.

With uv installed, one command opens the tour and installs the CLI dependencies.

```sh
uv run kit.py launch
```

[Python installation](docs/commands.md#install-the-cli) · [Setup checks](docs/setup.md) · [Workflow map](docs/workflow-preview.png) · [Release notes](CHANGELOG.md)

## Two ads look tied. Which would you test next?

One ad shows a bag. Another shows a replaceable zipper pull. The two click rates are almost identical, yet the close-up costs **28% less per qualified inquiry**.

[![Switch metrics, compare ads, inspect shared evidence and edit a new headline](docs/walkthrough.gif)](docs/case.md)

Both ads brought in inquiries for about USD 5.70 each. **67%** of the detail ad’s inquiries qualified, compared with **48%** for the whole bag. The photo, headline and call to action all changed. Pick one to test while keeping the original intact.

[See the comparison dashboard](docs/comparison-preview.png) · [Reproduce the comparison](docs/case.md) · Fictional Northport campaign, 13–26 April 2026, data through 2 May 2026.

## What the vision agent does

When you authorize a tagging run, the agent sends selected ads and copy to Gemini. It looks for the customer question, how the ad earns attention, the argument it makes and the evidence it shows. It sees neither campaign results nor the intended answer from the brief.

**One photograph can do two jobs.** The zipper close-up opens one ad and answers a question on the second card of another. Inspect the shared file and see which ideas, proof and opening cues differ.

[![A shared photo in two ads with different openings and persuasion techniques](docs/portfolio-comparison.png)](docs/portfolio.md)

Open **Portfolio & tags** to search all supplied versions, including drafts. Each supported tag points to a source such as a headline, card or video interval. Uncertain labels stay visible for review. The demo uses authored observations. [Add your own ads](docs/first-ad.md) · [Tag a batch](docs/tag-batch.md) · [Check the evidence](docs/vision-audit.md)

The optional **Strategy** profile separates 26 ad-level fields from 15 visual fields per card or interval. Browse the [field guide](docs/taxonomy.md) and [test similarity thresholds](docs/calibration.md) on independent examples. These are local review rules. [Meta’s published guidance](docs/diversification.md) gives no universal Andromeda cutoff.

## What are competitors showing?

In **Competitor watch**, three fictional brands show their products being tested. Inspect the observations, spot the incomplete sample and turn the technique into an original test using your own proof. The report never estimates rival sales or spend.

[Open the walkthrough](docs/watch.md) · [Record an observation](docs/capture.md) · [Refresh from a local inbox](docs/watch-refresh.md) · [Optional EU listing discovery](docs/archive-export.md)

## Where it fits

Use [Notion](https://www.notion.com/help/views-filters-and-sorts) to manage the work or [Motion](https://help.motionapp.com/articles/7915043376-getting-started-with-ai-tagging-in-motion) for managed creative analytics. The reason to run this kit is control over **how a decision is made**.

- Define what counts as a qualified inquiry. Reproduce the numbers from [your own exports](docs/analytics.md).
- Change the labels, inspect a disputed assessment and [measure agreement](docs/benchmark.md) against your reviewers.
- [Generate an editable static ad](docs/create-ad.md) with local inputs or optional AI copy and backgrounds. [Edit in batches](docs/design.md) or continue in Figma or Canva.
- Give a person and an AI assistant the same [dated evidence](docs/context.md). Choose from [18 standalone skills](skills/README.md).

Your team controls permissions, approvals and publishing. Live connections require separate access. The kit does not run ad accounts, render finished videos or predict platform ranking.

[Capability comparison](docs/motion-review.md) · [Integration guide](docs/setup.md) · [Privacy](SECURITY.md) · [Contributing](CONTRIBUTING.md)

[MIT](LICENSE) covers original code, documentation, skills and fictional examples. Independent project. Other providers and materials retain their own terms.
