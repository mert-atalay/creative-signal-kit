---
name: start
description: Try the fictional ad comparison, set up a brand or resume a local Creative Signal Kit workspace.
---

# Try the case or set up a brand

Read the [assistant guide](../../docs/assistant-guide.md) and [agent quickstart](../../docs/agent-quickstart.md) relative to this file. Use the quickstart’s command prefix and fresh, absolute paths for outputs outside the kit and plugin cache. Keep the work local. Never ask for credentials, account IDs, personal records or uploads.

**Just exploring?** Open the [fictional case](../../examples/index.html) locally. Compare the two Northport stills in the [worked case](../../docs/case.md). They drew similar click rates. A larger share of inquiries qualified for the detail ad, which cost less per qualified inquiry. Check the qualification rule and follow-up window before proposing a test. Several creative elements changed together, so the cause remains open. Keep examples out of real history.

**Already set up?** Run only the status check below on the supplied workspace. Check [history compatibility](../../docs/history-upgrades.md) before changing settings.

**New brand?** Ask this first and wait for the answer.

> Are you making a new ad, or comparing ads you’ve already run?

For ads that ran, also ask how many there are, and whether they have the pictures, permission to use them and daily results. Then say what their route needs.

| Route | They need | They get |
| --- | --- | --- |
| A new ad | The questions their customers ask. No past ads or results. | `brief.html`, one page for whoever designs the ad |
| Two ads that ran | Both pictures, their exact words and a CSV with one row per ad per day | [The two-ad form](../../docs/first-campaign.md) and a board to compare them |
| Many ads that ran | The same for every ad | [Add each ad](../../docs/portfolio.md#add-your-existing-ads), [label them](../evidence-tagging/SKILL.md#save-the-labels), then map the CSV with [Import results](../../docs/import-wizard.md) |

No route needs an API key. If they’d rather not export a CSV, show them [the ways to get Meta results](../../docs/meta.md) and their limits. The kit’s own Meta reader takes one ad at a time, so many ads go through a CSV.

Continue with the [brand interview](../brand-onboarding/SKILL.md) one question at a time, or offer the [offline form](../../examples/start.html). An answer you found in a document or an earlier chat is a suggestion. List those answers with the source of each. Preview the customer question, message, observable proof, metric, changes and conflicts, then wait for a yes before you create anything.

After the yes, save the [reviewed answers](../../docs/onboarding.md) privately with integrations off and create a fresh workspace. Save the first answer as `start_with`, either `new_ad` or `compare_ads`.

```sh
python kit.py onboard "$WORKSPACE" --answers "$PRIVATE/answers.json"
python kit.py --workspace "$WORKSPACE" status
```

For a new ad, hand over the workspace’s `brief.html`. For two ads that ran, open `campaign.html`. For more, start with [adding each ad](../../docs/portfolio.md#add-your-existing-ads). Return `index.html` as well, with outstanding checks and one next step. Flag placeholder copy, rights and claims still needing review.

**Set up → Review → Compare & learn**

Start here, then [preflight](../preflight/SKILL.md) an export, [compare](../compare/SKILL.md) results and [learn](../learn/SKILL.md) from a reviewed test.
