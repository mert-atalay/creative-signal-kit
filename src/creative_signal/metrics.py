"""Offline descriptive comparisons of daily delivery against a validated batch."""

import csv
import re
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

from .contracts import SLUG
from .vision_audit import audit_unit

DIMENSIONS = {
    "revision_id",
    "location_id",
    "placement",
    "format",
    "execution_id",
    "concept_id",
}
SCOPE = (
    "platform",
    "account_ref",
    "currency",
    "objective",
    "attribution",
    "data_through",
)
GROUP_FIELDS = ("campaign_id", "adset_id", "comparison_group")


def group_key(row):
    """Only local aliases. Absent legacy fields never match a named cohort."""
    return tuple(row.get(k, "") or "" for k in GROUP_FIELDS)


def group_fields(row):
    return {k: row[k] for k in GROUP_FIELDS if row.get(k)}


def group_label(row):
    return " · ".join(
        label + " " + row[k]
        for k, label in zip(GROUP_FIELDS, ("Campaign", "Ad set", "Group"), strict=True)
        if row.get(k)
    )


def validate_group(row):
    for value in group_key(row):
        if value and not re.fullmatch(SLUG["pattern"], value):
            raise ValueError(
                "Use lowercase local campaign, ad set and comparison aliases"
            )
    if row.get("adset_id") and not row.get("campaign_id"):
        raise ValueError("An ad set needs a campaign alias")


COLUMNS = {
    *SCOPE,
    "workspace_id",
    "usage_id",
    "revision_id",
    "day",
    "spend",
    "impressions",
    "outbound_clicks",
    "inquiries",
    "qualified_inquiries",
}


def _day(value):
    try:
        parsed = date.fromisoformat(value)
        if value == parsed.isoformat():
            return parsed
    except ValueError:
        pass
    raise ValueError("Expected a valid YYYY-MM-DD date")


def _parse(row, workspace):
    if set(row).difference(GROUP_FIELDS) != COLUMNS or None in row.values():
        raise ValueError("Incorrect delivery row width")
    validate_group(row)
    if row["workspace_id"] != workspace:
        raise ValueError("Delivery outside the batch workspace")
    for key in (
        "platform",
        "account_ref",
        "usage_id",
        "objective",
        "attribution",
        "revision_id",
    ):
        if key == "revision_id" and not row[key]:
            continue
        if not re.fullmatch(SLUG["pattern"], row[key]):
            raise ValueError("Use lowercase identifiers in delivery")
    if not re.fullmatch("[A-Z]{3}", row["currency"]):
        raise ValueError("Expected a three-letter currency code")
    row["day"] = _day(row["day"])
    if row["day"] > _day(row["data_through"]):
        raise ValueError("Delivery exceeds the reporting cutoff")
    if not re.fullmatch(r"[0-9]{1,12}(?:\.[0-9]{1,6})?", row["spend"]):
        raise ValueError("Expected nonnegative decimal spend")
    row["spend"] = Decimal(row["spend"])
    for key in ("impressions", "outbound_clicks", "inquiries", "qualified_inquiries"):
        if not row[key] and key in ("inquiries", "qualified_inquiries"):
            row[key] = None
        elif re.fullmatch("[0-9]{1,10}", row[key]):
            row[key] = int(row[key])
        else:
            raise ValueError("Expected a nonnegative whole count")
    q = row["qualified_inquiries"]
    if q is not None and (row["inquiries"] is None or q > row["inquiries"]):
        raise ValueError("Qualified inquiries must be a subset of reported inquiries")
    if row["outbound_clicks"] and not row["impressions"]:
        raise ValueError("Clicks require exposure")


def _read(path, workspace):
    if not path.is_file() or path.stat().st_size > 32 * 1024 * 1024:
        raise ValueError("Expected a local delivery file up to 32 MiB")
    unique, assignments = {}, {}
    duplicates = 0
    with path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        header = reader.fieldnames or []
        if set(header).difference(GROUP_FIELDS, {"timezone"}) != COLUMNS or len(
            header
        ) != len(set(header)):
            raise ValueError("Expected exactly the delivery.csv columns")
        zone = None
        for n, row in enumerate(reader, 1):
            if n > 100_000:
                raise ValueError("Delivery exceeds 100000 rows")
            z = row.pop("timezone", "UTC")
            if (
                not isinstance(z, str)
                or not re.fullmatch(
                    r"[A-Za-z][A-Za-z_+-]{0,34}(?:/[A-Za-z0-9_+-]{1,35}){0,2}", z
                )
                or (zone and z != zone)
            ):
                raise ValueError("Supply one valid IANA timezone per report")
            if zone is None and z != "UTC":
                try:
                    ZoneInfo(z)
                except (KeyError, ValueError):
                    raise ValueError(
                        "Invalid or unavailable reporting timezone"
                    ) from None
            zone = z
            _parse(row, workspace)
            # Changing currency, revision or attribution cannot create new delivery.
            key = (row["platform"], row["account_ref"], row["usage_id"], row["day"])
            if assignments.setdefault(key[:3], group_key(row)) != group_key(row):
                raise ValueError(
                    "One delivery alias changed comparison groups. Reconcile its history."
                )
            if key in unique:
                if row != unique[key]:
                    raise ValueError("Conflicting records for the same usage and day")
                duplicates += 1
            else:
                unique[key] = row
    if not unique:
        raise ValueError("No delivery rows")
    return unique.values(), duplicates, zone


def _rate(numerator, denominator, scale=1):
    if numerator is None or not denominator:
        return None
    return Decimal(numerator) * scale / denominator


def _totals(rows):
    def total(key):
        if any(row[key] is None for row in rows):
            return None
        return sum(row[key] for row in rows)

    def rate(*inputs):
        value = _rate(*inputs)
        return None if value is None else float(round(value, 6))

    spend = total("spend")
    impressions = total("impressions")
    clicks = total("outbound_clicks")
    inquiries = total("inquiries")
    qualified = total("qualified_inquiries")
    return dict(
        rows=len(rows),
        days=len({row["day"] for row in rows}),
        spend=format(spend, "f"),
        impressions=impressions,
        outbound_clicks=clicks,
        inquiries=inquiries,
        qualified_inquiries=qualified,
        outbound_ctr_pct=rate(clicks, impressions, 100),
        cpm=rate(spend, impressions, 1000),
        cost_per_outbound_click=rate(spend, clicks),
        inquiries_per_100_clicks=rate(inquiries, clicks, 100),
        cost_per_inquiry=rate(spend, inquiries),
        qualification_pct=rate(qualified, inquiries, 100),
        cost_per_qualified_inquiry=rate(spend, qualified),
    )


def _weeks(rows, mapped):
    by_week = defaultdict(list)
    for row in rows:
        day = row["day"]
        by_week[day - timedelta(days=day.weekday())].append(row)
    previous = None
    weeks = []
    for monday, records in sorted(by_week.items()):
        totals = _totals(records)
        # Dedup guarantees one record per usage per day inside this scope.
        panel = {(r["usage_id"], r["revision_id"]) for r in records}
        balanced = len(records) == 7 * len(panel)
        ctr = _rate(totals["outbound_clicks"], totals["impressions"], 100)
        delta = None
        if mapped and balanced and ctr is not None:
            if previous and (monday - previous[0]).days == 7 and panel == previous[1]:
                delta = float(round(ctr - previous[2], 6))
            previous = monday, panel, ctr
        weeks.append(
            dict(
                monday=monday.isoformat(),
                balanced=balanced,
                outbound_ctr_change_pp=delta,
                totals=totals,
            )
        )
    return weeks


def _group(unit, split, minimum=0):
    if unit is None:
        return "unmatched", None
    if unit.get("status") == "draft":
        return "draft_revision", None
    if unit["completeness"] != "full":
        return "incomplete_revision", None
    if split in DIMENSIONS:
        return "mapped", unit[split]
    tag = (unit["vision"] or {}).get("axes", {}).get(split)
    if (
        tag
        and tag["value"] != "inapplicable"
        and split not in audit_unit(unit, minimum)["eligible_axes"]
    ):
        return "mapped", "unclear"
    return ("mapped", tag["value"]) if tag else ("missing_annotation", None)


def analyze(batch: dict, path: Path, split: str, *, minimum=0, known_axes=()) -> dict:
    """Join once per revision, retaining unmapped rows in a separate bucket."""
    units = {u["revision_id"]: u for u in batch["units"]}
    if len(units) != len(batch["units"]):
        raise ValueError("Duplicate revision in batch")
    if (
        split not in DIMENSIONS
        and split not in known_axes
        and not any(
            split in (u["vision"] or {}).get("axes", {}) for u in units.values()
        )
    ):
        raise ValueError("Choose a creative dimension or vision axis in the batch")
    try:
        records, duplicates, zone = _read(path, batch["workspace_id"])
    except (OSError, csv.Error, UnicodeError):
        raise ValueError("Unable to read delivery as UTF-8 CSV") from None

    scopes = defaultdict(list)
    for row in records:
        scopes[tuple(row[key] for key in SCOPE) + group_key(row)].append(row)
    labels = {k: _group(u, split, minimum) for k, u in units.items()}
    results = []
    for key, rows in sorted(scopes.items()):
        groups = defaultdict(list)
        for row in rows:
            groups[labels.get(row["revision_id"], ("unmatched", None))].append(row)
        results.append(
            dict(
                **dict(zip(SCOPE, key[: len(SCOPE)], strict=True)),
                **group_fields(rows[0]),
                first_day=min(r["day"] for r in rows).isoformat(),
                last_day=max(r["day"] for r in rows).isoformat(),
                totals=_totals(rows),
                groups=[
                    dict(
                        status=status,
                        value=value,
                        totals=_totals(items),
                        weeks=_weeks(items, status == "mapped"),
                    )
                    for (status, value), items in sorted(groups.items())
                ],
            )
        )
    return dict(
        split=split,
        timezone=zone,
        coverage="supplied_rows_only",
        interpretation="Descriptive. Coverage and attribution are unverified.",
        duplicate_rows=duplicates,
        scopes=results,
    )
