"""Preview or fetch a single advertiser's active EU Meta Ad Library listing aliases."""

import argparse
import getpass
import hashlib
import http.client
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlencode

# Deliberately narrow. Meta's ads_archive country selector also includes
# markets where a typical commercial campaign has no guaranteed API coverage.
EU = frozenset(
    "AT BE BG HR CY CZ DK EE FI FR DE GR HU IE IT LV LT LU MT NL PL PT RO SK SI ES SE".split()
)
MAX_PAGES = 10
PAGE_SIZE = 100
MAX_BYTES = 1_048_576
SCHEMA = "creative-signal/archive-v1"


class Rejected(ValueError):
    """Use fixed messages. A response, exception or URL may contain identifiers."""


def require(condition, reason):
    if not condition:
        raise Rejected(reason)


def _numeric(value):
    return isinstance(value, str) and re.fullmatch(r"[1-9][0-9]{0,29}", value)


def _alias(kind, *values):
    raw = json.dumps(["meta_ad_library", kind, *values], separators=(",", ":"))
    return kind + "-" + hashlib.sha256(raw.encode()).hexdigest()[:24]


def archive_alias(library_id):
    require(_numeric(library_id), "Expected one numeric public Library ID.")
    return _alias("ad", library_id)


def _unique(entries):
    result = {}
    for key, value in entries:
        require(key not in result, "Ambiguous response from Meta.")
        result[key] = value
    return result


def _page(version, params, token):
    # Build every request ourselves. Never request a next link or snapshot URL.
    conn = http.client.HTTPSConnection("graph.facebook.com", timeout=20)
    try:
        conn.request(
            "GET",
            f"/{version}/ads_archive?" + urlencode(params),
            headers={"Authorization": "Bearer " + token, "Accept": "application/json"},
        )
        response = conn.getresponse()
        require(
            response.status == 200,
            "Meta read failed. Check access, scope, version and limits.",
        )
        raw = response.read(MAX_BYTES + 1)
        require(len(raw) <= MAX_BYTES, "Response exceeds the local limit.")
        body = json.loads(raw, object_pairs_hook=_unique)
    finally:
        conn.close()
    require(isinstance(body, dict) and "error" not in body, "Invalid Meta response.")
    rows, paging = body.get("data"), body.get("paging", {})
    require(
        isinstance(rows, list) and len(rows) <= PAGE_SIZE and isinstance(paging, dict),
        "Missing or invalid page of listings.",
    )
    return rows, paging


def _today():
    return datetime.now(timezone.utc).date().isoformat()


def _fetch(args):
    token = os.environ.get("META_ARCHIVE_TOKEN", "")
    page_id = os.environ.get("META_ARCHIVE_PAGE_ID", "")
    require(
        re.fullmatch(r"[!-~]{1,8192}", token) and _numeric(page_id),
        "Set META_ARCHIVE_TOKEN and META_ARCHIVE_PAGE_ID in the process environment.",
    )
    require(
        token not in args.competitor and page_id not in args.competitor,
        "Choose a neutral local alias.",
    )
    params = {
        "fields": "id,page_id",
        "search_page_ids": json.dumps([int(page_id)]),
        "ad_reached_countries": json.dumps([args.country]),
        "ad_type": "ALL",
        "ad_active_status": "ACTIVE",
        "limit": PAGE_SIZE,
    }
    started = _today()
    aliases, cursors = set(), set()
    repeated = False
    reason = "page_limit"
    for page in range(1, args.max_pages + 1):
        rows, paging = _page(args.api_version, params, token)
        for row in rows:
            require(
                isinstance(row, dict) and row.get("page_id") == page_id,
                "Unexpected advertiser or missing page binding.",
            )
            key = archive_alias(row.get("id"))
            require(row["id"] not in args.competitor, "Choose a neutral local alias.")
            if key in aliases:
                repeated = True
            aliases.add(key)
        if "next" not in paging:
            reason = "end" if aliases else "empty_sample"
            break
        # Observe only presence of next. Send a bounded, encoded cursor to the
        # original endpoint with the original fields and filters.
        info = paging.get("cursors")
        after = info.get("after") if isinstance(info, dict) else None
        if not (
            isinstance(paging["next"], str)
            and paging["next"]
            and isinstance(after, str)
            and re.fullmatch(r"[!-~]{1,4096}", after)
            and token not in after
            and after not in cursors
        ):
            reason = "cursor_error"
            break
        cursors.add(after)
        params["after"] = after
    if repeated or _today() != started:
        reason = "truncated"
    return {
        "schema": SCHEMA,
        "source": "meta_ad_library",
        "competitor": args.competitor,
        "country": args.country,
        "observed_on": started,
        "scope": "active",
        "scope_key": _alias("scope", page_id, args.country, "active", args.api_version),
        "complete": reason == "end",
        "reason": reason,
        "pages": page,
        "checked": len(aliases),
        "ads": [{"ad_alias": key, "state": "active"} for key in sorted(aliases)],
    }


def export(args):
    require(
        isinstance(args.competitor, str)
        and re.fullmatch(r"[a-z][a-z0-9_-]{0,70}", args.competitor)
        and not re.search(r"[0-9]{5}", args.competitor),
        "Supply --competitor with a short lowercase alias, excluding provider IDs.",
    )
    require(
        args.country in EU,
        "Choose one supported EU country. Other markets need a reviewed source.",
    )
    require(
        isinstance(args.api_version, str)
        and re.fullmatch(r"v[1-9][0-9]?\.0", args.api_version),
        "Supply --api-version with a supported version such as vXX.0.",
    )
    require(1 <= args.max_pages <= MAX_PAGES, "Use a page limit from 1 through 10.")
    target = args.output
    require(
        target
        and target.suffix == ".json"
        and not target.exists()
        and not target.is_symlink(),
        "Choose a fresh .json path with --output.",
    )
    if not args.fetch:
        return dict(
            network=False,
            saved=False,
            preview=True,
            country=args.country,
            api_version=args.api_version,
            scope="active",
            fields=["id", "page_id"],
            max_requests=args.max_pages,
            next="Check access and advertiser before using --fetch.",
        )
    require(
        target.parent.is_dir(), "Create the private output directory before fetching."
    )
    result = _fetch(args)
    # The link creates the destination atomically and never replaces a file.
    with NamedTemporaryFile("w", encoding="utf-8", dir=target.parent) as stage:
        json.dump(result, stage, indent=2)
        stage.write("\n")
        stage.flush()
        os.link(stage.name, target)
    return dict(
        network=True,
        saved=True,
        checked=result["checked"],
        complete=result["complete"],
        reason=result["reason"],
    )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--alias",
        action="store_true",
        help="Read a public Library ID locally from stdin.",
    )
    group.add_argument(
        "--fetch",
        action="store_true",
        help="Permit one bounded, read-only Meta request sequence.",
    )
    parser.add_argument("--competitor")
    parser.add_argument("--country")
    parser.add_argument("--api-version")
    parser.add_argument("--max-pages", type=int, default=5)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    try:
        if args.alias:
            require(
                not any((args.competitor, args.country, args.api_version, args.output)),
                "Use --alias on its own.",
            )
            value = (
                getpass.getpass("Public ad Library ID (hidden): ")
                if sys.stdin.isatty()
                else sys.stdin.readline(64)
            )
            print(archive_alias(value.strip()))
        else:
            print(json.dumps(export(args), indent=2))
    except Rejected as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except (
        OSError,
        EOFError,
        http.client.HTTPException,
        ValueError,
        TypeError,
        RecursionError,
    ):
        print(
            "Export failed. Check access, response format and the private output location.",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
