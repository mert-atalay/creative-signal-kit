---
name: preflight
description: Use to check an ad export before release, interpret a Creative Signal Kit review, or calibrate similarity and tag checks offline.
---

# Review

Read [AGENTS.md](../../AGENTS.md) and the [agent quickstart](../../docs/agent-quickstart.md) relative to this installed SKILL.md. Use its command prefix and fresh private paths outside the kit and plugin cache. Keep personal data out. Never upload media or call a model.

Without an export, show the [synthetic review](../../examples/demo.html) and explain the video’s wrong-market destination. For real work, verify permission for local processing, workspace, revision, final copy, market, placement and destination. Use [start](../start/SKILL.md) if setup is missing.

For a completed brief and one still, omit the thumbnail. Workspace HTML can refresh local history, so check the inbox is approved first.

```sh
python kit.py --workspace "$WORKSPACE" first-ad "$PRIVATE/ad.png" --no-preview --output "$PRIVATE/review"
```

Read `review.html`. Use [first campaign](../../docs/first-campaign.md) for two stills or [prepare and review](../../docs/workflow.md) for ordered cards, video or existing batches. Require separate thumbnail rights. Check every video manually.

Preserve **Hold**, **Refine** or **Ready**. Ready goes to a human reviewer. Keep uncertain claims, rights and marks open. Give the top [fix](../creative-critique/SKILL.md), its exact location and a recheck after export. Pass `draft.json` to [compare](../compare/SKILL.md) only with delivery evidence.

For [tag quality](../../docs/calibration-playbook.md), check coverage, agreement and evidence per field. For [similarity calibration](../../docs/calibration.md), split whole source families and freeze criteria before an evaluator runs the sealed test once. Report misses and uncertainty without changing policy.

```sh
python kit.py --workspace "$WORKSPACE" calibrate "$PRIVATE/batch.json" "$PRIVATE/labels.json" --html "$PRIVATE/thresholds.html"
```
