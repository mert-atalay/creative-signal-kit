"""An offline inventory of every supplied revision, including work without delivery."""

import base64
import hashlib
import json
from itertools import combinations
from pathlib import Path

from .board import _attach_advice, _covers
from .design import editor_config, editor_template
from .diversity import signature
from .review import candidate, compare, validate_inventory
from .vision_audit import audit_unit


def _rank(pair):
    """Stable browsing order only. Neither a prediction nor a new threshold."""
    d = pair["diagnosis"]
    return (
        not d["pattern"].startswith("controlled_"),
        not d["same_ordered_media"],
        not pair["shared_asset"],
        not pair["same_copy"],
        -len(pair["threshold_hits"]),
        -sum(len(v["same"]) for v in d["lenses"].values()),
        pair["revision_id"],
    )


def _nearest(units, batch, brand, ready, signals):
    # Keep only a handful of comparisons in the portable HTML. No raw vectors.
    nearest = {u["revision_id"]: [] for u in units}
    counts = dict.fromkeys(nearest, 0)
    for a, b in combinations(units, 2):
        if not (
            candidate(a, b, batch, brand, ready)
            and candidate(b, a, batch, brand, ready)
        ):
            continue
        # Check the declared child against its control regardless of input order.
        if b["parent_revision_id"] == a["revision_id"]:
            a, b = b, a
        pair = compare(a, b, brand["policy"], signatures=signals)
        for left, right in ((a, b), (b, a)):
            key = left["revision_id"]
            counts[key] += 1
            record = dict(pair, revision_id=right["revision_id"], reverse=left is b)
            nearest[key] = sorted([*nearest[key], record], key=_rank)[:4]
    return nearest, counts


def portfolio(brand, tax, batch):
    _, units, ready = validate_inventory(brand, tax, batch)
    policy = brand["policy"]
    floor = policy["minimum_confidence"]
    rows = {}
    signals = {}
    for unit in units:
        key = unit["revision_id"]
        vision = unit["vision"]
        audit = audit_unit(unit, floor)
        features = signature(unit, floor)
        signals[key] = features
        tags = audit["eligible_axes"]
        opening = (
            next(
                (
                    s["eligible_tags"]
                    for s in audit["segments"]
                    if s["part"] == 1 and s["start_ms"] in (0, None)
                ),
                {},
            )
            if unit["completeness"] == "full"
            else {}
        )
        issues = audit["issue_counts"]
        reasons = set(issues) - {"unclear", "inapplicable"}
        needs_check = bool(
            reasons
            or "need" not in tags
            or "messaging_theme" not in tags
            or any(not s["eligible_tags"] for s in audit["segments"])
            or any(c["gaps_ms"] for c in audit["coverage"])
            or (vision and tags.get("need") != unit["intent"]["need"])
        )
        rows[key] = {
            "headline": unit["copy"]["headline"],
            "copy": unit["copy"]["primary"],
            "cta": unit["copy"]["cta"],
            "format": unit["format"],
            "placement": unit["placement"],
            "location": unit["location_id"],
            "status": unit["status"],
            "parts": len(unit["parts"]),
            "objective": unit["intent"]["objective"],
            "intended_need": unit["intent"]["need"],
            "concept": unit["concept_id"],
            "execution": unit["execution_id"],
            "parent": unit["parent_revision_id"],
            "experiment": unit["experiment"],
            "completeness": unit["completeness"],
            "rights": unit["checks"]["rights"],
            "claim_review": unit["checks"]["claim_review"],
            "available_as_peer": candidate(
                {"revision_id": "", "location_id": unit["location_id"]},
                unit,
                batch,
                brand,
                ready,
            ),
            "tag_status": "untagged"
            if not vision
            else "check_evidence"
            if needs_check
            else "tagged",
            "tags": tags,
            "opening": opening,
            "audit": audit,
            "observation": vision,
            "vectors_available": [v for v, vec in unit["vectors"].items() if vec],
        }
    nearest, counts = _nearest(units, batch, brand, ready, signals)
    for key, row in rows.items():
        row["comparisons"] = nearest[key]
        row["eligible_peers"] = counts[key]
    return dict(
        schema="creative-signal/portfolio-v1",
        as_of=batch["as_of"],
        workspace=batch["workspace_id"],
        brand=brand["brand_name"],
        taxonomy=tax["version"],
        brand_version=brand["version"],
        simulated=batch["workspace_id"] == "demo"
        and all((u["vision"] or {}).get("source") == "synthetic" for u in units),
        inventory="verified_at_snapshot" if ready else "draft_comparisons_only",
        needs=brand["needs"],
        themes=brand["themes"],
        theme_labels=brand.get("theme_labels", {}),
        thresholds={
            k: policy[k]
            for k in (
                "minimum_confidence",
                "similarity_candidates",
                "hash_distance",
                "similarity_spaces",
                "recent_days",
            )
            if k in policy
        },
        names=rows,
    )


def render(brand, batch, snapshot, previews=(), *, advice=None):
    # The JSON export stays independent of thumbnail permissions and editing state.
    rows = {k: dict(row) for k, row in snapshot["names"].items()}
    hashes = {
        u["revision_id"]: [
            p["sha256"]
            if p["media"] == "image" and u["checks"]["rights"] == "documented"
            else None
            for p in u["parts"]
        ]
        for u in batch["units"]
    }
    images = _covers(previews, {h for group in hashes.values() for h in group if h})
    for key, row in rows.items():
        row["covers"] = [images.get(h) for h in hashes[key]]
    design = editor_config(
        brand,
        {row["location"] for row in rows.values()},
        batch,
        {k: row["tags"] for k, row in rows.items()},
    )
    _attach_advice(design, advice)
    value = dict(snapshot, names=rows, design=design)
    content = (
        json.dumps(value, allow_nan=False, separators=(",", ":"))
        .replace("<", r"\u003c")
        .replace(">", r"\u003e")
        .replace("&", r"\u0026")
    )
    source = Path(__file__).with_name("portfolio.html").read_text(encoding="utf8")
    source = editor_template(
        source.replace(
            "@logic@",
            Path(__file__).with_name("portfolio.js").read_text(encoding="utf8"),
        )
    )
    for field in ("style", "script"):
        block = source.split("<" + field + ">", 1)[1].split("</" + field + ">", 1)[0]
        digest = base64.b64encode(hashlib.sha256(block.encode()).digest()).decode()
        source = source.replace("@" + field + "@", digest)
    return source.replace("@data@", content)
