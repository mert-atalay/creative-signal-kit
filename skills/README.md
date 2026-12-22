# Choose a Creative Signal Kit skill

Pick the decision you need to make. For a question in ChatGPT or Claude, use one of the five Markdown files below. For a local workspace, jump to the [four plugin actions](#main-quest). The [extended skills](#extended-skills) cover production, research and review.

## Five core skills

Open a skill, copy its full Markdown into your chat or attach the file, then give the assistant the inputs in that row. You can start with the fictional examples without installing anything. A chat assistant may need the contents of linked files supplied separately.

| My question | Skill | Try it with | Ask for |
|---|---|---|---|
| Why do similar click rates hide a cost gap? | [Performance diagnosis](performance-diagnosis/SKILL.md) | [Two ads and their results](../examples/strategy/performance-diagnosis.txt) | Where the gap appears, a competing explanation and one check |
| What should I change in the next ad? | [Controlled iteration](controlled-iteration/SKILL.md) | [A headline to test](../examples/strategy/controlled-iteration.txt) | One change, what stays fixed and when to call the test inconclusive |
| How do I turn an idea into a brief? | [Brief synthesis](brief-synthesis/SKILL.md) | [Brand rules](../config/brand.example.json) and a goal, such as explaining which part a commuter can replace | A one-page brief with the allowed claim and a way to test understanding |
| Which suggestions have enough evidence? | [Evidence selection](evidence-selection/SKILL.md) | [A dated packet](../examples/context/agent.json) and the [selection schema](../schemas/selection.schema.json) | JSON with traceable choices or an empty list. [Validate it locally](../docs/context.md#use-a-controlled-ai-loop) before review |
| What can I actually see in this ad? | [Evidence tagging](evidence-tagging/SKILL.md) | [A still](../examples/board/art/frame-0.webp) and the [frame labels](../config/taxonomy.json) in a chat that accepts images | A table of visible details, their locations and uncertainty. Leave unseen parts unknown |

**Only want to look at one ad?** Paste the [short vision agent prompt](../examples/vision/prompt.txt) and attach the ad’s picture. It needs no other file. Evidence tagging holds the vision agent’s full instructions.

**Try performance diagnosis first.** Paste the skill and the two-ad example, then ask the following.

> Use just these two fictional ads. Where does the difference in cost per qualified inquiry appear? Show your calculations, name one thing we should verify and tell me what we still cannot conclude.

Check the answer against the [worked case](../docs/case.md). The evidence selection exercise uses a different date range and metric. Keep those results separate.

## Main Quest

These four actions guide a local project. Choose any starting point. [Set up Claude Code or Codex](../docs/agent-quickstart.md) or read the [assistant guide](../docs/assistant-guide.md).

| Action | What you get | Claude Code plugin | Codex plugin | Codex checkout |
|---|---|---|---|---|
| [Start](start/SKILL.md) | A fictional walkthrough or a private brand workspace | `/creative-signal-kit:start` | `$creative-signal-kit:start` | `$csk-start` |
| [Preflight](preflight/SKILL.md) | A verdict on the export, the first fix and a recheck | `/creative-signal-kit:preflight` | `$creative-signal-kit:preflight` | `$csk-preflight` |
| [Compare](compare/SKILL.md) | A delivery preview or a comparison within campaigns | `/creative-signal-kit:compare` | `$creative-signal-kit:compare` | `$csk-compare` |
| [Learn](learn/SKILL.md) | A next test grounded in a reviewed outcome | `/creative-signal-kit:learn` | `$creative-signal-kit:learn` | `$csk-learn` |

The checkout entries point to the same files as the plugins. If Codex also shows a plugin prefix, search for `csk-start` and select the displayed entry.

## Extended skills

These 13 skills cover narrower tasks. Use a file directly or substitute its folder name in a command above. For example, try `/creative-signal-kit:hook-lab`, `$creative-signal-kit:hook-lab` or `$csk-hook-lab`.

| I need to… | Skill | What I get |
|---|---|---|
| Set up brand rules | [Brand onboarding](brand-onboarding/SKILL.md) | A guided interview and a private setup file |
| Interpret customer research | [Audience insight](audience-insight/SKILL.md) | A sourced customer question and an alternative reading |
| Go beyond variations on one idea | [Concept diversification](concept-diversification/SKILL.md) | Distinct concepts and a way to compare them |
| Try stronger openings | [Hook lab](hook-lab/SKILL.md) | Different tactics and one line to test |
| Plan an image or sequence | [Still and carousel](still-carousel/SKILL.md) | A background prompt, layout and editable copy |
| Plan a video | [Video storyboard](video-storyboard/SKILL.md) | Timed shots and a sound-off edit plan |
| Write for a presenter | [Creator script](creator-script/SKILL.md) | A script with evidence and permission checks |
| Check wording and implications | [Copy and claim review](copy-claim-review/SKILL.md) | Unsupported claims and proposed fixes |
| Prioritize design fixes | [Creative critique](creative-critique/SKILL.md) | Specific edits and acceptance checks |
| Understand an existing ad | [Ad breakdown](ad-breakdown/SKILL.md) | An explanation by shot or card |
| Track a rival library | [Competitor watch](competitor-watch/SKILL.md) | A dated baseline, changes and coverage gaps |
| Learn from a public ad | [Competitor analysis](competitor-analysis/SKILL.md) | An original test based on your own evidence |
| Compare several advertisers | [Market patterns](market-patterns/SKILL.md) | Repeated techniques, exceptions and evidence gaps |

[Seven worked assignments](../docs/strategy-workflows.md) · [Competitor exercise](../docs/watch.md) · [Label guide](../docs/taxonomy.md) · [Review your own ads](../docs/first-campaign.md)

## Before sharing work

Use only material cleared for that assistant. Exclude credentials, individual records, private links and restricted quotations. Keep dates and source labels with the evidence. An observation can suggest a test. A reviewer still decides whether claims, rights and results support the next step.
