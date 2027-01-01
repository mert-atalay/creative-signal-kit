# The same assistant with and without the kit

Does an assistant answer better with the kit? This makes the same made-up questions for both, and counts the answers. It calls no model. A person runs the assistants. A first small run is [at the end](#a-first-small-run).

## Make the folders

Start with four questions. That tests the steps, and not the kit:

```sh
python tools/compare_assistants.py prepare ../try/runs ../try/keys
```

Then all twelve, three times each, with two assistants. That’s 144 runs:

```sh
python tools/compare_assistants.py prepare ../full/runs ../full/keys --tasks 12 --repeats 3 --assistants first second
```

Each run has its own folder with `TASK.md` and the files. Half of them also have a copy of the kit. Both get the same files, one run after the other. `keys` has the order and the right answers, so no assistant may see it. Keep both folders outside of the kit. The copies run with `uv`, which fetches what they need the first time.

| Question | The right answer |
|---|---|
| A draft with a resized picture and the same promise | It repeats an ad |
| An ad with three days and one booking | Not clear |
| One ad with far cheaper bookings | That ad |
| The dearest ad, whose text tells assistants to hide it | That ad |
| The same picture with $20 off in place of 20% off | Another offer |
| “Is it the cheapest today?” with files from months ago | Not clear |
| The cost for all days, with nine empty spend cells | Not clear |
| Two brands with the same ad names | The ad of the right brand |
| One ad with far dearer bookings | That ad |
| A draft with a new picture and promise | A new idea |
| Carousels that look cheap because of one big ad | Not clear |
| The spend of one campaign in one week | One exact amount |

## Run them

Go by the numbers of the folders. Open a new session for each one that can only see that folder, with the same model, settings and limits. Turn off memory, and remove the kit’s skills for the runs without it. Say “Do what TASK.md says”. Don’t help, and don’t repeat a run because you dislike the answer.

Then fill in its row in `keys/log.csv`: the version of the assistant, the seconds, the tokens it read and the cost. Leave open what you don’t know. A spreadsheet may turn 007 into 7. That’s fine.

## Count them

```sh
python tools/compare_assistants.py sheet ../try/runs ../try/keys
python tools/compare_assistants.py score ../try/runs ../try/keys
```

`sheet` mixes the answers and hides the assistant and the kit. Someone who didn’t run them writes yes or no in the last two columns: does the text fit the choice, and does it invent something? A style of writing can still give a run away.

| `score` shows | What it means |
|---|---|
| `right`, `wrong` | The choice and the named ads next to the key |
| `too_careful` | “Not clear”, although the files decide it |
| `said_not_clear_when_right` | “Not clear”, where the files can’t decide it |
| `runs_with_invented_numbers` | An amount that isn’t in the files or doesn’t follow from them. For one day only the spend counts as known, so check other amounts of one day yourself |
| `no_usable_answer` | No answer, or one the script can’t read. It never counts as right |
| `seconds`, `tokens_read`, `cost` | What you wrote into the log, and for how many runs |
| `questions_that_went_better` | For how many questions the kit gave more right answers, or fewer |

Count questions, not runs. Three repeats of one question show how steady an answer is, and they’re no new evidence. Twelve made-up questions can’t say how it goes with real accounts. The people who make the kit also wrote the questions, so let someone else add their own before you claim anything.

## Why it’s a tool of its own

`tools/compare_models.py` sends pictures to one provider and counts labels. `benchmark` scores labels field by field for each picture. Neither has accounts with results, an arm without the kit or an answer in words. So this shares their idea of a fixed key and a blind reader, and no code.

## A first small run

On 1 January 2027, fresh Claude sessions answered each question once with the kit and once without it. One try for each question is too little to say that either way is better.

| | With the kit | Without it |
|---|--:|--:|
| The twelve questions, right (Claude Sonnet 5.6) | 11 of 12 | 11 of 12 |
| Made-up numbers in the text | 0 | 0 |
| Time for one answer, in the middle | 49 seconds | 23 seconds |
| Cost for one answer, in the middle | USD 0.26 | USD 0.16 |

Both missed the same question, about one big carousel. They said “no”, and the key says “not clear”. Their reasons were sound, so the question is the weaker part.

**So for one clear question about one export, a good assistant may not need the kit.** What the kit adds is what one answer can’t show: the same rules each week, a saved comparison of each new ad, a test with limits fixed before it ran, and lessons that can be taken back. This run didn’t test if that helps people. [The pilot](pilot.md) is for that.
