# Installation and command reference

The [review desk](review-desk.md) groups local jobs, optional paid processing and recovery under `harness`. Use `evidence` to read current context and `link-evidence` to preview an assignment link. Use `review-offer` to recheck a current still. See [evidence scope](evidence-context.md) and [opening comparisons](opening.md).

For the first session, [prepare a pair](first-campaign.md), [try one image](first-ad.md) or open [the use case](case.md) before configuring integrations. [Connection checks](connections.md) are optional.

Use [the review levels](levels.md) for setup. After `harness init`, `harness health` reads the queue without opening ad content. `harness init --adviser` decides once whether Hermes suggests a next test in Advanced, and `--main-only` leaves it out for one job. `harness check-hermes` tries a local tool exchange using an installed SDK and fictional answers. [Worker setup and recovery](always-on.md) includes an optional foreground queue and startup files for macOS and Linux.

After any completed review see [harness advice](agent-advice.md). For a cloud workspace, see [harness budget and harness reconcile](settlement.md). To evaluate the separate private worker, run `python -m integrations.hosted.example` with the [hosted guide](hosted.md).

## Core commands

After [installation](#install-the-cli), run `python kit.py launch` to try the fictional case offline. Use `python kit.py --help` for the full list, or `python kit.py board --help` for one command’s inputs and flags. Put global options such as `--workspace DIR` before the command.

| Command | Use it to |
|---|---|
| `start` | See where you are and what to do next. It finds your workspace in `private/`, changes nothing and works before any setup. |
| `launch` | Open the [interactive demo](../examples/index.html) in your browser. |
| `load-ads` | [Load your Meta ads](many-ads.md#load-your-meta-ads) with their pictures and results. It says what to do at each step and works before `onboard`. |
| `onboard` | Set up a [private brand workspace](onboarding.md). In an agent, choose [start](agent-quickstart.md#first-conversation). |
| `review` | Check a [local batch](workflow.md#bring-your-own-exports) against the brief and print JSON. |
| `board` | Build an [interactive HTML report](board.md) to compare ad performance. |
| `learn` | Sync approved results and review [evidence for the next brief](learning.md) in a workspace. |
| `tag-batch` | [Preview tagging requests](tag-batch.md#rehearse-with-a-fictional-ad) locally. The default dry run requires no key and sends nothing. |

More that you may need early:

- `save-topics` adds customer questions, audiences and themes from a JSON file. Use it when a workspace made by `load-ads` needs labels. Without a file it changes nothing and lists what your ads say, so that your assistant can suggest some.
- `brand-rules` shows or changes [what your ads may and may never say](onboarding.md#add-or-change-your-rules-later). It previews a change and names the loaded ads that break it.
- `minimum-spend` sets how much an ad in My ads has to spend before it [gets an answer](many-ads.md#what-works-well). Use an amount, or `auto`.
- `good-cost` sets [what a result may cost](many-ads.md#what-works-well) for My ads to say that it works well. Use an amount, or `auto` to compare with your other ads.
- `meta-signals` asks Meta [what it says about variety and fatigue](meta-signals.md) in your loaded ads. It needs your own Meta API access and only reads from Meta.
- `check-labels` lets two people judge your ads and counts [how often the labels are right](evaluation.md#measure-your-own-labels). It’s optional.
- `ask-ads` answers [ready questions about your loaded ads](many-ads.md#ask-your-ads), such as which ones to stop or what changed. `ask-ads week` is a note of at most five lines. It only reads.
- `next-briefs` lists what your ads say and what none of the labelled ones says yet, saves the [briefs](many-ads.md#briefs) your assistant writes, and keeps the ones you choose. `--approve` keeps the words you approve. `--sheet`, a file for a designer, is on hold.
- `compare-ads` reads two saved ads side by side, or [3 to 5 pictures in one folder](many-ads.md#three-to-five-ads-in-one-folder) without a workspace.
- `check-ad` compares [a new ad with the ones you loaded](many-ads.md#check-a-new-ad) before you publish it. It also shows [offers and claims](many-ads.md#offers-and-claims) that no approved claim covers. `--market` says where it runs, and `--testing` which one thing you change on purpose. `--in-order` goes through [the cards of a carousel or the first seconds of a video](many-ads.md#what-people-see-first).
- `mcp` answers the same questions for [an app without a terminal](connections.md#an-app-without-a-terminal). The app starts it, and it only reads.
- `desk` opens My ads with [a place to drop a new ad](many-ads.md#drop-a-new-ad-on-the-page). It runs on your computer until you stop it.
- `add-ads` [brings in many ads](many-ads.md) and their results from one folder. The first run saves nothing.
- `save-labels` lists ads for your assistant to label, checks its answer and saves it. [No API key needed](vision.md#let-an-assistant-label-many-ads). Choose who labels with `--with assistant`, `gemini` or `hosted`. `--same` gives look-alike ads [the same label](many-ads.md#labels-you-check).
- `pages` rebuilds a workspace’s start page, designer’s brief, two-ad form and import page [after you change its settings](history-upgrades.md#what-you-can-change-in-place). To keep a copy of one page somewhere else, use `status --html FILE` for the start page or `campaign-form --output FILE` for the form.

**Advanced / optional commands** appear alphabetically below the eight core commands in help. The legacy `demo` command prints the fictional review as JSON. For live tagging, `tag` uploads one revision to Gemini with `--allow-upload`. A `tag-batch` upload also needs the confirmation code from a reviewed preview. Check rights and potential provider charges before authorizing either upload.

## Install the CLI

From the extracted project, use `uv run --locked kit.py launch` for the offline tour. Replace `python kit.py` with `uv run --locked kit.py` for other commands. To include slide export and the full test suite, use `uv sync --locked --extra design`, then `uv run --locked --extra design python -m unittest discover -s tests`. The project lock is checked against `pyproject.toml`. Keep the checkout together.

Alternatively, install one hashed dependency list with pip. The design export includes the core dependencies.

Run these commands in the project folder with Python 3.11 or newer.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --require-hashes -r requirements.txt
python kit.py board --output private/board.html
```

On Windows use `py -3 -m venv .venv` and `.venv\Scripts\Activate.ps1` in PowerShell. Use a new output filename for each snapshot.

Open `private/board.html`. Select **Cost / qualified** to reorder the gallery, press **+** on two ads and choose **Compare**. Open **Patterns** to group the same delivery by hook, theme or angle. Switch locations and check whether the same conclusion holds. Select the title of a carousel to see its cards and the evidence for its tags.

### One workspace for the whole review

Move the downloaded answers file into a private folder. Run the command below from the project root. For a terminal-only interview, omit the answers option.

```sh
python kit.py onboard private/my-brand --answers private/answers.json
python kit.py --workspace private/my-brand status
python kit.py --workspace private/my-brand packet brief-synthesis --output private/brief-packet.md
```

Open `private/my-brand/index.html`. It says what to do next, for a new ad or for ads you already ran. For a new ad, hand `brief.html` to whoever designs it. The packet lets you inspect the writing instructions and context before sending anything. Try the [sample answers](../examples/brand-session.json) and [finished summary](../examples/workspace.html) first.

| Your choice | Where it takes effect |
|---|---|
| Audience, need and message | Brief synthesis and concept direction. The reviewer checks the intended theme and audience **after** vision tagging. |
| Brand voice, visual rules and proof | Writing packets, approved wording, local checks and a human review list. |
| What to tag | Model vocabulary, brand-specific schemas, evaluation criteria and board groupings. |
| How to measure it | First breakdown in analysis and the board's selected metric. Missing outcomes stay unavailable. |

**Compact** has seven messaging angles, seven whole-ad fields and six visual fields per card or interval. **Full** supports 19 whole-ad and 14 visual fields. [Strategy](taxonomy.md) adds detailed hooks, persuasion mechanics and creative devices with 26 whole-ad and 15 visual fields. Use the smallest set that changes a decision. [Choose a taxonomy](calibration-playbook.md) · [Read the field definitions](vision.md)

### Open a real review

Edit the generated config and brief, then use an approved local still. For an image on your review card, use [first-ad](first-ad.md). The commands below produce a metadata-only report. Supply multiple images in card order for a carousel. MP4 intake requires `ffprobe`.

```sh
python kit.py --workspace private/my-brand prepare --media private/ad.png --output private/batch.json
python kit.py --workspace private/my-brand report private/batch.json --output private/review.html
```

[![Coverage map and preflight with Ready, Refine and Hold decisions](review-preview.png)](../examples/demo.html)

**Ready** goes to a human reviewer. **Refine** identifies uncertainty or a useful change. **Hold** flags a confirmed blocking issue. Check the [review guide](workflow.md) to attach approved previews, verify destinations, add peers and record feedback. The prompts produce briefs, storyboards and production directions. Your design tools produce the finished ads.

### Refresh with delivery data

Use [confirmed creative revisions](first-ad.md) and an [authorized daily CSV](analytics.md). The board keeps accounts, currencies, objectives, attribution policies and reporting cutoffs separate. Drafts stay out of results. Regenerate the board when a new export arrives.

```sh
python kit.py --workspace private/my-brand board private/verified-batch.json private/delivery.csv --previews private/ad.png --output private/board-updated.html
```

The [sample campaign](../examples/board/) includes six source pictures and a generator. The kit also accepts delivery data without previews. No database or hosted application is required.

### Keep the evidence for the next brief

Run these commands on the fictional data. Repeat the import to check that the same delivery is counted once. The local SQLite ledger is optional. Each new export is a dated snapshot.

```sh
python kit.py context ingest examples/board/batch.json --db private/history.sqlite --delivery examples/board/delivery.csv
python kit.py context export --db private/history.sqlite --as-of 2026-05-02 --output private/context
python kit.py context evaluate private/context/selection.json --db private/history.sqlite --as-of 2026-05-02
```

[![Evidence and next-test suggestions for two fictional markets](context-preview.png)](../examples/context/index.html)

The same snapshot produces a [human summary](../examples/context/briefing.md), [compact agent packet](../examples/context/agent.json) and [machine records](../examples/context/records.jsonl). The default example selection abstains. [Learn how to check an AI selection, record an outcome and include it in a new brief](context.md). No model is trained in the background.

### Calibrate before trusting the tags

Change the model **or** the prompt while holding the other fixed. Measure fields separately. Compare response coverage, agreement with human references, supporting evidence and repeatability. The exercise below is fully offline.

```sh
python examples/benchmark/build.py private/benchmark-demo
python kit.py benchmark private/benchmark-demo/manifest.json --html private/benchmark.html
```

[![Synthetic field benchmark with separate accuracy and stability checks](benchmark-preview.png)](../examples/benchmark.html)

The deliberate errors in the demo show why stability and accuracy are different. [Run a controlled model comparison](model-runs.md) with your own approved examples. It previews the call count locally by default and requires explicit authorization and a call limit to send anything.

## Workspace learning

After [onboarding](onboarding.md), place approved exports in your dedicated [performance inbox](performance-import.md).

```sh
python kit.py --workspace private/brand learn sync
python kit.py --workspace private/brand learn watch --interval 60
```

The second command stays in the foreground. Inspect `learning/index.html` after changes. See [the learning workflow](learning.md) for human decisions, generation receipts, the filtered dashboard and a reproducible offline lab.

## Portfolio

- [Build a portfolio](portfolio.md) with or without performance data. [Tag multiple versions](tag-batch.md) or add your own observations.
- [Evaluate thresholds](calibration.md) on labelled pairs. Inspect a separate test report before changing any setting.

## In development: making ad pictures

This isn’t part of the main flow. [Pick a brief](strategy-workflows.md) first. To try the [draft editor](design.md), add `--with-editor` when you build a board or portfolio. You can also [start a still ad](create-ad.md) from the command line.

## Competitor research

Run `python kit.py watch --output private/example-watch` for a fictional report. Build your own [watch](watch.md) from [reviewed captures](capture.md) and optional [reference-only vision tags](watch-from-vision.md). The [inbox listener](watch-refresh.md) processes local files only. Check the separate [archive scope](archive-export.md) before considering a provider request.

## Optional connections

Run `python kit.py doctor` to check local components. See [setup status and tested boundaries](setup.md).

The demo and offline reports need no keys. Each optional connector has a separate scope. The kit reads environment variables from your process. Use a secret manager or a prompt that hides your input. Never commit keys, account identifiers, private copy or client exports.

| Integration | Supply | Capability |
|---|---|---|
| [Gemini vision and writing](gemini.md) | `GEMINI_API_KEY` and an available model ID | Tag a revision or batch, run a writing skill or generate a draft with a supported copy or image model. |
| [Gemini Embedding 2](embeddings.md) | `GEMINI_API_KEY` | Build separate visual, message and combined vectors for eligible stills and image carousels. |
| [All your Meta ads](many-ads.md) | A Meta sign-in in your AI app, or a token in a private file | `load-ads` reads the ads, pictures and daily results of one ad account. No publishing or budget changes. |
| [Meta Insights for one ad](meta.md#read-one-ad-with-your-own-access) | `META_ACCESS_TOKEN`, `META_AD_ID` and supported API version | Read daily delivery for a single explicitly mapped ad. No publishing or budget changes. |
| [Figma](figma.md) | Local development plugin and a design JSON | In development. Create editable layers on the selected page after confirmation. |
| [Canva](canva.md) | Local PPTX or optional `CANVA_ACCESS_TOKEN` | In development. Convert locally or import a draft with explicit upload and rights flags. |
| [Data warehouse](connectors.md#use-a-warehouse-export) | Daily CSV and matching creative inventory JSON | Rebuild local reports from files. Direct connections and scheduling are external. |
| [Other tools](connectors.md) | Your own export or observer implementation | Map delivery to the CSV contract or supply structured observations. |

For example, set `GEMINI_API_KEY` in the environment and replace `MODEL_ID` below. Review the matching packet first. The workspace command sends the assignment, selected skill, writing and visual directions, examples and eligible wording to Google. Reference notes and reviewer reminders remain local. Provider charges can apply.

```sh
python kit.py --workspace private/my-brand write concept-diversification \
  --model MODEL_ID --allow-upload \
  --output private/concepts.md
```

The `tag` and `embed` commands also require explicit upload permission, matching file digests and documented rights. Tagging sends original media, including embedded metadata. Remove sensitive content before preparing the batch. [See exact inputs, limits and setup](gemini.md).

## What the system knows

The brief records intent. Vision records observations. Brand rules and the reviewer determine eligibility. Delivery records describe outcomes. Keeping these separate lets a team ask whether an ad actually communicates its intended benefit and whether similar executions perform differently across markets.

- [Creative diversity and Meta Andromeda](andromeda.md) explains the scope of the metadata and why similarity is advisory. No private platform score is inferred or submitted.
- [Four core actions and 18 specialist skills](../skills/README.md) · [Tagging guide](vision.md) · [Editable vocabulary](../config/taxonomy.json) · [Compiled schemas](../schemas/) · [Example brand](../config/brand.example.json)
- [Reporting research](research.md) maps the analysis questions behind the design. [Evaluation](evaluation.md) shows how to test reliability on your material.
- [Security and privacy](../SECURITY.md) · [Contribution guide](../CONTRIBUTING.md)

## Operating limits

Creative Signal Kit is a local application. It reads the ads and results you load. It does not host accounts, keep them in step with Meta by itself, decide media rights or activate campaigns. **Ready** means ready for a human review. The toolkit checks supplied measurements and declarations. A model’s guess never establishes consent or approval. The production skills generate direction, scripts and prompts, not finished image or video files. Similarity thresholds are editable examples. Compare them against your own labelled cases.

Run `python -m unittest discover -s tests -v` to check the installation. Integration tests use mock transport. A passing test does not verify your credentials, model availability, account permissions or tagging accuracy.
