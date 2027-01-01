"""Group loaded ads by what they say and how they look, and add up their results.

Every ad is in one group of a page, so nothing goes missing. Only labels that passed
the evidence checks count. A total never calls an ad or a group a winner.
"""

import re
from decimal import ROUND_HALF_UP, Decimal
from difflib import SequenceMatcher
from hashlib import sha256
from urllib.parse import unquote

from .contracts import NOT_SORTED, ROOT, read, vocab
from .look_alike import edges, families, mark
from .evidence_basis import absence
from .offers import key as offer_key
from .offers import offer
from .quotes import differences, given
from .vision_audit import ABSTENTIONS, audit_unit, not_checked

# The label, its page in the menu and the question that page answers.
SAY = (
    ("messaging_theme", "Themes", "What do your ads talk about?"),
    ("need", "Customer questions", "Which question does each ad answer?"),
    ("intended_audience", "Audiences", "Who do your ads speak to?"),
    ("angle", "Reasons to care", "Why should someone care?"),
    ("offer_type", "Offers", "What do your ads offer?"),
    ("proof_type", "Proof", "What makes your ads believable?"),
)
LOOK = (
    ("hook_tactic", "Hooks", "What makes someone stop and look first?"),
    ("headline_tactic", "Headlines", "What kind of headline do your ads use?"),
    ("asset_type", "Picture types", "What kind of picture or video is it?"),
    ("visual_format", "Visual formats", "How is the picture or video set up?"),
    ("format", "Image or video", "Is it an image, a carousel or a video?"),
    ("seasonality", "Season", "Is there a moment, date or season in the ad?"),
)
MORE = (
    ("awareness_cue", "What people know", "How much does someone already know?"),
    ("story_structure", "Story", "How does the ad make its point?"),
    ("speaker_role", "Who speaks", "Who says it in the ad?"),
    ("visual_device", "On the screen", "What do you see that makes the point?"),
    ("page", "Landing pages", "Where does each ad lead?"),
)
SIDES = {"say": SAY, "look": LOOK, "more": MORE}
PAGES = SAY + LOOK + MORE
# Corrections are scoped to one existing observation. Offers have their own
# evidence and current-availability checks and cannot be changed this way.
EDITABLE = {key for key, *_ in PAGES} - {"page", "format", "offer_type"}
# These need no label. The kit reads them from the ad itself.
READ = ("format", "page")
# A field that each part of an ad has for itself. The first part that shows one counts.
PARTS = ("visual_device",)
# Labels that only depend on the picture. The others also depend on the words.
SEEN = ("asset_type", "visual_format", "visual_device")
# Answers that aren't an idea someone could still try.
NO_IDEA = {"none", "mixed", "other", *ABSTENTIONS, NOT_SORTED}
PAIRS = ("hook_tactic", "visual_format", "messaging_theme", "intended_audience")
MESSAGE = ("need", "intended_audience")
# What every group and comparison needs first. A yes to another label can wait.
ASKED_FIRST = (*MESSAGE, "messaging_theme")
MANY_OPEN = 0.2  # From this share of the ads on, most pages have little to show.
KNOWS = "awareness_cue"
# How marketers call these five. The IDs describe what the opening takes for granted.
KNOWN_AS = {
    "situation": "Unaware",
    "problem": "Problem aware",
    "approach": "Solution aware",
    "specific_offer": "Product aware",
    "decision": "Most aware",
}
FORMATS = {"static": "Image", "carousel": "Carousel", "video": "Video"}
LOOSE = {
    "@unclear": ("Not clear", "The ad itself doesn’t show this."),
    "@check": ("Needs your check", "The label is saved, but its proof isn’t strong."),
    "@none": ("No label yet", "Ask your assistant to label these ads."),
    "@nolink": ("No link", "These ads have no link, it isn’t loaded, or it’s only an address of Meta."),
}
# In a real account, the same text for another place shared over 80% of its words and
# other texts less. Very short texts are only the same if every word is.
SAME_WORDS, FEW = 0.8, 6
WHY = {
    "low_confidence": "The labeller wasn’t sure enough.",
    "missing_evidence": "Nothing in the ad was named as proof.",
    "incomplete_review": "The supplied material does not establish this answer.",
    "needs_quote": "It doesn’t give the exact words from the ad.",
    "needs_headline": "This has to come from the headline.",
    "needs_visual": "This has to come from the picture.",
    "needs_opening": "This has to come from the start of the ad.",
    "needs_action_cue": "This has to come from the button or the words.",
    "needs_content": "This has to come from the words or the picture.",
    "needs_attributed_words": "This has to come from what someone says or writes.",
    "needs_pixels": "This has to come from what you see in the picture.",
    "needs_matching_visual": "This has to come from that part of the picture.",
    "annotation_gap": "The labeller didn’t look at the whole video.",
}
WHERE = {
    "pixels": "in the picture",
    "ocr": "words in the picture",
    "headline": "headline",
    "primary": "post text",
    "platform_cta": "button",
    "speech": "spoken words",
    "sound": "sound",
    "sequence": "order of the cards",
    "destination": "link",
}


def plain_guide():
    """A short sentence for each label, for a person and not for a model."""
    return read(ROOT / "config/plain-labels.json")


def choices(brand, tax):
    """What a label of this workspace can be, for each field."""
    lists = vocab(brand, tax)
    return {**lists["axes"], **lists["frames"]}


def words(value):
    """still_scene → Still scene"""
    return value.replace("_", " ").capitalize()


def labels(unit, minimum, agreed=None, settled=None, unknown=None):
    """Each label of an ad, whether it counts, and what in the ad it came from.

    `agreed` holds the unsure labels that a person said are right. For an offer, that
    is about one sentence of this ad. `settled` holds what a person chose for look-alike
    ads, next to the label that was there at the time. Never for an offer. `unknown` holds
    the unsure labels that a person couldn't tell either, so nobody asks for them again.
    """
    vision = unit["vision"]
    if not vision:
        return None
    audit, found = audit_unit(unit, minimum), {}
    promise = offer(unit)
    notes = {e["id"]: e for e in vision["evidence"]}
    rows = [
        (axis, tag, audit["axis_issues"].get(axis))
        for axis, tag in vision["axes"].items()
    ]
    for axis in PARTS:
        seen = [
            (axis, part["tags"][axis], checked["tag_issues"].get(axis))
            for part, checked in zip(vision["segments"], audit["segments"])
            if axis in part["tags"]
        ]
        clear = [row for row in seen if row[2] not in ABSTENTIONS]
        rows += (clear or seen)[:1]
    for axis, tag, issue in rows:
        state = "sure"
        if issue:
            state = issue if issue in ABSTENTIONS else "check"
        answer = tag["value"]
        blocked = issue == "incomplete_review"
        if axis == "offer_type" and state == "check":
            # A person's yes is about exactly what stood there. It settles a doubt, but
            # it can't stand in for evidence that is missing.
            answer += f":{offer_key(unit)}"
            blocked |= issue not in ("low_confidence", "offer_needs_check")
            blocked |= bool(promise and promise["doubt"] and not promise["ask"])
        yes = state == "check" and not blocked and (agreed or {}).get(axis) == answer
        found[axis] = dict(
            value=tag["value"],
            state="sure" if yes else state,
            seen=[
                [WHERE.get(notes[k]["source"], notes[k]["source"]), notes[k]["note"]]
                for k in tag["evidence_ids"]
                if k in notes
            ],
        )
        if axis == "offer_type" and promise and (yes or state == "sure"):
            found[axis]["offer"] = {
                k: tag.get(k) for k in ("full_sentence", "condition", "source_kind")
            }
            if "amounts" in tag:
                found[axis]["offer"]["amounts"] = tag["amounts"]
            if tag.get("not_terms"):
                found[axis]["offer"]["not_terms"] = tag["not_terms"]
        if yes:
            found[axis]["agreed"] = True
        given, chosen = (settled or {}).get(axis, (None, None))
        if axis == "offer_type":  # A choice for two ads can't be about one sentence.
            given = None
        # A person's other value also settles a label that only waited for their yes.
        waits = found[axis]["state"] == "check" and not blocked and chosen != given
        if given == tag["value"] and (found[axis]["state"] == "sure" or waits):
            found[axis]["settled"] = given
            if chosen != given:
                changed = dict(
                    value=chosen,
                    state="sure",
                    seen=[],
                    agreed=True,
                    chosen=True,
                    original=given,
                    original_seen=found[axis]["seen"],
                )
                found[axis].update(changed)
        elif state == "check" and not yes:
            found[axis]["why"] = WHY.get(issue, "What it points to can’t prove it.")
            if gaps := audit["unchecked_sources"].get(axis):
                found[axis]["why"] = (
                    "Timing unverified. Check "
                    + ", ".join(gaps)
                    + " before calling this ad evergreen."
                    if axis == "seasonality"
                    else not_checked(gaps)
                )
            if answer != tag["value"]:
                found[axis]["answer"] = answer
                if promise:
                    found[axis]["sentence"] = promise["sentence"]
                    found[axis]["why"] = promise["doubt"] or found[axis]["why"]
        row = found[axis]
        if row["state"] == "check" and (unknown or {}).get(axis) == answer:
            row["unknown"] = True
        if blocked:
            row["needs_evidence"] = True
        observed = (
            row["value"]
            if row["state"] == "sure"
            else audit["descriptive_axes"].get(axis)
        )
        row["evidence_state"] = (
            "unknown"
            if observed is None
            else "absent"
            if absence(axis, observed)
            else "present"
        )
        if observed is not None:
            row["descriptive_value"] = observed
        if axis in audit["checked_sources"] and not row.get("chosen"):
            row["checked_sources"] = list(
                dict.fromkeys(
                    WHERE.get(notes[k]["source"], notes[k]["source"])
                    + (f" · part {notes[k]['part']}" if notes[k].get("part") else "")
                    for k in audit["checked_sources"][axis]
                )
            )
        if axis == "offer_type":
            row["offer_status"] = (
                "unknown"
                if observed is None
                else "unverified"
                if row["state"] != "sure"
                else "not_offered"
                if observed == "none"
                else "available"
            )
            # Campaign eligibility and a reader's creative observation are
            # independent. A clipped minimum may still be a discount hook.
            row["creative_offer"] = (
                observed
                if row["evidence_state"] == "present" and tag.get("offers_now") != "no"
                else None
            )
            row["commercially_supported"] = (
                row["offer_status"] == "available" and row["creative_offer"] is not None
            )
    return found


def sums(days):
    """What some days add up to, in a form that adds up again without mistakes."""
    row = dict(
        days=0, spend=Decimal(0), seen=0, drawn=0, known=0, paid=Decimal(0), unknown=0
    )
    row.update(count=0, impressions=0, clicks=0, bare=0, blank=0, unseen=0, unclicked=0)
    for day in days:
        spend = Decimal(day["spend"] or 0)
        row["days"] += 1
        row["spend"] += spend
        row["blank"] += day["spend"] is None
        row["impressions"] += day["impressions"] or 0
        row["unseen"] += day["impressions"] is None
        row["clicks"] += day["clicks"] or 0
        row["unclicked"] += day["clicks"] is None
        if day["impressions"] is not None and day["clicks"] is not None:
            row["seen"] += day["impressions"]  # The click rate needs both.
            row["drawn"] += day["clicks"]
        row["unknown"] += bool(day.get("unknown"))
        if day["leads"] is not None:
            row["known"] += 1
            row["count"] += day["leads"]
            row["paid"] += spend
            row["bare"] += day["spend"] is None
    return row


def least(value, gone, say=lambda value: value):
    """A number as far as it's known: all of it, at least a part, or None.

    `gone` is how many days have no number. They can hide some, so it's never just 0.
    """
    if not gone or value is None:
        return None if value is None else say(value)
    return f"at least {say(value)}" if Decimal(value) else None


def known(row, money=lambda value: value):
    """The spend and the results of a row for an answer, and what is missing in them."""
    gone = dict(days_without_spend=row["blank"], days_without_results=row["unknown"])
    return dict(
        spend=least(row["spend"], row["blank"], money),
        results=least(row["results"], row["unknown"]),
        **{key: days for key, days in gone.items() if days},
    )


CLICK_GAPS = (
    "Some days lack impressions or outbound clicks. The full click rate is unknown"
    " for affected rows. click_rate_on_paired_days uses only days with both numbers."
    " Leave these partial rates out of comparisons."
)


def click_numbers(row, rate):
    """Keep the rate for paired days separate from a complete rate."""
    missing = dict(
        days_without_impressions=row["unseen"], days_without_clicks=row["unclicked"]
    )
    gaps = {key: days for key, days in missing.items() if days}
    if not gaps:
        return dict(click_rate=rate)
    return dict(click_rate=None, click_rate_on_paired_days=rate, **gaps)


def share_said(part, blank):
    """A share for an answer. It says if it's only a share of the spend that is known."""
    if part is None or not blank:
        return dict(share_of_spend=percent(part))
    return dict(share_of_spend=None, share_of_known_spend=percent(part))


def percent(value, places=0):
    """A part of 1 in percent. A half goes up, as it does on the page."""
    if value and not places and value < 0.01:
        return "under 1%"  # A little isn't nothing.
    if value is None:
        return None
    # str gives 0.145 for 29 of 200. The number itself is a little less than that.
    exact = Decimal(str(value)) * 100
    said = exact.quantize(Decimal(1).scaleb(-places), ROUND_HALF_UP)
    return f"{said}%"


def spent(ads):
    """All that the ads spent, for `share`.

    Also on days that belong to no version and on earlier versions. So a share fits the
    total that people see, and the page, an answer and the briefs say the same one.
    """
    return [sums(ad["daily"].values()) for ad in ads]


def share(some, everything):
    """Which part of the spend some rows have, or None if nobody can tell.

    A day without a number for spend leaves the part of its ad open. That's never 0%.
    If only other ads miss a number, this is the part of the spend that is known.
    """
    some, everything = list(some), list(everything)
    # The line for a page has rounded its spend, and keeps the exact one next to it.
    exact = lambda row: Decimal(row.get("exact", row["spend"]))
    whole = sum(map(exact, everything))
    if not whole or any(row["blank"] for row in some):
        return None
    return float(sum(map(exact, some)) / whole)


def amount(value):
    """An amount as text. Less than a cent keeps its places, because it isn't nothing."""
    return format(value, ".6f" if 0 < value < Decimal("0.01") else ".2f")


def open_days(days):
    """The days that are in no group, with their spend as far as it's known."""
    row = sums(days)
    return dict(days=row["days"], spend=amount(row["spend"]), blank=row["blank"])


def total(rows):
    """One line for a page. The cost stays open if a day could hide a result."""
    rows = list(rows)
    add = lambda key: sum(row[key] for row in rows)
    fair = add("count") and not add("unknown") and not add("bare")
    paid = sum((row["paid"] for row in rows), Decimal(0))
    spend = sum((row["spend"] for row in rows), Decimal(0))
    each = paid / add("count") if fair else None
    return dict(
        days=add("days"),
        spend=amount(spend),
        exact=format(spend, ".6f"),  # For shares and sums. Nobody reads this one.
        blank=add("blank"),  # So many days without a number for spend.
        impressions=add("impressions"),
        unseen=add("unseen"),  # The same for impressions, and for clicks.
        clicks=add("clicks"),
        unclicked=add("unclicked"),
        ctr=add("drawn") / add("seen") if add("seen") else None,
        known=add("known"),
        # The most days with results that one of these ads has.
        longest=max((row["known"] for row in rows), default=0),
        results=add("count") if add("known") else None,
        unknown=add("unknown"),
        # Spend on days without a number of results isn't what a result cost.
        paid=format(paid, ".6f"),
        each=amount(each) if fair else None,  # A click can cost less than a cent.
    )


def _versions(ads):
    return [(ad, version) for ad in ads for version in ad["versions"]]


def _sorted(rows):
    return sorted(rows, key=lambda row: (-row[1]["sums"]["spend"], row[1]["name"]))


def naming(axis, value, brand, guide):
    """The name of a group and a sentence about it."""
    if value in LOOSE:
        return LOOSE[value]
    if axis == "need":
        return brand["needs"].get(value, words(value)), ""
    if axis == "format":
        return FORMATS.get(value, words(value)), ""
    if axis == "page":
        return value, ""
    if axis in ("intended_audience", "messaging_theme"):
        field = "audience_labels" if axis == "intended_audience" else "theme_labels"
        about = brand.get(field, {}).get(value, "")
        same = about.casefold().strip(" .") == words(value).casefold()
        return words(value), "" if same else about
    about = guide.get(axis, {}).get(value, "")
    if axis == KNOWS:
        return KNOWN_AS.get(value, words(value)), about
    if value == "none":
        single = {"hook_tactic": "hook", "offer_type": "offer", "proof_type": "proof"}
        single["speaker_role"] = "speaker"
        return f"No {single.get(axis, 'clear type')}", about
    return words(value), about


# Meta writes one of these for an ad that opens a form, a chat or a profile. Eight ads with
# it don't share a page, and nobody can tell from it where they lead.
NO_PAGE = {
    *("fb.me", "m.me", "wa.me", "ig.me", "facebook.com", "instagram.com", "messenger.com"),
    *("fb.com", "web.facebook.com", "m.facebook.com", "l.facebook.com", "www.facebook.com"),
    *("l.instagram.com", "www.instagram.com"),
    *("whatsapp.com", "api.whatsapp.com"),
}


def page_of(version):
    """Where an ad leads. Ads from before the kit kept the page only have the site."""
    page = version.get("page") or version.get("host")
    if page in (None, "none") or page.strip("/").casefold() in NO_PAGE:
        return ""
    return _CODED.sub(_letters, page)


# “caf%C3%A9” is how a link writes “café”. Signs such as %2F keep their code.
_CODED = re.compile(r"(?:%[89A-Fa-f][0-9A-Fa-f])+")


def _letters(found):
    said = unquote(found[0], errors="replace")
    return said if said.isprintable() and "\ufffd" not in said else found[0]


def only_platform(version):
    """If the link of an ad is only Meta's own address, so its page isn't known."""
    page = version.get("page") or version.get("host") or ""
    return page.strip("/").casefold() in NO_PAGE


def _group_of(axis, version):
    if axis == "format":
        return version["format"]
    if axis == "page":
        return page_of(version) or "@nolink"
    if version["mixed"]:
        return None  # Nobody can tell which mix people saw.
    label = (version["labels"] or {}).get(axis)
    if not label:
        return "@none"
    return label["value"] if label["state"] == "sure" else _loose(label["state"])


def _loose(state):
    return "@check" if state == "check" else "@unclear"


def members(ads, axis, value):
    """The ads that are in one group, with any of their versions."""
    found = {ad["ad"] for ad, v in _versions(ads) if _group_of(axis, v) == value}
    return [ad for ad in ads if ad["ad"] in found]


def parts_of(rows):
    """What each ad adds to a row, for `judge` in ad_patterns.py."""
    return [(ad["ad"], version["sums"]) for ad, version in rows]


def together(ads, axis, value, brand, guide, judge=None):
    """The other labels of the ads in one group, each with what those ads did."""
    rows, found = _sorted(_versions(ads)), {}
    inside = [row for row in rows if _group_of(axis, row[1]) == value]
    for other in PAIRS:
        parts = {}
        for ad, version in inside if other != axis else ():
            label = _group_of(other, version) or "@"
            if not label.startswith("@"):
                parts.setdefault(label, []).append((ad, version))
        if parts:
            found[other] = [
                dict(
                    total(version["sums"] for _, version in some),
                    value=label,
                    name=naming(other, label, brand, guide)[0],
                    ads=[version["name"] for _, version in some],
                    **(dict(status=judge(parts_of(some))) if judge else {}),
                )
                for label, some in parts.items()
            ]
    return found


def whole(ad):
    """Every version of an ad, also if only some of its days were chosen."""
    return ad.get("whole", ad["versions"])


def candidates(ad):
    """For each day, the versions that may have run. Only one of them is sure."""
    found = {key: [] for key in ad["daily"]}
    for version in whole(ad):
        for key in (*version["on"], *version.get("maybe", ())):
            if key in found:
                found[key].append(version)
    return found


def _open(axis, ads):
    """The days around a change, when nobody knows which version ran.

    If all versions that may have run lead to the same page, or are all images, the day
    still counts there. The others belong to no group, so their spend is named.
    """
    rows, rest = [], []
    for ad in ads:
        mine = {}
        for key, some in candidates(ad).items():
            values = {_group_of(axis, version) for version in some}
            if len(some) == 1:
                continue
            if len(values) == 1:
                mine.setdefault(values.pop(), (some[-1], []))[1].append(
                    ad["daily"][key]
                )
            else:
                rest.append(ad["daily"][key])
        for value, (version, days) in mine.items():
            rows.append((value, ad, dict(version, sums=sums(days))))
    return rows, rest


def _left(axis, ads, lists, brand, guide):
    """What no ad has tried yet. Empty as long as no ad has a label for it."""
    if axis == "format":
        used = {version["format"] for _, version in _versions(ads)}
        values = FORMATS if ads else ()
    else:
        found = [(v["labels"] or {}).get(axis) for _, v in _versions(ads)]
        # An unsure label may still turn out to be right.
        used = {f["value"] for f in found if f and f["state"] in ("sure", "check")}
        values = lists.get(axis, ()) if used else ()
    rows = [(v, *naming(axis, v, brand, guide)) for v in values]
    return [
        dict(value=value, name=name, about=about)
        for value, name, about in rows
        if value not in used | NO_IDEA
    ]


def _short(rows, ads):
    """Leave out the site if every page is on the same one."""
    pages = {page_of(version) for _, version in _versions(ads)} - {""}
    if len({page.partition("/")[0] for page in pages}) == 1:
        for row in rows:
            _, slash, path = row["value"].partition("/")
            if not row["value"].startswith("@"):
                row.update(name=slash + path or "Home page", about=row["value"])


def axes(ads, brand, guide, lists=None, every=None, judge=None):
    """Each page of the menu with its groups, the one with the most spend first.

    `judge` comes from ad_patterns.py and says what the ads of a group show together.

    `lists` holds the choices of this workspace. A field it doesn't have gets no page.
    `every` holds all loaded ads if `ads` are only some of them. What nobody has tried
    yet, and how a page is called, doesn't depend on that choice.
    """
    every = ads if every is None else every
    pages, everything = [], spent(ads)
    for key, title, question in PAGES:
        if lists is not None and key not in lists and key not in READ:
            continue
        groups = {}
        for ad, version in _sorted(_versions(ads)):
            if value := _group_of(key, version):
                groups.setdefault(value, []).append((ad, version))
        more, rest = _open(key, ads) if key in READ else ([], [])
        for value, ad, version in more:
            groups.setdefault(value, []).append((ad, version))
        rows = []
        for value, found in groups.items():
            name, about = naming(key, value, brand, guide)
            rows.append(
                dict(
                    total(v["sums"] for _, v in found),
                    value=value,
                    name=name,
                    about=about,
                    ads=list(dict.fromkeys(v["name"] for _, v in found)),
                    count=len({ad["ad"] for ad, _ in found}),
                    running=len({ad["ad"] for ad, _ in found if ad["running"]}),
                    share=share((v["sums"] for _, v in found), everything),
                )
            )
            if judge:
                loose = value.startswith("@")
                rows[-1]["status"] = None if loose else judge(parts_of(found))
        if key == "page":
            _short(rows, every)
        order = list(LOOSE)
        rows.sort(
            key=lambda r: (
                order.index(r["value"]) + 1 if r["value"] in order else 0,
                -Decimal(r["spend"]),
                -r["count"],
            )
        )
        pages.append(
            dict(
                key=key,
                title=title,
                question=question,
                side=next(s for s, p in SIDES.items() if (key, title, question) in p),
                groups=rows,
                left=_left(key, every, lists or {}, brand, guide),
                open=open_days(rest),
            )
        )
    return pages


def _share(rows, everything):
    return share([version["sums"] for _, version in rows], everything)


def fingerprint(version):
    """What an ad's first picture looks like, or which file it is. None without one."""
    part = next((p for p in version["parts"] if p), None)
    return part and mark(part)


def cards(version):
    """The marks of all its pictures, in their order."""
    return [mark(part) for part in version["parts"] if part]


def _alike(rows):
    """Ads with nearly the same first picture. The rows keep their order in a family."""
    first, found = families(filter(None, (fingerprint(v) for _, v in rows))), {}
    for row in rows:
        if look := fingerprint(row[1]):
            found.setdefault(first[look], []).append(row)
    return [*found.values()]


def _edges(rows, groups):
    """Two ads with pictures near each other that no group names together.

    One ad stands for all that have the same picture. `groups` holds the names of each.
    """
    names = {}
    for name, version in sorted((v["name"], v) for _, v in rows):
        for look in cards(version):
            names.setdefault(look, []).append(name)
    together = [{*group} for group in groups]
    pairs = set()
    for one, two in edges(names, families(names)):
        apart = (
            (mine, other)
            for mine in names[one]
            for other in names[two]
            if mine != other and not any({mine, other} <= some for some in together)
        )
        pairs.add(tuple(sorted(next(apart, ()))))
    return [[*pair] for pair in sorted(pairs - {()})]


def _reused(rows, alike):
    """Ads that share a picture which their first pictures don't show.

    So a carousel with the cards of another ad is named too, in any order of the cards.
    """
    first = families(look for _, version in rows for look in cards(version))
    family = {v["name"]: n for n, found in enumerate(alike) for _, v in found}
    pictures, shared = {}, {}
    for _, version in rows:
        for look in cards(version):
            pictures.setdefault(first[look], set()).add(version["name"])
    for names in pictures.values():
        if len({family[name] for name in names}) > 1:
            key = tuple(sorted(names))
            shared[key] = shared.get(key, 0) + 1
    return [dict(ads=[*names], pictures=n) for names, n in sorted(shared.items())]


def _places(found, brand):
    """The places these ads ran in, if there is more than one."""
    here = {version.get("market") for _, version in found}
    places = [place for place in brand["locations"] if place in here]
    return [words(place) for place in places] if len(places) > 1 else []


def answer_for(name, key, label):
    """What somebody says to agree to a label. An offer is about one sentence of one ad."""
    if "answer" in label:
        return f"{name}:{key}={label['answer']}"
    return f"{key}={label['value']}"


def asked(answer, names):
    """What a yes to this row says. It ends with a short code for the ads it was about.

    An ad that gets the same label later changes the code. So an old yes never counts for
    an ad that nobody asked about.
    """
    code = sha256(" ".join([answer, *sorted(names)]).encode()).hexdigest()[:6]
    return f"{answer}@{code}"


def _waits(label, unknown=False):
    """If a person can settle this label. What they don't know either waits no more."""
    return bool(
        label
        and label["state"] == "check"
        and not label.get("needs_evidence")
        and bool(label.get("unknown")) == unknown
    )


def to_check(ads, brand, guide, unknown=False):
    """The unsure labels, one row for each label with the ads that have it.

    With `unknown` it's only those that the person couldn't tell either.

    Two ads can offer the same thing with other words around it, so each offer has a row
    of its own. “No offer” has no terms to mix up, so it is one question for all of them.
    """
    rows = {}
    for ad in ads:
        for version in ad["versions"]:
            for key, title, _ in PAGES:
                label = (version["labels"] or {}).get(key)
                if _waits(label, unknown):
                    value = label["value"]
                    answer = answer_for(version["name"], key, label)
                    if (key, value) == ("offer_type", "none"):
                        answer = f"{key}={value}"
                    row = rows.setdefault(
                        answer,
                        dict(
                            key=key,
                            title=title,
                            value=value,
                            name=naming(key, value, brand, guide)[0],
                            why=label["why"],
                            answer=answer,
                            sentence=label.get("sentence", ""),
                            ads=[],
                        ),
                    )
                    row["ads"].append(version["name"])
    for row in rows.values():
        # An offer already names its ad and its sentence.
        alone = row["answer"].startswith(f"{row['ads'][0]}:")
        row["yes"] = row["answer"] if alone else asked(row["answer"], row["ads"])
    # Everything that compares messages needs the question, and then who it's for.
    first = lambda key: ASKED_FIRST.index(key) if key in ASKED_FIRST else len(rows)
    return sorted(rows.values(), key=lambda r: (first(r["key"]), -len(r["ads"])))


def waiting(ads, keys=ASKED_FIRST, unknown=False):
    """How many ads have one of these labels, but nobody is sure enough of it."""
    newest = [ad["versions"][-1]["labels"] or {} for ad in ads]
    return sum(any(_waits(labels.get(key), unknown) for key in keys) for labels in newest)


def wait_for_yes(ads):
    """The ads whose question, audience or theme waits for a person, if they are many.

    A careful labeller is often not sure enough. One short answer then fills the groups,
    so it comes before what those groups could say.
    """
    labelled = sum(bool(ad["versions"][-1]["labels"]) for ad in ads)
    found = waiting(ads)
    return found if found >= MANY_OPEN * labelled else 0


def tokens(*texts):
    """The words of what an ad says. `given` in quotes.py leaves out a missing field.

    This only finds texts that are nearly the same. It leaves out every sign, so 20% and
    $20 look alike here. `differences` in quotes.py tells what isn't the same.
    """
    # “5 280 $”, “5,280 $” and “5280 $” are one amount.
    said = _THOUSANDS.sub(lambda hit: re.sub(r"\D", "", hit[0]), " ".join(texts))
    return re.findall(r"\w+", said.casefold())


_THOUSANDS = re.compile(r"(?<![\w.,])\d{1,3}(?:[ \u00a0\u202f.,’']\d{3})+(?![\w]|[.,]\d)")


def same_words(one, two):
    """If two lists of words say nearly the same, such as for two towns.

    The matcher can find less in one direction than in the other, so both count.
    """
    if not one or not two:
        return False
    if min(len(one), len(two)) < FEW:
        return one == two
    return any(
        SequenceMatcher(None, *pair, autojunk=False).ratio() >= SAME_WORDS
        for pair in ((one, two), (two, one))
    )


def by_words(rows, said):
    """Rows that say nearly the same, each set in the order of the rows.

    The texts are compared in the order of their letters. So who belongs together never
    depends on the spend or on which ad came first.
    """
    first, sets = {}, {}
    for mine in sorted({tuple(said(row)) for row in rows}):
        among = (one for one in sets if _maybe(mine, one) and same_words(mine, one))
        first[mine] = next(among, mine)
        sets.setdefault(first[mine], set(mine))
    found = {}
    for row in rows:
        found.setdefault(first[tuple(said(row))], []).append(row)
    return [*found.values()]


def _maybe(one, two):
    """The careful comparison is slow, so most pairs drop out on their shared words."""
    if not one or not two:
        return False
    there = set(two)
    return 2 * sum(word in there for word in one) >= SAME_WORDS * (len(one) + len(two))


def _texts(version, key):
    """What an ad says, as far as this label is about it."""
    fields = ("headline",) if key == "headline_tactic" else ("headline", "text")
    return [given(field, version[field]) for field in fields]


def _apart(rows, key):
    """The words that look-alike ads don't share. They can be why the labels differ."""
    said = lambda v: " … ".join(filter(None, _texts(v, key)))
    (_, first), *others = sorted(rows, key=lambda row: row[1]["name"])
    found = []
    for _, other in others:
        for mine, theirs in differences(said(first), said(other)):
            pair = ((mine, first["name"]), (theirs, other["name"]))
            some = [f"“{text}” in {name}" for text, name in pair if text]
            found.append(" and ".join(some) if len(some) == 2 else "only " + some[0])
    return found


def _by_words(rows, key):
    """Split ads with one picture by what they say. A headline label needs only that."""
    return by_words(rows, lambda row: tokens(*_texts(row[1], key)))


def unlike(ads, brand, guide):
    """Look-alike ads whose labels differ, one row for each label.

    Only labels that should be the same are compared: those about the picture, and for
    ads that also say nearly the same, those about the words. Not offers: “a free trial”
    and “no free trial” are nearly the same words.
    """
    rows, pages = [], [page for page in PAGES if page[0] != "offer_type"]
    for family in _alike([(ad, ad["versions"][-1]) for ad in ads]):
        for key, title, _ in pages if len(family) > 1 else ():
            for found in [family] if key in SEEN else _by_words(family, key):
                options, open_ = {}, False
                for _, version in found:
                    label = (version["labels"] or {}).get(key)
                    if label and label["state"] == "sure":
                        options.setdefault(label["value"], []).append(version["name"])
                        open_ = open_ or "settled" not in label
                if len(options) < 2 or not open_:
                    continue
                named = [
                    dict(value=v, name=naming(key, v, brand, guide)[0], ads=names)
                    for v, names in options.items()
                ]
                named.sort(key=lambda option: -len(option["ads"]))
                first = min(name for names in options.values() for name in names)
                row = dict(id=first, key=key, title=title, options=named)
                row["differ"] = [] if key in SEEN else _apart(found, key)
                rows.append(row)
    return sorted(rows, key=lambda row: -sum(len(o["ads"]) for o in row["options"]))


def _knows(rows, all_):
    """How much of the spend expects people to know nothing, a little or a lot."""
    parts = {}
    for row in rows:
        value = _group_of(KNOWS, row[1])
        name = KNOWN_AS.get(value, "Not clear")
        parts.setdefault(name, []).append(row)
    order = [*KNOWN_AS.values(), "Not clear"]
    return [[name, _share(parts[name], all_)] for name in order if name in parts]


def _grid(rows, everything, messages, brand, guide):
    """Each question next to each audience, with what the ads in between got."""
    lists = [
        [key for key in keys if key != NOT_SORTED]
        for keys in (brand["needs"], brand["audiences"])
    ]
    if not messages:
        return None
    told = [_group_of(KNOWS, version) or "@none" for _, version in rows]
    told = any(not value.startswith("@") for value in told)
    here = [row for found in messages.values() for row in found]
    names = {version["name"] for _, version in here}
    apart = [row for row in rows if row[1]["name"] not in names]
    cell = lambda found: (
        found
        and dict(
            count=len(found),
            share=_share(found, everything),
            knows=_knows(found, everything) if told else [],
            ads=[version["name"] for _, version in found],
        )
    )
    return dict(
        columns=[naming(MESSAGE[1], who, brand, guide)[0] for who in lists[1]],
        rows=[
            dict(
                name=naming(MESSAGE[0], need, brand, guide)[0],
                cells=[cell(messages.get((need, who))) for who in lists[1]],
                # They answer it too. Only who they speak to isn't clear.
                open=[v["name"] for _, v in apart if _group_of(MESSAGE[0], v) == need],
            )
            for need in lists[0]
        ],
        missing=len(apart),
        apart=_share(apart, everything),
    )


def coverage(ads):
    """How many ads and versions there are, and how many of each have labels.

    For an ad, its newest version counts, as in the groups of My ads.
    An ad that somebody edited is one ad with two versions. An idea is only new next to
    the ads whose question and audience are clear.
    """
    versions = [version for _, version in _versions(ads)]
    clear = lambda version: all(
        not (_group_of(axis, version) or "@none").startswith("@") for axis in MESSAGE
    )
    return dict(
        ads=len(ads),
        ready=sum(bool(ad["versions"][-1]["ready"]) for ad in ads),
        labelled=sum(bool(ad["versions"][-1]["labels"]) for ad in ads),
        clear=sum(clear(ad["versions"][-1]) for ad in ads),
        versions=len(versions),
        versions_labelled=sum(bool(version["labels"]) for version in versions),
    )


def variety(ads, brand, guide):
    """How many really different pictures and messages there are behind the ads.

    A message is the question an ad answers and the audience it speaks to.

    It looks at the newest version of each ad. look_alike.py says when two pictures count
    as one. This isn't a score from Meta.
    """
    rows, everything = _sorted([(ad, ad["versions"][-1]) for ad in ads]), spent(ads)
    alike = _alike(rows)
    messages, unknown = {}, 0
    for row in rows:
        values = tuple(_group_of(axis, row[1]) or "@none" for axis in MESSAGE)
        if any(value.startswith("@") for value in values):
            unknown += 1
        else:
            messages.setdefault(values, []).append(row)
    family = lambda found, **more: dict(
        more, ads=[v["name"] for _, v in found], share=_share(found, everything)
    )
    labelled = any(version["labels"] for _, version in rows)
    lists = dict(
        need=[k for k in brand["needs"] if k != NOT_SORTED],
        messaging_theme=[k for k in brand["themes"] if k != NOT_SORTED],
        intended_audience=[k for k in brand["audiences"] if k != NOT_SORTED],
    )
    if not labelled:
        lists = {}
    open_ = {}
    for axis, values in {**lists, "format": FORMATS}.items():
        used = {_group_of(axis, version) for _, version in rows}
        if left := [v for v in values if v not in used]:
            open_[axis] = [naming(axis, v, brand, guide)[0] for v in left]
    shared = _reused(rows, alike)
    named = [[v["name"] for _, v in found] for found in alike]
    return dict(
        ads=len(rows),
        pictures=len(alike),
        no_picture=len(rows) - sum(map(len, alike)),
        alike=[
            family(found, places=_places(found, brand))
            for found in alike
            if len(found) > 1
        ],
        edges=_edges(rows, [*named, *(row["ads"] for row in shared)]),
        reused=shared,
        messages=len(messages),
        message_unknown=unknown,
        same_message=[
            family(
                found,
                places=_places(found, brand),
                says=[naming(a, v, brand, guide)[0] for a, v in zip(MESSAGE, values)],
            )
            for values, found in sorted(
                messages.items(),
                key=lambda item: -sum(v["sums"]["spend"] for _, v in item[1]),
            )
            if len(found) > 1
        ],
        open=open_,
        grid=_grid(rows, everything, messages, brand, guide),
    )
