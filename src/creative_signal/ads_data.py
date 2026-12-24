"""What My ads adds up in the browser: every day of each ad, and who is in which group.

The page follows the days and ads someone chooses, so it gets no finished sums. What it
does with these numbers is in ads_numbers.js.
"""

import re
from datetime import date

from .ad_days import loaded
from .ad_groups import KNOWN_AS, NO_IDEA, PAIRS, axes, candidates, fingerprint
from .ad_groups import naming, page_of
from . import ad_ideas, ad_steps
from .ad_status import COST, MOVED, NAMES, NEAR, uneven
from .ad_store import SETTLED
from .contracts import NOT_SORTED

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
    return plain_name(ad["name"]) or headline or "No headline yet"


def _look(version):
    """The fingerprint in halves, so it never reads like a long number from Meta."""
    look = fingerprint(version)
    return f"{look[:8]}-{look[8:]}" if look and len(look) == 16 else look


def _at(day, start):
    return (date.fromisoformat(day) - start).days


def _days(ad, start):
    """One short row for each day. The last place says which version ran, or -1."""
    ran = {day: n for n, version in enumerate(ad["versions"]) for day in version["on"]}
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
    pages = axes(ads, brand, guide, lists)
    for page in pages:
        page["groups"] = [
            {key: group[key] for key in ("value", "name", "about", "ads")}
            for group in page["groups"]
        ]
    return dict(
        span=span,
        currency=settings.get("currency", ""),
        minimum=settings.get("minimum"),
        goal=settings.get("goal"),
        ads=[
            dict(
                ad=ad["ad"],
                campaign=plain_name(ad["campaign"]),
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
                        ad_steps.length_group(version.get("ms", ad["ms"])),
                    ]
                    for version in ad["versions"]
                ],
                days=_days(ad, start),
                open=_open(ad, start),
            )
            for ad in ads
        ],
        pages=pages,
        needs=names("need", brand["needs"]),
        who=names("intended_audience", brand["audiences"]),
        knows=[list(pair) for pair in KNOWN_AS.items()],
        pairs=PAIRS,
        no_idea=sorted(NO_IDEA),
        wordings=ad_ideas.wordings(ads),
        said=dict(
            status=NAMES,
            near=NEAR,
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
