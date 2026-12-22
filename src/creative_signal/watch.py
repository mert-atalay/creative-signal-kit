"""Dated observations of other advertisers. No ad delivery or creative ownership implied."""

from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from hashlib import sha256
import json
import re
import base64
from pathlib import Path

from .contracts import DATE, SLUG, arr, enum, obj, read, vocab
from .first_run import _folder, _json
from .review import check, validate, validate_inventory
from .vision_audit import audit_unit
from .workspace import _safe_strings

COUNTRY = {"type": "string", "pattern": "^[A-Z]{2}$"}
FLAG = {"type": "boolean"}
POS = {"type": "integer", "minimum": 0}
STREAM = ("competitor", "country", "source", "scope_key")
DEMO = "fictional"
SOURCES = enum(
    "fictional meta_library motion_inspo google_transparency tiktok_library public_site approved_export"
)
ARCHIVE = obj(
    schema={"const": "creative-signal/archive-v1"},
    source={"const": "meta_ad_library"},
    competitor=SLUG,
    country=COUNTRY,
    observed_on=DATE,
    scope={"const": "active"},
    scope_key={"type": "string", "pattern": "^scope-[0-9a-f]{24}$"},
    complete=FLAG,
    reason=enum("end page_limit cursor_error truncated empty_sample"),
    pages=POS,
    checked=POS,
    ads=arr(
        obj(
            ad_alias={"type": "string", "pattern": "^ad-[0-9a-f]{24}$"},
            state={"const": "active"},
        ),
        0,
        50000,
    ),
)


def watch_schema(brand, tax):
    # Only the operator's short descriptions and controlled choices can enter a capture.
    tags = vocab(brand, tax)
    codes = {k: enum(v) for k, v in {**tags["axes"], **tags["frames"]}.items()}
    fields = obj(ad_alias=SLUG, state=enum("active inactive unknown"))
    fields["properties"].update(
        family=SLUG,
        product=SLUG,
        format=enum("static carousel video other"),
        destination=enum("product collection home inquiry editorial store other"),
        tags={"type": "object", "properties": codes, "additionalProperties": False},
        evidence_ref=SLUG,
        basis=enum("creative library transcript landing_page reviewed_vision"),
        note={"type": "string", "minLength": 1, "maxLength": 240},
    )
    capture = obj(
        competitor=SLUG,
        country=COUNTRY,
        source=SOURCES,
        scope_key=SLUG,
        observed_on=DATE,
        complete=FLAG,
        ads=arr(fields, 0, 5000),
    )
    return obj(
        schema={"const": "creative-signal/watch-v1"},
        workspace_id={"const": brand["workspace_id"]},
        taxonomy={"const": tax["version"]},
        captures=arr(capture, 1, 2000),
    )


def _capture_archive(payload):
    from tools.archive_export import EU, PAGE_SIZE, MAX_PAGES

    validate(payload, ARCHIVE)
    check(
        payload["country"] in EU
        and 1 <= payload["pages"] <= MAX_PAGES
        and payload["checked"] <= payload["pages"] * PAGE_SIZE,
        "Invalid archive scope",
    )
    check(
        (payload["reason"] != "empty_sample" or not payload["checked"])
        and (payload["reason"] != "end" or payload["checked"]),
        "Invalid archive outcome",
    )
    check(
        payload["checked"]
        == len(payload["ads"])
        == len({a["ad_alias"] for a in payload["ads"]}),
        "Archive totals disagree with distinct IDs",
    )
    check(
        payload["complete"] == (payload["reason"] == "end" and payload["checked"] > 0),
        "Archive coverage conflicts with the collection outcome",
    )
    return {
        k: payload[k] for k in (*STREAM, "observed_on", "complete", "ads", "reason")
    }


def _guard(values):
    for field, s in values.items():
        if not isinstance(s, str):
            continue
        if field in ("ad_alias", "scope_key") and re.fullmatch(
            "(?:ad|scope)-[a-f0-9]{24}", s
        ):
            continue
        _safe_strings(s)
        check(
            not re.search(
                r"(?i)www[.]|(?:[+]?[0-9][(). -]*){9,}|[A-Z0-9_-]+[.](?:com|org|net|io|co|ca|app|ai)\b",
                s,
            ),
            "Use neutral aliases and short descriptions without contact details",
        )


def _read_inputs(brand, tax, paths, notes):
    schema = watch_schema(brand, tax)
    inputs = list(paths) + ([notes] if notes else [])
    check(
        len(inputs) <= 1024
        and all(p.is_file() and not p.is_symlink() for p in inputs)
        and sum(p.stat().st_size for p in inputs) <= 32 * 1024 * 1024,
        "Use at most 1,024 local files totalling 32 MiB",
    )
    entity = {}
    row_count = 0
    calendar = defaultdict(dict)
    check(paths, "Choose at least one watch capture or archive file")
    for path in paths:
        doc = read(path)
        if isinstance(doc, dict) and doc.get("schema") == "creative-signal/archive-v1":
            captures = [_capture_archive(doc)]
        else:
            validate(doc, schema)
            captures = doc["captures"]
        for capture in captures:
            _guard(capture)
            row_count += len(capture["ads"])
            check(row_count <= 100000, "Use at most 100,000 observations per report")
            stream = tuple(capture[k] for k in STREAM)
            if stream[2] == "meta_ad_library":
                check(
                    entity.setdefault(stream[3], stream[0]) == stream[0],
                    "Archive scope has conflicting advertiser names",
                )
            day = capture["observed_on"]
            check(
                date.fromisoformat(day) <= datetime.now(timezone.utc).date(),
                "Future observation date",
            )
            check(
                (stream[2] == DEMO) == (brand["workspace_id"] == "demo"),
                "Keep fictional examples in the demo workspace. Supply your brand for real research.",
            )
            rows = {}
            for ad in capture["ads"]:
                key = ad["ad_alias"]
                _guard(ad)
                if stream[2] == "meta_ad_library":
                    check(
                        entity.setdefault(key, stream[0]) == stream[0],
                        "One ad is attached to two advertiser names",
                    )
                if len(ad) > 2:
                    check(
                        {"note", "basis", "evidence_ref"} <= ad.keys(),
                        "Each annotated ad needs a source reference, observation and evidence basis",
                    )
                    _guard(ad.get("tags", {}))
                check(
                    key not in rows or rows[key] == ad,
                    "One ID has conflicting observations on the same day",
                )
                rows[key] = ad
            item = {
                "complete": capture["complete"],
                "ads": rows,
                "reason": capture.get("reason", "operator"),
            }
            previous = calendar[stream].get(day)
            check(
                not previous or previous == item,
                "Conflicting snapshots for one scope and day",
            )
            calendar[stream][day] = item
    if notes:
        # Separate annotations for archive IDs. They cannot change API scope, completeness or status.
        validate_notes(brand, tax, calendar, read(notes))
    return calendar


def validate_notes(brand, tax, calendar, notes):
    fields = watch_schema(brand, tax)["properties"]["captures"]["items"]["properties"][
        "ads"
    ]["items"]
    fields["properties"].pop("state")
    fields["required"] = ["ad_alias", "note", "basis", "evidence_ref"]
    validate(
        notes,
        obj(
            schema={"const": "creative-signal/watch-notes-v1"},
            workspace_id={"const": brand["workspace_id"]},
            taxonomy={"const": tax["version"]},
            entries=arr(
                obj(
                    competitor=SLUG,
                    country=COUNTRY,
                    scope_key=SLUG,
                    observed_on=DATE,
                    annotation=fields,
                ),
                1,
                5000,
            ),
        ),
    )
    for entry in notes["entries"]:
        stream = (
            entry["competitor"],
            entry["country"],
            "meta_ad_library",
            entry["scope_key"],
        )
        extra = entry["annotation"]
        ad = (
            calendar.get(stream, {})
            .get(entry["observed_on"], {})
            .get("ads", {})
            .get(extra["ad_alias"])
        )
        check(
            ad and "note" not in ad,
            "Each annotation must point to one matching archive observation",
        )
        _guard(extra)
        _guard(extra.get("tags", {}))
        ad.update(extra)


def _tags(ad):
    return {
        k: v
        for k, v in ad.get("tags", {}).items()
        if v not in ("unclear", "inapplicable")
    }


def _mix(rows):
    dimensions = defaultdict(Counter)
    for row in rows:
        for k, v in _tags(row).items():
            dimensions[k][v] += 1
        for k in ("format", "destination", "product"):
            if k in row:
                dimensions[k][row[k]] += 1
    return {k: dict(v.most_common()) for k, v in sorted(dimensions.items())}


def _timeline(stream, calendar):
    dates = sorted(calendar)
    latest = dates[-1]
    previous = dates[-2] if len(dates) > 1 else None
    capture = calendar[latest]
    old = calendar[previous]["ads"] if previous else {}
    current = capture["ads"]
    complete = bool(previous and capture["complete"] and calendar[previous]["complete"])
    seen = defaultdict(list)
    for day in dates:
        for key in calendar[day]["ads"]:
            seen[key].append(day)
    changes = Counter()
    rows = []
    for key, ad in sorted(current.items()):
        prior = old.get(key)
        change = (
            "baseline"
            if not previous
            else "reobserved"
            if prior
            else "returned"
            if len(seen[key]) > 1
            else "first_seen"
        )
        if change == "returned" and not complete:
            change = "reobserved"
        delta = {}
        if prior:
            left = {
                **_tags(prior),
                **{
                    k: prior[k]
                    for k in ("state", "format", "destination", "product")
                    if k in prior
                },
            }
            right = {
                **_tags(ad),
                **{
                    k: ad[k]
                    for k in ("state", "format", "destination", "product")
                    if k in ad
                },
            }
            delta = {
                k: [left[k], right[k]]
                for k in sorted(left.keys() & right.keys())
                if left[k] != right[k]
            }
            if delta:
                change = "changed_record"
        changes[change] += 1
        rows.append(
            {
                **ad,
                "change": change,
                "changed_fields": delta,
                "first_observed": seen[key][0],
                "seen_on": len(seen[key]),
            }
        )
    active = [r for r in rows if r["state"] == "active"]
    groups = defaultdict(list)
    for ad in active:
        if ad.get("family"):
            groups[(ad.get("product"), ad["family"])].append(ad)
    clusters = []
    for (product, family), members in groups.items():
        if len(members) < 2:
            continue
        mixed = _mix(members)
        clusters.append(
            dict(
                family=family,
                product=product,
                ads=[m["ad_alias"] for m in members],
                differing_fields=[k for k, counts in mixed.items() if len(counts) > 1],
            )
        )
    current_mix = _mix(active)
    old_mix = _mix(r for r in old.values() if r["state"] == "active")
    shifts = []
    if complete:
        for field in sorted(current_mix.keys() & old_mix.keys()):
            before, after = old_mix[field], current_mix[field]
            for value in sorted(before.keys() | after.keys()):
                if before.get(value, 0) != after.get(value, 0):
                    shifts.append(
                        dict(
                            field=field,
                            value=value,
                            before=before.get(value, 0),
                            after=after.get(value, 0),
                            before_labelled=sum(before.values()),
                            after_labelled=sum(after.values()),
                        )
                    )
    return dict(
        **dict(zip(STREAM, stream)),
        observed_on=latest,
        previous=previous,
        complete=capture["complete"],
        coverage_reason=capture["reason"],
        comparable=complete,
        history=[
            dict(
                day=d,
                observed=len(calendar[d]["ads"]),
                complete=calendar[d]["complete"],
            )
            for d in dates
        ],
        changes=dict(changes),
        not_observed=sorted(old.keys() - current.keys()) if complete else None,
        rows=rows,
        active_count=len(active),
        annotated_count=sum(bool(_tags(r)) for r in active),
        mix=current_mix,
        shifts=shifts,
        families=clusters,
    )


def _own(brand, tax, batch, market, objective, country):
    if batch is None:
        check(
            not market and not objective,
            "Specify an inventory to compare a local market",
        )
        return None
    check(
        market in brand["locations"] and objective and country,
        "Own comparisons require an explicit market, objective and matching country",
    )
    _, units, ready = validate_inventory(brand, tax, batch)
    check(ready, "Refresh and verify the active inventory before comparing it")
    rows = []
    for u in units:
        if (
            u["status"] != "active"
            or u["location_id"] != market
            or u["intent"]["objective"] != objective
        ):
            continue
        audit = audit_unit(u, brand["policy"]["minimum_confidence"])
        row = {"tags": audit["eligible_axes"].copy(), "format": u["format"]}
        if u["completeness"] == "full":
            opening = next(
                (
                    s
                    for s in audit["segments"]
                    if s["part"] == 1 and s["start_ms"] in (0, None)
                ),
                None,
            )
            if opening:
                row["tags"].update(opening["eligible_tags"])
        rows.append(row)
    check(rows, "No active local revisions for this objective. Choose another scope.")
    return dict(
        market=market,
        objective=objective,
        country=country,
        as_of=batch["as_of"][:10],
        ads=len(rows),
        annotated=sum(bool(_tags(r)) for r in rows),
        mix=_mix(rows),
    )


def compare_market(streams, own):
    # One vote per advertiser. Never count a library ID as a person or sum platforms.
    cohorts = defaultdict(list)
    for s in streams:
        filt = (
            "active-page-search" if s["source"] == "meta_ad_library" else s["scope_key"]
        )
        cohorts[(s["source"], s["country"], s["observed_on"], filt)].append(s)
    output = []
    for (source, country, day, filt), group in sorted(cohorts.items()):
        carriers = defaultdict(set)
        for s in group:
            for field, counts in s["mix"].items():
                for value in counts:
                    carriers[(field, value)].add(s["competitor"])
        patterns = []
        for (field, value), brands in sorted(carriers.items()):
            eligible = {s["competitor"] for s in group if field in s["mix"]}
            local = None
            if (
                own
                and own["as_of"] == day
                and country == own["country"]
                and field in own["mix"]
            ):
                local = own["mix"][field].get(value, 0)
            patterns.append(
                dict(
                    field=field,
                    value=value,
                    advertisers=sorted(brands),
                    observed_advertisers=len(eligible),
                    own_observed=local,
                    own_labelled=sum(own["mix"][field].values())
                    if local is not None
                    else None,
                )
            )
        output.append(
            dict(
                source=source,
                country=country,
                observed_on=day,
                scope=filt,
                advertisers=len({s["competitor"] for s in group}),
                complete=all(s["complete"] for s in group),
                patterns=patterns,
            )
        )
    return sorted(output, key=lambda c: c["observed_on"], reverse=True)


def watch(
    brand,
    tax,
    paths,
    *,
    notes=None,
    batch=None,
    market=None,
    objective=None,
    country=None,
):
    calendar = _read_inputs(brand, tax, paths, notes)
    streams = [
        _timeline(stream, calendar[stream])
        for stream in sorted(calendar)
        if not country or stream[1] == country
    ]
    check(streams, "No observations for this country")
    own = _own(brand, tax, batch, market, objective, country)
    comparisons = compare_market(streams, own)
    return dict(
        schema="creative-signal/intelligence-v1",
        workspace_id=brand["workspace_id"],
        taxonomy=tax["version"],
        synthetic=brand["workspace_id"] == "demo",
        streams=streams,
        comparisons=comparisons,
        own=own,
        network=False,
    )


def assignment(report):
    """A small evidence index, not a copy or performance feed."""
    facts = []
    for cohort in report["comparisons"]:
        for p in cohort["patterns"]:
            if p["value"] in {"none", "absent"} or p["field"] not in {
                "angle",
                "messaging_theme",
                "hook_tactic",
                "mechanism",
                "proof_type",
                "use_case",
                "visual_format",
                "format",
            }:
                continue
            facts.append(
                {
                    **p,
                    "advertisers": p["advertisers"][:6],
                    "observed_in": len(p["advertisers"]),
                    "scope": cohort["scope"],
                    "country": cohort["country"],
                    "source": cohort["source"],
                    "date": cohort["observed_on"],
                    "complete": cohort["complete"],
                }
            )
    ranked = sorted(facts, key=lambda x: (-x["observed_in"], x["field"], x["value"]))
    changes = [
        {
            k: s[k]
            for k in (
                *STREAM,
                "observed_on",
                "previous",
                "changes",
                "complete",
                "comparable",
            )
        }
        | {
            "not_observed_count": len(s["not_observed"])
            if s["not_observed"] is not None
            else None,
            "mix_changes": s["shifts"][:3],
        }
        for s in report["streams"][:12]
    ]
    payload = dict(
        changes=changes,
        streams_in_report=len(report["streams"]),
        task="Pick one pattern worth investigating. Propose a different proof using our own approved material and a falsifiable test. Cite source, date, scope and unknowns. No competitor performance is available.",
        workspace_id=report["workspace_id"],
        taxonomy=report["taxonomy"],
        synthetic=report["synthetic"],
        own_scope={k: v for k, v in (report["own"] or {}).items() if k != "mix"},
        patterns=ranked[:25],
        other_patterns=max(0, len(ranked) - 25),
    )
    return _json(payload)


def write_report(report, directory):
    check(
        not directory.exists() and not directory.is_symlink(),
        "Choose a new output folder",
    )
    template = Path(__file__).with_name("watch.html").read_text(encoding="utf8")
    for field in ("style", "script"):
        raw = template.split("<" + field + ">", 1)[1].split("</" + field + ">", 1)[0]
        template = template.replace(
            "@" + field + "@", base64.b64encode(sha256(raw.encode()).digest()).decode()
        )
    content = (
        json.dumps(report, ensure_ascii=True, separators=(",", ":"))
        .replace("<", r"\u003c")
        .replace(">", r"\u003e")
        .replace("&", r"\u0026")
    )
    _folder(
        directory,
        {
            "index.html": template.replace("@data@", content),
            "intel.json": _json(report),
            "assignment.txt": assignment(report),
        },
    )
    return {
        "network": False,
        "sources": len(report["streams"]),
        "next": "Open index.html. Check coverage and the original evidence before using assignment.txt.",
    }
