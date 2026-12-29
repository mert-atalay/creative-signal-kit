# Is this a new idea or a new way to show it?

This command accepts two complete single images. It rejects a multi-part input before creating a full comparison. Use [portfolio evidence](vision.md) for a sequence, or [review the message](message-review.md) across all cards and sound. The first card alone cannot represent the full ad.

Start with two ads for a comparable market. The [folder comparison](many-ads.md#three-to-five-ads-in-one-folder) checks a batch of three to five. The pair tool below reads two selected PNGs from a folder of two to five. It needs no workspace, performance data or key for the assistant workflow.

## Ask your assistant

> Compare these two ads. Read both before looking at results. What would a customer get from each? Which parts of the layout are shared? Does the visual tell a different story? Cite both ads. Give me one thing to test and what to hold constant.

Use one original PNG per row in `copy.csv`. The [format](many-ads.md#three-to-five-ads-in-one-folder) uses file, headline, primary and button. An empty cell means unknown. Type `none` only for a confirmed absence. A permission column can exclude pictures. Only use pictures you have permission to process.

For a working fictional example from the kit folder, run:

```sh
python tools/creative_pair.py examples/pair warm.png dry.png --permission yes
```

The assistant opens both originals, uses the returned `write` fields and chooses `same`, `different` or `unclear` for each question. Save the completed object privately. A text anchor uses the headline or text field and an exact quote. A visual anchor uses part 1 and a short visible detail. Repeat the command with `--assessment private/reading.json` to check the file bindings and display evidence. If a word, selected file or side changes, read again.

| Question | Example |
|---|---|
| Promise | A long hot drink on the trip and a dry bag on arrival are different customer gains. |
| Opening layout | A centered brand, upper headline and lower picture can stay the same. |
| Full execution | A close-up of steam and a bag tipping upside down show different things. |

A shared design can carry a new idea. Reuse the same promise in a new execution when testing how to show it. Keep a deliberate hook test separate from the count of new promises. When a fact is missing, name it. The tool checks that evidence belongs to the pair. A model can still interpret a real detail incorrectly.

## Optional model readings

Add one of the following options to the example command.

| Options | Result |
|---|---|
| `--reader gemini` | A full first reading by Gemini 3.1 Flash-Lite. Keep just the `assessment` object if you want a second opinion. |
| `--reader decision` | Three independent choices with probability distributions from Gemini Decision 2. No prior labels are sent. |
| `--reader judge --assessment private/reading.json` | A separate Decision 2 opinion on a checked first reading. It also receives the first reader's three choices and explanation. |

The initial call is an offline preview. For an intentional remote run, review the inputs, provider terms and costs. Set `GEMINI_API_KEY` in your environment. Repeat that exact command with `--allow-upload --confirm CODE` using the preview code. Each confirmed invocation sends the selected pictures and copy to Google once. The judge can also receive sensitive details if they were written in the explanation. Keep them out. Use only cleared material. Never paste a key into a prompt. See [provider setup](gemini.md) and [privacy](../SECURITY.md).

Read `assessment` and `opinion` separately. `disagreements` flags opposing decisions. `unresolved` lists axes with an abstention. A probability is the model's estimate, not an effectiveness score. No reader changes a saved label, stops a campaign or decides whether an offer belongs in reporting. The tool neither saves files nor chooses a winner.

For an existing workspace use [direct ad review](many-ads.md#compare-the-ads-directly) to compare saved revisions and ordered media. Keep the original template assessment separate from the first-frame comparison. The two-file optional provider command is limited to stills.
