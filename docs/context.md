# One evidence base for people and agents

For the automatic path, use [workspace learning](learning.md). The commands below are for direct ledger management, dated replay and more detailed exports. To adopt a compatible existing ledger, use `learn init --db PATH` with that workspace before creating another ledger.

The local context layer retains dated creative revisions, visual observations, aggregate delivery, review events and human decisions. Import a new increment when your source changes. Read the same evidence as an offline page, a short brief, a compact agent packet or a full machine export. No background sync or model account is required.

[![A synthetic context snapshot with traceable comparisons](context-preview.png)](../examples/context/index.html)

## Choose your workflow

| Reviewer | Start here | What happens next |
|---|---|---|
| Human | [Interactive summary](../examples/context/index.html) or [briefing](../examples/context/briefing.md) | Expand evidence, decide whether a test is useful, and record the decision. |
| AI through your own tools | [agent.json](../examples/context/agent.json) and the [selection skill](../skills/evidence-selection/SKILL.md) | Request only structured, evidence-linked choices. Validate the result locally. |
| Human with AI assistance | Preview a scoped writing packet | Approve the exact inputs, choose a drafting model, check its output and keep a control. |
| Data team or retrieval system | [Full snapshot](../examples/context/context.json) or [standalone JSONL](../examples/context/records.jsonl) | Index each record by workspace, snapshot and type. Trace a suggestion back to the exact observations and results behind it. |

## Reproduce the example offline

Run after [installation](../README.md#run-locally). The example inputs are fictional. The output directory must be new.

```sh
python kit.py context ingest examples/board/batch.json \
  --db private/history.sqlite --delivery examples/board/delivery.csv
python kit.py context export --db private/history.sqlite \
  --as-of 2026-05-02 --output private/snapshot
python kit.py context evaluate private/snapshot/selection.json \
  --db private/history.sqlite --as-of 2026-05-02
```

Open `private/snapshot/index.html`. The example compares two treatments within each eligible group. It does not prove why the observed response differed. The provided selection is intentionally set to abstain.

Re-run the first command with identical data. Every added count should be zero. To add feedback, supply the exact batch and pass `--feedback private/event-a.json private/event-b.json` with verified events downloaded from the review. Feedback belongs to a finding, not an approval. A same-key conflict rolls back the entire increment. See [ledger semantics](ledger.md) for when a correction supersedes an earlier fact.

**Your brand.** Put `--workspace private/my-brand` before `context` for all commands, and replace example data with material from that workspace. Use a separate database per workspace and [policy version](history-upgrades.md). Export again to a fresh directory when data changes. Filtering a packet is not access control. Restrict input data and storage permissions to the intended team before processing.

## Trace a recommendation

In the [sample brief](../examples/context/briefing.md), Northport’s Field ad earned a 1.70% outbound click rate and Detail earned 1.64%. Which opening should the designer test next? You can inspect the exact evidence before accepting a suggestion.

- **Check the scope.** The fictional results cover March 30 to April 26, 2026, with a May 2 cutoff. The suggestion compares different openings. The performance gap alone cannot explain what caused it.
- **Follow a reference.** Find the Northport suggestion in [the stream](../examples/context/records.jsonl). Match each ID in its `evidence` list to an earlier row’s `evidence_id`. A `fact-` row gives the metric inputs and reporting scope. An `obs-` row gives the creative labels and observation source. Use the revision ID to find supporting card or frame references.
- **Narrow the next brief.** Use `--location northport --objective consideration` on the export. Both the brief and each delivery group must match the selected objective. If the only results came from awareness, the ad still appears with missing delivery for consideration. Omit the objective filter to inspect all uses separately.

### Read the JSONL without a companion file

Every `records-v1` line includes a workspace, context ID, kind and record. The first row holds snapshot metadata, filters and limits. Revision and evidence rows come before unmatched delivery, suggestions and decisions. Check the context ID before joining references. Keep revision-level annotation IDs local to that revision.

A later correction can replace an earlier result. The old decision then lists any superseded IDs under `historical_evidence`. Look up those IDs in the original archived snapshot using the decision’s `evidence_through` date. Only `evidence` refers to current rows. Keep earlier snapshots if you need to reproduce past decisions.

## Where suggestions come from

The snapshot includes intent, observed values, confidence, part and timing references, source dates, quality flags, usage counts and comparable totals. Raw copy, screenshots, secret URLs, reviewer names, account credentials, vectors and original ad files stay outside the ledger. Opaque aliases and commercial aggregates can still be sensitive.

- A mismatch between the intended and observed need is a question for the reviewer. Incorrect, irrelevant and review-request feedback prompts a check before using the revision. Low-confidence tags become unclear.
- The efficiency comparison requires active or recent, complete, verified, documented and claim-confirmed inputs. Both the batch and last delivery must be within 30 days, with at least seven observed days, no internal gaps and at least 1,000 impressions. The metric denominator needs at least ten units. These are example screening rules. They do not establish sample power.
- Each comparison uses different concepts within the same market, placement, format, objective, platform, account alias, currency, attribution rule, reporting timezone, cutoff and observed interval. Synthetic and nonsynthetic observations are separated. No other-location shortcuts. Measured differences generate **test hypotheses**. A difference can reflect audience mix, auction conditions or chance.
- The default metric is `outbound_ctr_pct`, or the workspace primary metric. For cost comparisons set `--metric cost_per_outbound_click`, `cost_per_inquiry` or `cost_per_qualified_inquiry`. Volume metrics remain visible without automatically ranking spend-driven volumes. Use `--location` and `--objective` for a narrower view. Use identical scope and metric options for decisions and evaluation.
- When evidence is too thin, keep missing results visible. Do not fill in unknown conversions. Later cutoffs update the corresponding days. Mixed reporting cutoffs remain separate. Never interpret totals as incremental lift.

New exports may also supply [campaign, ad set and comparison aliases](analytics.md#prepare-a-delivery-file). They are part of the measurement identity. Comparisons never cross these boundaries. If an ungrouped version has multiple uses in one scope, it stays visible for reporting and is withheld from draft guidance. A different group cannot inherit another campaign’s approved direction.

## Record a decision, then revisit

For a workspace use `learn decide` with its downloaded decision or pass `--workspace` before `context decide` and select the bound database. Both routes check the inbox and current evidence. Standalone ledger replay remains available for independent databases. A workspace history cannot be opened as a standalone decision writer or standalone drafting source.

Copy the suggestion ID from the expandable evidence section. Use the actual dates and role-authorized records. These examples use the fictional dataset. Replace `SIGNAL_ID` before running.

```sh
python kit.py context decide --db private/history.sqlite --as-of 2026-05-02 \
  --signal SIGNAL_ID --decision test --recorded-on 2026-05-03
python kit.py context decide --db private/history.sqlite --as-of 2026-05-02 \
  --signal SIGNAL_ID --decision inconclusive --reference study-one --recorded-on 2026-05-15
python kit.py context export --db private/history.sqlite --as-of 2026-05-15 \
  --output private/after-test
```

- Use `test`, `hold` or `discard` for a test proposal. A review-only item allows hold or discard. Resolve the underlying evidence before experimentation.
- Use `supported`, `contradicted` or `inconclusive` only for an actual completed test. Supply its private alias. The kit records a human assertion and cannot verify a study by alias. Record one decision per signal per calendar date. A change on a later day retains the earlier state.
- The next export removes decided items from the open selection. When new evidence revives the same comparison after a hold, discard or contradiction, the system asks for human review. Results do not automatically alter model weights, approval state, prompts, calibration criteria or spend. A human checks what is transferable.

## Use a controlled AI loop

The compact packet includes up to ten open suggestions and ten recent decisions, supporting observations and a bounded set of recent facts. Check `more_available` before claiming coverage. Use the full export privately for a deeper review. Only pass files to an approved processor.

1. Give the [selection skill](../skills/evidence-selection/SKILL.md) the permitted `agent.json` and [selection schema](../schemas/selection.schema.json). Keep unrelated history and private originals out.
2. Save the resulting JSON separately. Run `context evaluate` with the same database, date and filters. This validator checks the context ID, duplicates, unknown or already decided suggestions, evidence references, and prohibited test decisions on unresolved cases. A changed snapshot invalidates an old selection. Invalid selections exit nonzero. Abstention is reported explicitly.
3. Check the decision with a reviewer. Validation does not grade free-form prose, detect causal lift or prove creative quality. Use the [field benchmark](benchmark.md) for vision accuracy.
4. Prepare the next brief locally. This example restricts the packet to one location and one objective.

```sh
python kit.py packet concept-diversification examples/assignment.txt \
  --context-db private/history.sqlite --as-of 2026-05-02 \
  --location northport --objective consideration --output private/next-brief.md
```

**Workspace drafting.** Creative `packet` and `write` tasks check local history automatically. The brief sets the market, objective and customer need. Overrides cannot broaden them. The workspace adds only matching preset guidance to the writing request. Private history notes and financial results stay local. Review the full packet, including any assignment text you supplied.

**Standalone drafting.** The example above uses `--context-db` without a workspace. It includes a fuller evidence packet with selected aliases, dates, financial aggregates and decision references. Without an explicit database a standalone writing command reads no history.

To send history guidance or an explicit context packet to Gemini, use `write` with a fresh output, an available `--model`, **both** `--share-context` and `--allow-upload` and your own approved credential. Recheck the packet if anything changed. Fees may apply.

## Incremental learning discipline

Keep raw events, measured facts, model observations and accepted lessons separate. Review the feedback log regularly. Compare acceptance, false holds, incomplete inputs and minutes spent per batch with the previous workflow. Require a reviewed outcome and independent evaluation before promoting a new rule. Preserve the earlier settings and history for rollback. More records can improve the evidence available and can also reveal contradictions. They never guarantee a better recommendation.
