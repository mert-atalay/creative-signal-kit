"""Bounded per-job checkpoints. Only the operator can bootstrap the admission index."""

from contextlib import contextmanager

from src.creative_signal import advice_run
from src.creative_signal.operations import (
    Ledger,
    decode,
    digest,
    encode,
    private,
    require,
    output,
)

MIB = 1024 * 1024
MAX_IMAGE = 8 * MIB
MAX_DATABASE = 8 * MIB
MAX_ACCOUNT = 2 * MIB
MAX_PAIRS = 2000


class Retry(Exception):
    """Infrastructure conflict or uncertain checkpoint. Reopen fresh storage first."""


def encoded(value):
    return encode(value).encode("utf8")


class Account:
    """One opaque intent has one grant, one private ledger, one budget reservation."""

    def __init__(self, store, binding):
        self.store = store
        self.binding = binding
        raw, self.version = store.read("account.json", MAX_ACCOUNT)
        self.state = decode(raw)
        self.profile = self.state["profile"]
        require(
            digest(self.profile) == binding and self.profile["dataset"] is None,
            "Check the approved deployment profile.",
        )
        self.jobs = self.state["jobs"]
        require(
            isinstance(self.jobs, dict)
            and len(self.jobs) <= MAX_PAIRS
            and all(
                type(v["held"]) is int and v["held"] >= 0 for v in self.jobs.values()
            ),
            "Check the admission index.",
        )

    def commit(self):
        data = encoded(self.state)
        require(len(data) <= MAX_ACCOUNT, "Admission index full.")
        self.version = self.store.cas("account.json", data, self.version)

    def can_send(self):
        require(
            self.state["closed"] is False and self.store.version("stop.json") == 0,
            "Account is closed.",
        )

    def halt(self):
        # These are independent barriers. A missing create privilege on the stop
        # marker must never prevent the monotone close on the admission object.
        fenced = False
        try:
            self.store.cas("stop.json", encoded({"closed": True}), 0)
            fenced = True
        except Exception:
            try:
                fenced = bool(self.store.version("stop.json"))
            except Exception:
                pass
        for _ in range(3):
            try:
                fresh = Account(self.store, self.binding)
                if fresh.state["closed"]:
                    return
                fresh.state["closed"] = True
                fresh.commit()
                return
            except Exception:
                continue
        if not fenced:
            raise Retry("No durable stop receipt. Keep the current job fenced.")

    def begin(self, intent):
        """One active run for this bounded pilot, persisted before any dispatch.

        A queue setting alone does not serialize two deliveries. A crashed
        worker cannot self-release the permit through a lease timeout.
        """
        self.can_send()
        run = self.jobs[intent]["run"]
        require(bool(run), "Missing bound job.")
        active = self.state.get("active")
        if active is None:
            self.state["active"] = run
            self.commit()
        elif active != run:
            raise Retry("A prior review is active or needs reconciliation.")

    def check_active(self, run):
        self.can_send()
        require(self.state.get("active") == run, "Work permit is no longer current.")

    def check(self, intent, grant, maximum, plan):
        self.can_send()
        reserved = sum(j["held"] for j in self.jobs.values())
        if intent in self.jobs:
            ref = self.jobs[intent]
            require(
                ref["grant"] == grant
                and ref.get("maximum") == maximum
                and ref.get("plan") == plan,
                "Intent already bound to a different request or allowance.",
            )
            return
        require(
            len(self.jobs) < MAX_PAIRS and reserved + maximum <= self.profile["cap"],
            "Admission limit reached. Keep the existing ledger.",
        )

    def reserve(self, intent, grant, maximum, plan, content):
        self.check(intent, grant, maximum, plan)
        if intent not in self.jobs:
            self.jobs[intent] = dict(
                grant=grant, held=maximum, run=None, maximum=maximum, plan=plan
            )
            self.jobs[intent]["grant_content"] = content
            self.commit()

    def hold_again(self, intent, amount):
        """Repeating a missing advice step needs its money back first, inside the first grant."""
        self.can_send()
        ref = self.jobs[intent]
        others = sum(j["held"] for k, j in self.jobs.items() if k != intent)
        require(
            amount <= ref["maximum"] and others + amount <= self.profile["cap"],
            "Admission limit reached. Keep the existing ledger.",
        )
        if amount > ref["held"]:
            ref["held"] = amount
            self.commit()

    def finish(self, intent, log):
        ref = self.jobs[intent]
        row = log.record(ref["run"])
        # Reassert a durable stop after an earlier interruption. The caller may
        # read prior results without silently opening the account again.
        if log.status()["cloud_closed"]:
            self.halt()
            return
        if row["state"] not in ("completed", "stale", "cancelled", "failed"):
            return
        status = log.status(ref["run"])
        advice = status.get("advice")
        unclear = [
            r["step"]
            for r in status["steps"]
            if r["status"] in ("in_doubt", "late_review")
        ]
        # An unclear advice request keeps its money on hold. It doesn't stop the next
        # main review, because the review it belongs to is complete and saved.
        if any(
            row["state"] != "completed" or s not in advice_run.STEPS for s in unclear
        ):
            return
        if advice and advice["may_resume"]:
            return
        # A stale concurrent generation cannot unlock a different active job.
        changed = False
        if self.state.get("active") == ref["run"]:
            self.state.pop("active")
            changed = True
        if row["state"] != "failed" and row["reserved"] < ref["held"]:
            ref["held"] = row["reserved"]
            changed = True
        # An older copy of the job file has fewer requests in it. See Desk.load.
        if changed and len(status["steps"]) > ref.get("sent", 0):
            ref["sent"] = len(status["steps"])
        # Written only together with the line above, so a repeated delivery costs no write.
        if changed and row["state"] == "completed":
            self.state["last_completed"] = dict(run=ref["run"], at=row["updated"])
            if advice:
                self.state["last_advice"] = dict(
                    run=ref["run"], at=advice["updated"], state=advice["state"]
                )
        if changed:
            self.commit()


class Checkpoints(Ledger):
    """Lost writes poison this request, including error handlers that might try to save."""

    single_grant = True

    def __init__(self, ws, account, intent, access, guard, *, initial=False):
        self.defer_claim = False
        self.account = account
        self.intent = intent
        self.key = "jobs/" + intent + ".sqlite"
        self.guard = guard
        self.cloud_access = access
        self.poisoned = False
        self.generation = 0
        self.persist = False
        if initial:
            super().__init__(ws, account.profile)
        else:
            data, self.generation = account.store.read(self.key, MAX_DATABASE)
            place = ws / ".signal"
            place.mkdir(mode=0o700)
            output(place / "tasks.sqlite", data)
            super().__init__(ws)
            require(self.profile == account.profile, "Profile changed.")
            self.persist = True

    def checkpoint(self):
        if self.poisoned:
            raise Retry("Reopen a fresh checkpoint.")
        self.poisoned = True
        private(self.db)
        if self.db.stat().st_size > MAX_DATABASE:
            raise Retry("Checkpoint size limit. Inspect stored receipts.")
        self.generation = self.account.store.cas(
            self.key, self.db.read_bytes(), self.generation
        )
        self.poisoned = False
        self.persist = True

    @contextmanager
    def tx(self):
        if self.poisoned:
            raise Retry("State uncertain.")
        with super().tx() as db:
            start = db.total_changes
            schema = db.execute("PRAGMA schema_version").fetchone()[0]
            yield db
            write = (
                start != db.total_changes
                or schema != db.execute("PRAGMA schema_version").fetchone()[0]
            )
        if self.persist and write and not self.defer_claim:
            self.checkpoint()

    def claim(self, run, **kwargs):
        # The lease is local until its first reservation (or terminal write).
        # The generation precondition still decides which worker can dispatch.
        self.defer_claim = True
        try:
            lease = super().claim(run, **kwargs)
        finally:
            self.defer_claim = False
        if lease is None and self.record(run)["state"] == "reconcile":
            self.checkpoint()
        return lease

    def close_cloud(self, reason="closed by operator"):
        # Stop admissions for all pairs, not just the one that reported the anomaly.
        try:
            super().close_cloud(reason)
        finally:
            # Even a failed per-job checkpoint must attempt both global barriers.
            self.account.halt()

    def effect(self, run, lease, step, request, send, **kwargs):
        if step in ("first-right", "label-right"):
            # The left response is a receipt from this exact grant, never
            # another account, job, scope, model or media revision.
            with self.tx() as db:
                row = self.owned(db, run, lease)
                plan = decode(row["plan"])
                left = step.split("-")[0] + "-left"
                receipt = db.execute(
                    "SELECT * FROM effects WHERE run=? AND step=?", (run, left)
                ).fetchone()
                if (
                    plan["media"][0] == plan["media"][1]
                    and receipt
                    and receipt["request"] == digest(request)
                ):
                    require(
                        step in plan["limits"]
                        and run == self.account.jobs[self.intent]["run"]
                        and receipt["status"] == "received"
                        and receipt["response"]
                        and digest(receipt["response"].encode()) == receipt["receipt"],
                        "The existing receipt changed.",
                    )
                    answer = decode(receipt["response"])
                    require(
                        answer.get("modelVersion") == kwargs["meter_model"],
                        "Wrong model receipt.",
                    )
                    # No new reservation or paid step. Existing job evidence
                    # stays within the approved arm and is rechecked on replay.
                    return answer

        def guarded():
            # Parent commits in_doubt via tx() before this line is reachable.
            self.guard()
            self.owned_check(run, lease, step)
            return send()

        # Notice a withdrawn grant before the reservation too. Otherwise a request that
        # never left would look like one with an unclear receipt and block the others.
        checked = kwargs["before"]
        kwargs["before"] = lambda: (self.guard(), checked())

        return super().effect(run, lease, step, request, guarded, **kwargs)

    def owned_check(self, run, lease, step):
        with self.tx() as db:
            self.holder(db, run, lease, step)
