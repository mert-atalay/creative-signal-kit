<p align="center">
  <img src="docs/wordmark.svg" width="440" alt="Creative Signal Kit">
</p>
<p align="center"><strong>Turn ad results and reviewed experiments into guidance for your next creative.</strong></p>
<p align="center">
  <a href="#quick-start">Try the demo</a> · <a href="docs/learning.md">Learning</a> · <a href="docs/portfolio.md">Portfolio</a> · <a href="docs/taxonomy.md">Labels</a> · <a href="docs/watch.md">Competitors</a> · <a href="docs/create-ad.md">Create an ad</a> · <a href="skills/README.md">Skills</a> · <a href="LICENSE">MIT</a>
</p>

## Quick start

**v1.0.1** · Compare each ad where it actually ran. Follow the [two-campaign example](docs/board.md#when-the-overall-ranking-reverses) to see how the same creative can lead in both campaigns and still look weaker in the combined report.

Choose **Code → Download ZIP**, extract the project and open **`examples/index.html`**. Try a side-by-side comparison, edit a draft and inspect the evidence behind the next test. The examples are fictional and work offline without an account.

| I want to… | Start here |
|---|---|
| Use my own ads | [First campaign](docs/first-campaign.md) · Set up a brand, add two images and make a review with the exact copy. |
| Bring a spreadsheet | [Import guide](docs/import-wizard.md) · Open `examples/import.html` locally. Try the sample or map an ad-level daily CSV. Preview totals and download a checked file. |
| Try Gemini Vision | [Vision setup](docs/gemini.md) · Inspect the actual tagging skill and preview a request without uploading anything. |
| Continue an older workspace | [Upgrade first](docs/history-upgrades.md) · Back up your files and run `learn sync` with the original settings before editing them. |

**For your own data**, you’ll need Python 3.11+ or uv and a local folder. The browser forms work offline. Use the CLI to bind actual files, confirm delivery, refresh reports and record decisions. No hosted dashboard or ad account is required.

With uv installed, one command opens the tour and installs the CLI dependencies.

```sh
uv run --locked kit.py launch
```

The checkout includes a Python lockfile and hashed pip exports. [Check provider access](docs/connections.md) separately. The core workflow runs locally. Automated connector tests use simulated replies. A successful connection check alone cannot establish real tagging quality, attribution accuracy or design fidelity.

[Python installation](docs/commands.md#install-the-cli) · [Setup checks](docs/setup.md) · [Workflow map](docs/workflow-preview.png) · [Release notes](CHANGELOG.md)

## Two ads look tied. Which would you test next?

One ad shows a bag. Another shows a replaceable zipper pull. The two click rates are almost identical, yet the close-up costs **28% less per qualified inquiry**.

[![Switch metrics, compare ads, inspect shared evidence and edit a new headline](docs/walkthrough.gif)](docs/case.md)

Both ads brought in inquiries for about USD 5.70 each. **67%** of the detail ad’s inquiries qualified, compared with **48%** for the whole bag. The photo, headline and call to action all changed. Pick one to test while keeping the original intact.

[See the comparison dashboard](docs/comparison-preview.png) · [Reproduce the comparison](docs/case.md) · Fictional Northport campaign, 13–26 April 2026, data through 2 May 2026.

## When the overall result points the wrong way

In this fictional example, **“Change the pull.” earns a higher outbound click rate in both campaigns**. Most impressions for the other ad came from the easier campaign. Combining the numbers reverses the ranking.

| Ad | Discovery | Returning | Combined |
|---|---:|---:|---:|
| Change the pull. | **9%** | **2%** | 2.64% |
| The everyday carry. | 8% | 1% | **7.36%** |

Open `examples/board/groups.html` after download. Switch the reporting scope to **All groups** to see the warning. The board keeps totals for reporting. The learning engine compares within groups and asks you to select one when several match a draft.

[Reproduce the example](docs/board.md#when-the-overall-ranking-reverses) · [Daily rows](examples/board/groups.csv) · Fictional activity from 13–26 April 2026, reported through 2 May.

## The next ad remembers your last test

A new designer joins the team. Should they start with a question or show the product in use? In the fictional **Learning** example, Northport’s reviewer chose a demonstration. Lakeside’s team recorded that a question failed. A third market had no clear result. Each decision stays with the evidence behind it.

**Your advantage is the history you build.** A new designer or AI assistant can use the same reviewed lessons and see where they came from. The kit keeps that history in your workspace.

1. **Import results.** Map ad versions and daily results in the [CSV wizard](docs/import-wizard.md). The local watcher imports normalized files while running. New drafts check the inbox again. An optional Meta reader handles one mapped ad per run. Supply reconciled inquiry data separately.
2. **Record what held up.** Review the data and log a supported, contradicted or inconclusive outcome with a study reference. Choose what a future draft should repeat or avoid.
3. **Inspect the next draft.** The kit looks for compatible evidence, flags conflicts and shows which guidance it used. Private reviewer notes stay local. With no relevant evidence it starts from the brief alone.

[![Learning dashboard with evidence, reviewed outcomes and suggestions for the next test](docs/learning-preview.png)](docs/learning.md)

**Readiness** shows what each comparison still needs. Re-exporting unchanged results keeps the lesson. A correction prompts another check, even when totals stay the same. Rejected files pause workspace guidance and decisions until resolved.

**Memory use** records the sources considered for each saved draft, including decisions beyond the five shown in the short list. The kit keeps campaign aliases, reviewer notes and evidence references local when sending workspace guidance. Check the [standalone history-sharing rules](docs/context.md) before sharing an explicit historical packet.

Open **Learning → Outcomes**, then **Memory use**. The demo runs offline. For your own work, [set up performance imports](docs/performance-import.md), [try the complete learning loop](docs/learning.md) or [configure a read-only Meta source](docs/meta-refresh.md). This is human-reviewed memory. No model retraining, spending or publishing happens in the background.

## What the vision agent does

The adapter reads the [evidence-tagging skill](skills/evidence-tagging/SKILL.md) on each run. Strategy mode adds the [field definitions](config/strategy-guide.json). The kit checks the resulting labels against your vocabulary and their evidence before using them. [See the code](src/creative_signal/provider.py) · [Check a connection](docs/connections.md) · [Try a local rehearsal](docs/tag-batch.md#rehearse-with-a-fictional-ad)

When you authorize a tagging run, the agent sends selected ads and copy to Gemini. It looks for the customer question, how the ad earns attention, the argument it makes and the evidence it shows. It sees neither campaign results nor the intended answer from the brief.

**One photograph can do two jobs.** The zipper close-up opens one ad and answers a question on the second card of another. Inspect the shared file and see which ideas, proof and opening cues differ.

[![A shared photo in two ads with different openings and persuasion techniques](docs/portfolio-comparison.png)](docs/portfolio.md)

Open **Portfolio & tags** to search all supplied versions, including drafts. Each supported tag points to a source such as a headline, card or video interval. Uncertain labels stay visible for review. The demo uses authored observations. [Add your own ads](docs/first-ad.md) · [Tag a batch](docs/tag-batch.md) · [Check the evidence](docs/vision-audit.md)

For video, an opening cue needs evidence within the first segment and the first three seconds. Later details remain available for review. This rule describes creative content. Viewer retention requires separate data. [Video evidence rules](docs/vision-audit.md#what-counts-as-the-opening) · [Image and copy similarity](docs/embeddings.md)

The optional **Strategy** profile separates 26 ad-level fields from 15 visual fields per card or interval. Browse the [field guide](docs/taxonomy.md) and [test similarity thresholds](docs/calibration.md) on independent examples. These are local review rules. [Meta’s published guidance](docs/diversification.md) gives no universal Andromeda cutoff.

Upgrading from 1.0.0? [Read the migration notes](docs/history-upgrades.md#moving-from-100-to-101) before reusing video observations or comparing new visual embeddings with earlier ones.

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
