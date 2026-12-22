---
name: learn
description: Use to review Creative Signal Kit history, trace a study outcome, or apply eligible evidence to the next brief or draft.
---

# Compare & learn · Plan the next draft

Read [AGENTS.md](../../AGENTS.md) and the [agent quickstart](../../docs/agent-quickstart.md) relative to this installed SKILL.md. Use its command prefix and private paths outside the kit and plugin cache. Keep personal data and credentials out. Never send packets, assets or private takeaways to a model.

Without history, trace **Outcomes → Memory use** in the [fictional lab](../../examples/learning/index.html). Keep examples separate from real decisions.

For real work, verify the workspace, source, time window, primary metric and [performance inbox](../../docs/performance-import.md). Both commands below can import pending files and update local history. Use only approved inputs.

```sh
python kit.py --workspace "$WORKSPACE" learn sync
```

Inspect `learning/index.html` for rejected imports, readiness, decisions and outcomes. Check market, objective, need, placement, format and delivery group against the brief. Use [evidence selection](../evidence-selection/SKILL.md) for a dated packet. Treat a comparison as a hypothesis. Only an authorized reviewer can [record a decision](../../docs/learning.md) or validate a later study and choose a direction. Never infer approval.

```sh
python kit.py --workspace "$WORKSPACE" packet brief-synthesis --output "$PRIVATE/next-brief.md"
```

Check the memory receipt and any `creative_memory` against the reviewed evidence. Report empty, rejected, stale, weak or disputed evidence and abstain from unsupported guidance. Otherwise give the source, scope, one [controlled change](../controlled-iteration/SKILL.md), what stays fixed and how to measure it. Return the local packet path and send the next export to [preflight](../preflight/SKILL.md).
