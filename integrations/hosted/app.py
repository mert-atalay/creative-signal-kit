"""Private, tenant-scoped API and task handler. No access to external file names."""

from contextlib import contextmanager
from pathlib import Path
from threading import Lock
from types import SimpleNamespace
import shutil

from src.creative_signal import studio_cloud, studio_read, studio_run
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


class Desk:
    """One stable local path per container. Only a single selected pair is materialized."""

    def __init__(self, root, store, binding, *, queue=None, access=None):
        self.root = Path(root).resolve()
        self.store = store
        self.binding = binding
        self.queue = queue
        self.access = access

    @contextmanager
    def load(self, intent, *, admitting=False):
        handle(intent)
        if not LOCAL.acquire(blocking=False):
            raise Retry("Container busy.")
        try:
            with self._stage(intent, admitting) as incoming:
                yield incoming
        finally:
            LOCAL.release()

    @contextmanager
    def _stage(self, intent, admitting):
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
        grant = digest([generation, digest(raw)])
        if ref:
            require(grant == ref["grant"], "Input grant changed.")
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
                hermes=False,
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
                if row["state"] in ("queued", "running"):
                    require(
                        row["reserved"] == ref["held"] == ref["maximum"],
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
            inspection.update(input_hash=plan["code"], grant=grant, level="advanced")
            if not submit:
                return inspection
            require(
                self.queue is not None and code == confirm,
                "Preview and confirm the current approved pair.",
            )
            current()
            account.reserve(intent, grant, maximum, digest(plan))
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
        """Only an explicitly refused request, still covered by its original grant."""
        require(
            allow_upload is True and self.queue is not None,
            "Explicit upload approval required.",
        )
        with self.load(intent) as (account, log, args, grant, current):
            ref = account.jobs[intent]
            plan = studio_read.plan_for(log, args)
            maximum = sum(plan["limits"].values())
            account.check(intent, grant, maximum, digest(plan))
            require(
                ref["held"] == maximum, "The original reservation is no longer held."
            )
            current()
            log.requeue_refused(ref["run"], confirm)
            current()
            self.queue(intent)
            return dict(run=ref["run"], intent=intent, state="queued")

    def status(self, intent):
        with self.load(intent) as (account, log, _, grant, current):
            result = studio_run.current(log, account.jobs[intent]["run"])
            current()
            return result

    def process(self, intent):
        require(self.access is not None, "Only an approved worker can process a task.")
        with self.load(intent) as (account, log, _, grant, current):
            run = account.jobs[intent]["run"]
            status = log.status(run)
            if status["may_resume"]:
                account.begin(intent)
                try:
                    studio_run.process(log, run, True)
                except ValueError:
                    if log.poisoned:
                        raise Retry("Check durable state.") from None
                    # A recorded failure needs an operator. A retry cannot spend for it.
                    if log.status(run)["state"] not in ("stale", "failed", "reconcile"):
                        raise
            status = log.status(run)
            if status["state"] == "running":
                raise Retry("Current lease still active.")
            account.finish(intent, log)
            return dict(intent=intent, run=run, state=status["state"])


def endpoint(role, desk, allowed):
    """Two distinct Cloud Run services. No actor or environment is chosen by the body."""
    require(role in ("api", "worker"), "Select exactly one serving role.")
    routes = (
        {
            "preview": desk.preview,
            "submit": desk.submit,
            "status": desk.status,
            "resume": desk.resume,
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
