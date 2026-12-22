# Changelog

## 0.5.0 · 2026-12-21

### Try it

- Start with an offline decision about two fictional ads. Switch the outcome, compare both versions and edit the detail ad. The workflow map also opens each task separately.
- Run `uv run kit.py launch` or check local tooling with `uv run kit.py doctor --html private/setup.html`.
- Review one permitted image with `first-ad`. Use `match` to inspect exact delivery links, excluded rows, dates, currency and timezone before confirming a new board.

### Trust the result

- Group selection now edits only the visible ads. Draft IDs reserve space for all existing revisions in the supplied inventory, including unmeasured versions.
- Objective filters apply to actual delivery as well as intent. JSONL includes snapshot metadata, evidence and versioned references.
- Repeated tagging trials accept a complete, active-only inventory. Stable identifiers preserve multilingual audience and theme labels. Sending display labels to vision requires an explicit choice.
- Browser regression tests, a cross-platform test workflow and a separate synthetic demo package accompany the release.

### Updating from earlier versions

Regenerate old HTML reports to pick up editor fixes. Re-export scoped history and rebuild any downstream index that used older packets. JSONL readers should handle `snapshot` and `evidence` records and use `stream_version`. Retain earlier snapshots for historical references. Existing brand IDs remain valid.

## 0.4.0

Added a bulk draft editor, design handoffs and dated history for humans and assistants.

## 0.3.0

Connected the brand interview to brief preparation, review and reporting.

## 0.2.0

Added performance comparisons, onboarding examples and model calibration tools.

## Initial release

Local preflight, vision observations and daily delivery analysis.
