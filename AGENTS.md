# Creative Signal Kit

**Using the kit with your own brand, ads, or results?** Read [the assistant guide](docs/assistant-guide.md) first. Follow that workflow for marketing requests, including the fictional tour. The exceptions are “Load my ads”, “Label my ads” and “Suggest my next briefs”, right below, which need no reading first. Use this page for code changes.

## “Load my ads”

When someone asks to load, import or see their Meta ads, do this. They shouldn’t have to type a command or edit a file.

1. **Install the kit** if it isn’t here yet. Get it with `git clone` or **Download ZIP**, install [uv](https://docs.astral.sh/uv/getting-started/installation/) if it’s missing, and work in the kit’s folder.
2. **Run this.** You don’t need a brand setup first. If `private/` already has a folder that ends in `-ads`, go on with that name. Otherwise use a short name for their brand, or `my-brand`. `private/` never goes into version control.

   ```sh
   uv run --locked kit.py --workspace private/my-brand load-ads
   ```

3. **Follow the answer.** Each answer has `say`, what to tell the person, and `then`, what to run next. The first one asks how they want to connect, through their AI app (MCP) or with their own Meta API access. Ask that in plain words with the needs and limits it lists, and wait. In Codex, or another app that Meta doesn’t name for its connector, only their own Meta API access works. At the step `pick_result`, show the results it lists and ask which one counts. After that, ask only what the answer asks.
4. **Confirm only after their yes.** At the step `check`, the ads and pictures are in a private folder beside the workspace, but nothing is in the workspace yet. Send one short message with `say`, the questions under `ask`, and what matters to them from `check`. Add `--permission yes` or `--zeros-checked` only if they said so.
5. **Open My ads** for them when the step is `done` or `nothing_new`. Tell them which ads need something, as `needs` says. Then go on with the labels, as `then` says.

Never ask for a Meta token in the chat, and never open, print or copy the token file. The kit makes that file outside this folder, and the person pastes the token there. The kit only reads from Meta. More in [Bring in many ads](docs/many-ads.md).

## “Label my ads”

Labels put the ads in groups, such as themes, hooks and audiences. Use the workspace that `load-ads` made.

1. Run `save-labels`. If the workspace has no topics yet, it says so. Read the ads’ words, suggest customer questions, audiences and themes in one short message, and save the ones they agree with, using `save-topics`.
2. Run `save-labels` again. It lists the pictures, the words and the choices. Open each picture and label one ad at a time. Don’t look at the results, and leave out what you can’t tell.
3. Save the labels with `--labels FILE --assistant NAME`. Then open My ads, and say in two or three sentences what the ads are mostly about.
4. If they say how much a group has to spend before you judge it, run `minimum-spend AMOUNT`.
5. If some labels wait for a person, ask about them one at a time with the pictures. Run `--agree` only after a yes.

## “Suggest my next briefs”

1. Run `next-briefs`. It lists the groups with their status, what moved, what looks or sounds alike, what has no ad yet, and the rules for a brief.
2. Write three to five briefs and save them with `--briefs FILE --assistant NAME`. If the kit refuses one, change the idea. Don’t only change the words.
3. Tell the person each idea in one sentence and ask which ones they want. Then run `--choose` and `--drop`.

**Don’t make a picture, a template or a finished ad here.** Do that only when someone has chosen a brief and asks for it. Making pictures is in development.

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
