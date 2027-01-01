"""A crash-released, single-host writer lock for local result history."""

from contextlib import contextmanager
import os
import stat

from .review import check


def _legacy(root):
    try:
        meta = (root / "brief-results.lock").lstat()
    except FileNotFoundError:
        return False
    check(
        stat.S_ISREG(meta.st_mode) and meta.st_size == 0 and meta.st_nlink == 1,
        "Unexpected legacy marker. Stop writers and check your backup. See docs/brief-results.md.",
    )
    return True


def _require_clean(root):
    check(
        not _legacy(root),
        "An older writer may still be saving a result. Stop all writers and back up the workspace. "
        "Inspect without writing using python -m src.creative_signal.result_writer --workspace DIR. "
        "See docs/brief-results.md before retiring ads/brief-results.lock.",
    )


@contextmanager
def result_writer(root):
    """Use for imports, outcome updates and links that depend on measurements."""
    _require_clean(root)
    with _writer(root):
        _require_clean(root)
        yield


@contextmanager
def vision_writer(root, before, after):
    """A saved reading cannot change the assignment, rights, media or daily data."""

    def without_vision(record):
        return dict(
            record,
            versions=[
                {k: v for k, v in version.items() if k != "vision"}
                for version in record["versions"]
            ],
        )

    check(
        without_vision(before) == without_vision(after),
        "Only the reading can change in this operation.",
    )
    with _writer(root):
        _legacy(root)  # An unexpected marker type always blocks writes.
        yield


@contextmanager
def _writer(root, name="brief-results.writer", taken=ValueError):
    """Keep a stable inode. Process exit, including a hard stop, releases the lock.

    Another `name` is another lock. `taken` is the error if someone else holds it.
    """
    path = root / name
    check(
        not path.is_symlink() and (not path.exists() or path.is_file()),
        "Use an ordinary result lock file.",
    )
    fd = os.open(path, os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0), 0o600)
    try:
        info = os.fstat(fd)
        check(
            stat.S_ISREG(info.st_mode) and info.st_nlink == 1,
            "Use a private result lock file.",
        )
        try:
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise taken(
                "Another result may be saving. Wait and review the result again."
            ) from None
        check(
            not path.is_symlink() and os.path.samestat(info, path.stat()),
            "The result lock changed during the operation.",
        )
        yield
    finally:
        os.close(fd)


def inspect_history(workspace):
    """Validate receipt chains locally. Never infer whether another process is alive."""
    from . import ad_briefs, brief_results, evidence_context
    from .workspace import load_workspace

    directory = evidence_context._directory(workspace)
    brand, *_ = load_workspace(directory)
    root = directory / "ads"
    marker = _legacy(root)
    briefs = {v["id"]: v for v in ad_briefs.saved(directory)}
    log = root / "brief-results.jsonl"
    original, chains = brief_results._history(log, briefs, brand)
    check(
        original == brief_results._existing(log) and marker == _legacy(root),
        "Marker or history changed during inspection.",
    )
    return dict(
        legacy_marker=marker,
        receipts=sum(map(len, chains.values())),
        writers_stopped=None,
        network=False,
        saved=False,
        next="Verify shutdown, backup and the latest expected result. Follow docs/brief-results.md."
        if marker
        else "No legacy marker. Keep the permanent .writer file.",
    )


if __name__ == "__main__":
    import argparse
    import json

    parser = argparse.ArgumentParser(
        description="Inspect a legacy result marker and saved receipt chains."
    )
    parser.add_argument("--workspace", required=True)
    try:
        print(json.dumps(inspect_history(parser.parse_args().workspace), indent=2))
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError):
        parser.exit(
            2,
            "Could not verify the workspace, marker or history. Preserve all files and check your backup.\n",
        )
