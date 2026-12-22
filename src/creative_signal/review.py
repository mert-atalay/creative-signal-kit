"""Local comparison and conservative preflight on declared metadata. No remote writes."""

import math
import unicodedata
from collections import defaultdict
from datetime import date, datetime, timedelta
from hashlib import sha256

from jsonschema import Draft202012Validator, FormatChecker
from PIL import Image, ImageOps
from .contracts import DISPLAY_LABELS, brand_schema, schemas
from .vision_audit import audit_unit
from .diversity import signature, explain


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def validate(data, schema):
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    error = next(validator.iter_errors(data), None)
    if error:
        raise ValueError(
            "Contract violation ("
            + str(error.validator)
            + "). Check against the generated schema locally."
        )


def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def clean(s):
    return " ".join(unicodedata.normalize("NFKC", s).casefold().split())


def box_ok(b):
    return b[0] < b[2] and b[1] < b[3]


def inside(b, r):
    return b[0] >= r[0] and b[1] >= r[1] and b[2] <= r[2] and b[3] <= r[3]


def fingerprint(path):
    """Read pixels locally without emitting EXIF, paths, faces or network requests."""
    with path.open("rb") as f:
        hasher = sha256()
        for chunk in iter(lambda: f.read(65536), b""):
            hasher.update(chunk)
        f.seek(0)
        with Image.open(f, formats=("PNG", "JPEG", "WEBP")) as im:
            check(
                not getattr(im, "is_animated", False)
                and im.width * im.height <= 40_000_000,
                "Expected a single image under the pixel limit",
            )
            fixed = ImageOps.exif_transpose(im)
            small = fixed.convert("L").resize((9, 8), Image.Resampling.LANCZOS)
            bits = sum(
                (small.getpixel((x, y)) > small.getpixel((x + 1, y))) << (8 * y + x)
                for y in range(8)
                for x in range(8)
            )
            return dict(
                sha256=hasher.hexdigest(),
                dhash64=format(bits, "016x"),
                width=fixed.width,
                height=fixed.height,
            )


def policy(brand):
    validate(brand, brand_schema())
    for field, source in DISPLAY_LABELS.items():
        labels = brand.get(field, {})
        check(labels.keys() <= set(brand[source]), f"Unknown ID in {field}")
        check(
            all(t.isprintable() and t.strip() == t for t in labels.values()),
            "Use plain, single-line display names",
        )
        names = {unicodedata.normalize("NFC", labels.get(k, k)) for k in brand[source]}
        check(len(names) == len(brand[source]), f"Use distinct names in {field}")
    for p in brand["placements"].values():
        check(box_ok(p["safe_rect"]), "Invalid safe rectangle")
    for v in brand["claims"].values():
        check(
            set(v["locations"]) <= set(brand["locations"]),
            "Claim outside location list",
        )


def timing(x, part, required=False):
    a, b = x["start_ms"], x["end_ms"]
    if a is None and b is None:
        check(not required, "Expected a video interval")
    else:
        check(
            part
            and part["media"] == "video"
            and a is not None
            and b is not None
            and a < b <= part["duration_ms"],
            "Bad interval",
        )


def verify_unit(u, now):
    parts = {p["part"]: p for p in u["parts"]}
    check(
        [p["part"] for p in u["parts"]] == list(range(1, len(u["parts"]) + 1)),
        "Parts must be numbered in sequence",
    )
    if u["format"] == "carousel":
        check(len(parts) >= 2, "Carousel must have multiple parts")
    else:
        check(
            len(parts) == 1
            and parts[1]["media"] == ("image" if u["format"] == "static" else "video"),
            "Media type disagrees with format",
        )
    if u["status"] == "recent":
        check(u["last_delivery"] is not None, "Recent needs a delivery date")
    if u["last_delivery"]:
        check(date.fromisoformat(u["last_delivery"]) <= now.date(), "Future delivery")
    check(
        u["parent_revision_id"] != u["revision_id"], "Revision cannot be its own parent"
    )
    for p in parts.values():
        check((p["duration_ms"] is None) == (p["media"] == "image"), "Invalid duration")
        for r in p["regions"]:
            check(box_ok(r["box"]), "Empty or reversed region")
            timing(r, p)
    for v in u["vectors"].values():
        if v:
            check(math.hypot(*v["values"]) > 0, "Zero vector")
    vision = u["vision"]
    if not vision:
        return
    check(ts(vision["observed_at"]) <= now, "Future observation")
    anchors = {}
    for e in vision["evidence"]:
        check(e["id"] not in anchors, "Evidence IDs must be unique")
        anchors[e["id"]] = e
        p = parts.get(e["part"])
        check(e["part"] is None or p, "Unknown evidence part")
        local = e["source"] in ("pixels", "ocr", "speech", "sound")
        check(bool(p) == local, "Evidence has wrong scope")
        if e["box"] is not None:
            check(
                e["source"] in ("pixels", "ocr") and box_ok(e["box"]),
                "Invalid evidence bounds",
            )
        if e["source"] in ("speech", "sound"):
            check(p["media"] == "video", "No track on image")
        timing(e, p, bool(p and p["media"] == "video"))

    def verify_tags(tags, seg=None):
        for x in tags.values():
            evidence = x["evidence_ids"]
            if x["value"] in ["unclear", "inapplicable"]:
                check(x["confidence"] is None, "Do not rate abstentions")
            else:
                check(evidence and x["confidence"] is not None, "Unsubstantiated tag")
            for k in evidence:
                e = anchors.get(k)
                check(e is not None, "Missing evidence")
                if seg:
                    check(
                        e["part"] == seg["part"] and e["source"] in ("pixels", "ocr"),
                        "Frame tags require visible evidence in that part",
                    )
                    if seg["start_ms"] is not None:
                        check(
                            seg["start_ms"]
                            <= e["start_ms"]
                            < e["end_ms"]
                            <= seg["end_ms"],
                            "Evidence outside segment",
                        )

    last = {}
    prev = 0
    for seg in vision["segments"]:
        n = seg["part"]
        p = parts.get(n)
        check(p and n >= prev, "Unknown or unordered segment")
        prev = n
        timing(seg, p, p["media"] == "video")
        check(
            n not in last or (p["media"] == "video" and last[n] <= seg["start_ms"]),
            "Duplicate or overlapping segments",
        )
        last[n] = seg["end_ms"]
        verify_tags(seg["tags"], seg)
    if u["completeness"] == "full":
        check(set(last) == set(parts), "Missing card analysis")
    else:
        check(
            all(
                x["value"] in ["unclear", "inapplicable"]
                for x in vision["axes"].values()
            ),
            "Partial media cannot support whole-unit labels",
        )
    verify_tags(vision["axes"])


def current(batch, brand):
    inv = batch["inventory"]
    if not (inv["captured_at"] and inv["complete"] and inv["scope_verified"]):
        return False
    elapsed = ts(batch["as_of"]) - ts(inv["captured_at"])
    return (
        timedelta(0)
        <= elapsed
        <= timedelta(hours=brand["policy"]["max_snapshot_age_hours"])
    )


def candidate(a, b, batch, brand, ready):
    if a["revision_id"] == b["revision_id"] or b["status"] == "archived":
        return False
    day = ts(batch["as_of"]).date()
    if a["location_id"] != b["location_id"]:
        if not any(
            set(x["locations"]) == {a["location_id"], b["location_id"]}
            and date.fromisoformat(x["valid_from"])
            <= day
            <= date.fromisoformat(x["valid_to"])
            for x in batch["overlaps"]
        ):
            return False
    if b["status"] == "draft":
        return True
    if not ready:
        return False
    return (
        b["status"] == "active"
        or (day - date.fromisoformat(b["last_delivery"])).days
        < brand["policy"]["recent_days"]
    )


def cosine(x, y):
    if not x or not y or x["space"] != y["space"]:
        return None
    a, b = x["values"], y["values"]
    check(len(a) == len(b), "Dimension mismatch within one vector space")
    return sum(i * j for i, j in zip(a, b)) / (math.hypot(*a) * math.hypot(*b))


def compare(a, b, policy, *, signatures=None):
    scores = {k: cosine(v, b["vectors"][k]) for k, v in a["vectors"].items()}
    spaces = policy.get("similarity_spaces", {})
    for channel, expected in spaces.items():
        if (a["vectors"][channel] or {}).get("space") != expected:
            scores[channel] = None
    hits = [
        k
        for k, s in scores.items()
        if s is not None and s >= policy["similarity_candidates"][k]
    ]
    files = lambda u: [p["sha256"] for p in u["parts"]]
    f, g = files(a), files(b)
    shared = bool((set(f) & set(g)) - {None})
    same = bool(all(f) and f == g)
    same_text = all(
        clean(a["copy"][k]) == clean(b["copy"][k])
        for k in ("primary", "headline", "cta")
    )
    # Uniform fingerprints can be identical for very different flat images.
    flat = {None, "0" * 16, "f" * 16}
    dist = min(
        (
            (int(x["dhash64"], 16) ^ int(y["dhash64"], 16)).bit_count()
            for x in a["parts"]
            for y in b["parts"]
            if x["dhash64"] not in flat and y["dhash64"] not in flat
        ),
        default=None,
    )
    close = dist is not None and dist <= policy["hash_distance"]
    kind = "below_screen"
    if same and same_text and a["copy"]["host"] == b["copy"]["host"]:
        kind = "same_art_and_copy"
    elif shared:
        kind = "shared_asset"
    elif same_text or "message" in hits:
        kind = "repeated_message"
    elif close or hits:
        kind = "review_similarity"
    elif any(x is None for x in scores.values()):
        kind = "incomplete"
    paired = (
        all(
            u["completeness"] == "full" and u["vision"] and u["format"] == "static"
            for u in [a, b]
        )
        and all(a["intent"][key] == b["intent"][key] for key in ("objective", "need"))
        and a["checks"] == b["checks"]
        and a["experiment"] == "hook_test"
        and a["parent_revision_id"] == b["revision_id"]
        and a["concept_id"] == b["concept_id"]
        and a["location_id"] == b["location_id"]
        and a["placement"] == b["placement"]
        and same
        and clean(a["copy"]["headline"]) != clean(b["copy"]["headline"])
        and all(
            a["copy"][k] == b["copy"][k]
            for k in ("primary", "cta", "host", "claim_refs")
        )
    )
    if paired:
        kind = "declared_headline_test"
    elif (
        a["experiment"] == "visual_test"
        and a["parent_revision_id"] == b["revision_id"]
        and all(
            u["completeness"] == "full" and u["vision"] and u["format"] == "static"
            for u in (a, b)
        )
        and all(
            a[k] == b[k]
            for k in ("concept_id", "copy", "checks", "location_id", "placement")
        )
        and all(a["intent"][k] == b["intent"][k] for k in ("need", "objective"))
        and all(f + g)
        and not same
        and dist != 0
        and (
            scores["visual"] is None
            or not math.isclose(scores["visual"], 1.0, abs_tol=1e-10, rel_tol=0)
        )
    ):
        kind = "declared_visual_test"
    result = {
        "revision_id": b["revision_id"],
        "relationship": kind,
        "shared_asset": shared,
        "same_copy": same_text,
        "min_dhash_distance": dist,
        "threshold_hits": hits,
        "scores": {k: None if s is None else round(s, 5) for k, s in scores.items()},
    }
    result["diagnosis"] = explain(a, b, result, policy, signatures)
    return result


def findings(u, brand, batch, ready, peers):
    verdict = []
    c = u["copy"]
    location = brand["locations"][u["location_id"]]

    def add(level, code, action):
        verdict.append(dict(level=level, code=code, action=action))

    if any(
        not p["regions"] or not any(x["kind"] == "logo" for x in p["regions"])
        for p in u["parts"]
    ):
        add(
            "Refine",
            "logo_bounds",
            "Locate the required mark before judging its placement.",
        )
    if not ready:
        add(
            "Refine",
            "inventory",
            "Verify local inventory. Only batch comparisons are available.",
        )
    if u["completeness"] != "full":
        add(
            "Refine",
            "partial",
            "Supply a complete unit or resolve the served combination.",
        )
    if c["host"] != location["host"]:
        add(
            "Hold",
            "destination",
            "Use the approved destination host for this location.",
        )
    if c["cta"] not in brand["allowed_ctas"]:
        add("Hold", "cta", "Select an approved call to action.")
    if any(
        clean(s) in clean(c[k])
        for k in ("primary", "headline", "cta")
        for s in brand["forbidden_terms"]
    ):
        add("Hold", "copy", "Remove the disallowed expression from the supplied copy.")
    if u["checks"]["mark"] != location["mark"]:
        add(
            "Hold" if u["checks"]["mark"] else "Refine",
            "brand",
            "Check the source artwork against the location lockup.",
        )
    for k, expected, bad in [
        ("rights", "documented", "restricted"),
        ("claim_review", "confirmed", "rejected"),
    ]:
        if u["checks"][k] != expected:
            add(
                "Hold" if u["checks"][k] == bad else "Refine",
                k,
                "Request evidence or replace the restricted material.",
            )
    for key in c["claim_refs"]:
        claim = brand["claims"].get(key)
        if (
            not claim
            or u["location_id"] not in claim["locations"]
            or claim["expires"] < batch["as_of"][:10]
        ):
            add(
                "Hold",
                "claim_scope",
                "Obtain current evidence for this location or remove the claim.",
            )
    spec = brand["placements"][u["placement"]]
    for p in u["parts"]:
        ref = "Part " + str(p["part"]) + ". "
        if not p["sha256"]:
            add("Refine", "unknown_file", ref + "Verify the file hash.")
        if any(p[k] != spec[k] for k in ("width", "height")):
            add("Hold", "size", ref + "Export at the configured dimensions.")
        if not p["regions"]:
            add(
                "Refine",
                "no_regions",
                ref + "Check key elements in the placement preview.",
            )
        for r in p["regions"]:
            if not inside(r["box"], spec["safe_rect"]):
                add(
                    "Hold" if r["source"] in ["human", "layer"] else "Refine",
                    "safe_rect",
                    ref
                    + "Check "
                    + r["kind"]
                    + " against the configured safe rectangle.",
                )
    v = u["vision"]
    if not v:
        add("Refine", "missing_tags", "Add evidence before comparing concepts.")
    else:
        audit = audit_unit(u, brand["policy"]["minimum_confidence"])
        if any(part["gaps_ms"] for part in audit["coverage"]):
            add(
                "Refine",
                "timeline_gap",
                "Inspect unannotated intervals in the original video.",
            )
        if any(
            k
            not in {
                "unclear",
                "inapplicable",
                "low_confidence",
                "partial_creative",
                "annotation_gap",
            }
            for k in audit["issue_counts"]
        ):
            add(
                "Refine",
                "vision_evidence",
                "Check the source of unsupported labels in the portfolio.",
            )
        if audit["eligible_axes"].get("need") != u["intent"]["need"]:
            add(
                "Refine",
                "intent",
                "Check whether the observed benefit answers the brief.",
            )
        if any(
            seg["eligible_tags"].get("brand_mark") != "clear"
            for seg in audit["segments"]
        ):
            add(
                "Refine",
                "mark_visibility",
                "Verify mark visibility in the actual placement.",
            )
    if any(p["media"] == "video" for p in u["parts"]):
        add(
            "Refine",
            "video_review",
            "Check timing, audio and the complete clip manually.",
        )
    for peer in peers:
        label = peer["relationship"]
        if label not in [
            "below_screen",
            "declared_headline_test",
            "declared_visual_test",
        ]:
            guidance = {
                "incomplete": "Supply comparable inputs before judging novelty.",
                "repeated_message": "Try a different reason to care or show a different proof.",
                "same_art_and_copy": "Check if both exports are needed for the same placement.",
                "shared_asset": peer["diagnosis"]["action"],
                "review_similarity": "Check the matching feature before changing the design.",
            }
            add(
                "Refine",
                label,
                "Compare with " + peer["revision_id"] + ". " + guidance[label],
            )
    if u["experiment"] == "visual_test" and not any(
        p["relationship"] == "declared_visual_test" for p in peers
    ):
        add(
            "Refine",
            "control",
            "Check the matched still and confirm only the artwork changed.",
        )
    if u["experiment"] == "hook_test" and not any(
        p["relationship"] == "declared_headline_test" for p in peers
    ):
        add(
            "Refine",
            "control",
            "Confirm the matched control and the single changed headline.",
        )
    return verdict


def validate_inventory(brand, tax, batch):
    policy(brand)
    validate(batch, schemas(brand, tax)["batch"])
    now = ts(batch["as_of"])
    units = batch["units"]
    ready = current(batch, brand)
    check(
        batch["workspace_id"] == "demo"
        or not any((u["vision"] or {}).get("source") == "synthetic" for u in units),
        "Keep synthetic observations in a separate demo workspace",
    )
    check(len({u["revision_id"] for u in units}) == len(units), "Duplicate revision")
    check(
        all(o["valid_from"] <= o["valid_to"] for o in batch["overlaps"]),
        "Invalid overlap window",
    )
    assets = {}
    by_digest = {}
    executions = {}
    for u in units:
        verify_unit(u, now)
        check(
            executions.setdefault(u["execution_id"], u["concept_id"])
            == u["concept_id"],
            "Execution has conflicting concepts",
        )
        for p in u["parts"]:
            sig = tuple(
                p[k]
                for k in (
                    "media",
                    "sha256",
                    "width",
                    "height",
                    "duration_ms",
                    "dhash64",
                )
            )
            if p["sha256"]:
                check(
                    by_digest.setdefault(p["sha256"], sig) == sig,
                    "One digest has incompatible file metadata",
                )
            check(
                assets.setdefault(p["asset_id"], sig) == sig, "File identity conflict"
            )
    return now, units, ready


def review(brand, tax, batch, *, workspace=None):
    now, units, ready = validate_inventory(brand, tax, batch)
    signatures = {
        u["revision_id"]: signature(u, brand["policy"]["minimum_confidence"])
        for u in units
    }
    coverage = defaultdict(set)
    results = []
    for a in units:
        if a["status"] != "draft":
            continue
        eligible = [b for b in units if candidate(a, b, batch, brand, ready)]
        for b in eligible + [a]:
            if b["location_id"] != a["location_id"]:
                continue
            angle = signatures[b["revision_id"]].get("angle", "unclear")
            coverage[b["location_id"], b["status"], angle, b["format"]].add(
                b["concept_id"]
            )
        peers = [
            compare(a, b, brand["policy"], signatures=signatures) for b in eligible
        ]
        issues = findings(a, brand, batch, ready, peers)
        checks = []
        if workspace:
            from .workspace import matching_guidance

            extra, checks = matching_guidance(
                *workspace, a, brand["policy"]["minimum_confidence"], brand=brand
            )
            issues.extend(extra)
        grade = (
            "Hold"
            if any(i["level"] == "Hold" for i in issues)
            else "Refine"
            if issues
            else "Ready"
        )
        for finding in issues:
            stable = [
                batch["workspace_id"],
                brand["version"],
                tax["version"],
                a["revision_id"],
                finding["code"],
                finding["action"],
            ]
            finding["finding_id"] = (
                "flag-" + sha256("\n".join(stable).encode()).hexdigest()[:20]
            )
        issues = list({x["finding_id"]: x for x in issues}.values())
        results.append(
            {
                "revision_id": a["revision_id"],
                "grade": grade,
                "issues": issues,
                "comparisons": peers,
                **({"human_checks": checks} if checks else {}),
            }
        )
    check(results, "No drafts")
    return dict(
        as_of=batch["as_of"],
        policy_version=brand["version"],
        taxonomy_version=tax["version"],
        inventory="scoped" if ready else "batch_only",
        meaning="For internal review only. No platform scoring or publishing.",
        coverage=[
            dict(
                location_id=k[0], status=k[1], angle=k[2], format=k[3], concepts=len(v)
            )
            for k, v in sorted(coverage.items())
        ],
        results=results,
    )
