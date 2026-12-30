"""Single-host review watcher. A live OS lock plus a recent poll establishes availability."""

from contextlib import contextmanager
import errno
import os
from pathlib import Path
import stat
import time

from .operations import decode, encode, output, private, require
from .studio_read import recipe


@contextmanager
def _slot(log, *, inspect=False):
    # Keep the inode in place. Process exit releases the kernel lock, even after a crash.
    path = log.root / "watch.lock"
    private(log.root, True)
    if inspect and not path.exists():
        yield False
        return
    flags = os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
    if not inspect:
        flags |= os.O_CREAT
    require(not path.is_symlink(), "Check the local watch lock.")
    fd = os.open(path, flags, 0o600)
    try:
        private(path)
        info = os.fstat(fd)
        require(
            stat.S_ISREG(info.st_mode) and os.path.samestat(info, path.stat()),
            "Unexpected watch lock.",
        )
        busy = False
        try:
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            if exc.errno not in (errno.EACCES, errno.EAGAIN, errno.EDEADLK):
                raise
            busy = True
        require(
            inspect or not busy,
            "Another watcher already serves this workspace. Check harness health.",
        )
        yield busy
    finally:
        os.close(fd)


def health(log, capabilities):
    """No original images, per-job histories, private paths, paid calls or SDK imports."""
    result = dict(
        network=False,
        watcher="stopped",
        worker_uploads=False,
        vertex=capabilities["vertex"],
        preference=capabilities["preference"],
        hermes_paths="unknown",
        hermes_probe="not_run",
        last_poll_seconds=None,
    )
    with log.tx() as db:
        rows = db.execute(
            """SELECT CASE
        WHEN state='running' AND until<=? AND EXISTS
            (SELECT 1 FROM effects e WHERE e.run=tasks.run AND status='in_doubt') THEN 'reconcile'
        WHEN state='running' AND until<=? THEN 'recoverable'
        ELSE state END AS kind, count(*) AS jobs FROM tasks GROUP BY kind""",
            (time.time(), time.time()),
        )
        result["queue"] = {r[0]: r[1] for r in rows}
        result["held"] = sum(
            result["queue"].get(k, 0) for k in ("failed", "reconcile", "stale")
        )
    with _slot(log, inspect=True) as busy:
        if not busy:
            return result
        result["watcher"] = "unverified"
        try:
            path = log.root / "watch.json"
            private(path)
            stamp = decode(path.read_bytes())
            interval = stamp["interval"]
            age = time.time() - path.stat().st_mtime
            if type(interval) is not int or not 1 <= interval <= 86400 or age < 0:
                return result
            result["last_poll_seconds"] = int(age)
            if stamp["recipe"] != recipe():
                result["watcher"] = "restart_required"
            elif age > max(60, interval * 3):
                result["watcher"] = "check_progress"
            else:
                result.update(
                    watcher="active",
                    interval=interval,
                    worker_uploads=stamp["uploads"] is True
                    and capabilities["vertex"] == "configured",
                    hermes_paths="present" if stamp["hermes"] is True else "absent",
                    hermes_probe=stamp["probe"]
                    if stamp.get("probe") in ("passed", "failed", "checking")
                    else "not_run",
                )
        except (KeyError, OSError, ValueError, TypeError):
            pass
        return result


def _files():
    src = Path(__file__).resolve().parent
    top = src.parents[1]
    return [
        src / f
        for f in (
            "watcher.py",
            "studio_run.py",
            "studio_read.py",
            "studio_cloud.py",
            "review_models.py",
            "fact_store.py",
            "opening.py",
            "evidence_context.py",
            "operations.py",
            "settlement.py",
            "agent_advice.py",
            "advice_store.py",
            "creative_pair.py",
            "embeddings.py",
            "decision_offers.py",
            "hermes_bridge.py",
        )
    ] + [
        top / "tools/hermes_reader.py",
        top / "kit.py",
        top / "config/review-prices.json",
    ]


def watch(log, queue, interval, allow_upload, sleep, *, check_hermes=False):
    from .hermes_bridge import available

    paths = _files() + [log.db, log.root / "watch.lock"]

    def identity():
        return [
            (s.st_dev, s.st_ino, s.st_mtime_ns if path != log.db else None)
            for path in paths
            for s in (path.stat(),)
        ]

    with _slot(log):
        pin = identity()
        stamp = log.root / "watch.json"
        state = dict(
            recipe=recipe(),
            interval=interval,
            uploads=allow_upload,
            hermes=available(),
            probe="checking" if check_hermes else "not_run",
        )
        output(stamp, encode(state).encode())
        if check_hermes:
            from .hermes_bridge import self_test

            try:
                self_test()
                state["probe"] = "passed"
            except (ValueError, OSError):
                state["probe"] = "failed"
            output(stamp, encode(state).encode())
        while True:
            private(log.root / "watch.lock")
            require(
                identity() == pin,
                "Worker files changed. Restart from the verified folder.",
            )
            private(stamp)
            current = available()
            changed = state["hermes"] != current
            if changed:
                state["hermes"] = current
                state["probe"] = "not_run"
            if changed or os.utime not in os.supports_follow_symlinks:
                # Replace the stamp atomically if touching it could follow a link.
                output(stamp, encode(state).encode())
            else:
                os.utime(stamp, None, follow_symlinks=False)
            try:
                status = queue(log, allow_upload)
                if status["state"] != "idle":
                    print(
                        encode({k: status.get(k) for k in ("run", "state")}), flush=True
                    )
            except ValueError:
                print(
                    encode({"state": "held", "action": "Inspect task status."}),
                    flush=True,
                )
            sleep(interval)
