"""My ads: a menu with every ad, its groups, a variety check and briefs. Offline."""

import base64
import hashlib
import json
import os
from decimal import Decimal
from html import escape as e
from pathlib import Path

from .ad_groups import (
    EDITABLE,
    PAGES,
    least,
    naming,
    only_platform,
    page_of,
    to_check,
    wait_for_yes,
    unlike,
    variety,
)
from .ad_store import confirmed, unsure
from .ad_questions import QUESTIONS
from .draft_answer import together
from .ads_data import figures, many, old_status, titles
from .ad_days import loaded
from .problems import MIXED as WHY, ONLY_META, catalog
from .signals_view import NOT_ASKED
from .workspace_html import GUIDE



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
        if first["sha256"] not in covers:
            return dict(art="Video")
        return dict(pics=[first["sha256"]], still=True)
    rows = [p["sha256"] for p in version["parts"] if p and p["sha256"] in covers]
    if not rows:
        return dict(art="Not shown. Its saved file is missing or was changed")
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
        elif part["media"] == "video":  # The page plays no video, so it names the file.
            row["said"].append(f"Its file is “{other['name']}”.")
        elif part["sha256"] in covers and version["permission"] == "documented":
            row["pic"] = part["sha256"]
        elif version["permission"] == "documented":
            row["said"].append("Not shown. Its saved file is missing or was changed.")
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


NUMBER_NAMES = dict(spend="spend", impressions="impressions", clicks="outbound clicks")


def todo(ad, version):
    rows = [text for _, text in version["gaps"]]
    empty = ad["results"]["empty"]
    if empty:
        more = f" and {len(empty) - 3} more" if len(empty) > 3 else ""
        names = [NUMBER_NAMES[key] for key in ad["results"]["gone"]]
        rows.append(
            f"{many(len(empty), 'day has', 'days have')} an empty cell in your results"
            f" ({', '.join(names)}): {', '.join(empty[:3])}{more}. Look"
            f" {'it' if len(empty) == 1 else 'them'} up in Ads Manager."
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
        # Only expose withheld reader roles on the private ad view. Do not
        # copy them to the supported offer or any measurement group.
        if key == "offer_type" and label.get("offer_status") == "unverified":
            raw = ((version.get("vision") or {}).get("axes") or {}).get(key, {})
            if raw.get("amounts"):
                label = dict(label, provisional_roles=raw["amounts"])
        rows.append(dict(label, key=key, title=title, name=name))
    return rows


def _ad(ad, title, covers, brand, guide):
    """One ad for the page, with its sentences. Its numbers come from ads_data.py."""
    version = ad["versions"][-1]
    mixed, ready, lacking = ad["mixed"], ad["ready"], ad["lacking"]
    state = "Needs something" if lacking else "Not compared" if mixed else "Ready"
    shown = ["all", "needs" if lacking else "" if mixed else "ready"]
    if ready and not ad["labelled"]:
        shown.append("unlabelled")
    if not ad["results"]["days"]:
        shown.append("no-results")
    notes = []
    if mixed:
        counts = " Its spend still counts in the total." if ad["counted"] else ""
        notes.append(WHY[mixed] + counts)
    if said := catalog(version.get("from_catalog")):
        notes.append(said)
    if only_platform(version):
        notes.append(ONLY_META)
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
    return dict(
        _art(version, covers),
        title=title,
        state=state,
        shown=[key for key in shown if key],
        todo=todo(ad, version),
        notes=notes,
        headline=version["headline"],
        text=version["text"],
        button=version["button"],
        page=page_of(version),
        cards=version["cards"] if any(version["cards"]) else [],
        others=_others(version, covers),
        versions=several if len(several) > 1 else [],
        revision=version["name"],
        observation={
            key: version["vision"].get(key)
            for key in (
                "model_ref",
                "prompt_version",
                "taxonomy_version",
                "observed_at",
            )
        }
        if version.get("vision")
        else None,
        labels=_labels(version, brand, guide),
    )


def _next(ads, command, sheet, waiting, briefs):
    """What to do now: the first thing that is still open, and what else waits."""
    needs = [a for a in ads if a["lacking"]]
    bare = [a for a in ads if a["ready"] and not a["labelled"]]
    done = [a for a in ads if a["sorted"]]
    said, line, to, see = [], "", "", ""
    if bare:
        verb = "ad is" if len(bare) == 1 else "ads are"
        said.append(
            f"{len(bare)} {verb} ready for labels. Labels put your ads in groups. Say"
            " “Label my ads” to your assistant. It starts with this command:"
        )
        line, to = command("save-labels"), "labels"
    elif open_ := wait_for_yes(ads):
        said.append(
            f"For {many(open_, 'ad')} it isn’t clear yet what {'it says' if open_ == 1 else 'they say'}"
            f" or who {'it speaks' if open_ == 1 else 'they speak'} to. One short answer"
            " from you puts them in their groups. Say “Ask me about the labels that aren’t"
            " clear” to your assistant. It starts with this command:"
        )
        line, to, see = command("save-labels"), "labels", "See these labels"
        if not briefs:
            said.append("After that, say “Suggest my next briefs”.")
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
        waiting = waiting[0].upper() + waiting[1:]
        said.append(f"{waiting} isn’t compared yet, because of what is missing.")
    if not said:
        said.append("Nothing is open. Add new results when you have them.")
    return dict(said=said, command=line, to=to, **(dict(see=see) if see else {}))


def ads_data(
    brand,
    ads,
    covers,
    settings,
    *,
    guide,
    command,
    lists=None,
    briefs=(),
    fresh=(),
    in_order=None,
    starts=(),
    opening_comparisons=(),
    message_reviews=None,
    message_review_notice=None,
    meta_signals=None,
    week=None,
    board=False,
    sheet=False,
    left_out=None,
    media_gaps=(),
    home="../index.html",
):
    """Everything the page shows. `command` turns words into the line a person types.

    The page adds up the numbers itself, for the days and ads someone chooses.
    """
    ads = sorted(ads, key=lambda ad: -Decimal(ad["results"]["spend"]))
    money = lambda spend: f"{settings.get('currency', '')} {spend:,.2f}"
    left_out = left_out or dict(spend=0, blank=0)
    waiting = any(left_out.values()) and (
        least(left_out["spend"], left_out["blank"], money) or "an unknown amount"
    )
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
    if said := old_status(ads, loaded(ads)):
        notes.append(said)
    found = figures(ads, brand, guide, lists, settings)
    called = titles(ads)
    rows = [
        _ad(ad, called[ad["ad"]], covers, brand, guide) | row
        for ad, row in zip(ads, found.pop("ads"))
    ]
    count = lambda key: sum(key in row["shown"] for row in rows)
    ready, needs = count("ready"), count("needs")
    apart = sum(bool(ad["mixed"] and not ad["lacking"]) for ad in ads)
    summary = f"{many(len(ads), 'ad')} · {ready} ready"
    if needs:
        summary += f" · {needs} {'needs' if needs == 1 else 'need'} something"
    if apart:
        summary += f" · {apart} not compared"
    return dict(
        found,
        brand=brand["brand_name"],
        home=home,
        guide=f"{GUIDE}many-ads.md",
        docs=GUIDE,
        counted=counted or "",
        notes=notes,
        summary=summary,
        open=variety(ads, brand, guide)["open"],
        check=to_check(ads, brand, guide),
        **({"left_open": left} if (left := to_check(ads, brand, guide, True)) else {}),
        unlike=unlike(ads, brand, guide),
        briefs=list(briefs),
        fresh=list(fresh),
        **({"fresh_pairs": together(fresh)} if len(fresh) > 1 else {}),
        **({"in_order": in_order} if in_order else {}),
        **({"starts": list(starts)} if starts else {}),
        **({"message_reviews": message_reviews} if message_reviews else {}),
        **(
            {"message_review_notice": message_review_notice}
            if message_review_notice
            else {}
        ),
        **(
            {"opening_comparisons": list(opening_comparisons)}
            if opening_comparisons
            else {}
        ),
        **({"week": week} if week else {}),
        meta=meta_signals or dict(state="not_asked", say=NOT_ASKED),
        labeller=settings.get("labeller", ""),
        corrections={
            key: [
                [v, naming(key, v, brand, guide)[0]]
                for v in values
                if v not in {"not_sorted", "unclear", "inapplicable", "original"}
            ]
            for key, values in (lists or {}).items()
            if key in EDITABLE
        },
        questions=[said for key, said in QUESTIONS.items() if key not in ("ad", "week")],
        next=_next(ads, command, sheet, waiting, briefs),
        commands=dict(
            labels=command("save-labels"),
            agent=command("tag-batch --model MODEL_ID --share-glossary --share-labels"),
            agree=command("save-labels --agree"),
            unknown=command("save-labels --unknown"),
            same=command("save-labels --same"),
            easy=command("save-labels --with assistant"),
            hosted=command("save-labels --with hosted"),
            briefs=command("next-briefs"),
            approve=command("next-briefs --approve FILE"),
            renew=command("next-briefs --renew"),
            check=command('check-ad PICTURE --headline "…" --text "…"'),
            ask=command("ask-ads"),
            minimum=command("minimum-spend"),
            goal=command("good-cost"),
            meta=command("meta-signals"),
        ),
        windows=os.name == "nt",  # Names in a command need other quotes there.
        board=board,
        ads=rows,
        pics=covers,
        media_gaps=list(media_gaps),
    )


def parts():
    """The style and the script of the page."""
    here = Path(__file__)
    part = lambda name: here.with_name(name).read_text(encoding="utf8")
    return part("ads.css"), part("ads_numbers.js") + part("ads.js")


def policy(styles, scripts, more="img-src data:"):
    """What the page may load: its own style and script by their hash, and `more`."""
    hashes = lambda texts: " ".join(f"'sha256-{_hash(text)}'" for text in texts)
    return (
        f"default-src 'none'; {more}; style-src {hashes(styles)};"
        f" script-src {hashes(scripts)}; base-uri 'none'; form-action 'none'"
    )


def as_data(value):
    """JSON for a page. Nothing in an ad's words can end the data early."""
    text = json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":"))
    for sign in "<>&":
        text = text.replace(sign, f"\\u{ord(sign):04x}")
    return text


def render_ads(*args, **options):
    """The page as one file that needs no network."""
    data = ads_data(*args, **options)
    text, (style, script) = as_data(data), parts()
    page = Path(__file__).with_name("ads.html").read_text(encoding="utf8")
    for name, value in (
        ("policy", policy([style], [script])),
        ("title", e(data["brand"])),
        ("style", style),
        ("script", script),
        ("data", text),  # Last, so that an ad's words can't stand for another part.
    ):
        page = page.replace(f"@{name}@", value)
    return page
