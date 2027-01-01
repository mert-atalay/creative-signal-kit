# Privacy and responsible use

Creative Signal Kit runs on a trusted local machine. It does not authenticate operators, authorize a tenant, isolate untrusted files or host a secure review portal. The sample brand, aliases, marks, thresholds and evidence are fixtures only. An uploaded label, reviewed flag or matching digest cannot establish permission.

## Data flow

- Inspection, preparation, JSON validation, review, CSV analysis and HTML rendering run locally. Treat inputs as trusted, sanitized operator files. Keep image decoders and ffprobe patched. Use a sandbox if accepting external uploads. Do not expose this CLI as a public service.
- The HTML reports contain human-readable material including copy, evidence and aggregate figures. The creative report can contain draft thumbnails if explicitly requested. Reports embed their own data. Anyone with a file can read it. Do not host private exports on a public website. A feedback file never grants approval.
- The optional Gemini CLI transmits the selected content to Google with `--allow-upload`. See [tag and write](docs/gemini.md) and [embedding](docs/embeddings.md) for the exact boundary. The caller must separately verify provider terms, processing region and retention. Image metadata and audio can contain private information. Redact before creating hashes. An API key in an environment variable is still accessible to processes you run in that environment.
- With your own Meta API access, [`load-ads`](docs/meta.md#use-your-own-meta-api-access) keeps your token in one place, `~/.creative-signal/meta-token.txt`. You paste it there yourself, and only your user account can read the file. The kit sends the token only to `graph.facebook.com`, in a request header. It never prints, logs or copies it. Pictures are downloaded from Meta’s own servers without the token. Delete the file to remove the token from this computer, and revoke the token at Meta to stop it everywhere.
- The [Insights exporter](docs/meta.md#read-one-ad-with-your-own-access) reads an explicitly identified ad and account metadata. Give the connector only approved read access. Apart from that one private file, never place access tokens in URLs, files, prompts, screenshots, terminal history, issues or source control.
- The kit does not follow links in ads. Treat model output, imported copy and transcripts as untrusted data. Check generated Markdown and links before rendering or opening. Do not let a model set rights, destinations, inventory, policy, workspace, asset binding or human approval.

- [`desk`](docs/many-ads.md#drop-a-new-ad-on-the-page) starts a small server for My ads. It answers on `127.0.0.1` only, on a random port, and only at an address with a secret that is new each time. It checks the host and the origin, serves nothing but the page, and limits the size and number of files. It can save and change new ads. It can’t delete, import or call a provider. Don’t share the address while it runs, and don’t put it behind a proxy. Another program that runs as your user can read the address, as it can read the workspace.

## Before sharing a fork

Keep real material in a separate private working directory. The included ignore list is a convenience, not access control. Review the staged diff and all history. Scan examples, screenshots, PDFs, generated schemas, output tables and report files. In particular, compiling a private taxonomy into the tracked schemas directory can disclose internal values. Write custom contracts to a private path.

Publish only content you can redistribute. Respect withdrawal and retention requests across copies, cached outputs, media, vectors and logs. Do not infer personal traits, identity or consent from imagery or audio.

On GitHub, use **Security → Report a vulnerability** if available. Otherwise contact the repository owner through an existing private channel. If none is available, request a private contact route in a blank issue without describing the vulnerability or sharing any files. Revoke affected credentials first. Use a minimal synthetic reproduction with no real customer material.

## Sharing a performance board or benchmark

A performance board includes all supplied reporting scopes even when the viewer selects one. A thumbnail is still creative material. Prepare separate exports for different audiences. The benchmark HTML shows aggregate results, method aliases and field goals. Run folders and raw JSON may contain protected material. Use only your own, trusted benchmark configurations. A dry run reads files and validates permissions locally. A live run transmits selected media, instructions, examples and copy to the configured provider and can incur charges. Review permissions, destinations, retention and provider limits before enabling upload.

## Workspace files

Keep the wizard download, local setup summary and writing packets inside your private area. A setup summary includes your own reference notes. It does not contact providers. Source notes never grant rights. The workspace writer excludes those notes and reviewer reminders, but includes the voice examples and visual directions that you deliberately supply for drafting. Review the exact packet before uploading. An explicit assignment is transmitted as supplied, so do not paste internal references into it.

The visual observer receives the available tag IDs. The optional `--share-glossary` flag supplies the complete dictionary of customer questions. The separate `--share-labels` flag supplies all audience and theme display names by ID. Neither identifies your target selections. Review the dictionaries for sensitive content first. Selected display names also appear in workspace writing packets. Review and performance files can contain display names. The local review HTML carries the human checklist and visual instructions for relevant drafts. Separately inspect the batch and CSV for private content.

## Design and context boundaries

Downloaded design files include embedded image bytes and post copy. Browser changes remain local until you deliberately hand off a file. An imported file can be visible to the destination’s collaborators. Inspect original photos, speaker notes, draft text and any linked account before sending. Run the Figma plugin only with trusted files. Review every imported layer. Keep access tokens in a private environment and Canva editor links out of logs.

The optional local ledger is unencrypted. Use private storage with restricted permissions. IDs, business data and decision records can still be sensitive. Never commit real databases, receipts, exports, answer keys or trial directories. A context packet can include spend, measurements, labels and source aliases. An explicit writing request with history requires both upload and context-sharing flags. Treat human and AI input as data only. See [context safeguards](docs/context.md).

## Portfolio and generated drafts

The full portfolio file and JSON can include private ad copy, source notes, comparison IDs and rejected observations. UI filters do not enforce access. Create separate files for separate recipients. Keep artificial examples out of production workspaces. Export visible or selected tags only after checking the selection and permissions.

`tag-batch` previews file and request fingerprints locally. A confirmed run sends original media, copy, permitted vocabularies and any explicitly selected label dictionaries to Google. `create-ad` previews exact text requests for optional generation. The local background is never sent by that command. Each connected workflow needs authorization, a supported model and a cost check. A confirmation code binds a reviewed request. The operator still needs permission. The model may generate an inaccurate claim or an unexpected mark. Review the actual export before use.

## Competitor observations

Keep public research inputs in their own directory. A public listing does not grant permission to copy, distribute or upload someone else’s material. The [observation form](docs/capture.md) stores local aliases and short descriptions. Never include contact details, raw IDs or credentials. Validate source permissions and remove personal or confidential information first.

The optional [EU archive exporter](docs/archive-export.md) reads a single approved Page when explicitly requested. It uses separate credentials. The [foreground listener](docs/watch-refresh.md) reads completed local files only. No browser page installs a service or sends messages. Reports and brief downloads contain private evidence references. Filtered rows may still be embedded. Review every assignment before providing it to an assistant. [Vision transfers](docs/watch-from-vision.md) need documented rights and a separate human review.

## Learning storage

Treat the local SQLite file, inbox, binding paths, reports, decision files and generated work as private. A fresh workspace is a separate evidence boundary. Use only a trusted workspace and a dedicated delivery folder. Opening the browser report does not authorize a provider read. The local watcher reads files until stopped. A [Meta refresh](docs/meta-refresh.md) must be configured and authorized independently.

Monitor rejects and compare accepted totals with the source. Rejected files do not erase prior history. The Learning page includes all scoped data and local notes, even when the viewer changes a filter. A reviewer must inspect decision files before importing. A saved outcome records the operator's assessment and study alias, never a verified causal claim. Only controlled, non-numeric creative guidance is selected automatically for a provider request. Broader explicit history packets can include business data. Check every preview before release.
