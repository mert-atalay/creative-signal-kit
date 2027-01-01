"""What My ads adds up in the browser: every day of each ad, and who is in which group.

The page follows the days and ads someone chooses, so it gets no finished sums. What it
does with these numbers is in ads_numbers.js.
"""

import re
from collections import Counter
from datetime import date

from .ad_days import loaded
from .ad_groups import KNOWN_AS, NO_IDEA, PAIRS, axes, candidates, cards, fingerprint
from .ad_groups import naming, page_of, words
from . import ad_ideas, ad_patterns, ad_steps, look_alike
from .ad_status import COST, MOVED, NAMES, NEAR, uneven
from .ad_store import SETTLED
from .contracts import NOT_SORTED
from .run_calendar import day_owners

KINDS = {"static": "Image", "carousel": "Carousel", "video": "Video", "mixed": "Mixed"}
KINDS["placed"] = "Differs by placement"
# A day without a number of results, and one that can still change.
UNKNOWN, OPEN = 1, 2


def many(n, one, more=None):
    return f"{n} {one if n == 1 else more or one + 's'}"


def plain_name(text):
    """The name of an ad or a campaign without a Meta ID in it."""
    return re.sub(r"[0-9]{10,}", "…", text)


def ad_title(ad):
    """What a person calls an ad."""
    headline = ad["versions"][-1].get("headline")
    return plain_name(ad.get("name", "")) or headline or "No headline yet"


def old_status(ads, span):
    """A sentence if the numbers are newer than what the kit knows about who runs."""
    known = [ad.get("status_on") for ad in ads if ad["running"] is not None]
    old = sorted(day for day in known if day and span and day < span[1])
    if not old:
        return ""
    whose, when = "", old[0]
    if len(old) < len(ads):
        whose = f" of {many(len(old), 'ad')}"
    if old[0] != old[-1]:
        when = f"{old[0]} to {old[-1]}"
    return (
        f"The status{whose} is from {when}, and the numbers go to {span[1]}. So check in"
        " Ads Manager which ads run now."
    )


def titles(ads):
    """What a person calls each ad. Ads that share a name also get the kit's name.

    So does one with a name that looks like one of the kit's own.
    """
    found = {ad["ad"]: ad_title(ad) for ad in ads}
    often = Counter(title.casefold() for title in found.values())
    clear = lambda title: (
        often[title.casefold()] == 1 and not re.fullmatch(r"(?i)ad-\d+(-v\d+)?", title)
    )
    return {
        name: title if clear(title) else f"{title} ({name})"
        for name, title in found.items()
    }


def campaigns(ads):
    """What the page and the command call each campaign, by its name in the files.

    Two campaigns stay two, also if only a long number or a capital sets them apart.
    """
    # The oldest ad comes first, so a new campaign doesn't change the other names.
    names = [ad["campaign"] for ad in sorted(ads, key=lambda ad: ad["ad"])]
    alike = {}
    for name in dict.fromkeys(names):
        alike.setdefault(plain_name(name).casefold(), []).append(name)
    found = {some[0]: plain_name(some[0]) for some in alike.values() if len(some) == 1}
    taken = set(alike)
    for some in alike.values():
        n = 0
        for name in some if len(some) > 1 else ():
            shown = None
            while not shown or shown.casefold() in taken:
                n += 1
                shown = f"{plain_name(name)} ({n})".strip()
            taken.add(shown.casefold())
            found[name] = shown
    return found


def _look(version):
    """The fingerprint in halves, so it never reads like a long number from Meta."""
    return _halves(fingerprint(version))


def _halves(look):
    return f"{look[:8]}-{look[8:]}" if look and len(look) == 16 else look


def _at(day, start):
    return (date.fromisoformat(day) - start).days


def _days(ad, start):
    """One short row for each day. The last place says which version ran, or -1."""
    ran = day_owners(ad)
    rows = []
    for key, day in ad["daily"].items():
        when = date.fromisoformat(key)
        mark = UNKNOWN if day.get("unknown") else 0
        if "read_on" in day:
            age = (date.fromisoformat(day["read_on"]) - when).days
            mark += OPEN if age < SETTLED else 0
        rows.append(
            [
                (when - start).days,
                day["spend"],
                day["impressions"],
                day["clicks"],
                day["leads"],
                mark,
                ran.get(key, -1),
                *([day["video"]] if day.get("video") else []),
            ]
        )
    return rows


def _open(ad, start):
    """The days around a change, each with the versions that may have run."""
    place = {version["name"]: n for n, version in enumerate(ad["versions"])}
    return [
        [_at(key, start), [place[version["name"]] for version in some]]
        for key, some in candidates(ad).items()
        if len(some) > 1
    ]


def figures(ads, brand, guide, lists, settings):
    """The numbers and groups for ads_numbers.js, with nothing added up yet."""
    span = loaded(ads)
    start = span and date.fromisoformat(span[0])
    names = lambda axis, values: [
        [value, naming(axis, value, brand, guide)[0]]
        for value in values
        if value != NOT_SORTED
    ]
    pages, called = axes(ads, brand, guide, lists), campaigns(ads)
    alike = ad_patterns.copies(ads)
    for page in pages:
        page["groups"] = [
            {key: group[key] for key in ("value", "name", "about", "ads")}
            for group in page["groups"]
        ]
    return dict(
        span=span,
        currency=settings.get("currency", ""),
        timezone=settings.get("timezone", ""),
        minimum=settings.get("minimum"),
        goal=settings.get("goal"),
        ads=[
            dict(
                ad=ad["ad"],
                campaign=called[ad["campaign"]],
                kind=KINDS[ad["versions"][-1]["format"]],
                running=ad["running"],
                began=ad["began"] and _at(ad["began"], start),
                goal=ad["goal"],
                runs=[
                    [
                        version["name"],
                        _look(version),
                        KINDS[version["format"]],
                        page_of(version),
                        # One picture alone is already there.
                        [_halves(look) for look in cards(version)[1:]],
                        version.get("market") or "",
                    ]
                    for version in ad["versions"]
                ],
                days=_days(ad, start),
                open=_open(ad, start),
                # Ads with the same number are one ad that runs more than once.
                copy=alike.get(ad["ad"]),
            )
            for ad in ads
        ],
        pages=pages,
        needs=names("need", brand["needs"]),
        who=names("intended_audience", brand["audiences"]),
        knows=[list(pair) for pair in KNOWN_AS.items()],
        places=[[place, words(place)] for place in brand["locations"]],
        alike=dict(version=look_alike.VERSION, near=look_alike.NEAR),
        pairs=PAIRS,
        no_idea=sorted(NO_IDEA),
        wordings=(rows := ad_ideas.wordings(ads)),
        reworded=ad_ideas.reworded(ads, rows),
        said=dict(
            status=NAMES,
            near=NEAR,
            patterns=ad_patterns.NAMES,
            too_soon=ad_patterns.TOO_SOON,
            tally=[[key, *forms] for key, forms in ad_patterns.SAID.items()],
            tally_near=ad_patterns.NEAR,
            moved=MOVED,
            cost=COST,
            uneven=uneven(settings.get("goal")),
        ),
        steps=dict(
            said=ad_steps.SAID,
            states=ad_steps.STATES,
            change=ad_steps.CHANGES,
            click=ad_steps.CLICK,
        ),
    )
