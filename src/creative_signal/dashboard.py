"""Build one offline HTML file from a validated batch and its review."""

import base64
import hashlib
import json
from pathlib import Path


def _snapshot(brand, batch, report):
    # Only reviewed drafts and their eligible peers can enter the file. A peer
    # from another location may explain a comparison, never a local matrix cell.
    units = {u["revision_id"]: u for u in batch["units"]}
    covered = set()
    included = set()
    for result in report["results"]:
        draft = units[result["revision_id"]]
        covered.add(draft["revision_id"])
        for comparison in result["comparisons"]:
            peer = units[comparison["revision_id"]]
            included.add(peer["revision_id"])
            if draft["location_id"] == peer["location_id"]:
                covered.add(peer["revision_id"])

    from copy import deepcopy
    from .vision_audit import audit_unit

    report = deepcopy(report)
    for result in report["results"]:
        for pair in result["comparisons"]:
            if pair["revision_id"] not in covered:
                detail = pair["diagnosis"]
                pair["diagnosis"] = {k: detail[k] for k in ("reason", "action")}
    items = []
    for key, unit in units.items():
        if key not in covered and key not in included:
            continue
        fields = ("revision_id", "location_id", "status", "format")
        item = {k: unit[k] for k in fields}
        item["local"] = key in covered
        item["copy"] = {k: unit["copy"][k] for k in ("headline", "primary", "cta")}
        if item["local"]:
            item["audit"] = audit_unit(unit, brand["policy"]["minimum_confidence"])
            fields = (
                "concept_id",
                "execution_id",
                "placement",
                "completeness",
                "intent",
                "vision",
            )
            item.update({k: unit[k] for k in fields})
            item["copy"]["host"] = unit["copy"]["host"]
            item["parts"] = [
                {k: v for k, v in p.items() if k not in ("sha256", "dhash64")}
                for p in unit["parts"]
            ]
            item["expected_host"] = brand["locations"][unit["location_id"]]["host"]
            item["spec"] = brand["placements"][unit["placement"]]
        items.append(item)
    return {
        "brand": brand["brand_name"],
        "workspace": brand["workspace_id"],
        "demo": batch["workspace_id"] == "demo",
        "minimum": brand["policy"]["minimum_confidence"],
        "units": items,
        "report": report,
    }


def _previews(data, batch, paths):
    # A preview is opt-in at export, never pulled from a network location.
    from PIL import Image, ImageOps

    from .shapes import eight_bits
    from io import BytesIO
    from .review import check, picture_problem, refuse

    drafts = {
        u["revision_id"]: u
        for u in batch["units"]
        if u["status"] == "draft" and u["checks"]["rights"] == "documented"
    }
    targets = {}
    for item in data["units"]:
        source = drafts.get(item["revision_id"])
        if source:
            for row, raw in zip(item["parts"], source["parts"]):
                if raw["media"] == "image" and raw["sha256"]:
                    targets.setdefault(raw["sha256"], []).append(row)
    check(len(paths) <= 100, "Give up to 100 pictures.")
    done, refused = set(), []
    for place, path in enumerate(paths, 1):
        check(
            path.is_file() and path.stat().st_size <= 25_000_000,
            f"Picture {place} is over 25 MB or isn't a file.",
        )
        raw = path.read_bytes()
        key = hashlib.sha256(raw).hexdigest()
        if key not in targets:
            why = picture_problem(key, batch["units"], "This page shows drafts.")
            refused.append(f"Picture {place}: {why}")
        if key in done or refused:
            continue
        done.add(key)
        with Image.open(BytesIO(raw), formats=("PNG", "JPEG", "WEBP")) as img:
            check(
                img.width * img.height <= 40_000_000
                and not getattr(img, "is_animated", False),
                f"Picture {place} is animated or has over 40 million pixels.",
            )
            pixels = eight_bits(ImageOps.exif_transpose(img)).convert("RGB")
            pixels.thumbnail((540, 720))
            pixels.info.clear()
            buf = BytesIO()
            pixels.save(buf, "JPEG", quality=84)
            for row in targets[key]:
                row["preview"] = base64.b64encode(buf.getvalue()).decode("ascii")
    refuse(refused)


def render(brand, batch, report, previews=(), *, advice=None, editor=False) -> str:
    """Embed data as inert JSON. No input is interpolated into executable code.

    `editor` adds the draft editor, which is in development. Only it shows `advice`.
    """
    template = Path(__file__).with_name("dashboard.html").read_text(encoding="utf8")
    from .board import _attach_advice
    from .design import editor_config, editor_template, shown_labels

    template = editor_template(template, editor)
    for tag in ("style", "script"):
        content = template.split(f"<{tag}>", 1)[1].split(f"</{tag}>", 1)[0]
        digest = base64.b64encode(hashlib.sha256(content.encode()).digest()).decode()
        template = template.replace(f"@{tag}-hash@", digest)

    snapshot = _snapshot(brand, batch, report)
    editable = [u for u in snapshot["units"] if u["local"]]
    tags = {
        u["revision_id"]: {
            axis: label["value"]
            for axis, label in (u["vision"] or {}).get("axes", {}).items()
        }
        for u in editable
    }
    snapshot["labels"] = shown_labels(brand, tags)
    if editor:
        places = {u["location_id"] for u in editable}
        snapshot["design"] = editor_config(brand, places, batch, tags)
        _attach_advice(snapshot["design"], advice)
    if previews:
        _previews(snapshot, batch, previews)
    data = json.dumps(snapshot, allow_nan=False, separators=(",", ":"))
    data = data.replace("<", r"\u003c").replace(">", r"\u003e").replace("&", r"\u0026")
    return template.replace("@snapshot@", data)
