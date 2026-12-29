"""Workspace-bound local history of creative facts, observations and daily delivery."""

import csv
import json
import os
import re
import sqlite3
from collections import defaultdict
from contextlib import closing, contextmanager
from decimal import Decimal
from hashlib import sha256
from pathlib import Path

from .contracts import DISPLAY_LABELS, SLUG, schemas, vocab
from .offers import POLICY as OFFER_POLICY
from .vision_audit import audit_unit
from .metrics import (
    SCOPE,
    _day,
    _group,
    _read,
    _totals,
    group_fields,
    group_key,
    GROUP_FIELDS,
)
from .review import check, ts, validate, validate_inventory

APPLICATION_ID = 0x43534C31  # CSL1
# These entries say what was done here. Nothing in them depends on the settings.
RECEIPTS = ("workspace", "performance_import")


def _encode(value):
    return json.dumps(value, allow_nan=False, sort_keys=True, separators=(",", ":"))


def _digest(value):
    return sha256(_encode(value).encode()).hexdigest()


def _pick(data, *fields):
    return {name: data[name] for name in fields}


def _instant(value):
    # Fixed-width UTC stamps sort correctly even across fractional-second precision.
    return ts(value).isoformat(timespec="microseconds").replace("+00:00", "Z")


def _settings(brand, tax):
    # Only IDs enter past observations. Display labels, writing style and colours
    # affect the next draft, while the underlying vocabulary and policy stay pinned.
    pinned = {
        k: v for k, v in brand.items() if k not in DISPLAY_LABELS and k != "voice"
    }
    return dict(
        schema_version="ledger-v1",
        workspace_id=brand["workspace_id"],
        brand_version=brand["version"],
        taxonomy_version=tax["version"],
        minimum_confidence=brand["policy"]["minimum_confidence"],
        settings_digest=_digest([brand, tax]),
        # Releases before 1.3.0 pinned the colours too. Only for comparing, never saved.
        colours_digest=_digest([pinned, tax]),
        policy_digest=_digest([{**pinned, "palette": None}, tax]),
    )


@contextmanager
def _connect(path, workspace_id, *, create=False, settings=None):
    """One serial writer or a consistent read-only snapshot. Never adopt another DB."""
    path = Path(path).absolute()
    if settings is not None:
        settings = dict(settings)
        colours_digest = settings.pop("colours_digest")
    check(not path.is_symlink(), "Use a local ledger file")
    try:
        if create:
            path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            try:
                os.close(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600))
            except FileExistsError:
                pass
        check(path.is_file(), "Expected a local ledger file")
        empty = path.stat().st_size == 0
        uri = path.as_uri() + ("?mode=rw" if create else "?mode=ro")
        with closing(sqlite3.connect(uri, uri=True, isolation_level=None)) as con:
            con.execute("PRAGMA trusted_schema = OFF")
            con.execute("BEGIN IMMEDIATE" if create else "BEGIN")
            if (
                create
                and empty
                and not con.execute("SELECT 1 FROM sqlite_master").fetchone()
            ):
                con.execute(f"PRAGMA application_id = {APPLICATION_ID}")
                con.execute("CREATE TABLE settings (config TEXT NOT NULL)")
                con.execute("INSERT INTO settings VALUES (?)", (_encode(settings),))
                con.execute(
                    """CREATE TABLE history (
                           kind TEXT NOT NULL, ref TEXT NOT NULL, stamp TEXT NOT NULL,
                           signature TEXT NOT NULL, payload TEXT NOT NULL,
                           PRIMARY KEY (kind, ref, stamp)
                       ) WITHOUT ROWID"""
                )
            check(
                con.execute("PRAGMA application_id").fetchone()[0] == APPLICATION_ID,
                "Expected a Creative Signal ledger",
            )
            (row,) = con.execute("SELECT config FROM settings").fetchall()
            saved = json.loads(row[0])
            check(saved["schema_version"] == "ledger-v1", "Unknown ledger format")
            check(saved["workspace_id"] == workspace_id, "Wrong ledger workspace")
            if settings is not None:
                if not con.execute(
                    "SELECT 1 FROM history WHERE kind NOT IN (?, ?)", RECEIPTS
                ).fetchone():
                    # No ad, result or draft yet, so the settings can still change.
                    saved = settings.copy()
                    if create:
                        con.execute("UPDATE settings SET config=?", (_encode(saved),))
                elif "policy_digest" not in saved:
                    # Earlier releases stored only an all-or-nothing fingerprint.
                    # Never infer compatibility without the original settings.
                    original = {
                        k: v for k, v in settings.items() if k != "policy_digest"
                    }
                    check(
                        original == saved,
                        "Ledger settings have changed. Restore the original brand and "
                        "taxonomy, run learn sync once, then reapply voice or label edits. "
                        "For policy changes see docs/history-upgrades.md.",
                    )
                    if create:
                        saved = settings.copy()
                        con.execute("UPDATE settings SET config=?", (_encode(saved),))
                else:
                    if saved["policy_digest"] == colours_digest:
                        saved["policy_digest"] = settings["policy_digest"]
                        if create:
                            con.execute(
                                "UPDATE settings SET config=?", (_encode(saved),)
                            )
                    check(
                        {**saved, "settings_digest": settings["settings_digest"]}
                        == settings,
                        "Ledger settings have changed. Restore the original settings or "
                        "start a new workspace version. See docs/history-upgrades.md.",
                    )
            yield con, saved
            con.commit()
    except (sqlite3.Error, OSError):
        raise ValueError("Unable to access this local ledger") from None


def _append(con, kind, ref, stamp, data, *, identity=None):
    """Never overwrite a key, including when replaying an older export."""
    signature = _digest(data if identity is None else identity)
    prior = con.execute(
        "SELECT signature FROM history WHERE kind=? AND ref=? AND stamp=?",
        (kind, ref, stamp),
    ).fetchone()
    if prior:
        check(prior[0] == signature, f"Conflicting {kind} record for an existing key")
        return 0
    con.execute(
        "INSERT INTO history VALUES (?,?,?,?,?)",
        (kind, ref, stamp, signature, _encode(data)),
    )
    return 1


def _latest(con, kind, until):
    # Only source-effective dates are available. A later backfill may add history.
    rows = con.execute(
        """SELECT h.ref, h.payload FROM history h JOIN (
               SELECT ref, MAX(stamp) AS stamp FROM history
               WHERE kind=? AND stamp < ? GROUP BY ref
           ) m ON h.ref=m.ref AND h.stamp=m.stamp
           WHERE h.kind=? ORDER BY h.ref""",
        (kind, until, kind),
    )
    for ref, payload in rows:
        yield ref, json.loads(payload)


def require_standalone(con, db):
    """A managed history cannot be used to skip a current workspace inbox check."""
    location = Path(db).resolve().parent
    check(
        not con.execute(
            "SELECT 1 FROM history WHERE kind IN ('workspace', 'performance_import', 'performance_use', 'decision_detail', 'generation') LIMIT 1"
        ).fetchone()
        and not (
            location.name == "learning"
            and (location.parent / "workspace.json").is_file()
        ),
        "This history belongs to a workspace. Use --workspace to check its current inbox.",
    )


def _observe(unit):
    # Store only supported values. Keep the confidence gate at read time.
    from copy import deepcopy

    vision = deepcopy(unit["vision"])
    audit = audit_unit(unit, 0)
    for tags, issues in [
        (vision["axes"], audit["axis_issues"]),
        *[
            (part["tags"], verdict["tag_issues"])
            for part, verdict in zip(vision["segments"], audit["segments"])
        ],
    ]:
        for field, reason in issues.items():
            if reason not in ("unclear", "inapplicable"):
                tags[field] = {
                    "value": "unclear",
                    "confidence": None,
                    "evidence_ids": [],
                }
    if offer := vision["axes"].get("offer_type"):
        offer.pop("not_terms", None)  # The other lines of the ad stay out of here.
        offer.pop("amounts", None)  # Raw quotes stay in the private evidence.
    return dict(
        audit_version="evidence-video-v2"
        if unit["format"] == "video"
        else "evidence-v1",
        offer_policy=OFFER_POLICY,
        observation=_pick(
            vision,
            "source",
            "model_ref",
            "prompt_version",
            "observed_at",
            "locale",
            "taxonomy_version",
        ),
        tags=vision["axes"],
        segments=vision["segments"],
        evidence=[
            _pick(e, "id", "source", "part", "start_ms", "end_ms", "box")
            for e in vision["evidence"]
        ],
    )


def _drop_offer(tags):
    """An offer, or a “no offer”, from before the kit asked for its evidence.

    The record stays as it is. It only doesn't count until somebody labels it again.
    """
    offer = tags.get("offer_type")
    if not offer or offer["value"] in ("unclear", "inapplicable"):
        return False
    tags["offer_type"] = dict(value="unclear", confidence=None, evidence_ids=[])
    return True


def _check_parent(con, rid, parent):
    # An unresolved parent is allowed. Check again when its own row arrives.
    seen = {rid}
    while parent:
        check(parent not in seen, "Cycle in revision lineage")
        seen.add(parent)
        row = con.execute(
            "SELECT payload FROM history WHERE kind='revision' AND ref=?", (parent,)
        ).fetchone()
        parent = json.loads(row[0])["parent_revision_id"] if row else None


def _revision_identity(unit):
    """Use this exact identity for writes and cross-store confirmation."""
    parts = [
        _pick(
            part,
            "media",
            "sha256",
            "width",
            "height",
            "duration_ms",
            "dhash64",
            "asset_id",
        )
        for part in unit["parts"]
    ]
    meta = _pick(
        unit,
        "revision_id",
        "concept_id",
        "execution_id",
        "parent_revision_id",
        "experiment",
        "location_id",
        "placement",
        "format",
        "completeness",
    )
    meta.update(
        intent=_pick(unit["intent"], "need", "objective"),
        part_count=len(parts),
        missing_digest=any(not p["sha256"] for p in parts),
    )
    return [meta, parts, unit["copy"], unit["intent"]]


def revision_signature(unit):
    return _digest(_revision_identity(unit))


def _unit(con, unit, batch, ready, added):
    rid = unit["revision_id"]
    # Extend validate_inventory's identity checks across independent uploads.
    _append(con, "execution", unit["execution_id"], "", unit["concept_id"])
    for part in unit["parts"]:
        file = _pick(
            part, "media", "sha256", "width", "height", "duration_ms", "dhash64"
        )
        _append(con, "asset", part["asset_id"], "", None, identity=file)
        if file["sha256"]:
            _append(con, "file", file["sha256"], "", None, identity=file)
    identity = _revision_identity(unit)
    inserted = _append(con, "revision", rid, "", identity[0], identity=identity)
    if inserted:
        _check_parent(con, rid, unit["parent_revision_id"])
        added["revisions"] += inserted
    state = dict(
        batch_as_of=batch["as_of"],
        inventory_verified=ready,
        **_pick(unit, "status", "last_delivery"),
        **_pick(unit["checks"], "rights", "claim_review"),
    )
    added["states"] += _append(con, "state", rid, _instant(batch["as_of"]), state)
    vision = unit["vision"]
    if vision:
        added["observations"] += _append(
            con,
            "observation",
            rid,
            _instant(vision["observed_at"]),
            _observe(unit),
            identity=vision,
        )


def _event(con, event, settings):
    check(
        event["workspace_id"] == settings["workspace_id"]
        and event["policy_version"] == settings["brand_version"]
        and event["taxonomy_version"] == settings["taxonomy_version"],
        "Feedback outside the ledger workspace or settings",
    )
    check(
        con.execute(
            "SELECT 1 FROM history WHERE kind='state' AND ref=? AND stamp<=? LIMIT 1",
            (event["revision_id"], _instant(event["recorded_at"])),
        ).fetchone(),
        "Feedback requires a known revision at the event time",
    )
    return _append(
        con,
        "feedback",
        event["event_id"],
        "",
        _pick(event, "revision_id", "recorded_at", "role", "finding_id", "response"),
        identity=event,
    )


def _delivery(con, records, zone):
    count = 0
    # Reporting-day boundaries must stay stable within each platform account.
    accounts, uses = set(), set()
    for row in records:
        account = (row["platform"], row["account_ref"])
        if account not in accounts:
            _append(con, "timezone", _encode(account), "", zone)
            accounts.add(account)
        use = (*account, row["usage_id"])
        if use not in uses:
            # The usage alias identifies the original assignment across dates, even
            # across CSV files. Legacy ledgers predate the delivery_group binding.
            prefix = _encode(use)[:-1] + ","
            original = con.execute(
                "SELECT payload FROM history WHERE kind='delivery' AND ref>=? AND ref<? LIMIT 1",
                (prefix, prefix + "~"),
            ).fetchone()
            if original:
                check(
                    group_key(json.loads(original[0])) == group_key(row),
                    "The campaign group for a delivery alias changed. Reconcile the source.",
                )
            _append(con, "delivery_group", _encode(use), "", group_fields(row))
            uses.add(use)
        row = {k: v for k, v in row.items() if k not in GROUP_FIELDS or v}
        ref = _encode((*use, row["day"].isoformat()))
        fact = dict(
            row, timezone=zone, spend=str(row["spend"]), day=row["day"].isoformat()
        )
        count += _append(
            con,
            "delivery",
            ref,
            row["data_through"],
            fact,
            identity=dict(fact, spend=str(row["spend"].normalize())),
        )
    return count


def ingest(
    db: Path,
    brand: dict,
    tax: dict,
    batch: dict,
    delivery: Path | None = None,
    feedback: list[dict] | None = None,
) -> dict:
    """Validate and commit a complete increment together or roll everything back."""
    _, units, ready = validate_inventory(brand, tax, batch)
    settings = _settings(brand, tax)
    workspace = settings["workspace_id"]
    # Limit custom vocabulary exports to opaque identifiers, including axis names.
    labels = [tax["version"]]
    for group in vocab(brand, tax).values():
        for field, values in group.items():
            labels.extend([field, *values])
    check(
        all(isinstance(v, str) and re.fullmatch(SLUG["pattern"], v) for v in labels),
        "Use lowercase identifiers for ledger vocabulary",
    )
    check(feedback is None or isinstance(feedback, list), "Expected a list of events")
    if feedback:
        schema = schemas(brand, tax)["feedback"]
        for event in feedback:
            validate(event, schema)

    records, duplicates, zone = (), 0, None
    if delivery is not None:
        try:
            records, duplicates, zone = _read(Path(delivery), workspace)
        except (OSError, csv.Error, UnicodeError):
            raise ValueError("Unable to read delivery as UTF-8 CSV") from None

    added = dict(revisions=0, states=0, observations=0, delivery=0, feedback=0)
    with _connect(db, workspace, create=True, settings=settings) as (con, _):
        for unit in units:
            _unit(con, unit, batch, ready, added)
        added["delivery"] = _delivery(con, records, zone)
        for event in feedback or []:
            added["feedback"] += _event(con, event, settings)
    return dict(workspace_id=workspace, added=added, duplicate_rows=duplicates)


def _scope(scope, rows):
    first, last = min(r["day"] for r in rows), max(r["day"] for r in rows)
    totals = _totals(rows)
    flags = [
        "missing_" + key
        for key in ("inquiries", "qualified_inquiries")
        if totals[key] is None
    ]
    if not totals["impressions"]:
        flags.append("no_impressions")
    if totals["days"] < (last - first).days + 1:
        flags.append("gaps_in_delivery")
    if not any(group_key(rows[0])) and len({r["usage_id"] for r in rows}) > 1:
        flags.append("unscoped_multiple_uses")
    return dict(
        zip((*SCOPE, "timezone"), scope[: len(SCOPE) + 1], strict=True),
        **group_fields(rows[0]),
        first_day=first.isoformat(),
        last_day=last.isoformat(),
        totals=totals,
        flags=flags,
    )


def _prior_cutoffs(con, bindings, as_of):
    # A backfill can arrive after the review with an earlier source date.
    # The original cutoff must exist for every row, including the first.
    ref, current = bindings[0]
    for (stamp,) in con.execute(
        "SELECT stamp FROM history WHERE kind='delivery' AND ref=? AND stamp<=? "
        "AND stamp<? ORDER BY stamp DESC",
        (ref, as_of, current["data_through"]),
    ):
        yield stamp


def _prior_scope(con, bindings, cutoff):
    """Rebuild one earlier measurement only if every use/day is unchanged.

    The caller also checks the original fact ID (including the prior row count).
    """
    previous = []
    for ref, current in bindings:
        record = con.execute(
            "SELECT payload FROM history WHERE kind='delivery' AND ref=? AND stamp=?",
            (ref, cutoff),
        ).fetchone()
        if not record:
            return None
        row = json.loads(record[0])
        row["day"] = _day(row["day"])
        row["spend"] = Decimal(row["spend"])
        if row != {**current, "data_through": cutoff}:
            return None
        previous.append(row)
    return _scope(tuple(previous[0][k] for k in (*SCOPE, "timezone")), previous)


def _join(con, until, revisions, delivery_objective, delivery_bindings=None):
    groups = defaultdict(list)
    cutoffs = set()
    for ref, row in _latest(con, "delivery", until):
        # Filter after resolving corrections and before measuring coverage.
        if delivery_objective is not None and row["objective"] != delivery_objective:
            continue
        row["day"] = _day(row["day"])
        row["spend"] = Decimal(row["spend"])
        status, rid = _group(revisions.get(row["revision_id"]), "revision_id")
        scope = tuple(row[k] for k in (*SCOPE, "timezone")) + group_key(row)
        groups[status, rid, scope].append(row)
        if delivery_bindings is not None and status == "mapped":
            # Private transient input for checking re-exports. Never include
            # usage keys or raw daily rows in snapshots or agent packets.
            delivery_bindings.setdefault((rid, scope), []).append((ref, row))
        cutoffs.add(row["data_through"])
    unmatched = []
    for (status, rid, scope), rows in sorted(groups.items()):
        record = _scope(scope, rows)
        if status == "mapped":
            revisions[rid]["scopes"].append(record)
        else:
            unmatched.append(dict(record, reason=status))
    flags = []
    if not groups:
        flags.append("missing_delivery")
    if unmatched:
        flags.append("unmatched_delivery")
    if len(cutoffs) > 1:
        flags.append("mixed_cutoffs")
    return unmatched, flags


def _flag(unit, revisions, floor):
    flags = unit["flags"]
    if not unit["observation"]:
        flags.append("missing_observation")
    if unit["completeness"] != "full":
        flags.append("incomplete_revision")
    if unit["status"] == "draft":
        flags.append("draft_revision")
    if not unit["scopes"]:
        flags.append("missing_delivery")
    if not unit["inventory_verified"]:
        flags.append("inventory_unverified")
    if unit["parent_revision_id"] and unit["parent_revision_id"] not in revisions:
        flags.append("missing_parent")
    if unit.pop("missing_digest"):
        flags.append("missing_digest")
    for tags in [unit["tags"], *(s["tags"] for s in unit["segments"])]:
        for tag in tags.values():
            if tag["confidence"] is not None and tag["confidence"] < floor:
                tag["value"] = "unclear"
                if "low_confidence" not in flags:
                    flags.append("low_confidence")
            if tag["value"] == "unclear" and "unclear_tags" not in flags:
                flags.append("unclear_tags")


def snapshot(
    db: Path,
    workspace_id: str,
    as_of: str,
    *,
    brand: dict | None = None,
    tax: dict | None = None,
    delivery_objective: str | None = None,
    _delivery_bindings=None,
) -> dict:
    """Read facts as of a date. A delivery filter leaves the inventory intact."""
    check(isinstance(as_of, str), "Expected a valid YYYY-MM-DD date")
    until = _day(as_of).isoformat() + "T24"
    check((brand is None) == (tax is None), "Supply both brand and taxonomy")
    expected = _settings(brand, tax) if brand is not None else None
    with _connect(db, workspace_id, settings=expected) as (con, settings):
        states = dict(_latest(con, "state", until))
        revisions = {
            rid: dict(
                meta,
                **states[rid],
                observation=None,
                tags={},
                segments=[],
                evidence=[],
                scopes=[],
                feedback={},
                flags=[],
            )
            for rid, meta in _latest(con, "revision", until)
            if rid in states
        }
        for rid, observation in _latest(con, "observation", until):
            if rid in revisions:
                expected_audit = (
                    "evidence-video-v2"
                    if revisions[rid]["format"] == "video"
                    else "evidence-v1"
                )
                offers = observation.pop("offer_policy", None)
                if observation.pop("audit_version", None) != expected_audit:
                    revisions[rid]["flags"].append("needs_evidence_reaudit")
                else:
                    if offers != OFFER_POLICY and _drop_offer(observation["tags"]):
                        revisions[rid]["flags"].append("needs_offer_reaudit")
                    revisions[rid].update(observation)
        for _, event in _latest(con, "feedback", until):
            rid = event["revision_id"]
            if rid in revisions and _instant(event["recorded_at"]) < until:
                counts = revisions[rid]["feedback"]
                key = event["response"]
                counts[key] = counts.get(key, 0) + 1
        unmatched, flags = _join(
            con, until, revisions, delivery_objective, _delivery_bindings
        )
    for unit in revisions.values():
        _flag(unit, revisions, settings["minimum_confidence"])
    if not revisions:
        flags.append("missing_inventory")
    settings.pop("settings_digest")
    settings.pop("policy_digest", None)
    return dict(
        settings,
        as_of=as_of,
        coverage="supplied_rows_only",
        revisions=list(revisions.values()),
        unmatched=unmatched,
        flags=flags,
    )
