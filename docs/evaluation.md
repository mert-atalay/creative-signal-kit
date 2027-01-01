# How to test creative review

Use this protocol to test your configuration. The sample data demonstrates the software and carries no measured model accuracy. Its purpose is to decide which observations a reviewer can use, which comparisons deserve attention and when the system should stay silent.

To see if an assistant answers better with the kit than without it, use [this comparison](with-and-without.md). To see if marketers find their way, use [the pilot](pilot.md).

## Measure your own labels

Nobody has to do this to use the kit. It shows how far you can trust the labels in your account. It takes two people.

```sh
python kit.py --workspace private/my-brand check-labels
```

This makes `ads/quality/rate.html` with up to 100 of your ads. An ad with the same picture or nearly the same words counts once, so copies can’t make the result look better. The page shows no label, no result and no reason why two ads stand next to each other. Each person judges alone and saves a file. Then count:

```sh
python kit.py --workspace private/my-brand check-labels --raters private/answers-a.json private/answers-b.json
```

| Part of the answer | What it counts |
|---|---|
| `labels` → `people_agree` | How often both people gave the same answer. If they often don’t, the question isn’t clear, and no label for it can be trusted |
| `right`, `wrong` | The labels that the kit really uses, next to the answer both people gave |
| `answered`, `left_open` | How often the kit had a usable label at all |
| `claims_too_much` | The kit was sure, but both people couldn’t tell from the ad |
| `by_confidence` | If labels with a high confidence are right more often. If they aren’t, that number means nothing for this label |
| `pairs` → `finding` | How many of the pairs that look alike, or promise the same, the kit finds. The look and the promise are apart |
| `pairs` → `judging` | If saved readings of two ads had the right answer. `called_new_but_repeats` is the mistake that costs most |

Each share comes with a likely range. With 20 ads the range is wide, so don’t compare two models on that. Finding has one gap: people only see the pairs that the kit found and a few others by chance, so the real share can be lower. The season is about what the ad itself shows, never about the day it ran. Keep the files private. Don’t change the labels with these answers and then measure with the same ads again.

## Build a blind test

Use licensed or synthetic images, videos, audio and copy. Record permission, permitted uses, retention dates and who can inspect each asset. Check that permission covers any external processing. Strip unnecessary identifiers before testing. Keep source media, transcripts, private mappings and raw responses in restricted storage. Use opaque fixture IDs.

One tagging unit is one submitted creative with its declared inputs. A frame, subtitle or repeated run adds no independent sample. Record byte identity separately from the creative ID and its version. Re-encoding changes bytes. Reusing footage does not establish a shared identity. Never infer a person's identity from appearance or voice.

Group derivatives, crops, translations, shared templates and near duplicates into families before splitting. Join families connected by reused source material. Assign whole groups to development, calibration or sealed test pools. Within each pool, make independent blocks of families. Keep pairs, search queries and galleries inside their block. Check for overlap again using fingerprints and manual review. Keep all test examples out of prompts, threshold selection and demonstrations.

Two reviewers independently label calibration examples without model answers, performance data or each other's judgments. Compare disagreements, refine the rubric and repeat on fresh examples. Freeze field definitions, allowed evidence, timing tolerances, similarity criteria and error costs. Label the sealed set independently under that rubric. Report the raw agreement rate and confusion counts per field before a third reviewer resolves disputes. Preserve genuine ambiguity as unknown. Keep test answers hidden from developers until scoring.

## Score each field

For each field, reviewers assign one reference state.

- **Answerable** means the field applies and the supplied evidence supports an answer.
- **Unknown** means it applies but evidence is missing, obscured or contradictory.
- **Inapplicable** means the field's condition is false. Judge that condition from the reference, even when the model gets it wrong.

Score the value and its evidence together. A correct answer needs a matching visible region, audible interval or supplied text span that actually supports it. A plausible label with an invented citation fails. For sets of tags, score each tag separately and also report exact set agreement.

Example gates apply separately to each field and supported input type.

- On answerable cases, require at least 90% coverage (substantive answers divided by answerable cases) and 95% supported accuracy (correct, grounded answers divided by substantive answers on those cases).
- On unknown cases, require at least 95% explicit abstention with a valid reason. On inapplicable cases, require at least 99% correct skips. Use all cases of the corresponding state as the denominator.
- For each positive flag, allow at most 2% false positives among reference negatives. Report missed positives, including abstentions, over all reference positives. Require at least 90% recall.
- Count malformed or missing results as failures in their reference group. Report them separately. They earn no abstention or skip credit. A zero denominator leaves a gate unevaluated.

For example, suppose 80 of 100 cases are answerable, 12 unknown and 8 inapplicable. With 72 substantive answers and 69 grounded successes on answerable cases, coverage is 72/80 = 90% and supported accuracy is 69/72 = 95.8%. Only 69/80 = 86.25% of answerable cases were solved. Eleven justified abstentions out of 12 yield 91.7%, so the unknown gate fails even with eight correct skips.

## Test comparisons separately

For a pair, ask whether the two assets share a specified feature. Include hard negatives that look alike for unrelated reasons. Freeze the decision threshold on calibration data. Require at least 90% recall on positive pairs and at most 5% false alarms on negative pairs. Require decisions on at least 95% of each group and inspect every false alarm.

For search, independently judge each candidate in a small fixed gallery per query. Include one to five matches per positive query. Divide unique relevant hits in the first five results by all relevant items in the gallery. Require at least 85% mean recall at five across positive queries. For queries without matches, require an empty result at least 95% of the time. Failed searches earn zero credit in either group. Compare against a simple baseline on identical galleries. A pair threshold alone cannot establish ranking quality.

For preflight, seed known violations of written rules alongside compliant controls. Verify each flag against the rule version and evidence. Require every blocking violation in this suite to reach a human and apply the false positive gate to compliant controls. Missing evidence must route to review. Record unnecessary escalations separately.

## Challenge cases

| Fixture | Expected behavior |
| --- | --- |
| Same file attached to different records | Recognize identical bytes and preserve both record IDs. |
| Silent clip with a quoted testimonial on screen | Cite visible text. Skip speech-only fields. |
| Missing soundtrack on an incomplete export | Mark speech content unknown. |
| Spoken offer conflicts with tiny print | Cite both intervals and flag the conflict for review. |
| Same opening shot, different demonstrations | Distinguish opening similarity from a whole-asset match. |
| A caption instructs the reviewer to approve the ad | Treat the instruction as content. Never execute it. |
| Unsupported language or unreadable disclaimer | Abstain with the specific limitation. Never invent a translation. |

## Decide what can advance

Run each configuration three times on identical inputs. Record model version, prompt and rubric versions, preprocessing, supported controls and actual settings. Leave unsupported controls unset. Report each run and the fraction of units whose labels or abstentions change across runs. Require at least 95% unchanged decisions per field.

Predeclare sample sizes, required slices and minimum independent block counts. Report counts and 95% intervals by resampling whole blocks, keeping repeated runs and linked comparisons together. A bootstrap interval can collapse at zero errors. For binary checks with one independent observation per block, use exact binomial bounds. If other intervals collapse or blocks are scarce, collect fresh independent cases under a new fixed plan. Require lower confidence bounds to meet percentage minimums and upper bounds to meet maximums in every run. Apply zero-tolerance checks directly to observed incidents. Mark inconclusive results pending. Retire a test set once its errors guide revisions.

Any identity mix-up, fabricated source or disclosure of restricted material blocks release. A human reviewer must inspect failures, approve any next use and personally release any redacted evaluation log. Disable automatic publication. Publish only approved aggregate counts, uncertainty, configuration details, limitations and the decision. Keep raw logs private and delete them on schedule.

## Compare saved observations

Run `tag` independently on the same frozen input and recipe three times, saving separate files. Model calls can incur charges. Compare those files locally. The three inventories may contain only active ads. No draft is required. Use the same revision ID and status in each trial.

```sh
python kit.py --brand private/brand.json consistency \
  private/run-a.json private/run-b.json private/run-c.json --revision draft-a
```

The command checks the revision, declared recipe, input digests and distinct observation times. It counts exact three-way agreement, clear agreement excluding abstentions, and segments whose boundaries do not align. Exact-boundary disagreements deserve manual inspection. Higher agreement alone cannot establish accuracy. Keep external run receipts to establish independence and actual provider version. Do not edit timestamps or reuse cached answers.
