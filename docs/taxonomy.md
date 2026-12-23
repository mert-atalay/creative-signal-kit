# A field guide for deciding what changed

Two ads show the same bag. One leads with a close-up of a replaceable part. The other asks whether the whole bag needs replacing and then shows the part being changed. They share a subject. The second ad supplies a different argument and stronger visual evidence for that particular claim.

Open [the label explorer](../examples/labels.html) locally. Search **price comparison**, switch to **Visual** for card-level details, or choose **Brand** to see which fields come from your workspace. The explorer uses the generic guide only. After [installation](commands.md#install-the-cli), generate another copy with `python kit.py labels --output private/labels.html`.

## Choose the smallest useful set

| Setup | Whole ad | Each card or interval | Best use |
|---|---:|---:|---|
| [Compact](../config/focus.json) | 7 | 6 | Basic message and production checks |
| [Full](../config/taxonomy.json) | 19 | 14 | Story, claims, audio and visual detail |
| [Strategy](../config/strategy.json) | 26 | 15 | Compare the reason to care, the way it is shown and the change worth testing |

Strategy is optional. Its [codebook](../config/strategy-guide.json) and the [choices added later](../config/strategy-additions.json) define 446 fixed field choices plus three fields your brand supplies. Each field gets **one** answer, including an abstention when necessary. A larger vocabulary adds work and can increase model cost or disagreement. Start with the question a label should answer.

Compact and Full are separate profiles. Compact includes `reassurance` and `value`. Full distinguishes `objection`, `risk_reduction`, `cost`, `comparison` and `proof`. The built-in Strategy profile retains both sets. The tagging prompt uses the angle definitions for the selected profile. Avoid treating similarly worded labels as equivalent across projects.

- **New workspace.** Choose **Strategy** under **Tags to collect** in the [offline setup](../examples/start.html), set `tag_mode` to `strategy` in your answers file or choose `strategy` in the terminal interview. Keep the source files private.
- **Explicit settings.** Run `python kit.py --brand private/brand.json --taxonomy config/strategy.json schemas private/strategy-schemas` to compile the contracts for your brand. Keep the same settings for preparation, tagging, comparison and [history](ledger.md).
- **Existing portfolio.** Preserve prior records. Start a separate workspace or evaluation for the new vocabulary. Re-observe the source files. Changing a version string cannot establish unseen fields. Use a fresh history file for a new settings snapshot.

- **Two versions.** `strategy-v2` has every choice of `strategy-v1` and ten more, such as `meme`, `vlog`, `quiz` and `giveaway`. New workspaces with `tag_mode` set to `strategy` get `strategy-v2`, and so do workspaces that `load-ads` makes. An older workspace keeps `strategy-v1`, and its labels stay valid. The file `config/strategy.json` is still `strategy-v1`.
- **Custom vocabulary.** Give changed fields or meanings a new version. The kit only attaches its built-in guide to matching definitions. A custom version uses the supplied IDs, with no automatic transmission of your own field guide. The extended comparison fields are specific to `strategy-v1` and `strategy-v2`. A renamed profile can have the same IDs and still use only the standard comparison fields. Verify the preview and run a calibration before relying on those comparisons.

## Read one ad at a time

| Decision | Evidence in the ad | Sample classification |
|---|---|---|
| What prompted the need? | A zipper pull has broken. | `use_case = repair` and a brand-specific `need` |
| What does the viewer already need to understand? | The opening asks about a familiar problem. | `awareness_cue = problem` |
| What earns the first look? | An audible question starts the clip. | `hook_tactic = question`, `opening_channel = speech` |
| What is the argument? | A repair option challenges the assumption that the whole item must go. | `mechanism = changed_assumption` |
| Who makes it? | A speaker explicitly introduces themselves as the repair technician. | `speaker_role = specialist` |
| How is it expressed? | The technician gives instructions. | `voice_style = instructional` |
| What supports the claim? | The viewer sees the exchange take place. | `proof_type = demonstration` |
| What does this shot show? | Two hands replace a small part. An arrow points at it. | `subject = hands`, `framing = macro`, `visual_device = annotation` |
| What must someone do next? | The button opens information about parts. | `call_to_action = learn`, `cta_commitment = inspect` |

This is a fictional teaching case. An awareness cue describes the message, never a real viewer or an ad platform’s targeting. A speaker's stated role does not prove their credentials. A demonstration of one repair cannot establish a repair time or a universal guarantee.

## Resolve the difficult calls

- **Opening versus headline.** Inspect the first complete beat and the platform headline independently. A picture can open with a demonstration while the attached headline asks a question.
- **Specificity.** “How do I replace the pull?” promises a procedure. Choose `how_to`. “Does this pull come off?” asks for an answer. Choose `question`. “Three parts to check” is a list. A measured finding must actually report evidence.
- **Form versus argument.** A comparison table is a visual device. A claim about a cheaper alternative is an angle. A calculation showing where costs differ can be a worked example. A new layout alone cannot prove a new customer need.
- **Speech versus appearance.** A person in a workshop may be a subject. A visible workshop alone cannot establish a speaker’s profession. Use their attributed words or role label. Never infer a person’s background from appearance or accent.
- **Known absence versus uncertainty.** Use `none` or `absent` only where available with evidence of absence. Use `unclear` for a missing or ambiguous cue, and `inapplicable` when the field cannot apply, such as camera movement on a photograph. Both abstentions carry null confidence.
- **Brand labels.** The three dynamic fields use `$needs`, `$themes` and `$audiences`. Preserve local-language names and stable IDs centrally. The built-in guide contains no private names. Check optional [glossary sharing](tag-batch.md) before including any dictionary in a model request.

## Calibrate before adopting

Compare trained reviewers on the same stills, sequences and clips. Break results down by field, language and format. Count missed cues, false positives, abstentions and evidence pointing to the wrong part. Recheck the same inputs across repeated trials. If two values are hard to separate, simplify the field or improve examples before using it to make a decision. Use [model evaluation](benchmark.md) for label reliability and [pair calibration](calibration.md) for match thresholds.

This is an independent vocabulary. The design review included [Motion’s strategy skills at the reviewed commit](https://github.com/motion-team/creative-strategy-skills/tree/8e467a3547dcd2118e4d08fa58099553677d52ff), particularly the distinction between hooks, mechanics and production. The field definitions and examples here were written for this kit. They describe observable creative choices. [Meta’s guidance on creative diversification](https://www.facebook.com/business/news/demystifying-creative-diversification) does not provide a public Andromeda label dictionary, classification guarantee or numerical similarity cutoff.
