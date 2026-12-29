# Which vision labels can a comparison use?

**Evergreen requires coverage.** Every reviewer must cite all supplied copy, each complete picture and any video and audio intervals, with the relevant surfaces inspected. An excerpt with missing words cannot establish the absence of a seasonal cue. Earlier readings without that evidence stay visible for review and out of the confirmed group.

The vision agent records what an ad appears to show, say and ask of the viewer. The audit checks whether the cited evidence can support that type of label. It runs locally on existing observations. It never sends files, changes the original tags or grants approval.

A useful distinction for creative teams comes from [Hussain et al. (2017)](https://arxiv.org/abs/1707.03067). They annotated both the requested action and the reason the ad gives a viewer to act. Two ads can both say “Shop now” while offering very different reasons to buy. This kit keeps the call to action separate from the need, theme and angle.

## What can go wrong?

| A supplied observation | What the audit does | What a reviewer can check |
|---|---|---|
| A button is the only evidence for a customer need | Withholds the need | Find the phrase or scene that explains the benefit. |
| The post copy is the only evidence for a headline tactic | Withholds the tactic | Check the actual headline. |
| A hook cites only the final carousel card | Withholds the hook | Inspect the first card and the supplied opening copy. |
| A six-second segment cites only the last half-second for a demonstration | Withholds the video hook and excludes late framing from the opening | Cite a specific moment in the opening. Later labels remain available on their segment. |
| An ad with dialogue cites music and pixels as proof it works muted | Withholds the muted-comprehension judgement | Compare the actual spoken words against the visible message. |
| OCR finds “Explore” and the agent calls it a button | Withholds the button label without pixel evidence | Check the visual treatment. A platform button below an ad is separate. |
| A headline is cited as evidence of voiceover | Withholds the audio label | Listen to the clip and anchor the speech in time. Silence also needs audio evidence. |
| A short extract is tagged as the complete story | Reports missing intervals and withholds sequence-dependent labels | Check the opening, missing intervals, closing frame, audio and any qualifications. |

The rules are conservative choices in [the audit module](../src/creative_signal/vision_audit.py). For example, assessing muted comprehension requires both a visual anchor and audio evidence for comparison. A source match alone cannot prove the label is true. A model can describe the wrong object in a correctly formatted response. [Google's structured output guidance](https://ai.google.dev/gemini-api/docs/structured-output) recommends checking values after parsing.

## What counts as the opening?

For video, use the first segment beginning at zero in the first part, capped at 3,000 milliseconds. A media citation must fit entirely inside that window to support an opening hook, channel or visual treatment. A whole-clip interval longer than the cap is too broad. The supplied headline or post can still support a text hook. A mixed opening needs evidence for each claimed channel. The cap is a local evidence rule. It says nothing about viewer retention or how a platform ranks the ad.

The portfolio, comparisons, competitor review and draft guidance use the same opening check. An otherwise supported label can remain in the segment detail even when it cannot describe the opening. If the ad has voiceover, dialogue or synchronous speech, include the speech in the evidence for muted comprehension.

**Existing history.** Earlier stored video observations are withheld from new learning until reviewed again. Preserve the original record. Review the source and submit a fresh observation with a later timestamp. Replaying the identical batch cannot establish that the review happened.

## Reproduce the check

After [installation](commands.md#install-the-cli), run this from the project folder in Python. The inputs are fictional.

```python
from src.creative_signal.contracts import ROOT, read
from src.creative_signal.review import validate_inventory
from src.creative_signal.vision_audit import audit_unit

brand = read(ROOT / "config/brand.example.json")
taxonomy = read(ROOT / "config/taxonomy.json")
batch = read(ROOT / "examples/driftloom.json")
validate_inventory(brand, taxonomy, batch)
clip = next(u for u in batch["units"] if u["revision_id"] == "local-video")
audit = audit_unit(clip, brand["policy"]["minimum_confidence"])
print(audit["coverage"], audit["warnings"])
```

The [fictional video record](../examples/driftloom.json) declares two adjoining intervals covering 6,000 milliseconds in total. It supplies no sampling log. The audit returns `annotated_ms = 6000`, `gaps_ms = []` and `sampled_ms = None`. Actual frame sampling remains unknown. In the [one-millisecond regression case](../tests/test_vision_audit.py), only the interval from 800 to 801 ms is annotated. The results identify both missing ranges, including the opening and end.

- **Whole ad.** `eligible_axes` holds usable labels. `axis_issues` names each excluded field and its primary reason. `withheld_axes` contains the field names. An untagged ad has no eligible labels.
- **Per card or clip.** Each `segments` entry keeps the original part and time range, `eligible_tags` and `tag_issues`. Times use an inclusive start and exclusive end. `coverage` measures the union of declared intervals per part. Still images have no duration.
- **Uncertainty.** `unclear` means insufficient evidence. `inapplicable` means the field does not apply. A label below the configured floor gets `low_confidence`. None of these establishes absence. The raw observation remains available on the input unit.
- **Audit trail.** `issue_counts` includes abstentions. `warnings` summarizes problems that deserve attention. The result retains no copied evidence notes, prompts or original files. Review the cited source on the input unit before acting.

## What to test with your own ads

Track both the fraction of labels retained and the error rate among retained labels against human references. Include examples with missing text, no visible button, shared closing cards and brief disclosures. Repeat by format and language. A very strict threshold can make accuracy look better while leaving most ads unclassified. This is the trade-off studied in [SelectiveNet](https://proceedings.mlr.press/v97/geifman19a.html). The method here is a configurable screen. [Measure its behaviour](benchmark.md) on held-out examples before relying on it.

**Test plausible wrong explanations.** The [TRADE study and test set](https://aclanthology.org/2024.acl-short.77/) found that several contrastive models could be misled by explanations that named objects in the ad while missing its point. In the fictional bag case, show the same close-up to independent reviewers. Compare “The pull is replaceable” against “The bag can be repaired in seconds.” Both mention the repair. The [supplied copy](../examples/board/batch.json) supports the replacement claim. Repair speed remains unverified. Count unsupported claims separately from object-recognition errors.

**Keep judgments about persuasion separate.** [Research on visual persuasion](https://aclanthology.org/2026.findings-emnlp.1080/) found false positives when models treated persuasive cues as proof that an image was convincing. Ask the reviewer which cue was present. Use an outcome test to learn whether the change helped.

Fast edits deserve special checks. The [VideoAds benchmark, ICCV 2025](https://openaccess.thecvf.com/content/ICCV2025/papers/Zhang_VideoAds_for_Fast-Paced_Video_Understanding_ICCV_2025_paper.pdf) found that seeing more frames can improve visual detail tasks without comparable gains in reasoning. Compare visual recognition, timing and interpretation separately.

When extending the kit, a [scene-change detector](https://www.scenedetect.com/docs/latest/api/detectors.html) can suggest intervals to inspect. Keep samples on both sides of a cut and check text changes within stable shots. [PaddleOCR](https://www.paddleocr.ai/main/en/version3.x/pipeline_usage/OCR.html) illustrates how to preserve text, localization polygons and recognition scores separately. These specialist tools are optional references. The kit's audit does not run either detector or reconstruct unrecorded frames.

[Vision field guide](vision.md) · [Tagging instructions](../skills/evidence-tagging/SKILL.md) · [Reviewing uncertainty](evaluation.md)
