"""Check local setup. Add a provider and --allow-read for a metadata-only check."""

import argparse
import http.client
import json
import os
import re
import sys
from pathlib import Path

FIGMA = Path(__file__).resolve().parents[1] / "integrations" / "figma"
MAX_BYTES = 64 * 1024
MODEL_ID = r"[A-Za-z0-9][A-Za-z0-9._-]{0,99}"
HOSTS = {
    "gemini": "generativelanguage.googleapis.com",
    "meta": "graph.facebook.com",
    "canva": "api.canva.com",
}
ENV = {
    "gemini": {"GEMINI_API_KEY": r"[!-~]{1,512}"},
    "meta": {
        "META_ACCESS_TOKEN": r"[!-~]{1,8192}",
        "META_AD_ID": r"[1-9][0-9]{0,29}",
        "META_API_VERSION": r"v[1-9][0-9]?\.[0-9]",
    },
    "canva": {"CANVA_ACCESS_TOKEN": r"[!-~]{1,8192}"},
}
LIMITS = {
    "gemini": "Check vision inputs, structured output, quota, price and actual model access separately.",
    "meta": "Verify mapping, timezone, currency, delivery coverage and downstream outcomes separately.",
    "canva": "Confirm the intended account and design:content:write permission before importing.",
    "figma": "Load the development plugin in Figma and check a test design.",
}


class Rejected(Exception):
    """Only constant explanations. Never include an HTTP error, path or response."""


class Parser(argparse.ArgumentParser):
    def error(self, message):
        # Unknown flags or their values might contain a pasted credential.
        super().error(
            "Check arguments with --help. Use environment variables for credentials."
        )


def _matches(pattern, value):
    return isinstance(value, str) and re.fullmatch(pattern, value) is not None


def _read(provider, path, secret):
    if secret in path:
        raise Rejected(
            "Check that the model or object ID is separate from the credential."
        )
    headers = {"Accept": "application/json"}
    if provider == "gemini":
        headers["x-goog-api-key"] = secret
    else:
        headers["Authorization"] = "Bearer " + secret
    # No redirects, automatic retries, proxy discovery or URLs from providers.
    conn = http.client.HTTPSConnection(HOSTS[provider], timeout=15)
    try:
        conn.request("GET", path, headers=headers)
        response = conn.getresponse()
        if response.status in {401, 403}:
            raise Rejected(
                "Access refused. Check credential validity, permissions and restrictions."
            )
        if response.status == 429:
            raise Rejected(
                "Rate limit reached. Check provider limits before trying again."
            )
        if response.status == 400 and provider == "gemini":
            # Match only known error codes. A provider message may echo sensitive input.
            raw = response.read(MAX_BYTES + 1)
            if len(raw) <= MAX_BYTES:
                body = json.loads(raw)
                error = body.get("error") if isinstance(body, dict) else None
                details = error.get("details") if isinstance(error, dict) else None
                for part in details if isinstance(details, list) else []:
                    if isinstance(part, dict) and part.get("reason") in (
                        "API_KEY_INVALID",
                        "API_KEY_EXPIRED",
                    ):
                        raise Rejected(
                            "Google rejected the API key. Check GEMINI_API_KEY in the process environment."
                        )
            raise Rejected(
                "Google rejected the request. Check the selected model and credential."
            )
        if response.status != 200:
            raise Rejected(
                "Read failed. Check the resource, API version and account access."
            )
        raw = response.read(MAX_BYTES + 1)
    finally:
        conn.close()
    if len(raw) > MAX_BYTES:
        raise Rejected("Response exceeds the metadata limit.")
    result = json.loads(raw)
    if not isinstance(result, dict) or "error" in result:
        raise Rejected("The service did not confirm this read.")
    return result


def _gemini(env, model):
    if not _matches(MODEL_ID, model):
        raise Rejected("Supply a bare model ID for a Gemini generation model.")
    data = _read("gemini", "/v1beta/models/" + model, env["GEMINI_API_KEY"])
    name = data.get("name")
    methods = data.get("supportedGenerationMethods")
    if not _matches(r"models/[A-Za-z0-9][A-Za-z0-9._-]{0,127}", name) or (
        name != "models/" + model and data.get("baseModelId") != model
    ):
        raise Rejected(
            "The selected model could not be verified. Check its bare model ID."
        )
    if not isinstance(methods, list) or "generateContent" not in methods:
        raise Rejected(
            "Model metadata did not list generateContent. Check your model choice."
        )
    return "Model metadata was readable and listed generateContent. No generation was requested."


def _meta(env, model):
    token = env["META_ACCESS_TOKEN"]
    base = "/" + env["META_API_VERSION"] + "/"
    ad = env["META_AD_ID"]
    path = base + ad + "/insights?fields=ad_id,account_id&level=ad&limit=1"
    rows = _read("meta", path, token).get("data")
    if rows == []:
        raise Rejected(
            "Insights returned no rows. Choose a permitted ad with recent delivery."
        )
    if (
        not isinstance(rows, list)
        or len(rows) != 1
        or not isinstance(rows[0], dict)
        or rows[0].get("ad_id") != ad
        or not _matches(ENV["meta"]["META_AD_ID"], rows[0].get("account_id"))
    ):
        raise Rejected("Could not verify the selected ad in Insights.")
    account = "act_" + rows[0]["account_id"]
    path = base + account + "?fields=id,currency,timezone_name"
    data = _read("meta", path, token)
    if (
        data.get("id") != account
        or not _matches("[A-Z]{3}", data.get("currency"))
        or not _matches(r"[A-Za-z0-9_/+-]{1,128}", data.get("timezone_name"))
    ):
        raise Rejected("Could not verify the ad account metadata.")
    return "Insights returned the selected ad. The account currency and timezone were readable."


def _canva(env, model):
    team = _read("canva", "/rest/v1/users/me", env["CANVA_ACCESS_TOKEN"]).get(
        "team_user"
    )
    if not isinstance(team, dict) or not all(
        isinstance(team.get(k), str) and team[k].strip() for k in ("user_id", "team_id")
    ):
        raise Rejected("Could not verify the current user token.")
    return "Canva accepted the user token. Design import permission remains untested."


def _figma():
    for part in ("manifest.json", "code.js", "ui.html"):
        file = FIGMA / part
        if file.is_symlink() or not file.is_file() or not file.stat().st_size:
            raise Rejected(
                "Restore the bundled Figma plugin files from a clean checkout."
            )
    manifest = json.loads((FIGMA / "manifest.json").read_text(encoding="utf-8"))
    if not isinstance(manifest, dict) or any(
        manifest.get(k) != v
        for k, v in {
            "editorType": ["figma"],
            "main": "code.js",
            "ui": "ui.html",
            "networkAccess": {"allowedDomains": ["none"]},
        }.items()
    ):
        raise Rejected(
            "Check the local Figma manifest, file references and network policy."
        )
    return (
        "The local plugin files are present and the manifest disallows network domains."
    )


def inspect(provider, allow_read, model):
    result = {"provider": provider, "status": "unconfirmed", "next": LIMITS[provider]}
    try:
        if provider == "figma":
            return dict(result, status="files_present", detail=_figma())
        env = {k: os.environ.get(k, "") for k in ENV[provider]}
        missing = [k for k, v in env.items() if not _matches(ENV[provider][k], v)]
        if missing:
            return dict(result, status="needs_setup", missing_or_invalid=missing)
        if not allow_read:
            return dict(
                result,
                status="configured",
                detail="Local format check only. Access untested.",
            )
        check = {"gemini": _gemini, "meta": _meta, "canva": _canva}[provider]
        return dict(result, status="read_verified", detail=check(env, model))
    except Rejected as exc:
        result["detail"] = str(exc)
    except (
        OSError,
        ValueError,
        http.client.HTTPException,
        RecursionError,
        OverflowError,
    ):
        result["detail"] = (
            "Check plugin files."
            if provider == "figma"
            else "Check the connection and metadata format."
        )
    return result


def main(argv=None):
    parser = Parser(description=__doc__, allow_abbrev=False)
    parser.add_argument("provider", nargs="?", choices=(*HOSTS, "figma"))
    parser.add_argument(
        "--allow-read",
        action="store_true",
        help="Read metadata from one named provider.",
    )
    parser.add_argument("--model", help="Bare model ID for a Gemini generation model.")
    args = parser.parse_args(argv)
    if args.allow_read and args.provider not in HOSTS:
        parser.exit(
            2, "Use --allow-read with one named provider, gemini, meta or canva.\n"
        )
    if args.model is not None and (
        args.provider != "gemini" or not _matches(MODEL_ID, args.model)
    ):
        parser.exit(2, "Use --model only with gemini and a bare model ID.\n")
    if args.allow_read and args.provider == "gemini" and not args.model:
        parser.exit(2, "Specify --model MODEL_ID for the Gemini read check.\n")
    providers = (args.provider,) if args.provider else (*HOSTS, "figma")
    checks = [inspect(p, args.allow_read, args.model) for p in providers]
    print(json.dumps({"allow_read": args.allow_read, "checks": checks}, indent=2))
    # An overview is informational. A targeted check doubles as a pre-flight gate.
    return int(
        bool(args.provider) and checks[0]["status"] in {"needs_setup", "unconfirmed"}
    )


if __name__ == "__main__":
    sys.exit(main())
