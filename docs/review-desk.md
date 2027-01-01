# Review two ads and reopen your work

**After the result.** [Ask a local assistant](agent-advice.md) for a next test on a saved review without starting another model in the kit. A review is complete and saved before Hermes is asked. A missing suggestion is shown separately and can be repeated alone. [Check spending and uncertain charges](settlement.md) before retrying any request. [Hosted review](hosted.md) is a separate setup.

The review desk keeps an opening comparison, a full reading, one next test and any applicable learning together in a private workspace. Files and results are local. You can work with an assistant or use a customer-configured US Vertex AI project. In a new Advanced setup Hermes can check one file and suggest a next test.

[Choose Easy, Advanced or Agentic](levels.md) · [Keep a worker ready](always-on.md#keep-the-queue-ready) · [Check a stopped job](always-on.md#check-progress)

**Start locally.** Run these commands from the extracted project with [the installed environment](commands.md). Use an empty workspace for the fictional walkthrough. Use a separate workspace and your own approved brand settings for real work. Keep your workspace outside shared drives and source control.

## Try the review desk with an assistant

```sh
uv run --locked kit.py onboard private/trail --answers examples/onboarding.json
uv run --locked kit.py --workspace private/trail harness init
uv run --locked kit.py --workspace private/trail harness preview examples/pair warm.png dry.png --permission yes --intent trail-pair
```

The onboarding file is a fictional studio used here to demonstrate local storage. The pictures are independent fictional flask ads. Do not draw conclusions about a studio from them. For a unified example, follow the [clean walkthrough](../tools/review_walkthrough.py) below.

1. Check the selected inputs, destination, excluded data and maximum exposure. Copy the value called `confirm`. The preview makes no request.
2. Enqueue the same task. Use the returned `run` identifier to prepare the first reading. You may close the program between steps.

```sh
uv run --locked kit.py --workspace private/trail harness enqueue examples/pair warm.png dry.png --permission yes --intent trail-pair --confirm PREVIEW_CODE
uv run --locked kit.py --workspace private/trail harness resume RUN_ID
```

3. Show the two original pictures in order to an assistant with permission to read them. Give it only the opening instructions and the opening form. Ask for a concrete visible detail and benefit on each side. Save the completed `opening.write` object as `private/opening.json`. Keep its version code.
4. The next command returns the supplied copy and a second form. Save the completed `assessment.write` object as `private/assessment.json`. See [opening evidence](opening.md) for the categories and [full reading](creative-pair.md) for quote rules.

```sh
uv run --locked kit.py --workspace private/trail harness answer RUN_ID --opening private/opening.json
uv run --locked kit.py --workspace private/trail harness answer RUN_ID --assessment private/assessment.json
uv run --locked kit.py --workspace private/trail harness status RUN_ID
uv run --locked kit.py --workspace private/trail harness board
```

Open the printed path in your browser. It contains the selected pictures, evidence, uncertainties and next test. This is a private snapshot. Refresh with `harness board` after changing the inputs, outcomes or permissions. Copied snapshots cannot be revoked remotely.

**One-command demo.** `uv run --locked python tools/review_walkthrough.py private/walkthrough` uses two fictional ads and prewritten example assessments. It exercises the local workflow and prints the board path. It does not measure model accuracy. Choose a new destination.

## Use your own images

Provide two PNGs and `copy.csv` in a separate folder. You can name two pictures from a directory of up to five. Use a different intent for a deliberate new job. Use an unchanged intent to locate existing work. Choose a workspace for one authorized brand, placement and location.

```csv
file,headline,primary,button,permission
a.png,First headline,First ad text,Learn more,yes
b.png,Second headline,Second ad text,Learn more,yes
```

Blank copy fields are unknown. Use `none` for confirmed absence. A row marked `no` is excluded. Permission to use a local picture and permission for remote processing are separate. Inspect recognizable people, text, file rights, contacts and confidential offers before authorizing upload. The program cannot establish consent.

- `--scope unknown` is the default. Compare the selected assets only. A different market is not a duplicate alert.
- `--scope overlap` declares that the pair is comparable to prior overlap jobs in this workspace. The search can include up to 18 earlier eligible revisions from the same working brief and scope, most recent first. Keep unrelated batches separate. Recheck assignments and active dates before claiming fatigue. A declaration is not proof of actual overlap or delivery.
- `--scope disjoint` permits visual research without a market-level duplicate warning.
- `--testing headline` asks whether a single edit is isolated. A folder does not prove the control is still active. Open tests can stay unknown. The working brief, files, model recipe, scope, eligible peers and spend profile are bound at preview.
- `--assignment-id NAME` limits the local history view to a verified link. See [current evidence](evidence-context.md). A prior result supplies context only. Nothing attributes that result to the two selected images.

## Optional Advanced setup

Use the [standard Gemini route](gemini.md) for existing supported Developer API jobs. The review desk uses a separate customer project and gcloud. There is no fallback to an API key. Start with an empty, onboarded workspace and an existing authorized Google Cloud configuration. Use only accounts and processing locations your organization permits. The kit creates no infrastructure, users or roles.

An administrator supplies the project, named gcloud configuration, the short name of the project's approved inference service account and a total USD cap. The local gcloud user needs short-lived impersonation rights for that identity. The inference identity needs model prediction and service usage. Optional BigQuery search needs an authorized gcloud configuration with query job permission and an existing US dataset. These are example names. This command writes private local configuration without signing in or spending money.

```sh
uv run --locked kit.py --workspace private/brand harness init --project example-project --configuration studio --service-account creative-reader --warehouse-configuration analytics --dataset creative_qa --limit-usd 1.00
uv run --locked kit.py --workspace private/brand harness capabilities
uv run --locked kit.py --workspace private/brand harness preview pictures a.png b.png --permission yes --intent approach-a --advanced --judge --testing headline
```

Omit both warehouse options for local cosine calculations. With both set, the program submits pseudonymous slots and the three vectors to a parameterized US BigQuery query, capped at 16 MiB billed data. It verifies each returned similarity against local arithmetic. Treat the request, query history and vectors as sensitive derived data. No permanent catalog table is created. This is a temporary search over the approved shortlist. It does not synchronize an ad account.

Preview the job. If the owner has authorized the exact work within budget, reuse the same options when submitting it. The worker also requires the upload flag. An assistant must not infer approval from a prior study.

```sh
uv run --locked kit.py --workspace private/brand harness enqueue pictures a.png b.png --permission yes --intent approach-a --advanced --judge --testing headline --allow-upload --confirm PREVIEW_CODE
uv run --locked kit.py --workspace private/brand harness resume RUN_ID --allow-upload
uv run --locked kit.py --workspace private/brand harness board
```

### Compare the leading reasons to choose

Add `--evidence-first` with `--advanced` to both preview and enqueue. Each ad gets its own first-exposure observation before the pair is formed. The lead-benefit comparison sees the original pictures and two anchored cards. A full caption is read during individual labeling and remains available for inspection. The optional judge gets the full ads and the proposal. [See the method, reuse rules and compact reader](evidence-first.md).

### What is sent and kept

- The first reading sends two re-encoded PNGs without separate post text. A separate full comparison uses the copy. The two individual readings use selected category codes, supplied text and images. No initial model sees measured delivery or reviewer notes. Verify the actual matched quote. Labels are proposed observations. They do not create approved commercial offers.
- Gemini 3.8 Flash provides the default readings. The [compact option](evidence-first.md) keeps the two individual opening reads on Flash and uses Flash-Lite for labels and comparisons. Gemini Embedding 2 builds a visual, a copy and a combined vector per side. A shortlist can help find comparisons. Neither a distance nor the relationship label is a platform prediction.
- `--judge` requests a Decision 2 review of the three full-ad answers and the earlier explanation. A disagreement remains visible. It never silently changes the first reading.
- Original metrics and evidence links are read locally after the comparison. Reopening a saved result rechecks the current assignment and marks a changed history. The original receipt identifies what was saved. The projection digest identifies the current visible record. The status response separates `review_time_memory` from `current_memory`. The earlier `memory` field remains an alias for current evidence. Compare the two views before attributing a decision to data that arrived later. The original time is when the analysis was recorded. An old job outside the current interpretation rules can still be read as history if its assets, permissions and settings can be verified. Changed source files, revoked rights and missing peers prevent reuse.
- Private state lives under `.signal` in this workspace. The local SQLite store includes selected paths, payload fingerprints, receipts and model output, including vectors and snippets. Keep one trusted copy on one host with restricted access. Do not reset a ledger to bypass a limit, move a live workspace, run it on network storage, or use it as a multi-user authorization service.
- The reviewed price sheet expires at 00:00 UTC on 1 April 2027 and the profile accepts a shorter UTC expiry with `--expires`. Recheck [Vertex rates](https://cloud.google.com/model-garden/pricing) and [BigQuery rates](https://cloud.google.com/bigquery/pricing) before configuring a budget. Each admitted job reserves an upper bound in USD. By default, after completion, failure, cancellation or revocation the ledger keeps the full ceiling of each attempted step and releases unstarted steps. For new authorized cloud profiles, [verified metering](settlement.md) can reduce attempted ceilings using validated model counters. An uncertain attempt holds the whole job until reconciled. This conservative reservation may exceed the actual charge. The ceiling is per workspace on one host, not an account-wide billing limit. Include tax and exchange headroom. A reported overrun locks further cloud use. A missing counter never frees a reserve.

### Hermes, the adviser in Advanced

Start from an isolated, reviewed Hermes Agent SDK installation with its own Python. Set `CSK_HERMES_ROOT` to the absolute source directory containing `run_agent.py` and `CSK_HERMES_PYTHON` to its absolute interpreter. The integration was exercised with SDK 0.21.1. SDK 1.1.2 also passed the [fictional local tool check](always-on.md). A model name alone does not verify another SDK version. Test each runtime in a restricted environment. Hermes is not installed by the kit.

A new Advanced setup adds the advice step to each job. Leave it out with `--main-only` for one job or `harness init --adviser none` for all. In an older setup add `--hermes` to preview and enqueue. Add `--request "Check the edited fields and propose one next experiment"` for your own question. The worker receives an isolated home, no personal memory, no shell or ad-platform tools, and a short-lived loopback ticket. The application owns the credential. The assistant can request one inspection of changed fields and file identity. The application transmits the approved question and visible decision evidence to the configured model. A second request is permitted only after inspection. The model's next step is a draft. It cannot approve, publish, spend again on a different job or modify the first reading. The SDK must be trusted. The temporary home is not an operating-system sandbox. The worker blocks Python network calls to anything but the local gateway. Native code can get around that.

### A provider refused a request

Check `harness status RUN_ID`. If it reports a verified quota refusal, wait until `rate_limit.retry_after` reaches zero. With your original inputs and spending authorization, run `harness resume RUN_ID --allow-upload`. The same run reuses verified replies. Never create a new job to bypass a hold. A timeout, ambiguous error or possible provider usage stays in reconciliation. The [private worker](hosted.md) has its own explicit resume request.

### Queue and recovery

`harness worker` processes at most one eligible job. `harness worker --watch --interval 15` polls the local queue in the foreground until stopped. It does not call a model while idle. Add `--allow-upload` only for an authorized cloud queue. There is no hosted webhook, always-running process, multi-host scheduler or campaign connection by default.

`harness status` shows job states. `harness status RUN_ID` returns details. A completed run can be reopened locally. A stale source or permission change blocks reuse. An interrupted worker with no unknown remote effect can be reclaimed after its lease expires. If a local failure occurs after a step was saved, fix the local cause and explicitly resume that same job. The worker never picks up a failed task automatically. Resuming binds the same recipe and source, reserves any unstarted steps again and reuses prior responses after verifying their exact request and receipt. A malformed received answer is not retried. Replaying it will return the same hold. If a supplied local reading was not yet committed, the job can ask for its evidence again. If dispatch is unresolved, the job is held for reconciliation. Inspect the provider and the local receipt before any separate authorized action. A new intent is not a recovery mechanism.

`harness cancel RUN_ID` stops future steps without promising a refund. `harness revoke RUN_ID` invalidates local output, clears saved response payloads and removes the generated board. Accounting and request metadata remain. This does not erase separate exports, files, backups, logs or provider-side copies. `harness close-cloud` permanently stops more paid processing in this workspace. Existing local results remain accessible if their sources are valid.

The two-picture path does not claim full video, ordered-carousel or live performance verification. For other formats start with [batch labeling](tag-batch.md) and check input coverage. Private review never activates a campaign or delivers an external brief.
