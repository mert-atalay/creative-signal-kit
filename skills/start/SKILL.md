---
name: start
description: Try the fictional ad comparison, set up a brand or resume a local Creative Signal Kit workspace.
---

# Try the case or set up a brand

Read the [assistant guide](../../docs/assistant-guide.md) and [agent quickstart](../../docs/agent-quickstart.md) relative to this file. Use the quickstart’s command prefix and fresh, absolute paths for outputs outside the kit and plugin cache. Keep the work local. Never request personal records, credentials or uploads.

**Just exploring?** Open the [fictional case](../../examples/index.html) locally. Compare the two Northport stills in the [worked case](../../docs/case.md). They drew similar click rates. A larger share of inquiries qualified for the detail ad, which cost less per qualified inquiry. Check the qualification rule and follow-up window before proposing a test. Several creative elements changed together, so the cause remains open. Keep examples out of real history.

**Already set up?** Run only the status check below on the supplied workspace. Check [history compatibility](../../docs/history-upgrades.md) before changing settings.

**New brand?** Reuse approved answers. For missing inputs, follow the [brand interview](../brand-onboarding/SKILL.md) one question at a time, or offer the [offline form](../../examples/start.html). Preview the customer question, message, observable proof, metric, changes and conflicts. After the owner confirms, save [reviewed answers](../../docs/onboarding.md) privately with integrations off and create a fresh workspace.

```sh
python kit.py onboard "$WORKSPACE" --answers "$PRIVATE/answers.json"
python kit.py --workspace "$WORKSPACE" status
```

Return the workspace’s `index.html`, outstanding checks and one next step. Flag placeholder copy, rights and claims still needing review.

**Set up → Review → Compare & learn**

Start here, then [preflight](../preflight/SKILL.md) an export, [compare](../compare/SKILL.md) results and [learn](../learn/SKILL.md) from a reviewed test.
