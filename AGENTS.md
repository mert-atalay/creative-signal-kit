# Creative Signal Kit

**Using the kit with your own brand, ads or results?** Begin with this. It says where the person is and what comes next. It changes nothing and needs no reading first.

```sh
uv run --locked kit.py start
```

Then follow the part below for what they ask. For anything else in marketing, and for the fictional tour, read [the assistant guide](docs/assistant-guide.md). For code changes, go to [the repository map](#repository-map).

## “Load my ads”

When someone asks to load, import or see their Meta ads, do this. They shouldn’t have to type a command or edit a file.

1. **Install the kit** if it isn’t here yet. Get it with `git clone` or **Download ZIP**, install [uv](https://docs.astral.sh/uv/getting-started/installation/) if it’s missing, and work in the kit’s folder.
2. **Run this.** You don’t need a brand setup first. Use the workspace that `start` names. If there is none, use a short name for their brand, or `my-brand`. The folder next to it with `-ads` at the end only holds the files of the ads. `private/` never goes into version control.

   ```sh
   uv run --locked kit.py --workspace private/my-brand load-ads
   ```

   If they already exported files from Ads Manager, add `--route files`. The answer says what goes in which file. Ask on which day they exported them, and add `--read-on` if it wasn’t today.

3. **Follow the answer.** Each answer has `say`, what to tell the person, and `then`, what to run next. The first one asks how they want to connect, through their AI app (MCP) or with their own Meta API access. Ask that in plain words with the needs and limits it lists, and wait. In Codex, or another app that Meta doesn’t name for its connector, only their own Meta API access works. At the step `pick_result`, show the results it lists and ask which one counts. After that, ask only what the answer asks.
4. **Confirm only after their yes.** At the step `check`, the ads and pictures are in a private folder beside the workspace, but nothing is in the workspace yet. Send one short message with `say`, the questions under `ask`, and what matters to them from `check`. Add `--permission yes` or `--zeros-checked` only if they said so.
5. **Open My ads** for them when the step is `done` or `nothing_new`. Tell them which ads need something, as `needs` says. If `none_ready` is there, say that first. Then go on with the labels, as `then` says.

Never ask for a Meta token in the chat, and never open, print or copy the token file. The kit makes that file outside this folder, and the person pastes the token there. The kit only reads from Meta. More in [Bring in many ads](docs/many-ads.md).

## “Label my ads”

Labels put the ads in groups, such as themes, hooks and audiences. Use the workspace that `load-ads` made. Each answer of the kit has the form, the choices and the rules for the labels, so follow those.

1. Run `save-labels`. If the workspace has no topics yet, run `save-topics` first. It lists what the ads say. Suggest customer questions, audiences and themes in one short message, and save the ones they agree with.
2. **Ask once how to label**, in the same message, and don’t pick for them. The easy way is you, without an extra key. The advanced way is their own vision agent, with a Gemini key or one they host, such as in Google Cloud. Then run `save-labels --with assistant`, `gemini` or `hosted`. Never ask for a key in the chat.
3. With `assistant`, open each picture and label one ad at a time, without looking at its results. A video has stills, or `see_it` makes them. Quote the ad’s exact words, or point to the picture. If you aren’t sure, give your best answer with an honest confidence. Say under `inspection` only what you really saw and heard in full. With the other two, do what `then` or `next` says. If a reply is cut off, `whole_list` names the file that has all of it.
4. Save with `--labels FILE --assistant NAME`. Keep the file in `private/`. The name is yours, such as `claude`. **Then ask about the rows under `ask`**, in one short message and by group: “These 9 ads seem to answer ‘Is it comfortable?’. Is that right?” Without this answer most groups stay empty. After a yes to all of them run `yes_to_all` as it is. If one ad doesn’t fit, correct only that one afterwards, and after a no do what `if_no` or `if_no_offer` says. Rows under `ask_again` changed in the meantime, so ask about those once more.
5. Open My ads, and say in two or three sentences what the ads are mostly about, starting with `say`. An ad with two versions is one ad. Name the ads under `not_ready` or `no_question`, and what each needs. `look_alikes` are nearly the same ads with different labels. That can be on purpose.
6. If they say how much an ad has to spend before you judge it, run `minimum-spend AMOUNT`.
7. To correct a label, use the exact `save-labels --correct` command of that version, with the value `original` to go back. Say `--agree` for an offer only after a yes to that exact offer and its terms. If the terms of a picture are missing, [look again](docs/offer-reread.md) and keep the first reading. What can’t be read stays open.

## “Add my brand rules”

This is for words no ad may say, approved promises, buttons and the voice. Run `brand-rules`. Ask its questions in one short message, and use only what they say or a paper they give you. Save the parts that change in a private file, run `brand-rules --rules FILE`, and show them word for word what would change, what would go, and which loaded ads already break a new rule. Add `--confirm` only after their yes. An approved promise needs the exact words, its source and the day it ends.

## Comparing the message, program and delivery month

For audience, theme, timing or incentive comparisons, run `review-messages` and follow [message review](docs/message-review.md). Review each ad on its own, with a literal quote for each value, and never invent a second reader. `delivery-calendar` shows when ads ran. No label proves who was targeted, and no invitation or funding note is a discount.

## “Ask my ads”

For any question about how the loaded ads are doing, such as “Which ads should I stop?”, “What changed?” or “What should I change in the mug ad?”.

1. Run `ask-ads` with the question that fits best: `week`, `stop`, `more`, `changed`, `new`, `lose`, `works`, `make`, `alike`, `meta`, `learned` or `ad`. `ad` needs `--ad NAME` and also answers “Is this ad getting tired?”. `week` takes no other choice, and you say its lines in their order. `ad-001-v2` is only that version of an edited ad. Add `--days N`, `--from DATE --to DATE`, `--campaign NAME`, `--kind video` or `--running yes` or `no` if they asked about a part.
2. Start with `say`. Then name the ads or groups that matter, with their numbers as they are. **Don’t add up, average or guess a number yourself.** If you need another one, run the command with another choice. If no question gives it, say that the kit doesn’t work it out. Ads under `ask_if_running` may not run at all, so ask about that before you name one to stop or to give more money.
3. “Not clear yet” is an answer. Call an ad that only leans one way one to watch. The same goes for an ad with `clear_among_all` false, because among many ads luck can put one in the list. A label or a group never works well. Say “worth a test” or “often costs more”, and how its ads do by themselves, as `each_ad` says.
4. Say which days it is about, and pass on what `notes` and `rules` say. The command only reads.
5. For “What does Meta say about my ads?” use `ask-ads meta`, and `meta-signals` first if nobody asked Meta yet or the signals are old. Say each label and score as Meta’s own word, and never as good or bad. What Meta says about an ad set isn’t about one of its ads, and a draft has no signal. [More](docs/meta-signals.md).

If their ads aren’t loaded yet, start with “Load my ads”.

## “Suggest my next briefs”

1. Open the ads and read what each one promises, before you look at labels or results. Then run `next-briefs`. It lists the groups, ideas, weak steps, what moved, what has no ad yet, what their tests showed under `what_we_learned`, and the rules for a brief. If the reply gets cut off, read the file under `whole_list`.
2. Write three to five briefs and save them with `--briefs FILE --assistant NAME`. Say honestly in `evidence` what speaks for each one, and in `changes` and `keeps` what is new and what stays on purpose. Cite only current lessons from the same market and goal. Never cite one that no longer counts. If the kit refuses a brief as a repeat, change the idea and not only the words.
3. Tell the person each idea in one sentence, with what speaks for it and when it counts as good, and ask which ones they want. Then run `--choose` and `--drop`. Say “none of the 10 ads with clear labels does this”, with the numbers under `looked_at`. Never say that no ad does it while some have no clear labels.
4. Ask which headline, post text, button, offer and proof they approve. Your own suggestion isn’t an approval. Save their words with `--approve FILE`. **Sharing a brief with a designer is on hold.** Don’t make a file, a message or a copy of it for somebody else, because a brief can hold words about their account. They can tell their designer in their own words. Never send My ads.
5. For “What happened to this brief?” follow [brief results](docs/brief-results.md), with the exact version that ran and the preview code. Don’t keep lessons in your own memory. The kit has them, and they can change.

**Don’t make a picture, a template or a finished ad here.** Do that only when someone has chosen a brief and asks for it. Making pictures is in development.

## “Check my new ad”

This is for an ad they haven’t published yet. It says if the ad is really different from the ones they loaded.

1. Ask for the picture, the headline and the post text, unless they gave them. Run `check-ad PICTURE --headline "…" --text "…"`, and write `none` for one it doesn’t have. Several pictures are the cards of one carousel. Add `--permission yes`, `--button`, `--market` (which place) or `--testing` (the one thing they test: `picture`, `headline`, `text` or `button`) only if they said so. If the workspace has several places, ask which.
   - If they want to drop it on a page, run `desk` in the background and open the address it prints. When they say “Go on with new-001”, run `check-ad new-001`.
2. Follow `then`. Label the ad for what it shows, and don’t copy the labels of ads it looks like.
3. **Read before you answer**, without labels, costs or results in mind, or give it to a fresh reader with only the files and the instructions.
   - Run `look_at_all`. If it gives `see_it` or `see_videos`, run that first. Open the new picture and every sheet, and save what you saw with `--looked FILE`. Under `comes_close`, name the one to three ads that come closest as a whole, such as the same collection or the same offer.
   - Run the commands in `direct_review` of the newest reply, one pair at a time. Judge what the customer gets and how it looks separately. Save it with the command that the form gives at the end of `evidence`.
   - If the whole ads promise different things, run `opening_review` and save that with the command under `then`. Then `run_next` is the command for what is still open.
   - For a carousel or a video, go through the cards or stills with `--in-order` and `--seen FILE`, after `--transcript FILE` if they have one. Never write about movement, cuts or sound from stills. [More](docs/many-ads.md#what-people-see-first).
4. **Tell them what `different` says**, in its words: if it’s really different, what it’s like and why, what to change, what to keep, and the one next test. Say how many of their ads were read. With “Insufficient evidence”, say what is left to read, and don’t call the ad new or a repeat. Open the page Check a new ad.
5. Pass on `claims`, rules first. Ask the person for the source of each row with the state `source`, and never supply one. Don’t call a claim true, legal or allowed by Meta.
6. The rest is a first look by files and labels, and it can’t settle anything. Pass on `twin`, `picture_reuse` and `notes`. If `compared` says that some ads weren’t checked, offer to label them. For a new idea, name something from `no_ad_covers`.

Say that it compares their own ads. Don’t promise that Meta will see the ad as different, and don’t give a percentage. Different doesn’t mean better.

## “Compare these ads”

For exactly two PNGs and the same copy.csv, follow [the pair guide](docs/creative-pair.md). Use `tools/creative_pair.py` offline first. Cite both originals. Give a separate answer for customer gain, opening grid and visual execution. External readings are optional. Never treat a second opinion as an automatic veto.

The batch command is for 3 to 5 pictures in one folder, without a workspace, topics or results. For ads that are already loaded, use “Check my new ad” or `compare-ads` with two names.

1. The folder needs PNG files and a `copy.csv` with `file`, `headline`, `primary` and `button`. If the person gave you the words in the chat, write that file for them. Leave a cell empty if you don’t know the words, and write `none` only if the ad has none. Ask if they may use every picture, unless they said so.
2. Run `compare-ads FOLDER --permission yes`. Open every picture. Write one reading in the shape under `write`, for every ad and every listed pair, and save it outside of that folder. Judge the promise, the layout and the whole ad each on its own.
3. Run it again with `--review FILE`. If it refuses the reading, correct it against the ads, not against the message. Then give the person `answer` in your own short words: what repeats, what differs, what changed, and one next test, if there is one. Say what the assistant only saw or suggests. `commentary` has its reasons, which nobody checked. Never name a winner.

## Continuing work

For a saved two-picture review, read [status and evidence](docs/review-desk.md), then [choose a safe next test](docs/agent-advice.md). A failed suggestion can coexist with a saved analysis. [Billing holds](docs/settlement.md) are separate. [Hosted execution](docs/hosted.md) is an explicit operator task.

For a saved two-PNG task, offer [Easy or Advanced](docs/levels.md) first. Preserve existing Agentic preferences. A new Advanced setup records Hermes or `none` as its adviser once. Never add advice to an older setup or job that didn’t approve it. Check the workspace preference and current capabilities separately. [Worker health and recovery](docs/always-on.md) cover repeated reviews. Never treat a setup preference as authorization to install a service or upload.

For a two-PNG task use [the review desk](docs/review-desk.md). Start with [opening evidence](docs/opening.md). Keep each source and its later copy separate. Check [scope and outcomes](docs/evidence-context.md) with `evidence`. Reopen an existing run before considering a new one. Keep cloud and Hermes processing off unless the user authorized the exact operation. The preview names both parts and their cost. Treat an unknown attempt as unresolved.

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
