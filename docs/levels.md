# Which review should I use?

Start with **Easy**. Move to Advanced for repeated work in a Google Cloud project. Add Hermes when you want a proposed next experiment. All three compare two PNGs and use the [same four possible conclusions](opening.md). An unclear opening stays unresolved.

| | Easy | Advanced | Agentic |
|---|---|---|---|
| Who reads the two ads? | Your chosen assistant | Gemini on US Vertex AI | The same Gemini route |
| What do I get? | The opening, full message and what to test | Also per-ad tags, visual, text and combined similarity, optional Decision 2 | Also a proposal from Hermes, which can inspect changed fields |
| What do I set up? | Kit and assistant. The prepared demo needs no assistant. | Authorized project, gcloud, service identity, total USD limit | Advanced plus a separate Hermes SDK |
| Can I keep a queue ready? | Yes, waits for the two readings | Recommended for regular jobs | Recommended for regular jobs |
| Does idle time use model calls? | No | No | No |

[Brand setup](onboarding.md) saves a preference. The actual preview has a `level`, the inputs and any cost limit. Choosing Agentic does not install Hermes. Cloud work requires a separate upload decision for a specific job and an enabled worker or explicit resume. Keep private workspaces outside the source folder. An assistant you choose may use its own provider.

## Easy

From the extracted [project with uv](commands.md#install-the-cli), run the prepared example in a fresh folder.

```sh
uv run --locked python tools/review_walkthrough.py private/walkthrough
```

Open the printed board. The same layout shows a flask that keeps tea warm and one that keeps a map dry. The benefit and the action change together. The sample uses prepared readings.

For your own pictures, use [two PNGs and a copy file](review-desk.md#use-your-own-images). Ask your assistant to use [the two forms](review-desk.md#try-the-review-desk-with-an-assistant). Start with the pictures, then the entire ad. A different caption cannot raise the opening result.

## Advanced

Use an approved private workspace. The [cloud setup](review-desk.md#optional-advanced-setup) uses a named gcloud configuration and a short-lived service identity. It can compare vectors locally or use a temporary US BigQuery query. A Gemini API key for [batch labels](vision.md) is a separate feature.

- Run `harness init` **once** with the intended settings. An Advanced workspace can also run Easy jobs. To try the demo first, keep it in its own folder. Keep an existing local-only workspace intact. For a separately authorized cloud setup start with a new brand workspace. Never discard history to renew a limit.
- Check `harness capabilities`. It detects local settings without contacting Google. `configured` still needs working permissions.
- Preview with `--advanced`. Include `--judge` for a second opinion. It remains separate from the initial reading. Check the destination, scope and maximum charge. Enqueue with the same options and the exact confirmation code only after approval.
- Run one job or [keep a worker ready](always-on.md#keep-the-queue-ready). Reopen a saved job with `harness status RUN_ID`. Check `harness board` for the local page.

For a set of repeated ads use `--advanced --evidence-first`. Add `--compact-reader` to opt into a smaller model for labels and comparisons. The two isolated opening observations still use the main visual reader. [Which model saw what, and why a lead may stay unresolved](evidence-first.md).

## Agentic

For help with a saved review on any level, use [a local assistant form](agent-advice.md). It works with no extra model key in the kit. The result is a proposed test selected from the options supported by this review.

For automatic help with a local Advanced job, [install Hermes and check it](always-on.md). Add `--advanced --hermes` on preview and enqueue. A useful request is “Check what changed. Suggest one change and one thing to keep.” Hermes can inspect one pair and propose a test. The kit retains the original result and the authority to check limits. Hermes cannot send a brief, launch an ad or approve a claim.

You can return to Advanced by omitting `--hermes` on a new job. Skip both flags for Easy. Restore the requested SDK before resuming an interrupted Agentic task. Do not change the method halfway through a paid run.

## What stays separate

- Bulk labeling in My ads has two readers. Hermes coordinates a pair review after the labels. It is not a third bulk reader.
- Results for another campaign, model confidence and a similarity score cannot establish why an ad worked. Use [verified evidence](evidence-context.md).
- This workflow covers two stills. Video, carousel order, platform rankings and audience fatigue require separate evidence.
- Continuous availability depends on the host. The queue does not log in to an ad account, poll a provider or publish work.
