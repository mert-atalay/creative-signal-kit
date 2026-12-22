"""Preview exact, sequential Gemini requests and checkpoint validated observations."""

import json
import os
import re
from copy import deepcopy
from hashlib import sha256
from pathlib import Path

from . import gemini
from .benchmark import digest
from .intake import bound_media, now, save
from .provider import annotate_unit
from .review import check, ts, validate_inventory

MAX_CALLS = 20


class _Preview(Exception):
    """Interrupt annotation before transport. Carry only a request fingerprint."""


class _BoundObserver:
    def __init__(self, client, expected, before):
        self.client, self.expected, self.before = client, expected, before

    def observe(self, **inputs):
        # Construct the real request locally, including the current skill and schema.
        body, _ = gemini._request(**inputs)
        fingerprint = sha256(body).hexdigest()
        if self.expected is None:
            raise _Preview(fingerprint)
        check(self.expected == fingerprint, "Request changed since preview")
        self.before()
        return self.client.observe(**inputs)


def _checkpoint(path, record):
    # This directory was exclusively created for the current run.
    tmp = path.with_suffix(".part")
    save(tmp, json.dumps(record, allow_nan=False, ensure_ascii=False, indent=2) + "\n")
    tmp.replace(path)


def tag_batch(
    brand,
    tax,
    batch,
    media,
    model,
    output,
    *,
    revisions=None,
    locale="en",
    allow_upload=False,
    confirm=None,
    share_glossary=False,
    share_labels=False,
):
    client = gemini.GeminiObserver(model)
    alias = model.replace(".", "-")
    check(
        re.fullmatch(r"[a-z][a-z0-9_-]{0,70}", alias)
        and re.fullmatch(r"[a-z]{2,3}(-[A-Za-z0-9]{2,8})*", locale),
        "Invalid model alias or locale",
    )
    as_of, units, _ = validate_inventory(brand, tax, batch)
    check(as_of <= ts(now()), "Use a current batch without future timestamps")
    output = Path(output)
    check(
        not output.exists() and not output.is_symlink(), "Choose a fresh output folder"
    )
    ids = {u["revision_id"] for u in units}
    if revisions is not None:
        check(
            revisions
            and len(set(revisions)) == len(revisions)
            and set(revisions) <= ids,
            "Choose known revisions only once",
        )
        ids = set(revisions)

    files = {}
    check(0 < len(media) <= 512, "Supply 1 to 512 explicit local files")
    for name in media:
        path = Path(name)
        check(
            path.is_file() and 0 < path.stat().st_size <= 15_000_000,
            "Supply nonempty files up to 15 MB",
        )
        files[sha256(path.read_bytes()).hexdigest()] = path

    rows, queue = [], {}
    for u in units:
        key = u["revision_id"]
        if key not in ids:
            continue
        parts = [p["sha256"] for p in u["parts"]]
        rights = u["checks"]["rights"]
        if u["vision"] is not None:
            state = "already_tagged"
        elif rights != "documented":
            state = "rights_unresolved"
        elif u["completeness"] != "full":
            state = "incomplete_revision"
        elif not all(h in files for h in parts):
            state = "missing_media"
        else:
            state = "eligible"
            queue[key] = [files[h] for h in parts]
        rows.append(
            dict(
                revision_id=key,
                rights=rights,
                state=state,
                parts=[dict(sha256=h, matched=h in files) for h in parts],
            )
        )

    def annotate(unit, expected=None, before=None):
        return annotate_unit(
            unit=unit,
            brand=brand,
            taxonomy=tax,
            observer=_BoundObserver(client, expected, before),
            media=bound_media(unit, queue[unit["revision_id"]]),
            model_ref=alias,
            prompt_version="evidence-v3"
            + ("-glossary" if share_glossary else "")
            + ("-labels" if share_labels else ""),
            share_labels=share_labels,
            share_glossary=share_glossary,
            observed_at=now(),
            locale=locale,
            processing_authorized=True,
        )

    plan = dict(
        model=model,
        locale=locale,
        share_glossary=share_glossary,
        share_labels=share_labels,
        selected=len(rows),
        skipped=len(rows) - len(queue),
        revisions=rows,
        planned_calls=len(queue),
        max_calls=MAX_CALLS,
    )
    dry = not allow_upload and confirm is None
    if not 0 < len(queue) <= MAX_CALLS:
        check(dry, "Preview a smaller eligible selection first")
        return dict(
            **plan,
            dry_run=True,
            network=False,
            attempted=0,
            next="Select up to 20 eligible ads with --revision or resolve missing files and rights.",
        )
    requests = {}
    for u in units:
        key = u["revision_id"]
        if key in queue:
            try:
                annotate(u)
            except _Preview as result:
                requests[key] = result.args[0]
    check(requests.keys() == queue.keys(), "Incomplete preview")
    plan["requests"] = requests
    code = digest([brand, tax, batch, plan])[:16]
    if dry:
        return dict(
            **plan,
            dry_run=True,
            network=False,
            attempted=0,
            confirmation=code,
            next="Review files, copy, rights and costs. To authorize this exact set, repeat with --allow-upload --confirm "
            + code,
        )
    check(
        allow_upload is True and confirm == code,
        "Preview again. Both --allow-upload and the matching --confirm code are required.",
    )
    check(
        re.fullmatch(r"[!-~]{1,512}", os.environ.get("GEMINI_API_KEY", "")),
        "Set a valid GEMINI_API_KEY in the environment",
    )

    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    updated = deepcopy(batch)
    receipt = dict(
        **plan,
        dry_run=False,
        network=False,
        attempted=0,
        completed=[],
        in_flight=None,
        confirmation=code,
        started_at=now(),
        status="running",
    )
    log = output / "receipt.json"
    _checkpoint(output / "batch.json", updated)
    _checkpoint(log, receipt)
    for unit in updated["units"]:
        key = unit["revision_id"]
        if key not in requests:
            continue

        def start(key=key):
            receipt.update(
                network=True, in_flight=key, attempted=receipt["attempted"] + 1
            )
            _checkpoint(log, receipt)

        try:
            unit["vision"] = annotate(unit, requests[key], start)
            updated["as_of"] = now()
            validate_inventory(brand, tax, updated)
            _checkpoint(output / "batch.json", updated)
        except (OSError, ValueError, TypeError, KeyError, RuntimeError, OverflowError):
            # A failed remote request may already have been billed. Never echo
            # private provider responses or retry automatically.
            receipt.update(
                status="stopped",
                valid=False,
                failed=key,
                finished_at=now(),
                next="Check batch.json and provider activity before previewing the remaining ads.",
            )
            _checkpoint(log, receipt)
            return receipt
        receipt["completed"].append(key)
        receipt["in_flight"] = None
        _checkpoint(log, receipt)
    receipt.update(status="complete", valid=True, finished_at=now())
    _checkpoint(log, receipt)
    return receipt
