"""Private, tenant-scoped API and task handler. No access to external file names."""

from contextlib import contextmanager
from pathlib import Path
from threading import Lock
from types import SimpleNamespace
import shutil

from src.creative_signal import (
    adviser,
    advice_run,
    studio_cloud,
    studio_read,
    studio_run,
)
from src.creative_signal.operations import decode, digest, handle, private, require
from .store import Account, Checkpoints, MAX_IMAGE, MIB, Retry, encoded

WORKSPACE = (
    "brand.json",
    "taxonomy.json",
    "workspace.json",
    "brief.json",
    "criteria.json",
)
PAIR = {"left.png": MAX_IMAGE, "right.png": MAX_IMAGE, "copy.csv": 65536}
LOCAL = Lock()


def advice_grant(manifest):
    """Whether this grant permits the advice step. A grant without the field never does."""
    value = manifest.get("advice")
    if value is None:
        return False
    require(
        isinstance(value, dict)
        and set(value) == {"version", "adviser", "maximum_microusd"}
        and value["version"] == adviser.VERSION
        and value["adviser"] in adviser.CHOICES
        and type(value["maximum_microusd"]) is int
        and value["maximum_microusd"] >= 0,
        "Check the advice permission in the grant.",
    )
    if value["adviser"] == adviser.NONE:
        return False
    require(
        sum(studio_cloud.ALLOW[s] for s in advice_run.STEPS)
        <= value["maximum_microusd"],
        "The advice step costs more than this grant permits.",
    )
    return True


class Desk:
    """One stable local path per container. Only a single selected pair is materialized."""

    def __init__(self, root, store, binding, *, queue=None, access=None):
        self.root = Path(root).resolve()
        self.store = store
        self.binding = binding
        self.queue = queue
        self.access = access

    @contextmanager
    def load(self, intent, *, admitting=False, reading=False):
        handle(intent)
        if not LOCAL.acquire(blocking=False):
            raise Retry("Container busy.")
        try:
            with self._stage(intent, admitting, reading) as incoming:
                yield incoming
        finally:
            LOCAL.release()

    @contextmanager
    def _stage(self, intent, admitting, reading):
        account = Account(self.store, self.binding)
        ref = account.jobs.get(intent)
        if not admitting:
            require(ref and ref["run"], "Unknown intent.")
        file = "grants/" + intent + ".json"
        raw, generation = self.store.read(file, 8192)
        manifest = decode(raw)
        require(
            isinstance(manifest, dict)
            and manifest.get("intent") == intent
            and manifest.get("approved_us") is True
            and manifest.get("profile") == self.binding
            and type(manifest.get("judge")) is bool
            and type(manifest.get("evidence_first", False)) is bool
            and type(manifest.get("compact_reader", False)) is bool
            and (not manifest.get("compact_reader") or manifest.get("evidence_first")),
            "Check the approved pair.",
        )
        advice = advice_grant(manifest)
        grant = digest([generation, digest(raw)])
        if ref:
            # The same words put back from a copy have another generation. That is enough to
            # read a finished review, and never enough to send something.
            require(
                grant == ref["grant"]
                or (reading and digest(raw) == ref.get("grant_content")),
                "Input grant changed.",
            )
        config, version = self.store.read("workspace.json", MIB)
        require(
            digest(config) == account.profile["workspace_digest"], "Workspace changed."
        )
        settings = decode(config)
        pinned = {file: generation, "workspace.json": version}
        ws = self.root / "workspace"
        pair = self.root / "pair"
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        private(self.root, True)
        # A previous worker can leave a scratch copy after hard termination.
        for scratch in (ws, pair):
            if scratch.exists():
                private(scratch, True)
                shutil.rmtree(scratch)
            scratch.mkdir(mode=0o700)
        try:
            for name in WORKSPACE:
                (ws / name).write_bytes(encoded(settings[name]))
            for name, limit in PAIR.items():
                key = "pairs/" + intent + "/" + name
                data, g = self.store.read(key, limit)
                require(digest(data) == manifest["files"][name], "Input changed.")
                pinned[key] = g
                (pair / name).write_bytes(data)

            def current():
                require(
                    all(self.store.version(k) == rev for k, rev in pinned.items()),
                    "Inputs or usage rights changed.",
                )

            def guard():
                Account(self.store, self.binding).check_active(
                    account.jobs[intent]["run"]
                )
                current()
                studio_cloud.scope(account.profile)

            args = SimpleNamespace(
                intent=intent,
                folder=pair,
                left="left.png",
                right="right.png",
                assignment_id=None,
                testing=None,
                scope="unknown",
                permission="yes",
                request=None,
                judge=manifest["judge"],
                evidence_first=manifest.get("evidence_first", False),
                compact_reader=manifest.get("compact_reader", False),
                advanced=True,
                # The grant decides for its own pair. The setup's default can't add a step.
                hermes=advice,
                main_only=not advice,
            )
            initial = not ref or (
                not ref["run"] and self.store.version("jobs/" + intent + ".sqlite") == 0
            )
            log = Checkpoints(ws, account, intent, self.access, guard, initial=initial)
            if ref and ref["run"]:
                row = log.record(ref["run"])
                require(
                    ref["plan"] == row["digest"] and row["intent"] == intent,
                    "Ledger belongs to another request.",
                )
                # Put back from an older copy, it would pay for the same requests again.
                require(
                    len(log.status(ref["run"])["steps"]) >= ref.get("sent", 0),
                    "This job file is older than its entry in the index.",
                )
                if row["state"] in ("queued", "running"):
                    require(
                        row["reserved"] == ref["held"] == ref["maximum"],
                        "Check the original reservation.",
                    )
                elif advice_run.due(log, ref["run"]):
                    require(
                        row["reserved"] <= ref["held"] <= ref["maximum"],
                        "Check the original reservation.",
                    )
            current()
            yield account, log, args, grant, current
        finally:
            for scratch in (ws, pair):
                shutil.rmtree(scratch)

    def _admit(self, intent, submit, confirm=None):
        with self.load(intent, admitting=True) as (account, log, args, grant, current):
            plan = studio_read.plan_for(log, args)
            inspection = studio_read.preview(log, plan)
            maximum = sum(plan["limits"].values())
            account.check(intent, grant, maximum, digest(plan))
            code = digest([grant, inspection["confirm"]])
            inspection["confirm"] = code
            inspection.update(
                input_hash=plan["code"],
                grant=grant,
                level="agentic" if plan["hermes"] else "advanced",
            )
            if plan["hermes"]:
                # The API has no Hermes of its own, so it must not guess about the worker's.
                inspection["advice"].update(
                    state="checked_by_worker",
                    means="The worker checks Hermes after the main review is saved.",
                )
            if not submit:
                return inspection
            require(
                self.queue is not None and code == confirm,
                "Preview and confirm the current approved pair.",
            )
            current()
            content = digest(self.store.read("grants/" + intent + ".json", 8192)[0])
            current()
            account.reserve(intent, grant, maximum, digest(plan), content)
            ref = account.jobs[intent]
            run = log.enqueue(plan, digest(plan))
            if not log.persist:
                log.checkpoint()
            if not ref["run"]:
                ref["run"] = run
                account.commit()
            require(ref["run"] == run, "Conflicting job.")
            row = log.status(run)
            if row["may_resume"]:
                current()
                self.queue(intent)
            return dict(run=run, state=row["state"], intent=intent)

    def preview(self, intent):
        return self._admit(intent, False)

    def submit(self, intent, confirm, allow_upload):
        require(allow_upload is True, "Explicit upload approval required.")
        return self._admit(intent, True, confirm)

    def resume(self, intent, confirm, allow_upload):
        """A refused request or a missing advice step, still covered by its original grant."""
        require(
            allow_upload is True and self.queue is not None,
            "Explicit upload approval required.",
        )
        with self.load(intent) as (account, log, args, grant, current):
            ref = account.jobs[intent]
            plan = studio_read.plan_for(log, args)
            maximum = sum(plan["limits"].values())
            account.check(intent, grant, maximum, digest(plan))
            if log.record(ref["run"])["state"] == "completed":
                # Reserve first. If the next write fails, too much is held, never too little.
                current()
                missing = log.status(ref["run"]).get("advice", {})
                require(
                    missing.get("manual_resume") and confirm == missing["confirm"],
                    "Check the advice state before repeating it.",
                )
                account.hold_again(
                    intent,
                    log.record(ref["run"])["reserved"]
                    + round(missing["maximum_usd"] * 1e6),
                )
                advice_run.reopen(log, ref["run"], confirm)
                current()
                self.queue(intent)
                return dict(run=ref["run"], intent=intent, state="completed")
            require(
                ref["held"] == maximum, "The original reservation is no longer held."
            )
            current()
            log.requeue_refused(ref["run"], confirm)
            current()
            self.queue(intent)
            return dict(run=ref["run"], intent=intent, state="queued")

    def status(self, intent):
        with self.load(intent, reading=True) as (account, log, _, grant, current):
            result = studio_run.current(log, account.jobs[intent]["run"])
            current()
            return result

    def process(self, intent):
        require(self.access is not None, "Only an approved worker can process a task.")
        if self._withdrawn(intent):
            with self._without_grant(intent) as (account, log, run):
                # The review is saved. Only its suggestion waited, and it can't be sent.
                waits = advice_run.due(log, run)
                if log.record(run)["state"] == "completed":
                    if waits:
                        log.cancel(run)
                    # Too much is still set aside if this stopped right after the cancel.
                    spent = log.record(run)["reserved"]
                    if waits or account.jobs[intent]["held"] > spent:
                        return self._close(account, log, intent, run)
        with self.load(intent) as (account, log, _, grant, current):
            run = account.jobs[intent]["run"]
            status = log.status(run)
            if status["may_resume"] or advice_run.due(log, run):
                account.begin(intent)
                try:
                    studio_run.process(log, run, True)
                except ValueError:
                    if log.poisoned:
                        raise Retry("Check durable state.") from None
                    # A recorded failure needs an operator. A retry cannot spend for it.
                    if log.status(run)["state"] not in ("stale", "failed", "reconcile"):
                        raise
            return self._close(account, log, intent, run)

    def _close(self, account, log, intent, run):
        status = log.status(run)
        advice = status.get("advice")
        if "running" in (status["state"], advice and advice["state"]):
            raise Retry("Current lease still active.")
        account.finish(intent, log)
        out = dict(intent=intent, run=run, state=status["state"])
        return dict(out, advice=advice["state"]) if advice else out

    def cancel(self, intent):
        """Stop what hasn't started. A request that is under way ends first."""
        if self._withdrawn(intent):
            with self._without_grant(intent) as (account, log, run):
                return self._stop(account, log, intent, run)
        with self.load(intent) as (account, log, _, grant, current):
            return self._stop(account, log, intent, account.jobs[intent]["run"])

    def _stop(self, account, log, intent, run):
        status = log.status(run)
        if "running" in (status["state"], status.get("advice", {}).get("state")):
            if not status["may_resume"]:
                raise Retry("Current lease still active.")
        log.cancel(run)
        return self._close(account, log, intent, run)

    def _withdrawn(self, intent):
        """If the grant of a known job is gone or says something else now."""
        handle(intent)
        ref = Account(self.store, self.binding).jobs.get(intent)
        if not ref or not ref["run"]:
            return False
        name = "grants/" + intent + ".json"
        if self.store.version(name) == 0:
            return True
        raw, generation = self.store.read(name, 8192)
        return digest([generation, digest(raw)]) != ref["grant"]

    @contextmanager
    def _without_grant(self, intent):
        """Only the job's own file, to let go of what it holds. No ad and no way to send."""
        if not LOCAL.acquire(blocking=False):
            raise Retry("Container busy.")
        ws = self.root / "workspace"
        try:
            account = Account(self.store, self.binding)
            ref = account.jobs[intent]
            self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
            private(self.root, True)
            if ws.exists():
                private(ws, True)
                shutil.rmtree(ws)
            ws.mkdir(mode=0o700)

            def guard():
                raise ValueError("The grant was withdrawn.")

            log = Checkpoints(ws, account, intent, None, guard)
            row = log.record(ref["run"])
            require(
                ref["plan"] == row["digest"]
                and row["intent"] == intent
                and len(log.status(ref["run"])["steps"]) >= ref.get("sent", 0),
                "Ledger belongs to another request.",
            )
            yield account, log, ref["run"]
        finally:
            if ws.exists():
                shutil.rmtree(ws)
            LOCAL.release()

    def health(self):
        """The admission index only. No pictures, no ledger, no model call and no wake-up."""
        account = Account(self.store, self.binding)
        state = account.state
        return dict(
            network=False,
            closed=state["closed"] is not False or self.store.version("stop.json") != 0,
            expires=account.profile["expires"],
            expired=studio_cloud.now()
            >= min(account.profile["expires"], studio_cloud.VALID_UNTIL),
            jobs=len(account.jobs),
            active=state.get("active"),
            held_usd=sum(j["held"] for j in account.jobs.values()) / 1e6,
            limit_usd=account.profile["cap"] / 1e6,
            adviser=adviser.choice(account.profile.get("adviser")) or "only_when_asked",
            last_completed=state.get("last_completed"),
            last_advice=state.get("last_advice"),
        )


def endpoint(role, desk, allowed):
    """Two distinct Cloud Run services. No actor or environment is chosen by the body."""
    require(role in ("api", "worker"), "Select exactly one serving role.")
    routes = (
        {
            "preview": desk.preview,
            "submit": desk.submit,
            "status": desk.status,
            "resume": desk.resume,
            "cancel": desk.cancel,
            "health": desk.health,
        }
        if role == "api"
        else {"work": desk.process}
    )

    def app(env, start_response):
        def answer(status, obj):
            raw = encoded(obj)
            start_response(
                status,
                [
                    ("Content-Type", "application/json"),
                    ("Cache-Control", "no-store"),
                    ("Content-Length", str(len(raw))),
                    ("X-Content-Type-Options", "nosniff"),
                ],
            )
            return [raw]

        try:
            if not allowed(env.get("HTTP_AUTHORIZATION", "")):
                return answer("403 Forbidden", {"error": "forbidden"})
            path = env.get("PATH_INFO", "")
            if env.get("REQUEST_METHOD") != "POST" or path not in (
                "/" + p for p in routes
            ):
                return answer("404 Not Found", {"error": "unknown_route"})
            require(
                env["CONTENT_TYPE"].split(";")[0] == "application/json",
                "JSON required.",
            )
            size = int(env["CONTENT_LENGTH"])
            require(0 < size <= 2048, "Request too large.")
            body = decode(env["wsgi.input"].read(size))
            keys = (
                {"intent", "confirm", "allow_upload"}
                if path in ("/submit", "/resume")
                else set()
                if path == "/health"
                else {"intent"}
            )
            require(isinstance(body, dict) and set(body) == keys, "Unexpected fields.")
            return answer("200 OK", routes[path[1:]](**body))
        except (ValueError, KeyError, TypeError, UnicodeError):
            return answer(
                "400 Bad Request", {"error": "check_input_grant_profile_or_job"}
            )
        except Exception:
            return answer("503 Service Unavailable", {"error": "recheck_same_intent"})

    return app
