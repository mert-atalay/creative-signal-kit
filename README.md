<p align="center">
  <img src="docs/wordmark.svg" width="520" alt="Creative Signal Kit">
</p>
<p align="center"><strong>A local creative workspace for people and AI. Review ads, design variants and learn from delivery.</strong></p>
<p align="center">
  <a href="#quick-start">Quick start</a> · <a href="docs/onboarding.md">Set up a brand</a> · <a href="docs/design.md">Edit ads</a> · <a href="docs/context.md">Context layer</a> · <a href="docs/calibration-playbook.md">Test Gemini</a> · <a href="skills/README.md">LLM skills</a> · <a href="LICENSE">MIT</a>
</p>

[![Six fictional ads ranked by outbound click rate with daily trends, spend and qualified outcomes](docs/board-preview.png)](examples/board.html)

**Try the board without installing anything.** Download the repository ZIP, extract it and open [examples/board.html](examples/board.html) in your browser. GitHub's file viewer displays the source. The example uses AI-generated product photography and fictional delivery data. Your own reports stay on your machine.

## One set of evidence, three ways to work

**For designers.** Open a creative, edit a draft or change a batch together. Use local previews or continue with editable layers in Figma or Canva.

**For AI tools.** Read versioned evidence, tagged media references, reporting scope and dated decisions as JSON or JSONL. Cite the supplied evidence IDs and validate the selection before use.

**For teams working with AI.** Start from the same facts, review proposed tests, record decisions and use that history in the next brief. The tool never grants itself permission to spend or publish.

## Start with a question

| What do you want to do? | Open this locally | How it works |
|---|---|---|
| Which ads earned attention and which generated qualified inquiries? | [Creative board](examples/board.html) | [Filter, rank, inspect and compare](docs/board.md) |
| Are we repeating ourselves or running a deliberate test? | [Preflight review](examples/demo.html) | [Check creative diversity](docs/andromeda.md) |
| Can I change several ads and send editable files to Design? | [Sample deck](examples/design.pptx) · [Design file](examples/design.json) | [Bulk editor](docs/design.md) · [Figma](docs/figma.md) · [Canva](docs/canva.md) |
| What did we learn and what should we test? | [Context report](examples/context/index.html) · [AI packet](examples/context/agent.json) | [Incremental history](docs/context.md) · [Evaluation](schemas/selection.schema.json) |
| Which labels can I trust on my own ads? | [Model comparison](examples/benchmark.html) | [Compare three trials per method](docs/benchmark.md) |
| What changed week over week? | [Delivery report](examples/metrics.html) | [Understand the calculations](docs/analytics.md) |
| How do I adapt this to our brand? | [Start the offline interview](examples/start.html) | [See a finished workspace](examples/workspace.html) |

### Start with the decision your team needs to make

**In a browser** — open [Brand setup](examples/start.html) locally. Choose **Try pottery example** to rehearse the five steps. Start blank to set your product, audience, message, review rules and success metric. Download your answers for the local CLI. No account or network access is needed.

**With an assistant** — give your preferred LLM a clean copy of the kit and this prompt. The interview is optional and works in your language.

> Use the brand onboarding skill. Ask what decision I need to make. Start with the sources I approve and ask one missing question at a time. Help me brainstorm the customer need, the message and the evidence we should look for. Rehearse one example before saving. Keep guesses separate from confirmed rules. Leave integrations disconnected.

[![Five-step offline brand setup using a fictional pottery studio](docs/setup-preview.png)](examples/start.html)

[![How the kit connects brand needs, creative evidence, decisions and delivery](docs/workflow.svg)](docs/workflow.md)

## Quick start

Run these commands in the project folder with Python 3.11 or newer.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python kit.py board --output private/board.html
```

On Windows use `py -3 -m venv .venv` and `.venv\Scripts\Activate.ps1` in PowerShell. Use a new output filename for each snapshot.

Open `private/board.html`. Select **Cost / qualified** to reorder the gallery, press **+** on two ads and choose **Compare**. Open **Patterns** to group the same delivery by hook, theme or angle. Switch locations and check whether the same conclusion holds. Select the title of a carousel to see its cards and the evidence for its tags.

### Edit an individual creative or a batch

Select a card and **Edit as draft**, or press **+** on several cards and choose **Edit drafts**. Enable **Apply my next changes to all** to change just the fields you choose. Replace a photo, swap an approved logo or change the headline, copy, CTA, layout, destination market or placement. **Download design** saves an editable JSON file for your next session. The original delivery history stays unchanged.

[![Bulk editor with editable text, placement and artwork](docs/editor-preview.png)](docs/design.md)

Use the [Figma importer](docs/figma.md) for native frames. For PowerPoint or [Canva](docs/canva.md), install the optional dependencies and build an editable deck locally.

```sh
python -m pip install -r requirements-design.txt
python tools/canva_import.py examples/design.json --output private/sample.pptx
```

[Return completed exports to the review queue](docs/design.md). Each new revision starts without inherited approval, tags or performance. Existing text inside flattened media stays embedded. A video draft represents a cover or storyboard frame.

### One workspace for the whole review

Move the downloaded answers file into a private folder. Run the command below from the project root. For a terminal-only interview, omit the answers option.

```sh
python kit.py onboard private/my-brand --answers private/answers.json
python kit.py --workspace private/my-brand status
python kit.py --workspace private/my-brand packet brief-synthesis --output private/brief-packet.md
```

Open `private/my-brand/index.html`. It links the customer question to a proposed message, a creative test and its success measure. The packet lets you inspect the writing instructions and context before sending anything. Try the [sample answers](examples/brand-session.json) and [finished summary](examples/workspace.html) first.

| Your choice | Where it takes effect |
|---|---|
| Audience, need and message | Brief synthesis and concept direction. The reviewer checks the intended theme and audience **after** vision tagging. |
| Brand voice, visual rules and proof | Writing packets, approved wording, local checks and a human review list. |
| What to tag | Model vocabulary, brand-specific schemas, evaluation criteria and board groupings. |
| How to measure it | First breakdown in analysis and the board's selected metric. Missing outcomes stay unavailable. |

**Compact** has seven messaging angles, seven whole-ad fields and six visual fields per card or interval. **Full** supports 19 whole-ad and 14 visual fields. Use the smallest set that changes a decision. [Choose a taxonomy](docs/calibration-playbook.md) · [Read the field definitions](docs/vision.md)

### Open a real review

Edit the generated config and brief, then use an approved local still. Supply multiple images in card order for a carousel. MP4 intake requires `ffprobe`.

```sh
python kit.py --workspace private/my-brand prepare --media private/ad.png --output private/batch.json
python kit.py --workspace private/my-brand report private/batch.json --output private/review.html
```

[![Coverage map and preflight with Ready, Refine and Hold decisions](docs/review-preview.png)](examples/demo.html)

**Ready** goes to a human reviewer. **Refine** identifies uncertainty or a useful change. **Hold** flags a confirmed blocking issue. Check the [review guide](docs/workflow.md) to attach approved previews, verify destinations, add peers and record feedback. The prompts produce briefs, storyboards and production directions. Your design tools produce the finished ads.

### Refresh with delivery data

Use verified creative revisions and an [authorized daily CSV](docs/analytics.md). The board keeps accounts, currencies, objectives, attribution policies and reporting cutoffs separate. Drafts stay out of results. Regenerate the board when a new export arrives.

```sh
python kit.py --workspace private/my-brand board private/verified-batch.json private/delivery.csv --previews private/ad.png --output private/board-updated.html
```

The [sample campaign](examples/board/) includes six source pictures and a generator. The kit also accepts delivery data without previews. No database or hosted application is required.

### Keep the evidence for the next brief

Run these commands on the fictional data. Repeat the import to check that the same delivery is counted once. The local SQLite ledger is optional. Each new export is a dated snapshot.

```sh
python kit.py context ingest examples/board/batch.json --db private/history.sqlite --delivery examples/board/delivery.csv
python kit.py context export --db private/history.sqlite --as-of 2026-05-02 --output private/context
python kit.py context evaluate private/context/selection.json --db private/history.sqlite --as-of 2026-05-02
```

[![Evidence and next-test suggestions for two fictional markets](docs/context-preview.png)](examples/context/index.html)

The same snapshot produces a [human summary](examples/context/briefing.md), [compact agent packet](examples/context/agent.json) and [machine records](examples/context/records.jsonl). The default example selection abstains. [Learn how to check an AI selection, record an outcome and include it in a new brief](docs/context.md). No model is trained in the background.

### Calibrate before trusting the tags

Change the model **or** the prompt while holding the other fixed. Measure fields separately. Compare response coverage, agreement with human references, supporting evidence and repeatability. The exercise below is fully offline.

```sh
python examples/benchmark/build.py private/benchmark-demo
python kit.py benchmark private/benchmark-demo/manifest.json --html private/benchmark.html
```

[![Synthetic field benchmark with separate accuracy and stability checks](docs/benchmark-preview.png)](examples/benchmark.html)

The deliberate errors in the demo show why stability and accuracy are different. [Run a controlled model comparison](docs/model-runs.md) with your own approved examples. It previews the call count locally by default and requires explicit authorization and a call limit to send anything.

## Connect your credentials

The demo and offline reports need no keys. Each optional connector has a separate scope. The kit reads environment variables from your process. Use a secret manager or a prompt that hides your input. Never commit keys, account identifiers, private copy or client exports.

| Integration | Supply | Capability |
|---|---|---|
| [Gemini vision and writing](docs/gemini.md) | `GEMINI_API_KEY` and an available model ID | Tag a revision with evidence, or run a writing skill. |
| [Gemini Embedding 2](docs/embeddings.md) | `GEMINI_API_KEY` | Build separate visual, message and combined vectors for eligible stills and image carousels. |
| [Meta Insights](docs/meta.md) | `META_ACCESS_TOKEN`, `META_AD_ID` and supported API version | Read daily delivery for a single explicitly mapped ad. No publishing or budget changes. |
| [Figma](docs/figma.md) | Local development plugin and a design JSON | Create editable layers on the selected page after confirmation. |
| [Canva](docs/canva.md) | Local PPTX or optional `CANVA_ACCESS_TOKEN` | Convert locally or import a draft with explicit upload and rights flags. |
| [Other tools](docs/connectors.md) | Your own export or observer implementation | Map delivery to the CSV contract or supply structured observations. |

For example, set `GEMINI_API_KEY` in the environment and replace `MODEL_ID` below. Review the matching packet first. The workspace command sends the assignment, selected skill, writing and visual directions, examples and eligible wording to Google. Reference notes and reviewer reminders remain local. Provider charges can apply.

```sh
python kit.py --workspace private/my-brand write concept-diversification \
  --model MODEL_ID --allow-upload \
  --output private/concepts.md
```

The `tag` and `embed` commands also require explicit upload permission, matching file digests and documented rights. Tagging sends original media, including embedded metadata. Remove sensitive content before preparing the batch. [See exact inputs, limits and setup](docs/gemini.md).

## What the system knows

The brief records intent. Vision records observations. Brand rules and the reviewer determine eligibility. Delivery records describe outcomes. Keeping these separate lets a team ask whether an ad actually communicates its intended benefit and whether similar executions perform differently across markets.

- [Creative diversity and Meta Andromeda](docs/andromeda.md) explains the scope of the metadata and why similarity is advisory. No private platform score is inferred or submitted.
- [Eight LLM skills](skills/README.md) · [Tagging guide](docs/vision.md) · [Editable vocabulary](config/taxonomy.json) · [Compiled schemas](schemas/) · [Example brand](config/brand.example.json)
- [Reporting research](docs/research.md) maps the analysis questions behind the design. [Evaluation](docs/evaluation.md) shows how to test reliability on your material.
- [Security and privacy](SECURITY.md) · [Contribution guide](CONTRIBUTING.md)

## Operating limits

Creative Signal Kit is a local application. It does not host accounts, synchronize an entire ad account, decide media rights or activate campaigns. **Ready** means ready for a human review. The toolkit checks supplied measurements and declarations. A model’s guess never establishes consent or approval. The production skills generate direction, scripts and prompts, not finished image or video files. Similarity thresholds are editable examples. Compare them against your own labelled cases.

Run `python -m unittest discover -s tests -v` to check the installation. Integration tests use mock transport. A passing test does not verify your credentials, model availability, account permissions or tagging accuracy.

## License

[MIT](LICENSE) covers this repository’s original code, documentation, skills and fictional examples. Third-party services, models, libraries and any media you supply have their own terms. Independent project. No endorsement by Meta, Google or Motion.
