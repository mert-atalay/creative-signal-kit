# When should a pair reach a reviewer?

A team may welcome the same photograph in a deliberate headline test and want a warning when two different photographs repeat one sales pitch. Decide which feature merits a second look before choosing a cutoff. The kit learns no platform rule and never changes your policy.

## Try the offline example

Open [the threshold report](../examples/thresholds.html) in a browser after extracting the project. On **Artwork**, compare precision and recall on each split. Expand **Inspect pairs and the current rule** to find the two mistakes and see how the existing cutoff behaved on the same test. The page has no tuning controls.

From the repository root with [Python installed](commands.md#install-the-cli), run

```sh
python kit.py calibrate examples/calibration/batch.json examples/calibration/labels.json --html private/thresholds.html
```

The [batch](../examples/calibration/batch.json) has **invented** vectors and file fingerprints. The [review labels](../examples/calibration/labels.json) specify six development pairs and six separate test pairs. These tiny samples teach the workflow. They provide no evidence about an embedding model or a useful threshold for your business.

| Screen | What happens in this example |
|---|---|
| Visual | A cutoff of 0.75 fits development. In the test, it misses `test-c` with `test-d` and incorrectly flags `test-e` with `test-f`. The tool abstains. |
| Message | The toy scores pass the checks. The result stays `example_only`. |
| Joint | A missing score on a positive pair reduces recall and coverage. The tool abstains. |
| Perceptual hash | A distance of six bits passes on invented examples. One undecided label stays out of the counts. |

## Calibrate your own screen

1. **Write the question for each view.** For example, visual can mean “Would a viewer recognize the same composition?” Message can mean “Do these sell the same benefit with the same proof?” Joint can mean “Do the artwork and copy together make the same pitch?” For hash distance, ask whether **any one** pair of cards visibly reuses the same artwork. Include counterexamples such as a shared logo on very different scenes. Use `true`, `false` or `null` for each view. Null means the reviewers could not judge the pair.
2. **Build a representative sample.** Prepare a [batch](workflow.md) with real file bindings and [matching embedding recipes](embeddings.md). Label pairs independently of scores and outcomes. Include actual repeats, deliberate changes, borderline examples and visually similar ads with different promises. Check major formats, languages and markets separately. Precision and expected review workload depend on how often repeats occur in the sample.
3. **Separate the sources.** Use the example label file as a template. Set `workspace_id`, `rubric_version` and `synthetic` accurately. Give every paired revision a source family in `families`. Group crops, translations, reshoots and derivatives manually. Keep entire families in one split. The tool also links shared concepts, executions, parent revisions, file IDs, file digests and identical normalized copy, including indirect links. It rejects duplicate pairs, split leakage, incomplete bindings, incompatible vector spaces and pairs outside the [review scope](andromeda.md).
4. **Freeze the checks.** Set the grid and criteria before opening the test answers. Specify minimum scored pair and family counts per class, class coverage, minimum precision and recall, maximum false-positive rate and relative error costs. Increase `false_alarm_cost` when unnecessary alerts are disruptive, or `miss_cost` when missed repeats matter more. These weights are units of harm, independent of currency.
5. **Run once with the sealed test.** Have an evaluator combine the frozen development and test labels in a private file. Run `python kit.py --workspace private/my-brand calibrate private/batch.json private/labels.json`. Append `--html private/my-thresholds.html` to save an offline report in addition to JSON output. Use a new filename. Both outputs contain revision IDs and belong in private storage.

## Read the result

For each channel, the kit evaluates the supplied grid on development only. Cosines trigger at or above the threshold. Minimum perceptual hash distance triggers at or below it. Among candidates that pass all checks it minimizes weighted errors, breaking ties by higher precision, higher recall and then the stricter cutoff. If none pass, the test metrics stay hidden. Otherwise the chosen candidate and the current policy are both evaluated on the same test data. A failed test never triggers a search for a different cutoff.

- **Precision** counts true matches among flags. **Recall** counts flags among all known matches. A missing score for a known match counts against recall and carries the miss cost. The confusion counts cover scored pairs only. `review_pairs` separates missing scores, false alarms and misses.
- **False-positive rate** counts false alarms among scored negatives. Coverage reports the scored fraction separately for each reference class. Unlabelled pairs do not become negatives. A rate with no denominator is null.
- **Review** means a candidate met the configured point estimates. Compare its errors with `current_test` before acting. **Abstain** means at least one check failed. See `failed_checks` for the affected metric. A candidate value can remain visible after a failed test for diagnosis.

These screens are assessed separately. Check the resulting end-to-end alert volume and deliberate-test exceptions before changing a policy. Pair counts can exaggerate the amount of independent evidence when many pairs share one asset. Family counts describe distinct source groups touched by scored pairs. Use the [evaluation protocol](evaluation.md) for uncertainty, independent test blocks and real release decisions. Retire any test set whose errors guide changes. Recheck when the model, processing recipe or mix of ads changes.

## Keep results tied to the tested embedding space

Use the exact vector space identifiers returned for each view, including the model, transform and dimension conventions. After review, a policy owner can set `policy.similarity_spaces` with the three keys `visual`, `message` and `joint`. Set each to its approved space ID. If a pair uses a different space the review skips that score, even if the two vectors match each other. Calibration rejects a conflicting policy. Without a pinned policy the comparison still requires matching spaces within each pair. Refresh the evaluation after an encoder change.
