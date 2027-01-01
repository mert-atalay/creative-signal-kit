"""Workspace-scoped performance inbox, decision records and generation receipts.

Model calls are outside this module. Only the evidence approved for the requested
scope can inform a draft. The ledger remains the system of record.
"""

from dataclasses import dataclass
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import tempfile
import time
from uuid import uuid4

from . import context, ledger
from .contracts import DATE, SLUG, enum, nullable, obj, read
from .intake import now, save
from .learning_html import render_learning
from .metrics import _day
from .pages import rebuild
from .performance_import import (
    KIND as IMPORT_KIND,
    import_inbox,
    recent_imports,
    source_id,
)
from .review import check, validate
from .workspace import KPI, _safe_strings, load_workspace, metric as primary_metric

OBJECTIVES = ("awareness", "consideration", "conversion", "retention")
OUTCOMES = {"supported", "contradicted", "inconclusive"}


@dataclass(frozen=True)
class Paths:
    root: Path
    db: Path
    inbox: Path
    inventory: Path | None


def _regular(p):
    return not p.is_symlink() and (not p.exists() or p.is_file())


def paths(workspace, *, overrides=None):
    root = Path(workspace).resolve(strict=True) / "learning"
    check(
        not root.is_symlink(),
        "Choose a local workspace without a linked learning folder",
    )
    binding = root / "settings.json"
    check(_regular(binding), "Expected local learning settings")
    settings = read(binding) if binding.exists() else {}
    check(
        isinstance(settings, dict)
        and set(settings) <= {"db", "inbox", "inventory"}
        and all(
            isinstance(s, str) and Path(s).is_absolute() for s in settings.values()
        ),
        "Invalid learning settings",
    )
    if overrides:
        custom = {
            k: str(Path(v).absolute()) for k, v in overrides.items() if v is not None
        }
        check(
            not settings or settings == {**settings, **custom},
            "Already configured. Keep one binding per workspace.",
        )
        if "db" in custom and (root / "history.sqlite").exists():
            check(
                Path(custom["db"]).resolve() == (root / "history.sqlite").resolve(),
                "This workspace already has a local history. Keep its existing database.",
            )
        settings.update(custom)
    db = Path(settings.get("db", root / "history.sqlite"))
    inbox = Path(settings.get("inbox", root / "inbox"))
    inventory = Path(settings.get("inventory", root / "inventory.json"))
    check(
        _regular(db)
        and _regular(inventory)
        and not inbox.is_symlink()
        and (not inbox.exists() or inbox.is_dir()),
        "Use ordinary local files and a dedicated performance inbox",
    )
    reserved = {
        binding.resolve(),
        (root / "index.html").resolve(),
        (root / "briefing.md").resolve(),
        (root / "agent.json").resolve(),
    }
    check(
        db.resolve() != inventory.resolve()
        and not {db.resolve(), inventory.resolve()} & reserved,
        "Separate the inventory, database and generated files",
    )
    check(
        not any(
            p.is_relative_to(inbox.resolve())
            for p in [*reserved, db.resolve(), inventory.resolve()]
        ),
        "Keep the database, inventory and reports outside the inbox",
    )
    if "inventory" in settings:
        check(
            inventory.is_file(),
            "Configured inventory is unavailable. Restore it before syncing.",
        )
    if "db" in settings:
        check(
            db.is_file() and db.stat().st_size > 0,
            "To adopt a database, choose an existing Creative Signal ledger.",
        )
    if "inbox" in settings:
        check(inbox.is_dir(), "Select an existing inbox for a custom binding.")
    for p in reserved:
        check(
            not inbox.resolve().is_relative_to(p), "Choose a separate performance inbox"
        )
    return Paths(root, db, inbox, inventory if inventory.exists() else None)


def write_current(path, value):
    """Refresh a generated page or summary atomically. Never follow an output symlink."""
    check(_regular(path), f"{path.name} has to be an ordinary file to be updated")
    try:
        if path.read_text(encoding="utf8") == value:
            return False
    except (FileNotFoundError, UnicodeDecodeError):
        pass
    with tempfile.TemporaryDirectory(dir=path.parent, prefix=".refresh-") as staging:
        source = Path(staging) / "current"
        save(source, value)
        os.replace(source, path)
    return True


def _log(db, brand, tax, kind, day):
    with ledger._connect(
        db, brand["workspace_id"], settings=ledger._settings(brand, tax)
    ) as (con, _):
        return [
            json.loads(r[0])
            for r in con.execute(
                "SELECT payload FROM history WHERE kind=? AND stamp<? ORDER BY stamp,ref",
                (kind, day + "T24"),
            )
        ]


def _check_day(day):
    check(
        _day(day) <= datetime.now(timezone.utc).date(),
        "Use a reporting date through today",
    )
    return day


def _snapshot(files, brand, tax, day, metric, location=None, objective=None):
    return context.build(
        files.db, brand, tax, _check_day(day), location, objective, metric
    )


def _import_status(files, brand, tax, scan):
    """Pin current rejections separately from the bounded historical log.

    Every command passes its real scan. For read-only replay with no scan, use
    the last recorded status for each CSV still present in this inbox.
    """
    recent = recent_imports(brand, tax, files.db, 100)
    if scan is None:
        active = (
            {
                source_id(path)
                for path in files.inbox.iterdir()
                if not path.name.startswith(".") and path.suffix.lower() == ".csv"
            }
            if files.inbox.is_dir()
            else set()
        )
        with ledger._connect(
            files.db, brand["workspace_id"], settings=ledger._settings(brand, tax)
        ) as (con, _):
            errors = [
                {"source": ref, "reason": row["reason"]}
                for ref, row in ledger._latest(con, IMPORT_KIND, "9999-12-31T24")
                if ref in active and row["status"] == "rejected"
            ]
    else:
        errors = scan["errors"]

    # Only the latest row for each active source can describe a current error.
    # A removed CSV leaves an audit trail without blocking the next review.
    pending = {item["source"]: item["reason"] for item in errors}
    current, history = [], []
    for receipt in recent:
        if receipt["status"] == "rejected":
            receipt["active"] = pending.get(receipt["source"]) == receipt["reason"]
            if receipt["active"]:
                del pending[receipt["source"]]
                current.append(receipt)
                continue
        history.append(receipt)
    # An unchanged rejection may predate the 100 most recent event receipts.
    current.extend(
        dict(source=ref, reason=reason, status="rejected", active=True)
        for ref, reason in pending.items()
    )
    return current + history, len(current)


def dashboard_data(
    files, brand, tax, day, metric, location=None, objective=None, *, scan=None
):
    snap = _snapshot(files, brand, tax, day, metric, location, objective)
    revisions = {r["revision_id"]: r for r in snap["revisions"]}
    latest = {d["signal_id"]: d for d in snap["decisions"]}
    details = {
        (r["signal_id"], r["recorded_on"]): r
        for r in _log(files.db, brand, tax, "decision_detail", day)
    }
    log = []
    for rec in _log(files.db, brand, tax, "decision", day):
        if not set(rec["revisions"]) <= revisions.keys():
            continue
        key = rec["signal_id"]
        row = {**rec, **details.get((key, rec["recorded_on"]), {})}
        ref = revisions[rec["revisions"][0]]
        row.update(market=ref["location_id"], objective=ref["intent"]["objective"])
        log.append(row)
        if key in latest and latest[key]["recorded_on"] == row["recorded_on"]:
            for field in ("question", "lesson", "comparison", "market", "objective"):
                if field in row:
                    latest[key][field] = row[field]
    uses = [
        record
        for record in _log(files.db, brand, tax, "generation", day)
        if (not location or record["market"] == location)
        and (not objective or record["objective"] == objective)
    ]
    # Receipt timestamps are operational, distinct from source reporting dates.
    imports, pending = (
        _import_status(files, brand, tax, scan)
        if not location and not objective
        else ([], 0)
    )
    from .readiness import readiness_report

    extension = {}
    if (files.root.parent / "ads/evidence-links.json").is_file():
        from .evidence_context import resolve_context

        extension["evidence_context"] = resolve_context(
            files.root.parent,
            location=location,
            objective=objective,
            metric=metric,
            as_of=day,
        )
    return dict(
        snap,
        **extension,
        readiness=readiness_report(snap),
        brand=brand["brand_name"],
        uses=uses[::-1],
        imports=imports,
        decision_log=log,
        pending_imports=pending,
    )


def label_count(workspace, brand, tax):
    """How many of the ads with a history have labels, or None before the first one."""
    try:
        files = paths(workspace)
        if not files.db.exists():
            return None
        ads = ledger.snapshot(
            files.db, brand["workspace_id"], now()[:10], brand=brand, tax=tax
        )["revisions"]
    except ValueError:
        # Changed settings pause the history. Learn sync explains that, not this count.
        return None
    done = sum(bool(ad["observation"]) for ad in ads)
    return {"ads": len(ads), "labelled": done} if ads else None


def refresh(files, brand, tax, day, metric, *, scan=None):
    # Re-read the current evidence after ingestion or a decision. Keep free-text
    # lessons in the private dashboard only, outside writing packets.
    current = dashboard_data(files, brand, tax, day, metric, scan=scan)
    dashboard = render_learning(current)
    clean = _snapshot(files, brand, tax, day, metric)
    if clean["context_id"] != current["context_id"]:
        # A writer finished between snapshots. Publish neither mixed history nor prompts.
        raise ValueError(
            "History changed during refresh. Run learn sync to refresh the dashboard."
        )
    changed = write_current(files.root / "index.html", dashboard)
    if current["pending_imports"]:
        # Standalone readers of these files must see the same paused state as
        # the HTML view. Never present a partial scan as new model guidance.
        packet = context.agent_packet(clean, limit=0)
        packet.update(
            status="review",
            guidance=[IMPORT_WARNING],
            flags=[*packet["flags"], "import_incomplete"],
        )
        docs = {
            "briefing.md": "# Creative memory paused\n\n" + IMPORT_WARNING + "\n",
            "agent.json": json.dumps(packet, ensure_ascii=False, indent=2) + "\n",
        }
    else:
        docs = context.documents(clean)
    for name in ("briefing.md", "agent.json"):
        write_current(files.root / name, docs[name])
    # The start page counts labelled ads and links here, so it moves along.
    rebuild(files.root.parent)
    return {
        "dashboard": "learning/index.html",
        "dashboard_changed": changed,
        "context_id": clean["context_id"],
        "open_tests": 0
        if current["pending_imports"]
        else sum(not s["decision"] for s in clean["suggestions"]),
        "as_of": day,
        "revisions": len(clean["revisions"]),
        "decisions": len(clean["decisions"]),
    }


def poll(files, brand, tax):
    files.root.mkdir(parents=True, exist_ok=True, mode=0o700)
    files.inbox.mkdir(parents=True, exist_ok=True, mode=0o700)
    with ledger._connect(
        files.db,
        brand["workspace_id"],
        create=True,
        settings=ledger._settings(brand, tax),
    ) as (con, _):
        ledger._append(con, "workspace", "managed", "", True)
    return import_inbox(brand, tax, files.db, files.inventory, files.inbox)


def configure(workspace, brand, tax, options):
    files = paths(workspace, overrides=options)
    if options.get("inventory") is not None:
        from .review import validate_inventory

        validate_inventory(brand, tax, read(files.inventory))
    if files.db.exists():
        with ledger._connect(
            files.db, brand["workspace_id"], settings=ledger._settings(brand, tax)
        ):
            pass
    binding = files.root / "settings.json"
    settings = {k: str(Path(v).absolute()) for k, v in options.items() if v is not None}
    if settings and not binding.exists():
        save(binding, json.dumps(settings, indent=2) + "\n")
    return files


def validate_current_signal(db, brand, tax, snap, signal_id, day):
    """Recheck a new plan at review time under the ledger's writer lock.

    Compare the selected signal rather than the entire newer snapshot. A
    correction to another market should not prevent an unrelated decision.
    """
    current = context.build(
        db,
        brand,
        tax,
        _check_day(day),
        snap["location_filter"],
        snap["objective_filter"],
        snap["primary_metric"],
    )
    proposal = next(
        (s for s in snap["suggestions"] if s["signal_id"] == signal_id), None
    )
    active = next(
        (s for s in current["suggestions"] if s["signal_id"] == signal_id), None
    )
    check(
        proposal is not None and active == proposal and not active.get("decision"),
        "The current evidence for this proposal changed or expired. "
        "Reopen the refreshed dashboard before recording a decision.",
    )


def decision_import(files, brand, tax, event):
    """Direct workspace writes have the same active inbox and date checks as the CLI."""
    report = poll(files, brand, tax)
    check(
        not report["rejected_files"], "No decision saved. Resolve the rejected imports."
    )
    return _record_decision(files, brand, tax, event, review_day=now()[:10])


def _record_decision(files, brand, tax, event, *, review_day):
    """Commit an authorized decision after a successful workspace scan."""
    schema = obj(
        schema={"const": "creative-signal/decision-v1"},
        workspace_id={"const": brand["workspace_id"]},
        context_id=SLUG,
        as_of=DATE,
        location_filter=nullable(enum(brand["locations"])),
        objective_filter=nullable(enum(OBJECTIVES)),
        primary_metric=enum(KPI),
        signal_id=SLUG,
        decision=enum(context.ACTIONS),
        recorded_on=DATE,
        reference=nullable(SLUG),
    )
    from .retrieval import DIRECTIONS

    schema["properties"]["direction"] = enum(DIRECTIONS)
    schema["properties"]["lesson"] = {
        "type": "string",
        "minLength": 1,
        "maxLength": 240,
    }
    validate(event, schema)
    day = _check_day(event["recorded_on"])
    check(day >= event["as_of"], "A decision cannot predate the source snapshot")
    action = event["decision"]
    lesson = event.get("lesson")
    if "direction" in event:
        check(
            action in {"supported", "contradicted"},
            "A reusable direction requires a supported or contradicted test.",
        )
    if lesson:
        _safe_strings(lesson)
        check(
            action in OUTCOMES
            and "@" not in lesson
            and not re.search(r"(?i)www\.|(?:[+]?\d[(). -]*){9,}", lesson),
            "Use a short anonymous lesson for a completed test",
        )
    if action in OUTCOMES:
        check(event["reference"], "Use the private study alias for a completed test")
    snap = _snapshot(
        files,
        brand,
        tax,
        event["as_of"],
        event["primary_metric"],
        event["location_filter"],
        event["objective_filter"],
    )
    check(
        snap["context_id"] == event["context_id"],
        "This dashboard is out of date. Reopen the refreshed page and review the evidence.",
    )
    key = event["signal_id"]
    prior = next((d for d in snap["decisions"] if d["signal_id"] == key), None)
    signal = next((s for s in snap["suggestions"] if s["signal_id"] == key), None)
    if prior:
        check(
            prior["decision"] == "test" and action in OUTCOMES | {"hold", "discard"},
            "Choose a planned test to review an outcome",
        )
        check(
            day > prior["recorded_on"],
            "Use a later day for an outcome. One decision per test per day.",
        )
        check(
            prior["metric"] == event["primary_metric"],
            "Reopen the original test metric",
        )
    else:
        check(
            signal and action not in OUTCOMES,
            "Review an open suggestion or start a test before recording an outcome",
        )
        check(
            signal["classification"] != "review" or action in ("hold", "discard"),
            "Resolve the evidence issue before planning a test",
        )
    with ledger._connect(
        files.db,
        brand["workspace_id"],
        create=True,
        settings=ledger._settings(brand, tax),
    ) as (con, _):
        row = con.execute(
            "SELECT payload FROM history WHERE kind='decision' AND ref=? ORDER BY stamp DESC LIMIT 1",
            (key,),
        ).fetchone()
        current = json.loads(row[0]) if row else None
        check(
            (not prior and not current)
            or (
                prior
                and current
                and current["recorded_on"] == prior["recorded_on"]
                and current["decision"] == "test"
            ),
            "This test already changed. Refresh the dashboard.",
        )
        if current:
            detail = con.execute(
                "SELECT payload FROM history WHERE kind='decision_detail' AND ref=? AND stamp=?",
                (key, current["recorded_on"]),
            ).fetchone()
            detail = json.loads(detail[0]) if detail else {}
            record = {
                **current,
                "recorded_on": day,
                "decision": action,
                "reference": event["reference"],
            }
        else:
            # Historical lab replays supply their own event day. Live commands
            # always pass today's UTC date, even for a backdated decision.
            validate_current_signal(files.db, brand, tax, snap, key, review_day)
            detail = {}
            record = dict(
                signal_id=key,
                decision=action,
                recorded_on=day,
                evidence_through=snap["as_of"],
                reference=event["reference"],
                metric=snap["primary_metric"],
                kind=signal["kind"],
                evidence=signal["evidence"],
                revisions=sorted(
                    {
                        snap["evidence"][i]["identity"]["revision"]
                        for i in signal["evidence"]
                    }
                ),
            )
        detail.update(signal_id=key, recorded_on=day)
        if signal:
            for field in ("delivery_group", "group_label"):
                if field in signal:
                    record.setdefault(field, signal[field])
            detail.update(question=signal["question"], comparison=signal["comparison"])
        if lesson:
            detail["lesson"] = lesson
        if "direction" in event:
            record["direction"] = event["direction"]
        ledger._append(con, "decision", key, day, record)
        ledger._append(con, "decision_detail", key, day, detail)
    return {"decision": action, "saved": True, "approval": False}


def run_learning(args):
    """Explicit local commands. Watch runs only while this process stays alive."""
    check(args.workspace, "Use --workspace FOLDER before learn")

    def run():
        brand, tax, cfg, brief, _ = load_workspace(args.workspace)
        metric = getattr(args, "metric", None) or primary_metric(cfg, brief)
        today = now()[:10]
        day = _check_day(getattr(args, "as_of", None) or today)
        if args.operation == "init":
            files = configure(
                args.workspace,
                brand,
                tax,
                dict(db=args.db, inbox=args.inbox, inventory=args.inventory),
            )
        else:
            files = paths(args.workspace)
        if args.operation == "dashboard":
            check(
                args.output or not (args.location or args.objective),
                "Choose a fresh --output path for a filtered dashboard",
            )
        if args.operation == "dashboard" and args.output:
            scan = poll(files, brand, tax)
            if scan["rejected_files"]:
                refresh(files, brand, tax, today, primary_metric(cfg, brief), scan=scan)
                return dict(
                    network=False,
                    valid=False,
                    saved=False,
                    status="rejected",
                    next="Resolve the incomplete performance import before exporting this snapshot.",
                )
            data = dashboard_data(
                files, brand, tax, day, metric, args.location, args.objective, scan=scan
            )
            save(args.output, render_learning(data))
            return dict(network=False, context_id=data["context_id"], as_of=day)
        report = poll(files, brand, tax)
        if args.operation == "decide":
            if report["rejected_files"]:
                # Valid imports may have landed. Never accept a reviewer action
                # against a partial scan, even if its old context still matches.
                report.update(refresh(files, brand, tax, day, metric, scan=report))
                return dict(
                    report,
                    saved=False,
                    valid=False,
                    next="No decision saved. Resolve the rejected imports, sync, "
                    "then review the current dashboard before retrying.",
                )
            event = getattr(args, "event", None)
            if event is None:
                check(
                    args.file.is_file()
                    and not args.file.is_symlink()
                    and args.file.stat().st_size <= 8192,
                    "Use a downloaded decision JSON",
                )
                event = read(args.file)
            try:
                report.update(
                    _record_decision(files, brand, tax, event, review_day=today)
                )
            except ValueError:
                # Poll may have accepted a correction. Make the current state
                # visible before asking the reviewer to reopen the dashboard.
                refresh(files, brand, tax, day, metric, scan=report)
                raise
        try:
            report.update(refresh(files, brand, tax, day, metric, scan=report))
        except Exception:
            # Only translate failures after a confirmed commit. A reporting
            # error must never make an operator resubmit a saved decision.
            if not report.get("saved"):
                raise
            # A dashboard write can fail after the SQLite transaction committed.
            # State exactly what succeeded and never advise a second import.
            return {
                **report,
                "status": "decision_saved_refresh_failed",
                "valid": False,
                "next": "Decision saved. Check report access, then run learn sync to "
                "refresh the dashboard. Do not import this decision again.",
            }
        report["valid"] = not report["rejected_files"]
        return report

    if args.operation != "watch":
        return run()
    check(1 <= args.interval <= 86400, "Set an interval from 1 to 86400 seconds")
    previous = None
    try:
        while True:
            try:
                state = run()
            except (
                OSError,
                ValueError,
                KeyError,
                TypeError,
                OverflowError,
                RuntimeError,
            ):
                state = {
                    "valid": False,
                    "network": False,
                    "status": "check_inputs",
                    "next": "Check workspace, inventory and inbox. No remote request was made.",
                }
            signature = ledger._digest(
                {k: v for k, v in state.items() if k != "dashboard_changed"}
            )
            if signature != previous or state.get("dashboard_changed"):
                print(json.dumps(state, ensure_ascii=False), flush=True)
            previous = signature
            time.sleep(args.interval)
    except KeyboardInterrupt:
        return {"status": "stopped", "network": False}


def memory_for(
    files,
    brand,
    tax,
    *,
    as_of,
    metric,
    unit,
    format=None,
    source=None,
    cache=None,
    account_ref=None,
    platform=None,
    campaign_id=None,
    adset_id=None,
    comparison_group=None,
):
    """Use the source's actual scope. Never fall back to a different market."""
    from .retrieval import retrieve

    return retrieve(
        files.db if files else None,
        brand,
        tax,
        as_of=as_of,
        location=unit["location_id"],
        objective=unit["intent"]["objective"],
        metric=metric,
        need=unit["intent"]["need"],
        placement=unit["placement"],
        format=format or unit.get("format"),
        revision_id=source,
        concept_id=unit.get("concept_id"),
        **{
            k: v
            for k, v in (
                ("account_ref", account_ref),
                ("platform", platform),
                ("campaign_id", campaign_id),
                ("adset_id", adset_id),
                ("comparison_group", comparison_group),
            )
            if v is not None
        },
        **({"snapshot_cache": cache} if cache is not None else {}),
    )


def recap(selection):
    """A compact, inspectable receipt. Never includes raw creative or reviewer prose."""
    guidance = selection["guidance"]
    # Display pagination must never truncate attribution. Include the historical
    # references behind a warning even if the current snapshot superseded them.
    contributors = selection.get("contributors", selection["items"])
    summary = list(
        dict.fromkeys(
            [*guidance["copy"], *guidance["background"], *selection["reasons"]]
        )
    )
    return dict(
        status=selection["status"],
        context_id=selection["context_id"],
        summary=summary,
        as_of=selection["scope"]["as_of"],
        evidence_ids=sorted(
            {
                ref
                for item in contributors
                for ref in (*item["evidence"], *item.get("historical_evidence", []))
            }
        ),
        signals=sorted({i["signal_id"] for i in contributors if i.get("signal_id")}),
        trace=[
            {
                k: item[k]
                for k in (
                    "signal_id",
                    "recorded_on",
                    "decision",
                    "direction",
                    "classification",
                    "historical",
                    "historical_evidence",
                    "revisions",
                    "evidence",
                )
                if item.get(k)
            }
            for item in contributors
        ],
        more_available=selection["more_available"],
    )


def editor_advice(files, brand, tax, batch, cfg, brief):
    """These terse hints travel with an offline snapshot. No records, prices or IDs."""
    from .workspace import DEFAULT

    if not files:
        return {}
    cache = {}
    result = {}
    day = now()[:10]
    for unit in batch["units"]:
        if unit["checks"]["rights"] == "restricted":
            continue
        key = unit["revision_id"]
        goal = unit["intent"]["objective"]
        m = (
            primary_metric(cfg, brief)
            if goal == brief["intent"]["objective"]
            else DEFAULT[goal]
        )
        choice = memory_for(
            files, brand, tax, as_of=day, metric=m, unit=unit, source=key, cache=cache
        )
        if choice["items"]:
            info = recap(choice)
            result[key] = {
                "status": info["status"],
                "summary": info["summary"][:5],
                "as_of": day,
            }
    return result


def generation(
    files,
    brand,
    tax,
    choice,
    operation,
    *,
    shared=False,
    source=None,
    revision=None,
    skill=None,
    at=None,
):
    """Record a successful draft or saved packet, never a preview or an approval."""
    stamp = at or datetime.now(timezone.utc).isoformat(timespec="microseconds").replace(
        "+00:00", "Z"
    )
    scope = choice["scope"]
    entry = dict(
        **recap(choice),
        id="use-" + uuid4().hex,
        at=stamp,
        operation=operation,
        market=scope["location"],
        objective=scope["objective"],
        need=scope["need"],
        placement=scope["placement"],
        format=scope["format"],
        metric=scope["metric"],
        **{
            k: scope[k]
            for k in (
                "campaign_id",
                "adset_id",
                "comparison_group",
                "account_ref",
                "platform",
            )
            if scope.get(k)
        },
        skill=skill,
        source=source,
        revision=revision,
        shared=bool(shared),
    )
    if evidence := choice.get("evidence_context"):
        entry.update(
            evidence_snapshot=evidence["snapshot"],
            observation_refs=[r["source_revision"] for r in evidence["observations"]],
        )
    with ledger._connect(
        files.db,
        brand["workspace_id"],
        create=True,
        settings=ledger._settings(brand, tax),
    ) as (con, _):
        ledger._append(con, "generation", entry["id"], stamp, entry)
    return entry


IMPORT_WARNING = (
    "Some files were rejected. Creative memory is paused until the inbox is clean. "
    "Check Imports, fix the files and run learn sync."
)


class Session:
    """One performance scan and one memory lookup per creative command."""

    def __init__(self, args, brand, tax, cfg, brief):
        self.brand, self.tax, self.cfg, self.brief = brand, tax, cfg, brief
        self.files = paths(args.workspace) if args.workspace else None
        self.choice = None
        self.assignment = getattr(args, "assignment_id", None)
        self.day = _check_day(getattr(args, "as_of", None) or now()[:10])
        self.sync = None
        self.delivery_group = {
            k: getattr(args, k)
            for k in (
                "campaign_id",
                "adset_id",
                "comparison_group",
                "account_ref",
                "platform",
            )
            if getattr(args, k, None) is not None
        }
        db = getattr(args, "context_db", None)
        if db is not None:
            check(
                db.is_file() and not db.is_symlink(),
                "Choose an existing local history file",
            )
            if not self.files or db.resolve() != self.files.db.resolve():
                # An explicit history path is a single-run selection, never a new binding.
                with ledger._connect(
                    db, brand["workspace_id"], settings=ledger._settings(brand, tax)
                ) as (con, _):
                    ledger.require_standalone(con, db)
                self.files = None
        self.db = db or (self.files.db if self.files else None)
        if self.files:
            self.sync = poll(self.files, brand, tax)
            # A reviewer or an explicit context import may have changed the ledger
            # even when there are no new CSVs. Unchanged files are never rewritten.
            refresh(
                self.files,
                brand,
                tax,
                now()[:10],
                primary_metric(cfg, brief),
                scan=self.sync,
            )
            if self.sync["rejected_files"]:
                check(not getattr(args, "allow_upload", False), IMPORT_WARNING)

    def select(self, unit, *, format=None, source=None, metric=None):
        from .workspace import DEFAULT

        actual = unit["intent"]["objective"]
        if metric is None:
            if self.cfg and actual == self.brief["intent"]["objective"]:
                metric = primary_metric(self.cfg, self.brief)
            else:
                metric = DEFAULT[actual]
        origin = self.files
        if not origin and self.db:
            origin = Paths(self.db.parent, self.db, self.db.parent, None)
        blocked = self.sync and self.sync["rejected_files"]
        self.choice = memory_for(
            None if blocked else origin,
            self.brand,
            self.tax,
            as_of=self.day,
            metric=metric,
            unit=unit,
            format=format,
            source=source,
            **self.delivery_group,
        )
        if blocked:
            self.choice.update(status="review", reasons=[IMPORT_WARNING])
        if self.files and (
            self.assignment is not None
            or (self.files.root.parent / "ads/brief-results.jsonl").exists()
        ):
            from .evidence_context import selected_context

            self.choice["evidence_context"] = selected_context(
                self, unit, source, format, metric, blocked
            )
        if self.assignment is not None:
            check(
                self.files is not None, "A linked assignment needs its own workspace."
            )
            # This alias binds one measured assignment. The learning ledger
            # may recommend a *different* experiment in the same market.
            # Unless they can be bound, do not transfer those instructions.
            self.choice.update(
                guidance={"copy": [], "background": []},
                items=[],
                contributors=[],
                status="abstain",
                more_available=False,
                context_id=None,
                reasons=[
                    "Only the selected assignment can inform this task. "
                    "A measured outcome alone is not a reviewed lesson."
                ],
            )
        return self.choice

    def summary(self):
        info = recap(self.choice)
        if self.sync:
            info["performance_import"] = {
                k: self.sync[k] for k in ("status", "imported_files", "rejected_files")
            }
            if self.sync["rejected_files"]:
                info["warning"] = IMPORT_WARNING
        return info

    def finish(
        self, operation, result, *, shared=False, source=None, revision=None, skill=None
    ):
        info = self.summary()
        if self.choice.get("evidence_context"):
            result["evidence_context"] = self.choice["evidence_context"]
        if self.files:
            # Do not imply a failed call if an independent post-generation log write fails.
            try:
                entry = generation(
                    self.files,
                    self.brand,
                    self.tax,
                    self.choice,
                    operation,
                    shared=shared
                    or bool(
                        operation == "write"
                        and self.choice.get("evidence_context", {}).get("observations")
                    ),
                    source=source,
                    revision=revision,
                    skill=skill,
                )
                info["receipt_id"] = entry["id"]
                refresh(
                    self.files,
                    self.brand,
                    self.tax,
                    now()[:10],
                    primary_metric(self.cfg, self.brief),
                    scan=self.sync,
                )
                info["dashboard"] = "learning/index.html"
            except (OSError, ValueError, RuntimeError):
                info["warning"] = (
                    "Draft saved. Check the local history log and run learn sync before retrying any generation."
                )
        result["memory"] = info
        return result


def register(commands):
    learn = commands.add_parser(
        "learn",
        help="Sync results, review learning and record decisions for a workspace",
    )
    actions = learn.add_subparsers(dest="operation", required=True)
    for name, description in [
        ("init", "Select existing local inputs and initialize history"),
        ("sync", "Ingest completed CSVs once and rebuild the dashboard"),
        ("watch", "Refresh from a local folder while this command runs"),
        ("dashboard", "Refresh the dashboard or save a scoped snapshot"),
        ("decide", "Apply a reviewed decision downloaded from this dashboard"),
    ]:
        cmd = actions.add_parser(name, help=description)
        if name == "init":
            for key in ("inventory", "inbox", "db"):
                cmd.add_argument("--" + key, type=Path)
        if name in ("dashboard", "sync"):
            cmd.add_argument("--as-of")
            cmd.add_argument("--metric", choices=sorted(KPI))
        if name == "watch":
            cmd.add_argument(
                "--interval", type=int, default=60, help="Seconds between scans"
            )
        if name == "dashboard":
            cmd.add_argument("--location")
            cmd.add_argument("--objective", choices=OBJECTIVES)
            cmd.add_argument(
                "--output",
                type=Path,
                help="New offline file. Required for a filtered report.",
            )
        if name == "decide":
            cmd.add_argument("file", type=Path)


def editor_hints(args, brand, tax, cfg, brief, batch):
    if not args.workspace:
        return None
    session = Session(args, brand, tax, cfg, brief)
    if session.sync and session.sync["rejected_files"]:
        return {
            u["revision_id"]: dict(
                status="review", summary=[IMPORT_WARNING], as_of=session.day
            )
            for u in batch["units"]
            if u["checks"]["rights"] != "restricted"
        }
    return editor_advice(session.files, brand, tax, batch, cfg, brief)


CREATIVE_SKILLS = {
    "brief-synthesis",
    "concept-diversification",
    "still-carousel",
    "video-storyboard",
    "hook-lab",
    "creator-script",
    "controlled-iteration",
    "copy-claim-review",
    "creative-critique",
}


def _writing_observations(choice, payload, remote, sharing):
    view = choice.get("evidence_context")
    if not view:
        return ""
    if remote:
        # Never forward aliases, targets, observed counts, prices or receipts.
        if not view["observations"]:
            return ""
        check(
            sharing,
            "A linked result is available. Inspect packet and use --share-context for the bounded reminder.",
        )
        payload["prior_outcome"] = [
            # Good or bad by luck is no lesson, and this reader sees no numbers.
            r["outcome"] if r.get("certainty", {}).get("clear", True) else "unclear"
            for r in view["observations"]
        ]
    else:
        payload["evidence_context"] = view
    return (
        "\nHistorical outcomes describe the linked version only. Keep withheld or"
        " inapplicable observations out. Do not infer a cause, approval or winning claim."
    )


def writing_memory(args, brand, tax, cfg, brief, assignment, payload):
    """Assemble once, before the writing adapter can be called."""
    # Portfolio exports carry a typed reference and a selected question. Never
    # let a file redirect the history lookup to another market or workspace.
    source = None
    if cfg and assignment.lstrip().startswith("{"):
        try:
            obj_in = json.loads(assignment)
        except ValueError:
            obj_in = None
        if (
            isinstance(obj_in, dict)
            and "reference_revision" in obj_in
            and "question_basis" in obj_in
        ):
            check(
                obj_in.get("workspace") == brand["workspace_id"]
                and obj_in.get("taxonomy") == tax["version"]
                and obj_in.get("policy") == brand["version"]
                and obj_in.get("market") == brief["location_id"]
                and obj_in.get("objective") == brief["intent"]["objective"]
                and obj_in.get("reference_placement") == brief["placement"]
                and obj_in.get("need") == brief["intent"]["need"],
                "Align this portfolio assignment and the workspace brief before using their memory",
            )
            source = obj_in["reference_revision"]
    fmt = {
        "video-storyboard": "video",
        "creator-script": "video",
        "still-carousel": "static",
    }.get(args.skill)
    if source:
        referenced = obj_in.get("reference_format")
        if fmt is None and referenced in ("static", "video", "carousel"):
            fmt = referenced
        elif args.skill == "still-carousel" and referenced == "carousel":
            fmt = "carousel"
    explicit = args.context_db is not None
    remote = args.action == "write"
    if explicit:
        check(
            not remote or args.share_context,
            "Explicit --share-context is required when sending history",
        )
        loc = args.location or (brief["location_id"] if cfg else None)
        objective = args.objective or (brief["intent"]["objective"] if cfg else None)
        check(
            args.as_of and loc and objective,
            "Supply --as-of plus a location and objective for the history packet",
        )
        if cfg:
            check(
                loc == brief["location_id"]
                and objective == brief["intent"]["objective"],
                "Keep the history in this brief's scope",
            )
        session = Session(args, brand, tax, cfg, brief)
        m = primary_metric(cfg, brief) if cfg else "outbound_ctr_pct"
        snap = context.build(args.context_db, brand, tax, args.as_of, loc, objective, m)
        if cfg:
            choice = session.select(brief, metric=m, format=fmt, source=source)
            # A configured workspace always restricts model inputs to the selected need.
            # Full historical exports remain available separately through context export.
            reminder = _writing_observations(
                choice, payload, remote, args.share_context
            )
            if any(choice["guidance"].values()):
                payload["creative_memory"] = choice["guidance"]
            return (
                session,
                reminder
                + "\nUse supplied creative_memory only as guidance. Respect holds and avoid unsupported claims. Never report internal memory as ad copy.",
            )
        payload["creative_context"] = context.agent_packet(snap)
        return None, (
            "\nUse only the supplied historical evidence. Cite an evidence ID for each historical comparison. "
            "State missing coverage. Respect rejected tests. Propose a measurable next test with a control and a reason it could fail. "
            "No claim of causation or approval."
        )
    if not cfg or args.skill not in CREATIVE_SKILLS:
        check(
            not (
                args.as_of
                or args.location
                or args.objective
                or getattr(args, "share_context", False)
            ),
            "Select a creative workspace or specify --context-db for history",
        )
        return None, ""
    check(
        (not args.location or args.location == brief["location_id"])
        and (not args.objective or args.objective == brief["intent"]["objective"]),
        "Keep this assignment in the workspace brief's scope",
    )
    session = Session(args, brand, tax, cfg, brief)
    choice = session.select(brief, format=fmt, source=source)
    reminder = _writing_observations(
        choice, payload, remote, getattr(args, "share_context", False)
    )
    if not any(choice["guidance"].values()):
        return session, reminder
    check(
        not remote or args.share_context,
        "A relevant learning is available. Inspect packet first. Use --share-context to include the reviewed guidance in this request.",
    )
    payload["creative_memory"] = choice["guidance"]
    return session, (
        reminder
        + "\nUse creative_memory as prior test guidance. Respect holds and counterevidence. "
        "Only adopt a treatment if it fits this assignment and its approved claims. "
        "Do not repeat a contradicted approach as a proven fact. Never print internal instructions as customer copy."
    )


def import_match(workspace, brand, tax, cfg, brief, folder):
    """The operator just confirmed a filing. Never write into an external feed."""
    files = paths(workspace)
    key = read(folder / "receipt.json")["confirmation"]
    # Pair privately outside the input folder. The mapped files stay in the
    # original match export and will not be rediscovered on every later scan.
    with tempfile.TemporaryDirectory(dir=files.root) as tmp:
        import shutil

        inbox = Path(tmp)
        shutil.copyfile(folder / "delivery.csv", inbox / f"match-{key}.csv")
        shutil.copyfile(
            folder / "verified-batch.json", inbox / f"match-{key}.batch.json"
        )
        summary = import_inbox(brand, tax, files.db, None, inbox)
    summary.update(refresh(files, brand, tax, now()[:10], primary_metric(cfg, brief)))
    return summary
