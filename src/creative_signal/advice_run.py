"""The adviser's own part of a job. It starts after the main review is saved and never changes it.

The main review is complete and sealed on its own. This record says what happened to the
optional suggestion, holds only its two requests and can be repeated alone. A job without
this record is from before it existed, or never asked for advice.
"""

import math
import secrets
import time

from .operations import (
    LEASE,
    QUOTA_REJECTION,
    Ledger,
    decode,
    digest,
    encode,
    now,
    require,
    table_exists,
)

STEPS = ("agent-request", "agent-reply")
OPEN = ("waiting", "running")
REPEATABLE = ("failed", "not_configured", "unreachable", "not_permitted")
# A worker that keeps dying here must not try for ever. A person can still repeat it.
TRIES = 3
UNCLEAR = (
    "The provider may have received this request. It isn’t sent again. "
    "Check the charge with harness budget and harness reconcile."
)


def record(db, run):
    if not table_exists(db, "advice_runs"):
        return None
    return db.execute("SELECT * FROM advice_runs WHERE run=?", (run,)).fetchone()


def start(db, run):
    """Write this in the transaction that completes the main review, so nothing falls between."""
    db.execute("""CREATE TABLE IF NOT EXISTS advice_runs (
        run TEXT PRIMARY KEY, state TEXT NOT NULL, lease TEXT, until REAL,
        tries INTEGER NOT NULL, final INTEGER NOT NULL, reason TEXT, body TEXT, seal TEXT,
        created TEXT NOT NULL, updated TEXT NOT NULL)""")
    db.execute(
        "INSERT INTO advice_runs VALUES(?,'waiting',NULL,NULL,0,0,NULL,NULL,NULL,?,?)",
        (run, now(), now()),
    )


def _effects(db, run):
    return {
        r["step"]: r["status"]
        for r in db.execute(
            "SELECT step,status FROM effects WHERE run=? AND step IN (?,?)",
            (run, *STEPS),
        )
    }


def _unsent(db, run):
    sent = _effects(db, run)
    row = db.execute("SELECT plan FROM tasks WHERE run=?", (run,)).fetchone()
    limits = decode(row["plan"])["limits"]
    return sum(limits.get(s, 0) for s in STEPS if s not in sent)


def hold(db, run):
    """Money set aside for requests that this step may still send."""
    row = record(db, run)
    if not row or row["state"] not in OPEN:
        return 0
    if Ledger.closed(db):
        return 0  # Closing can’t be undone, so these requests never leave.
    if any(s != "received" for s in _effects(db, run).values()):
        return 0  # It can’t go on. The unclear request keeps its own hold.
    return _unsent(db, run)


def busy(db, run):
    row = record(db, run)
    return bool(row and row["state"] == "running" and row["until"] > time.time())


def owned(db, run, lease, step=None):
    """This lease covers only the adviser's requests, never the saved main review."""
    row = record(db, run)
    require(
        row
        and lease
        and row["lease"] == lease
        and busy(db, run)
        and (step is None or step in STEPS),
        "Worker no longer owns this task.",
    )
    return row


def _set(db, run, state, reason=None, *, final=False):
    from .settlement import retain

    db.execute(
        "UPDATE advice_runs SET state=?,reason=?,final=?,lease=NULL,until=NULL,updated=? WHERE run=?",
        (state, reason, int(final), now(), run),
    )
    retain(db, run)


def pending(db):
    """Jobs whose main review is saved and whose advice may go on without a person."""
    if not table_exists(db, "advice_runs"):
        return []
    return [
        r[0]
        for r in db.execute(
            """SELECT a.run FROM advice_runs a JOIN tasks t ON t.run=a.run
            WHERE t.state='completed'
            AND (a.state='waiting' OR (a.state='running' AND a.until<=?))
            AND NOT EXISTS (SELECT 1 FROM effects e WHERE e.run=a.run AND e.status='in_doubt')
            ORDER BY a.rowid""",
            (time.time(),),
        )
    ]


def due(log, run):
    """Whether a worker should take this step now, even if only to write down why it can't run."""
    with log.tx() as db:
        return run in pending(db)


def claim(log, run):
    """Give one worker this step. An unclear request ends it, and a second delivery gets nothing."""
    with log.tx() as db:
        task, row = log.record(run, db), record(db, run)
        if (
            not row
            or task["state"] != "completed"
            or row["state"] not in OPEN
            or busy(db, run)
        ):
            return None
        if "in_doubt" in _effects(db, run).values():
            _set(db, run, "reconcile", UNCLEAR)
            log.log(db, run, "advice receipt unclear")
            return None
        if row["tries"] >= TRIES:
            _set(
                db,
                run,
                "failed",
                f"The worker stopped {TRIES} times during this step. Check it before you repeat the advice.",
            )
            log.log(db, run, "advice stopped")
            return None
        require(not log.closed(db), "Cloud spending is closed.")
        key = secrets.token_hex(20)
        db.execute(
            "UPDATE advice_runs SET state='running',lease=?,until=?,tries=tries+1,updated=? WHERE run=?",
            (key, time.time() + LEASE, now(), run),
        )
        log.log(db, run, "advice claimed")
        return key


def extend(db, run):
    db.execute(
        "UPDATE advice_runs SET until=?,updated=? WHERE run=?",
        (time.time() + LEASE, now(), run),
    )


def refuse(db, run):
    """The provider turned the request down before it ran. Nothing was spent on it."""
    _set(db, run, "failed", QUOTA_REJECTION)


def finish(log, run, lease, state, reason=None, *, answer=None, final=False):
    """Record the end of one attempt. False means that this worker had already lost the step."""
    with log.tx() as db:
        row = record(db, run)
        if not row or row["lease"] != lease or row["state"] != "running":
            return False
        if "in_doubt" in _effects(db, run).values():
            state, reason, answer, final = "reconcile", UNCLEAR, None, False
        _set(db, run, state, reason, final=final)
        if state == "attached":
            body = encode(answer)
            db.execute(
                "UPDATE advice_runs SET body=?,seal=? WHERE run=?",
                (body, digest([run, log.record(run, db)["digest"], body]), run),
            )
        log.log(db, run, "advice " + state.replace("_", " "))
        return True


def answer(log, run):
    """The stored proposal, or None. A changed one is treated as missing, never as the review."""
    with log.tx() as db:
        task, row = log.record(run, db), record(db, run)
    if not row or row["state"] != "attached" or not row["body"]:
        return None
    if digest([run, task["digest"], row["body"]]) != row["seal"]:
        return None
    return decode(row["body"])


def _code(task, row):
    return digest([task["digest"], row["state"], row["tries"], row["updated"]])


def _expired(log):
    from . import studio_cloud

    end = log.profile.get("expires")
    return bool(end) and studio_cloud.now() >= min(end, studio_cloud.VALID_UNTIL)


def _other_kit(task):
    from .studio_read import recipe

    return decode(task["plan"]).get("recipe") != recipe()


def view(log, db, task):
    """What a person can read about this step. None for a job that has no such record."""
    row = record(db, task["run"])
    if not row:
        return None
    state, reason = row["state"], row["reason"]
    effects = _effects(db, task["run"])
    idle = state == "running" and row["until"] <= time.time()
    if (idle or state == "waiting") and "in_doubt" in effects.values():
        state, reason = "reconcile", UNCLEAR
    stopped = None
    if task["state"] != "completed":
        stopped = "The main review isn’t available any more."
    elif log.closed(db):
        stopped = "Cloud work is closed in this workspace."
    elif _expired(log):
        stopped = "The approval or the price check has expired."
    elif state in REPEATABLE + OPEN and not busy(db, task["run"]) and _other_kit(task):
        stopped = "The kit changed after this review. Start a new review for advice."
    if stopped and (state in REPEATABLE + ("waiting",) or (idle and state in OPEN)):
        state, reason = "not_permitted", stopped
    out = dict(
        state=state,
        reason=reason,
        tries=row["tries"],
        updated=row["updated"],
        may_resume=not stopped and (state == "waiting" or (idle and state in OPEN)),
        manual_resume=not stopped and state in REPEATABLE and not row["final"],
    )
    if out["manual_resume"]:
        wait = refusal(log, db, task["run"])
        if wait and wait["retry_after"]:
            out["manual_resume"] = False
        out["confirm"] = _code(task, row)
        out["maximum_usd"] = _unsent(db, task["run"]) / 1e6
    return out


def refusal(log, db, run):
    """The last time the provider turned this step down, with the seconds that are left."""
    row = record(db, run)
    if not row or row["state"] != "failed" or row["reason"] != QUOTA_REJECTION:
        return None
    last = db.execute(
        "SELECT * FROM refusals WHERE run=? AND step IN (?,?) ORDER BY seq DESC LIMIT 1",
        (run, *STEPS),
    ).fetchone()
    require(last, "Missing provider refusal.")
    return dict(
        step=last["step"], retry_after=max(0, math.ceil(last["until"] - time.time()))
    )


def reopen(log, run, confirm=None):
    """A person repeats only this step. Saved replies are used again, never asked for again."""
    with log.tx() as db:
        task, row = log.record(run, db), record(db, run)
        require(
            row
            and task["state"] == "completed"
            and row["state"] in REPEATABLE
            and not row["final"]
            and (confirm is None or confirm == _code(task, row)),
            "This advice can’t be repeated. Check harness status for the reason.",
        )
        wait = refusal(log, db, run)
        require(
            not wait or not wait["retry_after"],
            "The provider's retry delay has not elapsed.",
        )
        require(not log.closed(db), "Cloud spending is closed.")
        db.execute("UPDATE advice_runs SET tries=0 WHERE run=?", (run,))
        _set(db, run, "waiting")
        total = db.execute("SELECT coalesce(sum(reserved),0) FROM tasks").fetchone()[0]
        require(
            total <= log.profile["cap"], "Not enough budget to repeat the advice step."
        )
        log.log(db, run, "advice repeated by a person")


def cancel(log, db, run):
    """Stop the advice only. True if there was something to stop."""
    row = record(db, run)
    if not row or row["state"] not in OPEN + REPEATABLE:
        return False
    _set(
        db,
        run,
        "cancelled",
        "Cancelled. The main review stays. Any earlier request keeps its hold.",
    )
    log.log(db, run, "advice cancelled")
    return True


def settled(db, run):
    """The charge is accounted for. The missing answer stays missing."""
    row = record(db, run)
    if (
        row
        and row["state"] in ("reconcile", "running")
        and "in_doubt" not in _effects(db, run).values()
        and not busy(db, run)
    ):
        _set(
            db,
            run,
            "reconciled",
            "Financial record reconciled. No replacement response or retry.",
        )


def discard(db, run):
    """Withdrawn permission removes the text. The record of what happened stays."""
    if record(db, run):
        db.execute(
            "UPDATE advice_runs SET state='cancelled',reason='Permission withdrawn.',"
            "lease=NULL,until=NULL,body=NULL,seal=NULL,updated=? WHERE run=?",
            (now(), run),
        )
