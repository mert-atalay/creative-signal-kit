# Contributing

Start with the [local workflow](docs/workflow.md). Keep changes small enough to review with a synthetic fixture.

## Reproduce the release environment

The project runs from an extracted checkout so the CLI can find its adjacent assets. The source of dependency constraints is `pyproject.toml`. With uv installed, use `uv sync --locked --extra design` and `uv run --locked --extra design python kit.py doctor`. With pip in a clean Python 3.11+ environment, use either `python -m pip install --require-hashes -r requirements.txt` for core only or `python -m pip install --require-hashes -r requirements-design.txt` for the full runtime including PowerPoint export and all tests. The second file includes core.

For intentional updates use the uv version from [CI](.github/workflows/checks.yml). Keep the lock tied to public PyPI and review the diff before committing. To update a single package use `uv lock --upgrade-package PACKAGE`. Regenerate both pip files and run the local checks.

```sh
uv lock --check
uv export --frozen --no-header --no-annotate -o requirements.txt
uv export --frozen --no-header --no-annotate --extra design -o requirements-design.txt
uvx ruff==0.17.8 check kit.py src tools tests examples
uvx pip-audit==2.10.0 --strict --disable-pip --require-hashes -r requirements-design.txt
```

The last command checks the pinned packages against public advisories. It can require network access. Keep real data, private package names and credentials out of the project and dependency files.

**Temporary dependency advisory, 22 December 2026.** The unfiltered audit reports CVE-2026-137940 for Pillow 13.0.0. The [Pillow advisory](https://github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9) concerns integer operations in ImageMath. The kit does not use that module. CI emits a warning and permits this single advisory only while the exact version remains pinned, no application source uses ImageMath and the public release is still 13.0.0. The maintainers identify 13.1.0 as the patched version. Once available, upgrade to a fixed release, regenerate the lock and both exports, remove the exception block and arguments in CI, then run the unfiltered audit and the test suite again.

## Maintain the agent plugins

Keep `skills/<name>/SKILL.md` canonical. The [Claude manifest](.claude-plugin/plugin.json) and [portable manifest](plugin.json) both use the standard `skills/` directory. Register the same root in the [Claude marketplace](.claude-plugin/marketplace.json) and [Codex marketplace](.agents/plugins/marketplace.json). A plugin update needs a matching new version in both manifests, the Python package, `pyproject.toml` and `uv.lock`.

Use a plain two-field YAML header with a lowercase hyphenated name matching its folder and one descriptive sentence. Keep names within 60 characters to leave room for tracked Codex checkout shortcuts. Update the [skills index](skills/README.md) and its tested counts when changing the catalog. Every Main Quest action must point at the [assistant guide](docs/assistant-guide.md) and [agent quickstart](docs/agent-quickstart.md). Keep [AGENTS.md](AGENTS.md) focused on code and routing. Keep the root `CLAUDE.md` a one-line import.

```sh
uv run --locked --extra plugin-check python -m unittest discover -s tests -p 'test_plugins.py' -v
python -m unittest discover -s tests -p 'test_codex_skills.py' -v
```

Run `python tools/codex_skills.py` after a skill change and commit the generated pointers. Check them with `python tools/codex_skills.py --check`. The first command includes the optional YAML parser. The standard suite also enforces the restricted header format without adding a runtime dependency. Cross-platform tests exercise the shortcut generator in temporary folders. Never run it against a real workspace during a release check.

For a release, validate both clients against a clean extraction in isolated profiles. Check `claude plugin validate --strict .claude-plugin/marketplace.json` and `claude plugin validate .claude-plugin/plugin.json`. Claude may warn that an installed plugin does not load its root CLAUDE.md as project context. Verify all four entry skills read the shared guide themselves. Follow the [local install guide](docs/agent-quickstart.md) in each client. Check `claude plugin details creative-signal-kit@creative-signal` and `codex plugin list --marketplace creative-signal --json`, then try the local example from an unrelated working folder. Check for extra cache files and duplicate commands. Keep real authorizations and client data out of the rehearsal.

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

After a change to `examples/index.html`, `examples/vision/prompt.txt` or `src/creative_signal/chance.js`, run `python tools/front_page.py`. It copies the tested calculation and the prompt into the front page and renews the hashes that allow its script and style.

Check both a desktop browser and a phone-width viewport. Exercise the period, location, format, sort direction, grouped results, comparison controls and evidence drawer. Test missing metrics and a draft linked in error. The example benchmark is a teaching fixture with intentional disagreements. Never convert it to a public reliability claim.

## Test and package a release

Use the full environment described above for the offline Python suite. For browser checks install the development tools in your checkout.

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
node tests/desk_browser.cjs
node tests/pilot_browser.cjs
node tests/accessibility_browser.cjs
python tools/package_demo.py dist/preview
```

Set `PYTHON` to the interpreter in your environment if it is not named `python`. To use an installed Chrome browser set `CHROME_CHANNEL=chrome`. Point `DEMO_ROOT` at `dist/preview/site` and rerun the tour test to exercise the package.

After reviewing changed fictional inputs and outputs, use `python tools/package_demo.py --refresh-manifest`. Inspect the diff in `tools/demo_manifest.json` before committing. A mismatch requires manual inspection. Never refresh it just to make CI pass.

Build from a clean checkout. The packager copies an explicit list of synthetic pages, media, inputs, references and the license. Review these files and their embedded content before distribution. Open `dist/preview/site/index.html` or extract the ZIP. Each build requires a new destination. Publishing and hosting are separate actions.

The checks workflow runs Python on Linux, macOS and Windows. It runs the browser tests on Linux. Verify each run before claiming compatibility. Record provider checks separately with sanitized files, explicit permission and a cost ceiling.
