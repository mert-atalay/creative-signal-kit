"""Which message works with which look, and which ads share their words.

An empty box next to one that works well is an idea with a reason behind it. It isn't a
promise. ads_numbers.js does the same for the page. tests/test_same_numbers.py compares
the two.
"""

import re
from decimal import Decimal

from .ad_groups import NO_IDEA, SAME_WORDS, _group_of, _sorted, _versions, naming
from .ad_groups import same_words, tokens, total
from .ad_status import of
from .quotes import differences, given

THEME, LOOK = "messaging_theme", "visual_format"
MOST = 5  # More ideas than this are a list, not a choice.
WORDS = ("headline", "text")
SHOWN = 3  # So many differences of one ad.


def by_look(ads, rule, brand, guide):
    """Each theme next to each visual format, with what the ads in between did."""
    boxes, placed, rows = {}, set(), _sorted(_versions(ads))
    for ad, version in rows:
        where = tuple(_group_of(axis, version) or "@none" for axis in (THEME, LOOK))
        if not any(value.startswith("@") for value in where):
            boxes.setdefault(where, []).append(version)
            placed.add(ad["ad"])
    lists = []
    for place, axis in enumerate((THEME, LOOK)):
        spent = {}
        for where, inside in boxes.items():
            both = sum(version["sums"]["spend"] for version in inside)
            spent[where[place]] = spent.get(where[place], 0) + both
        order = sorted(spent, key=lambda value: (-spent[value], value))
        lists.append(
            [dict(value=v, name=naming(axis, v, brand, guide)[0]) for v in order]
        )
    themes, looks = lists
    found = [
        dict(theme, cells=[_box(boxes, theme, look, rule) for look in looks])
        for theme in themes
    ]
    return dict(
        columns=looks,
        rows=found,
        missing=len({ad["ad"] for ad, _ in rows} - placed),
        ideas=_ideas(found, looks),
    )


def _box(boxes, theme, look, rule):
    inside = boxes.get((theme["value"], look["value"]))
    if not inside:
        return None
    row = total(version["sums"] for version in inside)
    return dict(row, ads=[v["name"] for v in inside], status=of(row, rule))


def _best(pairs, key="good"):
    """The box with the most spend behind it, of those that work well."""
    good = [
        dict(name=name, spend=box["spend"], each=box["each"], ads=box["ads"])
        for name, box in pairs
        if box and box["status"] and box["status"]["key"] == key
    ]
    return max(good, key=lambda row: Decimal(row["spend"]), default=None)


def _against(pairs):
    """The box with the most spend, if all that say something cost more."""
    pairs = [(name, box) for name, box in pairs if box and box["status"]]
    if {box["status"]["key"] for _, box in pairs} & {"good", "usual"}:
        return None
    return _best(pairs, "costly")


def _ideas(rows, looks):
    """Empty boxes in line with one that works well. Those with two reasons go first, and
    those with something against them go last."""
    found = []
    for row in rows:
        for n, look in enumerate(looks):
            if row["cells"][n] or {row["value"], look["value"]} & NO_IDEA:
                continue
            across = list(zip((one["name"] for one in looks), row["cells"]))
            down = [(other["name"], other["cells"][n]) for other in rows]
            message, seen = _best(across), _best(down)
            if message or seen:
                idea = dict(
                    theme=dict(value=row["value"], name=row["name"]),
                    look=dict(look),
                    message=message,
                    seen=seen,
                    # The look, or the message, has only cost more so far.
                    against=_against(down if message else across),
                )
                found.append(idea)
    reasons = lambda idea: (
        bool(idea["against"]),
        0 if idea["message"] and idea["seen"] else 1 if idea["message"] else 2,
        -Decimal((idea["message"] or idea["seen"])["spend"]),
    )
    return sorted(found, key=reasons)[:MOST]


def reasons(idea, cost):
    """What speaks for an idea and against it, in words. `cost` says an amount."""
    theme, look = idea["theme"]["name"], idea["look"]["name"]
    made = lambda about, form, box: (
        f"{_count(box)} about {about}, made as {form}, "
        + (f"cost {cost(box['each'])} per result." if box["each"] else "got no result.")
    )
    said = []
    if best := idea["message"]:
        said.append(made(theme, best["name"], best))
    if best := idea["seen"]:
        said.append(made(best["name"], look, best))
    if worst := idea["against"]:
        pair = (worst["name"], look) if idea["message"] else (theme, worst["name"])
        said.append("But " + made(*pair, worst))
    return said


def _count(box):
    count = len({re.sub(r"-v\d+$", "", name) for name in box["ads"]})
    return "1 ad" if count == 1 else f"{count} ads"


def wordings(ads):
    """Ads with the same headline or the same post text, whatever picture they have."""
    rows = _sorted(_versions(ads))
    return {field: _families(rows, field) for field in WORDS}


def _families(rows, field):
    found, exact = [], {}
    for ad, version in rows:
        mine = tokens(given(field, version.get(field)))
        if not mine:
            continue
        family = exact.get(tuple(mine)) or next(
            (one for one in found if _near(mine, one)), None
        )
        if not family:
            family = dict(words=mine, text=version[field], ads=[], who=set())
            family["set"] = set(mine)
            found.append(family)
        exact[tuple(mine)] = family
        family["ads"].append(version["name"])
        family["who"].add(ad["ad"])
    return [[one["text"], one["ads"]] for one in found if len(one["who"]) > 1]


def _near(mine, family):
    """The careful comparison is slow, so most pairs drop out on their shared words."""
    shared = sum(word in family["set"] for word in mine)
    most = 2 * shared / (len(mine) + len(family["words"]))
    return most >= SAME_WORDS and same_words(mine, family["words"])


def _instead(text, other):
    """What an ad says instead of the words that its row shows. A town, or a price."""
    said = [
        f"“{theirs}” instead of “{mine}”"
        if mine and theirs
        else f"“{theirs}” added"
        if theirs
        else f"“{mine}” left out"
        for mine, theirs in differences(text, other)
    ]
    more = f"; and {len(said) - SHOWN} more" if len(said) > SHOWN else ""
    return "; ".join(said[:SHOWN]) + more


def reworded(ads, families):
    """For each ad in such a row, the words that aren't the same as the ones shown."""
    said = {version["name"]: version for _, version in _versions(ads)}
    found = {}
    for field, sets in families.items():
        found[field] = {}
        for text, names in sets:
            known = {text: ""}
            for name in names:
                other = said[name][field] if name in said else text
                if other not in known:
                    known[other] = _instead(text, other)
                if known[other]:
                    found[field][name] = known[other]
    return found


def repeated(ads, families, rule):
    """What the ads with the same words did together, if two or more of them ran."""
    here = {version["name"]: (ad, version) for ad, version in _versions(ads)}
    others = reworded(ads, families)
    found = {}
    for field, sets in families.items():
        rows = []
        for text, names in sets:
            inside = [here[name] for name in names if name in here]
            if len({ad["ad"] for ad, _ in inside}) > 1:
                row = total(version["sums"] for _, version in inside)
                mine = [version["name"] for _, version in inside]
                differ = {}
                for name in mine:
                    if name in others[field]:
                        differ.setdefault(others[field][name], []).append(name)
                more = dict(differ=[list(pair) for pair in differ.items()])
                more.update(text=text, ads=mine, status=of(row, rule))
                rows.append(row | more)
        found[field] = sorted(rows, key=lambda row: -Decimal(row["spend"]))
    return found
