"""Package scoped, aggregate daily measurements in one offline HTML file."""

import base64
import csv
import hashlib
import io
import json
import re
from collections import defaultdict
from datetime import timedelta
from pathlib import Path

from PIL import Image, ImageOps
from .metrics import _read, _totals, SCOPE, group_key, group_fields, group_label
from .review import validate_inventory, check, picture_problem, refuse
from .shapes import eight_bits
from .vision_audit import audit_unit


# A label is a judgement, so the page says whose it is.
LABELLED_BY = {
    "model": "Labelled by AI · {}",
    "human": "Labelled by a person · {}",
    "synthetic": "Made-up labels for this example",
}


def _covers(paths, eligible, units, page=""):
    check(len(paths) <= 150, "Give up to 150 pictures.")
    result, refused = {}, []
    size = 0
    for place, path in enumerate(paths, 1):
        b = path if isinstance(path, bytes) else None  # Somebody read it already.
        path = None if b else Path(path)
        check(
            len(b) <= 25_000_000
            if b
            else path.is_file() and path.stat().st_size <= 25_000_000,
            f"Picture {place} is over 25 MB or isn't a file.",
        )
        b = b or path.read_bytes()
        h = hashlib.sha256(b).hexdigest()
        if h not in eligible:
            why = picture_problem(h, units, page)
            refused.append(f"Picture {place}: {why}")
        if h in result or refused:
            continue
        with Image.open(io.BytesIO(b), formats=["PNG", "JPEG", "WEBP"]) as img:
            check(
                img.width * img.height <= 40_000_000
                and not getattr(img, "is_animated", False),
                f"Picture {place} is animated or has over 40 million pixels.",
            )
            p = eight_bits(ImageOps.exif_transpose(img)).convert("RGB")
            p.thumbnail((880, 880))
            p.info.clear()
            dest = io.BytesIO()
            p.save(dest, format="JPEG", quality=90)
            size += dest.tell()
            check(
                size <= 24 * 1024 * 1024,
                "These pictures are too big for one page. Give fewer or smaller ones.",
            )
            result[h] = base64.b64encode(dest.getvalue()).decode("ascii")
    refuse(refused)
    return result


def snapshot(brand, tax, batch, path, previews, *, known=None):
    """`known` holds more ads than the board shows, to say whose picture was given."""
    _, units, _ = validate_inventory(brand, tax, batch)
    try:
        rows, duplicates, zone = _read(Path(path), batch["workspace_id"])
    except (csv.Error, UnicodeError) as exc:
        raise ValueError("Invalid delivery CSV") from exc
    index = {u["revision_id"]: u for u in units}
    eligible = set()
    names = {}
    art = {}
    groups = defaultdict(lambda: defaultdict(list))
    partitions = defaultdict(set)
    for row in rows:
        scope = tuple(row[s] for s in SCOPE)
        u = index.get(row["revision_id"])
        usable = u and u["completeness"] == "full" and u["status"] != "draft"
        key = row["revision_id"] if usable else ""
        group = group_key(row)
        partitions[scope].add(group)
        groups[scope, group][key].append(row)
        if not key or key in names:
            continue
        labels = {}
        if u["vision"]:
            audit = audit_unit(u, brand["policy"]["minimum_confidence"])
            for name, item in u["vision"]["axes"].items():
                default = (
                    "inapplicable" if item["value"] == "inapplicable" else "unclear"
                )
                labels[name] = audit["eligible_axes"].get(name, default)
        notes = {}
        if u["vision"]:
            anchors = {e["id"]: e for e in u["vision"]["evidence"]}
            for field, t in u["vision"]["axes"].items():
                refs = []
                for ref in t["evidence_ids"]:
                    e = anchors[ref]
                    loc = (
                        e["source"]
                        + (" · part " + str(e["part"]) if e["part"] else "")
                        + (
                            " · " + str(e["start_ms"]) + " ms"
                            if e["start_ms"] is not None
                            else ""
                        )
                    )
                    refs.append(loc + " — " + e["note"])
                notes[field] = refs
        seen = u["vision"]
        names[key] = dict(
            notes=notes,
            labelled_by=seen and LABELLED_BY[seen["source"]].format(seen["model_ref"]),
            headline=u["copy"]["headline"],
            copy=u["copy"]["primary"],
            cta=u["copy"]["cta"],
            format=u["format"],
            location=u["location_id"],
            status=u["status"],
            tags=labels,
            parts=len(u["parts"]),
            concept=u["concept_id"],
            execution=u["execution_id"],
            placement=u["placement"],
        )
        if u["checks"]["rights"] == "documented":
            art[key] = [
                p["sha256"] if p["media"] == "image" else None for p in u["parts"]
            ]
            eligible.update(x for x in art[key] if x)
    covers = _covers(
        previews,
        eligible,
        known or units,
        "The board shows complete ads that ran and have results.",
    )
    for key, detail in names.items():
        detail["covers"] = [covers.get(h) for h in art.get(key, [])]
    scopes = []
    # Each assigned use contributes once to its comparison group. The extra
    # selectable roll-up is presentation-only and is never fed back to learning.
    for k, keys in partitions.items():
        if len(keys) > 1:
            for group in sorted(keys):
                for rev, records in groups[k, group].items():
                    groups[k, None][rev].extend(records)
    for (k, group), by_rev in groups.items():
        days = [r["day"] for rr in by_rev.values() for r in rr]
        check(
            max(days) - min(days) < timedelta(days=1096)
            and len(by_rev) * (1 + (max(days) - min(days)).days) <= 400000,
            "Export a smaller date range or fewer creatives per scope",
        )
        by_day = {}
        for rev, rr in by_rev.items():
            series = defaultdict(list)
            for row in rr:
                series[row["day"].isoformat()].append(row)
            # Re-index delivery uses privately. Equal panels are necessary for change labels.
            tokens = {
                val: n for n, val in enumerate(sorted(set(r["usage_id"] for r in rr)))
            }
            values = []
            for day, sample in sorted(series.items()):
                a = _totals(sample)
                values.append(
                    [
                        day,
                        a["spend"],
                        a["impressions"],
                        a["outbound_clicks"],
                        a["inquiries"],
                        a["qualified_inquiries"],
                        sorted(tokens[r["usage_id"]] for r in sample),
                    ]
                )
            by_day[rev] = values
        info = dict(zip(SCOPE, k, strict=True), series=by_day)
        # Imported ads that are here with some of their days, and not with others.
        ad = lambda usage: re.sub(r"(-other|-v[0-9]+)$", "", usage)
        here = {ad(r["usage_id"]) for rev, rr in by_rev.items() if rev for r in rr}
        left = sorted({r["usage_id"] for r in by_rev.get("", [])})
        info["partly"] = [n for n, usage in enumerate(left) if ad(usage) in here]
        if group is None:
            info.update(
                overall=True,
                group_label="All groups · totals only",
                members=[
                    i for i, v in enumerate(scopes) if tuple(v[s] for s in SCOPE) == k
                ],
            )
        elif any(group):
            first_row = next(iter(by_rev.values()))[0]
            info.update(group_fields(first_row), group_label=group_label(first_row))
        elif len(partitions[k]) > 1 or any(
            len({r["usage_id"] for r in rr}) > 1 for rev, rr in by_rev.items() if rev
        ):
            info.update(unassigned=True, group_label="Unassigned delivery")
        scopes.append(info)
    return dict(
        brand=brand["brand_name"],
        synthetic=batch["workspace_id"] == "demo"
        or any((u["vision"] or {}).get("source") == "synthetic" for u in units),
        through=batch["as_of"],
        tz=zone,
        duplicates=duplicates,
        names=names,
        scopes=scopes,
    )


def _attach_advice(design, advice):
    """Embed only the dated, plain-language hints for editable sources."""
    if not advice:
        return
    from .contracts import DATE, arr, enum, obj
    from .review import validate

    schema = obj(
        status=enum("ready review"),
        summary=arr({"type": "string", "minLength": 1, "maxLength": 480}, 1, 5),
        as_of=DATE,
    )
    selected = {}
    for key in design["draft_ids"]:
        if key not in advice:
            continue
        hint = {k: advice[key][k] for k in schema["required"]}
        validate(hint, schema)
        selected[key] = hint
    if selected:
        design["advice"] = selected


def _named(value, brand, loaded):
    """Use the words a person knows from My ads, and open where there is most to see."""
    for key, axes in loaded["agreed"].items():
        if key in value["names"]:
            value["names"][key]["tags"].update(axes)
    for key, title in loaded["titles"].items():
        if title and key in value["names"]:
            value["names"][key]["title"] = title
    # A video has no picture of its own. My ads shows the same still of it.
    for key, still in loaded.get("stills", {}).items():
        shown = value["names"].get(key, {}).get("covers")
        if shown and not shown[0]:
            shown[0] = still
    value["labels"] = {"need": brand["needs"]}
    value["axes"] = loaded["axes"]
    campaigns, adsets = loaded["campaigns"], loaded["adsets"]
    most = []
    for n, scope in enumerate(value["scopes"]):
        campaign, adset = scope.get("campaign_id"), scope.get("adset_id")
        if campaign in campaigns:
            named = [f"Campaign {campaigns[campaign]}"]
            if (campaign, adset) in adsets:
                named.append(f"Ad set {adsets[campaign, adset]}")
            scope["group_label"] = " · ".join(named)
        ads = {k: rows for k, rows in scope["series"].items() if k}
        spent = sum(float(row[1] or 0) for rows in ads.values() for row in rows)
        most.append((not scope.get("overall"), len(ads), spent, -n))
    value["first"] = -max(most)[3] if most else 0


def board(
    brand,
    tax,
    batch,
    path,
    previews=(),
    *,
    preferences=None,
    advice=None,
    result=None,
    quick=None,
    early=False,
    editor=False,
    loaded=None,
):
    """`result` is the name and the counting rule of what the inquiries column holds.

    `editor` adds the draft editor, which is in development. Only it shows `advice`.
    `loaded` is for ads from My ads: real names, the pages of its menu and the labels a
    person confirmed.
    """
    value = snapshot(brand, tax, batch, path, previews)
    if result:
        value["result"] = result
        if preferences and preferences["sort"] == "ctr":
            # They chose what to count, so that comes first. Not after a week only.
            preferences = {**preferences, "sort": "spend" if quick or early else "cpl"}
    if quick is not None:  # How many days there are, or 0 if that's over a week.
        value["quick"] = quick
    from .design import editor_config, editor_template, shown_labels

    tags = {key: row["tags"] for key, row in value["names"].items()}
    value["labels"] = shown_labels(brand, tags)
    if loaded:
        _named(value, brand, loaded)
    if editor:
        places = {u["location"] for u in value["names"].values()}
        value["design"] = editor_config(brand, places, batch, tags)
        _attach_advice(value["design"], advice)
    if preferences:
        value["preferences"] = preferences
    content = (
        json.dumps(value, allow_nan=False, separators=(",", ":"))
        .replace("<", r"\u003c")
        .replace(">", r"\u003e")
        .replace("&", r"\u0026")
    )
    template = Path(__file__).with_name("board.html").read_text(encoding="utf-8")
    here = Path(__file__)
    template = template.replace(
        "@logic@",
        here.with_name("chance.js").read_text(encoding="utf-8")
        + here.with_name("board.js").read_text(encoding="utf-8"),
    )
    template = template.replace(
        "@charts@", Path(__file__).with_name("trends.js").read_text(encoding="utf-8")
    )
    template = editor_template(template, editor)
    for field in ("style", "script"):
        raw = template.split("<" + field + ">", 1)[1].split("</" + field + ">", 1)[0]
        digest = base64.b64encode(hashlib.sha256(raw.encode()).digest()).decode()
        template = template.replace("@" + field + "@", digest)
    return template.replace("@data@", content)
