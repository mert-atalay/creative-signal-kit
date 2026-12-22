# Creative Signal Kit

**Find repeated ideas, check finished ads and see how each creative performs.** A local Python toolkit for brand teams, designers and analysts. Bring your own brand rules, customer needs, media and API credentials. No hosted account or database is required.

[Quick start](#quick-start) · [Use your own brand](docs/workflow.md) · [Vision](docs/vision.md) · [Analytics](docs/analytics.md) · [LLM skills](skills/README.md) · [MIT](LICENSE)

![Synthetic creative review showing the coverage map and draft decisions](docs/review-preview.png)

## What you get

| Task | What the kit does |
|---|---|
| See where the work repeats | Group distinct concepts by message, need, audience, hook or another axis across stills, carousels and video. Separate drafts from eligible inventory. |
| Design a different approach | Use six portable skills for evidence tagging, briefs, distinct concepts, image and carousel direction, video storyboards and copy review. |
| Understand a creative | Attach 19 whole-ad tags and 14 visual fields per card or video interval. Inspect the supporting copy, image region or time span. Compare tag stability across three independent runs. |
| Check a batch | Compare hashes, artwork, message and joint similarity. Check dimensions, supplied bounds, location marks, claims, CTA and destination host against your rules. |
| Review with your team | Open a self-contained HTML report. See **Ready**, **Refine** or **Hold**, inspect the evidence and download feedback on an individual finding. |
| Measure what ran | Split daily spend, clicks, inquiries and qualified outcomes by revision, concept, location, format, placement or creative tags. Open the weekly comparison in a browser. |

## Quick start

**No installation needed to explore.** Download the repository ZIP from GitHub, extract it and open [examples/demo.html](examples/demo.html) and [examples/metrics.html](examples/metrics.html) locally in a browser. GitHub’s code view shows the source. Both examples are fictional and work offline.

For the CLI, run these commands from the project folder with Python 3.11 or newer.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python kit.py demo
python kit.py report --output private/review.html
python kit.py analyze examples/driftloom.json examples/delivery.csv \
  --split headline_tactic --html private/performance.html
```

On Windows use `py -3 -m venv .venv` and activate with `.venv\Scripts\Activate.ps1` in PowerShell. Put multiline commands on one line. Pick a new output file for each run.

**Try it.** Open the review and switch from Angle to Headline tactic. A planned headline test uses the same photo as the control. A different-looking carousel repeats its message. A local video points to the wrong market. Open each draft to see why the decisions differ.

## Use your own brand

```sh
python kit.py init private/brand
```

Edit the generated `brand.json`, `brief.json` and `assignment.txt`. Replace all demonstration content, including the fictional placement rectangles. Define your needs, themes, permitted actions, locations, evidence expiry and voice. Use opaque references and keep actual files private.

```sh
python kit.py --brand private/brand/brand.json prepare private/brand/brief.json \
  --media private/ad.png --output private/batch.json
python kit.py --brand private/brand/brand.json report private/batch.json \
  --output private/first-review.html
```

Supply several stills after `--media` in card order for a carousel, or a single MP4 with `ffprobe` available. [Add a second creative, attach optional previews and configure local checks](docs/workflow.md).

## Connect your credentials

The demo and offline reports need no keys. Each optional connector has a separate scope. The kit reads environment variables from your process. Use a secret manager or a prompt that hides your input. Never commit keys, account identifiers, private copy or client exports.

| Integration | Supply | Capability |
|---|---|---|
| [Gemini vision and writing](docs/gemini.md) | `GEMINI_API_KEY` and an available model ID | Tag a revision with evidence, or run a writing skill. |
| [Gemini Embedding 2](docs/embeddings.md) | `GEMINI_API_KEY` | Build separate visual, message and combined vectors for eligible stills and image carousels. |
| [Meta Insights](docs/meta.md) | `META_ACCESS_TOKEN`, `META_AD_ID` and supported API version | Read daily delivery for a single explicitly mapped ad. No publishing or budget changes. |
| [Other tools](docs/connectors.md) | Your own export or observer implementation | Map delivery to the CSV contract or supply structured observations. |

For example, set `GEMINI_API_KEY` in the environment and replace `MODEL_ID` below. The command sends the assignment, selected skill and brand context, including the claims register, to Google. Review those inputs first. Provider charges can apply.

```sh
python kit.py --brand private/brand/brand.json write concept-diversification \
  private/brand/assignment.txt --model MODEL_ID --allow-upload \
  --output private/concepts.md
```

The `tag` and `embed` commands also require explicit upload permission, matching file digests and documented rights. Tagging sends original media, including embedded metadata. Remove sensitive content before preparing the batch. [See exact inputs, limits and setup](docs/gemini.md).

## What the system knows

The brief records intent. Vision records observations. Brand rules and the reviewer determine eligibility. Delivery records describe outcomes. Keeping these separate lets a team ask whether an ad actually communicates its intended benefit and whether similar executions perform differently across markets.

- [Creative diversity and Meta Andromeda](docs/andromeda.md) explains the scope of the metadata and why similarity is advisory. No private platform score is inferred or submitted.
- [Tagging guide](docs/vision.md) · [Editable vocabulary](config/taxonomy.json) · [Compiled schemas](schemas/) · [Example brand](config/brand.example.json)
- [Reporting research](docs/research.md) maps the analysis questions behind the design. [Evaluation](docs/evaluation.md) shows how to test reliability on your material.
- [Security and privacy](SECURITY.md) · [Contribution guide](CONTRIBUTING.md)

## Operating limits

Creative Signal Kit is a local application. It does not host accounts, synchronize an entire ad account, decide media rights or activate campaigns. **Ready** means ready for a human review. The toolkit checks supplied measurements and declarations. A model’s guess never establishes consent or approval. The production skills generate direction, scripts and prompts, not finished image or video files. Similarity thresholds are editable examples. Compare them against your own labelled cases.

Run `python -m unittest discover -s tests -v` to check the installation. Integration tests use mock transport. A passing test does not verify your credentials, model availability, account permissions or tagging accuracy.

## License

[MIT](LICENSE) covers this repository’s original code, documentation, skills and fictional examples. Third-party services, models, libraries and any media you supply have their own terms. Independent project. No endorsement by Meta, Google or Motion.
