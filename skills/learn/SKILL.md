---
name: learn
description: Trace a reviewed study outcome into a new brief and decide what to keep, change and measure.
---

# Plan the next test from reviewed outcomes

Read the [assistant guide](../../docs/assistant-guide.md) and [agent quickstart](../../docs/agent-quickstart.md) relative to this file. Use the quickstart’s command prefix and fresh, absolute paths for outputs outside the kit and plugin cache. Keep personal data and credentials out. Never send packets, assets or private takeaways to a model.

Without history, trace **Outcomes → Memory use** in the [fictional lab](../../examples/learning/index.html). Keep examples separate from real decisions.

For real work, verify the workspace, source, time window, primary metric and [performance inbox](../../docs/performance-import.md). Both commands below can import pending files and update local history. Use only approved inputs.

```sh
python kit.py --workspace "$WORKSPACE" learn sync
```

Inspect `learning/index.html` for rejected imports, what each ad still needs, decisions and outcomes. Match market, objective, need, placement, format and delivery group to the brief. If no study has been reviewed, [compare](../compare/SKILL.md) the observations and keep any proposed change provisional. Use [evidence selection](../evidence-selection/SKILL.md) for a dated packet. Treat a comparison as a hypothesis. Only an authorized reviewer can [record a decision](../../docs/learning.md) or validate a later study and choose a direction. Never infer approval.

```sh
python kit.py --workspace "$WORKSPACE" packet brief-synthesis --output "$PRIVATE/next-brief.md"
```

Check the memory receipt and any `creative_memory` against the reviewed evidence. Report empty, rejected, stale, weak or disputed evidence and abstain from unsupported guidance. Otherwise give the source, scope, one [controlled change](../controlled-iteration/SKILL.md), what stays fixed and how to measure it. Return the local packet path and send the next export to [preflight](../preflight/SKILL.md).
