# Run a creative review

Creative Signal Kit is a local toolkit for designers and analysts. You bring the files, brief and market rules. It produces a portable review, a coverage matrix and performance splits from supplied delivery. An operator decides what runs.

For one project from brief to results, follow the cycle below. To start with a single task, open the [interactive workflow map](../examples/flow.html) locally.

![A full review cycle from brand rules to creative evidence, checks and results](workflow.svg)

## Follow the included case

Driftloom is a fictional bag brand. Its approved claim covers replaceable zipper pulls. The example asks whether commuters understand which part they can change. Northport and Lakeside are separate markets.

| Draft | Decision | See it in the report |
|---|---|---|
| Headline test | Ready | The same artwork, body, action, objective and market match the linked control. Only the headline changes. The other location's similar artwork is out of scope. |
| Two-card sequence | Refine | Estimated copy bounds reach outside the configured rectangle on card two. The same message appears in another treatment. Review the preview and decide whether the repetition is intentional. |
| Local video | Hold | The destination host belongs to the other market. Correct it and check the full video manually. |

Open [the synthetic review](../examples/demo.html) locally. Select a coverage cell to see the revisions behind it. Change the grouping to headline tactic. Inspect the difference between observed tags and the intended brief, then expand a finding. **Record feedback** downloads a private JSON event. It never sends anything or changes a rule. The event's local reviewer role is a placeholder, not authentication.

## Already set up a brand?

Use the [workspace shortcut](onboarding.md) in place of separate configuration paths. With a folder from the wizard, `python kit.py --workspace private/my-brand status` validates the linked files. The optional `packet` command previews the context for a writing skill. The standalone instructions below also support existing installations.

## Bring your own exports

Run commands from the checkout with Python 3.11 or newer and the environment activated.

```sh
python kit.py init private
```

Edit `private/brand.json` and `private/brief.json`. Replace the fictional facts, expiry dates, allowed actions, destination hosts, mark IDs, dimensions and layout boundaries. Change the workspace and brand versions consistently before creating any batches. Keep claims, references and media inside your own access boundary. Validate the edited brand.

```sh
python kit.py validate brand private/brand.json
python kit.py --brand private/brand.json schemas private/schemas
python kit.py inspect private/ad.png
python kit.py --brand private/brand.json prepare private/brief.json \
  --media private/ad.png --output private/batch.json
python kit.py --brand private/brand.json review private/batch.json
python kit.py --brand private/brand.json report private/batch.json \
  --output private/review.html
```

`prepare` reads a single PNG, JPEG or WebP, several stills in carousel order, or one MP4. Video ingestion requires a current `ffprobe` on PATH. Use trusted local exports. Process external uploads in an isolated environment. The input size and type checks do not turn this local CLI into a public upload service.

To add another export, copy the brief to `private/second.json`, change the revision ID and the relevant concept, execution or placement values, then run:

```sh
python kit.py --brand private/brand.json prepare private/second.json \
  --media private/card1.jpg private/card2.jpg --append private/batch.json \
  --output private/batch-two.json
```

Each operation writes a new output path. Keep versions immutable. `schemas` is the exception and regenerates the named contracts in its target folder. The demonstration policy uses fictional safe zones for a placement. Replace these with dated placement rules for your own production settings.

### Why an unreviewed batch shows Refine

The intake defaults to unknown rights and an unverified inventory. Keep the warnings until you can check each input. A fresh upload is not proof that a whole local account is visible.

- **Local checks.** Set `checks.mark` from an authoritative design reference. Record `checks.rights` and `checks.claim_review` only after the responsible reviewer verifies them. Declared claim references are checked for location and expiry. Forbidden phrases are checked against supplied text. The tool cannot certify the truth of prose, detect every undeclared claim or verify a release automatically.
- **Placement.** Supply measured `parts[].regions` from design layers or trusted review. Normalize coordinates using the [vision guide](vision.md). The installed model produces evidence, not certified design-layer geometry. An unknown logo or missing regions keeps the check open. Bounds supplied as human or layer measurements enforce the configured rectangle. Estimated boxes trigger warnings. All video requires manual review.
- **Inventory.** Add permitted, correctly bound peers to the same batch in the normalized format. Use active status only after checking effective state, and supply `last_delivery` for recent work. Record the verified scope, completeness and capture time in `inventory`. Verified overlaps need a dated pair of locations and an evidence reference. The daily performance CSV does not establish a complete active inventory.
- **Feedback.** Append the downloaded event to your own access-controlled log after checking its workspace, revision, finding and version. Use `python kit.py validate feedback private/event.json` for shape checks. Review incorrect or irrelevant flags with a person. Never feed raw overrides into prompts or approve a release based on a click.

To include private previews in the HTML add `--previews private/ad.png` to the report command after documenting rights. Only file-matched draft stills are eligible. The output contains re-encoded visible content and text. Protect it like the source files. Without that switch the report includes only review metadata and copy. Raw vectors, API keys and original files stay out of the report.

## Using the reports at work

- A designer uses the [skills](../skills/README.md) and review to identify a material change. A local brand owner checks market-specific promises.
- A reviewer checks the visual, claim, permission and final destination, records decisions privately and owns the release. A revision invalidates earlier approval.
- An analyst imports a permitted [delivery file](analytics.md). Split by the field that represents the hypothesis. Retain the baseline, denominator and date. Keep inconclusive outcomes.
- The team compares active review minutes, revision rounds, missed critical issues and false holds against its previous workflow on matched work. Measure hours across design and review, including the cost of fixes. Count incomplete attempts separately. [Evaluation protocol](evaluation.md)

**Cost per completed batch** = (allocated setup cost + labour by role + software + processing + storage) ÷ completed batches. Use the same volume, period and currency. Time saved is extra capacity unless it reduces actual cash expenditure.
