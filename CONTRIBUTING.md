# Contributing

Start with the [local workflow](docs/workflow.md). Keep changes small enough to review with a synthetic fixture.

## Changing a vocabulary

1. For a particular brand, keep the changes private. Override needs, audiences and themes in your brand config. Use `--taxonomy` for a complete alternate vocabulary.
2. For a shared change, explain how two reviewers can distinguish the labels and when to choose `unclear` or `inapplicable`. Bump the taxonomy version for meaning changes. Preserve the old snapshot or provide an explicit migration map. Never relabel historical rows silently.
3. Regenerate the public artifacts from fictional data. The example builder overwrites only the named synthetic fixtures. Use a fresh directory for HTML so the CLI can refuse accidental overwrites.
4. Add a positive and negative fixture, a missing-input case and an example of harmless reuse.

```sh
python kit.py schemas schemas
python examples/build_demo.py
python kit.py demo > examples/review.json
python -m unittest discover -s tests -v
```

## Providers

Implement the [observer protocol](src/creative_signal/provider.py) or normalize data to the [delivery contract](docs/analytics.md). Keep credentials out of fixtures. Mock network transport. Include tests for missing access, empty data, malformed payloads, private error strings and changed source files. Fail visibly on unsupported inputs. Keep activation and budget changes outside adapters.

Contributions must be original or licensed for inclusion under the repository's MIT terms. Do not submit real workspace exports or third-party ad assets.

## Regenerate the visual examples

Use the instructions in [Creative board](docs/board.md) and [Benchmark](docs/benchmark.md). Keep real content out of all tracked HTML, images and manifests. The fixture generator uses six supplied AI-generated stills for the fictional brand. Never submit working credentials, real customer photographs or external report data as examples.

Check both a desktop browser and a phone-width viewport. Exercise the period, location, format, sort direction, grouped results, comparison controls and evidence drawer. Test missing metrics and a draft linked in error. The example benchmark is a teaching fixture with intentional disagreements. Never convert it to a public reliability claim.

## Test and package a release

Run the offline Python suite with both requirements files installed. For browser checks install the development tools in your checkout.

```sh
npm install --no-save --no-package-lock --ignore-scripts playwright@1.62.1 axe-core@4.11.1
npx playwright install chromium
node tests/tour_browser.cjs
node tests/board_browser.cjs
node tests/portfolio_browser.cjs
node tests/watch_browser.cjs
node tests/start_browser.cjs
node tests/campaign_browser.cjs
node tests/import_browser.cjs
node tests/trends_browser.cjs
node tests/metrics_browser.cjs
node tests/studio_browser.cjs
node tests/learning_browser.cjs
node tests/advice_browser.cjs
node tests/accessibility_browser.cjs
python tools/package_demo.py dist/preview
```

Set `PYTHON` to the interpreter in your environment if it is not named `python`. To use an installed Chrome browser set `CHROME_CHANNEL=chrome`. Point `DEMO_ROOT` at `dist/preview/site` and rerun the tour test to exercise the package.

After reviewing changed fictional inputs and outputs, use `python tools/package_demo.py --refresh-manifest`. Inspect the diff in `tools/demo_manifest.json` before committing. A mismatch requires manual inspection. Never refresh it just to make CI pass.

Build from a clean checkout. The packager copies an explicit list of synthetic pages, media, inputs, references and the license. Review these files and their embedded content before distribution. Open `dist/preview/site/index.html` or extract the ZIP. Each build requires a new destination. Publishing and hosting are separate actions.

The checks workflow runs Python on Linux, macOS and Windows. It runs the browser tests on Linux. Verify each run before claiming compatibility. Record provider checks separately with sanitized files, explicit permission and a cost ceiling.
