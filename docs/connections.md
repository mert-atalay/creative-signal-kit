# Check a connection before sending creative

You can use the [local workflows](setup.md) without an account. To check a connector, run the following from the project folder with Python 3.11 or newer. The checker uses the standard library.

## Start offline

```sh
python tools/check_connections.py
```

The overview checks the format of environment variables and the local Figma plugin files. It makes zero requests. A missing optional connection leaves the other routes available. For just one local check, add its name, for example `python tools/check_connections.py gemini`.

| Route | What to supply through a protected process environment |
|---|---|
| [Gemini vision and copy](gemini.md) | `GEMINI_API_KEY` |
| [Meta delivery for one ad](meta.md#read-one-ad-with-your-own-access) | `META_ACCESS_TOKEN` with read access, numeric `META_AD_ID` for one permitted ad with recent delivery, and `META_API_VERSION` in the form `vXX.0` |
| [Canva Connect](canva.md) | `CANVA_ACCESS_TOKEN` from a user-authorized integration |
| [Figma](figma.md) | No credentials. The check looks for the bundled script, UI and offline manifest settings. |

Keep tokens and IDs out of command arguments, screenshots, prompts and the repository. Use a secret manager or protected local process environment. The checker reads no workspace or credential file.

## Verify one provider

Only run the command for an account you have permission to check. Each `--allow-read` command sends credentials in HTTPS headers to the selected provider. Requests can count against provider limits. No ads, prompts, media or design files are uploaded. The checker never generates content, requests write access or changes a campaign. It prints a summary and discards the returned metadata.

### Gemini

Replace `MODEL_ID` with a bare model ID available in your account. Use the same ID in the [tagging preview](tag-batch.md).

```sh
python tools/check_connections.py gemini --model MODEL_ID --allow-read
```

The checker reads [Google model metadata](https://aistudio.google.com/api-reference/models/get-model) and checks that the selected model lists `generateContent`. A successful read leaves media support, structured output compatibility, billing, generation permissions and actual model quality untested. Review the local preview and the [calibration guide](calibration-playbook.md) before authorizing a real run.

### Meta

```sh
python tools/check_connections.py meta --allow-read
```

The checker requests a single [ad Insights](https://developers.facebook.com/docs/marketing-api/insights/) row with the ad and account IDs. It then reads the matching [ad account](https://developers.facebook.com/docs/graph-api/reference/adaccount) currency and timezone. It never prints the IDs or requests spend. Empty Insights rows leave the check unconfirmed. Select a permitted ad with recent delivery and verify the account permissions. Verify your own revision mapping, reporting period and outcome coverage separately before [refreshing delivery](meta-refresh.md).

### Canva

```sh
python tools/check_connections.py canva --allow-read
```

This checks that the provider recognizes the token through [Canva's current user endpoint](https://www.canva.dev/docs/apps/rest-apis/reference/users/users-me/). The checker discards the user and team IDs. Confirm the destination and `design:content:write` permission separately before a [design import](canva.md). You can also create an editable presentation locally without an access token.

## Read the result

| Status | Meaning |
|---|---|
| `configured` | Required settings passed local format checks. No online check ran. |
| `files_present` | Figma plugin files and manifest passed local checks. Test loading the plugin in the desktop app. |
| `needs_setup` | Correct the listed missing or malformed variables. No request was sent. |
| `read_verified` | Only the named metadata checks passed. Content transfer still requires its own approval. |
| `unconfirmed` | Check the explanation. Confirm the resource, credential, limits or provider access before trying again. |

The all-provider overview returns exit code 0 for a completed inventory, even with missing optional credentials. A targeted command returns 0 for a successful check, 1 for incomplete setup or an unconfirmed result and 2 for invalid arguments. For an automated read check, select one provider explicitly and require `read_verified`. The checker follows no redirects, never retries and writes no report files. The included [tests](../tests/test_connections.py) simulate every provider response.
