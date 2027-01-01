# Set up your first brand

Start with a decision your team needs to make. For a pottery studio, that might be whether the next ad should show the route from the entrance or how to choose clay. Both might feature the same studio. They answer different questions.

## How would you like to review two PNGs?

- **Easy** uses the assistant you already have. It’s the default and needs no extra API key.
- **Advanced** uses your US Vertex AI project for repeated comparisons. Set up access and a spending limit before sending a job.

[See the review options](levels.md). Saving a `review_level` preference starts no services, changes no bulk labels and authorizes no upload or charge. Your [assistant can suggest a test](agent-advice.md) after either review.

<details>
<summary>Optional test suggestions and repeated reviews</summary>

**Advanced comes with Hermes**, which suggests a next test after each saved review. In the browser the choice is under **Test suggestion after each review**. With the box checked the file saves `review_level` as `agentic`. Clear it for the main review only. The file then saves `advanced` and `adviser` as `none`. The terminal interview asks for `adviser` after you choose `advanced` or `agentic`. A blank answer means `hermes`. Easy has no `adviser`. You decide this once. `harness init` uses it and shows it, and each preview names the extra cost. [Install Hermes separately](always-on.md#install-hermes). Until then you get the same reviews without a suggestion.

For repeat work, [keep a worker ready](always-on.md#keep-the-queue-ready). It checks the queue locally and makes no model calls while idle. Teams can also [host the core review](hosted.md) separately.

</details>

## Pick a setup path

- **Browser.** Open [start.html](../examples/start.html) on your device. Try the fictional case or start blank. The page first asks if you’re making a new ad or comparing ads you already ran. Then it asks about your customers, brand rules and first test. The last screen shows what you entered. Download the JSON before closing the tab. There is no autosave, network request or automatic connection. Save the file to a private path and follow the command below.
- **Conversation.** A writing assistant helps find missing evidence, cluster customer needs, resolve ambiguity and select the test. Provide only material approved for that assistant.
- **Terminal.** The short interactive CLI collects the core rules. The browser and extended JSON support the richer strategy and source fields.

[![The local workspace connects a decision to the test, reporting defaults and open issues](workspace-preview.png)](../examples/workspace.html)

## Add or change your rules later

Say “Add my brand rules” to your assistant. You don’t have to edit a file. This also works if you began with “Load my ads” and never did this setup.

```sh
python kit.py --workspace private/my-brand brand-rules
python kit.py --workspace private/my-brand brand-rules --rules private/rules.json
```

The first command shows your rules and the questions to answer. The file has only the parts that change.

```json
{
  "never_say": ["miracle", "guaranteed results"],
  "buttons": ["Book now", "See the studio"],
  "claims": [{"text": "Clay from the region", "source": "clay-paper-2026", "until": "2027-12-31"}],
  "voice": ["Explain one step at a time."]
}
```

The second one shows what would change, and which loaded ads already use a word that you forbid. Add `--confirm` to save it. Give each part as the full new list, with the old rules you keep. The answer names every rule that would go. An approved promise needs its exact words, a short name for the paper that proves it, and its last day. Add `places` if it isn’t true everywhere. A workspace with a [test history](history-upgrades.md) can only change `voice` and `colours` here.

## Use a conversational assistant

Give a model that can read files a clean copy of the repository or the [interview skill](../skills/brand-onboarding/SKILL.md), [example answers](../examples/onboarding.json), [taxonomy](../config/taxonomy.json) and this guide. Start with the prompt below. Share only information approved for that model. Keep private workspaces, exports and access details out of chat.

> Follow skills/brand-onboarding/SKILL.md. Ask me first if I’m making a new ad or comparing ads I’ve already run. Interview me one decision at a time. Help me brainstorm customer questions, distinguish useful tags, and define brand rules and human checks. Recommend the smallest useful reporting setup. Try it against an imaginary ad. Show me every answer you took from a document before you use it. Give me a complete answers JSON file for the offline wizard. Leave all integrations disconnected.

This interview works in your usual assistant. No model subscription or API key is required for the local wizard. The kit's optional `write` command runs single drafting tasks.

## Run the local wizard

After [installing the CLI](../README.md#run-locally), run from the project root. If you use uv, type `uv run --locked kit.py` in place of `python kit.py`. Choose a fresh output directory. To answer directly in the terminal, run

```sh
python kit.py onboard private/my-brand
```

Separate list items with `|`. Enter customer questions like `arrival=Where do I go? | timing=When should I arrive?`. Leave optional prompts blank to skip them. Ads are compared by their questions, audiences and themes, so give at least two of each. Three to five questions work well. If a list has only one, the wizard asks once if you want to add more.

For audiences and themes you can enter IDs alone or add display names in your language. For example, `first=初めての方 | returning=常連のお客様` creates two audience tags. A reviewer reads the Japanese names while reports match the IDs.

To try the fictional studio, run

```sh
python kit.py onboard private/studio-demo --answers examples/onboarding.json
```

To use the interview instead, save the reviewed JSON object in `private/answers.json`. Create the `private` folder first if needed. Use a new output name if you already ran the interactive wizard.

```sh
python kit.py onboard private/my-brand --answers private/answers.json
```

The command checks the answers before creating the output directory. It reads no credentials and contacts no services. Keep all generated files private. The kit rejects some common credential patterns but cannot identify every secret or personal detail.

### Connect your results

**Two ads.** Follow [your first campaign](first-campaign.md), then use the [import wizard](import-wizard.md) to map your export columns.

**Many ads.** Say “Load my ads” to your coding assistant, or [bring them in from one folder](many-ads.md). For Meta ads you can do that before this setup. Then [let the assistant label them](vision.md#let-an-assistant-label-many-ads). For ads from another platform, [add each ad](portfolio.md#add-your-existing-ads) and map one CSV for all of them with the same wizard.

Confirm your brand rules before your first results. After that, some changes need a new workspace. [See which ones](history-upgrades.md#what-you-can-change-in-place).

**Choose the right measure.** Counts show volume. A test suggestion needs outbound click-through rate, cost per outbound click, cost per inquiry or cost per qualified inquiry. Choose a measure your export supports. You can keep a volume measure as your default and run a separate comparison with `learn sync --metric outbound_ctr_pct` when clicks are the question.

Setup creates `learning/inbox/` with no remote connections. Use [workspace learning](learning.md) to bind a verified inventory and choose how exports arrive. After selecting the primary metric, keep that workspace and settings together for future drafts. The [import guide](performance-import.md) covers adopting an existing ledger.

## Answer format

Start from [the core example](../examples/onboarding.json) or [the extended answers](../examples/brand-session.json). IDs run from 1 to 71 characters, start with a lowercase letter and contain only lowercase ASCII letters, digits, underscores or hyphens. Use single-line strings. Optional rows are marked below.

| Key | What to enter |
| --- | --- |
| `start_with` | Optional. `new_ad` to brief a new ad, or `compare_ads` to compare ads you already ran. The workspace’s first button follows it. |
| `workspace_id`, `brand_name` | A local ID and a display name. Use an opaque ID unrelated to a provider account. |
| `location_id`, `host`, `mark` | The first market ID, lower-case hostname such as `shop.example` and expected mark ID. Omit schemes, paths and parameters. |
| `voice`, `palette` | Lists of writing directions and six-digit hex colours with a leading `#`. Use `[]` for `palette` if you don’t have colours yet. You can add them later without losing history. |
| `allowed_ctas`, `forbidden_terms` | Lists of exact actions and disallowed phrases. The first action goes into the brief. Use `[]` if there are no prohibited phrases. |
| `needs` | Object mapping each need ID to a customer question. |
| `audiences`, `themes` | Lists of unique situation and message IDs. The kit reserves `unclear` and `inapplicable` across all three tag lists. |
| `audience_labels`, `theme_labels` | Optional maps from those IDs to distinct display names. For example, `"audience_labels": {"first": "初めての方"}` requires `first` in `audiences`. |
| `need`, `hypothesis` | One ID from `needs` and a prediction that a reviewer can test. |
| `objective`, `placement` | Pick `awareness`, `consideration`, `conversion` or `retention`. Choose `portrait` or `vertical` for a starting layout. |
| `manual_checks` | Optional list of human review steps, including exceptions, tag boundaries or evidence needed. |
| `tag_mode` | Optional. Use [`full`](../config/taxonomy.json) (default) for audio and story detail. Choose [`strategy`](taxonomy.md) for creative mechanics, hook tactics and customer situations. Choose [`compact`](../config/focus.json) for a smaller set of message and visual fields. |
| `report_by` | Optional list of whole-ad axis names from the selected tag set or `revision_id`, `concept_id`, `execution_id`, `format`, `location_id`, `placement`. Defaults to `["revision_id"]`. |
| `integrations` | Optional list drawn from `csv`, `meta`, `gemini_tag`, `gemini_write`, `gemini_embed`, `custom`. Defaults to `[]`. |

### Keep the same IDs across languages

The browser saves the original names and generates short IDs. Changing the order of the names keeps the same IDs. To translate or correct a display name later, edit its value in the existing label map in `brand.json`. Keep the IDs used by previous reports. Only reuse an ID when the meaning stays the same. For an older workspace, [upgrade the ledger](history-upgrades.md) before your first edit. Run `pages` when the wording changes.

The workspace lists the names and IDs together. The writing packet includes the selected display names. Inspect the packet before sharing it. A label can be sensitive even when the ID looks anonymous.

## Optional strategy and sources

| Answer key | Format and purpose |
|---|---|
| `product`, `decision`, `message` | Single lines. Describe what people are choosing, the decision your team faces and the message to test. They provide direction, never an approved factual claim. |
| `audience`, `theme` | Selected IDs from your lists. A single available option is selected automatically. With several options, leave the choice open until you have evidence. |
| `voice_examples`, `visual_rules` | Up to ten distinctive sample lines and twenty visual directions. Use material approved for drafting. Visual directions also appear during local human review. |
| `primary_metric` | Choose `impressions`, `outbound_clicks`, `outbound_ctr_pct`, `cost_per_outbound_click`, `inquiries`, `cost_per_inquiry`, `qualified_inquiries` or `cost_per_qualified_inquiry`. The fallback is a suggestion based on the brief objective. A click is only a proxy for retention. |
| `references` | Up to 60 local source notes. Each has a unique `id`, `kind` (product, voice, visual, audience, campaign, template), `basis` (documented, observed, inferred, conflict), short `note` and `as_of` date in YYYY-MM-DD. Use an alias, never a link, token or customer record. |

Use original, maintained materials where possible. A documented policy can inform a rule you confirm. Observed examples support style choices. An inferred pattern stays a hypothesis. A conflict remains an open issue for the responsible person and adds a review warning for the working brief. Update it after reconciliation. No reference automatically changes brand policy, grants photo rights or approves a claim.

## Review what changed

The first four are pages to open. They’re built from the other files, so build them again after you edit your settings. If you changed a page itself, your version is kept in `earlier-pages`. Every other file stays as it is.

```sh
python kit.py --workspace private/my-brand pages
```

- **index.html** is where you start. It says what to do next and what’s still open. Once you have results, it also counts how many ads have labels. Below that are the message, sources and brand checks.
- **brief.html** is one page for whoever designs a new ad. It has the idea, size, colours, voice and approved claims, and says what’s still missing. It leaves out your source notes.
- **campaign.html** is the form for two ads you already ran.
- **import.html** turns a daily CSV into results for your ads.
- **workspace.json** keeps the strategy, local notes, manual reviews and reporting preferences. The live input for a customer question is the selected need in brief.json and its definition in brand.json.
- **brand.json** contains the rules for one market. Verify placement dimensions, safe rectangles and review thresholds before production. The claims register starts empty. Add claims privately only after checking exact wording, evidence reference, expiry and allowed markets.
- **taxonomy.json** contains the chosen tag set. Compact, Full and Strategy use different versions and some different labels. Compare work tagged with the same version. The kit resolves `$needs`, `$themes` and `$audiences` from the paired brand file. [Generate schemas](workflow.md) to see the actual choices.
- **brief.json** selects the first draft's intent, destination and CTA. Replace the primary text and headline. Leave rights unknown, the actual mark unset and claims pending until a reviewer has evidence.
- **assignment.txt** is a starting point for [brief synthesis](../skills/brief-synthesis/SKILL.md). Review any material before sharing it with a model.
- **criteria.json** contains editable evaluation criteria matching the chosen vocabulary. Review the [field goals](benchmark.md) before scoring.
- **checklist.txt** is a printable reminder. Edit workspace.json to update the manual checks themselves. Choosing a connector never enables it or authorizes an upload.

## Use the same setup throughout the kit

```sh
python kit.py --workspace private/my-brand status
python kit.py --workspace private/my-brand schemas private/my-brand/schemas
python kit.py --workspace private/my-brand packet concept-diversification --output private/context.md
python kit.py --workspace private/my-brand prepare --media private/ad.png --output private/batch.json
python kit.py --workspace private/my-brand report private/batch.json --output private/review.html
```

Replace the starter copy before production. The kit keeps placeholders flagged. Specify a different brief as a positional argument to `prepare` to create a different revision. The default `packet` and `write` assignment is regenerated from current settings, even when the original assignment.txt is older. Supply an explicit assignment file to override the task.

**Observe before comparing.** The vision adapter receives allowed tag keys, copy and permitted media. It never gets the selected goal, intended theme, winning label, human answers or prior delivery. With `tag --share-glossary` it also receives all customer questions keyed by need. The separate `--share-labels` option supplies all audience and theme display names keyed by ID. Neither option marks the intended answer. Inspect these fields first and leave sensitive descriptions private. The benchmark runner sees neither dictionary. Treat each combination as a different recipe.

The review checks audience and theme only for drafts matching the working location, need and objective. Local visual and manual instructions stay visible for a person. These instructions cannot self-certify or prevent a human from rejecting a Ready draft. A conflict is a reason to investigate. The board does not receive manual instructions or source notes.

**Measure the chosen decision.** The first `report_by` value is the default split in `analyze` and the board’s first pattern. An explicit `--split` overrides it. The primary metric is selected on the board and appears in each analysis scope. Absent tags and missing conversions do not become positive evidence. Analysis includes unmatched spend for reconciliation. The board keeps ineligible delivery outside the ranking.

**Revisit without overwriting.** Preserve the original answers privately and change a copy to start a new setup in a fresh folder. This does not migrate prior permissions. For a correction in the same workspace, edit the relevant JSON, keep a copy of the old version and rerun status. Keep historical batch version bindings intact. Recheck criteria when changing labels. Workspace-mode benchmarking rejects a plan whose brand, taxonomy or criteria differ from the active workspace.

**Compatibility.** Folders from earlier versions still work with `--brand` and `--taxonomy`. To use `--workspace`, rebuild a new folder from reviewed answers, then transfer only confirmed settings. Never combine the new shortcut with the two older switches. Example fixtures remain available outside workspace mode.
