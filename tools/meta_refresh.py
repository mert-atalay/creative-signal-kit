"""One optional, read-only Meta pull into a configured learning inbox."""

import argparse
import csv
import hashlib
import http.client
import io
import json
import os
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path
from tempfile import NamedTemporaryFile
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.creative_signal import learning
from src.creative_signal.contracts import SLUG, read
from src.creative_signal.metrics import _day
from src.creative_signal.review import validate_inventory
from src.creative_signal.workspace import load_workspace
from tools import meta_export as meta


def _digest(values):
    return hashlib.sha256(
        json.dumps(values, sort_keys=True, allow_nan=False).encode()
    ).hexdigest()[:24]


def _binding(args):
    brand, tax, *_ = load_workspace(args.workspace)
    files = learning.paths(args.workspace)
    meta.require(
        files.inbox.is_dir()
        and files.inventory
        and files.inventory.is_file()
        and files.inventory.stat().st_size <= 32 * 1024 * 1024,
        "Initialize an inbox and supply a reviewed inventory first.",
    )
    batch = read(files.inventory)
    _, units, _ = validate_inventory(brand, tax, batch)
    unit = next((u for u in units if u["revision_id"] == args.revision), None)
    meta.require(
        brand["workspace_id"] != "demo"
        and unit
        and unit["status"] != "draft"
        and unit["completeness"] == "full"
        and all(p["sha256"] for p in unit["parts"])
        and unit["intent"]["objective"] == args.objective
        and not any(
            unit["copy"][k].startswith("[Replace") for k in ("headline", "primary")
        ),
        "Verify the workspace, revision, media, objective and non-draft status.",
    )
    identity = [brand["workspace_id"], args.account_ref, args.usage]
    meta.require(
        all(meta.matches(SLUG["pattern"], name) for name in identity)
        and meta.matches("[A-Z]{3}", args.currency)
        and meta.matches(r"v[1-9][0-9]?\.[0-9]", args.api_version),
        "Check aliases, reporting currency and API version.",
    )
    binding = [
        identity,
        args.revision,
        args.objective,
        args.since,
        args.valid_until,
        args.currency,
        args.timezone,
        unit["location_id"],
        unit["placement"],
        unit["copy"],
        [p["sha256"] for p in unit["parts"]],
    ]
    return files, identity[0], _digest(identity), binding


def _today(zone):
    return datetime.now(zone).date()


def _plan(args):
    files, workspace, slot, binding = _binding(args)
    zone = ZoneInfo(args.timezone)
    start, end = _day(args.since), _day(args.valid_until)
    until = _today(zone) - timedelta(days=1)
    meta.require(
        start <= until <= end, "No completed account day in scope or mapping expired."
    )
    meta.require(
        1 <= args.overlap_days <= 30, "Choose a correction overlap of 1 to 30 days."
    )
    prefix = f"meta-{slot}-"
    # Keep only local aliases and a fingerprint. No provider identifiers in the inbox.
    ad = os.environ.get("META_AD_ID", "")
    if args.fetch:
        meta.require(
            meta.matches(r"[1-9][0-9]{0,29}", ad),
            "Set META_AD_ID in the process environment.",
        )
    signature = _digest([binding, ad])
    previous = []
    for p in files.inbox.glob(prefix + "*.csv"):
        name = re.fullmatch(
            prefix + r"([0-9a-f]{24})-(\d{4}-\d{2}-\d{2})-([0-9a-f]{24})\.csv", p.name
        )
        meta.require(
            name and p.is_file() and not p.is_symlink(),
            "Check the prior Meta exports in this inbox.",
        )
        meta.require(
            not ad or name[1] == signature,
            "The binding changed. Confirm a new use before fetching.",
        )
        previous.append((_day(name[2]), p, name[3]))
    since = start
    if previous:
        last, prior, expected = max(previous)
        meta.require(
            start <= last <= until
            and prior.stat().st_size <= 1024 * 1024
            and hashlib.sha256(prior.read_bytes()).hexdigest()[:24] == expected,
            "Check the previous cutoff and file integrity before continuing.",
        )
        if last == until:
            return (
                dict(status="unchanged", network=False, requests=0, through=str(last)),
                None,
                None,
            )
        since = max(start, last + timedelta(days=1 - args.overlap_days))
    meta.require(
        0 <= (until - since).days < 31,
        "More than 31 days due. Reconcile the missing interval before scheduling.",
    )
    plan = dict(
        status="preview",
        network=False,
        since=str(since),
        through=str(until),
        days=(until - since).days + 1,
        requests=2,
        currency=args.currency,
        timezone=args.timezone,
        attribution="delivery-only",
        outcomes="unknown",
    )
    query = argparse.Namespace(
        **{
            **vars(args),
            "workspace": workspace,
            "since": str(since),
            "until": str(until),
        }
    )
    return plan, query, (files, prefix + signature + "-" + str(until) + "-")


def refresh(args):
    meta.require(
        args.fetch == args.confirm_mapping,
        "Both --fetch and --confirm-mapping are required to read Meta.",
    )
    plan, query, target = _plan(args)
    if not args.fetch or query is None:
        return plan
    rows = meta.delivery(query)
    meta.require(
        all(r[6] == args.currency for r in rows),
        "Verified reporting currency differs from the approved mapping.",
    )
    stream = io.StringIO(newline="")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow((*meta.HEADERS, "timezone"))
    writer.writerows((*row, args.timezone) for row in rows)
    raw = stream.getvalue().encode("utf8")
    files, base = target
    name = base + hashlib.sha256(raw).hexdigest()[:24]
    destination = files.inbox / (name + ".csv")
    with NamedTemporaryFile(
        dir=files.inbox, prefix=".meta-", suffix=".partial", delete=False
    ) as output:
        temp = Path(output.name)
        try:
            output.write(raw)
            output.flush()
            os.fsync(output.fileno())
        except OSError:
            output.close()
            temp.unlink(missing_ok=True)
            raise
    try:
        # Verify the same inventory, date and watermark immediately before publication.
        checked, _, latest = _plan(args)
        meta.require(
            checked == plan
            and latest == target
            and not destination.with_suffix(".batch.json").exists(),
            "Inputs changed during the read. Preview again.",
        )
        os.link(temp, destination)
    finally:
        temp.unlink(missing_ok=True)
    return {
        **plan,
        "status": "published",
        "network": True,
        "next": "Run learn sync or keep the local watcher active.",
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--workspace", type=Path, required=True)
    for flag in (
        "account-ref",
        "usage",
        "revision",
        "objective",
        "currency",
        "timezone",
        "api-version",
        "since",
        "valid-until",
    ):
        parser.add_argument("--" + flag, required=True)
    parser.add_argument("--overlap-days", type=int, default=7)
    parser.add_argument("--fetch", action="store_true")
    parser.add_argument("--confirm-mapping", action="store_true")
    try:
        result = refresh(parser.parse_args(argv))
    except meta.Rejected as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        OverflowError,
        RuntimeError,
        http.client.HTTPException,
        csv.Error,
    ):
        print(
            "Check the workspace, dates, timezone, source and private inbox. No automatic retry.",
            file=sys.stderr,
        )
        return 2
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
