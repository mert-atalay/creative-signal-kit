"""How a group is doing and which ads moved, each with the rule behind it.

A status compares one number, what a result cost, with the average of the same ads. The
ads ran in different places and at different times, so it is a hint and never proof.
"""

from decimal import Decimal

from .ad_days import LESS, MORE, back, between, changes, did_run, length, loaded, within
from .ad_groups import members, sums, together, total

# Without a number from the person, a group has to spend what five results cost.
RESULTS = 5
FEW = 3  # An ad with one lucky result isn't cheap yet.
NAMES = {
    "good": "Works well",
    "usual": "About average",
    "costly": "Costs more",
    "early": "Too early to say",
}
NEAR = "Near your goal"  # Instead of about average, if the person has a goal.
SAID = {  # The same inside a sentence.
    "good": "works well",
    "usual": "is about average",
    "costly": "costs more",
    "early": "is too early to judge",
}
MOVED = (
    ("up", "Spend is growing", "At least 20% more than in the days before."),
    ("down", "Spend is dropping", "At least 20% less than in the days before."),
    ("new", "New", "Their first day with spend is one of these days."),
    ("off", "Stopped", "They ran in these days or right before, and don’t run now."),
)
COST = (
    "cost",
    "The cost changed",
    "A result cost at least 20% more or less than in the days before. With few results,"
    " luck alone can do that.",
)


WEEK = 7  # So many days are too few to pick a winner.


def quick_look(ads):
    """How many days have the result that counts, if that is a week or less.

    Days without a number of results have spend, but nothing to compare. If no day has
    one, all of them count. Days in between that nobody loaded never do.
    """
    count = len(_measured(ads) or _loaded(ads))
    return count if count <= WEEK else 0


def _loaded(ads):
    return {key for ad in ads for key in ad["daily"]}


def _measured(ads):
    rows = (row for ad in ads for row in ad["daily"].items())
    return {key for key, day in rows if day["leads"] is not None}


def few(rule):
    """Why nothing can be judged yet: one sentence without its last words."""
    count, loaded = rule["quick"], rule["loaded"]
    if loaded:
        return f"Only {_counted(count, loaded)}. That is"
    return "One day is" if count == 1 else f"{count} days are"


def _counted(some, days):
    return f"{some} of {days} days {'has' if some == 1 else 'have'} a number of results"


def no_average(ads):
    """Why there is no average, if it isn't for the days in `blocked`.

    `days` are the ad days without a number of results. Nobody knows if one came then.
    """
    rows = [sums(ad["daily"].values()) for ad in ads]
    days = sum(row["unknown"] for row in rows)
    came = any(row["count"] for row in rows)
    return dict(key="free" if came else "unknown" if days else "none", days=days)


def no_status(ads):
    """The same in a sentence."""
    found = no_average(ads)
    if blocked(ads):
        why = "every ad with results has a day with no number of results or no spend"
    elif found["key"] == "free":
        why = "the results cost nothing"
    elif found["key"] == "unknown":
        have = "ad day has" if found["days"] == 1 else "ad days have"
        why = f"{found['days']:,} {have} no number of results"
    else:
        why = "no result counts or none came"
    return f"There is no status yet, because {why}."


def blocked(ads):
    """Why no ad has a cost although results came, or None if that isn't so.

    One day without a number takes an ad out of the average. `days` are these days, and
    `span` is the longest part before or after them that does give an average.
    """
    rows = [(ad, sums(ad["daily"].values())) for ad in ads]
    if not any(row["count"] for _, row in rows) or rule(ads, {}):
        return None
    bad = lambda day: (
        day.get("unknown") or (day["leads"] is not None and day["spend"] is None)
    )
    days = sorted(
        {
            key
            for ad, row in rows
            for key, day in ad["daily"].items()
            if row["count"] and bad(day)
        }
    )
    if not days:
        return None  # The results were free.
    first, last = loaded(ads)
    parts = []
    for span in ([first, back(days[0], 1)], [back(days[-1], -1), last]):
        some = within(ads, *span) if span[0] <= span[1] else []
        if rule(some, {}) and not quick_look(some):
            parts.append(span)
    return dict(days=days, span=max(parts, key=length, default=None))


def money(value, rule):
    """An amount in the currency of the ads. Less than a cent isn't nothing."""
    value = Decimal(value)
    text = f"{value:,.2f}"
    if 0 < value < Decimal("0.01"):
        text = f"{value:.6f}".rstrip("0")
    return f"{rule['currency']} {text}".strip()


def cents(value):
    """A cost for a reply, without the endless digits of a division."""
    return value and money(value, dict(currency="")).replace(",", "")


def uneven(goal=None):
    """The two lists of ads where cost and spend don't fit, with what they mean."""
    cheap, dear = "at least 20% less than", "at least 20% more than"
    than = "your goal" if goal else "the average"
    cheap = "your goal or less" if goal else f"{cheap} {than}"
    return (
        (
            "cheap",
            "Little spend at a low cost",
            f"A result cost {cheap}, but the ad got less than half of what an ad gets"
            " here on average.",
        ),
        (
            "dear",
            "High spend at a high cost",
            "The ad got more spend than an ad gets here on average. A result cost"
            f" {dear} {than}, or none came.",
        ),
    )


def _cost(row):
    """What a result cost before rounding. A click can cost less than a cent."""
    return Decimal(row["paid"]) / row["results"] if row["each"] else None


def _met(row, rule):
    """If a result cost the person's goal or less. Without one, their average counts."""
    if not row["each"]:
        return False
    if rule["goal"]:
        return _cost(row) <= Decimal(rule["goal"])
    average = Decimal(rule["average"])  # Rounded, so the cost is rounded the same way.
    return _cost(row).quantize(average) <= average


def rule(ads, settings, quick=0, *, some=False):
    """What a result costs on average and how much spend is enough, or None.

    `some` says that a person picked these ads out of more, such as one campaign.
    """
    rows = [sums(ad["daily"].values()) for ad in ads]
    sure = [r for r in rows if r["known"] and not r["unknown"] and not r["bare"]]
    count = sum(row["count"] for row in sure)
    paid = sum((row["paid"] for row in sure), Decimal(0))
    if not count or not paid:
        return None  # Nothing counts as a result, none came yet, or it cost nothing.
    average = paid / count
    enough, own = average * RESULTS, settings.get("minimum")
    quick, days = 0 if own else quick, len(_loaded(ads))
    return dict(
        average=format(average, ".2f" if average >= 1 else ".6f"),
        minimum=own or format(enough, ".0f" if enough >= 10 else ".2f"),
        own=bool(own),
        goal=settings.get("goal"),
        results=RESULTS,
        quick=quick,
        loaded=days if 0 < quick < days else 0,  # Most of them have no results.
        currency=settings.get("currency", ""),
        ads=len(sure),
        some=some,
    )


def whose(rule):
    """Which ads make up the average, in words."""
    many = "this ad" if rule["ads"] == 1 else f"these {rule['ads']} ads"
    return f"the average of {many}" if rule["some"] else "your average"


def _name(key, rule, names=NAMES, near=NEAR):
    return near if key == "usual" and rule["goal"] else names[key]


def verdict(key, rule):
    """A verdict inside a sentence. It names the goal wherever its status does."""
    return _name(key, rule, SAID, "is near your goal")


def _partly(row, rule):
    """If a few days have results and the others of the same ads don't."""
    return not rule["own"] and row["known"] < row["days"] and row["longest"] <= WEEK


def _open(row):
    """Which numbers are missing. The spend and the results each say so on their own."""
    said = ["The spend of some days is missing."] if row["blank"] else []
    if row["results"] is None or row["unknown"]:
        said.append("Some days have no number of results.")
    return " ".join(said)


def of(row, rule):
    """The status of a group or an ad: one of four names, and why."""
    if not rule or row.get("value", "").startswith("@"):
        return None
    spend, average = Decimal(row["spend"]), Decimal(rule["average"])
    enough = money(rule["minimum"], rule)
    if rule["quick"]:
        key, why = "early", f"{few(rule)} too short to say."
    elif spend < Decimal(rule["minimum"]):
        key, why = "early", f"It spent less than {enough}."
        if row["blank"]:
            why = "The spend of some days is missing."
    elif row["results"] is None or row["unknown"]:
        key, why = "early", _open(row)
    elif Decimal(row["paid"]) < Decimal(rule["minimum"]):
        key, why = "early", f"Only {money(row['paid'], rule)} of its spend is from days"
        why += " with a number of results."
    elif _partly(row, rule):
        key, why = "early", f"Only {_counted(row['known'], row['days'])}."
    elif row["results"] and not row["each"]:
        key, why = "early", _open(row)
    elif not row["results"]:
        key, why = "costly", "No result came of it yet."
    elif rule["ads"] == 1 and not rule["goal"]:
        key, why = "early", "There is no other ad with results to compare it with."
    else:
        each, goal = _cost(row), rule["goal"]
        aim = Decimal(goal) if goal else average
        good = each <= aim if goal else each <= average * LESS
        key = "costly" if each >= aim * MORE else "good" if good else "usual"
        than = "your goal" if goal else whose(rule)
        why = f"A result cost {money(row['each'], rule)}."
        why += f" {than[0].upper()}{than[1:]} is {money(aim, rule)}."
    return dict(key=key, name=_name(key, rule), why=why)


def explain(rule):
    """The rule in words, for an assistant that tells a person about a group."""
    if not rule:
        return ""
    enough, usual = money(rule["minimum"], rule), money(rule["average"], rule)
    why = "The person set that amount."
    if not rule["own"]:
        why = f"That is what {rule['results']} results cost on average."
    good = f"at least 20% less than {whose(rule)} of {usual}"
    middle = f"{NAMES['usual']}: within 20% of it."
    if rule["goal"]:
        good = f"the person’s goal of {money(rule['goal'], rule)} or less"
        middle = f"{NEAR}: up to 20% more."
    said = (
        f"{NAMES['good']}: it spent at least {enough}, and a result cost {good}."
        f" {middle} {NAMES['costly']}: at least 20% more, or no result came."
        f" {NAMES['early']}: it spent less than {enough}, or a number is missing."
        f" {why} It’s a hint, not proof."
    )
    if rule["quick"]:
        said += f" {few(rule)} too short, so nothing gets a verdict yet."
    return said


def _uneven(ads, rule):
    """Ads where what they cost and what they got don't go together."""
    rows = [(ad, total([sums(ad["daily"].values())])) for ad in ads]
    rows = [(ad, row) for ad, row in rows if Decimal(row["spend"]) and not row["blank"]]
    if not rows or not rule or rule["quick"]:
        return
    usual = sum(Decimal(row["spend"]) for _, row in rows) / len(rows)
    aim = Decimal(rule["goal"] or rule["average"])
    low = aim if rule["goal"] else aim * LESS
    cheap, dear = [], []
    for ad, row in rows:
        if _partly(row, rule):
            continue
        spend, each = Decimal(row["spend"]), _cost(row)
        if each is not None and row["results"] >= FEW and each <= low:
            if spend < usual / 2:
                cheap.append(ad)
        none = row["results"] == 0 and not row["unknown"]
        if spend >= usual and Decimal(row["paid"]) >= Decimal(rule["minimum"]):
            if none or (each is not None and each >= aim * MORE):
                dear.append(ad)
    yield from zip(uneven(rule["goal"]), (cheap, dear))


def _dearer(was, now):
    """If a result cost a fifth more or less than before, with enough results."""
    if any(row["each"] is None or row["results"] < FEW for row in (was, now)):
        return False
    old, new = (
        Decimal(one["paid"]) * other["results"]
        for one, other in ((was, now), (now, was))
    )
    return bool(old) and (new >= old * MORE or new <= old * LESS)


def moved(ads, rule, two, shown=None):
    """Lists of ads that changed, and of ads whose cost and spend don't fit.

    `two` holds the days to compare, from ad_days.periods. `shown` holds the ads with
    only the chosen days. Without it, all days count.
    """
    lists = []
    if found := changes(ads, two):
        now, before = two
        ran = lambda ad: Decimal(between(ad, before[0], now[1])["spend"])
        for key, title, about in MOVED:
            rows = [
                dict(ad=ad["ad"], before=between(ad, *before), now=between(ad, *now))
                for ad in ads
                if found.get(ad["ad"], {}).get("kind") == key and ran(ad)
            ]
            gap = lambda r: Decimal(r["now"]["spend"]) - Decimal(r["before"]["spend"])
            rows.sort(key=lambda r: -abs(gap(r)))
            lists.append(dict(key=key, title=title, about=about, ads=rows))
        rows = [
            dict(ad=ad["ad"], before=between(ad, *before), now=between(ad, *now))
            for ad in ads
        ]
        rows = [row for row in rows if _dearer(row["before"], row["now"])]
        rows.sort(key=lambda r: -Decimal(r["now"]["spend"]))
        key, title, about = COST
        lists.append(dict(key=key, title=title, about=about, ads=rows))
    for (key, title, about), rows in _uneven(ads if shown is None else shown, rule):
        rows.sort(key=lambda ad: -sums(ad["daily"].values())["spend"])
        rows = [dict(ad=ad["ad"]) for ad in rows]
        lists.append(dict(key=key, title=title, about=about, ads=rows))
    now, before = two or (None, None)
    return dict(now=now, before=before, lists=[row for row in lists if row["ads"]])


def started(shown, rule, span):
    """The new ads week by week, and how far each one got in the chosen days.

    `unsure` holds the ads whose first day the loaded files leave open.
    """
    found, unsure = [], []
    for ad in shown:
        if not ad["began"] and any(did_run(day) for day in ad["daily"].values()):
            unsure.append(ad["ad"])
        if ad["began"] and ad["began"] >= span[0]:
            row = total([sums(ad["daily"].values())])
            state = of(row, rule)
            enough = bool(state) and state["key"] != "early"
            good = enough and _met(row, rule)
            row.update(ad=ad["ad"], began=ad["began"], status=state)
            found.append(dict(row, enough=enough, good=good))
    found.sort(key=lambda row: Decimal(row["spend"]), reverse=True)
    found.sort(key=lambda row: row["began"], reverse=True)
    count = lambda parts: [_fresh(found, *part) for part in parts]
    weeks, months = count(_weeks(span)), count(_months(span))
    return dict(weeks=weeks, months=months, ads=found, unsure=unsure)


def _fresh(found, first, last):
    """What started from the first to the last day, and how far it got since."""
    new = [row for row in found if first <= row["began"] <= last]
    names = lambda key: [row["ad"] for row in new if row[key]]
    return dict(
        first=first,
        last=last,
        days=length([first, last]),
        ads=names("ad"),
        enough=names("enough"),
        good=names("good"),
    )


def _weeks(span):
    """Counted back from the last day, so the newest week is a whole one."""
    rows, last = [], span and span[1]
    while span and last >= span[0]:
        rows.append((max(span[0], back(last, 6)), last))
        last = back(last, 7)
    return rows[::-1]


def _months(span):
    """The months of the calendar. The first and the last one can be cut off."""
    rows, last = [], span and span[1]
    while span and last >= span[0]:
        start = last[:8] + "01"
        rows.append((max(span[0], start), last))
        last = back(start, 1)
    return rows[::-1]


def detail(shown, axis, value, rule, span, brand, guide):
    """One group: what else its ads have, how that did, and what started in it."""
    pairs = {
        other: [dict(row, status=of(row, rule)) for row in rows]
        for other, rows in together(shown, axis, value, brand, guide).items()
    }
    mine = started(members(shown, axis, value), rule, span)
    return dict(pairs=pairs, months=mine["months"])
