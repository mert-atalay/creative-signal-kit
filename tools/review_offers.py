"""Preview a single independent offer check. Never write to the workspace."""

import argparse
import http.client
import json
import os
import re
import sys
from hashlib import sha256
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.creative_signal import ad_groups, decision_offers, gemini
from src.creative_signal.benchmark import digest
from src.creative_signal.contracts import read
from src.creative_signal.intake import bound_media
from src.creative_signal.review import check, validate_inventory
from src.creative_signal.workspace import load_workspace

_ENDPOINT = "/v1beta/decisions"


def _post(body):
    """One direct request. The regular Gemini observer uses a different endpoint."""
    key = os.environ.get("GEMINI_API_KEY", "")
    check(re.fullmatch(r"[!-~]{1,512}", key), "Set a valid GEMINI_API_KEY.")
    connection = http.client.HTTPSConnection(gemini._HOST, timeout=120)
    try:
        connection.request(
            "POST",
            _ENDPOINT,
            body=body,
            headers={"Content-Type": "application/json", "x-goog-api-key": key},
        )
        response = connection.getresponse()
        check(response.status == 200, "Decision request rejected.")
        mime = response.getheader("Content-Type", "").split(";")[0].strip().lower()
        check(mime == "application/json", "Expected a JSON response.")
        raw = response.read(gemini._MAX_RESPONSE + 1)
        size = response.getheader("Content-Length")
        check(
            0 < len(raw) <= gemini._MAX_RESPONSE
            and (size is None or size == str(len(raw))),
            "Invalid Decision response size.",
        )
        return raw
    except (OSError, http.client.HTTPException):
        raise ValueError("Decision connection failed. No automatic retry.") from None
    finally:
        connection.close()


def review(unit, media_path, *, minimum=0.8, allow_upload=False, confirm=None):
    """Check one validated batch unit. Pass the brand's usual label threshold."""
    check(
        unit.get("revision_id")
        and unit.get("completeness") == "full"
        and unit.get("format") == "static"
        and len(unit.get("parts", ())) == 1
        and unit["parts"][0].get("media") == "image",
        "Choose one complete still ad.",
    )
    (raw,) = bound_media(unit, [Path(media_path)])
    part = unit["parts"][0]
    gemini._mime(raw, part)  # Check dimensions against the selected revision.
    label = (ad_groups.labels(unit, minimum) or {}).get("offer_type")
    check(label and "commercially_supported" in label, "Label this ad first.")
    payload = decision_offers.request(unit["copy"], raw)
    body = json.dumps(
        payload, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    ).encode()
    check(len(body) <= gemini._MAX_REQUEST, "Decision request exceeds 20 MB.")
    plan = dict(
        revision_id=unit["revision_id"],
        media_sha256=part["sha256"],
        model=payload["model"],
        destination=gemini._HOST + _ENDPOINT,
        request_sha256=sha256(body).hexdigest(),
        planned_calls=1,
    )
    # Bind the prior observation locally. Never add it to the request.
    code = digest([plan, unit, minimum, label])[:16]
    if allow_upload is False and confirm is None:
        return dict(**plan, network=False, confirm=code)
    check(
        allow_upload is True and confirm == code,
        "Preview again. Supply both --allow-upload and the matching --confirm code.",
    )
    reply = _post(body)
    try:
        opinion = decision_offers.parse(gemini._parse(reply))
    except (ValueError, TypeError, RecursionError):
        raise ValueError("No usable second reading. Review the original ad.") from None
    return dict(
        **plan,
        network=True,
        opinion=opinion,
        result=decision_offers.reconcile(label, opinion),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("workspace", type=Path)
    parser.add_argument("revision")
    parser.add_argument("media", type=Path)
    parser.add_argument("--allow-upload", action="store_true")
    parser.add_argument("--confirm")
    args = parser.parse_args()
    try:
        brand, tax, *_ = load_workspace(args.workspace)
        batch = read(args.workspace / "ads" / "batch.json")
        _, units, _ = validate_inventory(brand, tax, batch)
        unit = next((u for u in units if u["revision_id"] == args.revision), None)
        check(unit, "Unknown ad revision.")
        result = review(
            unit,
            args.media,
            minimum=brand["policy"]["minimum_confidence"],
            allow_upload=args.allow_upload,
            confirm=args.confirm,
        )
    except (OSError, ValueError, KeyError, TypeError, RecursionError):
        parser.exit(
            1,
            "Offer check unavailable. Check the workspace, rights, media, "
            "confirmation and provider settings. No automatic retry.\n",
        )
    print(json.dumps(result, allow_nan=False, indent=2))


if __name__ == "__main__":
    main()
