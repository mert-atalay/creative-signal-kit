# Use reviewed vision labels in the competitor watch

Start with a competitor ad you are authorized to possess, process and show to your reviewers. Confirm permission for **model processing** before sending media to a provider. If you can only look at a public listing, use [a manual observation](field-research.md). The [Meta listing exporter](archive-export.md) supplies aliases only and gives no permission to obtain or reuse media.

This workflow separates a research workspace from your own brand workspace. It transfers only reviewed observations into a **partial** competitor capture. The helper never contacts a provider. Tagging, if you choose it, is a separate step.

## 1. Keep the work separate

Use the full project with the [Python environment active](commands.md#install-the-cli). Keep three separate folders.

| Folder | Contents |
|---|---|
| `private/brand` | Your existing brand workspace for the watch report |
| `private/research` | A dedicated research workspace, private media, permissions and analysis for this advertiser |
| `private/captures` | Sanitized watch captures only |

Create the research workspace with `python kit.py onboard private/research`. Assign a distinct ID such as `outside-study`. Both workspaces must be non-demo. Keep only the **shared vocabulary** aligned. The taxonomy files, question definitions, audience and theme identifiers and any corresponding display labels must agree. Keep private brand claims, customer files, historical results and internal production briefs outside the research workspace. If a shared definition is sensitive, first prepare a common, non-sensitive vocabulary or use a manual note.

Use one advertiser, source, country and observation day per research batch. Set the research brief’s allowed fields to the permitted observed inputs. Check the CTA, headline, post, placement and destination. Supply no invented production facts. Never use the brand’s own messaging as a substitute for missing competitor copy.

## 2. Tag only authorized media

For a single permitted still, prepare a research draft and inspect the preview. Reserve `--preview` for documented rights to the file and its local thumbnail.

```sh
python kit.py --workspace private/research first-ad private/research/ad.png \
  --preview --output private/research/first
python kit.py --workspace private/research tag-batch private/research/first/draft.json \
  --media private/research/ad.png --model MODEL_ID \
  --output private/research/tagged
```

The second command previews the requests without sending them. Check the [batch tagging instructions](tag-batch.md), the exact files, the selected provider’s terms and costs. Only if authorized, repeat that command with `--allow-upload --confirm CODE` using the preview’s code. Leave optional label dictionaries private unless separately cleared for transfer.

For several ads, [prepare a batch](workflow.md#bring-your-own-exports) of complete research drafts and supply their permitted files to a single tagging run. The transfer accepts up to 20 research drafts from one completed run and verifies the sibling `receipt.json` against each ID and its ordered file hashes. Pre-tagged, mixed, skipped, incomplete and resumed sets are outside this helper’s single-run contract. Do not repeat paid calls to meet this condition. Use your reviewed notes manually for those cases.

Review the [tagged portfolio](portfolio.md) in the research workspace. Compare the proposed labels with the actual evidence before selecting fields.

```sh
python kit.py --workspace private/research portfolio private/research/tagged/batch.json \
  --previews private/research/ad.png --output private/research/review.html
```

## 3. Choose exactly what to share

Create `private/research/mapping.json` with one entry per research revision. Adapt the following fictional values. Use neutral local aliases. Keep personal details, provider IDs and links out. A private evidence register should connect each pointer to its actual source.

```json
{
  "schema": "creative-signal/research-review-v1",
  "research_id": "outside-study",
  "workspace_id": "my-brand",
  "competitor": "rival",
  "entries": [
    {
      "revision_id": "draft-a",
      "ad_alias": "ref-one",
      "evidence_ref": "observation-a",
      "rights_ref": "private-permission",
      "state": "unknown",
      "status_ref": null,
      "fields": ["need", "framing", "hook_tactic"]
    }
  ]
}
```

- **Revision** identifies only the private source. Each output ad needs a separate alias that stays stable across later sightings.
- **Evidence** links to the private reviewer record. **Rights** points to the permission record and stays private.
- **State** defaults in this example to `unknown`. Keep it unknown unless you independently verified eligibility on the stated date. For `active` or `inactive` supply a private `status_ref` as well. A model cannot infer delivery from an image. The watch excludes unknown and inactive rows from the active mix.
- **Fields** explicitly select labels from your vocabulary. Whole-ad tags and visual evidence from the first card or a segment beginning at time zero can qualify. The helper uses the stricter of the two workspaces’ confidence floors. It [checks supporting evidence](vision-audit.md) and withholds unsupported, uncertain and inapplicable fields. Unlabelled ads stay visible.

## 4. Preview and approve a local transfer

Run from the checkout. Choose the real observation date and source for your reviewed material. Use the same `scope-key` for comparable captures and change it if you change the sample definition.

```sh
python tools/watch_from_vision.py --research private/research --workspace private/brand \
  --batch private/research/tagged/batch.json --mapping private/research/mapping.json \
  --competitor rival --country FR --source approved_export --scope-key fr-handles \
  --observed-on 2026-05-02 --output private/captures/day.json
```

Review the proposed capture, retained and withheld counts and evidence references. The command saves nothing until an authorized reviewer repeats it with **both** `--reviewed` and `--confirm CODE` from this local preview. This is a different confirmation from the provider request. The confirmation covers the reviewed inputs. It cannot authenticate the reviewer. Confirm permission, source identity and status independently.

```sh
python kit.py --workspace private/brand watch private/captures/day.json \
  --output private/market-review
```

The capture includes the chosen aliases, source, scope and day, observed format, approved tag values, a reference and a fixed count summary. It contains no original advertising copy, model notes, raw media, vectors, provider identifiers, private permission references or campaign results. Keep the output private too. Labels and combinations can still reveal strategic choices. No competitor observation becomes an owned creative, verified result or permission to publish.
