# Creative Signal Kit

**Using the kit with your own brand, ads, or results?** Read [the assistant guide](docs/assistant-guide.md) first. Follow that workflow for marketing requests, including the fictional tour. Use this page for code changes.

## Repository map

- `kit.py` parses the local CLI. `src/creative_signal/` implements review, analysis, history and report rendering. Start with `python kit.py --help`.
- `config/` defines the vocabulary and example brand. `contracts.py` compiles the profile-specific files in `schemas/`. Preserve prior versions when changing meaning.
- `skills/<name>/SKILL.md` is canonical. Claude Code imports `AGENTS.md` through `CLAUDE.md`. Codex checkout shortcuts are generated. Edit the originals and run `python tools/codex_skills.py`.
- `examples/` holds fictional inputs and browser reports. `tools/package_demo.py` builds only reviewed files. [Documentation](docs/index.md) separates the core workflow from optional integrations.

## Make and verify a change

Read [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md). Keep real data, tokens, user paths and working databases out of version control, reports and examples. Use fictional tests and mock external providers. Never authorize uploads, ad changes or public deployments through a test.

```sh
uv sync --locked --extra design --extra plugin-check
uv run --locked --extra design --extra plugin-check python -m unittest discover -s tests -v
python tools/codex_skills.py --check
```

For UI changes run the relevant browser suites at both widths. Review regenerated examples before updating the demo manifest. Check the extracted demo and links. Use [release instructions](docs/publishing.md) for packaging and hosting.
