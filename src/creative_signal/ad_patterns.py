"""What several ads with one label show together, and how each of them does.

One big ad can carry a group's total, so a group never gets a verdict of its own. It gets
a count of its ads' own answers, and it's worth a test if its ads are on the cheaper side
of all ads far more often than chance allows. ads_numbers.js does the same for the page.
"""

from functools import cmp_to_key
from heapq import merge
from math import comb

from .ad_days import whole
from .ad_groups import cards, sums, total
from .ad_status import few, millionths, of, unready
from .quotes import told

ENOUGH = 5  # Fewer ads than this can't show a pattern, whatever they cost.
LUCK = 20  # Chance may give this pattern once in so many random labels, or less often.
NAMES = {
    "good": "Worth a test",
    "usual": "No pattern",
    "costly": "Often costs more",
    "early": "Too few ads",
}
TOO_SOON = "Too early to say"
SAID = {  # One ad and several ads, in the order people read them.
    "good": ("works well", "work well"),
    "costly": ("costs more", "cost more"),
    "usual": ("is about average", "are about average"),
    "open": ("not clear yet", "not clear yet"),
    "early": ("is too early to judge", "are too early to judge"),
}
NEAR = ("is near your goal", "are near your goal")


def base(name):
    return name.partition("-v")[0]


def copies(ads):
    """A number for each ad that has the same picture and words as another one.

    The same ad in another place or ad set is no second proof of what its label does.
    """
    same = {}
    for ad in ads:
        version = whole(ad)[-1]
        words = (tuple(told(version.get(f) or "")) for f in ("headline", "text"))
        if looks := tuple(cards(version)):
            same.setdefault((looks, *words), []).append(base(ad["ad"]))
    sets = [names for names in same.values() if len({*names}) > 1]
    return {name: n for n, names in enumerate(sets) for name in names}


def _dearer(one, other):
    """Which ad costs more per result. No result is the dearest there is."""
    (paid, count), (spend, results) = one, other
    if not count or not results:
        return (not count) - (not results)
    left, right = paid * results, spend * count
    return (left > right) - (left < right)


_cost = cmp_to_key(_dearer)


def _halves(ranked):
    """The ads that are surely in the cheaper and in the dearer half.

    `ranked` holds a cost and an ad, the cheapest first. The middle one of an odd number
    is in neither. If both sides of a border cost the same, all with that cost aren't.
    """
    size = len(ranked) // 2
    same = lambda a, b: not _dearer(ranked[a][0], ranked[b][0])
    low, high = size, len(ranked) - size
    if size and same(low - 1, low):
        edge = low
        while low and same(low - 1, edge):
            low -= 1
    if size and same(high - 1, high):
        edge = high - 1
        while high < len(ranked) and same(high, edge):
            high += 1
    return {ad for _, ad in ranked[:low]}, {ad for _, ad in ranked[high:]}


def rare(ads, labelled, half, found):
    """If random labels put so many of these ads in this half 5 times in 100 or less."""
    rest, every = ads - half, comb(ads, labelled)
    k = max(found, labelled - rest)
    term = ways = comb(half, k) * comb(rest, labelled - k)
    while k < min(half, labelled) and LUCK * ways <= every:
        # One more of them in this half. The division never leaves a remainder.
        term = term * (half - k) * (labelled - k)
        k += 1
        term //= k * (rest - labelled + k)
        ways += term
    return LUCK * ways <= every


def _together(costs):
    return sum(paid for paid, _ in costs), sum(count for _, count in costs)


def _far(mine, others, part):
    """If these ads together cost 80% of the others or less, or 120% or more."""
    (paid, count), (spend, results) = mine, others
    if part < 5:
        return bool(count) and 5 * paid * results <= part * spend * count
    return bool(results) and (not count or 5 * paid * results >= part * spend * count)


def of_one(rows):
    """What the versions of one ad add up to. They never share a day, so its days add up."""
    row = total(rows)
    return dict(row, longest=row["known"])


def judge(ads, rule):
    """A function that says what one row of these ads shows, or None for it.

    A row comes as its parts, each an ad and what one of its versions added up to there.
    """
    if not rule:
        return lambda parts: None
    alike = copies(ads)

    def cost(name, rows):
        """An ad's exact cost if its numbers are complete and its spend is enough."""
        row = of_one(rows)
        if unready(row, rule) or row["blank"]:
            return row, None
        return row, (millionths(row["paid"]), row["results"])

    everyone = []
    for ad in () if rule["quick"] else ads:
        _, paid = cost(ad["ad"], [sums(ad["daily"].values())])
        if paid:
            everyone.append((paid, base(ad["ad"])))

    everyone.sort(key=lambda row: _cost(row[0]))
    kept = {}

    def own(name, rows):
        """An ad's own answer and its cost. Most ads stand in many rows the same way."""
        found = kept.get(id(rows[0])) if len(rows) == 1 else None
        if not found:
            row, paid = cost(name, rows)
            found = of(row, rule, name)["key"], None if rule["quick"] else paid, rows[0]
            if len(rows) == 1:
                kept[id(rows[0])] = found  # It holds the row, so no other gets its id.
        return found[:2]

    def once(rows):
        """Copies of one ad together, the cheapest first, so they prove nothing twice."""
        if not alike:
            return rows
        sets = {}
        for paid, name in rows:
            sets.setdefault(alike.get(name, name), []).append(paid)
        rows = [(_together(costs), name) for name, costs in sets.items()]
        return sorted(rows, key=lambda row: _cost(row[0]))

    def one(parts):
        inside = {}
        for name, row in parts:
            inside.setdefault(base(name), []).append(row)
        tally, mine = dict.fromkeys(("good", "usual", "costly", "early", "open"), 0), []
        for name, rows in inside.items():
            key, paid = own(name, rows)
            tally[key] += 1
            if paid:
                mine.append((paid, name))
        # The others are in order already.
        others = once([row for row in everyone if row[1] not in inside])
        mine.sort(key=lambda row: _cost(row[0]))
        judged, mine = len(mine), once(mine)
        # A copy without the label is another row than the ones with it.
        sides = [[(paid, (n, name)) for paid, name in s] for n, s in enumerate((mine, others))]
        ranked = [*merge(*sides, key=lambda row: _cost(row[0]))]
        cheap, dear = _halves(ranked)
        k = [sum(name in half for _, name in sides[0]) for half in (cheap, dear)]
        unlike = len(mine)
        found = dict(
            tally=tally,
            says=_tally(tally, len(inside), rule),
            ads=len(inside),
            judged=judged,
            cheaper_half=k[0],
            dearer_half=k[1],
        )
        if rule["quick"]:
            why = f"{few(rule)} too short to say."
            return dict(key="early", name=TOO_SOON, why=why, **found)
        if unlike < ENOUGH or not others:
            why = _too_few(len(inside), judged, unlike, bool(others))
            return dict(key="early", name=NAMES["early"], why=why, **found)
        n = len(ranked)
        seldom = [rare(n, unlike, len(h), m) for h, m in zip((cheap, dear), k)]
        sides = [_together([paid for paid, _ in rows]) for rows in (mine, others)]
        key = "usual"
        if seldom[0] and _far(*sides, 4):
            key = "good"
        elif seldom[1] and _far(*sides, 6):
            key = "costly"
        why = _why(key, len(inside), judged, unlike, k, seldom, rule)
        return dict(key=key, name=NAMES[key], why=why, **found)

    return one


def _ads(count):
    return f"{count} ad" if count == 1 else f"{count} ads"


def _tally(tally, count, rule):
    """All the answers of these ads, so that no total can hide them."""
    said = []
    for key, forms in SAID.items():
        forms = NEAR if key == "usual" and rule["goal"] else forms
        if number := tally[key]:
            said.append(f"{number} {forms[number > 1]}")
    return f"{_ads(count)}: {', '.join(said)}."


def _too_few(count, judged, unlike, others):
    if judged >= ENOUGH and unlike < ENOUGH:
        return (
            f"{judged} ads with this can be compared, but some are the same ad again. Only"
            f" {unlike} {'is' if unlike == 1 else 'are'} different. It takes {ENOUGH} to see a pattern."
        )
    if judged >= ENOUGH and not others:
        return "No ad without this can be compared, so there is nothing to see."
    if judged == count:
        have = "has" if count == 1 else "have"
        return f"Only {_ads(count)} {have} this. It takes {ENOUGH} to see a pattern."
    have = "has" if judged == 1 else "have"
    some = f"Only {judged}" if judged else "None"
    return (
        f"{some} of the {_ads(count)} with this {have} enough spend and complete numbers."
        f" It takes {ENOUGH} to see a pattern."
    )


def _why(key, count, judged, unlike, halves, seldom, rule):
    whose = "the ads you see" if rule["some"] else "your ads"
    with_this = f"{unlike} {'different ' if unlike < judged else ''}ads with this"
    if judged < count:
        with_this += " that can be compared"
    cheaper, dearer = halves
    be = lambda number: "is" if number == 1 else "are"
    if key == "good":
        return (
            f"{cheaper} of the {with_this} {be(cheaper)} in the cheaper half of {whose}."
            " Meta chose who saw them, so test it."
        )
    if key == "costly":
        return (
            f"{dearer} of the {with_this} {be(dearer)} in the dearer half of {whose}."
            " Meta chose who saw them, so test the idea again before you drop it."
        )
    said = (
        f"{cheaper} of the {with_this} {be(cheaper)} in the cheaper half of {whose} and"
        f" {dearer} in the dearer half."
    )
    if not any(seldom):
        return f"{said} Luck alone often gives that."
    side = "less" if seldom[0] else "more"
    return f"{said} But together they don’t cost at least 20% {side} than the others."


def explain(rule):
    """The rule for groups in words, for a page and for an assistant."""
    if not rule:
        return ""
    return (
        "A group shows how each of its ads does on its own. It’s worth a test if at least"
        f" {ENOUGH} of its ads can be compared, most of them are in the cheaper half of all"
        " ads, and together they cost at least 20% less than the others. Random labels"
        " would do that 5 times in 100 or less. With many groups, one of them can still be"
        " luck. It’s an idea for a test and no proof, because Meta chose who saw each ad."
    )
