# Set up your first brand

Start with a decision your team needs to make. For a pottery studio, that might be whether the next ad should show the route from the entrance or how to choose clay. Both might feature the same studio. They answer different questions.

## Use a conversational assistant

Give a model that can read files a clean copy of the repository or the [interview skill](../skills/brand-onboarding/SKILL.md), [example answers](../examples/onboarding.json), [taxonomy](../config/taxonomy.json) and this guide. Start with the prompt below. Share only information approved for that model. Keep private workspaces, exports and access details out of chat.

> Follow skills/brand-onboarding/SKILL.md. Interview me one decision at a time. Help me brainstorm customer questions, distinguish useful tags, and define brand rules and human checks. Recommend the smallest useful reporting setup. Try it against an imaginary ad. Give me a complete answers JSON file for the offline wizard. Leave all integrations disconnected.

This interview works in your usual assistant. No model subscription or API key is required for the local wizard. The kit's optional `write` command runs single drafting tasks.

## Run the local wizard

After [installing the CLI](../README.md#quick-start), run from the project root. Choose a fresh output directory. To answer directly in the terminal, run

```sh
python kit.py onboard private/my-brand
```

Separate list items with `|`. Enter customer questions like `arrival=Where do I go? | timing=When should I arrive?`. Leave optional prompts blank to skip them.

To try the fictional studio, run

```sh
python kit.py onboard private/studio-demo --answers examples/onboarding.json
```

To use the interview instead, save the reviewed JSON object in `private/answers.json`. Create the `private` folder first if needed. Use a new output name if you already ran the interactive wizard.

```sh
python kit.py onboard private/my-brand --answers private/answers.json
```

The command checks the answers before creating the output directory. It reads no credentials and contacts no services. Keep all generated files private. The kit rejects some common credential patterns but cannot identify every secret or personal detail.

## Answer format

Use [the fictional example](../examples/onboarding.json) as the exact shape. IDs run from 1 to 71 characters, start with a lowercase letter and contain only lowercase ASCII letters, digits, underscores or hyphens. Use single-line strings. All fields are required except the final four rows.

| Key | What to enter |
| --- | --- |
| `workspace_id`, `brand_name` | A local ID and a display name. Use an opaque ID unrelated to a provider account. |
| `location_id`, `host`, `mark` | The first market ID, lower-case hostname such as `shop.example` and expected mark ID. Omit schemes, paths and parameters. |
| `voice`, `palette` | Lists of writing directions and six-digit hex colours with a leading `#`. |
| `allowed_ctas`, `forbidden_terms` | Lists of exact actions and disallowed phrases. The first action goes into the brief. Use `[]` if there are no prohibited phrases. |
| `needs` | Object mapping each need ID to a customer question. |
| `audiences`, `themes` | Lists of unique situation and message IDs. The kit reserves `unclear` and `inapplicable` across all three tag lists. |
| `need`, `hypothesis` | One ID from `needs` and a prediction that a reviewer can test. |
| `objective`, `placement` | Pick `awareness`, `consideration`, `conversion` or `retention`. Choose `portrait` or `vertical` for a starting layout. |
| `manual_checks` | Optional list of human review steps, including exceptions, tag boundaries or evidence needed. |
| `tag_mode` | Use [`full`](../config/taxonomy.json) (default) for all fields including audio and story detail. Choose [`compact`](../config/focus.json) for a smaller set of message and visual fields. |
| `report_by` | Optional list of whole-ad axis names from the selected tag set or `revision_id`, `concept_id`, `execution_id`, `format`, `location_id`, `placement`. Defaults to `["revision_id"]`. |
| `integrations` | Optional list drawn from `csv`, `meta`, `gemini_tag`, `gemini_write`, `gemini_embed`, `custom`. Defaults to `[]`. |

## Review what changed

- **brand.json** contains the rules for one market. Verify placement dimensions, safe rectangles and review thresholds before production. The claims register starts empty. Add claims privately only after checking exact wording, evidence reference, expiry and allowed markets.
- **taxonomy.json** contains the chosen tag set. Compact and full use different versions and some different labels. Compare work tagged with the same version. The kit resolves `$needs`, `$themes` and `$audiences` from the paired brand file. [Generate schemas](workflow.md) to see the actual choices.
- **brief.json** selects the first draft's intent, destination and CTA. Replace the primary text and headline. Leave rights unknown, the actual mark unset and claims pending until a reviewer has evidence.
- **assignment.txt** is a starting point for [brief synthesis](../skills/brief-synthesis/SKILL.md). Review any material before sharing it with a model.
- **criteria.json** contains editable evaluation criteria matching the chosen vocabulary. Review the [field goals](benchmark.md) before scoring.
- **checklist.txt** holds human checks, reporting choices and connector reminders. These notes do not change the review code, enable integrations or schedule a report. Bring relevant checks to reviewers separately.

## Verify and try one ad

Use both private files as global options before each command. First, compile the local schemas in a dedicated folder. The schemas command replaces earlier schemas there.

```sh
python kit.py --brand private/my-brand/brand.json --taxonomy private/my-brand/taxonomy.json schemas private/my-brand/schemas
```

After editing the brief, put an authorized local image at `private/ad.png` and try a review.

```sh
python kit.py --brand private/my-brand/brand.json --taxonomy private/my-brand/taxonomy.json prepare private/my-brand/brief.json --media private/ad.png --output private/my-brand/batch.json
python kit.py --brand private/my-brand/brand.json --taxonomy private/my-brand/taxonomy.json report private/my-brand/batch.json --output private/my-brand/review.html
```

Open the HTML locally. Expect unresolved checks until the evidence is available. Compare the intended need with what a person could actually infer from the work. [Tag observations](vision.md) before splitting [delivery](analytics.md) by a creative axis. For a first untagged export, use `--split revision_id`. Keep the brand and taxonomy versions with each batch and update versions when changing rules or labels.
