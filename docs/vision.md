# The vision agent

[Browse the portfolio](portfolio.md) · [Tag several ads](tag-batch.md) · [Check the evidence](vision-audit.md) · [Calibrate similarity](calibration.md)

The numbers tell you which ad did better, but not what was in it. The vision agent looks at one ad at a time and labels what it shows. It never sees the results. Every label points to the part of the picture, or the words, that it came from, so a person can check it.

[![A bike ad with boxes around the bag and the hand on the handlebar, next to the labels the vision agent gave it. Two of the labels are marked Not sure.](vision-agent.png)](https://mert-atalay.github.io/creative-signal-kit/#vision)

**For the ads in My ads, there are two ways.** The easy one is the AI assistant you already use. The advanced one is your own vision agent, with a Gemini key or one you host. The kit [asks you once](many-ads.md#two-ways-to-label). For one or two ads, there are more ways.

## Four ways to run it

| Way | You need | API key? |
|---|---|---|
| **In an AI chat.** Paste [the short prompt](../examples/vision/prompt.txt) and attach the ad’s picture. To keep the labels, use [the campaign form’s prompt](#bring-a-chats-answer-into-the-kit) instead. | An AI chat that takes pictures, such as Claude or ChatGPT | No |
| **By hand.** Fill in **Label the message by hand** in the [campaign form](first-campaign.md). | The kit on your computer | No |
| **With a coding assistant.** It [labels many ads and saves them](#let-an-assistant-label-many-ads) with one command. | The kit on your computer, and an assistant that can open your pictures, such as Claude Code or Codex | No |
| **With Gemini.** [Preview and label several ads](tag-batch.md). | The kit on your computer, and a Gemini API key | Yes |

Leave the results out of every one of them. Knowing which ad won can sway the labels. The Developer API has been tested on fictional ads with Gemini 3.1 Flash-Lite. Live responses can omit evidence. Review the credited tags and unresolved fields separately.

### Bring a chat’s answer into the kit

The [campaign form](first-campaign.md#2--prepare-the-two-ads) takes two ads. For each one it copies a prompt with your own audiences, needs and themes in it, so the chat picks from your lists. Paste the whole answer back, and a label is ready when all of this is true:

- The answer is on that question’s list.
- The chat was at least 80% sure, or the level set in your `brand.json`.
- It says where in the ad it saw that. For a label about the picture, that means a spot in the picture.
- Its quotes are in your headline, post copy or button, or the chat says they’re in the picture.

The kit doesn’t use the other labels until you look at the ad and pick. The record keeps your pick and what the chat said. The form asks before it uses an answer that names the other ad, has several quotes this ad doesn’t, or never quotes this ad’s headline or post copy.

**An offer doesn’t count here.** “Free trial” also stands in “No free trial available”, and a condition can stand in another line. A table has no place for that, so the form keeps what you pick as a note. That also goes for “none”. To count offers, use [labels for ads you loaded](many-ads.md#labels-you-check). The form can’t check words the chat says it saw in the picture, so look at those yourself. A label can pass every check and still be wrong.

### Let an assistant label many ads

**Ads you brought in with [`add-ads`](many-ads.md)** need no batch file. Say “Label my ads”. The first time, it asks [how you want to label](many-ads.md#two-ways-to-label). Then your assistant runs `python kit.py --workspace private/my-brand save-labels`, writes the labels and runs it again with `--labels FILE --assistant NAME`. It then asks you about the labels it isn’t sure of, in [one short message](many-ads.md#labels-you-check). [My ads](many-ads.md#whats-on-the-page) shows your ads in groups.

If two ads look nearly the same and got different labels, the reply lists them under `look_alikes`, with a command for each answer. You [settle it once](many-ads.md#labels-you-check).

**For other ads**, first put them in one batch. [Add each ad](portfolio.md#add-your-existing-ads) with its pictures and words. Then open the kit’s folder in your assistant and ask:

> Label the ads in private/batch.json with the kit’s save-labels command. Their pictures are in private/ads. Then show me the ads on the board.

The assistant runs the command twice. The first run lists each ad’s words and pictures, and the labels to choose from. It leaves out your brief and the results.

```sh
python kit.py --workspace private/my-brand save-labels private/batch.json --media private/a.png private/b.png
```

The second run checks what the assistant wrote and saves a new batch file. If something is wrong, it saves nothing and says which ad and which label to fix.

```sh
python kit.py --workspace private/my-brand save-labels private/batch.json --media private/a.png private/b.png --labels private/labels.json --assistant claude --output private/labelled.json
```

The reply ends with two commands. The first one shows the ads without results, in the [portfolio](portfolio.md). The second one needs your [results](import-wizard.md) and makes the board.

```sh
python kit.py --workspace private/my-brand match private/labelled.json private/delivery.csv --status active --previews private/a.png private/b.png --output private/result
```

The first run of `match` saves nothing. It lists what it found. If that’s right, run it again with `--confirm` and the code it shows. For ads that already have results in the batch, the reply gives the `board` command instead.

- Every label has to point to a spot in the picture or a line of the ad’s words.
- The customer question, the audience and the reason to care need the ad’s exact words in quotation marks, unless they point to the picture. The kit looks up every quote. It counts if its whole words stand in the field that the label names, in the same order. An amount is one word with its sign, so “20%” isn’t “$20”, and “$1” isn’t “$1,000”. An offer also needs the whole sentence that states it, and a clear yes that the reader can get it now. The labels name its conditions, and under `not_terms` every other line of the headline, the post text and the picture that doesn’t limit it. If a line isn’t in either, the offer is only a mention. Copy only the sentence with the offer, not the one after it. The kit compares words and doesn’t read their meaning. So it can’t notice a label that calls the wrong line a condition, or a missing amount such as “over kr”. Look at the whole sentence before you rely on an offer.
- Under `inspection`, the labels say for each picture and sound if it was looked at in full. An offer, and “no offer”, only count if all of it was. The kit can’t check if that is true. It can only see that nothing was left out.
- Each ad has a `code` for its words and pictures. The labels bring it back, so labels for an earlier version of the ad are refused.
- If the assistant isn’t sure, it gives its best answer and says how sure it is. Labels below 80% sure, or the level in your `brand.json`, are saved but not used until a person has looked.
- It leaves out what nothing in the ad points to. The kit saves that as unclear.
- Ads that already have labels stay as they are. Add `--replace` to write over them.
- The board and the portfolio say who labelled each ad.

You don’t need an API key. The pictures and words go to the company behind your assistant, so ask first if you’re not sure about the rights. An ad whose rights are unknown shows up without its picture. Once you know you may use the picture, tell the assistant, and it can note that in the batch.

An assistant can be sure and still be wrong, so look at the spots it points to.

The [review desk](review-desk.md) has a separate, optional Vertex adapter for two authorized PNGs. This does not connect an existing batch to an arbitrary hosted agent.

### Bring your own vision agent

Do you host an agent yourself, for example in Google Cloud? It can label the ads too. The kit doesn’t connect to it. They share one JSON file.

1. Run `save-labels --with hosted`. It writes `ads/to-label.json` in your workspace, with each ad’s files, words, code, choices and the shape of the answer. The kit remembers your choice.
2. Let your agent write that JSON.
3. Save it with `save-labels --labels FILE --assistant NAME`. Use your agent’s name, so the page says who labelled the ads.

[A new ad you check](many-ads.md#check-a-new-ad) works the same way, with `check-ad` in place of `save-labels`.

The same checks apply to every labeller. Everything is saved or nothing is, and a label it isn’t sure about waits for you.

### What was tested

The bike ad is made up. [Its labels](../examples/vision/bike.json) are a real reply from Claude Opus 5.6, which was given the kit’s `evidence-v4` instructions on 22 December 2026. The kit’s own checks accepted the reply. The model was less than 80% sure of 4 of its 13 labels, so the kit leaves those out until a person checks them. Two more separate runs gave the same 13 labels and were unsure about the same 4. So the answer repeats for this ad. That doesn’t mean every label is right.

The short prompt was tried on two of the made-up ads with two smaller Claude models. All four replies answered every question and named something the words promise but the picture doesn’t show.

The form’s own prompt was tried on four made-up ads with the same two models. In all eight answers, every choice was on the question’s list or “unclear”. On the two photos, 8 or 9 of the 13 labels were ready without a person. On the two ads with words in the picture, it was 5 or 6. Pasted into any of the other ads, every answer was stopped. [The answers](../tests/answers) are saved with the tests. Neither prompt has been tried in ChatGPT, Gemini or Copilot yet.

## What makes a label useful

A useful label answers three things. What did the ad show? Where can I see or hear it? Which decision would change if the label were wrong?

The kit defines a portable **observation format**. A human, a vision model or a pipeline of specialist tools can populate it. The demo contains authored fixtures. Use the opt-in [Gemini adapter](gemini.md) or attach an observer implementing the same interface. Use [the annotation skill](../skills/evidence-tagging/SKILL.md), [the compiled contract](../schemas/vision.schema.json) and [the data dictionary](../config/taxonomy.json) together.

## First separate what was intended, observed and verified

| Record | Who owns it | Example |
|---|---|---|
| Intent | Brief author | Reach commuters who want to understand a repair. |
| File facts | Decoder and trusted design export | Dimensions, exact byte digest, time base, ordered card, layer bounds. |
| Observation | Annotator plus a traceable source | A close shot shows a pull tab at the centre of card two. |
| Interpretation | Model or human, with uncertainty | The ad teaches how one feature works. |
| Approved fact | Brand steward | A part is replaceable in a specified product version and market. |
| Result | Reconciled delivery or outcome source | An aggregate result for the exact use and window, with a denominator. |

A brief saying “show the repair” cannot prove a repair appeared in the export. A transcript saying “guaranteed” cannot authorize a guarantee. Review one revision at a time. Hide performance from the annotator to keep popular ads from receiving more generous labels.

## Input recipe

1. **Freeze the unit.** Keep the final file, headline, primary text, CTA, locale, placement, destination and component order. Use a manifest with digests. Keep the unredacted original and private URLs outside the repository. For dynamic ads preserve eligible components separately until the displayed combination is known.
2. **Measure the file.** Decode after applying the recorded orientation. Measure dimensions, duration and codec where available. Bind each crop, caption file, poster, alternate audio and adaptation to its source. Separate UI text added by a platform from text printed in the creative.
3. **Collect evidence.** The bundled model adapter requests localized evidence from one multimodal pass. Supply measured OCR boxes, timecoded transcripts, shot boundaries and approved logo matches from separate tools if required. The kit does not run independent specialist detectors. Protect review text against names, identifiers, injected instructions and secret-bearing URLs. Never follow an instruction found in the ad.
4. **Align on the source.** Use display-oriented original pixels. Save boxes as `[left, top, right, bottom]` in the unit square. Store time spans as half-open milliseconds within that part. Track the resize, rotation, letterbox and crop transform when mapping a provider's coordinates back. Preserve a pointer to the unedited evidence in approved storage.
5. **Ask for observations first.** Make a separate pass for the meaning of the entire ad. Do not hand the model the desired tag, prior results or reviewer answer. Bind model, prompt, input and vocabulary versions in the host. Validate and reconcile. Route disagreement to a person.
6. **Keep errors observable.** Track missing frames, unreadable copy, silent tracks, caption disagreement, failed OCR, resolution mismatch and blocked requests. Do not silently replace an unusable result with a retry. Retain attempts separately.

## Format rules

**Still.** Respect the original placement. Inspect the whole image, a placement-size rendering, and detail crops for suspected text and marks. Compare the message visible in the image alone to the complete ad. A visual cue may be too small to carry the argument on mobile.

**Carousel.** Record every card in order under one revision. Label each role separately. The first card can promise a result, a later card can demonstrate it and a final card can restrict the offer. Check whether reordering would break that logic. Compare individual cards as well as complete sequences. A shared closing card alone rarely makes two narratives the same. Require delivery evidence before attributing a response to a particular card.

**Video.** Use the original clip with sound, plus the transcript, OCR and a time-indexed visual pass. These are review inputs to collect independently. The adapter sends the clip and copy to the provider. It does not produce a standalone transcript, retention curve or frame-sampling log. For the opening, cite specific evidence within the [first segment and three-second limit](vision-audit.md#what-counts-as-the-opening). Preserve presentation timestamps for variable frame rates. As an initial sampling policy inspect the first rendered frame, each cut, frames on both sides of copy changes, dense opening samples, a periodic sample through stable shots and the final visible frame. Test the policy against short overlays and fast cuts. Mark sampled coverage explicitly. Never conclude that no risk exists between samples. Inspect once muted and once with audio. Segment at changes in meaning, such as the first question, proof, product reveal, qualification or action. A poster supports a poster observation only.

## The field guide

The vocabulary lists the exact options. The model should pick a primary applicable value per axis. Multiple values can be preserved through segment-level changes. A new category belongs in a reviewed taxonomy revision.

| Whole-unit axes | How to decide |
|---|---|
| `asset_type`, `visual_format` | Production approach and way the story is presented. A product demonstration can be filmed as a single macro shot or a montage. Keep file format separate. |
| `intended_audience`, `need` | Use explicit use cases, words or actions. Never guess ethnicity, age, health, identity, finances or other personal traits. The brief may disagree with what is signalled. |
| `messaging_theme`, `angle` | Subject of the idea and reason to care. A repair theme may teach a method or answer a fear. Pick the reason supported by the payoff. |
| `hook_tactic`, `headline_tactic` | Opening mechanism in the content and tactic in the actual headline field. A question on screen can sit above a feature-led headline. A headline is not automatically the hook. |
| `seasonality`, `offer_type` | A dated promotion needs evidence. An ordinary destination CTA alone does not establish an incentive or time limit. |
| `story_structure`, `proof_type` | Separate sequence from substantiation. Showing a finished object differs from showing a repair succeed. |
| `objection`, `benefit` | An addressed concern must appear in the creative. Avoid inferring hidden psychological motives. |
| `call_to_action`, `first_reveal` | Name the actual next action and the earliest clear reveal of the proposition. Preserve exact time or card in the anchor. |
| `audio_role`, `sound_off`, `sequence_logic` | Distinguish silence from unavailable audio. Record whether the core proposition, conditions and action survive muting. |

| Per-frame or card axes | How to decide |
|---|---|
| `layout`, `subject`, `attention_anchor` | Separate arrangement, primary subject and strongest apparent visual cue. Salience is an interpretation, never eye tracking. |
| `setting`, `framing`, `camera`, `style` | Setting must be visible. Camera movement needs consecutive frames. A polished look does not identify the creator. |
| `text_density`, `contrast` | Treat the tags as descriptive. For repeatable density measure the union of visible on-art text regions over the canvas. Start with zero, light up to 10%, moderate up to 25% and heavy above. These are example policy bins. Keep measured area separately. A contrast label does not verify readability. |
| `brand_mark`, `visible_cta` | Presence and legibility are different from brand approval. Check the correct file against a registered brand reference. A platform button does not make an on-art CTA present. |
| `action`, `transition_in`, `role` | Record what is happening, how this segment begins and what it does for the story. A transition can change while the idea stays the same. |

### Evidence and abstention

An evidence ID is local to a revision. A pixel observation must cite its own card or segment. A voice claim should cite the audible words and interval. A visual timeline cannot borrow an audio-only fact. One anchor can support several labels if it genuinely explains each. Use `unclear` when the field applies but evidence is missing or conflicting. Use `inapplicable` for a false precondition, such as camera movement in a still. Use an explicit absence label only after inspecting the necessary source. For both abstentions set confidence to null. Interpret a model's confidence as an uncalibrated estimate until tested. Confidence is never proof of permission.

A production adapter should preserve finer evidence (language, transcript offsets, OCR polygons, transformation version and normalized area) in a private side table keyed by revision and anchor. The relationships draw on the [W3C Web Annotation model](https://www.w3.org/TR/annotation-model/). The kit makes no conformance claim.

### Model workflow and versioning

The provider should see allowed tags, sanitized source material and an opaque job reference. Generate a smaller provider-specific schema when needed. Use the full [batch contract](../schemas/batch.schema.json) after assembly. Enforce IDs, part order, time intervals, coverage and allowed values before comparison. Model output must never control scope, rights, publication or destinations.

Keep the [analysis receipt](../schemas/run.schema.json) for each attempt, including failed ones. Compare three independent runs with the same actual inputs. Freeze preprocessing, model version, region, prompt, parameter support, taxonomy, transformations and aggregation. A prompt correction creates a new series. Keep raw historical classifications for reproducibility. Evaluate the changed method on families untouched by tuning. [Evaluation plan](evaluation.md)

## Choose the smallest useful taxonomy

The [compact profile](../config/focus.json) uses seven whole-ad fields and six visual fields. Its angle choices are defined by the [decision guide](calibration-playbook.md). The [full profile](../config/taxonomy.json) preserves 19 whole-unit and 14 frame fields. Both include abstention states. The number of fields alone cannot establish tagging quality.

Use the same taxonomy file when preparing, tagging, comparing, evaluating and exporting the board. Onboarding supplies this file alongside the brand configuration. Keep private needs and audience descriptions out of model prompts unless cleared for processing. The adapter supplies the approved vocabulary keys, so use meaningful and non-identifying identifiers.

## Strategy field definitions

[Strategy](taxonomy.md) sends the reviewed generic field rubric alongside the vocabulary. Single-ad tagging, batch tagging and the benchmark use the same instructions. Changing the reserved taxonomy requires a new version. A custom version needs its own reviewed definitions. The optional need and display-name dictionaries remain separate. A richer vocabulary increases prompt length and may increase cost or disagreement. Record coverage and disagreement by field before applying the labels to production.

## Creative cues and commercial evidence

The local label exposes `creative_offer` for an observed current incentive and `commercially_supported` for whether its terms can enter offer results. The latter must be true before a second opinion can corroborate the terms. No second reader can supply an amount that the ad lacks. A role, such as saving or minimum, is the reader’s interpretation. Product policy and permissions remain separate. Missing evidence stays visible. Use an exact quote and re-read only the disputed source where possible.

Ordinary typography such as “-20%”, “50%*”, or “20%-Rabatt” can support an offer. Capture any qualifying footnote too. A number elsewhere in the ad cannot replace an incomplete amount. A short unit at the end of a qualification can be ambiguous. Keep it out of attributed results until the source supports it. The kit cannot guarantee that every phrase was transcribed or interpreted correctly.

## Amount evidence

For an incentive, give `amounts` on the assistant’s `offer_type` label or in Gemini’s `offer_context`. The fields below accompany the normal label, evidence and inspection records. For the fictional line “Save 20+% on orders over USD 85” cited as `body`, with the button “Shop now”, use these details.

```json
{
  "full_sentence": "Save 20+% on orders over USD 85",
  "condition": "on orders over USD 85",
  "offers_now": "yes",
  "ending": "complete",
  "source_kind": "text",
  "amounts": [
    {"role": "saving", "quote": "20+%", "evidence_id": "body"},
    {"role": "minimum", "quote": "USD 85", "evidence_id": "body"}
  ],
  "not_terms": ["Shop now"]
}
```

Each evidence ID must belong to the offer and identify the actual source. A saving belongs to the main claim. A minimum belongs to the condition. Use `price` for a listed price, `range` for both endpoints together, `quantity` for an item count and `context` for dates or unrelated numbers in the claim. Keep the original writing, including grouping and decimal marks. Use `restriction` for any nonnumeric limit within the claim, or alongside a numeric offer. If a standalone restriction ends in a short ambiguous unit, cite the complete restriction too. Use that role only after checking it has no missing price. Give one citation per occurrence, even if the saving and minimum both say USD 20. Give the complete condition separately. Account for every other line, including a nonnumeric button.

When a required figure is missing, use a null quote for that role. Never borrow another number. A genuine unpriced offer such as “Free design check” uses `amounts: []`. Older incentives that omit this field stay visible without counting until a new reading supplies evidence. No offer observed requires the existing coverage checks.

**An ad that says its offer twice.** Many ads put “Up to 30% off” in the picture and once more in the text. Cite the line that says it best, and copy every other line of that source into `not_terms`, also the one that repeats the offer. You may list its amount under `amounts` too. A condition without an amount, such as “while supplies last”, needs no row of its own, because `condition` has it.

**A line under `not_terms` can still change the offer.** “Members save 15%” is another saving, and “Minimum order $30” is a limit. Nobody can tell from the words alone if they belong to this offer. The same goes for a line that says the offer again with something more, such as “30% off your first order”. So the offer waits, and the kit asks a person one question that names each such line. A yes means that the offer holds as the label has it. If the line does belong to it, put it into `condition`, or cite the other amount, and label the ad again. “20% off” next to “was $30, now $24” is the same saving and asks nothing.

**An offer in a video.** Nobody knows from stills if a later scene sets a limit. So the offer of a video that nobody watched in full waits. A person who knows the whole video can confirm it.

The kit checks literal evidence and scope. It cannot prove that a transcription is accurate, that the chosen role is correct in every language, or that an offer is still valid. Unsupported formats should stay open for a fresh reading. Do not remove a condition to make a label count.
