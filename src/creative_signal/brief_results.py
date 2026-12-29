"""A chosen My ads brief, one confirmed revision and a history of measured corrections."""

import json
from datetime import date
from decimal import Decimal
from uuid import uuid4

from . import ad_import, brief_finish
from .ad_days import did_run, length, named
from .ad_groups import sums, total
from .ad_status import cents, rule
from .ad_store import GOALS, Store, _said, verified
from .benchmark import digest
from .intake import now
from .learning import write_current
from .review import check
from .result_writer import result_writer

NOTE = (
    "This describes one ad. It cannot tell us what caused the result. "
    "Keep any explanation separate and label it as a guess."
)


def _meaning(settings):
    result = settings.get("result") or {}
    return dict(
        currency=settings.get("currency"),
        result=result.get("name"),
        rule=result.get("rule"),
        timezone=settings.get("timezone"),
        attribution=settings.get("attribution"),
        good_cost=settings.get("goal"),
    )


def pin(brief, brand, ads, settings):
    """Freeze the numbers when first chosen. Never interpret or parse display prose."""
    finish = brief.get("finish") or {}
    if brief.get("judge_by") != "result" or "result_plan" in brief:
        return
    limits = rule(ads, settings)
    meaning = _meaning(settings)
    if not limits or not all(meaning[k] for k in meaning if k != "good_cost"):
        return
    # A stale line remains readable, but it cannot start a new measurement.
    current = brief_finish.line(brief, ads, limits, settings["result"])
    if any(current[k] != finish.get(k) for k in ("counts", "good", "weak", "after")):
        return
    references = set()
    for name in finish.get("rests_on", []):
        _, version = named(ads, name)
        if not version or version["goal"] not in GOALS or not version["market"]:
            return
        references.add((version["goal"], version["market"]))
    if len(references) != 1:
        return
    ((goal, market),) = references
    minimum = Decimal(limits["minimum"]) * (1 if limits["own"] else brief_finish.TIMES)
    amount, weak = finish["counts"]["amount"], cents(brief_finish._cost(limits)[1])
    if not (minimum > 0 and 0 < Decimal(amount) < Decimal(weak)):
        return
    on = brief["decided"]
    if meaning["timezone"] != "UTC":
        on = ad_import._today(meaning["timezone"])
    target = dict(
        metric="cost_per_result",
        amount=amount,
        weak=weak,
        minimum=cents(minimum),
        days=brief_finish.DAYS,
        goal=goal,
        market=market,
        chosen_on=on,
        **meaning,
    )
    brief["result_plan"] = dict(
        key=uuid4().hex,
        workspace=brand["workspace_id"],
        target=target,
        through=max(day for ad in ads for day in ad["daily"]),
        promise=brief["message"],
        next_test=brief["if_it_fails"],
    )


def _line(row):
    return json.dumps(row, ensure_ascii=False, allow_nan=False)


def _existing(path):
    check(
        not path.is_symlink() and (not path.exists() or path.is_file()),
        "Use an ordinary file for brief results.",
    )
    if not path.exists():
        return ""
    text = path.read_bytes().decode("utf8")
    check(
        text.endswith("\n"), "The last result is incomplete. Check the saved history."
    )
    return text


def _append(path, before, row, validate_again):
    """One writer. Revalidate the measurement and its history under the same lock."""
    with result_writer(path.parent):
        check(_existing(path) == before, "History changed. Review the result again.")
        validate_again()
        write_current(path, before + _line(row) + "\n")


def _history(path, briefs, brand):
    """Bind records to the particular choice, even across workspaces with equal aliases."""
    text = _existing(path)
    problem = "Brief results are incomplete or belong to another choice or workspace."
    records = {}
    for line in text.split("\n")[:-1]:
        try:
            entry = json.loads(line)
            # Refuse duplicate fields as well as incomplete or altered lines.
            check(isinstance(entry, dict) and _line(entry) == line, problem)
        except (ValueError, RecursionError):
            raise ValueError(problem) from None
        name = entry.get("brief")
        check(isinstance(name, str), problem)
        plan = (briefs.get(name) or {}).get("result_plan")
        check(plan and plan["workspace"] == brand["workspace_id"], problem)
        previous = records.setdefault(name, [])
        seal = entry.pop("receipt", None)
        check(
            seal
            == digest([plan, entry, previous[-1]["receipt"] if previous else None]),
            problem,
        )
        previous.append(dict(entry, receipt=seal))
    return text, records


def _day(value):
    check(value and date.fromisoformat(value).isoformat() == value, "Use YYYY-MM-DD.")
    return value


def _measure(store, plan, ads, settings, name, first, last):
    """Use only the kit's unambiguous days for this version and the frozen metric."""
    target = plan["target"]
    check(
        max(plan["through"], target["chosen_on"])
        < _day(first)
        <= _day(last)
        < ad_import._today(target["timezone"]),
        "Use complete days after the choice and the original data, ending before today.",
    )
    ad, version = named(ads, name)
    check(
        ad and version and name == f"{ad['ad']}-v{version['n']}",
        "Name the exact saved version, such as ad-003-v1.",
    )
    check(
        version["ready"] and version["permission"] == "documented",
        "This version needs complete ad details and permission first.",
    )
    for part in version["parts"]:
        verified(store.media, part)
    revision = digest(
        {
            k: version[k]
            for k in (
                "n",
                "headline",
                "text",
                "button",
                "host",
                "cards",
                "parts",
                "format",
            )
        }
    )
    row = dict(
        ad=name,
        revision=revision,
        period=[first, last],
        target=target,
        promise=plan["promise"],
        outcome="cannot_compare",
        observed=None,
        next_test=plan["next_test"],
        next_test_source="Brief suggestion if it misses",
        note=NOTE,
    )
    created = store.load().records[ad["ad"]].get("created")
    if created and first < created:
        return dict(row, reason="The period starts before the ad was created.")
    # The threshold is a frozen choice. Currency, event and counting rule
    # still have to match the original decision.
    if any(
        target[key] != value
        for key, value in _meaning(settings).items()
        if key != "good_cost"
    ) or any(version[k] != target[k] for k in ("goal", "market")):
        return dict(row, reason="The goal, market, result or counting settings differ.")
    possible_days = set(version["on"]) | set(version["maybe"])
    # The first known version can have a switch day with no predecessor.
    # The import cannot assign that day to either version.
    if version.get("changed") in ad["daily"]:
        possible_days.add(version["changed"])
    if any(
        day <= target["chosen_on"] and did_run(ad["daily"][day])
        for day in possible_days
    ):
        return dict(row, reason="This version may have run before you chose the brief.")
    days = {d: ad["daily"][d] for d in version["on"] if first <= d <= last}
    if len(days) != length([first, last]):
        return dict(
            row, reason="Some days are missing or do not belong to this version alone."
        )
    if any(
        _said(day, field) <= on
        for on, day in days.items()
        for field in ("spend", "leads", "impressions")
    ):
        return dict(
            row, reason="Load a later export including each complete day and result."
        )
    totals = total([sums(days.values())])
    if totals["blank"] or totals["unknown"] or totals["known"] != len(days):
        return dict(
            row, reason="Spend or results are missing. An empty cell is unknown."
        )
    active = sum(
        bool(day["impressions"] or Decimal(day["spend"])) for day in days.values()
    )
    paid, results = Decimal(totals["paid"]), totals["results"]
    observed = dict(
        days=len(days),
        active_days=active,
        spend=totals["spend"],
        results=results,
        cost_per_result=totals["each"],
        currency=target["currency"],
    )
    if active < target["days"] or paid < Decimal(target["minimum"]):
        outcome = "too_early"
    elif not results or paid >= Decimal(target["weak"]) * results:
        outcome = "missed"
    elif paid <= Decimal(target["amount"]) * results:
        outcome = "worked"
    else:
        outcome = "inconclusive"
    # Compare unrounded spend. Different daily inputs can give the same total.
    evidence = digest(
        {d: [day["spend"], day["leads"], day["impressions"]] for d, day in days.items()}
    )
    reads = [_said(day, key) for day in days.values() for key in ("spend", "leads")]
    return dict(
        row,
        outcome=outcome,
        observed=observed,
        evidence=evidence,
        read_on=[min(reads), max(reads)],
    )


def _latest(store, plan, ads, settings, record):
    """Withhold a stale observation until a person checks the corrected export."""
    try:
        current = _measure(store, plan, ads, settings, record["ad"], *record["period"])
        if all(current.get(k) == record[k] for k in ("revision", "evidence")):
            return record
    except (ValueError, OSError):
        pass
    return dict(
        brief=record["brief"],
        ad=record["ad"],
        period=record["period"],
        target=plan["target"],
        promise=plan["promise"],
        outcome="cannot_compare",
        observed=None,
        reason="The saved evidence changed. Review this brief again.",
    )


def learned(workspace, brand, ads, settings, briefs):
    """One current observation per chosen brief for the next local drafting request."""
    store = Store(workspace)
    _, rows = _history(store.root / "brief-results.jsonl", briefs, brand)
    return [
        _latest(store, briefs[name]["result_plan"], ads, settings, history[-1])
        for name, history in rows.items()
        if briefs[name]["status"] == "chosen"
    ]


def result(
    workspace,
    brief,
    ad=None,
    first=None,
    last=None,
    *,
    confirm=False,
    correct=False,
    preview_code=None,
):
    from .ad_briefs import _picked, saved

    brand, _, ads, _, settings = ad_import.load(workspace)
    store = Store(workspace)
    path = store.root / "brief-results.jsonl"
    briefs = {b["id"]: b for b in saved(workspace)}
    plan = (briefs.get(brief) or {}).get("result_plan")
    check(
        plan and plan["workspace"] == brand["workspace_id"],
        "Choose a new cost-per-result brief with one known goal, market and counting rule first.",
    )
    text, rows = _history(path, briefs, brand)
    history = rows.get(brief, [])
    if ad is None and first is None and last is None:
        check(
            not confirm and not correct and preview_code is None,
            "Supply --ad, --from and --to to save a result.",
        )
        current = (
            _latest(store, plan, ads, settings, history[-1])
            if history
            else dict(
                brief=brief,
                target=plan["target"],
                promise=plan["promise"],
                outcome="pending",
            )
        )
        return dict(current, saved=False, network=False, history=history)
    _picked(briefs.values(), brief)
    check(ad and first and last, "Supply --ad, --from and --to together.")
    check(bool(history) == correct, "Use --correct only to review an existing result.")
    if history:
        check(
            ad == history[-1]["ad"] and [first, last] == history[-1]["period"],
            "A correction keeps the same ad version and dates.",
        )
    check(
        not any(
            records[-1]["ad"] == ad for name, records in rows.items() if name != brief
        ),
        "This version already belongs to another brief.",
    )
    row = dict(_measure(store, plan, ads, settings, ad, first, last), brief=brief)
    if history:
        check(
            row["revision"] == history[-1]["revision"], "The saved ad itself changed."
        )
    code = digest([plan, row, correct, history[-1]["receipt"] if history else None])
    if not confirm:
        check(preview_code is None, "Use --preview-code only when saving.")
        return dict(row, preview_code=code, network=False, saved=False)
    check(
        preview_code == code,
        "Preview the current result and supply its --preview-code.",
    )
    check(
        row["outcome"] not in ("cannot_compare", "too_early"),
        row.get("reason", "Wait for enough days and spend before saving."),
    )
    check(
        not history or row["evidence"] != history[-1]["evidence"],
        "The saved measurements have not changed.",
    )
    row.update(recorded=now(), correction=correct)
    row["receipt"] = digest([plan, row, history[-1]["receipt"] if history else None])

    def validate_again():
        fresh = result(workspace, brief, ad, first, last, correct=correct)
        check(fresh["preview_code"] == code, "The result changed. Preview it again.")

    _append(path, text, row, validate_again)
    return dict(row, network=False, saved=True)
