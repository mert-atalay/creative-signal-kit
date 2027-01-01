"""The days and ads someone looks at, the days right before them, and what changed.

ads_numbers.js does the same for the page. tests/test_same_numbers.py compares the two.
"""

import re
from datetime import date, timedelta
from decimal import Decimal

from .ad_groups import candidates, open_days, sums, total, whole
from .review import check

LESS, MORE = Decimal("0.8"), Decimal("1.2")  # 20% is a difference worth a word.
HOLE = 3  # So many days without a row from any ad. A weekend off is shorter.
RESTED = 28  # An ad can wait this many days between the day it's made and its first.


def loaded(ads):
    """The first and last day with results of any ad, or None."""
    days = [day for ad in ads for day in ad["daily"]]
    return [min(days), max(days)] if days else None


def holes(ads):
    """Days in between that nobody loaded, as first and last day of each gap.

    Nobody can tell them from days when no ad ran. Either way, they can't be compared.
    """
    there = sorted({date.fromisoformat(day) for ad in ads for day in ad["daily"]})
    return [
        [(one + timedelta(1)).isoformat(), (other - timedelta(1)).isoformat()]
        for one, other in zip(there, there[1:])
        if (other - one).days > HOLE
    ]


def length(span):
    """How many days there are from the first to the last."""
    first, last = map(date.fromisoformat, span)
    return (last - first).days + 1


def back(day, count):
    """The day so many days earlier."""
    return (date.fromisoformat(day) - timedelta(count)).isoformat()


def fitting(ads, *, campaign=None, kind=None, running=None):
    """The ads that fit every answer. An answer nobody gave leaves nothing out.

    An ad can change from a picture to a video. Then only the days of that kind stay.
    """
    ads = [
        ad
        for ad in ads
        if campaign in (None, ad["campaign"]) and running in (None, ad["running"])
    ]
    return ads if kind is None else list(filter(None, (_of(ad, kind) for ad in ads)))


def _of(ad, kind):
    """An ad with only its days as one kind, or None if it never was that."""
    fits = lambda version: version["format"] == kind
    versions, daily = list(filter(fits, ad["versions"])), part(ad, fits)
    now = versions and versions[-1] is ad["versions"][-1]
    return _with(ad, daily, versions) if daily or now else None


def _with(ad, daily, versions):
    """The same ad with fewer days. What it was then can differ from what it is now."""
    last = versions[-1] if versions else ad["versions"][-1]
    more = dict(kind=last["format"], ms=last.get("ms", ad.get("ms")))
    return dict(ad, daily=daily, versions=versions or [last], whole=whole(ad), **more)


def running_as(ad):
    """The version that runs now, if the ad does."""
    return whole(ad)[-1]


def part(ad, fits):
    """The days when every version that may have run fits."""
    ran = candidates(ad)
    return {
        key: day
        for key, day in ad["daily"].items()
        if ran[key] and all(map(fits, ran[key]))
    }


def only(ad, version):
    """One version of an ad with its own days, under a name of its own."""
    daily = {key: ad["daily"][key] for key in version["on"] if key in ad["daily"]}
    name = f"{ad['ad']}-v{version['n']}"
    return dict(_with(ad, daily, [version]), ad=name, whole=[version])


def kit_names(ads):
    """What the kit calls each ad and each of its versions."""
    for ad in ads:
        yield ad["ad"]
        yield from (f"{ad['ad']}-v{version['n']}" for version in whole(ad))


def named(ads, name):
    """The ad and the version somebody means with a name such as ad-001-v2.

    The kit calls a whole ad ad-001, and that isn't only its first version.
    """
    found = re.fullmatch(r"(ad-\d+)(?:-v(\d+))?", name.strip().casefold())
    ad = found and next((ad for ad in ads if ad["ad"] == found[1]), None)
    if not ad or not found[2]:
        return ad, None
    versions = {str(version["n"]): version for version in whole(ad)}
    there = ", ".join(f"{ad['ad']}-v{n}" for n in versions)
    check(
        found[2] in versions,
        f"There is no {name.strip()}. The versions of this ad are: {there}.",
    )
    return ad, versions[found[2]]


def unsorted(ads, kind, first=None, last=None):
    """Days of these ads that may belong to one kind or to another, or None."""
    days = []
    for ad in ads:
        fits = lambda version: version["format"] == kind
        if any(map(fits, whole(ad))):
            sure, other = part(ad, fits), part(ad, lambda version: not fits(version))
            days += [
                day
                for key, day in ad["daily"].items()
                if key not in sure
                and key not in other
                and (first is None or first <= key <= last)
            ]
    return open_days(days) if days else None


def did_run(day):
    """If people saw the ad that day. An empty cell can hide that they did."""
    if day["spend"] is None or day["impressions"] is None:
        return True
    return bool(Decimal(day["spend"]) or day["impressions"])


def began(daily, since, created=""):
    """The first day with spend of a new ad, or None if it may have started earlier.

    `since` is the first day of the files that had this ad. If it ran that day already,
    only the day it was made can tell that it's new. An empty cell proves no start. Before
    the first day with spend it can hide one, unless the ad wasn't made yet or nobody saw
    it that day.
    """
    keys = sorted(daily)
    first = next((key for key in keys if Decimal(daily[key]["spend"] or 0)), None)
    open_ = lambda day: day["spend"] is None and day["impressions"] != 0
    hidden = any(open_(daily[key]) for key in keys if created <= key < (first or ""))
    if not first or hidden:
        return None
    if created and created >= since:
        return first
    # An ad made long before it ran was most likely switched on again.
    again = created and back(first, RESTED) > created
    return first if first > since and not again else None


def within(ads, first, last):
    """The ads that ran from the first to the last day, with only those days."""
    found = []
    for ad in ads:
        daily = {key: day for key, day in ad["daily"].items() if first <= key <= last}
        if not any(map(did_run, daily.values())):
            continue
        versions = []
        for version in ad["versions"]:
            on = [key for key in version["on"] if key in daily]
            row = dict(version, on=on, days=len(on), sums=sums(daily[k] for k in on))
            versions.append(row)
        # On the day of a change nobody knows which one ran. Then the newest stands in.
        ran = [v for v in versions if any(did_run(daily[key]) for key in v["on"])]
        found.append(_with(ad, daily, ran or versions[-1:]))
    return found


def periods(span, first=None, last=None, *, missing=()):
    """The chosen days and as many right before them, or None if those aren't loaded.

    Without a choice, it's the last seven days and the seven before them. `missing`
    holds the days in between that aren't there, from holes.
    """
    if not span:
        return None
    last = last or span[1]
    first = first or back(last, 6)
    before = [back(first, length([first, last])), back(first, 1)]
    if before[0] < span[0] or any(a <= last and b >= before[0] for a, b in missing):
        return None
    return [[first, last], before]


def over_time(ads, span=None):
    """Each day, or weeks counted back from the last day if there are many."""
    if not (span := span or loaded(ads)):
        return dict(by="day", rows=[])
    step, rows, end = 1 if length(span) <= 14 else 7, [], span[1]
    while end >= span[0]:
        start = max(span[0], back(end, step - 1))
        inside = [
            day for ad in ads for key, day in ad["daily"].items() if start <= key <= end
        ]
        there = {key for ad in ads for key in ad["daily"] if start <= key <= end}
        row = dict(first=start, last=end, days=length([start, end]), there=len(there))
        rows.append(total([sums(inside)]) | row)
        end = back(start, 1)
    return dict(by="day" if step == 1 else "week", rows=rows[::-1])


def between(ad, first, last):
    """What an ad did from the first to the last day, on one line."""
    return total([sums(d for key, d in ad["daily"].items() if first <= key <= last)])


def _days_on(ad, span):
    """On how many of these days people could see the ad."""
    here = (row for day, row in ad["daily"].items() if span[0] <= day <= span[1])
    return sum(Decimal(row["spend"] or 0) > 0 or did_run(row) for row in here)


def changes(ads, two):
    """How each ad's spend moved from the days before to the chosen ones.

    A day without a number for spend leaves that open. So does an ad that began after the
    first of the days before, or got more only because it was on for more days.
    """
    found = {}
    for ad in ads if two else ():
        spend = {k: Decimal(d["spend"] or 0) for k, d in ad["daily"].items()}
        blank = any(
            d["spend"] is None and two[1][0] <= k <= two[0][1]
            for k, d in ad["daily"].items()
        )
        new, old = (
            sum(value for key, value in spend.items() if first <= key <= last)
            for first, last in two
        )
        if ad["running"] is False:  # Without a status, nobody knows.
            found[ad["ad"]] = dict(kind="off")
        elif new and ad["began"] and ad["began"] >= two[0][0]:
            found[ad["ad"]] = dict(kind="new")
        elif old and not blank and (ad["began"] or "") <= two[1][0]:
            kind = "up" if new >= old * MORE else "down" if new <= old * LESS else ""
            on, before = (_days_on(ad, span) for span in two)
            if kind == "up" and (before * 2 < on or new * before < old * on * MORE):
                continue  # One day says little about a week.
            change = float((new / old - 1).quantize(Decimal("1e-12")))
            found[ad["ad"]] = dict(kind=kind or "steady", spend=change)
    return found
