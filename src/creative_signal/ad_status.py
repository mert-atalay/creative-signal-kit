"""How a group is doing and which ads moved, each with the rule behind it.

A status compares one number, what a result cost, with the average of the same ads. The
ads ran in different places and at different times, so it is a hint and never proof.
"""

from datetime import date
from decimal import Decimal

from .ad_groups import changes, last_days, sums, total

# Without a number from the person, a group has to spend what five results cost.
RESULTS = 5
FEW = 3  # An ad with one lucky result isn't cheap yet.
LESS, MORE = Decimal("0.8"), Decimal("1.2")  # 20% is a difference worth a word.
NAMES = {
    "good": "Works well",
    "usual": "About average",
    "costly": "Costs more",
    "early": "Too early to say",
}
MOVED = (
    ("up", "Spend is growing", "At least 20% more than the week before."),
    ("down", "Spend is dropping", "At least 20% less than the week before."),
    ("new", "New", "They had no spend the week before."),
    ("off", "Stopped", "They ran in the last two weeks and don’t run now."),
)
CHEAP = (
    "cheap",
    "Little spend at a good cost",
    "A result cost at least 20% less than your average, but the ad got less than half"
    " of what an ad gets here on average.",
)
DEAR = (
    "dear",
    "High spend at a high cost",
    "The ad got more spend than your ads get on average. A result cost at least 20%"
    " more than your average, or none came.",
)


def quick_look(days):
    """How many days there are, if that is a week or less. Too few to pick a winner."""
    if not days:
        return 0
    span = date.fromisoformat(max(days)) - date.fromisoformat(min(days))
    return span.days + 1 if span.days < 7 else 0


def _money(value, rule):
    return f"{rule['currency']} {Decimal(value):,.2f}".strip()


def _cost(row):
    """What a result cost before rounding. A click can cost less than a cent."""
    return Decimal(row["spend"]) / row["results"] if row["each"] else None


def rule(ads, settings, quick=0):
    """What a result costs on average and how much spend is enough, or None."""
    rows = [sums(ad["daily"].values()) for ad in ads]
    sure = [r for r in rows if r["known"] and not r["unknown"] and not r["bare"]]
    count = sum(row["count"] for row in sure)
    if not count:
        return None  # Nothing counts as a result, or none came yet.
    average = sum((row["paid"] for row in sure), Decimal(0)) / count
    enough, own = average * RESULTS, settings.get("minimum")
    return dict(
        average=format(average, ".2f" if average >= 1 else ".6f"),
        minimum=own or format(enough, ".0f" if enough >= 10 else ".2f"),
        own=bool(own),
        results=RESULTS,
        quick=0 if own else quick,
        currency=settings.get("currency", ""),
    )


def of(row, rule):
    """The status of a group or an ad: one of four names, and why."""
    if not rule or row.get("value", "").startswith("@"):
        return None
    spend, average = Decimal(row["spend"]), Decimal(rule["average"])
    enough = _money(rule["minimum"], rule)
    if rule["quick"]:
        key, why = "early", f"{rule['quick']} days are too short to say."
        if rule["quick"] == 1:
            why = "One day is too short to say."
    elif spend < Decimal(rule["minimum"]):
        key, why = "early", f"It spent less than {enough}."
    elif row["results"] is None or row["unknown"]:
        key, why = "early", "Some days have no number of results."
    elif row["results"] and not row["each"]:
        key, why = "early", "Some days have no spend."
    elif not row["results"]:
        key, why = "costly", "No result came of it yet."
    else:
        each = _cost(row)
        key = "good" if each <= average * LESS else "usual"
        key = "costly" if each >= average * MORE else key
        why = f"A result cost {_money(row['each'], rule)}. Your average is"
        why += f" {_money(average, rule)}."
    return dict(key=key, name=NAMES[key], why=why)


def explain(rule):
    """The rule in words, for an assistant that tells a person about a group."""
    if not rule:
        return ""
    enough, usual = _money(rule["minimum"], rule), _money(rule["average"], rule)
    why = "The person set that amount."
    if not rule["own"]:
        why = f"That is what {rule['results']} results cost on average."
    said = (
        f"{NAMES['good']}: it spent at least {enough}, and a result cost at least 20%"
        f" less than the average of {usual}. {NAMES['usual']}: within 20% of it."
        f" {NAMES['costly']}: at least 20% more, or no result came. {NAMES['early']}:"
        f" it spent less than {enough}, or a number is missing. {why} It’s a hint, not"
        " proof."
    )
    if rule["quick"]:
        said += f" {rule['quick']} days are too short, so nothing gets a verdict yet."
    return said


def _between(ad, first, last):
    days = [d for key, d in ad["daily"].items() if first <= key <= last]
    return total([sums(days)])


def _uneven(ads, rule):
    """Ads where what they cost and what they got don't go together."""
    rows = [(ad, total([sums(ad["daily"].values())])) for ad in ads]
    rows = [(ad, row) for ad, row in rows if Decimal(row["spend"])]
    if not rows or not rule or rule["quick"]:
        return
    usual = sum(Decimal(row["spend"]) for _, row in rows) / len(rows)
    average = Decimal(rule["average"])
    cheap, dear = [], []
    for ad, row in rows:
        spend, each = Decimal(row["spend"]), _cost(row)
        if each and row["results"] >= FEW and each <= average * LESS:
            if spend < usual / 2:
                cheap.append(ad)
        none = row["results"] == 0 and not row["unknown"]
        if spend >= max(usual, Decimal(rule["minimum"])):
            if none or (each and each >= average * MORE):
                dear.append(ad)
    yield CHEAP, cheap
    yield DEAR, dear


def moved(ads, rule):
    """Lists of ads that changed, and of ads whose cost and spend don't fit."""
    lists, now, before = [], None, None
    if found := changes(ads):
        now, before = last_days(ads, 7), last_days(ads, 7, skip=7)
        ran = lambda ad: Decimal(_between(ad, before[0], now[1])["spend"])
        for key, title, about in MOVED:
            rows = [
                ad
                for ad in ads
                if found.get(ad["ad"], {}).get("kind") == key and ran(ad)
            ]
            rows = [
                dict(ad=ad["ad"], before=_between(ad, *before), now=_between(ad, *now))
                for ad in rows
            ]
            rows.sort(
                key=lambda r: (
                    -abs(Decimal(r["now"]["spend"]) - Decimal(r["before"]["spend"]))
                )
            )
            lists.append(dict(key=key, title=title, about=about, ads=rows))
    for (key, title, about), rows in _uneven(ads, rule):
        rows.sort(key=lambda ad: -sums(ad["daily"].values())["spend"])
        rows = [dict(ad=ad["ad"]) for ad in rows]
        lists.append(dict(key=key, title=title, about=about, ads=rows))
    return dict(now=now, before=before, lists=[row for row in lists if row["ads"]])
