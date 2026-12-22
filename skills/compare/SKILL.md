---
name: compare
description: Map a daily ad CSV to exact creative revisions, preview the match or compare results within campaigns.
---

# Compare results within campaigns

Read the [assistant guide](../../docs/assistant-guide.md) and [agent quickstart](../../docs/agent-quickstart.md) relative to this file. Use the quickstart’s command prefix and fresh, absolute paths for outputs outside the kit and plugin cache. Stay offline. Never upload files.

Without inputs, show how campaign mix reverses the ranking on the [fictional board](../../examples/board/groups.html).

Use the [local CSV wizard](../../docs/import-wizard.md) with approved daily aggregates. Keep personal data and provider IDs out of chat. Save normalized delivery outside the inbox. Reconcile dates, aliases, exact versions and totals. Leave missing outcomes blank. Never guess a mixed day.

**Drafts.** Split by actual status (`active`, `recent` or `archived`). This preview assumes historical use.

```sh
python kit.py --workspace "$WORKSPACE" match "$PRIVATE/review/draft.json" "$PRIVATE/delivery.csv" --status archived --output "$PRIVATE/result"
```

Show scope, cutoff, timezone, mappings, duplicates, matched and excluded rows and spend, including unmapped versions. Confirmation writes workspace history and can refresh the inbox. Stop after the preview. Only the operator should verify the source and repeat with `--confirm CODE` from the exact preview. Preview again after any change. Check the receipt and `result/board.html`. [Complete inventory](../../docs/first-campaign.md) requires a separate human check.

**Already verified.** Skip matching. With an approved inbox, build the [board](../../docs/board.md).

```sh
python kit.py --workspace "$WORKSPACE" board "$PRIVATE/verified-batch.json" "$PRIVATE/delivery.csv" --output "$PRIVATE/board.html"
```

[Compare](../performance-diagnosis/SKILL.md) like markets, groups, placements, formats, periods and attribution. Show denominators, currency, coverage and exclusions. Sum numerators and denominators within each comparable group before dividing. Leave rates undefined for a zero denominator. Report how often luck alone would give a result this unusual. The board says so when you compare two ads inside one campaign. Report one observed difference and a testable alternative explanation. Leave causal conclusions to a valid study and [learn](../learn/SKILL.md) from its review.
