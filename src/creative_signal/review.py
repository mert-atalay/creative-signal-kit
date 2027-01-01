"""Local comparison and conservative preflight on declared metadata. No remote writes."""

import math
import unicodedata
from collections import defaultdict
from datetime import date, datetime, timedelta
from hashlib import sha256

from jsonschema import Draft202012Validator, FormatChecker
from PIL import Image, ImageOps
from .contracts import DISPLAY_LABELS, brand_schema, schemas
from .problems import describe, listed
from .vision_audit import audit_unit
from .evidence_basis import card_digest, valid_copy
from .diversity import signature, explain
from .look_alike import plain
from .shapes import eight_bits


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def faults(data, schema, unlisted=()):
    """Yield one plain sentence for each place where the data breaks the schema."""
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    for error in validator.iter_errors(data):
        yield describe(error, data, schema, unlisted)


def validate(data, schema):
    fault = next(faults(data, schema), None)
    if fault:
        raise ValueError(fault)


def picture_problem(digest, units, page=""):
    """Why a page can't show this picture. Give the ad's name, never the file's."""
    uses = [(u, p) for u in units for p in u["parts"] if p["sha256"] == digest]
    if not uses:
        return "It isn't a picture of an ad in this batch. Use the exact file."
    if all(part["media"] != "image" for _, part in uses):
        return "It's a video. Only still pictures are shown."
    cleared = [u for u, _ in uses if u["checks"]["rights"] == "documented"]
    names = list(
        dict.fromkeys(u["revision_id"] for u in cleared or [u for u, _ in uses])
    )
    if not cleared:
        return (
            f"The rights of {listed(names)} aren't documented in this batch. Only a"
            " picture with documented rights is shown."
        )
    return (
        f"{listed(names)} {'isn' if len(names) == 1 else 'aren'}'t on this page. {page}"
    )


def refuse(pictures):
    """Name every picture that has to go at once, so nobody fixes them one by one."""
    first = (
        "Some pictures can't be on this page. Fix the reason, or leave them out of"
        " --previews:"
    )
    check(not pictures, "\n- ".join([first, *pictures]))


def ts(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def clean(s):
    return " ".join(unicodedata.normalize("NFKC", s).casefold().split())


# A phone writes its own apostrophe and dash.
_MARKS = str.maketrans(dict.fromkeys("’‘´`′ʼ", "'") | dict.fromkeys("‐‑–", "-"))


def _flat(text):
    """A text without what can hide a word: case, accents on İ, and signs nobody sees."""
    text = "".join(
        sign
        for sign in unicodedata.normalize("NFKC", text)
        if sign in "\u200c\u200d" or unicodedata.category(sign) != "Cf"
    )
    text = clean(text.translate(_MARKS)).replace("i\u0307", "i")
    return text.replace("ı", "i")


def says(term, text):
    """If a text has this word or phrase, also with an ending: “cure” is in “cures”.

    It has to begin a word, so “cure” isn't in “secure”. Scripts without capital letters
    may put no space between words, so there it can stand anywhere.
    """
    term, text = _flat(term), _flat(text)
    joins = lambda sign: sign.isdigit() or sign.lower() != sign.upper()
    at = text.find(term) if term else -1
    while at >= 0:
        if not at or not (joins(term[0]) and joins(text[at - 1])):
            return True
        at = text.find(term, at + 1)
    return False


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
            small = eight_bits(fixed).convert("L").resize((9, 8), Image.Resampling.LANCZOS)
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


def timing(x, part, place, required=False):
    a, b = x["start_ms"], x["end_ms"]
    if a is None and b is None:
        check(not required, f"{place}: a video needs start_ms and end_ms.")
    else:
        check(
            part
            and part["media"] == "video"
            and a is not None
            and b is not None
            and a < b <= part["duration_ms"],
            f"{place}: start_ms and end_ms should be inside a video."
            " A picture has neither.",
        )


def verify_unit(u, now):
    parts = {p["part"]: p for p in u["parts"]}
    check(
        [p["part"] for p in u["parts"]] == list(range(1, len(u["parts"]) + 1)),
        "Parts must be numbered in sequence",
    )
    check(len(u["copy"].get("cards", [])) <= len(parts), "Too many card headlines.")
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
        for n, r in enumerate(p["regions"], 1):
            check(box_ok(r["box"]), "Empty or reversed region")
            timing(r, p, f"parts {p['part']}, regions {n}")
    for v in u["vectors"].values():
        if v:
            check(math.hypot(*v["values"]) > 0, "Zero vector")
    vision = u["vision"]
    if not vision:
        return
    check(
        vision.get("card_digest") == card_digest(u["copy"].get("cards")),
        "The card headlines changed. Read this ad again.",
    )
    check(ts(vision["observed_at"]) <= now, "Future observation")
    anchors = {}
    for i, e in enumerate(vision["evidence"], 1):
        place, source = f"evidence {i}", e["source"]
        check(e["id"] not in anchors, "evidence: two entries have the same id.")
        anchors[e["id"]] = e
        p = parts.get(e["part"])
        check(e["part"] is None or p, f"{place}: this ad has no part {e['part']}.")
        if source == "headline" and p:
            check(
                valid_copy(e, u["copy"]),
                f"{place}: quote the exported card headline for this part.",
            )
        elif source in ("pixels", "ocr", "speech", "sound"):
            check(p, f"{place}: {source} needs a part number.")
        else:
            check(
                not p,
                f"{place}: {source} belongs to the whole ad. Use null for its part.",
            )
        if e["box"] is not None:
            check(
                source in ("pixels", "ocr") and box_ok(e["box"]),
                f"{place}: only pixels and ocr have a box, as left, top, right, bottom.",
            )
        if source in ("speech", "sound"):
            check(p["media"] == "video", f"{place}: {source} needs a video.")
        timed = None if source == "headline" else p
        timing(e, timed, place, bool(timed and timed["media"] == "video"))

    def verify_tags(tags, where, seg=None):
        for name, x in tags.items():
            place, evidence = f"{where}, {name}", x["evidence_ids"]
            if x["value"] in ["unclear", "inapplicable"]:
                check(
                    x["confidence"] is None,
                    f"{place}: use null for the confidence of unclear or inapplicable.",
                )
            else:
                check(
                    evidence and x["confidence"] is not None,
                    f"{place}: give evidence_ids and confidence, or use unclear.",
                )
            for k in evidence:
                e = anchors.get(k)
                check(
                    e is not None,
                    f"{place}: evidence_ids has an id that isn't in evidence.",
                )
                if seg:
                    check(
                        e["part"] == seg["part"] and e["source"] in ("pixels", "ocr"),
                        f"{place}: point to pixels or ocr in the same part.",
                    )
                    if seg["start_ms"] is not None:
                        check(
                            seg["start_ms"]
                            <= e["start_ms"]
                            < e["end_ms"]
                            <= seg["end_ms"],
                            f"{place}: this evidence is outside the segment's time.",
                        )

    last = {}
    prev = 0
    for i, seg in enumerate(vision["segments"], 1):
        place, n = f"segments {i}", seg["part"]
        p = parts.get(n)
        check(n is not None, f"{place} needs a part number.")
        check(p, f"{place}: this ad has no part {n}.")
        check(n >= prev, f"{place}: list the parts in their order in the ad.")
        prev = n
        timing(seg, p, place, p["media"] == "video")
        check(
            n not in last or (p["media"] == "video" and last[n] <= seg["start_ms"]),
            f"{place}: a picture has one entry, and those of a video can't overlap.",
        )
        last[n] = seg["end_ms"]
        verify_tags(seg["tags"], f"{place}, tags", seg)
    if u["completeness"] == "full":
        check(
            set(last) == set(parts), "segments: every picture or clip needs an entry."
        )
    else:
        check(
            all(
                x["value"] in ["unclear", "inapplicable"]
                for x in vision["axes"].values()
            ),
            "axes: only part of this ad is here, so labels for the whole ad should be"
            " unclear.",
        )
    verify_tags(vision["axes"], "axes")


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
    # The steps of a plain picture say nothing, so they can match any other plain one.
    flat = lambda part: part["dhash64"] is None or plain(part["dhash64"])
    dist = min(
        (
            (int(x["dhash64"], 16) ^ int(y["dhash64"], 16)).bit_count()
            for x in a["parts"]
            for y in b["parts"]
            if not flat(x) and not flat(y)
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
            "Check that your logo is in the picture and easy to see.",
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
        says(s, c[k])
        for k in ("primary", "headline", "cta")
        for s in brand["forbidden_terms"]
    ):
        add("Hold", "copy", "Remove the disallowed expression from the supplied copy.")
    if u["checks"]["mark"] != location["mark"]:
        add(
            "Hold" if u["checks"]["mark"] else "Refine",
            "brand",
            "Compare the logo with your brand’s official version.",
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
        add(
            "Refine",
            "missing_tags",
            "Label this ad before you compare it with others.",
        )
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
    for i, u in enumerate(units, 1):
        try:
            verify_unit(u, now)
        except ValueError as exc:
            raise ValueError(f"units {i}: {exc}") from None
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
    check(
        results,
        "There are no drafts in this batch. This check only looks at ads with the "
        "status draft. For ads that already ran, use the board or portfolio command.",
    )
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
