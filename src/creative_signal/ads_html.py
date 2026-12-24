"""My ads: a menu with every ad, its groups, a variety check and briefs. Offline."""

import base64
import hashlib
import json
import re
from decimal import Decimal
from html import escape as e
from pathlib import Path

from .ad_groups import (
    PAGES,
    axes,
    changes,
    naming,
    over_time,
    page_of,
    sums,
    to_check,
    total,
    unlike,
    variety,
)
from .ad_status import moved, of as status
from .ad_store import confirmed, unsure
from .workspace_html import GUIDE

WORDS = {"Headline", "Post text", "Button", "Link"}
KINDS = {"static": "Image", "carousel": "Carousel", "video": "Video", "mixed": "Mixed"}
KINDS["placed"] = "Differs by placement"
COUNTS = ("all", "ready", "needs", "on", "off", "unlabelled", "no-results")
WHY = {
    "mixed": "Meta swaps the words or pictures of this ad, so nobody can tell which mix"
    " people saw.",
    "placed": "This ad has other words in other placements, such as stories. Meta adds"
    " the results together, so nobody can tell which words people saw.",
    "apart": "The feed and other placements, such as stories, show different pictures."
    " Meta adds the results together, so nobody can tell which one people saw.",
}


def many(n, one, more=None):
    return f"{n} {one if n == 1 else more or one + 's'}"


def _name(text):
    """An ad's name without a Meta ID in it."""
    return re.sub(r"[0-9]{10,}", "…", text)


def _hash(text):
    return base64.b64encode(hashlib.sha256(text.encode()).digest()).decode()


def _art(version, covers):
    """The first picture of an ad, or the words that take its place."""
    first = next((p for p in version["parts"] if p), None)
    if not first:
        return dict(art="No picture yet")
    if version["permission"] != "documented":
        said = (
            "Hidden, because you may not use it"
            if version["permission"] == "restricted"
            else "Hidden until you say you may use it"
        )
        return dict(art=said)
    if first["media"] == "video":
        return dict(art="Video")
    rows = [p["sha256"] for p in version["parts"] if p and p["sha256"] in covers]
    return dict(pics=rows)


def _others(version, covers):
    """The pictures of other placements. The words and results are the same."""
    if not version.get("others"):
        return None
    shown = []
    for other in version["others"]:
        part, row = other["part"], dict(said=[])
        if not part:
            row["said"].append(
                "This file wasn’t saved."
                if other["same"] is False
                else "This file wasn’t saved, so it isn’t checked."
            )
        elif part["media"] == "video":
            pass
        elif part["sha256"] in covers:
            row["pic"] = part["sha256"]
        else:
            row["said"].append("Hidden until you say you may use it.")
        if other["same"] is False:
            film = other["name"].lower().endswith((".mp4", ".mov"))
            what = "is a video" if film else "is another picture"
            if not unsure(version):
                what = "looks different"
            row["said"].append(f"This {what}.")
        if part and other["same"] is None:
            row["said"].append(
                "The kit can’t tell if this is the same picture in another shape."
                " Look at both before you compare this ad."
            )
        shown.append(row)
    said = "The results are for all placements together."
    if not unsure(version):
        said = "The page shows the feed picture. " + said
    count = len(version["others"])
    title = "Picture in other placements"
    if count > 1:
        title = f"Pictures in other placements ({count})"
    return dict(title=title, said=said, rows=shown)


def _picture(version):
    have, total = sum(map(bool, version["parts"])), len(version["parts"])
    if version["format"] == "carousel" and total > 1:
        return f"{have} of {total} cards"
    return "Yes" if have else "No"


def _results(results, currency):
    if not results["days"]:
        return "None yet"
    text = (
        f"{many(results['days'], 'day')} · {currency} {Decimal(results['spend']):,.2f}"
    )
    if results["changing"]:
        text += f". {many(results['changing'], 'day')} can still change"
    return text


def _outcome(results, currency):
    """How many leads or purchases, and what one cost if every day has a number."""
    found = results["outcome"]
    if not found["known"]:
        return "No number from Meta"
    some = found["known"] < results["days"]
    on = f" on {found['known']} of {many(results['days'], 'day')}" if some else ""
    if found["unknown"]:
        return f"{found['count']:,}{on}. No cost, because days are missing"
    if found["each"]:
        each = Decimal(found["each"])
        return f"{found['count']:,}{on} · {currency} {each:,.2f} each"
    return f"None{on}, so no cost" if not found["count"] else f"{found['count']:,}{on}"


def todo(ad, version):
    rows = [text for _, text in version["gaps"]]
    empty = ad["results"]["empty"]
    if empty:
        more = f" and {len(empty) - 3} more" if len(empty) > 3 else ""
        rows.append(
            f"{many(len(empty), 'day has', 'days have')} an empty cell in your results:"
            f" {', '.join(empty[:3])}{more}. Look {'it' if len(empty) == 1 else 'them'} up in Ads Manager."
        )
    if ad["results"]["unassigned"]:
        rows.append(
            f"{many(ad['results']['unassigned'], 'day')} of results can’t be tied to one"
            " version, so they count in the total only."
        )
    return rows


def _labels(version, brand, guide):
    """Every label with its page, its name and what in the ad it came from."""
    rows = []
    for key, title, _ in PAGES:
        label = (version["labels"] or {}).get(key)
        if not label:
            continue
        name, _ = naming(key, label["value"], brand, guide)
        if label["state"] in ("unclear", "inapplicable"):
            name = "Not clear" if label["state"] == "unclear" else "Doesn’t apply"
        rows.append(dict(label, key=key, title=title, name=name))
    return rows


def _ad(ad, covers, currency, counted, brand, guide):
    """One ad for the page, with its sentences."""
    version = ad["versions"][-1]
    mixed, ready, lacking = ad["mixed"], ad["ready"], ad["lacking"]
    state = "Needs something" if lacking else "Not compared" if mixed else "Ready"
    shown = ["all", "needs" if lacking else "" if mixed else "ready"]
    shown.append("on" if ad["running"] else "off")
    if ready and not ad["labelled"]:
        shown.append("unlabelled")
    if not ad["results"]["days"]:
        shown.append("no-results")
    missing = [t for t, _ in version["gaps"] if t in WORDS]
    some = "Yes" if ad["sorted"] else "Some, but no question, audience or theme"
    found = some if ad["labelled"] else "No" if ready else "Waiting"
    facts = [
        ("Picture" if version["format"] != "video" else "Video", _picture(version)),
        ("Words", f"No {missing[0].lower()} yet" if missing else "Yes"),
        ("Results", _results(ad["results"], currency)),
        ("Labels", "Not for this ad" if mixed else found),
    ]
    if counted and ad["results"]["days"]:
        facts.insert(3, (counted, _outcome(ad["results"], currency)))
    notes = []
    if mixed:
        counts = " Its spend still counts in the total." if ad["counted"] else ""
        notes.append(WHY[mixed] + counts)
    if confirmed(version):
        notes.append(
            "You confirmed that the pictures in other placements are versions of the"
            " same ad idea."
        )
    since = lambda v: f"from {v['changed']} · " if v["changed"] else ""
    several = [
        f"{v['headline'] or 'No headline yet'} · {since(v)}"
        f"{many(v['days'], 'day')} of results"
        for v in ad["versions"]
    ]
    name = _name(ad["name"])
    return dict(
        _art(version, covers),
        ad=ad["ad"],
        title=name or version["headline"] or "No headline yet",
        campaign=_name(ad["campaign"]),
        kind=KINDS[version["format"]],
        running=ad["running"],
        state=state,
        shown=[key for key in shown if key],
        facts=facts,
        todo=todo(ad, version),
        notes=notes,
        headline=version["headline"],
        text=version["text"],
        button=version["button"],
        page=page_of(version),
        cards=version["cards"] if any(version["cards"]) else [],
        others=_others(version, covers),
        versions=several if len(several) > 1 else [],
        labels=_labels(version, brand, guide),
        sum=total([sums(ad["daily"].values())]),
    )


def _next(ads, command, sheet, waiting, briefs):
    """What to do now: the first thing that is still open, and what else waits."""
    needs = [a for a in ads if a["lacking"]]
    bare = [a for a in ads if a["ready"] and not a["labelled"]]
    done = [a for a in ads if a["sorted"]]
    said, line, to = [], "", ""
    if bare:
        verb = "ad is" if len(bare) == 1 else "ads are"
        said.append(
            f"{len(bare)} {verb} ready for labels. Labels put your ads in groups. Say"
            " “Label my ads” to your assistant. It starts with this command:"
        )
        line, to = command("save-labels"), "labels"
    elif done and not briefs:
        said.append(
            "Your ads are in groups. Say “Suggest my next briefs” to your assistant. You"
            " choose which ones to make. It starts with this command:"
        )
        line, to = command("next-briefs"), "briefs"
    elif any(b["status"] == "suggested" for b in briefs):
        said.append("There are briefs for new ads. Choose the ones you want.")
        to = "briefs"
    if needs:
        where = "A missing file goes in media in your ads folder"
        if sheet:
            where += ", and answers go in to-fix.csv there"
        verb = "ad needs" if len(needs) == 1 else "ads need"
        said.append(
            f"{len(needs)} {verb} something first. {where}. Then say “Load my ads” to"
            " your assistant, or add the folder again."
        )
        to = to or "todo"
    if waiting:
        said.append(f"{waiting} isn’t compared yet, because of what is missing.")
    if not said:
        said.append("Nothing is open. Add new results when you have them.")
    return dict(said=said, command=line, to=to)


def ads_data(
    brand,
    ads,
    covers,
    settings,
    *,
    guide,
    command,
    lists=None,
    rule=None,
    briefs=(),
    fresh=(),
    board=False,
    sheet=False,
    left_out=0,
    quick=0,
    home="../index.html",
):
    """Everything the page shows. `command` turns words into the line a person types."""
    ads = sorted(ads, key=lambda ad: -Decimal(ad["results"]["spend"]))
    waiting = left_out and f"{settings.get('currency', '')} {left_out:,.2f}"
    named = settings.get("result") or {}
    asked = [ad["results"]["outcome"] for ad in ads]
    counted = any(o["known"] or o["unknown"] for o in asked) and (
        named.get("name") or "Leads"
    )
    notes = []
    if counted:
        notes.append(
            f"{counted} count by this rule: {named.get('rule') or 'the rule in your files'}."
            " The numbers of the last days can still rise, because people can act days"
            " after they click."
        )
    if quick:
        notes.append(
            f"This is a quick look at {many(quick, 'day')}. That’s too short to pick a"
            " winner."
        )
    currency = settings.get("currency", "")
    rows = [_ad(ad, covers, currency, counted, brand, guide) for ad in ads]
    count = lambda key: sum(key in row["shown"] for row in rows)
    ready, needs = count("ready"), count("needs")
    apart = sum(bool(ad["mixed"] and not ad["lacking"]) for ad in ads)
    summary = f"{many(len(ads), 'ad')} · {ready} ready"
    if needs:
        summary += f" · {needs} {'needs' if needs == 1 else 'need'} something"
    if apart:
        summary += f" · {apart} not compared"
    pages = axes(ads, brand, guide, lists)
    for page in pages:
        for group in page["groups"]:
            group["status"] = status(group, rule)
    time = over_time(ads)
    every = time["rows"]
    return dict(
        brand=brand["brand_name"],
        home=home,
        guide=f"{GUIDE}many-ads.md",
        docs=GUIDE,
        currency=currency,
        counted=counted or "",
        notes=notes,
        quick=quick,
        summary=summary,
        period=[every[0]["first"], every[-1]["last"]] if every else None,
        total=total(sums(ad["daily"].values()) for ad in ads),
        count={key: count(key) for key in COUNTS},
        time=time,
        changes=changes(ads),
        pages=pages,
        rule=rule,
        moved=moved(ads, rule),
        variety=variety(ads, brand, guide),
        check=to_check(ads, brand, guide),
        unlike=unlike(ads, brand, guide),
        briefs=list(briefs),
        fresh=list(fresh),
        labeller=settings.get("labeller", ""),
        next=_next(ads, command, sheet, waiting, briefs),
        commands=dict(
            labels=command("save-labels"),
            agent=command("tag-batch --model MODEL_ID --share-glossary --share-labels"),
            agree=command("save-labels --agree"),
            same=command("save-labels --same"),
            easy=command("save-labels --with assistant"),
            hosted=command("save-labels --with hosted"),
            briefs=command("next-briefs"),
            check=command('check-ad PICTURE --headline "…" --text "…"'),
            minimum=command("minimum-spend"),
        ),
        board=board,
        ads=rows,
        pics=covers,
    )


def render_ads(*args, **options):
    """The page as one file that needs no network."""
    data = ads_data(*args, **options)
    text = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    for sign in "<>&":  # Nothing in an ad's words can end the data early.
        text = text.replace(sign, f"\\u{ord(sign):04x}")
    here = Path(__file__)
    part = lambda name: here.with_name(name).read_text(encoding="utf8")
    style, script = part("ads.css"), part("ads.js")
    policy = (
        "default-src 'none'; img-src data:; "
        f"style-src 'sha256-{_hash(style)}'; script-src 'sha256-{_hash(script)}'; "
        "base-uri 'none'; form-action 'none'"
    )
    page = part("ads.html")
    for name, value in (
        ("policy", policy),
        ("title", e(data["brand"])),
        ("style", style),
        ("script", script),
        ("data", text),  # Last, so that an ad's words can't stand for another part.
    ):
        page = page.replace(f"@{name}@", value)
    return page
