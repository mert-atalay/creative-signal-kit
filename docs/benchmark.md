# Which creative tags can reviewers trust?

Use a labelled set to compare models on one prompt, or prompts on one model. Score each field separately for stills, carousels and video. A reliable logo label tells you little about a model's judgment of the main sales angle.

## Try it offline

Run from the repository root with the [environment active](../README.md#run-locally). Pick a new folder. The builder creates three fictional PNGs, a blind batch, reference labels and authored answers. No credentials, model calls or downloads are involved.

```sh
python examples/benchmark/build.py private/benchmark-demo
python kit.py benchmark private/benchmark-demo/manifest.json --html private/scores.html
```

Open the HTML to compare candidates by field and expand a row’s checks. The CLI also prints detailed JSON. [See the bundled synthetic report](../examples/benchmark.html).

Look under `methods` → `toy-a` → `fields` → `frames.visible_cta` → `static`. In the second run a text action is classified as absent. The confusion table counts that mistake. Only two of the three cards keep the same decision across runs. In `toy-b`, the primary angle stays stable even though one answerable card gets no substantive answer in any run. These are scripted examples. Neither result estimates the quality of a real model.

## Choose the decision first

Edit a private copy of the [criteria](../examples/benchmark/criteria.json) **before** inspecting predictions. Choose the smallest set of tags that will affect a decision. A retailer could add `axes.offer_type` to audit promotion grouping. A service business might add `axes.proof_type` to find ads that rely on testimonials. Use the exact keys and labels in your [taxonomy](../config/taxonomy.json). Each field needs a short `goal` and one `kind`.

| Kind | Example | What the evaluator does |
| --- | --- | --- |
| Measured | `geometry.text_area` | Computes the union of supplied copy, subtitle and CTA boxes on each image. Overlaps count once. Reports mean canvas fraction and missing coverage across image parts. |
| Judged | `frames.text_density`, `frames.brand_mark`, `frames.visible_cta`, `axes.angle` | Compares normalized observations with independent reference labels and optional human evidence checks. |
| Descriptive | `frames.style` | Documents a browsing or review use. Excluded from scoring and gates. |

Text area requires human or layer bounds for all supplied text regions. With no boxes or any unverified text box the measurement stays missing. Confirm that the boxes cover **all** visible text. The method cannot detect omitted regions. It measures rectangles, excludes logo regions and skips video. It cannot establish actual ink coverage, legibility, authorized branding or a platform policy violation. Keep the model's density judgment separate.

## Freeze a fair test

1. Prepare an untagged kit batch with `vision: null` and a byte digest for every part. Make a private copy of the generated `plan.json`. Its `brand`, `taxonomy`, `batch`, `criteria` and `labels` values point to JSON files relative to that plan. The benchmark uses these files independently of global CLI options.
2. In `cases`, assign every revision one `family` and `split`. Set top-level `split` to `development`, `calibration` or `test`. Shared family, concept, execution, parent links, asset IDs or identical bytes cannot cross splits. Related inputs must have the same family. Group templates, edits, translations and reused footage manually. The checks cover only the supplied registry and cannot find every derivative or leaked prompt example.
3. Have two reviewers label the selected split independently, without model answers or business outcomes. Resolve disagreements under a frozen rubric and preserve uncertainty. Follow the [blind evaluation protocol](evaluation.md). Keep the answer key away from the tagging process.
4. Use the [Gemini comparison runner](model-runs.md) or collect separate kit batches through another observer. The runner previews the workload offline and requires explicit authorization for upload. For a quick repeatability check on just one revision, use [consistency](evaluation.md#compare-saved-observations).
5. Run `python kit.py benchmark PATH_TO_MANIFEST` locally. Keep inputs, labels, method names and results private. Inspect every high-cost error against the original file.

### Labels

The answer key is a JSON array. These rows illustrate independent reference states.

```json
[
  {"revision_id":"spotlight","field":"axes.angle","state":"answerable","value":"benefit"},
  {"revision_id":"offer","field":"axes.angle","state":"unknown"},
  {"revision_id":"spotlight","field":"frames.camera","part":1,"state":"inapplicable"},
  {"revision_id":"clip","field":"frames.visible_cta","part":1,"start_ms":0,"end_ms":2000,"state":"answerable","value":"absent"}
]
```

Supply each judged axis once per selected revision and each judged frame field once per image part. For video, label at least one nonoverlapping interval per part and judged field. Use half-open millisecond intervals. The scorer matches exact boundaries. A shifted interval counts as missing and needs inspection. Additional predictions outside the labelled windows receive no score. Freeze windows before seeing any answers. Use `unknown` when the field applies but the evidence cannot decide it. The matching model output is `unclear`. Use `inapplicable` only when a precondition is false. A visible absence can be an answerable label.

### Candidate files

The scoring manifest extends the blind plan with a `methods` object. The example builder writes a complete manifest. A single entry looks like this.

```json
{
  "candidate-a": {
    "recipe": {
      "provider":"local", "source":"model", "model_ref":"observer-a",
      "locale":"en", "prompt_version":"tag-v1", "settings":{"preprocessing":"original_bytes"},
      "prompt_digest":"0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
    },
    "runs":["a-1.json","a-2.json","a-3.json"]
  }
}
```

Replace the placeholder digest with the SHA-256 of the actual frozen instructions and generation schema. Record supported controls and preprocessing under `settings`. The top-level `comparison` defaults to `model`, which holds prompt version and digest fixed. For `prompt`, hold model and provider fixed. Both modes hold source, locale, settings, brand, vocabulary and input revisions fixed. The output includes hashes of the frozen files' JSON values and each recipe. They identify declared configurations. Keep external receipts to verify the actual provider version, submitted prompt and independent, uncached attempts.

Each run file is a normalized kit batch for the same inputs. Supply exactly three files in trial order. Successful observations must have distinct timestamps per revision within each method. A failed attempt should leave `vision` null. Missing files, absent units and null observations count as missing. Malformed JSON or an invalid batch envelope fails the run. Invalid vision, including a broken evidence reference, fails that unit across all judged fields. Changed inputs, ambiguous identities, duplicate observation times and recipe conflicts stop the comparison. Never edit timestamps or substitute a preferred rerun.

If you have a verified cost for all attempts of one method, add `"cost":{"currency":"USD","total":1.25}` alongside `runs`, replacing the illustrative value. The evaluator reports it unchanged. Unknown costs stay null.

### Human evidence checks

A schema-valid citation can still be irrelevant. Inspect the cited region, copy or audio against the actual source for each matching answer. Check that each correct abstention has an adequate reason, using the original review record when necessary. Leave the decision unreviewed if you cannot verify it.

Optionally set a method's `reviews` to a private JSON file containing an array of the same locator fields as the labels plus `trial` (1–3), `supported` (boolean) and `vision_digest`. Bind each decision to the exact observation. For example, this snippet prints the digest for the first revision of the first fictional trial.

```python
from src.creative_signal.benchmark import digest
from src.creative_signal.contracts import read

unit = read("private/benchmark-demo/toy-a-1.json")["units"][0]
print(digest(unit["vision"]))
```

A decision row for this observation would have `revision_id` set to `spotlight`, `field` to `axes.angle`, `trial` to 1 and `vision_digest` to the printed string. Set `supported` true only after checking the citation. Duplicate and stale decisions are rejected. For frame decisions include part and any interval exactly as in the label file.

## Read the results

| Metric | Denominator and interpretation |
| --- | --- |
| `coverage` | Substantive predictions divided by answerable cases. |
| `accuracy` | Matching labels divided by substantive answers on answerable cases. |
| `usable`, `usable_coverage` | Answers the kit would really use, which means sure enough and with the evidence it asks for, divided by answerable cases. The `coverage` gate uses this one. |
| `usable_accuracy` | Matching labels among the usable answers. It stays empty if there are none. |
| `solved` | Matching labels divided by all answerable cases, including missed ones. |
| `supported_accuracy` | Matching answers with accepted evidence divided by usable answers. Pending while any matching answer lacks review. |
| `abstention`, `justified_abstention` | Explicit `unclear` predictions on unknown cases, then the fraction of all unknown cases with a verified abstention. |
| `correct_skip` | Correct `inapplicable` decisions divided by all inapplicable cases. |
| `stability`, `disagreement` | All three valid decisions agree or diverge, respectively, divided by all reference locations. Incomplete triples receive neither credit. |
| `usable_stability` | All three decisions agree and the kit would use each of them. The same answer can be sure enough in one run and not in the next. |
| `confusion` | Reference label first, then predicted label and count. Missing and malformed predictions have separate columns. |

Rates are fractions. A zero denominator yields null. Each gate compares the point estimate in **every** run with the configured minimum, except stability and the family minimum which apply to the whole field and format. A miss gives `below`. An unevaluable rate or too few independent families leaves that check `pending`. Missing results earn no credit. Repeated runs and video segments never add families.

These checks are screening aids. No confidence intervals, automatic winner, brand clearance or publishing decision are produced. Inspect weak classes and missing slices, calculate uncertainty by independent blocks as described in [evaluation](evaluation.md), and use a fresh sealed set after tuning.
