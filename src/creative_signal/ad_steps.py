"""Where an ad loses people: they stop, click and then do what you count.

Each step of an ad stands next to the same step of the person's other ads, so there is
no outside number here. It names a place to look first and never the cause.

How far a video was played isn't a step. Meta counts plays at a few points, and someone
who jumps ahead counts at the later one only. So the plays at one point are no part of
the plays at another one, and nobody knows from them who left.
ads_numbers.js does the same for the page. tests/test_same_numbers.py compares the two.
"""

from statistics import median

from .ad_days import only, part
from .ad_groups import candidates, page_of, whole

STEPS = ("stop", "click", "result")
PEERS = 3  # So many other ads have to be there before anything is usual.
# What another ad needs in a step to be a measure: views or clicks.
ENOUGH = dict(stop=1000, click=1000, result=50)
WEAK, STRONG = 0.8, 1.2
EXPECT = 25  # With fewer to expect, luck hides everything but a big gap.
SAID = dict(
    stop=dict(
        title="First 3 seconds", about="watched 3 seconds, of all times it was shown"
    ),
    click=dict(title="Click", about="went to your page, of all times it was shown"),
    result=dict(title="Result", about="did what you count, of those who clicked"),
)
STATES = dict(
    weak="Lower than usual",
    strong="Better than usual",
    usual="As usual",
    early="Too early to say",
    few="Too few ads to compare",
    none="Nothing to compare with",
    open="A number is missing",
)
CHANGES = dict(
    stop="Change the first 3 seconds and keep the rest. Start with something else, such"
    " as the finished result, a person, or the question itself.",
    result="People click, and then they don’t go on. Look at the page first. Does it"
    " open fast? Does it show at once what the ad says? If it does, the ad may bring"
    " people who expect something else.",
    promise="People click, and then they don’t go on. Your other ads lead to the same"
    " page, and there people do go on. So look first at what this ad promises, and if"
    " the page says the same.",
)
CLICK = dict(
    video="People see it, and they don’t click. Say clearly what they get and what to do"
    " next, in the video, the headline and the button.",
    image="People see it, and they don’t click. Try another picture or another headline"
    " first.",
)


def change(step, kind, page_works=False):
    """What to change if this step is the weakest one."""
    if page_works:
        return CHANGES["promise"]
    if step == "click":
        return CLICK["video" if kind == "video" else "image"]
    return CHANGES[step]


def counts(daily):
    """For each step, how many were left and how many there were before it.

    A day counts for a step only if both of its numbers are there.
    """
    found = {key: [0, 0] for key in STEPS}
    hidden = set()
    for day in daily.values():
        plays = _paired_plays(day)
        if day["clicks"] is None or day["impressions"] is None:
            hidden.add("click")
        if day.get("unknown") or day["clicks"] is None:
            hidden.add("result")
        for key, got, base in (
            ("stop", plays, day["impressions"]),
            ("click", day["clicks"], day["impressions"]),
            ("result", day["leads"], day["clicks"]),
        ):
            if got is not None and base is not None:
                found[key][0] += got
                found[key][1] += base
    return found, hidden


def _paired_plays(day):
    """A play count is still reportable when it cannot be a share of impressions."""
    plays = (day.get("video") or [None])[0]
    shown = day["impressions"]
    return plays if plays is not None and shown is not None and plays <= shown else None


def _kind(ad):
    """The kind of the version these days end with."""
    return ad["versions"][-1]["format"]


def _as(ad, kind):
    """The numbers of an ad from the days when it was of this kind.

    An ad can change from a picture to a video. Then each number stays with its kind.
    """
    return counts(part(ad, lambda version: version["format"] == kind))


def _steps_of(kind):
    """The steps that such an ad can have, before looking at its numbers."""
    return STEPS if kind == "video" else STEPS[1:]


def _state(got, base, usual):
    expected = base * usual
    gap = got - expected
    # Chance alone makes a gap of twice the square root in about 1 of 20 cases.
    clear = gap * gap >= 4 * expected
    if clear and got <= WEAK * expected:
        return "weak"
    if clear and got >= STRONG * expected:
        return "strong"
    return "usual" if expected >= EXPECT else "early"


def rates(ads, step, kind, goal):
    """The rate of a step for each ad of one kind with one goal and enough numbers."""
    rates = []
    for ad in ads if goal else ():
        if ad["goal"] != goal:
            continue
        numbers, hidden = _as(ad, kind)
        got, base = numbers[step]
        if base >= ENOUGH[step] and step not in hidden:
            rates.append(got / base)
    return rates


def steps(ads, name):
    """The steps of one ad next to the others with the same goal and of the same kind."""
    ad = next((one for one in ads if one["ad"] == name), None)
    if not ad:
        return None
    kind = _kind(ad)
    mine, hidden = _as(ad, kind)
    alike = [
        (one, *_as(one, kind))
        for one in ads
        if one is not ad and one["goal"] == ad["goal"] != ""
    ]
    rows = []
    for key in _steps_of(kind):
        got, base = mine[key]
        if not base:
            continue
        rates = [
            theirs[key][0] / theirs[key][1]
            for one, theirs, open_ in alike
            if theirs[key][1] >= ENOUGH[key] and key not in open_
        ]
        usual = median(rates) if len(rates) >= PEERS else None
        open_ = key in hidden
        state = "open" if open_ else "few" if usual is None else ""
        if not state:
            state = _state(got, base, usual) if usual else "none"
        rows.append(
            dict(
                key=key,
                got=got,
                base=base,
                rate=None if open_ else got / base,
                usual=usual,
                others=len(rates),
                state=state,
            )
        )
    weak = [row for row in rows if row["state"] == "weak"]
    first = min(weak, key=lambda row: row["rate"] / row["usual"], default=None)
    return dict(
        steps=rows,
        first=first and first["key"],
        page_works=bool(first) and first["key"] == "result" and _works(ad, alike, kind),
        **_watched(ad),
    )


def advice(ads, name, kind=None, over=False):
    """The steps of the version that advice about an ad can be for.

    Nobody can change a version that is gone. So the numbers of an ad that changed are
    the ones of its newest version, also if they are too few to say anything. Only a look
    back has an earlier version: days that end before the newest one ran, which `over`
    allows, or a `kind` that the ad had before. `past` says so.
    """
    ad = next((one for one in ads if one["ad"] == name), None)
    if not ad:
        return None
    if len(whole(ad)) < 2:
        return steps(ads, name) | dict(version=None, past=False)
    fits = [v for v in whole(ad) if kind in (None, v["format"])] or whole(ad)
    version = fits[-1]
    if over:
        there = [v["n"] for some in candidates(ad).values() for v in some]
        version = next((v for v in fits[::-1] if v["n"] in there), version)
    mine = only(ad, version)
    found = steps([mine if one is ad else one for one in ads], mine["ad"])
    past = version["n"] != whole(ad)[-1]["n"]
    return found | dict(version=version["n"], past=past)


def _works(ad, alike, kind):
    """If people do go on from this ad's page after two other ads or more.

    Then the page is hardly why they leave after this one.
    """
    page = page_of(ad["versions"][-1])
    there = lambda version: version["format"] == kind and page_of(version) == page
    here, everywhere = [], []
    for one, theirs, open_ in alike:
        got, base = theirs["result"]
        if base >= ENOUGH["result"] and "result" not in open_:
            everywhere.append(got / base)
        if not page:
            continue
        found, open_ = counts(part(one, there))
        if "result" not in open_ and found["result"][1] >= ENOUGH["result"]:
            here.append(found["result"][0] / found["result"][1])
    return len(here) >= 2 and median(here) > WEAK * median(everywhere)


def _watched(ad):
    """Views, 3-second plays, and plays to a quarter, half, three quarters and the end.

    Each is a count of its own. One can be higher than the one before it.
    Keep the dates behind each count. A missing count never hides another.
    """
    if _kind(ad) != "video":
        return dict(watched=None)
    daily = part(ad, lambda version: version["format"] == "video")
    totals, dates, paired = [0] * 6, [[] for _ in range(6)], []
    for date, day in sorted(daily.items()):
        if _paired_plays(day) is not None:
            paired.append(date)
        for n, value in enumerate([day["impressions"], *(day.get("video") or [])]):
            if value is not None:
                totals[n] += value
                dates[n].append(date)
    if not any(dates[1:]):
        return dict(watched=None)
    watched = [value if days else None for value, days in zip(totals, dates)]
    return dict(watched=watched, watched_days=dates, stop_days=paired)
