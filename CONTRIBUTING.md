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
