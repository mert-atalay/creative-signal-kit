---
name: start
description: Try the fictional ad comparison, set up a brand or resume a local Creative Signal Kit workspace.
---

# Try the case or set up a brand

Read the [assistant guide](../../docs/assistant-guide.md) and [agent quickstart](../../docs/agent-quickstart.md) relative to this file. Use the quickstart’s command prefix and fresh, absolute paths for outputs outside the kit and plugin cache. Keep the work local. Never ask for credentials, account IDs, personal records or uploads.

**Reviewing two PNGs?** Start with [Easy](../../docs/levels.md#easy) using the current assistant. Offer [Advanced](../../docs/levels.md#advanced) for repeat reviews in an approved US Vertex AI project. Only discuss [optional Hermes](../../docs/always-on.md) for an existing Agentic preference or when asked about automated test suggestions. Inspect existing tasks before repeating work. Saving a preference never starts a service, transmits data or authorizes spending.

**Just exploring?** Open the [fictional case](../../examples/index.html) locally. Compare the two Northport stills in the [worked case](../../docs/case.md). They drew similar click rates. A larger share of inquiries qualified for the detail ad, which cost less per qualified inquiry. Check the qualification rule and follow-up window before proposing a test. Several creative elements changed together, so the cause remains open. Keep examples out of real history.

**Already set up?** Run only the status check below on the supplied workspace. Check [history compatibility](../../docs/history-upgrades.md) before changing settings.

**“Load my ads”?** Skip the interview. Run the command below with a short name for the brand, or the name you find in `private/` before `-ads`, tell the person what it says under `say`, and do what it says under `then`. It first asks how they want to connect to Meta. Then it guides them, shows what it found and opens My ads. In an installed plugin, use an absolute path outside the plugin for the workspace.

```sh
python kit.py --workspace private/my-brand load-ads
```

Put the questions under `ask` in one short message. Add `--confirm` only after their yes to the numbers, and `--permission yes` only if they may use the pictures. They paste a Meta token in the file the kit names, never in the chat. Never ask for it, and never open, print or copy the token file.

**“Compare these ads”, with a few pictures and nothing loaded?** Follow [these steps](../../AGENTS.md#compare-these-ads) with `compare-ads FOLDER`. It needs no workspace and no results.

**“Check my new ad”?** Follow [these steps](../../AGENTS.md#check-my-new-ad) with `check-ad`. It compares an ad they haven’t published yet with the ones they loaded. Don’t promise how Meta will see it.

**A question about their loaded ads,** such as “Which ads should I stop?” or “What changed?”? Follow [these steps](../../AGENTS.md#ask-my-ads) with `ask-ads`. The kit works out every number. Don’t add any up yourself.

**“Label my ads” or “Suggest my next briefs”?** Follow [the steps in AGENTS.md](../../AGENTS.md#label-my-ads) with `save-labels` and `next-briefs`. Ask once how they want to label: with you, or with their own vision agent. Briefs come first, and the person chooses. A chosen one keeps the words they approve. Sharing it with a designer is on hold. Don’t make a picture or a template unless they ask for one after that.

**New brand?** Ask this first and wait for the answer.

> Are you making a new ad, or comparing ads you’ve already run?

For ads that ran, also ask how many there are, and whether they have the pictures, permission to use them and daily results. Then say what their route needs.

| Route | They need | They get |
| --- | --- | --- |
| A new ad | The questions their customers ask. No past ads or results. | `brief.html`, one page for whoever designs the ad |
| Two ads that ran | Both pictures, their exact words and a CSV with one row per ad per day | [The two-ad form](../../docs/first-campaign.md) and a board to compare them |
| Many ads that ran | A Meta ad account, or the same files for every ad | [`load-ads`](../../docs/many-ads.md), which works before any interview. Then a page with every ad in groups, [labels](../evidence-tagging/SKILL.md#save-the-labels) and briefs to choose from |

No route needs an API key for an AI model. If they’d rather not export a CSV, show them [the ways to get Meta results](../../docs/meta.md) and their limits. For ads from another platform, [add each ad](../../docs/portfolio.md#add-your-existing-ads) and map the CSV with [Import results](../../docs/import-wizard.md).

Continue with the [brand interview](../brand-onboarding/SKILL.md) one question at a time, or offer the [offline form](../../examples/start.html). An answer you found in a document or an earlier chat is a suggestion. List those answers with the source of each. Preview the customer question, message, observable proof, metric, changes and conflicts, then wait for a yes before you create anything.

After the yes, save the [reviewed answers](../../docs/onboarding.md) privately with integrations off and create a fresh workspace. Save the first answer as `start_with`, either `new_ad` or `compare_ads`.

```sh
python kit.py onboard "$WORKSPACE" --answers "$PRIVATE/answers.json"
python kit.py --workspace "$WORKSPACE" status
```

For a new ad, hand over the workspace’s `brief.html`. For two ads that ran, open `campaign.html`. For more, run `load-ads`. Return `index.html` as well, with outstanding checks and one next step. Flag placeholder copy, rights and claims still needing review.

**Set up → Review → Compare & learn**

Start here, then [preflight](../preflight/SKILL.md) an export, [compare](../compare/SKILL.md) results and [learn](../learn/SKILL.md) from a reviewed test.
