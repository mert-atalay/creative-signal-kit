---
name: verify
description: Use when a change to the Creative Signal Kit is about to be committed, pushed, released or called done, and when someone asks to verify, test or check that a page, command, label, number, brief, import or skill really works.
---

# Verify a change to the kit

A change is verified when you have watched the changed behaviour work. Passing
tests alone are the first half.

## 1. See what changed

```sh
git status --short && git diff --name-only origin/main
```

## 2. Run the checks that match

First time in a checkout: `uv sync --locked --extra design --extra plugin-check`.

| Changed | Run |
|---|---|
| Any Python, JavaScript or HTML | The whole suite below |
| Any Python | `uvx ruff==0.17.8 check kit.py src tools tests examples` as well |
| Any page | Its browser suite (step 3) |
| Words that state a rule, a number or a limit | Find the rule in the code and compare. A page can look right and say something false |
| A command | Run it on the fictional tour workspace and read its `say`, `next` and `notes` as the user would |
| `skills/`, a manifest, `AGENTS.md` | `.venv/bin/python tools/codex_skills.py --check` |
| `examples/`, `docs/` listed in the demo, `src/creative_signal/chance.js` | `.venv/bin/python tools/package_demo.py dist/preview` (it needs a new folder each time). If it reports a mismatch, read the changed files before you refresh the manifest |
| Dependencies | The lock, export and audit commands in [CONTRIBUTING.md](../../../CONTRIBUTING.md) |

The whole suite takes about four minutes in one process. This runs the same
files four at a time and prints how each one ended. Every line must start with
`OK`:

```sh
export logs=$(mktemp -d); ls tests | grep '^test_.*\.py$' | xargs -P 4 -I{} sh -c '.venv/bin/python -m unittest discover -s tests -p {} >"$logs/{}.log" 2>&1; echo "$(tail -1 "$logs/{}.log") {}"' | sort; echo "Logs: $logs"
```

- `OK (skipped=1)` means a test didn't run. Look in the log to see why. Without
  `ffprobe`, tests of the examples are skipped.
- “Run examples/many-ads/page.py” means a public example is out of date. First
  check that your change is right, then run it and review the new page.
  Rebuilding turns the test green even if the change is wrong.

## 3. Watch it work in a browser

Install once, as in [CONTRIBUTING.md](../../../CONTRIBUTING.md): `playwright@1.62.1`
and `axe-core@4.11.1`. Then run the suites for the pages you touched:

```sh
PYTHON=.venv/bin/python node tests/ads_browser.cjs
```

| Page | Suite in `tests/` |
|---|---|
| My ads: groups, labels, briefs, check a new ad | `ads_browser.cjs` |
| Board, comparison | `board_browser.cjs`, `campaign_browser.cjs` |
| Portfolio | `portfolio_browser.cjs` |
| CSV import | `import_browser.cjs` |
| Start and setup | `start_browser.cjs` |
| Front page and tour | `tour_browser.cjs` |
| Metrics, trends, learning, advice | `metrics_browser.cjs`, `trends_browser.cjs`, `learning_browser.cjs`, `advice_browser.cjs` |
| Competitor watch | `watch_browser.cjs` |
| Draft editor | `studio_browser.cjs` |
| Any page | `accessibility_browser.cjs` as well |

If several pages load the file you changed, run the suite of each. Search for its
name in `src/creative_signal/` to see which ones do. For a visual change, take a
screenshot at 1366 and 390 pixels wide and look at both.

## 4. Name what this can't prove

Tests use fictional ads and simulated replies. These need the owner's yes and
approved data first:

- loading a real Meta ad account, with the connector or a token
- a real Gemini or hosted vision run, and its cost
- Figma, Canva and PowerPoint import in the real app

Never put real ads, names, results or tokens in a test, an example, a commit or
the report below. This repository is public.

## 5. Report

End with these six lines. Every line is required. Write "nothing" if it is empty.

```text
Verdict:     <ready, or not ready and why>
Changed:     <behaviour, in one sentence>
Ran:         <each command and its result>
Saw:         <what you watched happen and where, and if it was right>
Not proven:  <what still needs a real account, a paid model or a person>
Next:        <the one decision or step needed, and from whom>
```

If a check failed or couldn't start, say so on the `Ran` line. The verdict is
"not ready" until it passes or the owner accepts it.
