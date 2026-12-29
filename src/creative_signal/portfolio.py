"""An offline inventory of every supplied revision, including work without delivery."""

import base64
import hashlib
import json
from itertools import combinations
from pathlib import Path

from . import opening as exposure
from .board import _attach_advice, _covers
from .design import editor_config, editor_template, shown_labels
from .diversity import signature
from .review import candidate, compare, validate_inventory
from .vision_audit import audit_unit, opening_tags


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


def _nearest(units, batch, brand, ready, signals, tracked=None):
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
            peer = right["revision_id"]
            if tracked is not None and frozenset((key, peer)) in tracked["eligible"]:
                for view in ("visual", "message"):
                    score = pair["scores"].get(view)
                    old = tracked["nearest"][key].get(view)
                    if score is not None and (
                        old is None or (-score, peer) < (-old["value"], old["peer"])
                    ):
                        tracked["nearest"][key][view] = dict(peer=peer, value=score)
            nearest[key] = sorted([*nearest[key], record], key=_rank)[:4]
    return nearest, counts


def _first_views(units, batch, brand, tax, ready):
    """Recompute eligibility at this snapshot. Bind durable creative facts only."""

    policy = exposure.binding(
        [batch["workspace_id"], brand["version"], brand["policy"], tax["version"]]
    )

    def materials(u):
        row = u["copy"]
        return dict(
            id=u["revision_id"],
            format=u["format"],
            headline=row["headline"],
            text=row["primary"],
            button=row["cta"],
            cards=row.get("cards", []),
            parts=[
                {k: p.get(k) for k in ("media", "sha256", "duration_ms")}
                for p in u["parts"]
            ],
            placement=u["placement"],
            market=u["location_id"],
            permission=u["checks"]["rights"],
            source=exposure.binding(
                [u["copy"], u["checks"], brand["locations"][u["location_id"]]]
            ),
        )

    jobs = {}
    safe = [
        u
        for u in units
        if u["checks"]["rights"] == "documented"
        and u["completeness"] == "full"
        and u["parts"]
        and all(p.get("sha256") for p in u["parts"])
    ]
    for a, b in combinations(safe, 2):
        if candidate(a, b, batch, brand, ready) and candidate(
            b, a, batch, brand, ready
        ):
            key = a["revision_id"], b["revision_id"]
            jobs[key] = dict(
                left=materials(a),
                right=materials(b),
                code=exposure.binding([policy, key]),
            )
    return jobs


def _project_openings(rows, jobs, openings, *, sound):
    cov = exposure.resolve_set(
        jobs, openings, keys=rows, sound=sound, allow_partial=True
    )
    pairs = {frozenset((x["left"], x["right"])): x for x in cov["pairs"]}
    for key, row in rows.items():
        for match in row["comparisons"]:
            k = match["revision_id"]
            if edge := pairs.get(frozenset((key, k))):
                # Keep the actual evidence side labels. A reversed detail panel cannot
                # re-assign them to different files or mutate the recorded observation.
                match["diversity"] = edge["diversity"]
                match["opening_sides"] = [edge["left"], edge["right"]]
    return cov


def portfolio(brand, tax, batch, *, opening_only=False, openings=None, sound="muted"):

    _, units, ready = validate_inventory(brand, tax, batch)
    if opening_only and openings is not None:
        raise ValueError("Read the openings first, without previous readings.")
    if opening_only or openings is not None:
        jobs = _first_views(units, batch, brand, tax, ready)
        if opening_only:
            return exposure.plan_set(jobs, sound=sound)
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
        opening = opening_tags(unit, audit)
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
    tracked = None
    if openings is not None:
        tracked = dict(
            eligible={frozenset(ids) for ids in jobs}, nearest={k: {} for k in rows}
        )
    nearest, counts = _nearest(units, batch, brand, ready, signals, tracked)
    for key, row in rows.items():
        row["comparisons"] = nearest[key]
        row["eligible_peers"] = counts[key]
    additional = {}
    if openings is not None:
        cov = _project_openings(rows, jobs, openings, sound=sound)
        cov["nearest_by_view"] = tracked["nearest"]
        additional["opening_coverage"] = cov
    return dict(
        **additional,
        schema="creative-signal/portfolio-v1",
        as_of=batch["as_of"],
        workspace=batch["workspace_id"],
        brand=brand["brand_name"],
        taxonomy=tax["version"],
        brand_version=brand["version"],
        simulated=batch["workspace_id"] == "demo"
        or any((u["vision"] or {}).get("source") == "synthetic" for u in units),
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


def render(brand, batch, snapshot, previews=(), *, advice=None, editor=False):
    """`editor` adds the draft editor, which is in development. Only it shows `advice`."""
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
    cleared = {h for group in hashes.values() for h in group if h}
    images = _covers(previews, cleared, batch["units"])
    for key, row in rows.items():
        row["covers"] = [images.get(h) for h in hashes[key]]
    tags = {k: row["tags"] for k, row in rows.items()}
    value = dict(snapshot, names=rows, labels=shown_labels(brand, tags))
    if editor:
        places = {row["location"] for row in rows.values()}
        value["design"] = editor_config(brand, places, batch, tags)
        _attach_advice(value["design"], advice)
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
        ),
        editor,
    )
    for field in ("style", "script"):
        block = source.split("<" + field + ">", 1)[1].split("</" + field + ">", 1)[0]
        digest = base64.b64encode(hashlib.sha256(block.encode()).digest()).decode()
        source = source.replace("@" + field + "@", digest)
    return source.replace("@data@", content)
