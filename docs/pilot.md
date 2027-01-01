# Try the kit with a few marketers

This is a plan for three to five people who make ads. It shows where they get stuck. **Nobody has taken part yet, so there is no result.** All ads in it are made up.

## Before you invite someone

Give each person a number, and write down nowhere else who has which. They need a computer, the kit and their own assistant. Ask them not to use ads of their company.

Then they set it up, and the time starts with the first step. It should take less than ten minutes:

1. Install the kit as the [README](../README.md) says.
2. Make the studio. This takes a few seconds and needs no network:

```sh
python tools/pilot.py setup private/pilot
```

3. Run the command under `then`. My ads opens, with a place to drop a new ad. Open `private/pilot/form.html` next to it.

`private/pilot/drafts` has two drafts and their words. The form asks three questions, and each has its own clock.

| Task | What it shows |
|---|---|
| Compare the two drafts. Which one repeats an ad? | If people see a repeat before they pay for it |
| Which running ad is the evidence? | If they can check the answer and don’t just believe it |
| What would you change first? | If they know what to do next |

Don’t help during the questions. “I can’t tell” is a good answer if it’s true.

## After seven days

Ask the same questions again, with the same studio and a new form. It also asks if they used the kit in between without being asked. People remember answers, so the second time mostly shows if they come back and still find their way.

## Count the forms

```sh
python tools/pilot.py count private/forms/*.json
```

It compares the answers with [the key](../examples/pilot/key.json), which was fixed before anyone took part. It gives counts and no percentages.

| `decision` | When |
|---|---|
| `stop` | Something private appeared, or two people took the repeat for a new ad, the first or the second time |
| `too few people` | Fewer than five. Use it only to find what to fix |
| `go on` | At least four of five did all of this: set it up alone in less than ten minutes, got all three answers right the first time, and came back after 6 to 10 days |
| `fix first` | Five or more people, but fewer managed all of it |

Even `go on` is no proof that the kit makes ads better. Don’t quote it in public as one.

## Keep private things out

- The form has no field for a name, a company or free text. It saves a number, a day, times and choices, on that person’s computer only.
- Don’t record the screen. If someone opens real ads by mistake, close them and choose **Yes** at the last question.
- Keep the forms in `private/`, which Git ignores. Delete them when you have counted.
- Forms with `"made_up": true` are for trying out the script. It marks them and never mixes them with real ones.
