"""Which message works with which look, and which ads share their words.

An empty box next to an ad that works well is an idea with a reason behind it. It isn't a
promise. ads_numbers.js does the same for the page. tests/test_same_numbers.py compares
the two.
"""

from decimal import Decimal

from .ad_groups import NO_IDEA, _group_of, _sorted, _versions, by_words, naming
from .ad_groups import parts_of, tokens, total
from .ad_patterns import base, judge, of_one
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
            boxes.setdefault(where, []).append((ad, version))
            placed.add(ad["ad"])
    lists = []
    for place, axis in enumerate((THEME, LOOK)):
        spent = {}
        for where, inside in boxes.items():
            both = sum(version["sums"]["spend"] for _, version in inside)
            spent[where[place]] = spent.get(where[place], 0) + both
        order = sorted(spent, key=lambda value: (-spent[value], value))
        lists.append(
            [dict(value=v, name=naming(axis, v, brand, guide)[0]) for v in order]
        )
    themes, looks = lists
    say = judge(ads, rule)
    found = [
        dict(theme, cells=[_box(boxes, theme, look, say) for look in looks])
        for theme in themes
    ]
    alone = {where: _alone(inside, rule) for where, inside in boxes.items()}
    return dict(
        columns=looks,
        rows=found,
        missing=len({ad["ad"] for ad, _ in rows} - placed),
        # If any ad in this table works well by itself, so that it can start an idea.
        starts=any(key == "good" for ads in alone.values() for key, _ in ads),
        ideas=_ideas(found, looks, alone),
    )


def _box(boxes, theme, look, say):
    inside = boxes.get((theme["value"], look["value"]))
    if not inside:
        return None
    row = total(version["sums"] for _, version in inside)
    ads = [version["name"] for _, version in inside]
    return dict(row, ads=ads, status=say(parts_of(inside)))


def _alone(inside, rule):
    """Each ad of a box with its own answer. Only an ad by itself starts an idea."""
    found = {}
    for ad, version in inside:
        found.setdefault(base(ad["ad"]), []).append(version)
    rows = []
    for name, versions in found.items():
        # The newest version that has enough to judge speaks for the ad, with its own
        # numbers. If none has, all of them together do, under the name of the ad.
        newest = sorted(versions, key=lambda version: -version["n"])
        tries = [(version["name"], [version["sums"]]) for version in newest]
        if len(versions) > 1:
            tries.append((name, [version["sums"] for version in versions]))
        for said, sums in tries:
            row = of_one(sums)
            key = (of(row, rule, name) or {}).get("key")
            if key != "early":
                break
        rows.append((key, dict(ad=said, each=row["each"], spend=row["spend"])))
    return rows


def _best(line, key="good"):
    """The ad with the most spend behind it, of those that work well by themselves."""
    good = [dict(name=name, **ad) for name, state, ad in line if state == key]
    return max(good, key=lambda row: Decimal(row["spend"]), default=None)


def _against(line):
    """The ad with the most spend that costs more, if none there did better."""
    if {state for _, state, _ in line} & {"good", "usual"}:
        return None
    return _best(line, "costly")


def _ideas(rows, looks, alone):
    """Empty boxes in line with an ad that works well. Those with two reasons go first, and
    those with something against them go last."""
    found = []
    for row in rows:
        for n, look in enumerate(looks):
            if row["cells"][n] or {row["value"], look["value"]} & NO_IDEA:
                continue
            line = lambda name, *where: [(name, *ad) for ad in alone.get(where, ())]
            across, down = [], []
            for one in looks:
                across += line(one["name"], row["value"], one["value"])
            for other in rows:
                down += line(other["name"], other["value"], look["value"])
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
    made = lambda about, form, one, how: (
        f"{one['ad']} {how}. It is about {about}, made as {form}, and "
        + (f"cost {cost(one['each'])} per result." if one["each"] else "got no result.")
    )
    said = []
    if best := idea["message"]:
        said.append(made(theme, best["name"], best, "works well"))
    if best := idea["seen"]:
        said.append(made(best["name"], look, best, "works well"))
    if worst := idea["against"]:
        pair = (worst["name"], look) if idea["message"] else (theme, worst["name"])
        said.append("But " + made(*pair, worst, "costs more"))
    return said


def wordings(ads):
    """Ads with the same headline or the same post text, whatever picture they have."""
    rows = _sorted(_versions(ads))
    return {field: _families(rows, field) for field in WORDS}


def _families(rows, field):
    said = lambda row: tokens(given(field, row[1].get(field)))
    found = []
    for some in by_words([row for row in rows if said(row)], said):
        if len({ad["ad"] for ad, _ in some}) > 1:
            found.append([some[0][1][field], [version["name"] for _, version in some]])
    return found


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
    found, say = {}, judge(ads, rule)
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
                more.update(text=text, ads=mine, status=say(parts_of(inside)))
                rows.append(row | more)
        found[field] = sorted(rows, key=lambda row: -Decimal(row["spend"]))
    return found
