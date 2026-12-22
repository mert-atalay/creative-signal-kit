"""Local, scoped recall for a new draft. Only 'guidance' is a provider input."""

from pathlib import Path

from . import context, ledger
from .contracts import SLUG
from .metrics import _day
from .review import check, validate
from .workspace import DEFAULT, KPI

# Fixed phrases only. Never interpolate raw tag IDs or free text into a prompt.
_OPENINGS = {
    "question": "A previous opening asked a question.",
    "direct_address": "A previous opening addressed the viewer directly.",
    "demonstration": "A previous opening showed the product or service in use.",
    "problem": "A previous opening named the problem.",
    "story": "A previous opening began with a story.",
    "comparison": "A previous opening compared alternatives.",
    "how_to": "A previous opening explained how to do something.",
    "result_first": "A previous opening started with the result.",
    "challenge": "A previous opening presented a challenge.",
    "instruction": "A previous opening gave an instruction.",
    "familiar_moment": "A previous opening described a familiar moment.",
}
_ANGLES = {
    "how_it_works": "An earlier execution explained the process.",
    "benefit": "An earlier execution focused on a benefit.",
    "objection": "An earlier execution addressed an objection.",
    "proof": "An earlier execution led with evidence.",
    "comparison": "An earlier execution compared alternatives.",
    "discovery": "An earlier execution revealed a detail.",
    "reassurance": "An earlier execution offered reassurance.",
    "local_relevance": "An earlier execution used a local detail.",
}
_FRAMING = {
    "wide": "Earlier artwork used a wide composition.",
    "medium": "Earlier artwork used a medium composition.",
    "close": "Earlier artwork used a close view.",
    "macro": "Earlier artwork highlighted a small detail.",
    "overhead": "Earlier artwork used an overhead view.",
}
_ADVICE = {
    "hold": "A related approach is on hold. Avoid repeating it without review.",
    "discard": "A related approach was discarded. Explore a different treatment.",
    "contradicted": "A related test contradicted its premise. Explore a different treatment.",
    "inconclusive": "A related test was inconclusive. Keep the alternative exploratory.",
    "test": "A related test is pending. Keep the control distinct and assume no outcome.",
    "supported": "A reviewer recorded support for a related test. Treat the earlier execution as a possible control only.",
    "hypothesis": "A historical comparison suggests a possible control. Test the change before attributing results.",
    "observation": "An earlier execution is a reference for a new test only. Assume no performance advantage.",
    "review": "The earlier evidence requires review. Develop an independent draft without treating prior results as proof.",
    "historical_support": "Prior support is historical or only partly relevant. Recheck it before reuse.",
    "historical": "An older decision needs rechecking against current evidence before reuse.",
}
_LIMIT = 5
# Only these reviewed instructions can be projected into a model request.
# Personal comments, aliases, numerical results and source text stay local.
DIRECTIONS = {
    "lead_with_question": ("copy", "Open with a single concrete customer question."),
    "lead_with_demonstration": (
        "copy",
        "Open with the observable action the viewer can verify.",
    ),
    "lead_with_benefit": ("copy", "Lead with the specific approved benefit."),
    "avoid_question": (
        "copy",
        "Use a statement rather than another question for the opening.",
    ),
    "avoid_demonstration": ("copy", "Avoid a demonstration as the opening device."),
    "use_close_view": ("background", "Frame the relevant detail in a close view."),
    "use_wide_view": (
        "background",
        "Use a wide view to show the surrounding situation.",
    ),
    "avoid_close_view": ("background", "Avoid an isolated close-up of the detail."),
    "avoid_wide_view": ("background", "Avoid a wide establishing composition."),
}


def _directions(result, decisions, items):
    latest = {d["signal_id"]: d for d in decisions}
    seen = {}
    for item in items:
        if item.get("historical") or item.get("decision") not in {
            "supported",
            "contradicted",
        }:
            continue
        code = latest.get(item["signal_id"], {}).get("direction")
        if code not in DIRECTIONS:
            continue
        channel, line = DIRECTIONS[code]
        if (
            result["status"] == "review"
            and not code.startswith("avoid_")
            and any(
                i["classification"] == "review"
                and (i.get("historical") or i.get("decision") != "contradicted")
                for i in items
            )
        ):
            continue
        seen.setdefault(channel, set()).add((code, line))
    for channel, values in seen.items():
        if len(values) > 1:
            result["status"] = "review"
            result["guidance"][channel] = [
                "Several reviewed directions apply. Reconcile them with the reviewer before reusing any approach."
            ]
            result["reasons"].append("Review multiple directions before transfer.")
        else:
            code, line = next(iter(values))
            # Prefer an explicit reviewer direction to the descriptive style of a control.
            result["guidance"][channel] = [
                v
                for v in result["guidance"][channel]
                if v not in {*_OPENINGS.values(), *_ANGLES.values(), *_FRAMING.values()}
            ]
            result["guidance"][channel].append(
                "Reviewer direction for the next draft. " + line
            )


def _treatment(unit):
    hook = context._label(unit, "hook_tactic")
    angle = context._label(unit, "angle")
    opening = next(
        (
            s["tags"]
            for s in unit["segments"]
            if s["part"] == 1 and s["start_ms"] in (0, None)
        ),
        {},
    )
    frame = opening.get("framing", {}).get("value")
    return {
        "copy": _OPENINGS.get(hook) or _ANGLES.get(angle),
        "background": _FRAMING.get(frame),
    }


def _review_problem(unit):
    if any(
        unit["feedback"].get(k) for k in ("incorrect", "irrelevant", "request_review")
    ):
        return "A reviewer disputed this observation."
    if "needs_evidence_reaudit" in unit["flags"]:
        return "The earlier observation needs a fresh evidence audit."
    if context._label(unit, "need") not in (None, unit["intent"]["need"]):
        return "The observed need disagrees with the brief."
    return None


def _item(
    classification, reason, ids, refs, *, decision=None, signal_id=None, through=None
):
    row = decision or {}
    return {
        "classification": classification,
        "reason": reason,
        "revisions": sorted(ids),
        "evidence": sorted(refs),
        "signal_id": row.get("signal_id", signal_id),
        "decision": row.get("decision"),
        "recorded_on": row.get("recorded_on"),
        "evidence_through": row.get("evidence_through", through),
    }


def _fresh_matches(snap, scope, eligible, day):
    facts = snap["evidence"]
    refs = {
        v["identity"]["revision"]: key
        for key, v in facts.items()
        if key.startswith("obs-")
    }
    fresh = {}
    warnings = []
    for rid, u in eligible.items():
        problem = _review_problem(u)
        if problem:
            warnings.append(
                _item(
                    "review", problem, [rid], [refs[rid]], through=u["batch_as_of"][:10]
                )
            )
            continue
        if context._label(u, "need") != scope["need"]:
            continue
        valid = [
            s for s in u["scopes"] if context._eligible(u, s, scope["metric"], day)
        ]
        if valid:
            fresh[rid] = {tuple(v[k] for k in context.BASE_SCOPE) for v in valid}

    return refs, fresh, warnings


def _comparisons(snap, eligible, fresh, warnings):
    metric, as_of = snap["primary_metric"], snap["as_of"]
    choices = []
    facts = snap["evidence"]
    decisions = {d["signal_id"]: d for d in snap["decisions"] if d["metric"] == metric}
    signals = {s["signal_id"]: s for s in snap["suggestions"] if s["comparison"]}

    # A dated result may remain a caution after the evidence has changed. If
    # only one arm matches the target need, never transfer the other's traits.
    for sid, d in decisions.items():
        ids = set(d["revisions"])
        relevant = ids.intersection(eligible)
        if not relevant:
            continue
        if (
            sid not in signals
            or d.get("historical_evidence")
            or not ids.issubset(fresh)
        ):
            present = [
                k for k in d["evidence"] if facts[k]["identity"]["revision"] in relevant
            ]
            reason = (
                "The earlier comparison covered another customer need. Recheck its relevance."
                if relevant != ids
                else _ADVICE["historical"]
            )
            row = _item("review", reason, relevant, present, decision=d)
            row["historical"] = True
            if relevant == ids:
                row["historical_evidence"] = sorted(d.get("historical_evidence", []))
            warnings.append(row)

    for sid, signal in signals.items():
        pair = signal["comparison"]
        ids = {pair["reference"], pair["peer"]}
        if not ids.issubset(fresh):
            continue
        d = decisions.get(sid)
        if d and d["decision"] != "supported":
            warnings.append(
                _item(
                    "review",
                    _ADVICE[d["decision"]],
                    ids,
                    signal["evidence"],
                    decision=d,
                )
            )
            continue
        if signal["classification"] == "review":
            warnings.append(
                _item(
                    "review",
                    _ADVICE["review"],
                    ids,
                    signal["evidence"],
                    signal_id=sid,
                    through=as_of,
                )
            )
            continue
        category = "lesson" if d else "hypothesis"
        reason = _ADVICE["supported" if d else "hypothesis"]
        row = _item(
            category,
            reason,
            ids,
            signal["evidence"],
            decision=d,
            signal_id=sid,
            through=as_of,
        )
        row["reference_revision"] = pair["reference"]
        choices.append(row)

    return choices


def _standalone(facts, fresh, refs, covered):
    # A single verified example can inform format choices, never a ranking.
    latest = {}
    for key, fact in facts.items():
        rid = fact["identity"]["revision"]
        if not key.startswith("fact-") or rid in covered or rid not in fresh:
            continue
        if tuple(fact["scope"][k] for k in context.BASE_SCOPE) in fresh[rid]:
            latest[rid] = max(
                latest.get(rid, ("", "")), (fact["scope"]["last_day"], key)
            )
    for rid, (_, key) in latest.items():
        row = _item(
            "observation",
            _ADVICE["observation"],
            [rid],
            [refs[rid], key],
            through=facts[key]["scope"]["data_through"],
        )
        row["reference_revision"] = rid
        yield row


def _project(result, warnings, chosen, eligible):
    """Only fixed, reviewed language can leave the local receipt."""
    if result["synthetic"]:
        for lines in result["guidance"].values():
            lines.append(
                "Illustrative exercise only. Do not present this history as real results."
            )
    if warnings:
        codes = set()
        for warn in warnings:
            if warn.get("historical"):
                codes.add(
                    "historical_support"
                    if warn["decision"] == "supported"
                    else "historical"
                )
            if warn["decision"] in (
                "hold",
                "discard",
                "contradicted",
                "inconclusive",
                "test",
            ):
                codes.add(warn["decision"])
            elif not warn.get("historical"):
                codes.add("review")
        for lines in result["guidance"].values():
            lines.extend(_ADVICE[k] for k in sorted(codes))
    else:
        style = _treatment(eligible[chosen["reference_revision"]])
        for channel, lines in result["guidance"].items():
            lines.append(chosen["reason"])
            if style[channel]:
                lines.append(style[channel])


def retrieve(
    db,
    brand,
    tax,
    *,
    as_of,
    location,
    objective,
    metric,
    need=None,
    placement=None,
    format=None,
    revision_id=None,
    concept_id=None,
    snapshot_cache=None,
):
    """Return a dated selection and a fixed-language projection for drafting.

    Ready means context is available, never that an ad is approved.
    The selection, IDs and scoped snapshot ID stay local for replay. A caller
    rendering several pages may pass a fresh dict for that read-only operation.
    Never reuse it across commands or after writing to the ledger.
    """
    check(isinstance(as_of, str), "Expected a valid date for recall")
    day = _day(as_of)
    check(location in brand["locations"], "Unknown memory market")
    check(objective in DEFAULT, "Unknown memory objective")
    check(metric in KPI, "Unknown memory metric")
    check(need is None or need in brand["needs"], "Unknown memory need")
    check(
        placement is None or placement in brand["placements"],
        "Unknown memory placement",
    )
    check(format in (None, "static", "video", "carousel"), "Unknown creative format")
    for key in (revision_id, concept_id):
        if key is not None:
            validate(key, SLUG)

    scope = {
        "workspace_id": brand["workspace_id"],
        "brand_version": brand["version"],
        "taxonomy_version": tax["version"],
        "as_of": as_of,
        "location": location,
        "objective": objective,
        "metric": metric,
        "need": need,
        "placement": placement,
        "format": format,
        "revision_id": revision_id,
        "concept_id": concept_id,
    }
    result = {
        "schema": "creative-signal/retrieval-v1",
        "scope": scope,
        "context_id": None,
        "status": "cold_start",
        "reasons": [],
        "items": [],
        "guidance": {"copy": [], "background": []},
        "synthetic": brand["workspace_id"] == "demo",
        "more_available": False,
    }
    reasons = result["reasons"]
    if db is None or (not Path(db).exists() and not Path(db).is_symlink()):
        reasons.append("No history file yet. Use the approved brief alone.")
        return result

    # Resolve settings, source corrections and effective dates before filtering.
    cache = snapshot_cache if snapshot_cache is not None else {}
    key = (
        Path(db).absolute(),
        ledger._settings(brand, tax)["settings_digest"],
        location,
        objective,
        metric,
        as_of,
    )
    if key not in cache:
        cache[key] = context.build(db, brand, tax, as_of, location, objective, metric)
    snap = cache[key]
    result.update(
        context_id=snap["context_id"], synthetic=snap["synthetic"], status="abstain"
    )
    source = next(
        (u for u in snap["revisions"] if u["revision_id"] == revision_id), None
    )
    if source:
        scope["concept_id"] = concept_id or source["concept_id"]
        scope["need"] = need or source["intent"]["need"]
        scope["placement"] = placement or source["placement"]
        scope["format"] = format or source["format"]
    if not scope["need"]:
        reasons.append(
            "Choose a customer need before carrying a lesson into this brief."
        )
        return result
    eligible = {
        u["revision_id"]: u
        for u in snap["revisions"]
        if u["intent"]["need"] == scope["need"]
        and (scope["placement"] is None or u["placement"] == scope["placement"])
        and (scope["format"] is None or u["format"] == scope["format"])
    }
    if not eligible:
        reasons.append(
            "No matching need, format and placement in the selected market and objective."
        )
        return result

    refs, fresh, warnings = _fresh_matches(snap, scope, eligible, day)
    choices = _comparisons(snap, eligible, fresh, warnings)
    covered = {k for row in choices + warnings for k in row["revisions"]}
    choices.extend(_standalone(snap["evidence"], fresh, refs, covered))

    def rank(row):
        ids = row["revisions"]
        same_template = scope["concept_id"] and any(
            eligible[k]["concept_id"] == scope["concept_id"] for k in ids
        )
        return (
            revision_id in ids,
            bool(same_template),
            row["decision"] in ("hold", "discard", "contradicted"),
            row["classification"] == "lesson",
            row["classification"] == "hypothesis",
            row["recorded_on"] or row["evidence_through"],
            row["signal_id"] or "",
            ids,
        )

    if not warnings and not choices:
        reasons.append(
            "No current, verified, sufficiently measured treatment with a matching observed need."
        )
        return result

    # Only the retained, compatible treatment can supply visual and copy cues.
    # Warnings take precedence over positive transfer, including after truncation.
    warnings.sort(key=rank, reverse=True)
    choices.sort(key=rank, reverse=True)
    items = warnings + choices
    result["items"] = items[:_LIMIT]
    for row in result["items"]:
        exact, related = rank(row)[:2]
        row["match"] = (
            "revision" if exact else "concept" if related else "customer_need"
        )
    result["more_available"] = len(items) > _LIMIT
    result["status"] = "review" if warnings else "ready"
    reasons.extend(dict.fromkeys(row["reason"] for row in result["items"]))
    _project(result, warnings, items[0], eligible)
    _directions(result, snap["decisions"], items)
    return result
