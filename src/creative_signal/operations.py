"""Workspace-local one-host task log. Remote effects survive worker replacement."""

from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
import hashlib
import json
import os
import re
import secrets
import sqlite3
import sys
import time

LEASE = 360
QUOTA_REJECTION = "Provider refused this step before execution. Resume this same job after the indicated delay."


class RateLimited(ValueError):
    """An explicit provider refusal. Ambiguous attempts must never use this path."""

    def __init__(self, retry_after=0):
        if type(retry_after) is not int or retry_after < 0:
            raise ValueError("Invalid quota delay.")
        self.retry_after = retry_after
        super().__init__(QUOTA_REJECTION)


TERMINAL = {"completed", "cancelled", "stale", "reconcile", "failed"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def encode(obj):
    return json.dumps(
        obj, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    )


def digest(obj):
    return hashlib.sha256(
        obj if isinstance(obj, bytes) else encode(obj).encode()
    ).hexdigest()


def speak_utf8():
    """Windows would answer a program in its own old code, and stop at any other sign."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf8", errors=stream.errors)


def decode(raw):
    def strict(items):
        out = dict(items)
        require(len(out) == len(items), "Repeated field.")
        return out

    value = json.loads(raw, object_pairs_hook=strict)
    encode(value)
    return value


def now():
    return datetime.now(timezone.utc).isoformat()


def handle(s):
    require(
        isinstance(s, str) and re.fullmatch("[a-z0-9][a-z0-9_-]{0,63}", s),
        "Choose a short lowercase reference.",
    )
    return s


def ordinary(path):
    return path.is_file() and path.resolve() == path and path.stat().st_nlink == 1


def private(path, folder=False):
    require(
        (path.is_dir() and path.resolve() == path) if folder else ordinary(path),
        "Check private files and links.",
    )
    if os.name == "posix":
        st = path.stat()
        require(
            st.st_uid == os.getuid() and not st.st_mode & 0o077,
            "Keep the task directory and files owner-only.",
        )


def new_file(path, mode, **more):
    """Open a new file that only this person can read. It never stays open by mistake."""
    number = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        return os.fdopen(number, mode, **more)
    except BaseException:
        os.close(number)  # Windows can't delete a file that is still open.
        raise


def output(file, data):
    private(file.parent, True)
    require(
        not file.is_symlink() and (not file.exists() or ordinary(file)),
        "Choose an ordinary local output.",
    )
    temp = file.with_name("." + secrets.token_hex(16))
    try:
        with new_file(temp, "wb") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(temp, file)
    finally:
        temp.unlink(missing_ok=True)


def table_exists(db, name):
    return (
        db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)
        ).fetchone()
        is not None
    )


class Ledger:
    def __init__(self, workspace, profile=None):
        p = Path(workspace).absolute()
        require(
            p.is_dir() and not p.is_symlink(), "Choose an existing local workspace."
        )
        self.workspace = p.resolve()
        self.root = self.workspace / ".signal"
        self.db = self.root / "tasks.sqlite"
        if profile is not None:
            self._create(profile)
        private(self.root, True)
        private(self.db)
        with self.tx() as db:
            raw, bind = db.execute("SELECT profile,binding FROM setup").fetchone()
            self.profile = decode(raw)
            require(
                bind == digest([self.profile, str(self.workspace)]),
                "This job store belongs to a different location.",
            )

    def _create(self, profile):
        require(
            not self.root.exists() and not self.root.is_symlink(),
            "Already initialized. Reuse the existing budget and job store.",
        )
        self.root.mkdir(mode=0o700)
        os.close(os.open(self.db, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
        with self.tx() as db:
            db.executescript("""
            CREATE TABLE setup (profile TEXT NOT NULL,binding TEXT NOT NULL);
            CREATE TABLE tasks (run TEXT PRIMARY KEY, intent TEXT UNIQUE NOT NULL,plan TEXT NOT NULL,
              digest TEXT NOT NULL,state TEXT NOT NULL, reserved INTEGER NOT NULL,lease TEXT, until REAL,
              created TEXT, updated TEXT, reason TEXT, artifact TEXT, result TEXT);
            CREATE TABLE effects (run TEXT NOT NULL,step TEXT NOT NULL, request TEXT NOT NULL, status TEXT NOT NULL,
              allowance INTEGER, response TEXT, receipt TEXT, created TEXT, updated TEXT, PRIMARY KEY(run,step));
            CREATE TABLE events(seq INTEGER PRIMARY KEY,run TEXT,at TEXT,what TEXT);
            """)
            db.execute(
                "INSERT INTO setup VALUES (?,?)",
                (encode(profile), digest([profile, str(self.workspace)])),
            )

    @contextmanager
    def tx(self):
        private(self.root, True)
        private(self.db)
        conn = None
        try:
            conn = sqlite3.connect(self.db, timeout=10, isolation_level=None)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA synchronous=FULL")
            conn.execute("BEGIN IMMEDIATE")
            yield conn
            conn.commit()
        except sqlite3.Error as ex:
            raise ValueError(
                "Task log unavailable. Retain it and inspect before another attempt."
            ) from ex
        finally:
            if conn:
                conn.close()

    @staticmethod
    def closed(db):
        return bool(
            db.execute(
                "SELECT 1 FROM events WHERE what='cloud closed' LIMIT 1"
            ).fetchone()
        )

    def close_cloud(self, reason="closed by operator"):
        with self.tx() as db:
            if not self.closed(db):
                self.log(db, "workspace", reason)
                self.log(db, "workspace", "cloud closed")
                from .advice_run import pending

                for run in pending(db):  # Their advice can’t run any more.
                    self._retain_attempts(db, run)

    def save_core(self, run, lease, data):
        """Seal a reading inside a job that isn’t complete, as versions before the separate
        advice step did. New jobs complete their review instead. Stored ones must still open."""
        require(isinstance(data, dict) and data, "Supply the core reading.")
        raw = encode(data)
        with self.tx() as db:
            row = self.owned(db, run, lease)
            from .fact_store import verify

            verify(self, run, db)
            db.execute(
                "CREATE TABLE IF NOT EXISTS review_cores "
                "(run TEXT PRIMARY KEY, body TEXT NOT NULL, seal TEXT NOT NULL)"
            )
            existing = self._core(db, row)
            if existing is not None:
                require(
                    encode(existing) == raw, "The original reading must stay unchanged."
                )
                return
            db.execute(
                "INSERT INTO review_cores VALUES(?,?,?)",
                (run, raw, digest([run, row["digest"], raw])),
            )
            self.log(db, run, "core saved")

    @staticmethod
    def _core(db, row):
        if row["state"] not in ("running", "failed", "reconcile", "reconciled"):
            return None
        if not table_exists(db, "review_cores"):
            return None
        run = row["run"]
        rec = db.execute(
            "SELECT body,seal FROM review_cores WHERE run=?", (run,)
        ).fetchone()
        if rec is None:
            return None
        require(
            digest([run, row["digest"], rec["body"]]) == rec["seal"],
            "The original reading does not match its receipt.",
        )
        return decode(rec["body"])

    def core(self, run):
        with self.tx() as db:
            return self._core(db, self.record(run, db))

    @staticmethod
    def _discard_core(db, run, *, keep_selection=False):
        if table_exists(db, "review_cores"):
            db.execute("DELETE FROM review_cores WHERE run=?", (run,))
        if not keep_selection and table_exists(db, "advice_selections"):
            db.execute("DELETE FROM advice_selections WHERE run=?", (run,))

    def _check(self, db, plan):
        require(
            isinstance(plan, dict)
            and type(plan.get("limits")) is dict
            and all(type(v) is int and v > 0 for v in plan["limits"].values())
            and type(self.profile.get("cap")) is int
            and self.profile["cap"] >= 0,
            "Invalid budget amounts.",
        )
        handle(plan.get("intent"))
        exists = db.execute(
            "SELECT * FROM tasks WHERE intent=?", (plan["intent"],)
        ).fetchone()
        if exists:
            require(
                exists["digest"] == digest(plan),
                "That request changed. Inspect its earlier run and give a new intent to a deliberate revision.",
            )
            return exists["run"]
        require(
            not plan["limits"] or not self.closed(db),
            "Cloud spending is closed. Reopen local results only.",
        )
        reserved = db.execute("SELECT coalesce(sum(reserved),0) FROM tasks").fetchone()[
            0
        ]
        require(
            not plan["limits"]
            or reserved + sum(plan["limits"].values()) <= self.profile["cap"],
            "Not enough budget. No work submitted.",
        )
        return None

    def preview(self, plan):
        with self.tx() as db:
            return self._check(db, plan)

    @staticmethod
    def log(db, run, event):
        db.execute("INSERT INTO events(run,at,what) VALUES(?,?,?)", (run, now(), event))

    def enqueue(self, plan, confirm):
        require(
            confirm == digest(plan),
            "Preview the current files, settings and limits first.",
        )
        with self.tx() as db:
            if prior := self._check(db, plan):
                return prior
            r = "job-" + secrets.token_hex(10)
            db.execute(
                "INSERT INTO tasks(run,intent,plan,digest,state,reserved,created,updated) VALUES (?,?,?,?,?,?,?,?)",
                (
                    r,
                    plan["intent"],
                    encode(plan),
                    confirm,
                    "queued",
                    sum(plan["limits"].values()),
                    now(),
                    now(),
                ),
            )
            self.log(db, r, "queued")
            return r

    def record(self, run, db=None):
        if db is None:
            with self.tx() as db:
                return self.record(run, db)
        row = db.execute("SELECT * FROM tasks WHERE run=?", (handle(run),)).fetchone()
        require(row, "Unknown run in this workspace.")
        require(
            digest(row["plan"].encode()) == row["digest"], "Stored request changed."
        )
        return row

    def _quota(self, db, run):
        from . import advice_run

        row = self.record(run, db)
        if row["state"] == "completed":
            wait = advice_run.refusal(self, db, run)
            return wait and dict(
                wait, confirm=advice_run.view(self, db, row)["confirm"]
            )
        if row["state"] != "failed" or row["reason"] != QUOTA_REJECTION:
            return None
        import math

        attempt = db.execute(
            "SELECT * FROM refusals WHERE run=? ORDER BY seq DESC LIMIT 1", (run,)
        ).fetchone()
        require(attempt, "Missing provider refusal.")
        return dict(
            step=attempt["step"],
            retry_after=max(0, math.ceil(attempt["until"] - time.time())),
            confirm=digest([row["digest"], dict(attempt)]),
        )

    def requeue_refused(self, run, confirm):
        """Hosted: the account must still hold the full original job reservation."""
        with self.tx() as db:
            quota = self._quota(db, run)
            require(
                quota
                and confirm == quota["confirm"]
                and quota["retry_after"] == 0
                and not self.closed(db),
                "Check the refused step and retry delay before resuming.",
            )
            row = self.record(run, db)
            require(
                not db.execute(
                    "SELECT 1 FROM effects WHERE run=? AND status!='received'", (run,)
                ).fetchone(),
                "An unknown dispatch cannot be resumed.",
            )
            maximum = sum(decode(row["plan"])["limits"].values())
            others = db.execute(
                "SELECT coalesce(sum(reserved),0) FROM tasks WHERE run<>?", (run,)
            ).fetchone()[0]
            require(
                others + maximum <= self.profile["cap"],
                "Insufficient reserve to resume.",
            )
            db.execute(
                "UPDATE tasks SET state='queued',reserved=?,updated=?,reason=NULL WHERE run=?",
                (maximum, now(), run),
            )
            self.log(db, run, "explicit quota recovery")

    def _record_refusal(self, r, lease, step, key, retry_after):
        """Commit the failed state and the non-delivery together, before releasing ownership."""
        with self.tx() as db:
            self.holder(db, r, lease, step)
            require(
                db.execute(
                    "DELETE FROM effects WHERE run=? AND step=? AND request=? AND status='in_doubt'",
                    (r, step, key),
                ).rowcount
                == 1,
                "Cannot identify the refused attempt.",
            )
            db.execute(
                "CREATE TABLE IF NOT EXISTS refusals(seq INTEGER PRIMARY KEY,run TEXT,step TEXT,request TEXT,until REAL)"
            )
            db.execute(
                "INSERT INTO refusals(run,step,request,until) VALUES (?,?,?,?)",
                (r, step, key, time.time() + retry_after),
            )
            if self.record(r, db)["state"] == "completed":
                from .advice_run import refuse

                refuse(db, r)
            else:
                db.execute(
                    "UPDATE tasks SET state='failed',lease=NULL,until=NULL,updated=?,reason=? WHERE run=?",
                    (now(), QUOTA_REJECTION, r),
                )
                self._retain_attempts(db, r)
            self.log(db, r, "quota refused " + step)

    def status(self, run=None):
        from . import advice_run

        with self.tx() as db:

            def brief(row):
                fields = ("run", "intent", "state", "created", "updated", "reason")
                stat = {k: row[k] for k in fields}
                stat["metering"] = self.profile.get("metering", "ceiling")
                stat["reserved_microusd"] = row["reserved"]
                stat["reserved_usd"] = row["reserved"] / 1e6
                stat["manual_resume"] = row["state"] == "failed" and (
                    not decode(row["plan"]).get("advanced", bool(row["reserved"]))
                    or not self.closed(db)
                )
                if row["state"] == "failed" and (limit := self._quota(db, row["run"])):
                    stat["rate_limit"] = limit
                    if limit["retry_after"]:
                        stat["manual_resume"] = False
                stat["may_resume"] = row["state"] == "queued" or (
                    row["state"] == "running" and row["until"] <= time.time()
                )
                if (
                    row["state"] == "running"
                    and stat["may_resume"]
                    and db.execute(
                        "SELECT 1 FROM effects WHERE run=? AND status='in_doubt'",
                        (row["run"],),
                    ).fetchone()
                ):
                    stat["state"] = "reconcile"
                    stat["may_resume"] = False
                if advice := advice_run.view(self, db, row):
                    stat["advice"] = advice
                    if row["state"] == "completed":
                        stat["may_resume"] = advice["may_resume"]
                        stat["manual_resume"] = advice["manual_resume"]
                        if limit := self._quota(db, row["run"]):
                            stat["rate_limit"] = limit
                return stat

            if run:
                row = self.record(run, db)
                hist = [
                    dict(i)
                    for i in db.execute(
                        "SELECT step,status,receipt,request,allowance AS ceiling_microusd,updated "
                        "FROM effects WHERE run=? ORDER BY rowid",
                        (run,),
                    )
                ]
                return dict(
                    brief(row),
                    steps=hist,
                    events=[
                        dict(i)
                        for i in db.execute(
                            "SELECT at,what FROM events WHERE run=? ORDER BY seq",
                            (run,),
                        )
                    ],
                )
            rows = list(
                db.execute(
                    "SELECT run,intent,state,created,updated,reason,reserved,until,plan,digest FROM tasks ORDER BY rowid DESC"
                )
            )
            total = sum(row["reserved"] for row in rows)
            closed = self.closed(db)
            return dict(
                count=len(rows),
                cloud_closed=closed,
                jobs=list(map(brief, rows)),
                reserved_microusd=total,
                reserved_usd=total / 1e6,
                available_usd=0
                if closed
                else max(0, self.profile["cap"] - total) / 1e6,
                metering=self.profile.get("metering", "ceiling"),
                limit_usd=self.profile["cap"] / 1e6,
            )

    @staticmethod
    def _retain_attempts(db, run):
        """Keep the entire reservation while even one delivery is uncertain."""
        from .settlement import retain

        retain(db, run)

    def pending(self):
        """Never load completed reviews, ad copy or vectors on the idle path.

        Main reviews come first. Nothing an adviser does may delay the next one."""
        from .advice_run import pending as waiting

        with self.tx() as db:
            return [
                r[0]
                for r in db.execute(
                    """SELECT run FROM tasks AS t WHERE
                (state='queued' OR (state='running' AND until<=?))
                AND NOT EXISTS (SELECT 1 FROM effects e WHERE e.run=t.run AND e.status='in_doubt')
                ORDER BY rowid""",
                    (time.time(),),
                )
            ] + waiting(db), self.closed(db)

    def claim(self, run, *, recover=False, observe_busy=False):
        with self.tx() as db:
            row = self.record(run, db)
            if observe_busy and (
                row["state"] == "completed"
                or (row["state"] == "running" and row["until"] > time.time())
            ):
                return None
            require(
                row["state"] == "queued"
                or (recover and row["state"] == "failed")
                or (row["state"] == "running" and row["until"] <= time.time()),
                "No work to claim. Inspect the current run.",
            )
            if db.execute(
                "SELECT 1 FROM effects WHERE run=? AND status='in_doubt'", (run,)
            ).fetchone():
                db.execute(
                    "UPDATE tasks SET state='reconcile',reason='Uncertain remote attempt. Inspect prior receipts before proceeding.',lease=NULL,until=NULL WHERE run=?",
                    (run,),
                )
                self.log(db, run, "reconcile")
                return None
            if row["state"] == "failed":
                quota = self._quota(db, run)
                require(
                    not quota or quota["retry_after"] == 0,
                    "The provider's retry delay has not elapsed.",
                )
                limits = decode(row["plan"])["limits"]
                covered = {
                    r[0]
                    for r in db.execute(
                        "SELECT step FROM effects WHERE run=? AND status='received'",
                        (run,),
                    )
                }
                maximum = row["reserved"] + sum(
                    v for k, v in limits.items() if k not in covered
                )
                pending = db.execute(
                    "SELECT coalesce(sum(reserved),0) FROM tasks WHERE run<>?", (run,)
                ).fetchone()[0]
                require(not limits or not self.closed(db), "Cloud spending is closed.")
                require(
                    maximum + pending <= self.profile["cap"],
                    "Insufficient budget to resume unstarted steps.",
                )
                db.execute(
                    "UPDATE tasks SET reserved=?,reason=NULL WHERE run=?",
                    (maximum, run),
                )
                self.log(db, run, "explicit recovery")
            key = secrets.token_hex(20)
            db.execute(
                "UPDATE tasks SET state='running',lease=?,until=?,updated=? WHERE run=?",
                (key, time.time() + LEASE, now(), run),
            )
            self.log(db, run, "worker claimed")
            return key

    def owned(self, db, r, lease):
        row = self.record(r, db)
        require(
            lease
            and row["state"] == "running"
            and row["lease"] == lease
            and row["until"] > time.time(),
            "Worker no longer owns this task.",
        )
        return row

    def holder(self, db, r, lease, step):
        """The main worker owns the review. After that the adviser owns only its own steps."""
        row = self.record(r, db)
        if row["state"] != "completed":
            return self.owned(db, r, lease)
        from .advice_run import owned

        owned(db, r, lease, step)
        return row

    def advance(
        self, r, lease, state, reason=None, artifact=None, result=None, *, advice=False
    ):
        """Close the main part of a job. With `advice` its optional step starts to wait."""
        require(
            state in TERMINAL | {"awaiting_reading"}
            and (not advice or state == "completed"),
            "Invalid change.",
        )
        with self.tx() as db:
            self.owned(db, r, lease)
            if db.execute(
                "SELECT 1 FROM effects WHERE run=? AND status='in_doubt'", (r,)
            ).fetchone():
                state = "reconcile"
                reason = "Delivery unknown. Hold the reserve and inspect the provider receipt."
            if state == "completed":
                from .fact_store import verify

                verify(self, r, db)
                require(
                    result and artifact and artifact == digest(encode(result).encode()),
                    "Missing artifact.",
                )
            else:
                result = artifact = None
            db.execute(
                "UPDATE tasks SET state=?,lease=NULL,until=NULL,updated=?,reason=?,artifact=?,result=? WHERE run=?",
                (state, now(), reason, artifact, encode(result) if result else None, r),
            )
            if state in ("completed", "stale"):
                self._discard_core(db, r, keep_selection=state == "completed")
            if advice and state == "completed":
                from .advice_run import start

                start(db, r)
            if state in ("completed", "stale", "failed"):
                self._retain_attempts(db, r)
            self.log(db, r, state)

    def cancel(self, r):
        with self.tx() as db:
            row = self.record(r, db)
            if row["state"] == "completed":
                from . import advice_run

                if advice_run.cancel(self, db, r):
                    return
            require(
                row["state"] != "completed",
                "A completed result cannot be cancelled. Use revoke to withdraw access.",
            )
            db.execute(
                "UPDATE tasks SET state='cancelled',lease=NULL,until=NULL,updated=?,reason='Cancelled. Prior exposure retained.' WHERE run=?",
                (now(), r),
            )
            self._retain_attempts(db, r)
            self._discard_core(db, r)
            self.log(db, r, "cancelled")

    def revoke(self, r):
        with self.tx() as db:
            self.record(r, db)
            db.execute(
                "UPDATE tasks SET state='stale',lease=NULL,until=NULL,updated=?,result=NULL,reason='Permission withdrawn.' WHERE run=?",
                (now(), r),
            )
            db.execute("UPDATE effects SET response=NULL WHERE run=?", (r,))
            from .advice_run import discard

            discard(db, r)
            self._retain_attempts(db, r)
            self._discard_core(db, r)
            self.log(db, r, "revoked")

    def opening(self, r, observation):
        with self.tx() as db:
            row = self.record(r, db)
            require(
                row["state"] == "awaiting_reading" and not row["result"],
                "Already recorded or closed.",
            )
            db.execute(
                "UPDATE tasks SET result=?,updated=? WHERE run=?",
                (encode(dict(opening=observation)), now(), r),
            )
            self.log(db, r, "opening recorded")

    def submit(self, r, answers):
        with self.tx() as db:
            row = self.record(r, db)
            require(
                row["state"] == "awaiting_reading",
                "This task is not waiting for a reading.",
            )
            require(
                not row["result"]
                or decode(row["result"])["opening"] == answers["opening"],
                "The earlier opening must remain unchanged.",
            )
            db.execute(
                "UPDATE tasks SET state='queued',result=?,updated=? WHERE run=?",
                (encode(answers), now(), r),
            )
            self.log(db, r, "manual reading attached")

    def effect(
        self,
        r,
        lease,
        step,
        request,
        send,
        *,
        before,
        at_reservation=None,
        meter_model=None,
    ):
        """Reserve exactly one planned request. An unknown reply is never re-sent."""
        from . import advice_run

        key = digest(request)
        with self.tx() as db:
            row = self.holder(db, r, lease, step)
            plan = decode(row["plan"])
            require(step in plan["limits"], "This step was not authorized.")
            past = db.execute(
                "SELECT * FROM effects WHERE run=? AND step=?", (r, step)
            ).fetchone()
            if table_exists(db, "refusals"):
                refused = db.execute(
                    "SELECT request FROM refusals WHERE run=? AND step=? ORDER BY seq DESC LIMIT 1",
                    (r, step),
                ).fetchone()
                require(
                    not refused or refused["request"] == key,
                    "The refused request changed.",
                )
            if past:
                require(
                    past["request"] == key
                    and past["status"] == "received"
                    and digest(past["response"].encode()) == past["receipt"],
                    "Stored request or response does not match.",
                )
                return decode(past["response"])
        before()
        require(digest(request) == key, "Request changed during preparation.")
        with self.tx() as db:
            advising = self.holder(db, r, lease, step)["state"] == "completed"
            require(not self.closed(db), "Cloud spending is closed.")
            if at_reservation is not None:
                at_reservation()
            db.execute(
                "INSERT INTO effects VALUES(?,?,?,'in_doubt',?,NULL,NULL,?,?)",
                (r, step, key, plan["limits"][step], now(), now()),
            )
            if advising:
                advice_run.extend(db, r)
            else:
                db.execute(
                    "UPDATE tasks SET until=?,updated=? WHERE run=?",
                    (time.time() + LEASE, now(), r),
                )
            self.log(db, r, "reserved " + step)
        try:
            value = send()
        except RateLimited as exc:
            self._record_refusal(r, lease, step, key, exc.retry_after)
            raise
        text = encode(value)
        with self.tx() as db:
            from .settlement import record_usage, late_delivery

            receipt = digest(text.encode())
            state = self.record(r, db)["state"]
            if advising and state == "completed":
                state = advice_run.record(db, r)["state"]
            changed = db.execute(
                "UPDATE effects SET status='received',response=?,receipt=?,updated=? WHERE run=? AND step=? AND request=? AND status='in_doubt'",
                (
                    text if state == "running" else None,
                    receipt,
                    now(),
                    r,
                    step,
                    key,
                ),
            ).rowcount
            if not changed:
                late_delivery(self, db, r, step, receipt)
            elif self.profile.get("metering") == "verified" and meter_model:
                record_usage(
                    db, r, step, key, receipt, meter_model, value, plan["limits"][step]
                )
            if state in ("cancelled", "stale", "reconcile"):
                # The provider has now replied. Hold its step, release only unstarted work.
                self._retain_attempts(db, r)
            self.log(db, r, "receipt " + step)
        with self.tx() as db:
            self.holder(db, r, lease, step)
        return value
