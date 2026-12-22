"""Explain the same eligibility rules that select a comparison. No new approvals."""

from collections import defaultdict
from datetime import timedelta

from .metrics import _day


def ineligibility(u, sc, metric, day, hints):
    """Reasons a measurement cannot be evidence. A volume can still be reported."""
    totals = sc["totals"]
    reasons = []
    if u["status"] not in ("active", "recent"):
        reasons.append("Use a verified active or recently ended ad.")
    if u["completeness"] != "full" or "missing_digest" in u["flags"]:
        reasons.append("Bind all the original media to this exact ad version.")
    if sc["objective"] != u["intent"]["objective"]:
        reasons.append("Check the objective against the brief.")
    if not u["inventory_verified"]:
        reasons.append(
            "Check coverage against the live inventory, then run verify-inventory."
        )
    if u["rights"] != "documented":
        reasons.append("Verify rights for every file.")
    if u["claim_review"] != "confirmed":
        reasons.append("Have a reviewer check the copy and claims.")
    if "needs_evidence_reaudit" in u["flags"]:
        reasons.append("Review the older tags against their evidence again.")
    if "unscoped_multiple_uses" in sc["flags"]:
        reasons.append(
            "Multiple delivery uses have no group. Supply campaign or comparison aliases before using this result for guidance."
        )
    if "gaps_in_delivery" in sc["flags"]:
        reasons.append("Check gaps in daily reporting. Keep missing outcomes unknown.")
    if day - _day(sc["last_day"]) > timedelta(days=30):
        reasons.append("The last delivery is over 30 days old.")
    if day - _day(u["batch_as_of"][:10]) > timedelta(days=30):
        reasons.append("Review the inventory again. Its snapshot is over 30 days old.")
    if totals["days"] < 7:
        reasons.append(f"{totals['days']} of 7 required days reported.")
    if totals["impressions"] < 1000:
        reasons.append(f"{totals['impressions']} of 1,000 required impressions.")
    if totals[metric] is None:
        reasons.append(
            f"{metric.replace('_', ' ').capitalize()} is unavailable. Check the underlying counts."
        )
    elif metric in hints:
        denom = hints[metric][1]
        if totals[denom] is None or totals[denom] < 10:
            reasons.append(f"At least 10 {denom.replace('_', ' ')} are required.")
    if any(u["feedback"].get(k) for k in ("incorrect", "request_review", "irrelevant")):
        reasons.append("Resolve the reviewer flag before reuse.")
    return reasons


def readiness_report(snap):
    """Keep scope-level explanations in the private dashboard, outside model inputs."""
    from .context import comparison_key, measurement_scope, HINTS, _label

    metric = snap["primary_metric"]
    day = _day(snap["as_of"])
    result, groups = [], defaultdict(list)
    for u in snap["revisions"]:
        need = _label(u, "need")
        note = ""
        if not need:
            note = (
                "For draft guidance, label the customer need from evidence in the ad."
            )
        elif need != u["intent"]["need"]:
            note = "The observed need differs from the brief. Review both before reuse."
        for sc in u["scopes"] or [None]:
            reasons = (
                ineligibility(u, sc, metric, day, HINTS)
                if sc
                else ["Match daily results to this revision ID."]
            )
            row = dict(revision=u["revision_id"], reasons=reasons, memory=note)
            result.append(row)
            if not sc:
                continue
            row["scope"] = measurement_scope(sc)
            if reasons or metric not in HINTS:
                continue
            key = (
                u["location_id"],
                u["format"],
                u["placement"],
                (u["observation"] or {}).get("source") == "synthetic",
                *comparison_key(sc),
            )
            groups[key].append((row, u["concept_id"], sc["totals"][metric]))
    for group in groups.values():
        concepts = {concept for _, concept, _ in group}
        values = {value for _, _, value in group}
        for row, _, _ in group:
            if len(concepts) < 2:
                row["reasons"].append(
                    "Add a different concept with the same market, placement, format and reporting scope."
                )
            elif len(values) < 2:
                row["reasons"].append(
                    "The measured values are tied. There is no stronger reference."
                )
    return {"reporting_only": metric not in HINTS, "checks": result}
