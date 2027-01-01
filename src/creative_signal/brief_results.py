"""A chosen My ads brief, one confirmed revision and a history of measured corrections."""

import json
import re
from datetime import date, timedelta
from decimal import Decimal
from uuid import uuid4

from . import ad_import, brief_finish
from .ad_days import back, did_run, length, named
from .ad_groups import sums, total
from .ad_status import CLEAR, cents, chance, millionths, rule
from .ad_store import GOALS, SETTLED, Store, _said, verified
from .benchmark import digest
from .intake import now
from .learning import write_current
from .review import check
from .result_writer import result_writer

NOTE = (
    "This describes one ad. It cannot tell us what caused the result. "
    "Keep any explanation separate and label it as a guess."
)


SURE = round(CLEAR * 100)


def _wait(attribution):
    """How many days a result can come after the click or view that it counts for."""
    days = [int(n) for n in re.findall(r"(\d+)[\s-]*day", attribution or "", re.I)]
    return max(days) if days and max(days) <= SETTLED else SETTLED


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
    if "clear" in finish:
        # A line from 1.8 on. What it's compared with and the days come from it too, so
        # nobody can choose them after the ad ran. A plan without these keeps its rule.
        target.update(
            sure=SURE,
            wait=_wait(meaning["attribution"]),
            **({"behind": finish["behind"]} if "behind" in finish else {}),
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


def _active(day):
    return bool(day["impressions"] or Decimal(day["spend"] or 0))


def _period(plan, ads, name):
    """The days that the plan asks for, or the ones so far if there aren't enough."""
    return _planned(plan, ads, name)[0]


def _planned(plan, ads, name):
    """The days that the plan asks for, and if they're all there.

    It starts on the first day this version ran after the choice, and ends on the day
    that both limits are met. Neither depends on how many results came. Today isn't over,
    so it's left out. A day with unknown spend ends the count, as nobody can go on then.
    """
    target = plan["target"]
    after = max(plan["through"], target["chosen_on"])
    today = ad_import._today(target["timezone"])
    ad, version = named(ads, name)
    days = {d: ad["daily"][d] for d in sorted(version["on"]) if after < d < today}
    first, active, paid = None, 0, Decimal(0)
    for on, day in days.items():
        if not first and day["spend"] is not None and not _active(day):
            continue
        first = first or on
        if day["spend"] is None:
            return [first, on], False
        active, paid = active + _active(day), paid + Decimal(day["spend"])
        if active >= target["days"] and paid >= Decimal(target["minimum"]):
            return [first, on], True
    return ([first, max(days)] if first else None), False


def could_be(plan, ads):
    """The versions that may be the ad for a chosen brief, each with its days so far.

    The kit never knows which ad somebody made from a brief. So this only leaves out what
    can't be it: another goal or place, and an ad that may have run before the choice.
    """
    target, found = plan["target"], []
    for ad in ads:
        for version in ad["versions"]:
            about = all(version[key] == target[key] for key in ("goal", "market"))
            if not about or version.get("mixed") or _ran_before(ad, version, target):
                continue
            name = f"{ad['ad']}-v{version['n']}"
            if any(ad["daily"][on]["spend"] is None for on in version["on"]):
                continue  # Its saved result would be refused for the same reason.
            days, enough = _planned(plan, ads, name)
            if days:
                wait = target.get("wait", SETTLED)
                found.append(
                    dict(ad=name, period=days, enough=enough, ready=ready(days, wait))
                )
    return found


def _outcome(target, paid, results):
    """Good, bad or neither, by the rule that this plan started with."""
    if "sure" in target:
        key = brief_finish.outcome(
            paid, results, target.get("behind"), target["good_cost"]
        )
        return dict(good="worked", costly="missed").get(key, "inconclusive")
    if not results or paid >= Decimal(target["weak"]) * results:
        return "missed"
    return "worked" if paid <= Decimal(target["amount"]) * results else "inconclusive"


def _sure(target, outcome, paid, results):
    """If luck alone would hardly do this. An old plan saved only its limits."""
    if "sure" in target:
        return True  # Its outcome already says so.
    if goal := target["good_cost"]:
        each, times = millionths(goal), 1.2
    else:
        each, times = int(Decimal(target["weak"]) * 10_000_000 / 12), 1
    paid = millionths(paid)
    if outcome == "worked":
        return chance(paid, results, each, None, times) >= CLEAR
    return 1 - chance(paid, results, each) >= CLEAR


def standing(record, planned=None, unknown=None):
    """If an outcome is clear enough to learn from, and if not, why.

    `planned` has the days that the plan asks for. An old plan never fixed any. `unknown`
    is a day without a number for spend, so that nobody can count them.
    """
    outcome, target, seen = record["outcome"], record["target"], record.get("observed")
    if outcome not in ("worked", "missed"):
        why = {
            "inconclusive": "The result is between good and bad, or luck can explain it.",
            "too_early": "There aren’t enough days or spend yet.",
            "withdrawn": record.get("reason"),
            "pending": "Nobody has saved a result for this brief yet.",
        }.get(outcome) or record.get("reason") or "Nothing here can be compared."
        return dict(clear=False, unclear=why)
    if not _sure(target, outcome, Decimal(str(seen["spend"])), seen["results"]):
        why = "With so few results, this can be luck."
    elif "sure" in target and planned != record["period"]:
        why = "These aren’t the days that the brief asks for."
        if unknown:
            why = (
                f"Nobody knows what the ad spent on {unknown}, so the kit can’t tell"
                " which days the brief asks for. Load an export that has it."
            )
        elif planned:
            why += f" Those are {planned[0]} to {planned[1]}."
    elif "wait" in target and _read(record)[0] < ready(record["period"], target["wait"]):
        why = (
            "The numbers were read before all results could come in. Load them again on"
            f" {ready(record['period'], target['wait'])} or later."
        )
    else:
        return dict(clear=True)
    return dict(clear=False, unclear=why)


def _read(record):
    """From which days the numbers are, also if a later export only confirmed them."""
    return record.get("last_read") or record["read_on"]


def certainty(record, plan, ads):
    planned = unknown = None
    if "sure" in plan["target"] and record.get("observed"):
        planned = _period(plan, ads, record["ad"])
        daily = named(ads, record["ad"])[0]["daily"]
        if planned and daily[planned[1]]["spend"] is None:
            unknown = planned[1]
    return standing(record, planned, unknown)


def _with_standing(record, plan, ads):
    return dict(record, **certainty(record, plan, ads))


def _paused(ads, ad, gaps):
    """Days without a row on which this ad didn't run, as far as the exports show.

    Meta leaves out an ad that wasn't shown that day. So a gap counts as a pause only if
    the same day's export has other ads on it, and this ad on a day after it.
    """
    later = lambda gap, read: any(
        on > gap and _said(day, "spend") == read for on, day in ad["daily"].items()
    )
    return [
        gap
        for gap in gaps
        if gap not in ad["daily"]
        and any(
            (read := _said(other["daily"][gap], "spend")) and later(gap, read)
            for other in ads
            if other["ad"] != ad["ad"] and gap in other["daily"]
        )
    ]


def ready(period, wait):
    return str(date.fromisoformat(period[1]) + timedelta(days=wait))


def _ran_before(ad, version, target):
    """If this version may have run before somebody chose the brief."""
    possible_days = set(version["on"]) | set(version["maybe"])
    # The first known version can have a switch day with no predecessor.
    # The import cannot assign that day to either version.
    if version.get("changed") in ad["daily"]:
        possible_days.add(version["changed"])
    return any(
        day <= target["chosen_on"] and did_run(ad["daily"][day])
        for day in possible_days
    )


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
    if _ran_before(ad, version, target):
        return dict(row, reason="This version may have run before you chose the brief.")
    days, paused = {d: ad["daily"][d] for d in version["on"] if first <= d <= last}, []
    if len(days) != length([first, last]):
        inside = [back(last, n) for n in reversed(range(length([first, last])))]
        gaps = [day for day in inside if day not in days]
        paused = _paused(ads, ad, gaps)
    if len(days) != length([first, last]) and len(paused) < len(gaps):
        gaps = [day for day in gaps if day not in paused]
        return dict(
            row,
            reason="Some days are missing or do not belong to this version alone: "
            + ", ".join(gaps[:5])
            + (f" and {len(gaps) - 5} more" if len(gaps) > 5 else "")
            + ". Load an export that has this ad and your other ads on these days.",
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
    active = sum(_active(day) for day in days.values())
    paid, results = Decimal(totals["paid"]), totals["results"]
    observed = dict(
        days=len(days),
        active_days=active,
        spend=totals["spend"],
        results=results,
        cost_per_result=totals["each"],
        currency=target["currency"],
        **(dict(paused=paused) if paused else {}),
    )
    if active < target["days"] or paid < Decimal(target["minimum"]):
        outcome = "too_early"
    else:
        outcome = _outcome(target, paid, results)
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
    if record["outcome"] == "withdrawn":
        return record
    try:
        current = _measure(store, plan, ads, settings, record["ad"], *record["period"])
        if all(current.get(k) == record[k] for k in ("revision", "evidence")):
            # A later export can show the same numbers. Then they're checked again.
            return dict(record, last_read=current["read_on"])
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
    """One current observation per chosen brief for the next local drafting request.

    Each says if it's clear. One that isn't may be luck, so it's no lesson.
    """
    store = Store(workspace)
    _, rows = _history(store.root / "brief-results.jsonl", briefs, brand)
    return [
        _with_standing(
            _latest(store, plan, ads, settings, history[-1]), plan, ads
        )
        for name, history in rows.items()
        for plan in [briefs[name]["result_plan"]]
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
        current = _with_standing(current, plan, ads)
        return dict(current, saved=False, network=False, history=history)
    _picked(briefs.values(), brief)
    if ad and not first and not last and "sure" in plan["target"]:
        # The plan fixed its days before the ad ran, so nobody has to choose them.
        found, version = named(ads, ad)
        check(
            found and version and ad == f"{found['ad']}-v{version['n']}",
            "Name the exact saved version, such as ad-003-v1.",
        )
        kept = history and history[-1]["outcome"] != "withdrawn"
        planned = history[-1]["period"] if kept else _period(plan, ads, ad)
        check(planned, "This version has no full day after the choice yet.")
        first, last = planned
    check(ad and first and last, "Supply --ad, --from and --to together.")
    check(bool(history) == correct, "Use --correct only to review an existing result.")
    # After a withdrawal, another version or other days can take its place.
    kept = history and history[-1]["outcome"] != "withdrawn"
    if kept:
        check(
            ad == history[-1]["ad"] and [first, last] == history[-1]["period"],
            "A correction keeps the same ad version and dates.",
        )
    check(
        not any(
            records[-1]["ad"] == ad and records[-1]["outcome"] != "withdrawn"
            for name, records in rows.items()
            if name != brief
        ),
        "This version already belongs to another brief.",
    )
    row = dict(_measure(store, plan, ads, settings, ad, first, last), brief=brief)
    if history and ad == history[-1]["ad"]:
        check(
            row["revision"] == history[-1]["revision"], "The saved ad itself changed."
        )
    code = digest([plan, row, correct, history[-1]["receipt"] if history else None])
    if not confirm:
        check(preview_code is None, "Use --preview-code only when saving.")
        shown = _with_standing(row, plan, ads)
        return dict(shown, preview_code=code, network=False, saved=False)
    check(
        preview_code == code,
        "Preview the current result and supply its --preview-code.",
    )
    check(
        not (row["outcome"] == "too_early" and kept),
        "The corrected numbers are below what the brief asks for, so this result can’t"
        " stay. Withdraw it with --withdraw. Save it again when there’s enough.",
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
    ad_import.refresh(workspace)
    return dict(_with_standing(row, plan, ads), network=False, saved=True)


def withdraw(workspace, brief, reason, *, confirm=False, preview_code=None):
    """Take a saved outcome back, such as for the wrong ad. Its history stays."""
    from .ad_briefs import saved

    brand, _, ads, _, settings = ad_import.load(workspace)
    path = Store(workspace).root / "brief-results.jsonl"
    briefs = {b["id"]: b for b in saved(workspace)}

    def prepare():
        text, rows = _history(path, briefs, brand)
        history = rows.get(brief, [])
        check(history, f"{brief} has no saved result to withdraw.")
        last = history[-1]
        check(last["outcome"] != "withdrawn", f"The result of {brief} is withdrawn.")
        keep = ("ad", "revision", "period", "target", "promise", "next_test", "read_on")
        row = {key: last[key] for key in keep if key in last} | dict(
            brief=brief,
            outcome="withdrawn",
            observed=None,
            evidence=None,
            reason=reason.strip(),
            note=NOTE,
        )
        plan = briefs[brief]["result_plan"]
        return text, plan, row, last, digest(["withdraw", plan, row, last["receipt"]])

    check(
        isinstance(reason, str)
        and 0 < len(reason.strip()) <= 300
        and reason.isprintable(),
        "Say in one sentence why the result no longer counts.",
    )
    text, plan, row, last, code = prepare()
    if not confirm:
        check(preview_code is None, "Use --preview-code only when saving.")
        return dict(
            row,
            **standing(row),
            was=last["outcome"],
            preview_code=code,
            network=False,
            saved=False,
        )
    check(preview_code == code, "Preview this first and supply its --preview-code.")
    row.update(recorded=now(), correction=True)
    row["receipt"] = digest([plan, row, last["receipt"]])

    def validate_again():
        check(prepare()[-1] == code, "The result changed. Preview it again.")

    _append(path, text, row, validate_again)
    ad_import.refresh(workspace)
    return dict(
        row, **standing(row), was=last["outcome"], network=False, saved=True
    )
