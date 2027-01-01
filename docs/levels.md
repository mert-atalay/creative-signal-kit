# Which review should I use?

Use **Easy** to compare two PNGs and their copy with your assistant. The prepared example works offline. Choose **Advanced** to automate repeated pair reviews with US Vertex AI. Both use the [same four possible conclusions](opening.md). An unclear opening stays unresolved.

| | Easy | Advanced |
|---|---|---|
| Who reads the ads? | Your assistant, or prepared readings in the demo | Gemini on US Vertex AI |
| What do I get? | The opening, full message and what to test | Also per-ad tags, visual, text and combined similarity, and an optional second opinion |
| What do I set up? | Kit and assistant | Authorized project, gcloud, service identity and total USD limit |
| Who suggests the next test? | Any assistant, with one short form | Hermes, after each saved review. You can turn it off once. |
| Can a worker stay ready? | Yes. It waits for the two readings. | Yes. Recommended for regular jobs. |

An idle queue makes no model calls. [Brand setup](onboarding.md) saves your preference. The preview shows the inputs, review method and spending limit. Cloud work requires a separate upload decision for the job and an enabled worker or explicit resume. Keep private workspaces outside the source folder. Your assistant may use its own provider.

## Easy

From the extracted [project with uv](commands.md#install-the-cli), run the prepared example in a fresh folder.

```sh
uv run --locked python tools/review_walkthrough.py private/walkthrough
```

Open the printed board. The same layout shows a flask that keeps tea warm and one that keeps a map dry. The benefit and the action change together. The sample uses prepared readings.

**Then get a suggestion for the next test.** The walkthrough prints two commands under `next_test`. The first shows the form that any assistant can answer. The second attaches the prepared example answer. Run `harness board` again to see it. Both work offline, without Hermes or a cloud key. [How the form works](agent-advice.md#use-your-own-assistant). Easy never starts a paid Advanced step. If you give the form to another assistant, that assistant may use its own provider.

For your own pictures, use [two PNGs and a copy file](review-desk.md#use-your-own-images). Ask your assistant to use [the two forms](review-desk.md#try-the-review-desk-with-an-assistant). Start with the pictures, then the entire ad. A different caption cannot raise the opening result.

## Advanced

Use an approved private workspace. The [cloud setup](review-desk.md#optional-advanced-setup) uses a named gcloud configuration and a short-lived service identity. It can compare vectors locally or use a temporary US BigQuery query. A Gemini API key for [batch labels](vision.md) is a separate feature.

- Run `harness init` **once** with the intended settings. A new Advanced setup makes Hermes the adviser. Add `--adviser none` for the main review only. The result shows the choice and the most that advice can cost per pair. An Advanced workspace can also run Easy jobs. To try the demo first, keep it in its own folder. Keep an existing local-only workspace intact. For a separately authorized cloud setup start with a new brand workspace. Never discard history to renew a limit.
- Check `harness capabilities`. It detects local settings without contacting Google. `configured` still needs working permissions.
- Preview with `--advanced`. Include `--judge` for a second opinion. It remains separate from the initial reading. Check the destination, scope and maximum charge. Enqueue with the same options and the exact confirmation code only after approval.
- Run one job or [keep a worker ready](always-on.md#keep-the-queue-ready). Reopen a saved job with `harness status RUN_ID`. Check `harness board` for the local page.

For a set of repeated ads use `--advanced --evidence-first`. Add `--compact-reader` to opt into a smaller model for labels and comparisons. The two isolated opening observations still use the main visual reader. [Which model saw what, and why a lead may stay unresolved](evidence-first.md).

## Agentic

Agentic means Advanced with Hermes as the adviser. Your saved preference may still say `agentic`. [Install Hermes and check it](always-on.md#install-hermes) once. After that you choose nothing per job.

1. `harness preview … --advanced` names the advice step, its two requests and their highest cost. That is up to USD 0.16 per pair with the current prices. The main review has its own amount next to it.
2. The main review runs and is saved. It is complete at this point.
3. The same worker then asks Hermes for one suggestion. Hermes sees [the same form](agent-advice.md) as your own assistant and can only pick one of its options.

**The review never waits for Hermes.** If Hermes is missing, broken or slow, you still get the same review, and the board says what happened to the suggestion. You can [repeat only that step](always-on.md#check-the-suggestion).

| You want | What to do |
|---|---|
| Main review only, always | `harness init … --adviser none`, or clear the Hermes box in the setup page |
| Main review only, for one job | Add `--main-only` to preview and enqueue |
| Advice for one job in a setup without it | Add `--hermes` to preview and enqueue |
| Your own question for Hermes | Add `--request "Check what changed. Suggest one change and one thing to keep."` |

**An older setup doesn’t change.** If your workspace, job or approval is from before this choice existed, advice still needs `--hermes` on each job and costs the same as before. No old command gets a new paid step. Hermes can’t send a brief, launch an ad or approve a claim.

## What stays separate

- Bulk labeling in My ads has two readers. Hermes coordinates a pair review after the labels. It is not a third bulk reader.
- Results for another campaign, model confidence and a similarity score cannot establish why an ad worked. Use [verified evidence](evidence-context.md).
- This workflow covers two stills. Video, carousel order, platform rankings and audience fatigue require separate evidence.
- Continuous availability depends on the host. The queue does not log in to an ad account, poll a provider or publish work.
