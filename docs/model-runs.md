# Compare Gemini observers

Use this runner to ask one question at a time. Which model tags the same copy and media most reliably? Or does one model do better with a few reviewed examples? The runner prepares three fresh observations per selected revision and method. It makes no accuracy claim.

## Try the offline preview

From the repository root, with the [Python environment](../README.md#quick-start) active, build a new fictional benchmark. If you already built it, skip the first command.

```sh
python examples/benchmark/build.py private/benchmark-demo
cp examples/model-run.json private/benchmark-demo/model-run.json
python tools/compare_models.py private/benchmark-demo/model-run.json
```

The example uses two placeholder models and three images. The preview checks the blind plan, criteria, declared rights, file digests and Gemini request sizes locally. It should show 18 planned calls and zero attempts. It needs no credentials, creates no run files and never opens the answer key. It cannot verify provider access, pricing or model compatibility.

## Freeze the comparison

For real work, [design and label the test](evaluation.md) before collecting observations. Keep the reference labels sealed with your evaluator. Start with the blind `plan.json`, without `methods` or model answers. Set the split and assign related revisions to the same family. The plan points to the batch, brand, taxonomy, criteria and eventual labels file relative to the plan itself.

Copy [model-run.json](../examples/model-run.json) to a private directory. Resolve `plan`, `media` and optional `examples` relative to that copy. List exactly the selected revisions, each with every file in card order. Use neutral method names suitable for the aggregate report. Check your provider account for available model IDs.

- **Model comparison.** Set `"comparison": "model"` in the plan. Give each method a different model and the same instructions. The runner rejects a simultaneous change of prompt and model.
- **Prompt comparison.** Set `"comparison": "prompt"` in the plan. Give all methods the same model. Replace the `methods` object in the runner config as shown below, substituting one actual model ID in both entries.

```json
{
  "base": {"model": "gemini-replace-a"},
  "with-examples": {"model": "gemini-replace-a", "examples": "reviewed.txt"}
}
```

Only use trusted, human-approved examples from the development pool. The file is included verbatim after trimming outer whitespace, up to 8,000 characters, in the system instructions before the [tagging skill](../skills/evidence-tagging/SKILL.md). A short example can pair a specific visible cue with a label, anchor and a reason to abstain on a related label. Remove names, identifiers, links, credentials, raw provider replies and held-out material. Review everything in the file. The runner rejects a direct reference to the sealed labels file. It cannot detect copied answers or redact sensitive text.

## Authorize a bounded run

Preview again after editing. Read the [Gemini data flow and limits](gemini.md). Google receives the original selected media including audio and metadata, supplied ad copy, part facts, locale, label vocabulary, schema and shared instructions including any examples. Label files, evaluation goals, performance, earlier answers, local paths and the full brand file stay local. Verify permission for this exact transfer and retention. Have your secret manager provide `GEMINI_API_KEY` in the environment.

Only after those checks, choose a **new private directory** and an explicit call ceiling. The example below permits up to 18 calls. The limit counts attempts. Set separate spending controls with the provider. Provider charges may apply even on a timeout. A smaller ceiling than the planned call count stops the comparison before upload.

```sh
python tools/compare_models.py private/benchmark-demo/model-run.json \
  --allow-upload --max-calls 18 --output private/model-trials
```

Each trial cycles through all methods. The runner checks the original bytes again before each observation. It pins the skill and examples, fingerprints the system instructions and JSON generation schema, and saves the requested model ID. Sampling controls, including temperature and seed, stay at provider defaults. Keep separate receipts for actual model versions, independence and costs. Aliases and provider behavior can change.

## Score and inspect failures

```sh
python kit.py benchmark private/model-trials/manifest.json
```

The evaluator needs the original sealed labels at the referenced location. The private directory holds the manifest, frozen inputs, criteria, six trial batches for the example and an `attempts.jsonl` log. Files use owner-only permissions on POSIX. Restrict directory access separately on other systems. Do not publish these files.

A started observation ends as `accepted` or `observation_error`. Acceptance means the answer passed structural checks. An `input_error` means a local file check failed before that attempt. Failed observations have null vision and remain in the denominator. The runner exits with status 1 after recording such failures. There are no automatic retries. An interrupted process can leave a start without a finish and an incomplete batch. Inspect the log and provider billing before deciding whether to start a new experiment. Never fill gaps with selected reruns.

Review evidence and abstentions before interpreting per-field scores. Agreement across runs alone cannot establish accuracy. The tiny fictional example tests the workflow only. Keep results private until a reviewer clears any aggregate summary for release.
