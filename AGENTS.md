# Creative Signal Kit

For a saved two-picture review, read [status and evidence](docs/review-desk.md), then [choose a safe next test](docs/agent-advice.md). A failed suggestion can coexist with a saved analysis. [Billing holds](docs/settlement.md) are separate. [Hosted execution](docs/hosted.md) is an explicit operator task.

**Using the kit with your own brand, ads, or results?** Read [the assistant guide](docs/assistant-guide.md) first. Follow that workflow for marketing requests, including the fictional tour. The exceptions are “Load my ads”, “Label my ads”, “Ask my ads”, “Suggest my next briefs”, “Check my new ad” and “Compare these ads”, right below, which need no reading first. Use this page for code changes.

## “Load my ads”

When someone asks to load, import or see their Meta ads, do this. They shouldn’t have to type a command or edit a file.

1. **Install the kit** if it isn’t here yet. Get it with `git clone` or **Download ZIP**, install [uv](https://docs.astral.sh/uv/getting-started/installation/) if it’s missing, and work in the kit’s folder.
2. **Run this.** You don’t need a brand setup first. Look in `private/` first. A folder with a `workspace.json` in it is their workspace, whatever its name is. Go on with that one. The folder next to it, with the same name and `-ads` at the end, only holds the files of the ads. If there are two workspaces, ask which brand this is for. Otherwise use a short name for their brand, or `my-brand`. `private/` never goes into version control.

   ```sh
   uv run --locked kit.py --workspace private/my-brand load-ads
   ```

   If they already exported files from Ads Manager, add `--route files`. The answer says what goes in which file. Ask on which day they exported them, and add `--read-on` if it wasn’t today.

3. **Follow the answer.** Each answer has `say`, what to tell the person, and `then`, what to run next. The first one asks how they want to connect, through their AI app (MCP) or with their own Meta API access. Ask that in plain words with the needs and limits it lists, and wait. In Codex, or another app that Meta doesn’t name for its connector, only their own Meta API access works. At the step `pick_result`, show the results it lists and ask which one counts. After that, ask only what the answer asks.
4. **Confirm only after their yes.** At the step `check`, the ads and pictures are in a private folder beside the workspace, but nothing is in the workspace yet. Send one short message with `say`, the questions under `ask`, and what matters to them from `check`. Add `--permission yes` or `--zeros-checked` only if they said so.
5. **Open My ads** for them when the step is `done` or `nothing_new`. Tell them which ads need something, as `needs` says. If `none_ready` is there, say that first. Then go on with the labels, as `then` says.

Never ask for a Meta token in the chat, and never open, print or copy the token file. The kit makes that file outside this folder, and the person pastes the token there. The kit only reads from Meta. More in [Bring in many ads](docs/many-ads.md).

## “Label my ads”

Labels put the ads in groups, such as themes, hooks and audiences. Use the workspace that `load-ads` made.

1. Run `save-labels`. If the workspace has no topics yet, it says so. Read the ads’ words, suggest customer questions, audiences and themes in one short message, and save the ones they agree with, using `save-topics`.
2. **Ask once how to label**, in the same message. The easy way is you, without an extra key. The advanced way is their own vision agent, with a Gemini key or one they host, such as in Google Cloud. Wait for the answer, and don’t pick for them. Then run `save-labels --with assistant`, `gemini` or `hosted`. Never ask for a key in the chat.
3. With `assistant`, it lists the pictures, the words and the choices. Open each picture and label one ad at a time. Don’t look at the results. If you aren’t sure, give your best answer with an honest confidence, and a person looks at it. Leave out only what nothing in the ad points to. Copy each ad’s `code` into its labels. For the customer question, the audience and the reason, quote the ad’s exact words in the note, or point to the picture. For an offer, also say if the reader can get it now, under which condition, and copy the whole sentence that states it. Give each amount its role, evidence ID and exact quote with unit in `amounts`. Use a null quote for an unresolved amount and [] when none applies. Explain all other lines, including the button, under `condition` or `not_terms`. See [offer evidence](docs/vision.md#amount-evidence). If the ad says there is no such offer, or it’s cut off, say so. Say under `inspection` which pictures and sounds you saw in full, and only what is true. With the other two, do what `then` or `next` says. If a reply is cut off, `whole_list` names the file that has all of it.
4. Save the labels with `--labels FILE --assistant NAME`. Keep the file in `private/`. The name is yours, such as `claude`. Then open My ads, and say in two or three sentences what the ads are mostly about. Start with `say`, which has how many ads have labels. An ad with two versions is one ad.
5. If ads are under `not_ready` or `no_question`, tell them which ones and what each needs. If the reply has `look_alikes`, nearly the same ads got different labels. Explain it when useful. Respect intentional variations.
6. If they say how much a group has to spend before you judge it, run `minimum-spend AMOUNT`.
7. For missing terms on a complete still, [inspect its evidence](docs/offer-reread.md) with `tools/recheck_offer.py`. Keep the first reading. A missing amount stays unresolved. Use supported groups immediately. Uncertain fields can stay unresolved. If the person wants a correction, use the exact `save-labels --correct` command from that revision. To restore the model tag set its value to `original`. For an existing offer question use `--agree` only after a yes for the exact offer and its terms.

## Comparing the message, program and delivery month

For audience, theme, campaign timing or incentive comparisons, use [message review](docs/message-review.md) after import. Run `review-messages` in the workspace. Review each ad independently. Give each reader only the private plan and permitted sources. Return the supplied form, with literal evidence for each value, and mark partial inspections. Never invent a second reader. Preview the answers, save on request and open **What the ads say** in My ads. Run `delivery-calendar` separately for observed exposure. No audience tag establishes targeting. No invitation or funding reference certifies a discount.

## “Ask my ads”

For any question about how the loaded ads are doing, such as “Which ads should I stop?”, “What changed?” or “What should I change in the mug ad?”.

1. Pick the question that fits best and run `ask-ads`. The questions are `stop`, `more`, `changed`, `new`, `lose`, `works`, `make`, `alike` and `ad`. The last one needs `--ad NAME`. It also shows the ad’s last days next to the days before, so use it for “Is this ad getting tired?”. For an ad they edited, `ad-001-v2` is only that version. Add `--days N`, `--from DATE --to DATE`, `--campaign NAME`, `--kind video` or `--running yes` or `no` if they asked about a part.
2. Start with `say`. Then name the ads or groups that matter, with their numbers as they are. `all` has the totals. **Don’t add up, average or guess a number yourself.** If you need another one, run the command with another choice. If no question gives it, say that the kit doesn’t work it out.
   The ads under `ask_if_running` may not run at all. Ask about that first, and don’t name one to stop or to give more money before you know.
3. Say which days it is about, and pass on what `notes` and `rules` say. The command only reads. It changes nothing in the workspace or in Meta.

If their ads aren’t loaded yet, start with “Load my ads”.

## “Suggest my next briefs”

For “What happened to this brief?” follow [brief results](docs/brief-results.md). Use the exact delivered version, full dates and preview code. Read `what_we_learned` on the next request. Cite only relevant current observations in the same market and goal. Keep possible explanations separate and never count a stale result.

1. Open the ads and read what each one promises, before you look at labels or results. Then run `next-briefs`. It lists the groups with their status, ideas next to what works well, weak steps, what moved, what looks or sounds alike, what has no ad yet, and the rules for a brief. If the reply gets cut off, read the file it names in `whole_list`.
2. Write three to five briefs and save them with `--briefs FILE --assistant NAME`. Say honestly in `evidence` what speaks for each one. Matching labels don’t make two ideas the same, so say in `changes` and `keeps` what is new and what stays on purpose. If the kit refuses one as a repeat, change the idea. Don’t only change the words.
3. Tell the person each idea in one sentence, with what speaks for it and when it counts as good, and ask which ones they want. Then run `--choose` and `--drop`. Say “none of the 10 ads with clear labels does this”, with the numbers under `looked_at`. Never say that no ad does it while some have no clear labels.
4. Ask which headline, post text, button, offer and proof they approve. Your own suggestion isn’t an approval. Save their words with `--approve FILE`. **Sharing a brief with a designer is on hold.** Don’t make a file, a message or a copy of it for somebody else, because a brief can hold words about their account. They can tell their designer in their own words. Never send My ads.

**Don’t make a picture, a template or a finished ad here.** Do that only when someone has chosen a brief and asks for it. Making pictures is in development.

## “Check my new ad”

This is for an ad they haven’t published yet. It says if the ad is really different from the ones they loaded.

1. Ask for the picture, the headline and the post text, unless they gave them. Then run `check-ad PICTURE --headline "…" --text "…"`. If there is no headline or no post text, write `none`. Add `--permission yes` if they made the picture or may use it. Add `--button` with its words if they told you. Several pictures are the cards of one carousel. If the workspace has several places, ask where it runs and add `--market`. If they say that they test one thing, add `--testing picture`, `headline`, `text` or `button`. Don’t guess either.
2. Follow `then`. If it lists the ad under `to_label`, look at the picture and the words and label it for what it shows. Don’t copy the labels of the ads it looks like. Copy the `code` it gives. Save them with `check-ad new-001 --labels FILE --assistant NAME`.
3. Tell them the answer in one or two sentences, name the closest ad, and open the page Check a new ad. If the reply has `twin`, name that draft first. Report `picture_reuse` separately before discussing imported ads. A shared image alone cannot establish that two drafts make the same promise. If the answer is “The same question. The rest isn’t clear”, don’t call it the same idea or a new one. Never call it new if `compared` says that some ads weren’t checked. Say how many were, and offer to label the rest. Pass on what `notes` says. `decision` has four checks next to the closest ad: the picture, the words, the proof and if it can be a test. Use `comparisons` to explain the look, offer, proof and audience for each named reference separately. A changed angle alone does not prove a new concept. End with one evidence-based next test labelled “Assistant suggestion” when useful. If it’s almost the same ad and they want a new idea, name something from `no_ad_covers`.

4. When the reply includes commands in `direct_review`, run them before calling a new promise or a repeat. Give a fresh reader only the two ads and the returned instructions. Hide the labels, scores, names and results. Open the listed files, compare the customer outcome separately from the visual template, and save one short reply per pair in the private workspace. Repeat each command with `--review FILE`. Tell the user what each ad promises, cite the evidence, and keep conflicts open. Describe a possible template as a design cue only. Never claim permission, delivery, or identical offers from a review.

Say that it compares their own ads. Don’t promise that Meta will see the ad as different, and don’t give a percentage. Different doesn’t mean better.

## “Compare these ads”

For exactly two PNGs and the same copy.csv, follow [the pair guide](docs/creative-pair.md). Use `tools/creative_pair.py` offline first. Cite both originals. Give a separate answer for customer gain, opening grid and visual execution. External readings are optional. Never treat a second opinion as an automatic veto.

The batch command is for 3 to 5 pictures in one folder, without a workspace, topics or results. For ads that are already loaded, use “Check my new ad” or `compare-ads` with two names.

1. The folder needs PNG files and a `copy.csv` with `file`, `headline`, `primary` and `button`. If the person gave you the words in the chat, write that file for them. Leave a cell empty if you don’t know the words, and write `none` only if the ad has none. Ask if they may use every picture, unless they said so.
2. Run `compare-ads FOLDER --permission yes`. Open every picture. Write one reading in the shape under `write`, for every ad and every listed pair, and save it outside of that folder. Judge the promise, the layout and the whole ad each on its own.
3. Run it again with `--review FILE`. If it refuses the reading, correct it against the ads, not against the message. Then give the person `answer` in your own short words: what repeats, what differs, what changed, and one next test, if there is one. Say what the assistant only saw or suggests. `commentary` has its reasons, which nobody checked. Never name a winner.

## Continuing work

For a saved two-PNG task, offer [Easy or Advanced](docs/levels.md) first. Preserve existing Agentic preferences. Check the workspace preference and current capabilities separately. [Worker health and recovery](docs/always-on.md) cover repeated reviews. Never treat a setup preference as authorization to install a service or upload.

For a two-PNG task use [the review desk](docs/review-desk.md). Start with [opening evidence](docs/opening.md). Keep each source and its later copy separate. Check [scope and outcomes](docs/evidence-context.md) with `evidence`. Reopen an existing run before considering a new one. Keep cloud and optional Hermes processing off unless the user authorized the exact operation. Treat an unknown attempt as unresolved.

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
