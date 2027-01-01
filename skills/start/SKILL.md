---
name: start
description: Try the fictional ad comparison, set up a brand or resume a local Creative Signal Kit workspace.
---

# Start, or go on where you stopped

Run this first. It reads what is saved here, changes nothing and sends nothing.

```sh
python kit.py start
```

It finds the workspace in `private/` by itself. In an installed plugin, or for a workspace somewhere else, add `--workspace` with an absolute path before `start`. Use the command prefix from the [agent quickstart](../../docs/agent-quickstart.md). Anything else in marketing is in the [assistant guide](../../docs/assistant-guide.md), so open it only when you need it. If Python packages are missing, install [uv](https://docs.astral.sh/uv/getting-started/installation/) with the person’s OK and use `uv run --locked kit.py`.

- **`routes`:** nothing is set up. Ask which one they want, in one short message. If they already said it, begin.
- **`brands`:** there are several. Ask which one this is about.
- **`next`:** tell them in one sentence where they are and what comes next, with its reason. `also` has other things they can ask for.

Then follow the steps for what they say.

| They say | Steps |
|---|---|
| “Load my ads” | [load-ads](../../AGENTS.md#load-my-ads). Skip the interview. It asks how they want to connect, shows what it found, and saves only after their yes. |
| “Label my ads” | [save-labels](../../AGENTS.md#label-my-ads) |
| A question about their ads | [ask-ads](../../AGENTS.md#ask-my-ads). The kit works out every number. Don’t add any up yourself. |
| “Check my new ad” | [check-ad](../../AGENTS.md#check-my-new-ad) |
| “Compare these ads”, with a few pictures | [compare-ads](../../AGENTS.md#compare-these-ads). No workspace and no results needed. |
| “Suggest my next briefs”, or what a test showed | [next-briefs](../../AGENTS.md#suggest-my-next-briefs) |
| “Add my brand rules” | [brand-rules](../../AGENTS.md#add-my-brand-rules) |
| “Show me the example” | Open the [fictional case](../../examples/index.html) and use the [worked case](../../docs/case.md). The two ads drew similar click rates, and one cost less per qualified inquiry. Several things changed together, so the cause stays open. Keep examples out of real history. |
| Two PNGs again and again | [Easy or Advanced](../../docs/levels.md). Begin with Easy, and don’t bring up Hermes for it. In a new Advanced setup, say once that Hermes suggests a test after each review, what it can cost, and that `--adviser none` leaves it out. Look at existing tasks before you repeat one. |

Never ask for credentials, account IDs or personal records in the chat. A saved preference never starts a service, sends data or allows spending. They paste a Meta token in the file the kit names. Only the kit reads it, so never open, print or copy the token file.

## “Set up my brand”

For a brand without ads, or for somebody who wants to plan before loading. Ask this first and wait for the answer.

> Are you making a new ad, or comparing ads you’ve already run?

| Route | They need | They get |
| --- | --- | --- |
| A new ad | The questions their customers ask. No past ads or results. | `brief.html`, one page for whoever designs the ad |
| Two ads that ran | Both pictures, their exact words and a CSV with one row per ad per day | [The two-ad form](../../docs/first-campaign.md) and a board to compare them |
| Many ads that ran | A Meta ad account, or the same files for every ad | [`load-ads`](../../docs/many-ads.md), which works before any interview |

No route needs an API key for an AI model. If they’d rather not export a CSV, show them [the ways to get Meta results](../../docs/meta.md) and their limits. For ads from another platform, [add each ad](../../docs/portfolio.md#add-your-existing-ads) and map the CSV with [Import results](../../docs/import-wizard.md).

Continue with the [brand interview](../brand-onboarding/SKILL.md) one question at a time, or offer the [offline form](../../examples/start.html). An answer you found in a document or an earlier chat is a suggestion. List those answers with their sources. Show the customer question, message, proof, metric and open conflicts, and wait for a yes before you create anything.

After the yes, save the [answers](../../docs/onboarding.md) privately with integrations off. Save the first answer as `start_with`, either `new_ad` or `compare_ads`.

```sh
python kit.py onboard "$WORKSPACE" --answers "$PRIVATE/answers.json"
python kit.py --workspace "$WORKSPACE" status
```

For a new ad, hand over `brief.html`. For two ads that ran, open `campaign.html`. For more, run `load-ads`. Return `index.html` as well, with the open checks and one next step. Check [history compatibility](../../docs/history-upgrades.md) before you change the settings of an older workspace.

**Set up → Review → Compare & learn.** Go on with [preflight](../preflight/SKILL.md), [compare](../compare/SKILL.md) and [learn](../learn/SKILL.md).
