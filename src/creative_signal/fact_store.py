"""Immutable local per-ad evidence. No shared or process-global cache."""

from contextlib import closing, contextmanager
import os
from pathlib import Path
import re
import sqlite3
import sys
import time

from .operations import Ledger, decode, digest, encode, private, require, table_exists

VERSION = "single-ad-v1"


class FactStore:
    """Append JSON values to a private store. The caller supplies the scoped revision digest.

    Bind the digest to rights, tenant, model, schema, prompt and all evidence. Use
    receipt pointers instead of copying data subject to revocation (see single).
    The checksum detects corruption, not adversarial rewrites by the file owner.
    """

    def __init__(self, root):
        root = Path(root).absolute()
        # Only map the two system aliases used for macOS temporary directories.
        # A caller's own links must never redirect even the initial mkdir.
        if sys.platform == "darwin":
            for alias in (Path("/tmp"), Path("/var")):
                target = Path("/private") / alias.name
                if root.is_relative_to(alias) and alias.resolve() == target:
                    root = target / root.relative_to(alias)
                    break
        require(root.resolve() == root, "Check private files and links.")
        root.mkdir(mode=0o700, parents=True, exist_ok=True)
        private(root, True)
        self.path = root / "facts.sqlite"
        self.binding = digest([VERSION, str(root)])
        try:
            os.close(os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))
        except FileExistsError:
            pass
        with self._tx() as db:
            db.execute("CREATE TABLE IF NOT EXISTS identity(binding TEXT NOT NULL)")
            row = db.execute("SELECT binding FROM identity").fetchall()
            if not row:
                db.execute("INSERT INTO identity VALUES (?)", (self.binding,))
                db.execute(
                    "CREATE TABLE facts(k TEXT PRIMARY KEY,payload TEXT NOT NULL,seal TEXT NOT NULL)"
                )
            require(
                row in ([], [(self.binding,)]), "Different evidence store or version."
            )

    @contextmanager
    def _tx(self):
        private(self.path.parent, True)
        private(self.path)
        try:
            with closing(
                sqlite3.connect(self.path, isolation_level=None, timeout=10)
            ) as db:
                db.execute("PRAGMA synchronous=FULL")
                db.execute("BEGIN IMMEDIATE")
                yield db
                db.execute("COMMIT")
        except sqlite3.Error as exc:
            raise ValueError("Could not verify the private evidence store.") from exc

    def _read(self, db, key):
        require(
            isinstance(key, str) and re.fullmatch("[0-9a-f]{64}", key),
            "Expected a revision digest.",
        )
        require(
            db.execute("SELECT binding FROM identity").fetchall() == [(self.binding,)],
            "Wrong evidence store.",
        )
        row = db.execute("SELECT payload,seal FROM facts WHERE k=?", (key,)).fetchone()
        if row is not None:
            require(
                row[1] == digest([self.binding, key, row[0]]),
                "Stored evidence changed.",
            )
            return row[0]

    def get(self, key):
        with self._tx() as db:
            raw = self._read(db, key)
            return None if raw is None else decode(raw)

    def put(self, key, value):
        raw = encode(value)
        require(decode(raw) == value, "Expected lossless JSON.")
        with self._tx() as db:
            old = self._read(db, key)
            if old is not None:
                require(old == raw, "Conflicting evidence for the same revision.")
                return False
            db.execute(
                "INSERT INTO facts VALUES (?,?,?)",
                (key, raw, digest([self.binding, key, raw])),
            )
            return True


def _key(plan, lane, side, request):
    context = {
        k: plan[k]
        for k in (
            "contract",
            "recipe",
            "interpretation",
            "profile",
            "scope",
            "market",
            "assignment",
        )
    }
    if plan.get("compact_reader"):
        context["compact_reader"] = True
    revision = plan["media"][("left", "right").index(side)]
    return digest([VERSION, lane, context, revision, request])


def _reference(db, run, step, key, origin, source, receipt):
    seal = digest([VERSION, run, step, key, origin, source, receipt])
    db.execute(
        "INSERT INTO single_facts VALUES (?,?,?,?,?,?,?)",
        (run, step, key, origin, source, receipt, seal),
    )


class _Unavailable(ValueError):
    """An earlier grant or its original assets are no longer available."""


def verify(log, run, db=None):
    """Recheck the complete chain of earlier grants, inside the caller's transaction.

    Provider receipts remain owned by their original task. A downstream result
    or snapshot cannot become a new source of permission just because it saved
    a copy of a label. Hosted ledgers intentionally have no cross-job reads.
    """
    if type(log) is not Ledger:
        return
    if db is None:
        with log.tx() as conn:
            return verify(log, run, conn)
    from . import studio_read

    indexed = table_exists(db, "single_facts")
    todo, seen = [run], set()
    while todo:
        name = todo.pop()
        if name in seen:
            continue
        seen.add(name)
        row = log.record(name, db)
        plan = decode(row["plan"])
        if name != run:
            if row["state"] != "completed":
                raise _Unavailable("An earlier grant was withdrawn.")
            require(
                row["result"] and digest(row["result"].encode()) == row["artifact"],
                "Earlier review changed.",
            )
            try:
                studio_read.scope_view(log, plan, historical=True)
            except (ValueError, TypeError, KeyError, OSError) as exc:
                raise _Unavailable("An earlier source changed.") from exc
        for peer in plan.get("history", []):
            parent = log.record(peer["run"], db)
            if parent["state"] != "completed" or parent["artifact"] != peer["receipt"]:
                raise _Unavailable("Earlier peer changed.")
            todo.append(peer["run"])
        # Reuse events are independent witnesses if the index is lost or truncated.
        reused = {
            r[0]
            for r in db.execute(
                "SELECT substr(what,8) FROM events WHERE run=? AND what LIKE 'reused %'",
                (name,),
            )
        }
        entries = (
            list(
                db.execute(
                    "SELECT * FROM single_facts WHERE run=? AND (origin<>run OR source<>step)",
                    (name,),
                )
            )
            if indexed
            else []
        )
        require(reused == {v["step"] for v in entries}, "Missing evidence reference.")
        for v in entries:
            step, key, origin, source, receipt = (
                v[k] for k in ("step", "k", "origin", "source", "receipt")
            )
            require(
                v["seal"]
                == digest([VERSION, name, step, key, origin, source, receipt]),
                "The saved evidence reference changed.",
            )
            effect = db.execute(
                "SELECT * FROM effects WHERE run=? AND step=?", (origin, source)
            ).fetchone()
            parent = log.record(origin, db)
            if origin != name and parent["state"] != "completed":
                raise _Unavailable("The source of a reused reading was withdrawn.")
            require(
                effect
                and effect["status"] == "received"
                and effect["response"]
                and digest(effect["response"].encode()) == effect["receipt"] == receipt,
                "The reused receipt changed.",
            )
            lane, _, side = step.partition("-")
            require(
                lane in ("first", "label")
                and source in (lane + "-left", lane + "-right")
                and _key(plan, lane, side, effect["request"]) == key
                and _key(
                    decode(parent["plan"]),
                    lane,
                    source.partition("-")[2],
                    effect["request"],
                )
                == key,
                "Reused evidence belongs to a different revision.",
            )
            todo.append(origin)


def _find(cloud, db, lane, side, request, fresh=None):
    """Only completed reads are shareable. A local retry stays bound to its own evidence."""
    from . import studio_read, studio_cloud

    log, run, step = cloud.log, cloud.r, lane + "-" + side
    task = log.owned(db, run, cloud.lease)
    plan = decode(task["plan"])
    require(plan["advanced"] and step in plan["limits"], "Single read not authorized.")
    key = _key(plan, lane, side, request)
    db.execute("""CREATE TABLE IF NOT EXISTS single_facts (
        run TEXT,step TEXT,k TEXT,origin TEXT,source TEXT,receipt TEXT,seal TEXT,
        PRIMARY KEY(run,step))""")
    db.execute("CREATE INDEX IF NOT EXISTS single_key ON single_facts(k)")
    pinned = db.execute(
        "SELECT * FROM single_facts WHERE run=? AND step=?", (run, step)
    ).fetchone()
    actual = db.execute(
        "SELECT * FROM effects WHERE run=? AND step=?", (run, step)
    ).fetchone()
    if actual:
        require(actual["request"] == request, "Single read request changed.")
    if pinned:
        require(
            pinned["k"] == key
            and bool(actual) == (pinned["origin"] == run and pinned["source"] == step),
            "The saved single read changed.",
        )
    # Serialize cold misses across workers without holding SQLite during a call.
    # A failed or expired lease cannot block a fresh task. Unknown delivery
    # on this task still goes through the ledger's reconciliation checks.
    db.execute("""CREATE TABLE IF NOT EXISTS single_targets (
        run TEXT,step TEXT,k TEXT, PRIMARY KEY(run,step))""")
    db.execute("CREATE INDEX IF NOT EXISTS target_key ON single_targets(k)")
    pending = None
    if not pinned and fresh is None:
        owner = db.execute(
            """SELECT 1 FROM single_targets a JOIN tasks t ON t.run=a.run
            WHERE a.k=? AND a.run<>? AND t.state='running' AND t.until>? LIMIT 1""",
            (key, run, time.time()),
        ).fetchone()
        require(not owner, "Another task is reading this ad. Resume when it finishes.")
        pending = db.execute(
            "SELECT k FROM single_targets WHERE run=? AND step=?", (run, step)
        ).fetchone()
        if pending:
            require(pending["k"] == key, "Pending single read changed.")
    # A billed attempt must first pass Ledger.effect, even if another task finished.
    if actual and fresh is None:
        return None
    rows = (
        [pinned]
        if pinned
        else db.execute(
            "SELECT * FROM single_facts WHERE k=? AND origin=run AND source=step ORDER BY rowid",
            (key,),
        )
    )
    prior = None
    for item in rows:
        origin, source, receipt = item["origin"], item["source"], item["receipt"]
        require(
            item["seal"]
            == digest(
                [VERSION, item["run"], item["step"], key, origin, source, receipt]
            ),
            "The saved evidence reference changed.",
        )
        owner = log.record(origin, db)
        if owner["state"] != "completed" and origin != run:
            require(not pinned, "Earlier reading withdrawn. Review a new revision.")
            continue
        source_plan = decode(owner["plan"])
        require(
            source in (lane + "-left", lane + "-right")
            and _key(source_plan, lane, source.split("-")[-1], request) == key,
            "Wrong evidence revision.",
        )
        if origin != run:
            try:
                studio_read.scope_view(log, source_plan)
            except (ValueError, KeyError, OSError, TypeError):
                require(not pinned, "Earlier source changed. Review a new revision.")
                continue
            try:
                verify(log, origin, db)
            except _Unavailable:
                require(not pinned, "An earlier grant changed. Review a new revision.")
                continue
        effect = db.execute(
            "SELECT * FROM effects WHERE run=? AND step=?", (origin, source)
        ).fetchone()
        require(
            effect
            and effect["request"] == request
            and effect["status"] == "received"
            and effect["response"]
            and digest(effect["response"].encode()) == effect["receipt"] == receipt,
            "The saved single read receipt changed.",
        )
        raw = decode(effect["response"])
        require(
            raw.get("modelVersion") == studio_cloud.reader_for(source_plan, source),
            "Unexpected prior reader.",
        )
        answer = studio_cloud.json_answer(raw)
        if prior is not None:
            require(
                digest(prior[0]) == digest(answer), "Conflicting single-ad evidence."
            )
        else:
            prior = (answer, origin, source, receipt)
    if fresh is not None:
        require(
            actual
            and actual["status"] == "received"
            and actual["response"]
            and digest(actual["response"].encode()) == actual["receipt"]
            and digest(studio_cloud.json_answer(decode(actual["response"])))
            == digest(fresh),
            "Single read is missing its original receipt.",
        )
        require(
            prior is None or digest(prior[0]) == digest(fresh),
            "Conflicting single-ad evidence.",
        )
        if not pinned:
            _reference(db, run, step, key, run, step, actual["receipt"])
        return fresh
    if prior is not None:
        if not pinned:
            _reference(db, run, step, key, *prior[1:])
            log.log(db, run, "reused " + step)
        return prior[0]
    if not pending:
        db.execute("INSERT INTO single_targets VALUES (?,?,?)", (run, step, key))


def single(cloud, side, body, *, lane="label"):
    """Read one ad. Hosted checkpoints keep their own per-run storage and permissions.

    Local hits reference the original verifiable effect, never a new billable step.
    Ordinary validation still runs on every response, including replays.
    """
    from . import studio_cloud

    require(
        lane in ("first", "label") and side in ("left", "right"),
        "Expected a single-ad step.",
    )
    step = lane + "-" + side
    hosted = getattr(type(getattr(cloud, "log", None)), "single_grant", False) is True
    if not hosted and type(getattr(cloud, "log", None)) is not Ledger:
        return cloud.generate(step, body)
    # Remove only the wrapper's pair-position marker, never any supplied copy.
    model = studio_cloud.reader_for(cloud.plan, step)
    wire = studio_cloud.generate_config(decode(encode(body)), model=model)
    first = wire["contents"][0]["parts"][0]
    if lane == "label" and first.get("text", "").startswith(side + " {"):
        first["text"] = "ad " + first["text"][len(side) + 1 :]
    if hosted:
        # Hosted stores authorize reuse within one exact job only.
        return cloud.generate(step, wire)
    request = digest(
        [
            studio_cloud.VERTEX,
            studio_cloud.route(cloud.profile, model),
            digest(wire),
        ]
    )
    studio_cloud.scope(cloud.profile)
    cloud.before()
    with cloud.log.tx() as db:
        prior = _find(cloud, db, lane, side, request)
    if prior is not None:
        return prior
    fresh = cloud.generate(step, wire)
    with cloud.log.tx() as db:
        return _find(cloud, db, lane, side, request, fresh)
