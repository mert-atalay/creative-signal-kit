"""Save an editable PPTX locally. Optionally create a new design in Canva."""

import argparse
import base64
import http.client
import json
import os
from pathlib import Path
import re
import sys
from tempfile import NamedTemporaryFile
import time

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.creative_signal.design import MAX_BYTES
from src.creative_signal.slides import build_pptx

IMPORTS = "/rest/v1/imports"
PPTX = "application/vnd.openxmlformats-officedocument.presentationml.presentation"
MAX_RESPONSE = 512 * 1024
MAX_POLLS = 15


class Rejected(Exception):
    """Only display constant messages. Provider exceptions can contain secrets."""


def request(token, *, deck=None, job_id=None):
    headers = {"Authorization": "Bearer " + token, "Accept": "application/json"}
    if deck is not None:
        method, path = "POST", IMPORTS
        headers["Content-Type"] = "application/octet-stream"
        headers["Import-Metadata"] = json.dumps(
            {
                "title_base64": base64.b64encode(b"Creative Signal drafts").decode(),
                "mime_type": PPTX,
            }
        )
    else:
        if not isinstance(job_id, str) or not re.fullmatch(
            r"[a-zA-Z0-9_-]{1,128}", job_id
        ):
            raise Rejected("Invalid import job identifier.")
        method, path = "GET", IMPORTS + "/" + job_id

    # No redirects, provider URLs, proxy discovery or automatic retries.
    conn = http.client.HTTPSConnection("api.canva.com", timeout=20)
    try:
        conn.request(method, path, body=deck, headers=headers)
        response = conn.getresponse()
        if response.status != 200:
            raise Rejected("Canva request failed. Check access and import limits.")
        raw = response.read(MAX_RESPONSE + 1)
    finally:
        conn.close()
    if len(raw) > MAX_RESPONSE:
        raise Rejected("Canva response exceeds the size limit.")
    data = json.loads(raw)
    job = data.get("job") if isinstance(data, dict) else None
    if not isinstance(job, dict) or "error" in data or "error" in job:
        raise Rejected("Canva did not confirm the import.")
    if not isinstance(job.get("id"), str) or not re.fullmatch(
        r"[a-zA-Z0-9_-]{1,128}", job["id"]
    ):
        raise Rejected("Invalid import job identifier.")
    if job_id is not None and job.get("id") != job_id:
        raise Rejected("Unexpected import job.")
    return job


def upload(deck, token):
    job = request(token, deck=deck)
    job_id = job.get("id")
    for _ in range(MAX_POLLS):
        if job.get("status") != "in_progress":
            break
        time.sleep(2)
        job = request(token, job_id=job_id)
    if job.get("status") == "in_progress":
        raise Rejected("Canva is still processing the import.")
    result = job.get("result")
    designs = result.get("designs") if isinstance(result, dict) else None
    if (
        job.get("status") != "success"
        or not isinstance(designs, list)
        or not designs
        or not all(
            isinstance(d, dict) and isinstance(d.get("id"), str) and d["id"]
            for d in designs
        )
    ):
        raise Rejected("Canva did not confirm the import.")
    return designs


def receipt_bytes(designs, token):
    links = []
    for design in designs:
        urls = design.get("urls")
        link = urls.get("edit_url") if isinstance(urls, dict) else None
        if (
            not isinstance(link, str)
            or token in link
            or "\\" in link
            or ".." in link
            or not re.fullmatch(
                r"https://www\.canva\.com/(?:api/)?design/[!-~]{1,8192}", link
            )
        ):
            raise Rejected("Canva did not return usable editor links.")
        links.append(link)
    return (json.dumps({"edit_urls": links}, indent=2) + "\n").encode()


def new_file(path, suffix):
    if (
        path.suffix.lower() != suffix
        or not path.parent.is_dir()
        or path.exists()
        or path.is_symlink()
    ):
        raise Rejected(f"Choose a new {suffix} path in an existing folder.")


def save(path, data):
    with NamedTemporaryFile(dir=path.parent) as staged:
        staged.write(data)
        staged.flush()
        os.link(staged.name, path)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("design", type=Path)
    parser.add_argument("--output", type=Path, required=True, help="New .pptx path")
    parser.add_argument(
        "--allow-upload", action="store_true", help="Send the deck to Canva"
    )
    parser.add_argument(
        "--confirm-rights",
        action="store_true",
        help="Confirm rights to send all images, copy and notes to this Canva account",
    )
    parser.add_argument(
        "--receipt", type=Path, help="New private .json for temporary editor links"
    )
    args = parser.parse_args(argv)
    sent = False
    try:
        new_file(args.output, ".pptx")
        if args.allow_upload != args.confirm_rights or (
            args.receipt and not args.allow_upload
        ):
            raise Rejected(
                "Import requires --allow-upload and --confirm-rights together."
            )
        if args.receipt:
            new_file(args.receipt, ".json")
        if args.allow_upload:
            token = os.environ.get("CANVA_ACCESS_TOKEN", "")
            if not re.fullmatch(r"[!-~]{1,8192}", token):
                raise Rejected("Set CANVA_ACCESS_TOKEN in the environment.")
        if not args.design.is_file():
            raise Rejected("Choose a local design file.")
        with args.design.open("rb") as source:
            raw = source.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise Rejected("Design exceeds the import limit.")
        deck = build_pptx(json.loads(raw))
        save(args.output, deck)
        print("Saved the editable presentation locally.")
        if args.allow_upload:
            sent = True
            designs = upload(deck, token)
            print(
                f"Canva confirmed {len(designs)} design(s). Check Creative Signal drafts."
            )
            if args.receipt:
                save(args.receipt, receipt_bytes(designs, token))
                print("Saved temporary editor links privately.")
        return 0
    except Rejected as exc:
        print(str(exc), file=sys.stderr)
    except (OSError, http.client.HTTPException, ValueError, TypeError, RecursionError):
        if not sent:
            print(
                "Check the design JSON, image data, single slide size and local paths.",
                file=sys.stderr,
            )
    if sent:
        print(
            "Local deck kept. Check Canva Projects before another upload.",
            file=sys.stderr,
        )
    return 2


if __name__ == "__main__":
    sys.exit(main())
