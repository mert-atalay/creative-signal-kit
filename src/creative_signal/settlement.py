"""A workspace spending cap, usage estimates and explicit billing reconciliation.

Only the operator can attest to a provider statement. Estimates never authorize
a claim, revive an uncertain request or serve as an invoice.
"""

from decimal import Decimal, ROUND_CEILING
from pathlib import Path
import re
import time

from .operations import (
    decode,
    digest,
    encode,
    handle,
    now,
    ordinary,
    require,
    table_exists,
)

COMMANDS = ("budget", "reconcile")


def register(commands, init):
    init.add_argument(
        "--metering",
        choices=("ceiling", "verified"),
        default="ceiling",
        help="Keep attempted ceilings or estimate charges from complete model usage.",
    )
    budget = commands.add_parser(
        "budget", help="Read held ceilings, estimates and attested charges."
    )
    budget.add_argument("run", nargs="?")
    review = commands.add_parser(
        "reconcile", help="Preview one provider statement line. Never resends work."
    )
    review.add_argument("run")
    review.add_argument("--evidence", required=True, type=Path)
    review.add_argument(
        "--confirm", help="Apply the exact preview after checking the statement."
    )


def run(log, args):
    if args.operation == "budget":
        return summary(log, args.run)
    f = args.evidence.absolute()
    require(
        ordinary(f.parent.resolve() / f.name) and 0 < f.stat().st_size <= 4096,
        "Use a small regular JSON file with one sanitized provider line.",
    )
    return reconcile(log, args.run, decode(f.read_bytes()), args.confirm)


def _estimate(step, model, raw, limit):
    """Missing counters or unsupported pricing keep the whole attempted ceiling."""
    from . import studio_cloud as cloud

    if not isinstance(raw, dict) or not cloud.within_reserve(raw, model, limit):
        return None
    if model in (cloud.MODEL, cloud.COMPACT):
        if model == cloud.COMPACT and step not in cloud.COMPACT_STEPS:
            return None
        if step not in (
            "opening",
            "first-left",
            "first-right",
            "label-left",
            "label-right",
            "reading",
            "agent-request",
            "agent-reply",
        ):
            return None
        usage = raw.get("usageMetadata", {})
        inp, count = usage.get("promptTokenCount"), usage.get("totalTokenCount")
        output = usage.get("candidatesTokenCount")
        if (
            raw.get("modelVersion") != model
            or type(inp) is not int
            or type(count) is not int
            or type(output) is not int
            or output < 1
            or inp + output + usage.get("thoughtsTokenCount", 0) != count
        ):
            return None
        units = [(inp, cloud.INPUT), (count - inp, cloud.OUTPUT)]
    elif model == cloud.EMBED and re.fullmatch(
        r"(left|right)-(visual|message|joint)", step
    ):
        usage = raw.get("usageMetadata", {})
        count = usage.get("totalTokenCount")
        if usage.get("promptTokenCount", count) != count:
            return None
        units = [(count, cloud.EMBED_RATE)]
    elif model == cloud.DECISION and step == "opinion":
        usage = raw.get("usage", {})
        units = [(usage.get("total_tokens"), cloud.DECISION_RATE)]
    else:
        return None  # A query's scan count is not a complete price.
    if not all(type(count) is int and count > 0 for count, _ in units):
        return None
    cost = sum(Decimal(str(rate)) * count for count, rate in units)
    amount = int(cost.to_integral_value(rounding=ROUND_CEILING))
    if not 0 < amount <= limit:
        return None
    return {
        "amount_microusd": amount,
        "model": model,
        "units": units,
        "price_sheet": cloud.RATE_DIGEST,
        # No lower model price is assumed. Keep the reviewed Flash upper bound.
        **(
            {"rate_model": cloud.MODEL, "estimate_basis": "conservative_upper"}
            if model == cloud.COMPACT
            else {}
        ),
    }


def record_usage(db, run, step, request, receipt, model, raw, limit):
    """Write only non-content accounting facts, in the same transaction as the reply."""
    estimate = _estimate(step, model, raw, limit)
    if estimate is None:
        return
    db.execute("""CREATE TABLE IF NOT EXISTS usage_estimates (
        run TEXT NOT NULL, step TEXT NOT NULL, body TEXT NOT NULL, seal TEXT NOT NULL,
        PRIMARY KEY(run,step))""")
    body = encode(estimate)
    db.execute(
        "INSERT INTO usage_estimates VALUES(?,?,?,?)",
        (run, step, body, digest([run, step, request, receipt, body])),
    )


def _entries(db, table, run):
    if not table_exists(db, table):
        return {}
    suffix, args = (" WHERE run=?", (run,)) if run is not None else ("", ())
    return {
        (x["run"], x["step"]): x
        for x in db.execute("SELECT * FROM " + table + suffix, args)
    }


def _steps(db, run=None):
    estimates = _entries(db, "usage_estimates", run)
    bills = _entries(db, "cost_receipts", run)
    suffix, args = (" WHERE run=?", (run,)) if run is not None else ("", ())
    sql = (
        "SELECT run,step,request,status,allowance,receipt FROM effects"
        + suffix
        + " ORDER BY rowid"
    )
    for e in db.execute(sql, args):
        key = e["run"], e["step"]
        meta = {}
        kind = "uncertain" if e["status"] == "in_doubt" else "ceiling"
        fee = e["allowance"]
        if key in estimates:
            item = estimates[key]
            require(
                item["seal"]
                == digest([*key, e["request"], e["receipt"], item["body"]]),
                "The usage estimate no longer matches the saved receipt.",
            )
            kind = "estimate"
            estimate = decode(item["body"])
            fee = estimate["amount_microusd"]
            meta.update(
                estimate_receipt=item["seal"],
                model=estimate["model"],
                calculation=estimate["units"],
                price_sheet=estimate["price_sheet"],
            )
            if "rate_model" in estimate:
                meta.update(
                    rate_model=estimate["rate_model"],
                    estimate_basis=estimate["estimate_basis"],
                )
        if key in bills:
            item = bills[key]
            data = decode(item["body"])
            require(
                item["seal"] == digest([item["body"], item["confirmation"]])
                and (data["run"], data["step"]) == key
                and data["request"] == e["request"],
                "The billing record does not match this attempt.",
            )
            meta.update(
                billing_receipt=item["seal"],
                entry_sha256=item["reference"],
                source=data["source"],
                outcome=data["outcome"],
                recorded=item["created"],
            )
            kind = "operator_confirmed"
            fee = data["amount_microusd"]
        if e["status"] == "late_review":
            kind = "late_review"
            fee = max(fee, e["allowance"])
        yield dict(
            run=e["run"],
            step=e["step"],
            request=e["request"],
            status=e["status"],
            response_receipt=e["receipt"],
            ceiling_microusd=e["allowance"],
            basis=kind,
            amount_microusd=fee,
            **meta,
        )


def retain(db, run):
    """A single unresolved dispatch keeps the full job reserve intact."""
    rows = list(_steps(db, run))
    charge = sum(r["amount_microusd"] for r in rows)
    if any(r["status"] == "in_doubt" for r in rows):
        db.execute(
            "UPDATE tasks SET reserved=max(reserved,?) WHERE run=?", (charge, run)
        )
    else:
        db.execute("UPDATE tasks SET reserved=? WHERE run=?", (charge, run))


def late_delivery(log, db, run, step, receipt):
    """A response arriving after manual settlement needs a new financial check."""
    db.execute(
        "UPDATE effects SET status='late_review',receipt=?,updated=? WHERE run=? AND step=?",
        (receipt, now(), run, step),
    )
    retain(db, run)
    log.log(db, run, "late reply after reconciliation, inspect provider charges")
    if not log.closed(db):
        log.log(db, "workspace", "cloud closed")


def summary(log, run=None):
    with log.tx() as db:
        row = log.record(run, db) if run is not None else None
        steps = list(_steps(db, run))
        total = db.execute("SELECT coalesce(sum(reserved),0) FROM tasks").fetchone()[0]
        closed = log.closed(db)
        reserved = total if row is None else row["reserved"]

        def amount(basis):
            return sum(s["amount_microusd"] for s in steps if s["basis"] == basis)

        estimated = amount("estimate")
        confirmed = amount("operator_confirmed")
        return dict(
            network=False,
            saved=False,
            currency="USD",
            run=run,
            metering=log.profile.get("metering", "ceiling"),
            cloud_closed=closed,
            limit_usd=log.profile["cap"] / 1e6,
            available_usd=0 if closed else max(0, log.profile["cap"] - total) / 1e6,
            workspace_reserved_usd=total / 1e6,
            reserved_usd=reserved / 1e6,
            estimated_usd=estimated / 1e6,
            confirmed_usd=confirmed / 1e6,
            held_usd=(reserved - confirmed - estimated) / 1e6,
            unresolved=sum(s["status"] in ("in_doubt", "late_review") for s in steps),
            **({"steps": steps} if row is not None else {}),
            note="Remaining workspace capacity is not permission. Estimates are not invoices. Flash-Lite estimates use the higher pinned Flash bounds. "
            "Reconcile only an exact provider statement line. Never repeat an uncertain request.",
        )


def _check_line(run, data):
    require(
        type(data) is dict
        and set(data)
        == {
            "run",
            "step",
            "request",
            "source",
            "entry_sha256",
            "currency",
            "amount_microusd",
            "outcome",
        }
        and data["run"] == run
        and data["currency"] == "USD"
        and data["source"] in ("provider_invoice", "provider_support")
        and type(data["amount_microusd"]) is int
        and 0 <= data["amount_microusd"] <= 100_000_000_000
        and data["outcome"] == ("billed" if data["amount_microusd"] else "not_billed"),
        "Use the exact run and one final billed or explicitly not billed USD statement line.",
    )
    handle(data["step"])
    stamp = data["entry_sha256"]
    require(
        type(stamp) is str
        and re.fullmatch("[a-f0-9]{64}", stamp)
        and len(set(stamp)) > 1
        and stamp != data["request"],
        "Include the unique digest of the provider statement line.",
    )


def reconcile(log, run, data, confirm=None):
    """Attest one billing line. A billing decision never manufactures a model response."""
    _check_line(run, data)
    step, amount = data["step"], data["amount_microusd"]
    line = encode(data)
    with log.tx() as db:
        task = log.record(run, db)
        entries = list(_steps(db, run))
        prior = next((s for s in entries if s["step"] == step), None)
        require(
            prior and prior["request"] == data["request"],
            "No matching request for this step. Check harness budget RUN_ID.",
        )
        basis = {
            "network": False,
            "run": run,
            "step": step,
            "amount_microusd": amount,
            "source": data["source"],
            "entry_sha256": data["entry_sha256"],
            "outcome": data["outcome"],
            "currency": "USD",
            "notice": "Check the original provider line yourself. This records an operator statement only. No ad response is reconstructed.",
        }
        if table_exists(db, "cost_receipts"):
            prev = db.execute(
                "SELECT * FROM cost_receipts WHERE (run=? AND step=?) OR reference=?",
                (run, step, data["entry_sha256"]),
            ).fetchone()
            if prev:
                require(
                    prev["body"] == line
                    and (confirm is None or confirm == prev["confirmation"]),
                    "The attempt or source line has already been reconciled differently.",
                )
                return dict(**basis, saved=False, existing=True, receipt=prev["seal"])
        require(
            prior["status"] in ("received", "in_doubt"),
            "Inspect historical billing for this step.",
        )
        expired = (
            task["state"] == "running"
            and task["until"] <= time.time()
            and prior["status"] == "in_doubt"
        )
        require(
            expired
            or task["state"]
            in ("failed", "completed", "cancelled", "stale", "reconcile", "reconciled"),
            "Wait for the active operation to stop before reconciliation.",
        )
        other = db.execute(
            "SELECT coalesce(sum(reserved),0) FROM tasks WHERE run<>?", (run,)
        ).fetchone()[0]
        new_charge = amount + sum(
            e["amount_microusd"] for e in entries if e["step"] != step
        )
        if any(e["status"] == "in_doubt" and e["step"] != step for e in entries):
            new_charge = max(new_charge, task["reserved"])
        closes = (
            amount > prior["ceiling_microusd"]
            or new_charge + other > log.profile["cap"]
        )
        signature = digest(
            [
                "billing-v1",
                data,
                task["state"],
                task["updated"],
                task["digest"],
                task["reserved"],
                prior,
                log.closed(db),
                closes,
                new_charge,
            ]
        )
        out = dict(
            **basis,
            was_microusd=prior["amount_microusd"],
            request=prior["request"],
            run_after_microusd=new_charge,
            closes_cloud=closes,
            previous_basis=prior["basis"],
        )
        if confirm is None:
            return dict(**out, saved=False, confirm=signature)
        require(
            confirm == signature,
            "Check the latest provider evidence and preview again.",
        )
        db.execute("""CREATE TABLE IF NOT EXISTS cost_receipts (
            run TEXT NOT NULL, step TEXT NOT NULL, reference TEXT UNIQUE NOT NULL,
            body TEXT NOT NULL, confirmation TEXT NOT NULL, seal TEXT NOT NULL,
            created TEXT NOT NULL, PRIMARY KEY(run,step))""")
        receipt = digest([line, signature])
        db.execute(
            "INSERT INTO cost_receipts VALUES(?,?,?,?,?,?,?)",
            (run, step, data["entry_sha256"], line, signature, receipt, now()),
        )
        # This is an accounting receipt. Keep a genuine cached response unchanged.
        if prior["status"] == "in_doubt":
            db.execute(
                "UPDATE effects SET status='accounted',updated=? WHERE run=? AND step=?",
                (now(), run, step),
            )
            if expired or task["state"] == "reconcile":
                db.execute(
                    """UPDATE tasks SET state='reconciled',lease=NULL,until=NULL,
                           updated=?,reason=? WHERE run=?""",
                    (
                        now(),
                        "Financial record reconciled. No replacement response or retry.",
                        run,
                    ),
                )
        if closes and not log.closed(db):
            log.log(db, "workspace", "charge above reviewed maximum")
            log.log(db, "workspace", "cloud closed")
        log.log(db, run, "billing line confirmed for " + step)
        retain(db, run)
        require(
            log.record(run, db)["reserved"] == new_charge,
            "Check the final reserve before applying.",
        )
        return dict(**out, saved=True, receipt=receipt)
