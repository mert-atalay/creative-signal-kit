# What actually makes two ads different?

A close-up of a zipper appears twice in the fictional campaign. In one ad it is the opening image. In another it answers a question on the second carousel card. Both concern repairs. One gives the viewer a problem to recognize and the other points directly at the replacement part.

A designer should be able to keep that useful photograph and still ask a harder question. **Are we offering another reason to buy, showing a familiar promise in a different way, or just adjusting the wording?**

**Have an ad you haven’t published yet?** Say “Check my new ad” to your assistant. It shows [which of your ads come closest](many-ads.md#check-a-new-ad), and if the look or the message is new.

[Inspect the portfolio](portfolio.md) · [Check a threshold](calibration.md) · [Audit labels](vision-audit.md) · [Write a test brief](strategy-workflows.md)

## The decision before the score

| What changed | How to describe it | What to do |
|---|---|---|
| Same ad, resized | Placement adaptation | Check the crop and local requirements. Count the same concept. |
| Only the headline changes | Controlled copy test | Retain the control. Check the actual exports and isolate the change. |
| Different still, same sales pitch | Visual test or execution | Show the exact subject, framing or action that changed. Check for simple re-encoding. |
| Same problem, new way to prove the benefit | Candidate for a different concept | Name what a customer could learn now. Show the source of the proof. |
| New situation and a different customer question | Candidate for a new direction | Verify that the need matters and that the brand can deliver. |
| Shared frame in different sequences | Asset reuse | Inspect its position and function. An end card can legitimately recur. |
| Unrelated markets sharing a template | Local adaptation | Keep comparisons separate unless a dated overlap is verified. Check both locations. |
| Missing files, weak anchors or incomplete inventory | Unknown | Obtain the missing evidence. Never count missing comparisons as novelty. |

These are editorial decisions in the kit. The ad ideas people name can be inconsistent. The gallery reports **ad ideas**, **topics** and **ad versions** separately so users can inspect the difference. A repeated brand colour, signature sound or logo can be deliberate. None is a reason by itself to replace an ad.

## What Meta actually describes

**Retrieval and grouping are different questions.** Andromeda retrieves candidates before later ranking. Meta describes its wider advertising system as grouping related ads using visual and thematic information. Ads Creative Studio describes editable styles derived from visual, textual and story similarities. A visible grouping and an internal retrieval decision have different purposes. [Andromeda engineering description](https://engineering.fb.com/2026/10/28/ml-applications/meta-andromeda-next-gen-ads-retrieval-gpu-co-design/) · [Meta creative diversification guidance](https://www.facebook.com/business/news/demystifying-creative-diversification) · [Ads Creative Studio FAQ](https://www.facebook.com/business/tools/ads-creative-studio)

**No universal cutoff surfaced in those sources.** A local cosine of 0.9, a hash distance of four, a required number of new ads per week, a percentage of changed pixels or a fixed count of changed tags cannot establish whether Meta will group two ads. A filename, metadata label or concept ID in this kit never forces a new platform identity. Local thresholds are inspectable review settings. Only authorized platform data can tell you what the platform reports.

**Choose the appropriate test.** For a headline experiment, change the headline and preserve the rest. For a strategic test, compare genuinely different stories and interpret the result as a comparison of packages. There may be no basis to attribute any effect to a single element. Meta describes random audience splits for experiments. Research comparing observational predictions and Facebook experiments highlights why historical correlations need care. [Meta A/B testing](https://www.facebook.com/business/measurement/ab-testing) · [Gordon and colleagues](https://www.kellogg.northwestern.edu/academics-research/research/detail/2023/close-enough-a-large-scale-exploration-of-non-experimental/)

## How evidence becomes a comparison

1. **Freeze the scope.** Preserve each ad version, objective, location, placement, original files and effective date. The gallery includes history. Comparisons use drafts plus verified active and recent ads in the same or explicitly overlapping markets. A stale or incomplete inventory permits draft-to-draft checks only. The date is the batch snapshot date. Refresh the source to update it.
2. **Find literal reuse.** Compare ordered file digests and normalized primary text, headline, CTA and destination host. Report shared card numbers. An identical digest establishes byte reuse. Different encodings can change a digest without a meaningful change in the ad. The minimum image hash distance screens individual parts. Uniform hash patterns are skipped because flat images can collide. [Image Similarity Challenge](https://arxiv.org/abs/2106.09672)
3. **Inspect content.** Keep three [embedding views](embeddings.md) separate when supplied. Artwork can repeat while the message changes. Different photos can sell the same promise. A joint match is another clue. The kit never averages those values into a pseudo-platform score. The bundled embedder covers stills and image cards. Whole-video embedding and independent transcription require other tooling.
4. **Explain labels.** The [audit](vision-audit.md) checks provenance, part, time interval and the configured confidence floor. The comparison lists supported fields present on both sides. Missing, inapplicable and negative-only values cannot make a pair appear more similar. Known absence remains a searchable observation.
5. **Keep a decision trail.** Inspect the closest candidates, record the control and alternatives, and let the reviewer approve changes. The portfolio keeps up to four comparisons per version, ordered by controlled test, exact reuse, shared assets, copy, threshold hits and common attributes. Review shows all eligible comparisons per draft. Neither order is a predicted performance ranking.

### Three ways to ask what changed

| Evidence | What the kit compares | What a human must still judge |
|---|---|---|
| Message | Need, theme, angle, benefit and objection | Are the situations and promises genuinely different? |
| Proof and opening | Proof type, narrative structure, hook and headline | Is the evidence credible? Is the claim supported? |
| Visual treatment | Visual format and opening subject, setting, framing, layout, action and style | Would a viewer experience the opening differently? |

The JSON exposes matching values, changed values, the number of comparable fields and a descriptive Jaccard similarity for each group. If one value matches and two fields differ, the shared set has one element and the union has five. That yields 0.2. If nothing is comparable, the value is null. A high value from one field is weak evidence. No policy is triggered by this descriptor. This adapts the use of present-feature combinations in advertising research to a different task. The paper measured brand buzz, so it does not validate delivery predictions here. [Mafael and colleagues](https://doi.org/10.1080/00913367.2021.1883488)

## What the research changes for a creative team

| Research | Practical implication for the kit |
|---|---|
| [Rosengren et al., advertising creativity](https://journals.sagepub.com/doi/10.1177/0022242920929288) | Judge originality together with fit. A new idea still needs to answer a customer question. |
| [Hussain et al., understanding advertisements](https://arxiv.org/abs/1707.03067) | Separate the action requested from the reason to take it. Two “Shop” buttons reveal little about the idea. |
| [TRADE](https://aclanthology.org/2024.acl-short.77/) | Include plausible but wrong explanations in evaluation. A picture of a replacement part cannot establish repair speed. |
| [Visual persuasive factors](https://aclanthology.org/2026.findings-emnlp.1080/) | A model can recognize a cue and still misjudge persuasion. Keep claims about impact out of vision labels. |
| [VideoAds](https://openaccess.thecvf.com/content/ICCV2025/papers/Zhang_VideoAds_for_Fast-Paced_Video_Understanding_ICCV_2025_paper.pdf) | Fast edits require separate checks for time coverage and interpretation. More frames alone cannot guarantee reasoning quality. |
| [Threshold tuning](https://scikit-learn.org/stable/modules/classification_threshold.html) and [grouped evaluation](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.GroupKFold.html) | Set error costs before tuning. Keep related source families together. If the held-out candidate fails, abstain and collect fresh evidence. |

## Tools worth borrowing ideas from

These are design references. No third-party application, dataset, model weights or source code from these projects is distributed as part of the kit.

| Reference | Useful idea | Where it shows up here |
|---|---|---|
| [Motion AI tagging](https://help.motionapp.com/articles/7915043376-getting-started-with-ai-tagging-in-motion) and [comparative reports](https://help.motionapp.com/en/articles/8757626-identify-creative-trends-with-comparative-reports) | Organize work by message, hook and treatment | Inspect one ad, then check the same field across the portfolio. The kit also lets you change and test the underlying rule. |
| [Notion views](https://www.notion.com/help/views-filters-and-sorts) | Multiple views of the same records | Switch between gallery, topics and review queue without copying records. |
| [FiftyOne](https://docs.voxel51.com/agents/skills_ecosystem/fiftyone-find-duplicates.html) and [ISC](https://github.com/facebookresearch/isc2021) | Surface near-duplicates for inspection | Look at the matching assets and calibrate the screen before acting. |
| [Label Studio](https://labelstud.io/guide/predictions.html) and [CVAT](https://github.com/cvat-ai/cvat) | Distinguish suggested labels from reviewed annotations | Retain provenance, bounds, timestamps and human review separately. |
| [ABCD Detector](https://github.com/google-marketing-solutions/abcds-detector) | Break down video checks into specific features | Evaluate marks, visible action and timeline coverage separately. The kit makes no YouTube effectiveness prediction. |
| [BERTopic](https://github.com/MaartenGr/BERTopic) | Inspect emerging themes alongside a stable vocabulary | A useful optional investigation for unclassified text. The current kit groups approved vocabulary only. People decide what to add. |

## How to run the next experiment

**First, check the measurement.** Look at delivery, exposure, placement mix, audience, offer, destination and follow-up. A weak week or an old creative does not establish fatigue.

**Then choose one job.** An efficient control with a weak opening suggests a focused test. A portfolio full of the same customer problem suggests exploring a different situation. A lot of unknown labels suggests better annotation before production. A novel ad with no support for the claim belongs in review.

**Define the outcome first.** Agree on the audience, market, primary measure, attribution window and practical minimum improvement. Keep the control available. A higher click rate can coexist with more expensive qualified inquiries. Log uncertainty and inconclusive outcomes in [history](context.md). Only an authorized operator can publish a test.

Evidence reviewed on 21 December 2026. The implementation and thresholds are independent design choices. No live campaign or provider benchmark was used to establish effectiveness.
