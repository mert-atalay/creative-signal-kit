<p align="center">
  <img src="docs/wordmark.svg" width="440" alt="Creative Signal Kit">
</p>
<p align="center"><strong>Trace an ad result back to the creative. Turn it into a test your designer can edit.</strong></p>
<p align="center">
  <a href="#quick-start">Try the demo</a> · <a href="docs/first-ad.md">Use your own ad</a> · <a href="docs/setup.md">Integrations</a> · <a href="skills/README.md">AI skills</a> · <a href="CHANGELOG.md">Releases</a> · <a href="LICENSE">MIT</a>
</p>

## Quick start

**No install.** Download the project ZIP, extract it and open `examples/index.html` in a browser. The demo runs offline with fictional ads. GitHub shows the source of HTML files.

**With uv**, run this in the project folder to open the demo with the CLI dependencies installed.

```sh
uv run kit.py launch
```

[Python 3.11+ installation](docs/commands.md#install-the-cli) · [Check your setup](docs/setup.md) · [See the workflow map](docs/workflow-preview.png)

## Two ads look tied. Which would you test next?

A bag brand shows the entire bag in one ad and a replaceable zipper pull in another. Click rates are almost identical. Switch to **cost per qualified inquiry** and the detail ad costs **28% less** per qualified inquiry.

[![The fictional campaign in action. Switch metrics, compare ads and edit a headline while keeping the original results intact.](docs/walkthrough.gif)](docs/case.md)

The difference appears after the inquiry. More people qualified. The ads also used different images, copy and calls to action. You can check the underlying counts, open the detail ad as a draft and change only its headline for the next test.

[Work through the numbers and see the stills](docs/case.md) · Fictional Northport campaign, 13–26 April 2026, data through 2 May 2026.

## Why use it?

For creative strategists, designers and the people responsible for the data behind their decisions.

| When someone asks… | Show them |
|---|---|
| “Why is this ad on hold?” | The [specific rule](docs/workflow.md), location, claim or missing evidence. Change your rules in your own brand config. |
| “Are we repeating the same idea?” | [Compare artwork, message and both together](docs/andromeda.md). Separate a deliberate headline test from an accidental repeat in the same market. |
| “Can we trust that AI label?” | The supporting copy, card or video interval. [Test repeated labels](docs/benchmark.md) against your reviewers before relying on them. |
| “What changed since the original?” | An [editable draft](docs/design.md) with its own revision. Keep the original results attached to the ad that actually ran. |
| “Where did that recommendation come from?” | A [dated evidence trail](docs/context.md#trace-a-recommendation) people can read and an assistant can check. |

**How it fits your stack.** Keep a project board like [Notion](https://www.notion.com/en-gb/help/guides/project-management-that-evolves-with-your-team) for owners and approvals. [Motion](https://help.motionapp.com/en/articles/8022621-getting-started-with-custom-tagging-in-motion) also supports custom creative tags. Choose this kit when you want to inspect and change the tagging rules, reproduce a calculation from your own exports, or hand a reviewer and an AI assistant the same evidence. Your team maintains the data mapping and decides what runs.

## Bring your own work

- [Start with a brief](docs/onboarding.md) or use any of the [eight standalone skills](skills/README.md).
- [Review one ad and match it to results](docs/first-ad.md). A warehouse export works. Scheduled synchronization needs your own connector.
- [Edit a batch](docs/design.md), optionally continue in Figma or Canva, then check the final artwork again.

The demo needs no credentials. Connected services are optional. The kit cannot approve rights, publish campaigns, train itself or predict a platform’s ranking decisions. The writing skills produce briefs, copy and production instructions. Your team supplies the final media.

[Command guide](docs/commands.md) · [Architecture and compatibility](docs/setup.md) · [Privacy](SECURITY.md) · [Contributing](CONTRIBUTING.md)

[MIT](LICENSE) covers the original code, documentation, skills and fictional examples. Service terms and third-party licenses apply separately. Independent project.
