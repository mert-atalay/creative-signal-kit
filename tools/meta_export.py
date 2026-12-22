"""Export one explicitly mapped Meta ad to a new, private daily delivery CSV."""

import argparse
import csv
import http.client
import json
import os
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
from tempfile import NamedTemporaryFile
from urllib.parse import urlencode

HEADERS = (
    "workspace_id",
    "platform",
    "account_ref",
    "usage_id",
    "day",
    "revision_id",
    "currency",
    "objective",
    "attribution",
    "data_through",
    "spend",
    "impressions",
    "outbound_clicks",
    "inquiries",
    "qualified_inquiries",
)
FIELDS = "ad_id,account_id,account_currency,date_start,date_stop,spend,impressions,outbound_clicks"
UTC_NAMES = {"UTC", "Etc/UTC", "GMT", "Etc/GMT"}
MAX_BYTES = 512 * 1024


class Rejected(Exception):
    """Only constant, safe-to-display messages belong here."""


def require(ok, message):
    if not ok:
        raise Rejected(message)


def get_json(path, params, token):
    # Direct HTTPS, no redirect handler, retries, proxy discovery or URL credentials.
    conn = http.client.HTTPSConnection("graph.facebook.com", timeout=20)
    try:
        conn.request(
            "GET",
            path + "?" + urlencode(params),
            headers={"Authorization": "Bearer " + token, "Accept": "application/json"},
        )
        response = conn.getresponse()
        require(
            response.status == 200, "Meta read failed. Check access, version and scope."
        )
        raw = response.read(MAX_BYTES + 1)
        require(len(raw) <= MAX_BYTES, "Response exceeds the export limit.")
        result = json.loads(raw)
    finally:
        conn.close()
    require(
        isinstance(result, dict) and "error" not in result, "Invalid Meta response."
    )
    paging = result.get("paging", {})
    # The last page can still carry cursor metadata.
    require(
        isinstance(paging, dict) and set(paging) <= {"cursors"},
        "Paged response refused. Choose a shorter range.",
    )
    return result


def matches(pattern, value):
    return isinstance(value, str) and re.fullmatch(pattern, value) is not None


def period(since, until, zone=timezone.utc):
    try:
        start, end = date.fromisoformat(since), date.fromisoformat(until)
    except ValueError:
        raise Rejected("Use valid YYYY-MM-DD dates.") from None
    require(
        start.isoformat() == since
        and end.isoformat() == until
        and 0 <= (end - start).days < 31
        and end < datetime.now(zone).date(),
        "Choose 1 to 31 completed account days in YYYY-MM-DD format.",
    )
    return [
        (start + timedelta(days=i)).isoformat() for i in range((end - start).days + 1)
    ]


def delivery(args):
    require(
        matches(
            r"[A-Za-z][A-Za-z_+-]{0,34}(?:/[A-Za-z0-9_+-]{1,35}){0,2}", args.timezone
        ),
        "Select a valid IANA timezone",
    )
    try:
        zone = timezone.utc if args.timezone in UTC_NAMES else ZoneInfo(args.timezone)
    except (KeyError, ValueError):
        raise Rejected(
            "Unknown reporting timezone. Check your IANA zone data."
        ) from None
    days = period(args.since, args.until, zone)
    token = os.environ.get("META_ACCESS_TOKEN", "")
    ad = os.environ.get("META_AD_ID", "")
    require(
        matches(r"[!-~]{1,8192}", token) and matches(r"[1-9][0-9]{0,29}", ad),
        "Set META_ACCESS_TOKEN and numeric META_AD_ID in the environment.",
    )
    require(
        matches(r"v[1-9][0-9]?\.[0-9]", args.api_version),
        "Expected a version like vXX.0.",
    )
    aliases = (
        args.workspace,
        args.account_ref,
        args.usage,
        args.revision,
        args.objective,
    )
    require(
        all(matches(r"[a-z][a-z0-9_-]{0,70}", name) for name in aliases),
        "Use lowercase local aliases beginning with a letter.",
    )
    require(
        args.confirm_mapping, "Verify the ad mapping before using --confirm-mapping."
    )
    params = dict(
        fields=FIELDS,
        level="ad",
        limit="31",
        time_increment="1",
        time_range=json.dumps({"since": args.since, "until": args.until}),
    )
    data = get_json(f"/{args.api_version}/{ad}/insights", params, token).get("data")
    require(
        isinstance(data, list) and len(data) == len(days) and isinstance(data[0], dict),
        "Incomplete daily coverage. Missing days cannot be assumed to be zero.",
    )
    account = data[0].get("account_id")
    require(matches(r"[1-9][0-9]{0,29}", account), "Missing account reference.")
    require(
        all(
            ad not in name and account not in name and token not in name
            for name in aliases
        ),
        "Use aliases without provider identifiers or credentials.",
    )
    metadata = get_json(
        f"/{args.api_version}/act_{account}",
        {"fields": "id,currency,timezone_name"},
        token,
    )
    currency = metadata.get("currency")
    require(
        metadata.get("id") == "act_" + account
        and matches("[A-Z]{3}", currency)
        and (
            metadata.get("timezone_name") == args.timezone
            or (
                args.timezone in UTC_NAMES
                and metadata.get("timezone_name") in UTC_NAMES
            )
        ),
        "Could not verify the account timezone and reporting currency.",
    )
    rows = {}
    for row in data:
        require(
            isinstance(row, dict)
            and row.get("ad_id") == ad
            and row.get("account_id") == account
            and row.get("account_currency") == currency,
            "Unexpected ad, account or currency.",
        )
        day = row.get("date_start")
        require(
            day in days and row.get("date_stop") == day and day not in rows,
            "Expected exactly one daily row per requested day.",
        )
        actions = row.get("outbound_clicks")
        require(
            isinstance(actions, list)
            and len(actions) == 1
            and isinstance(actions[0], dict)
            and actions[0].get("action_type") == "outbound_click",
            "Missing or ambiguous outbound clicks. Unknown counts cannot be exported as zero.",
        )
        clicks = actions[0].get("value")
        impressions = row.get("impressions")
        spend = row.get("spend")
        require(
            matches(r"[0-9]{1,10}", clicks)
            and matches(r"[0-9]{1,10}", impressions)
            and matches(r"[0-9]{1,12}(?:\.[0-9]{1,6})?", spend)
            and (int(impressions) or not int(clicks)),
            "Invalid daily delivery values.",
        )
        rows[day] = (
            args.workspace,
            "meta",
            args.account_ref,
            args.usage,
            day,
            args.revision,
            currency,
            args.objective,
            "delivery-only",
            args.until,
            spend,
            impressions,
            clicks,
            "",
            "",
        )
    return [rows[day] for day in days]


def export(args):
    target = args.output
    require(
        target.suffix == ".csv"
        and target.parent.is_dir()
        and not target.exists()
        and not target.is_symlink(),
        "Choose a new local .csv path.",
    )
    rows = delivery(args)
    # Publish only a complete file. A competing writer cannot be overwritten.
    with NamedTemporaryFile(
        "w", encoding="utf-8", newline="", dir=target.parent
    ) as staged:
        writer = csv.writer(staged)
        writer.writerow((*HEADERS, "timezone"))
        writer.writerows((*r, args.timezone) for r in rows)
        staged.flush()
        os.link(staged.name, target)
    return len(rows)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for flag in (
        "api-version",
        "since",
        "until",
        "workspace",
        "account-ref",
        "usage",
        "revision",
        "objective",
    ):
        parser.add_argument("--" + flag, required=True)
    parser.add_argument(
        "--timezone",
        default="UTC",
        help="Verified IANA account zone, e.g. America/Vancouver",
    )
    parser.add_argument(
        "--confirm-mapping",
        action="store_true",
        help="Confirm the account period, ad, account and unchanged creative mapping.",
    )
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        count = export(args)
    except Rejected as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except (OSError, http.client.HTTPException, ValueError, TypeError, RecursionError):
        # Provider exceptions can contain paths, tokens or response fragments.
        print(
            "Export failed. Check the connection, response format and output directory.",
            file=sys.stderr,
        )
        return 2
    print(f"Saved {count} daily delivery rows. Downstream outcomes are unknown.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
