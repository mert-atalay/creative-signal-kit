"""The finish line of a brief: when to judge the new ad, and what is good or bad then.

An assistant says which number an idea should move. The kit works out the line from the
person's own ads and keeps it with the brief, so nobody moves it after the ad ran.
"""

from decimal import Decimal
from statistics import median

from .ad_days import LESS, MORE, loaded, named, only
from .ad_groups import axes, sums, total, whole
from .ad_status import money, of
from .ad_steps import ENOUGH, PEERS, STEPS, STRONG, WEAK, rates
from .ads_data import many, titles

# What speaks for an idea, the best reason first.
EVIDENCE = {
    "own_result": "It builds on what works for you",
    "own_gap": "None of your ads does this yet",
    "research": "Your customers say so",
    "competitor": "Another brand does it",
}
MEASURES = dict(
    stop="How many people watch 3 seconds, of all times it was shown",
    watch="How many watch to the middle, of those who watched 3 seconds",
    click="Click rate",
    result="Cost per result",
)
DAYS = 8  # A week or less is a quick look, on the page too.
# A group gets a hint after what five results cost. One new ad needs more than that:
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
    return f"{rate * 100:.2f}%"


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


def line(brief, ads, rule):
    """When to look at the new ad, and which numbers are good and weak then."""
    step = brief["judge_by"]
    found = dict(
        measure=MEASURES[step], after=f"At least {DAYS} days and {_enough(rule)}."
    )
    if step == "result":
        good, weak, goal = _cost(rule)
        average = money(rule["average"], rule)
        where = f", {goal}." if goal else f". Your average is {average}."
        found["good"] = f"{money(good, rule)} or less{where}"
        found["weak"] = f"{money(weak, rule)} or more, or no result."
    else:
        found.update(_rate(brief, ads, step))
        if rule:
            found["cost"] = f"A result for {money(_cost(rule)[0], rule)} or less."
    if "weak" in found:
        found["between"] = (
            "Wait or test it again. With few results, luck can decide, and also a"
            " little above or below these numbers."
        )
    span = loaded(ads)
    return dict(found, **{"from": span}) if span else found


def _rate(brief, ads, step):
    if step == "watch":  # How long the new video gets is open.
        return dict(good="More than your other videos of about the same length.")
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

    What an earlier version did is no proof for the one the brief names.
    """
    names, found = brief.get("based_on"), {}
    for name in names if isinstance(names, list) else ():
        try:
            ad, version = named(ads, name) if isinstance(name, str) else (None, None)
        except ValueError:
            continue  # The check of the names already says so.
        if version and len(whole(ad)) > 1:
            ad = dict(only(ad, version), version=version["n"])
        if ad:
            found[ad["ad"]] = ad
    return list(found.values())


def _title(ad, ads):
    title = titles(ads)[ad["ad"].partition("-v")[0]]
    return title + (f", version {ad['version']}" if "version" in ad else "")


def faults(brief, ads, rule, brand, guide):
    """What the assistant says about the evidence and the measure has to be true."""
    said, step = [], brief.get("judge_by")
    if step in STEPS[:2] and brief.get("format", "video") != "video":
        said.append(
            f"Only a video can be judged by {step}. Choose judge_by from: click, result."
        )
    if step == "result" and not rule:
        said.append("No result counts or came yet. Choose judge_by from: click.")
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
    if few := rule["quick"]:
        few = "One day is" if few == 1 else f"{few} days are"
        return f"{few} too short to say that an ad works well." + instead
    costs = []
    for ad in _based_on(brief, ads):
        each = total([sums(ad["daily"].values())])["each"]
        cost = f"{money(each, rule)} per result" if each else "no cost per result"
        costs.append(f"{ad['ad']} ({cost})")
    than = "goal" if rule["goal"] else "average"
    return (
        "Base it on an ad that works well. By the numbers, this isn’t one yet:"
        f" {', '.join(costs)}. Your {than} is"
        f" {money(rule['goal'] or rule['average'], rule)}." + instead
    )


def works(brief, ads, rule, brand, guide):
    """What works well and speaks for the brief, in words, or None.

    That is an ad it's based on. If all of them are too early to judge, or about
    average, it can be a group that one of them and the brief are in.
    """
    if brief.get("evidence") != "own_result":
        return None
    based = _based_on(brief, ads)
    rows = [(ad, total([sums(ad["daily"].values())])) for ad in based]
    state = lambda row: (of(row, rule) or {}).get("key")
    cost = lambda row: f"{money(row['each'], rule)} per result."
    good = [(ad, row) for ad, row in rows if state(row) == "good"]
    if good:
        ad, row = max(good, key=lambda pair: Decimal(pair[1]["spend"]))
        return f"{_title(ad, ads)}: {cost(row)}"
    if any(state(row) == "costly" for _, row in rows):
        return None  # What it's based on does badly, so a group is no proof.
    mine = {version["name"] for ad in based for version in ad["versions"]}
    shared = [
        (page["title"], group)
        for page in axes(ads, brand, guide)
        for group in page["groups"]
        if group["value"]
        in {brief.get(f) for f, axis in SHARED.items() if axis == page["key"]}
        and mine & set(group["ads"])
        and state(group) == "good"
    ]
    if not shared:
        return None
    title, group = max(shared, key=lambda pair: Decimal(pair[1]["spend"]))
    count = many(group["count"], "ad")
    return f"{count} with {group['name']} ({title}): {cost(group)}"


def order(brief):
    """What the person chose first, and then the idea with the best reason."""
    place = {key: n for n, key in enumerate(EVIDENCE)}
    status = {"chosen": 0, "suggested": 1, "dropped": 2}
    number = int(brief["id"].split("-")[1])
    return status[brief["status"]], place.get(brief.get("evidence"), len(place)), number
