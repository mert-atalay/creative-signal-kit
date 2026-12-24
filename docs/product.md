# The product in one page

For people and agents who change the kit. To use it with your own ads, open the [assistant guide](assistant-guide.md).

## What it is

Creative Signal Kit shows a marketing team what their Meta ads say, which kinds seem to work, and what to make next. It runs on their own computer, and they talk to it through Claude Code or Codex.

The person using it is a marketer. They shouldn’t have to type a command, edit a file or know what a revision ID is.

## The main flow

| They say | They get |
|---|---|
| “Load my ads” | One page with their ads’ pictures, words and results |
| “Label my ads” | Groups by theme, customer question, audience, hook and format |
| “Ask my ads” | A plain answer, with numbers the kit worked out |
| “Suggest my next briefs” | Three to five ideas, each with its reason and a finish line |
| “Check my new ad” | The closest ads they already have, and if the new one is really different |

New work should make one of these five clearer, faster or more reliable. [AGENTS.md](../AGENTS.md) has the exact steps for each.

## Rules that stay true

- **The kit does the maths.** An assistant never adds up, averages or guesses a number.
- **Honest about proof.** A group is a hint until a test supports it. “Too early to say” is a good answer. No score from Meta, no predicted delivery.
- **Unknown stays unknown.** A missing result isn’t zero, and a missing day isn’t a day without spend.
- **Labels don’t see results.** Whoever labels an ad never looks at how it did.
- **Read only.** The kit doesn’t launch, edit or pause ads, and it doesn’t change a budget.
- **People decide.** They confirm the import, choose the briefs and approve the ad.
- **Private by default.** Real ads, tokens and workspaces stay in `private/` or in the token’s own file. This repository is public and holds fictional data only. See [SECURITY.md](../SECURITY.md).
- **Old work keeps working.** Saved workspaces, labels and briefs open after an update. A changed meaning gets a new version.
- **Plain words.** Pages say “ad” and “idea”. Internal names stay in files.

## Not in the main flow

- **In development, off by default:** making ad pictures and the draft editor.
- **Experimental:** [Competitor Watch](experimental/watch.md).
- **Tested with simulated replies only:** loading ads with your own Meta token, video numbers, and labels from Gemini.

Update this page when one of these changes.

## Where to look next

| Task | Read |
|---|---|
| My ads and everything on it | [Many ads](many-ads.md) |
| Getting results from Meta | [Meta](meta.md) |
| Labels and their meaning | [Taxonomy](taxonomy.md) and [Vision](vision.md) |
| Metrics and chance | [Analytics](analytics.md) and [the worked case](case.md) |
| Setup, tests, releases | [CONTRIBUTING.md](../CONTRIBUTING.md) and [Publishing](publishing.md) |
| Proving a change works | [The verify skill](../.claude/skills/verify/SKILL.md) |
