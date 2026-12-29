"""Observed delivery from the current My ads import. Never assigns a creative tag.

python -m src.creative_signal.run_calendar --workspace private/trail [--ad ad-001-v2]

Month boundaries use the date already reported by the account. A reported zero,
a row without a measurement and a missing date are three separate cases.
"""

import argparse
from calendar import monthrange
from collections import defaultdict
from datetime import date
from decimal import Decimal
import json
from pathlib import Path
import re
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .ad_days import named
from .review import check


def _date(key):
    check(
        isinstance(key, str) and date.fromisoformat(key).isoformat() == key,
        "Check the imported date.",
    )
    return key


def _validate(key, day, currency, zone):
    check(
        _date(key) <= _date(day["read_on"]),
        "A delivery date is later than the import date.",
    )
    check(
        day.get("currency", currency) == currency and day.get("timezone", zone) == zone,
        "Keep one currency and reporting timezone per workspace.",
    )
    impressions = day["impressions"]
    check(
        impressions is None
        or (type(impressions) is int and 0 <= impressions <= 9_999_999_999),
        "Invalid impression count.",
    )
    spend = day["spend"]
    check(
        spend is None
        or (
            isinstance(spend, str)
            and re.fullmatch(r"[0-9]{1,12}(\.[0-9]{1,6})?", spend)
        ),
        "Invalid daily spend.",
    )


def _month(key, rows):
    days = sorted({d for d, _, _ in rows})
    positive = [(d, n) for d, n, row in rows if row["impressions"]]
    missing = sum(row["impressions"] is None for _, _, row in rows)
    seen = sum(row["impressions"] or 0 for _, _, row in rows)
    blank = sum(row["spend"] is None for _, _, row in rows)
    spent = sum(Decimal(row["spend"] or "0") for _, _, row in rows)
    calendar_days = monthrange(int(key[:4]), int(key[5:]))[1]
    return dict(
        month=key,
        first=days[0],
        last=days[-1],
        reported_days=len(days),
        days_in_month=calendar_days,
        partial_range=len(days) != calendar_days,
        ad_days=len(rows),
        delivery_days=len({d for d, _ in positive}),
        delivered_ads=len({name for _, name in positive}),
        missing_impressions=missing,
        known_impressions=seen if missing < len(rows) else None,
        impressions=None if missing else seen,
        missing_spend=blank,
        spend=None if blank else format(spent, ".6f"),
        prior_year_impressions=None,
    )


def reporting_zone(zone):
    """Use the same set of account zones when importing and reporting daily rows."""
    check(isinstance(zone, str) and zone, "One account timezone is required.")
    if zone != "UTC":
        try:
            ZoneInfo(zone)
        except (ValueError, ZoneInfoNotFoundError, OSError) as exc:
            raise ValueError("Check the account timezone.") from exc
    return zone


def day_owners(item):
    """Map only unambiguous reported dates to their zero-based version index."""
    owners = {}
    ambiguous = set()
    revisions = set()
    for index, version in enumerate(item["versions"]):
        n = version["n"]
        check(
            type(n) is int and n > 0 and n not in revisions,
            "Invalid or duplicate version.",
        )
        revisions.add(n)
        for key in version["on"]:
            check(
                key in item["daily"] and key not in owners,
                "A delivery day has conflicting versions.",
            )
            owners[key] = index
        # A candidate interval may span days missing from the export. Those
        # dates have no delivery evidence and must not create a result row.
        maybe = version.get("maybe", ())
        check(len(maybe) == len(set(maybe)), "Duplicate possible delivery day.")
        ambiguous.update(d for d in maybe if d in item["daily"])
    check(
        ambiguous.isdisjoint(owners),
        "A delivery day has conflicting version assignments.",
    )
    return owners


def report(ads, settings, *, ad=None):
    """Use unfiltered ad_import.load() rows. One entry per reported ad and date."""
    current = {a["ad"] for a in ads}
    check(
        len(current) == len(ads)
        and all(re.fullmatch(r"ad-[0-9]{3,}", k) for k in current),
        "Missing or duplicate local ad name.",
    )
    version = None
    if ad is not None:
        item, version = named(ads, ad)
        check(item is not None, "Select a loaded ad or version.")
        ads = [item]
        if version:
            check(
                version["ready"]
                and not version.get("mixed")
                and version.get("permission") != "restricted",
                "No eligible single creative for this version.",
            )
    currency = settings.get("currency")
    zone = settings.get("timezone")
    if any(a["daily"] for a in ads):
        check(
            isinstance(currency, str) and re.fullmatch("[A-Z]{3}", currency),
            "One reporting currency is required.",
        )
        reporting_zone(zone)
    grouped = defaultdict(list)
    excluded = 0
    uncertain = 0
    through = None
    for item in ads:
        owners = day_owners(item)
        for key, row in item["daily"].items():
            _validate(key, row, currency, zone)
            owner = owners.get(key)
            if owner is None:
                uncertain += 1
            if version is not None and (
                owner is None or item["versions"][owner] is not version
            ):
                excluded += 1
                continue
            through = max(through or "", key)
            grouped[key[:7]].append((key, item["ad"], row))
    months = {k: _month(k, grouped[k]) for k in sorted(grouped)}
    if version is not None:
        for k, row in months.items():
            previous = months.get(f"{int(k[:4]) - 1:04d}-{k[5:]}")
            if previous and all(
                not x["partial_range"] and x["impressions"] is not None
                for x in (row, previous)
            ):
                row["prior_year_impressions"] = previous["impressions"]
    return dict(
        network=False,
        saved=False,
        source="My ads daily results",
        scope=ad or "all loaded ads",
        timezone=zone,
        currency=currency,
        data_through=through,
        excluded_ad_days=excluded,
        unassigned_ad_days=uncertain,
        months=list(months.values()),
        prior_year_rule="Only the same revision with impressions on file for every calendar day in both months. Raw volume includes any extra leap day.",
        interpretation="Positive impressions confirm delivery. Unreported days and months remain unknown. A change in delivery may reflect budget or scheduling. It does not establish recurring demand or change a creative label.",
    )


def read(workspace, *, ad=None):
    from .ad_import import load

    _, _, ads, _, settings = load(Path(workspace))
    return report(ads, settings, ad=ad)


def main():
    parser = argparse.ArgumentParser(
        description="Read delivery months from saved My ads results, offline."
    )
    parser.add_argument("--workspace", required=True, type=Path)
    parser.add_argument(
        "--ad", help="An ad across versions, or one explicit version such as ad-001-v2."
    )
    args = parser.parse_args()
    try:
        result = read(args.workspace, ad=args.ad)
    except (ValueError, TypeError, KeyError, OSError, IndexError) as exc:
        parser.error(
            str(exc)
            if isinstance(exc, ValueError)
            else "Check the local import and workspace."
        )
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
