"""Local first review and an explicit, file-bound delivery confirmation."""

import copy
import csv
import hashlib
import io
import json
import os
import shutil
import tempfile
from collections import defaultdict
from datetime import date
from importlib.util import find_spec
from pathlib import Path

from . import __version__
from .board import board, snapshot
from .contracts import ROOT
from .dashboard import render
from .intake import now, prepare, save
from .metrics import SCOPE, _read, _totals, group_fields
from .review import check, review, validate_inventory


def _json(value):
    return json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"


def _folder(path, files):
    """Never replace an existing export or leave an apparently complete partial one."""
    path.mkdir(mode=0o700, parents=True, exist_ok=False)
    created = []
    try:
        for name, text in files.items():
            save(path / name, text)
            created.append(path / name)
    except Exception:
        for saved in created:
            saved.unlink(missing_ok=True)
        if not any(path.iterdir()):
            path.rmdir()
        raise


def _ask(label):
    try:
        return input(label + " ").strip()
    except EOFError:
        raise ValueError(
            "Use an interactive terminal or supply a completed brief and preview choice."
        ) from None


def first_ad(brand, tax, spec, image, output, preview, workspace=None, *, hints=None):
    check(spec, "Use --workspace or supply --brief with your brand settings.")
    check(
        isinstance(spec, dict)
        and isinstance(spec.get("copy"), dict)
        and isinstance(spec.get("checks"), dict)
        and all(isinstance(spec["copy"].get(k), str) for k in ("primary", "headline")),
        "Use a complete brief like examples/brief.json.",
    )
    check(image.is_file(), "Choose a local PNG, JPEG or WebP file.")
    check(image.suffix.lower() != ".mp4", "Use prepare for video or carousel ads.")
    spec = copy.deepcopy(spec)
    for key, label in (("headline", "Headline"), ("primary", "Post copy")):
        if spec["copy"][key].startswith("[Replace with"):
            spec["copy"][key] = _ask(label)
            check(spec["copy"][key], "Enter real copy for both fields.")
            spec["checks"]["claim_review"] = "needs_review"
    restricted = spec["checks"]["rights"] == "restricted"
    if preview is None:
        preview = not restricted and _ask(
            "Do you have documented rights for this exact file and permission to "
            "include a local thumbnail in this report? [y/N]"
        ).lower() in {"y", "yes"}
    if preview:
        check(not restricted, "Restricted media cannot be previewed.")
        spec["checks"]["rights"] = "documented"
    batch = prepare(brand, tax, spec, [image])
    report = review(brand, tax, batch, workspace=workspace)
    html = render(
        brand,
        batch,
        report,
        [image] if preview else [],
        advice=hints(batch) if hints else None,
    )
    _folder(output, {"draft.json": _json(batch), "review.html": html})
    return {
        "files": ["review.html", "draft.json"],
        "revision": spec["revision_id"],
        "market": spec["location_id"],
        "local_preview": preview,
        "next": "Open review.html to see what to fix. Once the ad has results, use draft.json in Import results and run match.",
        "network": False,
    }


def _csv(rows, timezone):
    out = io.StringIO(newline="")
    writer = csv.DictWriter(out, fieldnames=[*rows[0], "timezone"], lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({**row, "timezone": timezone})
    return out.getvalue()


def _labels(units):
    """Numbers don't show whether an ad has labels, so say it before anything is saved."""
    done = sum(bool(u["vision"]) for u in units)
    text = f"{done} of {len(units)} ads have labels."
    if done < len(units):
        text += (
            " Without labels you can only compare numbers. To add them, see"
            " docs/vision.md. Then match the labelled file into a new folder."
        )
    return text


def match_delivery(
    brand,
    tax,
    batch,
    source,
    output,
    *,
    status,
    confirm=None,
    previews=(),
    preferences=None,
    hints=None,
):
    """Review a single scope. Bind the confirmation to the exact inputs and outcome."""
    stamp = now()
    check(
        status in {"archived", "recent", "active"},
        "Choose the verified status of these ads.",
    )
    _, units, _ = validate_inventory(brand, tax, batch)
    try:
        raw, duplicates, timezone = _read(source, batch["workspace_id"])
    except (csv.Error, UnicodeError):
        raise ValueError(
            "Invalid CSV. See docs/analytics.md for the delivery fields."
        ) from None
    rows = list(raw)
    check(
        len({tuple(r[k] for k in SCOPE) for r in rows}) == 1,
        "Use one platform, account, currency, objective, attribution policy and cutoff at a time.",
    )
    scope = {k: rows[0][k] for k in SCOPE}
    check(scope["data_through"] <= stamp[:10], "Choose a completed reporting cutoff.")
    by_id = {u["revision_id"]: u for u in units}
    bound = {}
    matched, excluded = [], []
    uses = defaultdict(list)
    for r in rows:
        rev, use = r["revision_id"], r["usage_id"]
        check(
            bound.setdefault(use, rev) == rev,
            "One use points to multiple revisions. Split the uses.",
        )
        u = by_id.get(rev)
        if u is None or u["completeness"] != "full":
            excluded.append(r)
            continue
        check(
            u["intent"]["objective"] == r["objective"],
            "Objective differs from the brief. Check the use and version before matching.",
        )
        check(
            u["status"] == "draft",
            "Match drafts only. Use board for existing delivery history.",
        )
        check(
            all(p["sha256"] for p in u["parts"]),
            "Bind each part to its actual media before matching.",
        )
        check(
            not any(
                v.startswith("[Replace with")
                for v in (u["copy"]["primary"], u["copy"]["headline"])
            ),
            "Replace placeholder copy and prepare the actual export first.",
        )
        uses[(rev, use)].append(r["day"])
        matched.append(r)
    plan = {
        "workspace": batch["workspace_id"],
        "scope": scope,
        "timezone": timezone,
        "status": status,
        "repeated_rows_ignored": duplicates,
        "matched_rows": len(matched),
        "matched_spend": _totals(matched)["spend"] if matched else "0",
        "excluded_rows": len(excluded),
        "excluded_spend": _totals(excluded)["spend"] if excluded else "0",
        "excluded_versions": sorted(
            {r["revision_id"] or "(unmapped)" for r in excluded}
        ),
        "uses": [],
    }
    groups = {r["usage_id"]: group_fields(r) for r in matched}
    last = {}
    for (rev, use), days in sorted(uses.items()):
        u = by_id[rev]
        last[rev] = max(last.get(rev, date.min), max(days))
        plan["uses"].append(
            {
                "usage_id": use,
                **groups[use],
                "revision_id": rev,
                "market": u["location_id"],
                "placement": u["placement"],
                "headline": u["copy"]["headline"],
                "first_day": str(min(days)),
                "last_day": str(max(days)),
                "days": len(days),
            }
        )
    if not matched:
        check(not confirm, "No eligible matches to confirm.")
        return {
            **plan,
            "valid": False,
            "saved": False,
            "next": "No results belong to these ads. Use the same version name (revision_id) in the CSV and in the draft.",
        }
    labels = _labels([by_id[rev] for rev in last])
    data = _csv(matched, timezone)
    # No confirmation can be reused if the file contents, rules, or joins change.
    digest = hashlib.sha256(
        _json(
            [
                brand,
                tax,
                batch,
                plan,
                data,
                _csv(excluded, timezone) if excluded else "",
            ]
        ).encode()
    ).hexdigest()[:16]
    verified = copy.deepcopy(batch)
    verified.update(
        as_of=stamp,
        overlaps=[],
        inventory={"complete": False, "scope_verified": False, "captured_at": None},
    )
    verified["units"] = [u for u in verified["units"] if u["revision_id"] in last]
    for u in verified["units"]:
        u.update(status=status, last_delivery=str(last[u["revision_id"]]))
    # The board reads the same normalized rows the operator reviewed, never a
    # second read of a mutable source file. The original draft remains a draft.
    with tempfile.TemporaryDirectory() as directory:
        scoped = Path(directory) / "delivery.csv"
        save(scoped, data)
        # Name a picture that can't be shown now, not after the confirmation.
        snapshot(brand, tax, verified, scoped, previews, known=units)
    if not confirm:
        return {
            **plan,
            "saved": False,
            "labels": labels,
            "confirmation": digest,
            "next": "Nothing is saved yet. Check the ads, market, dates, spend and status in "
            f"your ad account. If they're right, run the same command again with --confirm {digest}. "
            "Excluded rows stay out.",
        }
    check(
        confirm == digest,
        "Inputs changed or confirmation does not match. Preview the mapping again.",
    )
    with tempfile.TemporaryDirectory() as directory:
        scoped = Path(directory) / "delivery.csv"
        save(scoped, data)
        html = board(
            brand,
            tax,
            verified,
            scoped,
            previews,
            preferences=preferences,
            advice=hints(verified) if hints else None,
        )
    receipt = {
        **plan,
        "confirmed_at": stamp,
        "confirmation": digest,
        "method": "operator confirmation",
        "inventory_complete": False,
        "approval": False,
    }
    _folder(
        output,
        {
            "verified-batch.json": _json(verified),
            "delivery.csv": data,
            "receipt.json": _json(receipt),
            "board.html": html,
        },
    )
    return {
        "saved": True,
        "verified_versions": len(last),
        "matched_rows": len(matched),
        "matched_spend": _totals(matched)["spend"] if matched else "0",
        "excluded_rows": len(excluded),
        "labels": labels,
        "next": "Open board.html and compare the totals with your ad account.",
        "network": False,
        "approval": False,
    }


def readiness(cfg=None):
    flags = {}
    for name, keys in {
        "gemini": ("GEMINI_API_KEY",),
        "meta": ("META_ACCESS_TOKEN", "META_AD_ID", "META_API_VERSION"),
        "meta_archive": ("META_ARCHIVE_TOKEN", "META_ARCHIVE_PAGE_ID"),
        "canva_upload": ("CANVA_ACCESS_TOKEN",),
    }.items():
        missing = [k for k in keys if not os.environ.get(k, "").strip()]
        flags[name] = {
            "missing": missing,
            "state": "setup needed" if missing else "present, access untested",
        }
    return {
        "version": __version__,
        "network": False,
        "workspace": "validated" if cfg else "none selected",
        "demo": all(
            (ROOT / "examples" / file).is_file()
            for file in (
                "index.html",
                "flow.html",
                "portfolio.html",
                "thresholds.html",
                "watch/index.html",
                "labels.html",
                "capture.html",
                "board.html",
                "demo.html",
                "context/index.html",
                "learning/index.html",
                "start.html",
            )
        ),
        "local": {
            "reviews": "available",
            "history": "SQLite",
            "warehouse": "CSV + inventory file",
            "figma_plugin_files": all(
                (ROOT / "integrations/figma" / f).is_file()
                for f in ("manifest.json", "code.js", "ui.html")
            ),
            "pptx_dependency": find_spec("pptx") is not None,
            "video_probe": bool(shutil.which("ffprobe")),
        },
        "optional_settings": flags,
        "next": "See docs/setup.md. This check never tests remote access or displays key values.",
    }
