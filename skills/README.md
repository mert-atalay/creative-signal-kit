# Creative Signal Kit skills

## Main Quest

Start with the question you have. The three steps use four actions. The two clients share the same `SKILL.md` files in this directory.

| Step | Action | Claude Code | Codex |
|---|---|---|---|
| 1 · Set up | [Start with a demo or a brand](start/SKILL.md) | `/creative-signal-kit:start` | `$creative-signal-kit:start` |
| 2 · Review | [Preflight the creative](preflight/SKILL.md) | `/creative-signal-kit:preflight` | `$creative-signal-kit:preflight` |
| 3 · Compare & learn | [Compare ads within campaigns](compare/SKILL.md) | `/creative-signal-kit:compare` | `$creative-signal-kit:compare` |
| 3 · Compare & learn | [Trace a lesson into your next brief](learn/SKILL.md) | `/creative-signal-kit:learn` | `$creative-signal-kit:learn` |

[Install the plugin or run from a checkout](../docs/agent-quickstart.md) · [Shared instructions](../AGENTS.md)

## Advanced and optional skills

These 18 specialists help with a specific task. You can read each file directly or invoke it by replacing `start` in the commands above with the skill's folder name. For example, use `/creative-signal-kit:hook-lab` or `$creative-signal-kit:hook-lab` to test alternative openings.

| When you have… | Use | Take away |
| --- | --- | --- |
| A new brand or a messy vocabulary | [Brand onboarding](brand-onboarding/SKILL.md) | A guided interview, a private setup file and a testable first decision |
| A dated agent packet and candidate tests | [Evidence selection](evidence-selection/SKILL.md) | A grounded, machine-checkable choice or abstention |
| A goal and scattered notes | [Brief synthesis](brief-synthesis/SKILL.md) | A single audience need, a proposition and its evidence limits |
| A brief but similar-looking ideas | [Concept diversification](concept-diversification/SKILL.md) | Different reasons to pay attention and a way to compare them |
| A concept for an image or a sequence | [Still and carousel](still-carousel/SKILL.md) | A background prompt, a compositing plan and editable copy |
| A concept for motion | [Video storyboard](video-storyboard/SKILL.md) | Timed shots, a production prompt and a sound-off edit plan |
| Finished media and approved processing rights | [Evidence tagging](evidence-tagging/SKILL.md) | Controlled observations with frame, card or copy evidence |
| A script, layout or finished cut | [Copy and claim review](copy-claim-review/SKILL.md) | A record of what the audience could infer and what needs a fix |
| Customer evidence and objections | [Audience insight](audience-insight/SKILL.md) | A sourced customer question and an alternative interpretation |
| A rival library to follow | [Competitor watch](competitor-watch/SKILL.md) | A dated baseline, changes and uncertain coverage |
| A public observation | [Competitor analysis](competitor-analysis/SKILL.md) | An original test based on your own proof |
| Several advertisers | [Market patterns](market-patterns/SKILL.md) | Repeated techniques, exceptions and evidence gaps |
| A specific execution | [Ad breakdown](ad-breakdown/SKILL.md) | A time- or card-based explanation |
| A message needing a stronger opening | [Hook lab](hook-lab/SKILL.md) | Different tactics and the strongest line to test |
| A presenter | [Creator script](creator-script/SKILL.md) | A shootable story with evidence and permission checks |
| A design before launch | [Creative critique](creative-critique/SKILL.md) | Priority fixes, proof and acceptance checks |
| A change in performance | [Performance diagnosis](performance-diagnosis/SKILL.md) | A daily or weekly interpretation with alternatives |
| A promising control | [Controlled iteration](controlled-iteration/SKILL.md) | A challenger and a single declared difference |

[Seven worked strategy assignments](../docs/strategy-workflows.md) · [Competitor exercise](../docs/watch.md) · [Label guide](../docs/taxonomy.md)

For a full project, start with the brief, choose a concept, then follow either or both production paths. Review the draft before spending time on production. Review the actual export again because a crop, edit or sound effect can change the meaning.

## Using a specialist on its own

For a hands-on rehearsal with your own images, use [first campaign](../docs/first-campaign.md). [Gemini Vision](../docs/gemini.md) automatically loads the evidence-tagging skill when preparing an observation. Other strategy and production skills are available as separate workflows.

1. Open [the example brand configuration](../config/brand.example.json). For your own project, work from a copy with your approved rules. Share only the parts cleared for your model.
2. Give the model one skill file, the relevant brand rules and a short assignment. Input preflight happens separately. A successful preflight does not establish claim approval or asset rights.
3. Carry the completed handoff and its evidence references to the next skill. These are working notes. You do not need to import them into the kit or match an application schema.

Try this planning exercise with the fictional Driftloom example.

> Follow brief-synthesis/SKILL.md using the supplied example brand configuration. Plan a concept for a commuter considering a bag. Explore how to explain replaceable zipper pulls. Pick one relevant configured need and one permitted next step. No campaign results, customer quotes or cleared product photos are supplied. Label assumptions, keep the plan internal and list what production will need.

For the next step, give the model the resulting brief and the concept skill. Ask for three ways to make the feature understandable without expanding the claim. Pick a route by name and pass it into a production skill.

## Keep the evidence with the work

- A brand rule controls what you may say. A source can support a fact. An observation tells you what happened in a specific context. A hypothesis gives you something to test. Keep these roles separate.
- Use short, non-sensitive source labels that an authorized reviewer can trace. Keep private source files, individual records, credentials and access links out of prompts and handoffs. Leave unavailable inputs marked missing.
- Verify permission for each use, including sending first-party material to a model, editing it and distributing the result. You can plan from descriptions while rights are unresolved.
- The examples describe creative choices. They imply no platform preference, performance result or permission to publish.
