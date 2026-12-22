"""Refresh a private watch report on demand or in a foreground polling loop."""

import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
import time
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.creative_signal.contracts import read
from src.creative_signal.intake import save
from src.creative_signal.review import check
from src.creative_signal.watch import watch, write_report
from src.creative_signal.workspace import load_workspace


def _paths(workspace, inbox, reports, notes, own_batch):
    folders = [workspace, inbox, reports]
    check(workspace.is_dir() and inbox.is_dir(), "Expected a workspace and inbox")
    check(not reports.exists() or reports.is_dir(), "Expected a reports folder")
    check(not any(p.is_symlink() for p in folders), "Use local directories")
    resolved = [p.resolve() for p in folders]
    for i, folder in enumerate(resolved):
        for other in resolved[i + 1 :]:
            check(
                not folder.is_relative_to(other) and not other.is_relative_to(folder),
                "Keep workspace, inbox and reports separate",
            )
    for path in (notes, own_batch):
        if path:
            check(
                path.is_file()
                and not path.is_symlink()
                and not any(path.resolve().is_relative_to(d) for d in resolved[1:]),
                "Keep auxiliary inputs outside the inbox and reports",
            )


def _inputs(inbox, notes, own_batch):
    files = []
    for path in inbox.iterdir():
        if path.name.startswith(".") or path.suffix != ".json":
            continue
        check(path.is_file() and not path.is_symlink(), "Expected ordinary JSON files")
        files.append(path)
        check(len(files) <= 1024, "Inbox exceeds the watch file limit")
    files.sort()
    stats = []
    for path in files + [p for p in (notes, own_batch) if p]:
        stat = path.stat()
        stats.append((path, stat.st_ino, stat.st_size, stat.st_mtime_ns))
    return files, stats


def _pointer(folder, digest):
    return (
        '<!doctype html><html lang="en"><meta charset="utf-8">'
        "<title>Latest competitor review</title>"
        f'<!--{digest}--><a href="{folder}/index.html">Open the latest validated report</a>'
        "</html>\n"
    )


def refresh(
    workspace,
    inbox,
    reports,
    *,
    notes=None,
    own_batch=None,
    country=None,
    market=None,
    objective=None,
):
    _paths(workspace, inbox, reports, notes, own_batch)
    files, before = _inputs(inbox, notes, own_batch)
    if not files:
        return {"status": "empty", "network": False}
    brand, tax, *_ = load_workspace(workspace)
    data = watch(
        brand,
        tax,
        files,
        notes=notes,
        batch=read(own_batch) if own_batch else None,
        country=country,
        market=market,
        objective=objective,
    )
    check(before == _inputs(inbox, notes, own_batch)[1], "Inputs changed while reading")
    digest = hashlib.sha256(
        json.dumps(data, sort_keys=True, allow_nan=False).encode()
    ).hexdigest()
    latest = reports / "latest.html"
    check(not latest.is_symlink(), "Use a dedicated reports folder")
    if latest.exists():
        check(latest.is_file() and latest.stat().st_size < 1024, "Unexpected pointer")
        old = latest.read_text(encoding="utf8")
        match = re.search(
            r'<!--([a-f0-9]{64})--><a href="(watch-[0-9TZ-]+-[a-f0-9]{12})/index.html"',
            old,
        )
        check(match and old == _pointer(match[2], match[1]), "Unexpected pointer")
        previous = reports / match[2]
        if (
            match[1] == digest
            and not previous.is_symlink()
            and all(
                (previous / f).is_file() and not (previous / f).is_symlink()
                for f in ("index.html", "intel.json", "assignment.txt")
            )
        ):
            return {"status": "unchanged", "network": False}
    reports.mkdir(parents=True, mode=0o700, exist_ok=True)
    folder = (
        "watch-" + datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ") + "-" + uuid4().hex[:12]
    )
    with tempfile.TemporaryDirectory(prefix=".building-", dir=reports) as stage:
        build = Path(stage)
        write_report(data, build / "report")
        save(build / "pointer", _pointer(folder, digest))
        check(
            before == _inputs(inbox, notes, own_batch)[1],
            "Inputs changed while writing",
        )
        (build / "report").rename(reports / folder)
        os.replace(build / "pointer", latest)
    return {
        "status": "updated",
        "network": False,
        "report": folder + "/index.html",
        "streams": len(data["streams"]),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("workspace", "inbox", "reports"):
        parser.add_argument("--" + arg, type=Path, required=True)
    parser.add_argument("--notes", type=Path)
    parser.add_argument("--own-batch", type=Path)
    parser.add_argument("--country")
    parser.add_argument("--market")
    parser.add_argument(
        "--objective", choices=("awareness", "consideration", "conversion", "retention")
    )
    parser.add_argument(
        "--interval",
        type=int,
        metavar="SECONDS",
        help="Poll in the foreground until stopped. Omit to run once.",
    )
    args = vars(parser.parse_args())
    seconds = args.pop("interval")
    if seconds is not None and not 1 <= seconds <= 86400:
        parser.error("Use 1 to 86400 seconds")
    previous = None
    while True:
        try:
            result = refresh(**args)
        except (
            ValueError,
            OSError,
            TypeError,
            KeyError,
            OverflowError,
            RecursionError,
            RuntimeError,
        ):
            result = {
                "status": "rejected",
                "network": False,
                "next": "Check folder separation, completed JSON files, workspace, scope and write access. The previous pointer was kept.",
            }
        if result != previous:
            print(json.dumps(result), flush=True)
            previous = result
        if seconds is None:
            return 2 if result["status"] == "rejected" else 0
        time.sleep(seconds)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(0)
