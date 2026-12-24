# Designing for creative diversity in a retrieval system

**In short.** Meta’s ad system first picks which ads could fit a person, and then ranks them. The first step is called [Andromeda](https://engineering.fb.com/2024/12/02/production-engineering/meta-andromeda-advantage-automation-next-gen-personalized-ads-retrieval-engine/). Meta [advises advertisers](https://www.facebook.com/business/news/demystifying-creative-diversification) to make ads that really differ. It gives no number to aim for, and it doesn’t show how it groups your ads in that first step.

What the kit does with that:

1. **Label** what each ad says and how it looks, from the ad itself.
2. **Group** the ads, and show where many ads are really one idea. That’s the [variety check](many-ads.md#variety-check). It keeps pictures and messages apart, because Ads Manager’s own [Creative diversity label](https://www.facebook.com/business/help/2371176336684086) is about pictures and videos only.
3. **Brief** ads with another reason to care, or a known reason shown in another way. You choose from the [briefs](many-ads.md#briefs).
4. **Check** a new ad before you publish it. The kit shows [the closest ads you have](many-ads.md#check-a-new-ad), and if the look or the message is new. It can’t tell you how Meta will see it.

The rest of this page has the details and the limits.

## What “Andromeda-aware” means here

Meta describes Andromeda as the retrieval stage that selects eligible candidates for subsequent ranking. Its engineering publications describe the system at a high level. They do not provide a public signal dictionary or a score that this project can compute. [Meta’s retrieval overview](https://engineering.fb.com/2024/12/02/production-engineering/meta-andromeda-advantage-automation-next-gen-personalized-ads-retrieval-engine/) · [Next-generation architecture](https://engineering.fb.com/2026/10/28/ml-applications/meta-andromeda-next-gen-ads-retrieval-gpu-co-design/)

**The useful lever is what the viewer experiences.** Our metadata helps a team design and test different creative. The kit never sends tags to Meta, writes hidden image metadata or claims that naming, keywords or a distance threshold will unlock delivery. It cannot reconstruct Meta’s retrieval decisions. No universal diversity quota, Andromeda score or similarity penalty is assumed.

Read [the diversification research](diversification.md) for platform guidance, evidence and limits. [Open the portfolio](portfolio.md) to see how one shared photograph can serve two distinct stories.

## Follow the idea across exports

`workspace → concept → execution → revision → ordered assets`

A second relationship connects each revision to its dated delivery uses. A third connects analysis attempts to the revision. Preserve both intended and observed values.

| Identity | What it means | When to change it |
|---|---|---|
| `concept_id` | Viewer situation, promise and persuasion mechanism | The reason to care or the way it is demonstrated materially changes. A human confirms lineage. |
| `execution_id` | A specific treatment, cast, sequence or format | Retell the same idea as a different treatment. |
| `revision_id` | One immutable export and copy bundle | Any material change to artwork, placement, headline, audio, destination, locale or legal text. |
| `asset_id` and SHA-256 | One authorised file and its exact bytes | An export or re-encode can change bytes while preserving the idea. |
| `usage_id` | One account, campaign, group, ad, location, placement and time interval | End the old binding when the version or mapping changes. Preserve externally assigned references privately. |
| `run_id` | A measurement or annotation attempt | Preserve the whole recipe and source digests even when the attempt fails. |

Keep a stable private lookup for platform IDs. An ad ID can outlive an edit. A source file can be used simultaneously by several locations. Never equate the count of exports with the number of ideas. If a platform can combine assets dynamically, mark the combination as unknown until a served combination can be established. A hypothetical permutation earns no outcome.

## Compare in the right order

1. **Authorize.** Resolve workspace, operator, permitted accounts, media rights and verified local context outside the model. One batch belongs to one workspace. Exclude any data outside the authorized scope before retrieval.
2. **Scope.** Consider peers in the same batch, active inventory and recent delivery for the same local market. Cross-market comparison requires documented paid-targeting overlap valid on the review date. Neither proximity nor a shared template is enough. Store who confirmed overlap, its source, exclusions and expiration privately. Exclude archived work. Keep historical inspiration in a separate lane that cannot block reuse.
3. **Check coverage.** Freeze the cutoff. The demo uses 30 UTC calendar dates, including the as-of date, and a 48-hour freshness limit. Both are configurable examples. A production adapter should normalize business-local dates explicitly. Incomplete, stale or unverified feeds fall back to batch-only review, never a claim of novelty.
4. **Find exact reuse.** Match ordered asset digests separately from a canonical revision digest. Include normalized copy, CTA, localized destination, offer, placement and ordered file hashes in the private revision key. Detect same artwork with a different reason to care. Preserve exact repeats before any approximate search. A duplicate filter on global top results can hide the closest eligible local example.
5. **Compare three representations.** Gather a shortlist independently per channel and union by revision. Keep the matching part, raw distance, best evidence, scope and limitations. Check if joint search adds useful matches over the other two. Never average distances as a substitute for interpretation.
6. **Decide.** Show the nearest example with a concrete reason, how the new ad differs and one meaningful change. The designer can log a deliberate experiment. Human review owns exceptions. Similarity by itself never blocks an ad.

## What runs today

The review uses exact file identities, text comparisons, a perceptual hash and any compatible supplied embeddings. The portfolio adds [evidence-checked comparisons](vision-audit.md) of need, theme, persuasion and opening treatment. The built-in embedding command uses stills or image cards plus supplied post text, headline and CTA. The extended comparison designs below cover optional external preprocessing such as video interval embeddings, transcripts, OCR and masked copy. They require additional inputs and engineering.

## Three views of similarity

| View | What to embed | What a match could mean |
|---|---|---|
| Visual | Artwork and frame crops without supplied post copy. Compare opening frames, shot sequences, layout and focal subject separately. Rendered text can still influence the result. | Familiar composition or reused photography. |
| Message | Supplied primary copy, headline, CTA, on-art text and speech in order, with boundaries preserved. Compare original and market-name-masked text in distinct spaces. | Similar promise under different art. |
| Joint | Correctly paired media and copy for one complete unit using a model trained for joint input. | Similar overall communication despite edits. |

Maintain independent vector spaces keyed by model revision, modality, normalization, language policy, pooling, sample strategy and transform. Do not concatenate unrelated vectors and label them joint. Reject invalid dimensions, zero norms and non-finite entries. A missing vector stays unknown. Retain SHA-256 and a perceptual hash separately. Hamming distance is a candidate generator. No cross-channel score comparison is valid without calibration.

For a carousel, compare the first card, ordered narrative, individual reused cards and closing frame separately. For video, retain opening, demonstration, end card and audio comparisons. Use the maximum match for finding reused segments and a duration-weighted view for overall similarity. Review concrete matching intervals. Do not let a shared footer dominate a whole-film judgment. Keep first-party boilerplate visible to brand checks even if masked in a second similarity pass.

The offline demo performs exact pairwise comparisons for small batches using supplied vectors. Its arbitrary three-dimensional vectors and thresholds demonstrate routing only. For actual comparisons, the [embedding adapter](embeddings.md) generates vectors for complete stills and image sequences. The supplied message view uses headline, primary text and CTA. Transcript ingestion, video embeddings and the masking comparison described above are extensions for custom adapters. A production store should start with scoped exact search, measure latency and recall, then justify any approximate index with held-out results.

## Turn a finding into a test

| Pattern | Plausible explanation | Suggested decision |
|---|---|---|
| Same artwork, different headline | Controlled headline test | Preserve the control when artwork, placement, body, destination, objective and market match. Record the hypothesis. |
| Different photograph, same message | Cosmetic refresh | If broader coverage is the goal, change the customer question or the evidence. |
| Same promise, new proof | A useful new execution | Show a repair in real time instead of a static part label. Examine comprehension first. |
| Same local template, unrelated markets | Legitimate reuse | Suppress the duplicate warning. Still verify each destination, offer and mark. |
| Similar print but different voiceover | One modality dominates the verdict | Compare the audible claims and the muted experience. |
| Many crops, one story | Format coverage without concept breadth | Count the story once. Preserve adaptation costs and performance separately. |
| Strongly different work, weak evidence | Novel but unsubstantiated | Return the claim for review. Originality cannot compensate for a missing source. |

For each proposed pivot record the change in **situation, motivation, promise, proof, opening, subject, structure, voice and format**. A new concept should have an explainable change in how persuasion works. A focused experiment can be valuable with one deliberate difference. Keep the base creative available until results justify retiring it.

## Learning contract

Register the question, comparable market, objective, spend and exposure constraints, expected result, primary metric, observation window, guardrails and disconfirming outcome **before** a test. Separate eligibility, actual delivery, response and verified downstream outcomes. Archive a decision of repeat, change, retire or inconclusive. Never infer that a creative caused an outcome from a simple report split. [Analytics](analytics.md) · [Evaluation](evaluation.md) · [Vision field guide](vision.md)
