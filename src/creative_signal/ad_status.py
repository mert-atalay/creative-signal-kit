"""How an ad is doing and which ads moved, each with the rule behind it.

An ad is compared with the other eligible ads in the same view, or with a chosen goal.
ad_patterns.py says what several ads show together. Delivery can affect both.
"""

from decimal import Decimal
from math import isinf

from .ad_days import back, between, changes, did_run, length, loaded, within
from .ad_groups import amount, members, sums, together, total

# Without a number from the person, an ad has to spend what five results cost.
RESULTS = 5
PRIOR_RESULTS = 8  # Assumption: begin each comparison with eight ordinary results.
CLEAR = 0.90
WEEKLY_CLEAR = 0.95
ENOUGH_INFORMATION = 43
MILLION = 1_000_000
FEW = 3  # An ad with one lucky result isn't cheap yet.
NAMES = {
    "good": "Works well",
    "usual": "About average",
    "costly": "Costs more",
    "early": "Too early to say",
    "open": "Not clear yet",
}
NEAR = "Near your goal"  # Instead of about average, if the person has a goal.
SAID = {  # The same inside a sentence.
    "good": "works well",
    "usual": "is about average",
    "costly": "costs more",
    "early": "is too early to judge",
    "open": "isn’t clear yet",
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
    "A result cost at least 20% more or less than before, with at least three results"
    " in each period. The gap is unlikely to be due to luck alone.",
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
    than = "your goal" if goal else "in the other ads"
    cheap = "your goal or less" if goal else f"{cheap} {than}"
    return (
        (
            "cheap",
            "Little spend at a low cost",
            f"A result cost {cheap}, but the ad got less than half of what an ad gets"
            " here on average. An ad that only ran on a part of the days is"
            " measured by those.",
        ),
        (
            "dear",
            "High spend at a high cost",
            "The ad got at least the average spend and clearly costs more."
            f" A result cost {dear} {than}, or none came.",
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
    # Index each parent once. A version must exclude its siblings as well.
    by_ad = {}
    for ad in ads:
        row = sums(ad["daily"].values())
        if not row["known"] or row["unknown"] or row["bare"]:
            continue
        base = ad["ad"].partition("-v")[0]
        old, n = by_ad.get(base, ("0", 0))
        by_ad[base] = [str(int(old) + millionths(row["paid"])), n + row["count"]]
    count = sum(n for _, n in by_ad.values())
    micros = sum(int(value) for value, _ in by_ad.values())
    paid = Decimal(micros) / MILLION
    own = settings.get("minimum")
    # With both limits supplied, a measured zero needs no inferred cost.
    if not paid or (not count and not (own and settings.get("goal"))):
        return None
    average = paid / count if count else None
    enough = average * RESULTS if average is not None else None
    quick, days = 0 if own else quick, len(_loaded(ads))
    return dict(
        average=format(average, ".2f" if average >= 1 else ".6f")
        if average is not None
        else None,
        minimum=own or format(enough, ".0f" if enough >= 10 else ".2f"),
        own=bool(own),
        goal=settings.get("goal"),
        results=RESULTS,
        quick=quick,
        loaded=days if 0 < quick < days else 0,  # Most of them have no results.
        currency=settings.get("currency", ""),
        ads=len(by_ad),
        basis=dict(paid=str(micros), count=count, by_ad=by_ad),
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


def millionths(value):
    """Money inputs have at most six decimal places."""
    return int(Decimal(value) * MILLION)


def reference(rule, ad_id):
    """Exact spend and result count behind this ad's comparison."""
    if rule["goal"]:
        return millionths(rule["goal"]), 1
    base = ad_id.partition("-v")[0]
    pool = rule["basis"]
    own, n = pool["by_ad"].get(base, ("0", 0))
    return int(pool["paid"]) - int(own), pool["count"] - n


def chance(paid, results, spend, count=None, times=1):
    """Chance of beating times the peer cost, or a fixed cost if count is None.

    Start at the cut with unit mass. A ratio of the two tails cancels that
    arbitrary scale. Use the same operation order as ads_numbers.js.
    """
    fixed = count is None
    m = (float(paid * (1 if fixed else count)) / float(spend) + PRIOR_RESULTS) / times
    top = results + PRIOR_RESULTS - 1
    n = top + (count or 0)
    low = term = 1.0
    for j in range(top, 0, -1):
        term *= j / m if fixed else j / (n - j + 1) * count / m
        low += term
        if isinf(low):
            return 1.0
        if term < low * 1e-18:
            break
    high, term, j = 0.0, 1.0, top
    while fixed or j < n:
        term *= m / (j + 1) if fixed else (n - j) / (j + 1) * m / count
        high += term
        if isinf(high):
            return 0.0
        if term < high * 1e-18:
            break
        j += 1
    return 1.0 / (1.0 + high / low)


def ad_verdict(paid, results, spend, count=None):
    """Compare exact money ratios. The probability is never rounded for a decision."""
    fixed = count is None
    left, right = paid * (1 if fixed else count), spend * results
    if fixed:
        if results and left <= right:
            key = "good" if chance(paid, results, spend, None, 1.2) >= CLEAR else "open"
        elif not results or 5 * left >= 6 * right:
            key = "costly" if 1 - chance(paid, results, spend) >= CLEAR else "open"
        else:
            key = (
                "usual"
                if paid >= (ENOUGH_INFORMATION - PRIOR_RESULTS) * spend
                else "open"
            )
        return dict(key=key)

    lower = chance(paid, results, spend, count)
    higher = 1 - lower
    key = "open"
    if results and 5 * left <= 4 * right:
        if lower >= CLEAR:
            key = "good"
    elif not results or 5 * left >= 6 * right:
        if higher >= CLEAR:
            key = "costly"
    else:
        # 1 / (1 / (E + K) + 1 / C) >= 43, without division or rounding.
        enough = (left + PRIOR_RESULTS * spend) * (count - ENOUGH_INFORMATION)
        if enough >= ENOUGH_INFORMATION * spend * count or max(lower, higher) >= CLEAR:
            key = "usual"

    side, probability = ("cheaper", lower) if left < right else ("dearer", higher)
    if key == "usual" or left == right or probability < 0.60:
        return dict(key=key, leans=None, in_100=None)
    return dict(key=key, leans=side, in_100=min(99, int(probability * 100)))


def result_price(paid, count, rule):
    """Name a positive cost below the smallest display unit without calling it zero."""
    if 0 < paid < count:
        return "less than " + money("0.000001", rule)
    return money(amount(Decimal(paid) / (MILLION * count)), rule)


def _individual(row, rule, ad_id):
    spend, count = reference(rule, ad_id)
    if not spend or not count:
        return dict(
            key="early",
            name=NAMES["early"],
            why="There is no other ad with results to compare it with.",
        )
    paid, n = millionths(row["paid"]), row["results"]
    goal = rule["goal"]
    status = ad_verdict(paid, n, spend, None if goal else count)
    if n:
        why = f"A result cost {result_price(paid, n, rule)}."
    else:
        expected = (2 * paid * count + spend) // (2 * spend)
        unit = "result" if expected == 1 else "results"
        basis = "your goal" if goal else "the other ads’ cost per result"
        why = f"No result came of it yet. At {basis}, this spend would normally bring about {expected} {unit}."
    if goal:
        why += f" Your goal is {money(goal, rule)}."
        if status["key"] == "open":
            side = "meets" if n and paid <= spend * n else "is over"
            why += f" So far it {side} your goal, but with so few results that can be luck."
    else:
        who = "the other ads you see" if rule["some"] else "your other ads"
        why += f" A result in {who} cost {result_price(spend, count, rule)}."
        if status["key"] == "open":
            if side := status["leans"]:
                why += f" It looks {side}, but that could be luck. The chance it really is {side} is {status['in_100']} in 100."
            else:
                why += " There is no clear difference so far."
    return dict(status, name=_name(status["key"], rule), why=why)


def ad_explain(rule):
    """The basis for the answer of one ad."""
    if not rule:
        return ""
    minimum = money(rule["minimum"], rule)
    if rule["goal"]:
        comparison = (
            f"Compare with your goal of {money(rule['goal'], rule)}. A good ad meets the goal"
            " and is likely to stay below 120% of it. A costly ad is at least 20% over."
        )
    else:
        who = "the other ads you see" if rule["some"] else "your other ads"
        comparison = (
            f"Compare each ad with {who}. A result must cost at least 20% less or more"
            " for a clear win or a high cost."
        )
    return (
        f"The minimum spend is {minimum}. {comparison} A strong or costly result needs at least 90 in 100."
        " A lean is only a reason to watch. This check covers luck alone."
        " Meta chose who saw each ad, so a clear difference cannot tell you why."
    )


def unready(row, rule, *, ignore_minimum=False):
    """Why an ad's numbers can't be judged yet, or nothing if they can."""
    least = 0 if ignore_minimum else Decimal(rule["minimum"])
    if rule["quick"]:
        return f"{few(rule)} too short to say."
    if Decimal(row["exact"]) < least:
        if row["blank"]:
            return "The spend of some days is missing."
        return f"It spent less than {money(rule['minimum'], rule)}."
    if row["results"] is None or row["unknown"]:
        return _open(row)
    if Decimal(row["paid"]) < least:
        paid = money(row["paid"], rule)
        return f"Only {paid} of its spend is from days with a number of results."
    if _partly(row, rule):
        return f"Only {_counted(row['known'], row['days'])}."
    return _open(row) if row["blank"] else ""


def of(row, rule, ad_id, *, ignore_minimum=False):
    """What one ad's own numbers say. Several ads together get a pattern instead."""
    if not rule:
        return None
    if why := unready(row, rule, ignore_minimum=ignore_minimum):
        return dict(key="early", name=NAMES["early"], why=why)
    return _individual(row, rule, ad_id)


def explain(rule):
    """Both rules in words, for an assistant: for one ad and for several together."""
    from .ad_patterns import explain as together_said

    if not rule:
        return ""
    said = f"{ad_explain(rule)} {together_said(rule)}"
    if rule["quick"]:
        said += f" {few(rule)} too short, so nothing gets a verdict yet."
    return said


def _span(many_):
    """The first and the last of these days."""
    days = [day for daily in many_ for day in daily]
    return min(days), max(days)


def _uneven(ads, rule):
    """Ads where what they cost and what they got don't go together."""
    if not rule or rule["quick"]:
        return
    rows = [(ad, total([sums(ad["daily"].values())])) for ad in ads]
    rows = [(ad, row) for ad, row in rows if not row["blank"]]
    spent = [millionths(row["exact"]) for _, row in rows if millionths(row["exact"])]
    if not spent:
        return
    total_spend, number = sum(spent), len(spent)
    days = length(_span(ad["daily"] for ad in ads))
    cheap, dear = [], []
    for ad, row in rows:
        paid = millionths(row["exact"])
        if paid * 2 * number < total_spend:
            ran = {day: row for day, row in ad["daily"].items() if did_run(row)}
            if ran and paid * days * 2 * number >= total_spend * length(_span([ran])):
                continue  # On the days it was on, it got more than that.
            state = of(row, rule, ad["ad"], ignore_minimum=True)
            if state and state["key"] == "good":
                cheap.append(ad)
        elif paid * number >= total_spend:
            state = of(row, rule, ad["ad"])
            if state and state["key"] == "costly":
                dear.append(ad)
    yield from zip(uneven(rule["goal"]), (cheap, dear))


def among(clear, many_):
    """How sure one ad has to be if it's picked as the most striking of so many.

    With a 1 in 10 chance for each, luck names somebody in most accounts of ten. Sharing
    that chance among all of them keeps it at 1 in 10 for the one that gets picked.
    """
    return 1 - (1 - clear) / max(many_, 1)


def stands_out(row, rule, ad_id, many_):
    """If a good or a costly ad would also be clear as the one picked out of so many."""
    paid, results, (spend, count) = millionths(row["paid"]), row["results"], reference(rule, ad_id)
    fixed = bool(rule["goal"])
    dear = not results or paid * (1 if fixed else count) > spend * results
    if fixed:
        sure = chance(paid, results, spend, None, 1 if dear else 1.2)
    else:
        sure = chance(paid, results, spend, count)
    return (1 - sure if dear else sure) >= among(CLEAR, many_)


def _dearer(was, now, clear=WEEKLY_CLEAR):
    """If a result cost a fifth more or less than before, with enough results."""
    if any(row["each"] is None or row["results"] < FEW for row in (was, now)):
        return False
    old, new = millionths(was["paid"]), millionths(now["paid"])
    if not old:
        return False
    left, right = new * was["results"], old * now["results"]
    if 4 * right < 5 * left < 6 * right:
        return False
    lower = chance(new, now["results"], old, was["results"])
    return (lower if left < right else 1 - lower) >= clear


def shifted(was, now, many_):
    """If a change in cost would also be clear as the biggest one of so many ads."""
    return _dearer(was, now, among(WEEKLY_CLEAR, many_))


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
            state = of(row, rule, ad["ad"])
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
    from .ad_patterns import judge

    pairs = together(shown, axis, value, brand, guide, judge(shown, rule))
    mine = started(members(shown, axis, value), rule, span)
    return dict(pairs=pairs, months=mine["months"])
