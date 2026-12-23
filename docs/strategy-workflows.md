# From one decision to a production brief

A marketer wants to know whether a repair message brought in better inquiries. The designer wants to know which asset to keep. The presenter wants to know what they can honestly demonstrate. Each person needs a different answer from the same evidence.

These are original, portable Markdown instructions. They can run separately in your assistant. The local `packet` command assembles instructions and supplied inputs. It never calls a model. The examples use fictional Driftloom records. Their expected readings are checks for a reviewer, not measured model results.

## Choose the job

| Decision | Skill | Try it with | What to check |
|---|---|---|---|
| What are buyers deciding? | [Audience insight](../skills/audience-insight/SKILL.md) | [Five planning notes](../examples/strategy/audience-insight.txt) | Remove the forwarded duplicate. Separate the owner seeking support from shoppers comparing products. |
| What is a particular ad saying? | [Ad breakdown](../skills/ad-breakdown/SKILL.md) | [A still and a related carousel](../examples/strategy/ad-breakdown.txt) | The same photo can introduce a feature or answer a question. A photo alone cannot demonstrate repair speed. |
| What should the opening show? | [Hook lab](../skills/hook-lab/SKILL.md) | [Three creative routes](../examples/strategy/hook-lab.txt) | Pick openings with different jobs. Verify the promised reveal in each one. |
| What can the presenter say? | [Creator script](../skills/creator-script/SKILL.md) | [Short demonstration](../examples/strategy/creator-script.txt) | A presenter can point out a part. Never invent personal use or a buyer testimonial. |
| What needs fixing before sign-off? | [Creative critique](../skills/creative-critique/SKILL.md) | [Wrong-market video](../examples/strategy/creative-critique.txt) | Keep the hold, correct the destination and review playback. A text packet cannot verify the clip. |
| Where did the difference appear? | [Performance diagnosis](../skills/performance-diagnosis/SKILL.md) | [Matched stills](../examples/strategy/performance-diagnosis.txt) | Compare both inquiry cost and qualification. No weekly trend can be inferred from one window. |
| What is worth changing? | [Controlled iteration](../skills/controlled-iteration/SKILL.md) | [Headline challenger](../examples/strategy/controlled-iteration.txt) | Preserve the post, image, action and placement. Check reflow. Specify what an inconclusive test means. |

## Run the example offline

From the [installed project](commands.md#install-the-cli), choose a fresh private output file.

```sh
python kit.py packet performance-diagnosis examples/strategy/performance-diagnosis.txt --output private/readout.md
python kit.py packet controlled-iteration examples/strategy/controlled-iteration.txt --output private/next-test.md
```

Inspect each packet before deciding what to share. Replace the skill name and corresponding assignment filename with any row from the table. The file contents are included in the packet. The CLI does not open links, inspect footage, look up a campaign, retrieve a transcript or approve a claim through these commands.

For your own material, put `--workspace private/my-brand` before `packet` and supply an approved assignment. Include only the revision, evidence and restrictions that person or model can see. For historical comparisons, use a matching [scoped history packet](context.md). Leave unsupported details unknown.

## Worked decision

The two stills ran in Northport from 13 to 26 April 2026. The [fictional daily records](../examples/board/delivery.csv) have a 2 May 2026 cutoff, UTC, one consideration objective and the same attribution rule. The [inventory](../examples/board/batch.json) supplies the actual version and format.

| Version | Spend | Inquiries | Qualified | Cost per inquiry | Cost per qualified inquiry |
|---|---:|---:|---:|---:|---:|
| `field` | USD 678.87 | 119 | 57 | USD 5.70 | USD 11.91 |
| `detail` | USD 520.32 | 91 | 61 | USD 5.72 | USD 8.53 |

**Decision.** Check the qualification process before commissioning a refresh. Acquisition costs per inquiry were close. The share of inquiries that qualified differed. A reporting delay or different follow-up could change that reading. Both the message and picture differed, so the data cannot isolate the effect of the close-up. The cost gap is [too close to call](case.md#could-it-be-luck). Two identical ads would show it about 8 times in 100. The gap in the share that qualified is much harder to explain by luck.

**Next brief.** If the qualification check holds, preserve the `detail` layout, picture, post text and action. Compare “Change the pull.” with “Swap the pull. Keep the bag.” Confirm that nobody reads the second line as a warranty. Define the minimum worthwhile effect and the end of the outcome window with the measurement owner. Without a comparable test the result remains exploratory.

**Production.** Give the brief to whoever makes your ads, then inspect both final files. Making the picture in the kit is [in development](create-ad.md). The [preflight example](../examples/review.json) is a separate fictional review dated 3 April 2026. Its `local-video` destination issue illustrates an independent release block. Do not attach that video's status or results to the stills.

## Keep planning and observation independent

Use the [extended vocabulary](../config/strategy.json) and its [definitions](../config/strategy-guide.json) when appropriate. A writer can propose a question spoken by a narrator. A designer can instead lead with a close-up and defer the line. Both can answer the same customer question. Check the first meaningful cue on the rendered ad before classifying its opening.

| Check | Planned example | What would change the reading |
|---|---|---|
| Opening channel | Spoken question | An earlier on-screen action already supplies the hook |
| Speaker role | Narrator | The ad identifies the speaker as a member of staff |
| Voice style | Conversational | The final delivery consists of numbered instructions |
| Proof | A visible feature detail | The demonstration only shows the full bag and never reveals the part |

Treat these entries as instructions for production. The independent reviewer receives the actual media and allowed field definitions. Never send the intended answer as part of the observation. Compare both records afterward. When the taxonomies differ, use only fields whose definitions still match.

## Daily and weekly use

For a daily note, provide complete dates and the comparison day. Ask for the largest decision-relevant change, one alternative explanation and the source needed next. For a weekly note, include two matched weeks, the list of new and continuing uses, the business measure and its attribution window. Ask whether the conclusion holds within markets and after excluding new launches. If only a cumulative report is available, a trend is unknown.

The workflows operate on the material you supply. They do not schedule reports, connect to an external workspace or send messages. Never treat a generated script, analysis or test plan as authority to spend or publish.
