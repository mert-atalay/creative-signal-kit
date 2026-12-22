---
name: start
description: Use when someone wants to try Creative Signal Kit, set up a brand, or resume a local workspace.
---

# Set up

Read [AGENTS.md](../../AGENTS.md) and the [agent quickstart](../../docs/agent-quickstart.md) relative to this installed SKILL.md. Use the guide’s command prefix and absolute paths. Keep private work outside the kit and plugin cache. Stay offline. Never request personal records, credentials or uploads.

**Just exploring?** Open the [fictional case](../../examples/index.html) locally. Compare click rate with cost per qualified inquiry. The ads drew similar click rates, yet the detail ad cost less per qualified inquiry. Ask what the team would test next. Keep examples out of real history.

**Already set up?** Run only the status check below on the supplied workspace. Check [history compatibility](../../docs/history-upgrades.md) before changing settings.

**New brand?** Reuse approved answers. For missing inputs, follow the [brand interview](../brand-onboarding/SKILL.md) one question at a time, or offer the [offline form](../../examples/start.html). Preview the customer question, message, observable proof, metric, changes and conflicts. After the owner confirms, save [reviewed answers](../../docs/onboarding.md) privately with integrations off and create a fresh workspace.

```sh
python kit.py onboard "$WORKSPACE" --answers "$PRIVATE/answers.json"
python kit.py --workspace "$WORKSPACE" status
```

Return the workspace’s `index.html`, outstanding checks and one next step. Flag placeholder copy, rights and claims still needing review.

**Set up → Review → Compare & learn**

Start here, then [preflight](../preflight/SKILL.md) an export, [compare](../compare/SKILL.md) results and [learn](../learn/SKILL.md) from a reviewed test.
