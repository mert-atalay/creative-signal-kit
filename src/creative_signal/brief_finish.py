"""The finish line of a brief: when to judge the new ad, and what is good or bad then.

An assistant says which number an idea should move. The kit works out the line from the
person's own ads and keeps it with the brief, so nobody moves it after the ad ran.
"""

from decimal import Decimal
from statistics import median

from .ad_days import LESS, MORE, loaded, named, only, within
from .ad_groups import axes, percent, sums, total, whole
from .ad_patterns import judge
from .ad_status import ad_verdict, cents, few, millionths, money, of, quick_look
from .ad_status import rule as rule_of
from .ad_steps import ENOUGH, PEERS, STRONG, WEAK, rates
from .ads_data import many, titles
from .problems import listed

# What speaks for an idea, the best reason first.
EVIDENCE = {
    "own_result": "It builds on what works for you",
    "own_gap": "Not seen in your ads yet",
    "research": "Your customers say so",
    "competitor": "Another brand does it",
}
MEASURES = dict(
    stop="How many people watch 3 seconds, of all times it was shown",
    click="Click rate",
    result="Cost per result",
)
# A brief from before 1.7.0 can ask for this one. Meta counts plays at both points, and
# not the same people, so nothing good or bad can come from the two.
WATCH = dict(
    measure="Plays at the middle of the video",
    good="The kit doesn’t say any more. Plays at 3 seconds and at the middle are two"
    " separate counts, so together they set no goal. Judge this ad by its clicks or its"
    " results.",
    open=True,
)
DAYS = 8  # A week or less is a quick look, on the page too.
# An ad gets a hint after what five results cost. A test of a new one needs more than that:
# with five, an average ad looks too expensive almost every second time.
TIMES = 2
# Which label of an ad belongs to a field of a brief, to find the groups it shares.
SHARED = dict(
    question="need",
    audience="intended_audience",
    theme="messaging_theme",
    angle="angle",
    hook="hook_tactic",
    visual_format="visual_format",
)


def _percent(rate):
    return percent(rate, 2)


def _cost(rule):
    """What a result may cost, what is too much, and where that comes from."""
    if goal := rule["goal"]:
        return Decimal(goal), Decimal(goal) * MORE, "your goal"
    average = Decimal(rule["average"])
    return average * LESS, average * MORE, ""


def _enough(rule):
    """How much the new ad has to spend before anybody says how it does."""
    if not rule:
        return f"{ENOUGH['click']:,} views"
    if rule["own"]:
        return f"{money(rule['minimum'], rule)} of spend"
    spend = Decimal(rule["minimum"]) * TIMES
    count = rule["results"] * TIMES
    return f"{money(spend, rule)} of spend, about what {count} results cost"


def minimum(rule):
    """The spend of the new ad that the line asks for, in the digits it shows."""
    return cents(Decimal(rule["minimum"]) * (1 if rule["own"] else TIMES))


def behind(rule):
    """What the new ad will be compared with. A goal of their own stands by itself."""
    if rule["goal"]:
        return None
    basis = rule["basis"]
    return dict(
        spend=f"{Decimal(basis['paid']) / 1_000_000:.6f}", results=basis["count"]
    )


def outcome(paid, results, against, goal):
    """The same check as for one ad, with the numbers that a brief started with."""
    spend = millionths(goal or against["spend"])
    count = None if goal else against["results"]
    return ad_verdict(millionths(paid), results, spend, count)["key"]


def _first(test, most):
    """The lowest number that passes, if more of them never fail again."""
    low, high = 0, 1
    while not test(high):
        low, high = high, high * 2
        if high > most:
            return None
    if test(low):
        return low
    while high - low > 1:
        middle = (low + high) // 2
        low, high = (low, middle) if test(middle) else (middle, high)
    return high


def clear_at(spend, against, goal):
    """From how many results on the answer is clear at this spend, good and bad."""
    each = Decimal(goal) if goal else Decimal(against["spend"]) / against["results"]
    most = 50 * (int(Decimal(spend) / each) + 20)
    key = lambda count: outcome(spend, count, against, goal)
    good = _first(lambda count: key(count) == "good", most)
    past = _first(lambda count: key(count) != "costly", most)
    return good, past - 1 if past else None


def _clear(rule):
    """Say beforehand what will count as clear. Luck decides anything in between."""
    spend, against, goal = minimum(rule), behind(rule), rule["goal"]
    good, bad = clear_at(spend, against, goal)
    said = [
        "no number of results is clearly good yet"
        if good is None
        else f"{many(good, 'result')} or more {'is' if good == 1 else 'are'} clearly good",
        "even no result isn’t clearly bad yet"
        if bad is None
        else "no result is clearly bad"
        if bad == 0
        else f"{bad} or fewer clearly bad",
    ]
    return f"At {money(spend, rule)}, {said[0]}, {said[1]}."


def _counts(rule, result):
    """What the cost in this line is about. It has to stay readable next to it."""
    result = result or {}
    return dict(
        name=result.get("name", "leads"),
        rule=result.get("rule", ""),
        currency=rule["currency"],
        # The same digits as in the sentence, also if it's less than a cent.
        amount=money(_cost(rule)[0], dict(currency="")).replace(",", ""),
    )


def _said(counts):
    return counts["name"] + (f" ({counts['rule']})" if counts["rule"] else "")


def now_counts(brief, settings):
    """The saved line for the page, with a warning if another result counts today."""
    finish = brief["finish"]
    if brief["judge_by"] == "watch":
        kept = ("after", "works", "from", "cost", "counts")
        finish = WATCH | {key: finish[key] for key in kept if key in finish}
    if brief["judge_by"] != "result" and "cost" not in finish:
        return finish
    result = settings.get("result") or {}
    today = dict(
        name=result.get("name", "leads"),
        rule=result.get("rule", ""),
        currency=settings.get("currency", ""),
    )
    was = finish.get("counts")
    if not was:
        other = (
            "This brief doesn’t say which result its cost is for, because an older"
            f" version of the kit wrote it. Today you count {_said(today)}."
        )
    elif any(was[key] != today[key] for key in today):
        both = f"{_said(today)} in {today['currency']}"
        other = (
            f"Today you count {both}. This cost is for {_said(was)} in"
            f" {was['currency']}, so don’t compare the two."
        )
    else:
        return finish
    return finish | dict(other=other)


def rests_on(brief, ads):
    """The versions behind a line. A name such as ad-001 can mean another one later."""
    found = []
    for name in brief["based_on"]:
        ad, version = named(ads, name)
        found.append(f"{ad['ad']}-v{(version or whole(ad)[-1])['n']}")
    return found


def _rested_on(brief, ads):
    """The same for a line from before 1.7.0. The newest version of its days counted."""
    span, found = brief["finish"].get("from"), []
    then = within(ads, *span) if span else ads
    newest = {ad["ad"]: ad["versions"][-1]["n"] for ad in then}
    for name in brief["based_on"]:
        whole_ad = name in newest and "-v" not in name
        found.append(f"{name}-v{newest[name]}" if whole_ad else name)
    return found


# What a person judges an ad by. If one of these differs, the line rests on old numbers.
SAYS = {"after": "When", "good": "Good", "weak": "Not good", "cost": "Cost"}


def _differs(was, now):
    """What a line would say today, or nothing if that's the same."""
    return "".join(
        f" {title}: {now[key]}"
        for key, title in SAYS.items()
        if now.get(key) and now[key] != was.get(key)
    )


def since(brief, ads, rule, settings, brand, guide):
    """What changed since a line was written. The line itself stays as it is."""
    if brief["judge_by"] == "watch":
        return []  # It has no goal that could change. WATCH says so.
    was, said, result = brief["finish"], [], settings.get("result")
    rests = was.get("rests_on") or _rested_on(brief, ads)
    same = brief | dict(based_on=rests)
    ending = " The brief keeps its first line."
    if span := was.get("from"):
        then = within(ads, *span)
        old = rule_of(then, settings, quick_look(then))
        if brief["judge_by"] == "result" and not old:
            return [f"The results of these days are gone from your numbers.{ending}"]
        if more := _differs(was, line(same, then, old, result)):
            said.append(
                "The numbers of these days are different now, or your own limits are."
                f" For the same days, the kit would say today:{more}{ending}"
            )
        if was.get("works"):
            proof = support(same, then, old, brand, guide)
            if message := _change_in_support(
                was, proof, then, old, limits_changed=bool(more)
            ):
                said.append(message + ("" if said else ending))
    today = loaded(ads)
    if today and (not span or [*today] != [*span]) and not said:
        if brief["judge_by"] == "result" and not rule:
            return said
        if more := _differs(was, line(same, ads, rule, result)):
            said.append(
                f"Your results now go from {today[0]} to {today[1]}. With them, the kit"
                f" would say:{more}{ending}"
            )
    return said


def line(brief, ads, rule, result=None):
    """When to look at the new ad, and which numbers are good and weak then."""
    step = brief["judge_by"]
    found = dict(
        measure=MEASURES[step], after=f"At least {DAYS} days and {_enough(rule)}."
    )
    if step == "result":
        good, weak, goal = _cost(rule)
        where = (
            f", {goal}."
            if goal
            else f". Your average is {money(rule['average'], rule)}."
        )
        found["good"] = f"{money(good, rule)} or less{where}"
        found["weak"] = f"{money(weak, rule)} or more, or no result."
        # New in 1.8. A brief without these two keeps the rule it was written with.
        found["clear"] = _clear(rule)
        if against := behind(rule):
            found["behind"] = against
    else:
        found.update(_rate(brief, ads, step))
        if rule:
            found["cost"] = f"A result for {money(_cost(rule)[0], rule)} or less."
    if rule:
        found["counts"] = _counts(rule, result)
        found["result"] = _said(found["counts"])
    if "weak" in found:
        found["between"] = (
            "Wait or test it again. With few results, luck can decide, and also a"
            " little above or below these numbers."
        )
    span = loaded(ads)
    return dict(found, **{"from": span}) if span else found


def _rate(brief, ads, step):
    goals = [ad["goal"] for ad in _based_on(brief, ads) if ad["goal"]]
    found = rates(ads, step, brief["format"], goals[0] if goals else "")
    if not found:
        return dict(
            good="No ad like it has enough views yet, so this one sets your first number."
        )
    usual = median(found)
    if len(found) < PEERS:
        few = f"only {many(len(found), 'ad')} like it"
        return dict(
            good=f"More than {_percent(usual)}. That comes from {few}, so it’s a hint."
        )
    good = f"{_percent(usual * STRONG)} or more. Your usual is {_percent(usual)}."
    if not usual or usual * STRONG >= 1:
        good = f"More than your usual {_percent(usual)}."
    return dict(good=good) | (
        dict(weak=f"{_percent(usual * WEAK)} or less.") if usual else {}
    )


def _based_on(brief, ads):
    """The ads behind a brief. A version stands there with only its own days.

    What an earlier version did is no proof for the one the brief names. If it names a
    whole ad that changed, it means the ad as it is now.
    """
    names, found = brief.get("based_on"), {}
    for name in names if isinstance(names, list) else ():
        try:
            ad, version = named(ads, name) if isinstance(name, str) else (None, None)
        except ValueError:
            continue  # The check of the names already says so.
        if ad and len(whole(ad)) > 1:
            version = version or whole(ad)[-1]
            ad = dict(only(ad, version), version=version["n"], said=name)
        if ad:
            found[ad["ad"]] = ad
    return list(found.values())


def _title(ad, ads):
    title = titles(ads)[ad["ad"].partition("-v")[0]]
    return title + (f", version {ad['version']}" if "version" in ad else "")


def faults(brief, ads, rule, brand, guide):
    """What the assistant says about the evidence and the measure has to be true."""
    said, step = [], brief.get("judge_by")
    if step == "stop" and brief.get("format", "video") != "video":
        said.append(
            "Only a video can be judged by stop. Choose judge_by from: click, result."
        )
    if step == "result" and not rule:
        said.append("No result counts or came yet. Choose judge_by from: click.")
    if step in ("stop", "click"):
        based = [
            (ad.get("said", ad["ad"]), ad["goal"])
            for ad in _based_on(brief, ads)
            if ad["goal"]
        ]
        if len({goal for _, goal in based}) > 1:
            each = listed([f"{name} ({goal})" for name, goal in based])
            said.append(
                f"The ads it’s based on have different goals: {each}. Their usual rates"
                " differ, so there is no one number to compare with. Name ads with one"
                " goal in based_on, or choose judge_by: result."
            )
    if brief.get("evidence") == "own_result":
        if _based_on(brief, ads) and not works(brief, ads, rule, brand, guide):
            said.append(_unproven(brief, ads, rule))
    return said


def _unproven(brief, ads, rule):
    """Why the numbers don't show that something works, and what to do then."""
    others = ", ".join(key for key in EVIDENCE if key != "own_result")
    instead = f" Or say in evidence what really speaks for it: {others}."
    if not rule:
        return "No result counts or came yet, so no ad can work well." + instead
    if rule["quick"]:
        return f"{few(rule)} too short to say that an ad works well." + instead
    costs, earlier = [], ""
    for ad in _based_on(brief, ads):
        row = total([sums(ad["daily"].values())])
        each = row["each"]
        cost = f"{money(each, rule)} per result" if each else "no cost per result"
        why = (of(row, rule, ad["ad"]) or {}).get("why", "")
        if each:
            why = why.removeprefix(f"A result cost {money(each, rule)}. ")
        costs.append(f"{ad['ad']} ({cost}). {why}".strip())
        base = ad["ad"].partition("-v")[0]
        if ad.get("said") == base:
            other = next(whole(one)[-2]["n"] for one in ads if one["ad"] == base)
            earlier += (
                f" {base} means the version that ran last. If an earlier one worked,"
                f" name that version, such as {base}-v{other}."
            )
    return (
        "Base it on an ad that works well, or on a label that is worth a test. By the"
        " numbers, this isn’t one yet. "
        + " ".join(costs)
        + earlier
        + instead
    )


def _supported(text, selected, row):
    """Persist the source and unrounded inputs separately from the display copy."""
    basis = {
        key: row[key]
        for key in ("exact", "paid", "results", "days", "known", "unknown", "blank")
    }
    return dict(works=text, evidence_v1=dict(selected=selected, basis=basis))


def _original_rate(selected, ads, rule):
    """What the originally selected revision costs on the corrected days."""
    if selected["kind"] != "revision" or not rule:
        return ""
    name = f"{selected['ad']}-v{selected['version']}"
    original = _based_on(dict(based_on=[name]), ads)
    if not original:
        return ""
    row = total([sums(original[0]["daily"].values())])
    if row["each"] is None:
        return ""
    return f" The original ad now costs {money(row['each'], rule)} per result."


def _was_enough(row, rule):
    """If the rule before 1.8 took this cost as proof, for one ad and for a group."""
    spent, each = Decimal(row["paid"]), row["each"]
    if rule["quick"] or not each or spent < Decimal(rule["minimum"]):
        return False
    aim = Decimal(rule["goal"] or rule["average"])
    return spent / row["results"] <= (aim if rule["goal"] else aim * LESS)


def _unchanged(saved, ads, rule):
    """If the numbers behind a brief are the same and only the check got stricter."""
    selected = saved["selected"]
    if selected["kind"] == "revision":
        names = [f"{selected['ad']}-v{selected['version']}"]
    else:
        names = selected["revisions"]
    rows = []
    for name in names:
        # Each version by itself. Two of one ad would stand for each other otherwise.
        found = _based_on(dict(based_on=[name]), ads)
        if not found:
            return False
        rows.append(sums(found[0]["daily"].values()))
    row = total(rows)
    if any(row.get(key) != value for key, value in saved["basis"].items()):
        return False
    return _was_enough(row, rule)


def _change_in_support(was, proof, ads, rule, *, limits_changed=False):
    """Compare the actual facts for the pinned period. A rename changes none of them."""
    if not proof:
        old = was.get("evidence_v1")
        if old and not limits_changed and rule and _unchanged(old, ads, rule):
            one = old["selected"]["kind"] == "revision"
            return (
                f"The {'ad' if one else 'group'}’s numbers are unchanged. The stricter"
                " check no longer finds enough evidence that it works well."
            )
        return (
            "By the numbers of today, what this builds on doesn’t work clearly"
            " better than usual in those days."
        )
    saved = was.get("evidence_v1")
    current = proof["evidence_v1"]
    if saved == current:
        return ""
    if not saved:
        reason = "The older brief did not record the exact source of its result."
    elif saved["selected"] != current["selected"]:
        reason = "The result now comes from a different ad or group."
    else:
        reason = "The spend, results or coverage behind this line changed."
    earlier = ""
    if saved and saved["selected"] != current["selected"]:
        earlier = _original_rate(saved["selected"], ads, rule)
    return (
        f"{reason} It was “{was['works']}”{earlier}"
        f" For the same days, the kit would say today: “{proof['works']}”"
    )


def works(brief, ads, rule, brand, guide):
    """The same explanation used by the brief writer and its evidence checks."""
    found = support(brief, ads, rule, brand, guide)
    return found and found["works"]


def support(brief, ads, rule, brand, guide):
    """An ad that works well, or the strongest group worth a test that the brief shares."""
    if brief.get("evidence") != "own_result":
        return None
    based = _based_on(brief, ads)
    rows = [(ad, total([sums(ad["daily"].values())])) for ad in based]
    state = lambda row, name: (of(row, rule, name) or {}).get("key")
    cost = lambda row: f"{money(row['each'], rule)} per result."
    good = [(ad, row) for ad, row in rows if state(row, ad["ad"]) == "good"]
    if good:
        ad, row = min(
            good, key=lambda pair: (-Decimal(pair[1]["exact"]), pair[0]["ad"])
        )
        ran = f", from {min(ad['daily'])} to {max(ad['daily'])}" * ("version" in ad)
        selected = dict(
            kind="revision",
            ad=ad["ad"].partition("-v")[0],
            version=ad["versions"][-1]["n"],
        )
        return _supported(f"{_title(ad, ads)}{ran}: {cost(row)}", selected, row)
    if any(state(row, ad["ad"]) == "costly" for ad, row in rows):
        return None  # What it's based on does badly, so a group is no proof.
    mine = {version["name"] for ad in based for version in ad["versions"]}
    # Its other versions can't speak for it through a group either.
    bases = {ad["ad"].partition("-v")[0] for ad in based}
    seen = [*based, *(ad for ad in ads if ad["ad"] not in bases)]
    shared = [
        (page, group)
        for page in axes(seen, brand, guide, judge=judge(seen, rule))
        for group in page["groups"]
        if group["value"]
        in {brief.get(f) for f, axis in SHARED.items() if axis == page["key"]}
        and mine & set(group["ads"])
        and (group["status"] or {}).get("key") == "good"
    ]
    if not shared:
        return None
    page, group = min(
        shared, key=lambda p: (-Decimal(p[1]["exact"]), p[0]["key"], p[1]["value"])
    )
    members = set(group["ads"])
    selected = dict(
        kind="group",
        axis=page["key"],
        value=group["value"],
        revisions=sorted(
            f"{ad['ad'].partition('-v')[0]}-v{v['n']}"
            for ad in seen
            for v in ad["versions"]
            if v["name"] in members and v["sums"]["days"]
        ),
    )
    count = many(group["count"], "ad")
    text = f"{count} with {group['name']} ({page['title']}). {group['status']['why']}"
    if group["each"]:  # So a person sees it if the cost behind a brief changes.
        text += f" Together: {cost(group)}"
    return _supported(text, selected, group)


def order(brief):
    """What the person chose first, and then the idea with the best reason."""
    place = {key: n for n, key in enumerate(EVIDENCE)}
    status = {"chosen": 0, "suggested": 1, "dropped": 2}
    number = int(brief["id"].split("-")[1])
    return status[brief["status"]], place.get(brief.get("evidence"), len(place)), number
