"""Read-only form for an external assistant. Persist only the validated selection."""

from . import agent_advice
from .operations import decode, digest, encode, ordinary, require, table_exists


def identity(run, plan):
    # The same binding survives a late optional step, including an explicit resume.
    return digest(["local-decision-v1", run, digest(plan)])


def selection(log, row, decision, plan):
    """No write or implicit creation when a user just reopens their board."""
    run = row["run"]
    with log.tx() as db:
        if not table_exists(db, "advice_selections"):
            return None
        record = db.execute(
            "SELECT answer,seal FROM advice_selections WHERE run=?", (run,)
        ).fetchone()
    if not record:
        return None
    try:
        token = identity(run, plan)
        require(
            digest([token, record["answer"]]) == record["seal"], "Stale suggestion."
        )
        form = agent_advice.packet(decision, binding=token, testing=plan["testing"])
        return agent_advice.validate(form, decode(record["answer"]))
    except (ValueError, TypeError, KeyError):
        # Never hide a verified evaluation because an optional attachment is bad.
        return None


def respond(log, args, current):
    run = args.run
    view = current(log, run)
    require(
        view.get("result")
        and view.get("current_contract")
        and view["state"] not in ("running", "stale", "cancelled"),
        "Wait for a current, verified review. Inspect its status.",
    )
    row = log.record(run)
    plan = decode(row["plan"])
    token = identity(run, plan)
    form = agent_advice.packet(
        view["result"]["diversity"], binding=token, testing=plan["testing"]
    )
    if not args.answer:
        return dict(
            packet=form,
            saved=False,
            network=False,
            notice="Private visible details. Use an authorized assistant. Save only the three answer fields.",
        )
    path = args.answer.absolute()
    require(
        ordinary(path.parent.resolve() / path.name) and path.stat().st_size <= 4096,
        "Use a small regular JSON answer file.",
    )
    answer = decode(path.read_bytes())
    checked = agent_advice.validate(form, answer)
    raw = encode(answer)
    latest = current(log, run)
    require(
        view["receipt"] == latest.get("receipt") and latest.get("current_contract"),
        "Review changed.",
    )
    with log.tx() as db:
        fresh = log.record(run, db)
        require(
            fresh["digest"] == row["digest"]
            and fresh["state"] == row["state"]
            and fresh["state"] in ("completed", "failed", "reconcile", "reconciled"),
            "Review changed while saving.",
        )
        db.execute(
            "CREATE TABLE IF NOT EXISTS advice_selections(run TEXT PRIMARY KEY, answer TEXT NOT NULL,seal TEXT NOT NULL)"
        )
        past = db.execute(
            "SELECT answer,seal FROM advice_selections WHERE run=?", (run,)
        ).fetchone()
        seal = digest([token, raw])
        changed = not past or past["answer"] != raw or past["seal"] != seal
        if changed:
            db.execute(
                "INSERT OR REPLACE INTO advice_selections VALUES(?,?,?)",
                (run, raw, seal),
            )
            log.log(db, run, "assistant selection saved")
    return dict(saved=changed, network=False, proposal=checked, approved=False)
