# Optional private review service

A team can submit one approved pair and retrieve its result after a laptop closes. This adapter uses two private Google Cloud Run services, Cloud Tasks and a dedicated Cloud Storage bucket. The queue calls the worker only when it has a task. The worker uses the kit's Advanced opening, per-image labels, full reading, optional second opinion and six embedding requests. If the grant permits it, Hermes then suggests a next test. A pair stands alone. It has no access to the operator’s conversation, other pairs’ embeddings, live delivery, BigQuery or a publishing API.

**Scope.** One trusted team, one brand and one budget per bucket. This is a bounded integration for an operator-run pilot. It does not supply a browser sign-in, customer portal, ad account sync or automatic financial reconciliation. Keep [Easy and local review](levels.md) available independently. The optional service has offline contract tests. Test identity, provider access and operator recovery in your own project before using real ads.

For an [evidence-first pair](evidence-first.md) pass `--evidence-first` when preparing the grant. `--compact-reader` also requires that option. The selected route is part of the immutable grant. The preview lists the models and upper bound before any dispatch. The [per-step rates](settlement.md) are the same as in a local Advanced run. Resolve pending jobs under their original version before updating both services together. Never replace an existing account record to refresh a limit or expiry. Existing grants never acquire new steps, and that includes advice. Separate hosted jobs have independent receipt stores. Reuse across different hosted grants is intentionally disabled.

## Try it without an account

From the installed source folder, run:

```sh
uv run --locked python -m integrations.hosted.example
uv run --locked python -m integrations.hosted.example --adviser hermes
uv run --locked python -m unittest discover -s tests -p "test_hosted*.py"
```

The example uses a temporary workspace, two fictional flask ads, a memory object store and scripted model responses. Expect `distinct_concept`, ten simulated requests, zero added requests on duplicate delivery and zero paid calls. With `--adviser hermes` expect twelve simulated requests, again zero added ones, and `advice: attached`. That run uses the real connection to Hermes with a [small stand-in](../examples/adviser/run_agent.py) instead of the SDK. The suite also posts JSON to the real request handler using a fake identity verifier. It exercises separate callers, a missing approval, a queue outage, a stale job, delayed closure, cold reconstruction and a failed receipt save.

## What a deployment needs

Use a fresh **private** bucket with uniform access, approved retention, object history and public access prevention. Its contents include original pictures, copy, decision records and charges. Choose data locations deliberately. Processing sends material to the US. Keep the bucket exclusive to this one profile. Never use a shared asset vault root. Do not grant access for unreviewed uploads.

| Principal | Minimum job |
|---|---|
| Brand owner or approved intake process | Stage the reviewed configuration, operator-approved image pair and grant. No task delivery privilege is implied. |
| Dashboard backend | Invoke the private API service only. The dashboard must authenticate its own users and check scope. Keep tokens out of browsers. |
| Task caller | Invoke the private worker only. It must differ from the dashboard caller. |
| API runtime | Read the approved material and checkpoints. Conditionally create or replace only the admission index and job objects. Enqueue on the selected queue and act as its task caller. No prediction access. |
| Worker runtime | Same restricted object access, plus permission to create the one-way stop marker and run approved Vertex model predictions. No enqueue role. |

Use separate runtime identities. Restrict object permissions by exact object name or prefix. Neither runtime, the dashboard caller nor the task caller may write `workspace.json`, `pairs/` or `grants/`, remove `stop.json` or administer the bucket. The process that stages grants must not be an untrusted form handler. Preserve the Cloud Tasks service agent's ability to mint OIDC tokens. Follow [Cloud Run task authentication](https://docs.cloud.google.com/run/docs/triggering/using-tasks) and [service identities](https://docs.cloud.google.com/run/docs/securing/service-identity). No account key, API key or locally signed-in CLI is used inside the container.

## Prepare exactly one approved pair

Start with a dedicated [onboarded workspace](onboarding.md). Read the five settings files and the images before staging. Only after confirming rights for US processing, substitute your project, approved short worker service account name, USD ceiling and source files. Run the following locally, using a new output directory.

```sh
uv run --locked python -m integrations.hosted.prepare private/brand private/pair \
  --left first.png --right second.png --intent winter-pair \
  --project example-studio --service-account review-worker \
  --limit-usd 5 --approved-us-processing --output private/staged
```

The pair folder contains two PNGs and a matching [copy.csv](review-desk.md#use-your-own-images). The command creates no cloud resource. It prints a profile digest and stages:

- `workspace.json` contains the five workspace settings files. It excludes the ad history and conversations.
- `account.json` initializes a shared cap for this bucket. Keep its generated profile unchanged. Optionally add `--metering verified` when staging to reduce reservations after completed jobs with verified usage metadata. The estimates are not invoices. A shorter `--expires` may restrict the pinned rate schedule.
- `pairs/winter-pair/` holds two named pictures and their text. `grants/winter-pair.json` binds that pair to the profile, the optional `--judge` request and the [advice permission](#advice-from-hermes).

Through the operator's approved storage process, upload the first two files **once**, using create-only generation preconditions. Upload each pair at its staged path and its grant last. For later pairs use the same settings and a new intent, and add `--existing PROFILE_DIGEST`. Repeat the original `--limit-usd` and `--metering`, and pass the first expiry with `--expires`. It is in `account.json`. The command then stages **only** the pair and grant, and stops if the settings don’t match that digest. Replacing the index loses reservations and is unsafe. Never recycle an intent when a response is uncertain.

## Advice from Hermes

Each grant says whether the advice step may run, in one versioned field.

```json
"advice": {"version": 1, "adviser": "hermes", "maximum_microusd": 160000}
```

A new bucket permits Hermes unless you add `--adviser none`. The command prints the choice and the highest extra cost, USD 0.16 per pair with the current prices. **A grant without this field means no advice and the same ceiling as before**, even if the bucket prefers Hermes. An unknown version, or a maximum below the two requests, is refused before anything is sent.

The queue wakes the worker once for both parts. The main review is saved first. Then the same delivery asks Hermes. Nothing stays running for advice, and an idle service makes no model call.

| What happens | Result |
|---|---|
| The image has no Hermes, or its check fails | The review is complete. The advice says `not_configured` or `unreachable`. The next pair can run. |
| The container stops between review and advice | The next delivery does only the advice. |
| A second delivery arrives during the advice | It waits and sends nothing. |
| The advice request has no clear receipt | It isn’t sent again. Its full ceiling stays on hold. Other pairs can run. |
| The grant is withdrawn or expired after the review | No advice request is sent. The next delivery, or `/cancel`, lets go of the amount and the next pair runs. |

To repeat a missing suggestion, read `/status` and send its `advice.confirm` to `/resume`. It has to fit into the original grant and ceiling.

## Build and configure both services

Build from an unmodified source ZIP. Keep the build context free of credentials and private data. The optional container installs separate hash-locked dependencies. The following builds a local Linux image only. Building downloads the base image and packages.

```sh
docker build --platform linux/amd64 -f integrations/hosted/Dockerfile -t private-review .
```

That image is for main reviews. For advice, build the larger one. It adds a pinned Hermes release with its own locked Python. The build stops if the release doesn’t match its known commit.

```sh
docker build --platform linux/amd64 --target with-hermes -f integrations/hosted/Dockerfile -t private-review .
```

Hermes runs inside the worker container with an empty home and a fixed list of settings. It gets no cloud credential. A guard blocks Python network calls to anything but the local gateway. That guard isn’t a sandbox. Native code in the container could reach the metadata server, so only build from a release you trust, give the worker the narrowest role and restrict its egress. Plan for more memory and a longer cold start than the plain image, and measure both.

Use an approved image registry and pin the same image digest for both services. Create a private HTTP queue in `us-central1`. Set one concurrent dispatch for the initial pilot. Choose retry backoff and age limits long enough to cover a worker lease and a temporary outage. Assign one concurrent request per Cloud Run instance, minimum zero, one instance per service initially, port 8080 and request timeout 1,440 seconds. The worker has one process, one thread and a fixed scratch path inside the container. The Cloud Tasks deadline is 1,500 seconds. Watch storage write throttling. Cloud Run local files [disappear on instance shutdown](https://docs.cloud.google.com/run/docs/container-contract#file_system_access).

Set up the private service URLs and IAM first. Keep end-user traffic disabled while assigning the reviewed environment to each service.

| Setting | Value |
|---|---|
| `CSK_ROLE` | `api` or `worker` |
| `CSK_BUCKET`, `CSK_PROJECT` | Dedicated bucket name and approved project ID |
| `CSK_BINDING` | Exact profile digest from preparation |
| `CSK_API_CALLER`, `CSK_TASK_CALLER` | Separate service account emails in that project |
| `CSK_WORKER_URL` | Worker’s HTTPS run.app URL without a trailing slash |
| `CSK_AUDIENCE` | The current service’s own HTTPS run.app URL without a trailing slash |
| `CSK_QUEUE` | API only. The queue name in the selected project |
| `CSK_ALLOW_UPLOAD` | Set to `yes` only for an approved deployment. Absent or any other value refuses startup. |

Require authenticated Cloud Run invocation on both services and verify a denied caller before testing a paid job. The handler also verifies a Google-signed OIDC bearer token, expected audience, issuer and verified service email. The worker’s metadata identity must match the configured prediction account. Check regional processing, allowed egress, rate review and account permissions independently.

## Request contract

The approved dashboard backend sends an OIDC identity token in the Authorization bearer header. Use HTTPS POST with JSON. Never paste a token into this file, a prompt or a URL. Inputs cannot select a bucket, URL, file path, model or remote identity.

| Route | Body | Result |
|---|---|---|
| API `/preview` | `{"intent":"winter-pair"}` | The exact settings, exposure and confirmation digest. No model call. |
| API `/submit` | `{"intent":"winter-pair","confirm":"<preview digest>","allow_upload":true}` | Authorized submission. Queues the intent alone. |
| API `/status` | `{"intent":"winter-pair"}` | One current review and receipts. Render all returned strings as plain text. |
| API `/resume` | `{"intent":"winter-pair","confirm":"<fresh rate_limit.confirm or advice.confirm from status>","allow_upload":true}` | Queue the original run after a confirmed quota refusal, or repeat only its missing advice. |
| API `/cancel` | `{"intent":"winter-pair"}` | Stop what hasn’t started. After a saved review this stops only the advice. HTTP 503 while a request is under way. |
| API `/health` | `{}` | Adviser choice, active job, money on hold, and the last review and advice that worked. Reads the index only. |
| Worker `/work` | `{"intent":"winter-pair"}` | Private Cloud Tasks delivery only. |

A changed grant, approved input, policy or recipe requires investigation. Check the exact approval before proceeding. A failed queue submission may return HTTP 503 after the reservation was saved. Retry the same submission with its original intent and digest. Duplicate tasks can be delivered. [Cloud Tasks permits this](https://docs.cloud.google.com/tasks/docs/common-pitfalls). The job ledger checks pending, completed, uncertain and previously recorded steps before dispatch.

## Handle a provider quota refusal

A Vertex HTTP 429 with a structured `RESOURCE_EXHAUSTED` error and no returned result or usage records a refusal. The worker checkpoints the refusal and releases the active permit. The original hosted reservation remains held for that job. Other approved jobs can run within the remaining budget. A duplicate task delivery cannot restart the refused step.

Read `/status` for the same intent. When `rate_limit.retry_after` reaches zero, submit `/resume` once using that refusal’s `rate_limit.confirm`. The delay respects both the HTTP header and a structured provider retry interval. The original grant, media, workspace, request, current worker recipe and spending ceiling still apply. A second refusal requires its own confirmation. If task creation failed after the requeue, check status and repeat the original confirmed `/submit` only for a queued job. A local operator instead uses the existing `harness resume RUN_ID --allow-upload` after the delay.

Paid steps with matching receipts replay without another provider call. Identical inputs can reuse the opposite side’s verified single-ad reading inside one run. The job never reads receipts from a different grant. An ambiguous error body, timeout, failed checkpoint or HTTP 5xx retains the existing hold and requires reconciliation. There is no automatic model retry. Never clear a previously uncertain delivery on the basis of a log message.

### Checkpoint compatibility

Upgrade the API and worker together after draining the queue. The Google Storage adapter accepts previous plain SQLite snapshots and new compressed snapshots with a `CSKZ1` header, a 32-byte SHA-256 digest and a zlib payload. Use `integrations.hosted.google.unpack` with the original key and the 8 MiB limit when inspecting a retrieved object offline. Older workers cannot read compressed snapshots. Keep the current image available for recovery. Never overwrite the index or restore a stale snapshot for a rollback.

The lease is committed together with the first reservation. Each provider dispatch still requires a durable pending record and each reply is persisted immediately. A storage HTTP 429 can retry a bounded number of times with the same generation condition and randomized delay. A generation conflict or uncertain storage commit requires reopening the current version.

## Recovery and limits

The pilot intentionally allows only one active review per bucket. Before any paid request, the worker must acquire the shared permit for the exact run. On every subsequent step the worker reads that permit again. A second delivery of the same run still needs its own current checkpoint. Jobs for other runs wait until the first has recorded a safe terminal state. Do not bypass a hold by removing the active field or starting a new bucket.

The mutable index uses object generation preconditions. Each job keeps its own small SQLite snapshot as bytes in `jobs/`. A scratch copy is loaded per request. Before a paid request, the durable checkpoint must hold its dispatch record. A conflicting or lost checkpoint poisons that request. If the next worker finds an uncertain attempt it holds the budget and requests reconciliation. It cannot infer that delivery failed. A completed job can be read without paying again. No filesystem lock is shared across containers.

- Restore a queue outage by retrying the original confirmed submission. Wait for active work or its lease to complete first.
- On a usage anomaly, the worker separately attempts to close the latest admission index and create a permanent `stop.json` marker. Either one blocks new work. If storage fails completely, the previously saved active run still blocks other reviews. Do not rely on a queue concurrency setting alone. To freeze new jobs deliberately, have the operator create this marker. Never remove it to reset a cap. Stop active work and reconcile the evidence separately.
- To withdraw permission, remove the grant through the controlled intake process. This blocks future processing and status access. `/cancel` still works, so a waiting job can be closed. It does not erase a prior delivery, object history, exports or backups. Apply the approved retention procedure separately.
- Inspect `failed`, `reconcile` and any missing checkpoint offline with the original job, release and provider receipts. The hosted endpoints do not let callers resolve a charge, resume an unknown request or clear the workspace ceiling. Keep the hold until reviewed. No automatic monthly budget reset is provided.
- Maximums per bucket are 2,000 intents, 2 MiB for the index, 1 MiB for workspace settings, 8 MiB per picture, 64 KiB for the copy table and 8 MiB per job checkpoint. Repeated conditional writes cost time and storage, especially with object versioning. Measure request duration, operation charges, retained versions and transfer costs in the pilot. Use a dedicated transactional store for larger workloads.

If the worker reports an uncertain effect, pause the queue. Compare the current admission entry to its job snapshot and check the provider receipt. Retry only the same authorized job when the recorded state permits recovery. Do not acknowledge a charge, retry a model call or clear a hold on the basis of elapsed time. An unavailable provider receipt or an unexplained active permit requires an operator investigation. The hosted pilot has no automatic override for this state.

Before promoting, test a real approved staging environment with fictional media. Check the two authenticated callers, stopped service recovery, an interrupted delivery, application logs without private text, approval withdrawal, a second deployment and billing readback. No live provider, IAM operation or deployed availability is proven by the offline example.

On 1 January 2027 the image with Hermes was built on an ARM Mac. Hermes passed its own check inside it, without a network and with a read-only disk. No model was called.

**Only a live deployment can prove these.** The Hermes image also builds for linux/amd64. Its first start fits into the request timeout. The worker’s identity may call the model for both advice requests. The metadata server and egress rules hold. Cloud Tasks delivers again after a crash. The bill matches the receipts. Test each one with fictional ads first.
