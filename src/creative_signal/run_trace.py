"""What each step of a job used, cost and ended with. Counters only, never ad text or replies."""

from datetime import datetime

from . import advice_run
from .operations import decode, encode
from .settlement import _steps

STATES = {
    "received": "done",
    "in_doubt": "unclear",
    "accounted": "settled_without_answer",
    "late_review": "late_reply",
}
WHY = {
    "in_doubt": "No receipt yet. This request isn’t sent again.",
    "accounted": "The charge was checked by a person. The answer is missing.",
    "late_review": "A reply came after the charge was settled. Check it by hand.",
}


def _units(response, model):
    """Read only the provider's own counters. Unknown stays unknown."""
    if not response:
        return {}
    raw = decode(response)
    if not isinstance(raw, dict):
        return {}
    usage = raw.get("usageMetadata") or raw.get("usage") or {}
    if model == "warehouse":
        found = {"bytes_billed": raw.get("totalBytesBilled")}
    elif not isinstance(usage, dict):
        return {}
    else:
        total = usage.get("totalTokenCount", usage.get("total_tokens"))
        given = usage.get("promptTokenCount", usage.get("total_input_tokens", total))
        found = {"input_tokens": given}
        if type(total) is int and type(given) is int:
            found["output_tokens"] = total - given
    return {k: v for k, v in found.items() if type(v) is int and v >= 0}


def _seconds(start, end):
    try:
        gap = datetime.fromisoformat(end) - datetime.fromisoformat(start)
    except (TypeError, ValueError):
        return None
    return round(max(0, gap.total_seconds()), 3)


def _model(plan, step):
    from .studio_cloud import model_for_step

    try:
        return model_for_step(plan, step)
    except ValueError:
        return None


def steps(log, run):
    """Every step this job approved, in the order it ran, then the ones that didn't.

    None if a saved receipt can't be read. The review doesn't depend on these counters.
    """
    try:
        return _steps_of(log, run)
    except (ValueError, TypeError, KeyError):
        return None


def _steps_of(log, run):
    with log.tx() as db:
        task = log.record(run, db)
        plan = decode(task["plan"])
        money = {s["step"]: s for s in _steps(db, run)}
        done = list(
            db.execute(
                "SELECT step,status,response,created,updated FROM effects WHERE run=? ORDER BY rowid",
                (run,),
            )
        )
        reused = {
            r[0]
            for r in db.execute(
                "SELECT substr(what,8) FROM events WHERE run=? AND what LIKE 'reused %'",
                (run,),
            )
        }
        advice = advice_run.view(log, db, task)
    out = []
    for e in done:
        model, cost = _model(plan, e["step"]), money[e["step"]]
        out.append(
            dict(
                step=e["step"],
                part=_part(e["step"]),
                model=model,
                **_units(e["response"], model),
                reserved_usd=cost["ceiling_microusd"] / 1e6,
                # A full ceiling is a hold, not a price. Only these two say what it cost.
                settled_usd=cost["amount_microusd"] / 1e6
                if cost["basis"] in ("estimate", "operator_confirmed")
                else None,
                basis=cost["basis"],
                started=e["created"],
                seconds=None
                if e["status"] == "in_doubt"
                else _seconds(e["created"], e["updated"]),
                state=STATES.get(e["status"], e["status"]),
                why=WHY.get(e["status"]),
            )
        )
    seen = {e["step"] for e in done}
    # Stored plans sort their keys, so put the advice last and in its own order.
    left = [s for s in plan["limits"] if s not in advice_run.STEPS]
    left += [s for s in advice_run.STEPS if s in plan["limits"]]
    for step in left:
        ceiling = plan["limits"][step]
        if step in seen:
            continue
        state, why = _unsent(task, advice, step, step in reused)
        out.append(
            dict(
                step=step,
                part=_part(step),
                model=_model(plan, step),
                reserved_usd=ceiling / 1e6 if state == "planned" else 0,
                settled_usd=None if state == "planned" else 0,
                basis="ceiling" if state == "planned" else "none",
                started=None,
                seconds=None,
                state=state,
                why=why,
            )
        )
    encode(out)
    return out


def _part(step):
    return "advice" if step in advice_run.STEPS else "main"


def _unsent(task, advice, step, reused):
    if reused:
        return "reused", "An earlier reading of the same ad was used. No request."
    if step in advice_run.STEPS and advice:
        if advice["state"] in advice_run.OPEN:
            return "planned", None
        if advice["state"] == "attached":
            return "not_needed", "The adviser could answer without this request."
        return "not_sent", advice["reason"]
    if task["state"] in ("queued", "running", "awaiting_reading"):
        return "planned", None
    if task["state"] == "completed":
        return "not_needed", "The review was complete without this request."
    return "not_sent", task["reason"]
