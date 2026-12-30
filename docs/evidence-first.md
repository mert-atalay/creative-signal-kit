# Compare one reason to choose at a time

A customer may see two similar posters before reading the details. Imagine two photos of the same bottle on the same counter. One promises hot coffee and the other promises a dry bag. There is one visual treatment and a new reason to buy. If only the store address changes, the reason stays the same.

## Choose the reader

Start with the [Advanced setup](review-desk.md#optional-advanced-setup). Preview the job before uploading. For example, with a configured private workspace and two approved PNGs:

~~~sh
python kit.py --workspace private/brand harness preview pictures a.png b.png --permission yes --intent first-comparison --advanced --evidence-first --compact-reader
~~~

Use the same flags for enqueue under the existing upload controls. Omit `--compact-reader` for the main model throughout. An existing workspace or cloud grant never enables additional paid calls on its own. Easy remains a local two-form review. The portfolio reader is a [separate workflow](tag-batch.md).

| Step | Evidence first | With compact reader |
|---|---|---|
| Each first impression alone | Gemini 3.8 Flash | Gemini 3.8 Flash |
| First-impression comparison | Gemini 3.8 Flash | Gemini 3.1 Flash-Lite |
| Labels and proposed benefit per ad | Gemini 3.8 Flash | Gemini 3.1 Flash-Lite |
| Benefit, grid and execution comparison | Gemini 3.8 Flash | Gemini 3.1 Flash-Lite |

The preset adds two independent first reads. Preview accounts for up to 12 requests including six embeddings, before optional integrations. A selected judge adds one separate opinion. For one standard US pair with two PNGs and six embeddings, the [reviewed ceilings](settlement.md) are USD 0.348 for evidence first and USD 0.178 with the compact reader. These examples exclude the judge, warehouse search and optional agent. The preview shows the maximum reservation for your exact options. The provider determines the actual charge. If a call is interrupted, inspect the status and the [billing hold](settlement.md) before any further action. The kit never silently changes providers or substitutes a result for an uncertain attempt.

## Inspect the answer

1. Read the first artwork without the post. Save the dominant action, visible hook and supported benefit. An empty benefit can be correct. Neither copy nor subsequent cards can supply a missing first impression.
2. Compare visual treatment and visible promise separately. The [opening matrix](opening.md) gives the four possible outcomes. Changes to an address, age label or colour alone rarely change what a customer gets.
3. Read one ad at a time with its own copy. Keep a concrete lead benefit with a complete sentence or headline. The reader chooses from available source passages when possible. Matching the sentence does not establish the interpretation. Check that the evidence actually supports the proposed benefit.
4. Compare the two benefit cards with their images. A button alone, missing support, conflicting evidence or confidence below the 0.80 review threshold leaves the lead comparison unresolved. That threshold is a workflow choice. It has no validated relationship to human agreement. An identical complete source also blocks a contradictory change claim.
5. Keep individual labels, the opening result and the lead comparison separate. The optional judge sees the full source and the proposed assessment. It can disagree. It cannot approve a claim, alter an opening or predict platform delivery.

## What reuse means

Within a local workspace the kit can reuse immutable, previously completed single-ad receipts. It checks the source revision, workspace, model request, configuration, rights and task links. A change of partner alone can reuse the same observation. A change of material or processing scope can invalidate it. New comparisons are still fresh. Repeated cached values measure consistency of the stored record. Measure model repeatability with separate uncached reads.

Revocation prevents reading dependent results through the kit. An earlier downloaded report remains a separate copy. Distinct hosted grants are isolated and can spend separately. The worker has no shared global cache.

For portfolio imports, check the [field review](tag-batch.md#inspect-independent-fields) when an individual observation is withheld. Never treat a partial record as a complete creative or merge partial offers into a commercial report.
