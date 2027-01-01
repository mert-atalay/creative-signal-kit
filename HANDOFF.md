# Handoff: candidate after 1.7.0

Written 1 January 2027. Base: `01b2a43` (1.7.0). This branch holds all the code of the candidate. It is unreleased. Remove this file before a release.

## Rules from the owner

- Allowed here: work on this branch. Not without a clear yes: merge, push to `main` or a release branch, force push, tag, release, publish, deploy, a pull request, messages to anyone.
- Only made-up ads and fake providers. No real ad account, client data, tokens or paid calls. About 25 of 30 CAD of test budget is used, so plan no more paid tests.
- The owner is a marketer. Write to them in short, plain sentences, in Turkish or English as they do. Don't ask at every step. Finish the work.
- Commits carry the owner's name, with no AI credit and no co-author line. No em dashes in public texts.
- Reproduce a problem first, then write a test that fails before the fix. Never change a test just to make it pass. `tests/cases/clear_results.json` never changes (SHA-256 starts with `8d9d8e27`). Whoever fixes something doesn't write its acceptance tests. Many rules exist in Python and in JavaScript, so fix both.

## The goal

A new user can load their own ads, get a useful decision, bring a test result back and use it in the next brief. The candidate must be ready for an independent review.

## Done

Clear verdicts and groups, fixed test goals in briefs, Meta's own diversity and fatigue signals (read only), Easy and Advanced with Hermes, the private cloud adapter, five classes for a new ad, lessons with withdrawal, `start`, `brand-rules`, the page for dropping ads, weekly note, offer and claim checks, carousel and video openings, read-only MCP, pilot and comparison tools. `CHANGELOG.md` lists them.

The last round came from a private trial with public ads of one real company (none of it is here). On 12 drafts, fresh assistants with the kit gave the class of at least one of two blind model judges in 9, their second choice in 2, and another in 1. The search for the closest ad was developed on the same 12 drafts, so its 12 of 12 is optimistic.

## Left, in this order

1. **Fix the failing tests** below.
2. **Go through the review below.** It looked at the code before the last merge. Reproduce each finding here first. Finding 2 (a limit under `not_terms`) and the part of finding 10 about an old yes should be fixed already. Start with A1, A3 and A4, then B.
3. Have someone who didn't write the fixes test them.
4. Rebuild the example page (`python -B examples/many-ads/page.py`), look at the change, then `python -B tools/package_demo.py --refresh-manifest`.
5. Run everything in a clean copy: all Python tests, browser suites, `ruff` 0.17.8, `tools/codex_skills.py --check`, `uv lock --check`. Look at desktop and phone screens. Go from a new made-up brand to the second brief.
6. Final report in Turkish (`SONUC.md`) with what is done, what waits for a live check, what is blocked and what isn't done. The drafts of it, the patches and the review task for Codex are on the owner's Mac.

## Failing now

The last full Python run finished: 4003 tests, 1 skipped. These failed:

- `test_luck_in_lists` (new, not in 1.7.0). `_none_clear` in `ad_questions.py` says “No running ad clearly costs more”, and the tests allow “clearly” only for an ad that holds up. Idea: “No running ad costs more for sure, because luck alone can explain …”, for `more` as well. Then adapt “No running ad clearly” in `test_ask_ads`. `test_accept_real_round` needs luck in the first sentence. `test_the_only_running_ad_is_one_of_many_that_were_judged` pins the exact first sentence, so decide that one on its merits.
- `test_folder_compare.OldForm.test_the_packet_and_the_review_are_as_before` (from 1.7.0, don't change it). `compare_ads` in `pair_review.py` adds a `then` key to the form of the whole ads. Give the save command somewhere else, and adapt `test_pair_form` and the line in `AGENTS.md`.
- `test_review27_standalone.SeparateLimits.test_matching_limit_in_an_excluded_video_scene` (from 1.7.0, don't change it). Not looked into yet. Most likely the new question about set-aside lines, `_aside` in `offers.py`.
- `test_demo_package.DemoRelease.test_packaged_pages_and_docs_resolve_inside_the_zip` and five packaged browser checks. They wait for step 4.

## Decisions to keep

- Only a reading of two ads gives a class. Labels, words and files only find the ads to read. “Distinct concept” is about all ads, and it needs three read ads if labels are open or most ads have none.
- Fewer false verdicts are worth more open ones. A label or group is at most “worth a test”. Luck is named in the first sentence.
- A yes counts only for the ads that were asked about. A set-aside line with another saving or a limit asks a person.
- The offer policy stays `offer-v5`. A new number would cancel every earlier yes.
- Hermes can fail without losing a review. Older jobs get no new paid step.

## Setup

```sh
uv sync --locked --extra design --extra plugin-check
uv run --locked --extra design --extra plugin-check python -B -m unittest discover -s tests
npm install --prefix "$PWD" --no-save --no-package-lock playwright axe-core
```

Some tests use `ffmpeg` and `ffprobe`. The browser suites are `tests/*_browser.cjs` and expect Chrome.

## Next step

Run `python -B -m unittest discover -s tests -p "test_luck_in_lists.py"`, see it fail, and fix `_none_clear`.

## The independent review

I ran every finding in `kit/`. “New” and “older” come from the same case in `start/`. Both copies are unchanged. All data is fictional.
Run a script: `cd kit && mkdir -p ../out/tmp && TMPDIR=../out/tmp PYTHONPATH=../out:tests:. .venv/bin/python -B ../out/NAME.py < /dev/null`
Three need a first step: `h20_old_make.py ../out/tmp/old-home` in `start/` (with `../kit/.venv/bin/python`), before `h20_old_open.py ../out/tmp/old-home` and `h28_two.py`. `h21_receipt.py save ../out/tmp/receipt` in `start/`, then the same with `read` in `kit/`. `h24_pictures.py ../out/tmp/many 510`, then `h24_time.py ../out/tmp/many 485`.
The workspace is the pottery studio of the tests with 12 loaded ads, and `new-002` is the new ad. “All different” means that a reader answered “different” for the whole ads and for the openings.

I ran every finding in `kit/`. “Older” means that `start/` does the same. “New” means that `start/` did it better or doesn't have that step. Both copies are unchanged. All data is fictional.
Run a script: `cd kit && mkdir -p ../out/tmp && TMPDIR=../out/tmp PYTHONPATH=../out:tests:. .venv/bin/python -B ../out/NAME.py < /dev/null`
Three need a first step: `h20_old_make.py ../out/tmp/old-home` in `start/` (with `../kit/.venv/bin/python`), before `h20_old_open.py ../out/tmp/old-home` and `h28_two.py`. `h21_receipt.py save ../out/tmp/receipt` in `start/`, then the same with `read` in `kit/`. `h24_pictures.py ../out/tmp/many 510`, then `h24_time.py ../out/tmp/many 485`.
The workspace is the pottery studio of the tests with 12 loaded ads, and `new-002` is the new ad. “All different” means that a reader answered “different” for the whole ads and for the openings.

### A. A wrong answer

1. **“Distinct concept” while an ad with the very same picture is unread** (`h07b_same_card.py card` and `order`, `h07c_old_picture_in_carousel.py`). Input: (a) the new picture is the file of card 2 in the carousel ad-003, (b) the new carousel has the same three cards in another order, (c) card 2 of the new carousel is the file of ad-007. All pictures were looked at, ad-010 was named as closest, all different. Happened: “Distinct concept”, “1 of your 12 ads here was read next to it.”, no step left. ad-003 or ad-007 is unread, although `closest` says “One of its cards” or “The same cards in another order”. (b) and (c) are worse than before, because `start` read that ad first. (a) is older.
   - Should: a shared picture file is a reason to read, as `docs/many-ads.md:326` promises. Where: “cards” and “order” aren't in `CLOSE` (`draft_answer.py:102`), the photo search skips them (`new_ads.py:671`), and the sheets leave out a picture that the new ad has too without saying so (`lineup.py:86`).
2. **An offer is accepted without its condition, if you do what the kit says** (`h36_offer_hint.py`, also with `plain`). Input: text “Save up to 30% during the Spring Sale.”, picture “UP TO 30% OFF WHEN YOU SPEND $80”. The kit asks about that line and adds “A line that says the same offer again goes to not_terms.” I put it there. Happened: the label is sure, and the $80 isn't in the offer. The same with FOR MEMBERS ONLY, FOR NEW CUSTOMERS, YOUR FIRST ORDER, WITH CODE GLAZE, IN STORE ONLY and UNTIL SUNDAY. “15% OFF FOR MEMBERS” there is accepted too. `docs/vision.md:211` and `CHANGELOG.md:14` say that the kit asks about another amount, but it only does if the label lists the 15% as well. New: the hint, the guide sentence, and that a condition in words is accepted, so this label passes now. Older: a line in `not_terms` is believed (with a text that has no condition, `start` accepted it too).
   - Should: if such a line has more than the offer itself, or another amount, it stays a question. Where: `offers.py:355`, `:371`, `:526`, `assistant_labels.py:234`. The form also says “Never put restrictions there”, and My ads shows the line as “Not a condition, says the label” (both only read).
3. **“Distinct concept” with 0 of 12 ads read** (`h35_left_out.py`, `h10_weakest_distinct.py`). Input: the answer about the sheets without `comes_close`, then only the other new ad is read, all different. Happened: the kit doesn't say that the field is missing (an empty list is refused). “Distinct concept”, “0 of your 12 ads here were read next to it.”, no step left. The title with 0 read is older, but the new guide says that only this answer “is about all your ads” (`many-ads.md:332`).
   - Should: ask for the missing field, and need at least one loaded ad for this title. Where: `lineup.py:243`, `draft_answer.py:377`.
4. **The luck sentence contradicts its own numbers** (`h13_luck.py 500 67`, also `80 16`, `100 19`, `200 31`). Happened: 67 ads in the list, “Luck alone can put about 50 of 500 ads in this list, so it doesn’t explain most of them.” That is 75%. With 16 of 80 it is half. The assistant is told the same. New.
   - Should: say “most” only if luck makes less than half of the list. Where: `ad_questions.py:625`, `:635`, `:699`.

### B. Stuck, or work for nothing

5. **The photo search takes a shared background for the same photo** (`h37_milder.py`, `h25_template.py`, `h26_template_flow.py`). Input: ten ads, each with its own photo and words. With one busy pattern on half of the picture or more, 43 to 45 of 45 pairs are “the same photo”. With one set and another product it is 45 of 45. Plain frames, gradients and thin borders are fine (0 or 1). Happened: with 20 such ads loaded, a new one needs 40 readings of 20 ads. In `start` it was 8 of 4. Each step says “It seems to show the same photo”, which isn't true. It grows with each such ad. New.
   - Should: if a new ad matches many ads that differ from each other, that is the design and no reason to read them all. `many-ads.md:348` only says 3 of 9,800 and should name this case. Where: `photos.py:194`, `new_ads.py:741`.
6. **A picture test can't be finished** (`h31_template_test.py`, `h05_picture_test.py`). Input: the words of “Mug”, another photo in the same busy design or a new cut, `--testing picture`. Happened: “One step left”, “You said you test the picture, but it isn’t known for both.”, next “Make only the picture different from “Mug”, or check it as a new ad.” The person did just that. It stays after a reader saw two different looks. `start` said “The picture file differs from “Mug”. Check the artwork”. New.
   - Should: say “look at both”, and let a saved reading settle it. Where: `new_ads.py:674`, `:1783`, `:2257`, `:2312`.
7. **An edited ad that kept its picture gives the same step for ever** (`h02b_earlier_version.py`, `h03_photo_versions.py`). Input: ad-007 has a second version with other words and the same picture. Its picture is named as closest, or the search finds it. Happened: `run_next` is `compare-ads new-002 ad-007` again and again. The readings are saved, but it stays “0 of your 12 ads here were read”. New for these two ways. `start` had it for the same photo.
   - Should: name the newest version. Where: `lineup.py:305` takes the first one in a tie, and `pair_review.py:620` drops readings of an older version.
8. **Two sheets, answered one after the other, go in a circle** (`h08b_two_sheets_circle.py`, 30 pictures). Happened: “24 of 30” after sheet 1, “6 of 30” after sheet 2, then 24, 6, 24. The same photo and the closest ad from sheet 1 are gone without a word. The step is always “Look at the sheets that nobody opened yet.” and never says which. Overwriting is older, the endless command is new.
   - Should: add to what was saved, and name the open sheets. Where: `lineup.py:297`, `draft_answer.py:557`.
9. **A closest ad that nobody can read blocks the answer for ever** (`h04_mixed.py`, `h30_placements.py`, `h11_permission_no.py no`). Happened: a mixed ad is on the sheets and gets named. “Read it next to ad-007, where Meta mixes the pictures and words.”, no command, and `compare-ads` refuses it. It is still open after four other ads were read. An ad with another picture in stories gets the same sentence, which is wrong there. After the permission “no” it says “Say if you may use the picture”, although that was answered. New for closest ads.
   - Should: say once that this ad can't be read, and go on with the next closest. Where: `draft_answer.py:513`.
10. **The question about labels** (`h18_labels.py`, `h19_many_rows.py`), new. “I don't know” can't be saved with `--correct`, and `start` and My ads then ask the same for ever. A yes also covers ads that came later: asked about 3 ads, more labels saved, and the same `yes_to_all` accepted labels of 10 ads (the reply lists them). With 18 rows it asks 12 and says that the others are “such as for hooks” and “can wait”. Six are themes and come back right after the yes, “before anything else”. The page shows all 18 at once.
    - Should: keep “I don't know”, tie a yes to the ads that were shown, and name what is left. Where: `ad_import.py:1210`, `:1294`, `:1361`, `first_step.py:186`, `ads.js:1143`.
11. **`see_videos` stops at the first video that can't be read** (`h06_videos.py`, `h06b_videos.py`). Input: the first video is mixed or its file is gone. Happened: “Missing or invalid media. Check the imported files.”, and the next reply names the same command. The other videos never get stills. New. Where: `lineup.py:152` takes `names[0]`.
12. **An honest “unclear” is asked again for ever** (`h09b_unclear.py`). The promise in the openings is saved as unclear. Each time the step is “Read the opening next to “Vase” on its own.” Older, now as an exact command. It should say that this can stay open. Where: `draft_answer.py:504`, `:558`.

### C. Smaller

13. **Counts that don't match** (`h16`, `h15`, `h17`). 5 of 12 ads were read, and `then` says “It has 3 of the 12 loaded ads, so say that nobody read the others”. “The next reply then starts with the ads that you named” and `many-ads.md:337` aren't true if the search found photos: none of the three named ads was in `direct_review`. Where: `new_ads.py:2852`, `:2862`.
14. **Saved Gemini replies are refused** (`h21_receipt.py`), new. Receipts made with `start` give “Request changed.” (`field_recovery.py:395`). The guide text changed (`provider.py:57`), the version is still `evidence-v14` (`gemini.py:21`). Only for people who read saved replies again.
15. **The card and the page disagree** (`h14_together.py`), older. Card: “The readings don’t agree if it looks new, so this stays open.” List of new ads and `compare-ads`: “Visual refresh”. Where: `draft_answer.py:598`.
16. A 16 bit gray copy of a photo isn't found (`h22`). With only videos loaded and no ffmpeg, the step is `--look-at-all`, and that is refused (`h33`, older).

### Checked and in order

- An old workspace made with `start` (6 drafts, 10 readings, sheets, labels) opens with the same classes, labels and readings (`h20`). My folder has no copy of 1.7.0, so I didn't test one.
- Bombs, cut off, empty, false and animated files are refused in 0.1 s with a clear sentence. CMYK, palette with transparency, 1 bit, turned, 1 x 1 and 20,000 x 40 work (`h22`). A picture of 40 x 20,000 can take 12 to 20 s, also in `start` (`h23`).
- Eight commands at once on one workspace: nothing lost, no file broken (`h28`). Readings with and without sound, and the opening read first, give sensible steps (`h09`, `h29`, `h38`).
- Time with about 500 loaded ads and 5 new ones (`h24`): the first check takes 4.5 to 5.0 s, before 3.5 to 4.1 s. Every later check takes 0.1 s. The page and 22 sheets are as fast as before.
- 11 test files, one at a time, 188 tests, all pass. So no test catches the findings above. Not checked: the whole suite, a real ffmpeg, real photos, Windows, the page in a browser.
