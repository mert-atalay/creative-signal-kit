# A practical Gemini calibration session

**Question for the first review** — which labels can someone use to make a real decision about an ad? Start with [compact tagging](../config/focus.json) and request the full set only where a reviewer can name a decision the extra evidence changes.

![Field-level benchmark for a synthetic run](benchmark-preview.png)

## 1. Decide how to resolve a tie before showing examples

The compact vocabulary contains seven angle choices and two abstention states. Judge the main reason to care in the payoff. A question in the first line tells you how the hook works, not necessarily why someone should act. A visible demonstration can support several kinds of promise.

| Primary reason | Use when the deciding cue is… | Near miss |
|---|---|---|
| How it works | The steps or mechanism itself | A polished product close-up with no process |
| Benefit | A tangible result for the customer | A list of parts without a result |
| Reassurance | A named worry resolved with proof | A question with no specific risk |
| Value | An explicit trade-off in cost or resources | A vague claim about quality |
| Local relevance | A specific place or access condition central to the choice | A location in the footer |
| Identity | A self-described role, community or occasion central to the appeal | Guessing personal traits from a photo |
| Discovery | An unusual detail or reveal is the payoff | Curiosity used only to introduce a different payoff |

If two explanations remain equally plausible, record `unclear` and describe what would disambiguate them. Use `inapplicable` only if the question cannot apply. Keep the original richer vocabulary for previous runs. Never silently remap old observations. Version any custom rules.

## 2. Separate facts from interpretation

Choose the checks in [criteria.json](../examples/benchmark/criteria.json). A measured rectangle is geometry. A model saying the text looks crowded is a judgement. A visual style may be useful for browsing without deserving a quality gate. For each new check define one reason to collect it, what counts as evidence, and the cost of a false alarm. The wizard writes a compatible starting criteria file. Do not score a field missing from the selected vocabulary.

## 3. Build a small development set

Use independent reviewers with permission to see the assets. Show one example, one boundary case and one genuinely unanswerable case per decision. Use separate ordered media for carousels and clips with audio. Include small logos, cropped CTAs and text that appears only at the end. Test visibility separately from correctness of the local logo. Keep related crops, translated edits and near-identical templates in the same family.

**Practice on the synthetic set** using the [benchmark guide](benchmark.md). It contains intentional mistakes and one family. It cannot demonstrate generalization.

## 4. Change one thing at a time

| Trial | Hold fixed | Change | Decision |
|---|---|---|---|
| Model | Prompt, example text, media, rules, response shape | Available model ID | Which supports the important fields within the operating cost? |
| Prompt | One exact model ID, schema, input pool | A small set of trusted development examples | Do boundary cases improve without losing abstention? |
| Field set | Separate versioned benchmarks and identical holdout families | Full versus compact taxonomy | Inspect only shared definitions. Changes in meaning make direct comparisons invalid. |

Run the [bounded comparison tool](model-runs.md) in preview mode before using any key. It keeps the reference labels away from generation. Each candidate receives three trials with the same media. It leaves sampling controls at provider defaults. Some models ignore custom temperature settings. Structured output constrains vocabulary and shape but cannot ensure factual correctness or identical predictions. [Google sampling guidance](https://docs.cloud.google.com/gemini/platform/models/capabilities/content-generation-parameters) · [Structured output](https://ai.google.dev/gemini-api/docs/structured-output)

For a prompt trial use short, trusted **text** examples like the following, reviewed and adapted to your industry. The optional example file is sent to the provider. Never include a held-out answer or real customer detail. The runner accepts text examples, not reference-image attachments.

```text
Cue: A customer asks if repairs require replacing the entire item.
Payoff: A technician demonstrates that just the worn part comes off.
Decision: reassurance. Evidence: specific worry and answer.
Boundary: if the ad opens directly on the repair steps with no stated worry,
use how_it_works. If the object is obscured, do not infer success.
```

## 5. Read the results

Start with the weakest field on the hardest format. Compare substantive coverage, accuracy among answers, total solved fraction and the share supported by a person’s evidence review. A stable response can be wrong. A model can improve apparent accuracy by answering fewer questions. Missing evidence checks are pending. Malformed outputs cannot silently disappear. Inspect false positives, class balance and paired disagreements before cost. Use the [evaluation protocol](evaluation.md) to set uncertainty and minimum independent family counts before the holdout.

Do not promote a method based on one score. Keep untrusted fields advisory or off. Preserve a versioned reference set, review decisions, evidence restrictions and rollback path. Reassess after changing the provider, model revision, taxonomy or input processing. Manually record actual costs and currencies when known.
