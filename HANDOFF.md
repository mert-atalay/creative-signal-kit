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

## State of this branch

All findings of the independent review (A1 to C16) were reproduced and fixed, each with a test that fails on the old code (`tests/test_review28_*.py`). A separate agent, which wrote none of the fixes, tested them (`tests/test_accept_review28*.py`), and what it found is fixed too. `SONUC.md` is the report for the owner, in Turkish. It says what was checked, what waits for a live check and what is open.

## Left

1. An independent review of the changes since `c50f6a0`.
2. The live checks that `SONUC.md` lists.
3. Remove this file and `SONUC.md` before a release. Releasing needs a clear yes from the owner.

## Decisions to keep

- Only a reading of two ads gives a class. Labels, words and files only find the ads to read. “Distinct concept” is about all ads, and it needs three read ads if labels are open or most ads have none.
- Fewer false verdicts are worth more open ones. A label or group is at most “worth a test”. Luck is named in the first sentence.
- “Distinct concept” also needs somebody who says which ads come closest, or that one shows the same photo.
- A yes counts only for the ads that were asked about. A set-aside line with another saving or a limit asks a person. “I don’t know” is an answer too, and it isn’t asked again.
- The offer policy stays `offer-v5`. A new number would cancel every earlier yes.
- Hermes can fail without losing a review. Older jobs get no new paid step.

## Setup

```sh
uv sync --locked --extra design --extra plugin-check
uv run --locked --extra design --extra plugin-check python -B -m unittest discover -s tests
npm install --prefix "$PWD" --no-save --no-package-lock playwright axe-core
```

Some tests use `ffmpeg` and `ffprobe`. The browser suites are `tests/*_browser.cjs` and expect Chrome.
