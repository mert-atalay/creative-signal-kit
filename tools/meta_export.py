"""Export one explicitly mapped Meta ad to a new, private daily delivery CSV."""

import argparse
import csv
import hashlib
import http.client
import io
import json
import os
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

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
GROUP_FIELDS = ("campaign_id", "adset_id", "comparison_group")
ALIAS = r"[a-z][a-z0-9_-]{0,70}"
FIELDS = "ad_id,account_id,account_currency,date_start,date_stop,spend,impressions,outbound_clicks"
UTC_NAMES = {"UTC", "Etc/UTC", "GMT", "Etc/GMT"}
MAX_BYTES = 512 * 1024


class Rejected(Exception):
    """Only constant, safe-to-display messages belong here."""


def require(ok, message):
    if not ok:
        raise Rejected(message)


def _unique(fields):
    obj = dict(fields)
    require(len(obj) == len(fields), "Repeated response field. Review the export.")
    return obj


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
        result = json.loads(raw, object_pairs_hook=_unique)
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


def add_options(parser):
    for name in GROUP_FIELDS:
        parser.add_argument("--" + name.replace("_", "-"), help="Local alias only")
    parser.add_argument(
        "--confirmed-zero-day",
        action="append",
        default=[],
        metavar="YYYY-MM-DD",
        help="Missing date independently verified as no delivery. Repeat per date.",
    )
    parser.add_argument(
        "--confirmed-zero-clicks",
        action="append",
        default=[],
        metavar="YYYY-MM-DD",
        help="Independently verified zero for an omitted click field. Repeat per date.",
    )
    parser.add_argument(
        "--zero-reference", help="Private evidence alias for the confirmed zeros."
    )
    parser.add_argument(
        "--zero-through",
        help="Exact reporting cutoff to which this verification applies.",
    )


def group_fields(args):
    group = {
        k: getattr(args, k) for k in GROUP_FIELDS if getattr(args, k, None) is not None
    }
    require(
        all(matches(ALIAS, val) for val in group.values()),
        "Use lowercase local grouping aliases.",
    )
    require(
        "adset_id" not in group or "campaign_id" in group,
        "An ad set requires a campaign alias.",
    )
    return group


def reconciliation(args, days):
    """An operator confirms exact missing fields, never a blanket missing-to-zero rule."""
    empty = getattr(args, "confirmed_zero_day", [])
    clicks = getattr(args, "confirmed_zero_clicks", [])
    ref = getattr(args, "zero_reference", None)
    cutoff = getattr(args, "zero_through", None)
    if not (empty or clicks or ref is not None or cutoff is not None):
        return None
    dates = empty + clicks
    require(
        matches(ALIAS, ref)
        and dates
        and cutoff == days[-1]
        and len(set(dates)) == len(dates)
        and set(dates) <= set(days),
        "Verify each missing date once, provide a local --zero-reference and bind --zero-through to the current cutoff.",
    )
    return dict(
        reference=ref,
        zero_delivery_days=sorted(empty),
        zero_outbound_clicks=sorted(clicks),
        since=days[0],
        through=days[-1],
    )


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
    group = group_fields(args)
    evidence = reconciliation(args, days)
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
        *group.values(),
        *([evidence["reference"]] if evidence else []),
    )
    require(
        all(matches(ALIAS, name) for name in aliases),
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
        isinstance(data, list)
        and 0 < len(data) <= len(days)
        and isinstance(data[0], dict),
        "Expected a nonempty, bounded report. No delivery imputed. Check the account and mapping.",
    )
    empty = set(evidence["zero_delivery_days"]) if evidence else set()
    missing_clicks = set(evidence["zero_outbound_clicks"]) if evidence else set()
    observed_days = set()
    omitted = set()
    for row in data:
        require(isinstance(row, dict), "Invalid daily row.")
        day = row.get("date_start")
        require(
            day in days and row.get("date_stop") == day and day not in observed_days,
            "Expected one daily row per delivery date. Verify the requested date range.",
        )
        observed_days.add(day)
        if "outbound_clicks" not in row:
            omitted.add(day)
    gaps = set(days) - observed_days
    require(
        gaps == empty,
        "Incomplete daily coverage or outdated confirmation. Missing dates: "
        + (", ".join(sorted(gaps)) or "none")
        + ". Verify delivery independently.",
    )
    require(
        omitted == missing_clicks,
        "Missing click fields or outdated confirmation. Affected dates: "
        + (", ".join(sorted(omitted)) or "none")
        + ". Verify outbound clicks independently.",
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
        actions = (
            row["outbound_clicks"]
            if day not in missing_clicks
            else [{"action_type": "outbound_click", "value": "0"}]
        )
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
        rows[day] = (spend, impressions, clicks)
    for day in empty:
        rows[day] = ("0", "0", "0")
    return [
        (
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
            *rows[day],
            "",
            "",
            *group.values(),
        )
        for day in days
    ]


def encode(args, rows, *, newline="\n"):
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator=newline)
    writer.writerow((*HEADERS, *group_fields(args), "timezone"))
    writer.writerows((*row, args.timezone) for row in rows)
    return stream.getvalue().encode("utf8")


def _publish(target, data, verify=None):
    with NamedTemporaryFile(
        "wb", dir=target.parent, prefix=".meta-", suffix=".partial", delete=False
    ) as staged:
        temp = Path(staged.name)
        try:
            staged.write(data)
            staged.flush()
            os.fsync(staged.fileno())
        except OSError:
            staged.close()
            temp.unlink(missing_ok=True)
            raise
    try:
        if verify:
            verify()
        os.link(temp, target)
    finally:
        temp.unlink(missing_ok=True)


def publish(args, target, rows, raw, verify=None):
    """Keep any attestation beside the export. The watcher sees the CSV last."""
    evidence = reconciliation(args, [r[4] for r in rows])
    if evidence is None:
        receipt = target.with_suffix(".zeros.json")
        require(
            not receipt.exists() and not receipt.is_symlink(),
            "A different confirmation receipt already exists.",
        )
        _publish(target, raw, verify)
        return
    evidence.update(
        schema="creative-signal/confirmed-zeros-v1",
        workspace_id=args.workspace,
        account_ref=args.account_ref,
        usage_id=args.usage,
        revision_id=args.revision,
        currency=rows[0][6],
        timezone=args.timezone,
        objective=args.objective,
        **group_fields(args),
        csv_sha256=hashlib.sha256(raw).hexdigest(),
        basis="operator_confirmation",
    )
    receipt = target.with_suffix(".zeros.json")
    _publish(receipt, (json.dumps(evidence, indent=2, sort_keys=True) + "\n").encode())
    try:
        _publish(target, raw, verify)
    except Exception:
        receipt.unlink(missing_ok=True)
        raise


def export(args):
    target = args.output
    require(
        target.suffix == ".csv"
        and target.parent.is_dir()
        and not target.exists()
        and not target.is_symlink()
        and not target.with_suffix(".zeros.json").exists()
        and not target.with_suffix(".zeros.json").is_symlink(),
        "Choose a new local .csv path.",
    )
    rows = delivery(args)
    publish(args, target, rows, encode(args, rows, newline="\r\n"))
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
    add_options(parser)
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
    if args.zero_reference:
        print("Operator-confirmed zeros recorded in the adjacent .zeros.json receipt.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
