"""Where an ad loses people: they stop, watch, click and then do what you count.

Each step of an ad stands next to the same step of the person's other ads, so there is
no outside number here. It names a place to look first and never the cause.
ads_numbers.js does the same for the page. tests/test_same_numbers.py compares the two.
"""

from statistics import median

from .ad_days import only, part
from .ad_groups import candidates, page_of, whole

STEPS = ("stop", "watch", "click", "result")
PEERS = 3  # So many other ads have to be there before anything is usual.
# What another ad needs in a step to be a measure: views, 3-second plays or clicks.
ENOUGH = dict(stop=1000, watch=100, click=1000, result=50)
WEAK, STRONG = 0.8, 1.2
EXPECT = 25  # With fewer to expect, luck hides everything but a big gap.
SHORTEST = 6000  # In a shorter video, the half comes before the third second.
LENGTHS = (15_000, 30_000, 60_000)
SAID = dict(
    stop=dict(
        title="First 3 seconds", about="watched 3 seconds, of all times it was shown"
    ),
    watch=dict(title="Watch", about="watched to the middle, of those 3-second plays"),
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
    watch="People stop, and then they leave. Say the main point earlier, and cut what"
    " comes before it.",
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


def length_group(ms):
    """Videos of a similar length get the same number. None means don't compare."""
    if ms is None or ms < SHORTEST:
        return None
    return sum(ms > most for most in LENGTHS)


def counts(daily):
    """For each step, how many were left and how many there were before it.

    A day counts for a step only if both of its numbers are there.
    """
    found = {key: [0, 0] for key in STEPS}
    hidden = False
    for day in daily.values():
        plays, _, half, _, _ = day.get("video") or [None] * 5
        hidden = hidden or bool(day.get("unknown"))
        for key, got, base in (
            ("stop", plays, day["impressions"]),
            ("watch", half, plays),
            ("click", day["clicks"], day["impressions"]),
            ("result", day["leads"], day["clicks"]),
        ):
            if got is not None and base is not None:
                found[key][0] += got
                found[key][1] += base
    return found, hidden


def _shape(ad):
    """The kind and the length of the version these days end with."""
    version = ad["versions"][-1]
    return version["format"], _length(ad, version)


def _length(ad, version):
    return length_group(version.get("ms", ad["ms"]))


def _as(ad, kind, long):
    """The numbers of an ad from the days when it was of this kind and length.

    An ad can change from a picture to a video. Then each number stays with its kind.
    """
    found, hidden = counts(part(ad, lambda version: version["format"] == kind))
    if kind == "video" and long is not None:
        alike = lambda v: v["format"] == kind and _length(ad, v) == long
        found["watch"] = counts(part(ad, alike))[0]["watch"]
    return found, hidden


def _steps_of(kind, long):
    """The steps that such an ad can have, before looking at its numbers."""
    if kind != "video":
        return STEPS[2:]
    return [key for key in STEPS if key != "watch" or long is not None]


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
        numbers, hidden = _as(ad, kind, None)
        got, base = numbers[step]
        if base >= ENOUGH[step] and not (step == "result" and hidden):
            rates.append(got / base)
    return rates


def steps(ads, name):
    """The steps of one ad next to the others with the same goal and of the same kind."""
    ad = next((one for one in ads if one["ad"] == name), None)
    if not ad:
        return None
    kind, long = _shape(ad)
    mine, hidden = _as(ad, kind, long)
    alike = [
        (one, *_as(one, kind, long))
        for one in ads
        if one is not ad and one["goal"] == ad["goal"] != ""
    ]
    rows = []
    for key in _steps_of(kind, long):
        got, base = mine[key]
        if not base:
            continue
        rates = [
            theirs[key][0] / theirs[key][1]
            for one, theirs, open_ in alike
            if theirs[key][1] >= ENOUGH[key] and not (key == "result" and open_)
        ]
        usual = median(rates) if len(rates) >= PEERS else None
        open_ = key == "result" and hidden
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
        watched=_watched(ad),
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
        if base >= ENOUGH["result"] and not open_:
            everywhere.append(got / base)
        found, open_ = counts(part(one, there)) if page else (None, True)
        if not open_ and found["result"][1] >= ENOUGH["result"]:
            here.append(found["result"][0] / found["result"][1])
    return len(here) >= 2 and median(here) > WEAK * median(everywhere)


def _watched(ad):
    """Views, 3-second plays, and plays to a quarter, half, three quarters and the end.

    Only days with all of these count, so the numbers belong together. A point without
    a number on any day stays empty.
    """
    if _shape(ad)[0] != "video":
        return None
    rows = [
        [day["impressions"], *day["video"]]
        for day in part(ad, lambda version: version["format"] == "video").values()
        if day.get("video") and day["impressions"] is not None
    ]
    if not rows:
        return None
    known = [any(n is not None for n in column) for column in zip(*rows)]
    whole = [
        row
        for row in rows
        if all(n is not None for n, there in zip(row, known) if there)
    ]
    if not whole:
        return None
    return [sum(column) if there else None for column, there in zip(zip(*whole), known)]
