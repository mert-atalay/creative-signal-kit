"""One local poll of finished, authorized delivery exports, with per-file receipts."""

import csv
import json
import re
from datetime import UTC, datetime, timedelta
from hashlib import file_digest, sha256
from pathlib import Path

from . import ledger
from .contracts import SLUG, read, vocab
from .metrics import _read
from .review import check, validate_inventory

KIND = "performance_import"
MAX_BYTES = 32 * 1024 * 1024
COUNTS = ("revisions", "states", "observations", "delivery", "feedback")


def source_id(path):
    """Find an inbox filename's receipt without recording the filename."""
    return (
        "csv-"
        + sha256(Path(path).name.encode("utf8", "surrogatepass")).hexdigest()[:16]
    )


def recent_imports(brand, tax, db, limit=20):
    """Workspace-wide operational log, independent of the analysis period."""
    check(type(limit) is int and 0 < limit <= 1000, "Use a history limit of 1 to 1000")
    db = Path(db)
    if not db.exists() and not db.is_symlink():
        return []
    with ledger._connect(
        db, brand["workspace_id"], settings=ledger._settings(brand, tax)
    ) as (con, _):
        records = con.execute(
            "SELECT payload FROM history WHERE kind=? ORDER BY stamp DESC, ref LIMIT ?",
            (KIND, limit),
        )
        return [
            {
                key: value
                for key, value in json.loads(row[0]).items()
                if key != "fingerprint"
            }
            for row in records
        ]


def _paths(db, inventory, inbox):
    check(
        inbox.is_dir() and not inbox.is_symlink(),
        "Select a dedicated local performance inbox",
    )
    for p in (db, inventory):
        if p is not None:
            check(
                not p.is_symlink() and not p.resolve().is_relative_to(inbox.resolve()),
                "Keep the history file and shared inventory outside the inbox",
            )
    check(
        inventory is None or db.resolve() != inventory.resolve(),
        "Choose separate inventory and history files",
    )
    files = []
    for p in inbox.iterdir():
        if not p.name.startswith(".") and p.suffix.lower() == ".csv":
            files.append(p)
            check(
                len(files) <= 1024,
                "Archive completed inputs before scanning more than 1,024 CSV files",
            )
    return sorted(files)


def _stat(path):
    check(
        path is not None and path.is_file() and not path.is_symlink(),
        "Invalid local input",
    )
    stat = path.stat()
    check(0 < stat.st_size <= MAX_BYTES, "Empty or oversized file")
    return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns


def _hash(path):
    with path.open("rb") as f:
        return file_digest(f, "sha256").hexdigest()


def _batch_path(path, inventory):
    paired = path.with_suffix(".batch.json")
    # Never fall back to the common inventory when a pair is present but invalid.
    return paired if paired.exists() or paired.is_symlink() else inventory


def _bindings(records, units):
    by_id = {u["revision_id"]: u for u in units}
    bindings = {}
    for row in records:
        rev = row["revision_id"]
        unit = by_id.get(rev)
        check(
            unit
            and unit["status"] != "draft"
            and unit["completeness"] == "full"
            and all(p["sha256"] for p in unit["parts"])
            and not any(
                unit["copy"][k].startswith("[Replace") for k in ("headline", "primary")
            )
            and row["objective"] == unit["intent"]["objective"],
            "Unverified revision",
        )
        use = (row["platform"], row["account_ref"], row["usage_id"])
        check(bindings.setdefault(use, rev) == rev, "Conflicting use")
    return bindings


def _receipt(
    con,
    previous,
    source,
    fingerprint,
    status,
    reason,
    added=None,
    duplicate_rows=0,
    data_through=None,
):
    item = dict(
        source=source,
        status=status,
        reason=reason,
        added=added or dict.fromkeys(COUNTS, 0),
        duplicate_rows=duplicate_rows,
        data_through=data_through,
        fingerprint=fingerprint,
    )
    if previous and all(previous[k] == v for k, v in item.items()):
        return previous
    clock = datetime.now(UTC)
    if previous:
        clock = max(
            clock, datetime.fromisoformat(previous["at"]) + timedelta(microseconds=1)
        )
    item["at"] = clock.isoformat(timespec="microseconds").replace("+00:00", "Z")
    ledger._append(con, KIND, source, item["at"], item)
    return item


def _file(con, brand, tax, path, inventory, cache):
    source = source_id(path)
    prior = con.execute(
        "SELECT payload FROM history WHERE kind=? AND ref=? ORDER BY stamp DESC LIMIT 1",
        (KIND, source),
    ).fetchone()
    previous = json.loads(prior[0]) if prior else None
    reason = "Supply a complete, ordinary CSV and matching inventory. Check file sizes and access."
    fingerprint = None
    con.execute("SAVEPOINT file_import")
    try:
        paired = _batch_path(path, inventory)
        stamp = _stat(path), _stat(paired)
        # Reuse one validated inventory per poll when many exports share it.
        if cache.get("identity") != (paired, stamp[1]):
            cache.clear()
            cache.update(identity=(paired, stamp[1]), digest=_hash(paired))
        fingerprint = ledger._digest([_hash(path), cache["digest"]])
        if (
            previous
            and previous["status"] == "imported"
            and previous["fingerprint"] == fingerprint
        ):
            con.execute("RELEASE file_import")
            return None
        today = datetime.now(UTC).date().isoformat()
        reason = "Check the inventory schema, workspace, settings and snapshot date."
        if "inventory" not in cache:
            batch = read(paired)
            cutoff, units, ready = validate_inventory(brand, tax, batch)
            check(cutoff.date().isoformat() <= today, "Future inventory")
            cache["inventory"] = batch, units, ready
        batch, units, ready = cache["inventory"]
        reason = (
            "Check CSV columns, workspace, dates, timezone, counts and duplicate rows."
        )
        records, duplicates, zone = _read(path, brand["workspace_id"])
        through = max(r["data_through"] for r in records)
        check(through <= today, "Future cutoff")
        reason = "Verify every use, revision and objective against complete non-draft artwork."
        bindings = _bindings(records, units)
        added = dict.fromkeys(COUNTS, 0)
        reason = "Check immutable inventory versions. Use new IDs for revised artwork or copy."
        if not cache.get("committed"):
            for u in units:
                ledger._unit(con, u, batch, ready, added)
        reason = "Check usage aliases, timezone and reporting cutoff. Corrections need a later cutoff."
        for use, rev in bindings.items():
            ledger._append(con, "performance_use", ledger._encode(use), "", rev)
        added["delivery"] = ledger._delivery(con, records, zone)
        reason = "Source changed during import. Finish writing before the next scan."
        check(
            _batch_path(path, inventory) == paired
            and stamp == (_stat(path), _stat(paired)),
            reason,
        )
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        OverflowError,
        RecursionError,
        csv.Error,
    ):
        con.execute("ROLLBACK TO file_import")
        con.execute("RELEASE file_import")
        cache.clear()
        return _receipt(con, previous, source, fingerprint, "rejected", reason)
    con.execute("RELEASE file_import")
    cache["committed"] = True
    return _receipt(
        con, previous, source, fingerprint, "imported", "", added, duplicates, through
    )


def import_inbox(brand, tax, db, inventory, inbox):
    """One scan. Each CSV is accepted in full or isolated with a redacted reason."""
    inventory = Path(inventory) if inventory is not None else None
    db = Path(db)
    files = _paths(db, inventory, Path(inbox))
    # Apply the same opaque vocabulary restriction as standalone context ingest.
    for group in vocab(brand, tax).values():
        for name, choices in group.items():
            check(
                all(
                    re.fullmatch(SLUG["pattern"], v)
                    for v in [tax["version"], name, *choices]
                ),
                "Use lowercase identifiers for ledger vocabulary",
            )
    report = dict(
        status="empty",
        network=False,
        imported_files=0,
        skipped_files=0,
        rejected_files=0,
        added=dict.fromkeys(COUNTS, 0),
        duplicate_rows=0,
        errors=[],
    )
    settings = ledger._settings(brand, tax)
    cache = {}
    for path in files:
        with ledger._connect(
            db, brand["workspace_id"], create=True, settings=settings
        ) as (con, _):
            receipt = _file(con, brand, tax, path, inventory, cache)
        if receipt is None:
            report["skipped_files"] += 1
        elif receipt["status"] == "rejected":
            report["rejected_files"] += 1
            report["errors"].append(
                dict(source=receipt["source"], reason=receipt["reason"])
            )
        else:
            report["imported_files"] += 1
            report["duplicate_rows"] += receipt["duplicate_rows"]
            for key, count in receipt["added"].items():
                report["added"][key] += count
    if report["rejected_files"]:
        report["status"] = (
            "partial"
            if report["imported_files"] or report["skipped_files"]
            else "rejected"
        )
    elif files:
        report["status"] = "updated" if report["imported_files"] else "unchanged"
    return report


def inbox_current(files, brand, tax):
    """Read-only freshness test. Never let an unpolled export revive old advice."""
    if not files.inbox.exists():
        return True
    try:
        sources = _paths(files.db, files.inventory, files.inbox)
        if not sources:
            return True
        if not files.db.is_file():
            return False
        with ledger._connect(
            files.db, brand["workspace_id"], settings=ledger._settings(brand, tax)
        ) as (con, _):
            latest = dict(ledger._latest(con, KIND, "9999-12-31T24"))
        inventories = {}
        for path in sources:
            prior = latest.get(source_id(path)) or {}
            if prior.get("status") != "imported":
                return False
            paired = _batch_path(path, files.inventory)
            stamp = (_stat(path), _stat(paired))
            key = (paired, stamp[1])
            if key not in inventories:
                inventories[key] = _hash(paired)
            if ledger._digest([_hash(path), inventories[key]]) != prior.get(
                "fingerprint"
            ):
                return False
            if stamp != (_stat(path), _stat(paired)) or paired != _batch_path(
                path, files.inventory
            ):
                return False
        return sources == _paths(files.db, files.inventory, files.inbox)
    except (OSError, ValueError):
        return False
