"""Meta's own signals next to the kit's view, for My ads and for ask-ads.

Both show what this module says, so the page and an answer can't differ. Every value is
Meta's own word. The kit never says if a label or a score is good, because Meta doesn't
publish that. What an ad set got stays with the ad set.
"""

import re
import sys
from datetime import date
from pathlib import Path

from . import meta_signals
from .ad_days import holes, loaded, periods
from .ad_groups import variety
from .ad_status import FEW, moved
from .ads_data import many, plain_name
from .meta_signals import DATA, FATIGUE, FATIGUED, GIVEN, LABEL, SCORE

FRESH = 7  # Days after which a reading counts as old, also if no newer results came.
LINES = 40  # Of one value on the page. The saved file has all of it.
TITLES = {
    LABEL: "Diversity label",
    SCORE: "Diversity score",
    DATA: "Diversity details",
    FATIGUE: "Fatigue summary",
    FATIGUED: "Ads listed as fatigued",
}
STATES = {
    "given": ("Given by Meta", ""),
    "zero": ("Zero", "Meta gave the number 0. That isn’t the same as no data."),
    "empty": ("No data", "Meta took the question and gave nothing back."),
    "unsupported": (
        "Not available",
        "Meta refused this field at this level. This API version or this account may not"
        " have it.",
    ),
    "not_permitted": (
        "Not permitted",
        "Your Meta access may not read this field. Your results don’t need it.",
    ),
    "limited": (
        "Not read, Meta’s limit",
        "Meta limits how often anyone can ask, so the kit stopped. Ask again later.",
    ),
    "failed": ("Not read", "Meta couldn’t answer just then. Ask again later."),
    "malformed": (
        "Not usable",
        "Meta answered in a form the kit doesn’t know, so it shows no value.",
    ),
    "too_large": ("Not usable", "Meta’s answer was too long to keep."),
}
LEVELS = {"ad": "Ad", "adset": "Ad set", "account": "Ad account"}
NOT_ASKED = (
    "No data. Nobody asked Meta for its own signals yet. They are extra, and your"
    " results don’t need them."
)
OTHER = (
    "No data for these ads. The saved signals are from another ad account, so they"
    " aren’t shown here."
)
DIFFERENCE = [
    "Meta rates what it delivered, with a method it doesn’t publish. It can use things"
    " nobody sees in the ads themselves.",
    "The kit compares the pictures, words and promises of the ads you loaded. It doesn’t"
    " know how Meta groups them.",
    "So the two can differ and both be right. Neither one says if an ad works. Your"
    " results do.",
]
# What both views together mean. Meta doesn't publish its words, so a person reads them.
ALIKE = (
    "If Meta’s word means little variety, both point the same way. Try another promise"
    " in another look next, and not a new edit of the same picture.",
    "If Meta’s word means enough variety, the two differ. Meta can count something the"
    " kit doesn’t see. Look at the ads that share a picture, and decide if that is on"
    " purpose.",
)
APART = (
    "If Meta’s word means little variety, the two differ. Meta can see things as alike"
    " that the kit keeps apart. Lay the ads side by side and look for what they share.",
    "If Meta’s word means enough variety, both point the same way. That says the ads"
    " differ. It doesn’t say they work.",
)
FATIGUE_CASES = {
    "listed up": "Two separate facts. Meta lists this ad, and its cost went up. The"
    " warning alone isn’t the reason for the cost. Also check budget, audience, season"
    " and the page behind the ad before you replace it.",
    "listed": "Meta lists this ad, and the kit sees no clear rise in its cost. That"
    " is a reason to get a new ad ready. It isn’t one to stop this ad.",
    "unlisted up": "Its cost went up, and the kit doesn’t find it in Meta’s list. A cost"
    " that went up alone is no fatigue. Look for another reason first.",
    "no list up": "Its cost went up, and there is no list from Meta to hold next to it. A"
    " cost that went up alone is no fatigue.",
    "unlisted": "Meta’s list doesn’t name it as far as the kit can tell, and there is"
    " no clear rise in its cost.",
    "listed unknown": "Meta lists this ad, and the kit can’t compare its cost yet. That"
    " is a reason to get a new ad ready. It isn’t one to stop this ad.",
    "unlisted unknown": "The kit can’t compare its cost yet, and doesn’t find it in"
    " Meta’s list.",
    "no list unknown": "The kit can’t compare its cost yet, and there is no list from"
    " Meta that covers it.",
    "no list": "There is no list from Meta that covers it, and the kit sees no clear"
    " rise in its cost.",
}
SUMMARY = (
    " Meta also gave a fatigue summary for this ad. Meta doesn’t publish what its words"
    " mean, so read them as they are."
)
SCORE_NOTE = "Meta doesn’t publish what counts as good."
DRAFT = (
    "{} is a draft. Meta rates what it delivered, so a draft has no diversity or fatigue"
    " signal, and the kit doesn’t make one up. check-ad compares it with your own ads."
)


def _day(text):
    day = date.fromisoformat(text)
    return f"{day.day} {'JanFebMarAprMayJunJulAugSepOctNovDec'[day.month * 3 - 3 :][:3]} {day.year}"


def _span(first, last):
    return _day(first) if first == last else f"{_day(first)} to {_day(last)}"


def _old(reading, newest, today):
    """Why a reading counts as old, or nothing."""
    if newest and reading["last"] < newest:
        return (
            f"Old. Meta’s signals go up to {_day(reading['last'])}, and your results to"
            f" {_day(newest)}."
        )
    age = (date.fromisoformat(today) - date.fromisoformat(reading["seen_on"])).days
    if age > FRESH:
        return f"Old. They were read on {_day(reading['seen_on'])}, {age} days ago."
    return ""


def _lines(value, called, name=""):
    """One short line for each part of a value, with the ads it names by their title."""
    if isinstance(value, dict):
        return [
            line
            for key, one in value.items()
            for line in _lines(one, called, f"{name} · {key}" if name else str(key))
        ]
    if isinstance(value, list):
        return [line for one in value for line in _lines(one, called, name)]
    ad = called.get(str(value))
    text = (
        {None: "–", True: "yes", False: "no"}.get(value) if _is_plain(value) else None
    )
    name = plain_name(name.replace("_", " "))
    return [dict(name=name, text=text or plain_name(str(value)), ad=ad)]


def _is_plain(value):
    return value is None or isinstance(value, bool)


class _View:
    def __init__(self, readings, ads, called, today):
        self.now, self.before = readings[-1], readings[:-1]
        self.ads, self.called = ads, called
        span = loaded(ads)
        self.old = _old(self.now, span and span[1], today)
        self.asks = {(a["object"], a["level"], a["field"]): a for a in self.now["asks"]}
        self.seen = self._index(self.now)

    @staticmethod
    def _index(reading):
        return {(o["source"], o["level"], o["id"]): o for o in reading["observations"]}

    def signal(self, source, level, field, ident):
        """One field of one ad, ad set or account, with where it's from and for when."""
        key = (f"{source}.{field}", level, ident)
        ask = self.asks.get((source, level, field)) or dict(state="failed", listed=0)
        found, value = self.seen.get(key), None
        state = found["state"] if found else ask["state"]
        if not found and state in (*GIVEN, "too_large", "malformed") and ask["listed"]:
            state = "empty"  # Meta gave it for others, and nothing for this one.
        if state not in STATES:
            state = "malformed"
        if found and state in GIVEN:
            value = found["value"]
        name, why = STATES[state]
        period = source == "adsinsights"
        return dict(
            field=field,
            title=TITLES[field],
            source=key[0],
            level=level,
            state=state,
            name=name,
            why=why,
            **self._said(field, value),
            when=f"For {_span(self.now['first'], self.now['last'])}"
            if period
            else "As the ad set was when it was read",
            read_on=self.now["seen_on"],
            version=self.now["version"],
            old=self.old,
            before=None if state in GIVEN else self._earlier(key, field),
        )

    def _said(self, field, value):
        if value is None:
            return dict(text="", lines=[], more=0, note="", names=[])
        if field in (LABEL, SCORE):
            parts = value if isinstance(value, list) else [value]
            text = ", ".join(plain_name(str(part)) for part in parts)
            note = SCORE_NOTE if field == SCORE else ""
            return dict(text=text, lines=[], more=0, note=note, names=[])
        lines = _lines(value, self.called)
        return dict(
            text="",
            lines=lines[:LINES],
            more=max(0, len(lines) - LINES),
            note="",
            # All loaded ads whose number is in the value, also after the last line.
            names=list(dict.fromkeys(line["ad"] for line in lines if line["ad"])),
        )

    def _earlier(self, key, field):
        """What Meta said the last time it said something. It stays marked as earlier."""
        for reading in reversed(self.before):
            found = self._index(reading).get(key)
            if found and found["state"] in GIVEN:
                return dict(
                    self._said(field, found["value"]),
                    said=f"Meta’s earlier answer, read on {_day(reading['seen_on'])} for"
                    f" {_span(reading['first'], reading['last'])}. It isn’t today’s.",
                )
        return None

    def about(self, level, ident):
        """What there is to show about one ad, ad set or account, and what is missing."""
        every = [
            self.signal(source, at, field, ident)
            for source, at, fields in meta_signals.ASKS
            if at == level
            for field in fields
        ]
        given = {one["field"] for one in every if one["state"] in GIVEN}
        none = {}
        for one in every:
            if one["field"] not in given:
                # The reason of a refusal says more than an empty answer.
                if none.get(one["title"], "No data") == "No data":
                    none[one["title"]] = one["name"]
        return dict(
            signals=[one for one in every if one["state"] in GIVEN or one["before"]],
            none="; ".join(f"{title}: {name}" for title, name in none.items()),
        )


def _given(signals, *fields):
    return [s for s in signals if s["state"] in GIVEN and s["field"] in fields]


def _kit(names, ads, brand, guide):
    """What the kit sees in the same ads: first pictures, and then messages."""
    mine = [ad for ad in ads if ad["ad"] in names]
    if len(mine) < 2:
        said = ["Only one of your loaded ads is in this ad set, so there’s no pair."]
        return dict(alike=None, said=said, groups=[])
    look = variety(mine, brand, guide)
    groups = [[name.partition("-v")[0] for name in r["ads"]] for r in look["alike"]]
    checked = len(mine) - look["no_picture"]
    if groups:
        whole = lambda n: (
            f"All {n} ads" if n == len(mine) else f"{n} of {len(mine)} ads"
        )
        said = [f"{whole(len(g))} have nearly the same first picture." for g in groups]
    elif checked < 2:
        said = ["There are no two pictures here to compare."]
    else:
        said = [f"No two of {many(checked, 'ad')} have nearly the same first picture."]
    if look["no_picture"] and checked > 1:
        said.append(f"{many(look['no_picture'], 'picture')} couldn’t be checked.")
    if same := look["same_message"]:
        most = max(len(row["ads"]) for row in same)
        said.append(f"{most} of them share one customer question and audience.")
    elif look["messages"]:
        said.append("No two with clear labels share a customer question and audience.")
    if look["message_unknown"]:
        bare = many(look["message_unknown"], "ad has", "ads have")
        said.append(f"{bare} no clear labels, so the message isn’t compared there.")
    alike = True if groups else None if checked < 2 else False
    return dict(alike=alike, said=said, groups=groups)


def _costs(ads):
    """Each ad's cost of a result next to the days before, from the kit's own list."""
    two = periods(loaded(ads), missing=holes(ads))
    if not two:
        return None, ""
    rows = {}
    for row in next(
        (r["ads"] for r in moved(ads, None, two)["lists"] if r["key"] == "cost"), []
    ):
        up = float(row["now"]["each"]) > float(row["before"]["each"])
        rows[row["ad"]] = dict(row, up=up)
    now, before = two
    return rows, f"{_span(*now)} next to {_span(*before)}"


def _cost_said(row, when, currency):
    if not when:
        return "The days before aren’t all loaded, so no cost is compared."
    if not row:
        return (
            f"No clear change. It takes at least {FEW} results in each period and a gap of"
            f" 20% ({when})."
        )
    money = lambda part: f"{currency} {float(row[part]['each']):,.2f}".strip()
    way = "went up" if row["up"] else "went down"
    return f"A result’s cost {way} from {money('before')} to {money('now')} ({when})."


def _tired(at, ads, lists, costs, when, currency):
    """Meta's list and the kit's list of costs as two facts, for the ads in either."""
    found = {}
    for ad in ads:
        name = ad["ad"]
        by, covered, summary = lists[name]
        row = (costs or {}).get(name)
        up = None if costs is None else bool(row and row["up"])
        if not (by or up or summary):
            continue
        listed = True if by else False if covered else None
        meta = {
            True: "Listed in " + " and ".join(f"Meta’s answer for {who}" for who in by),
            False: "The kit doesn’t find it in Meta’s list.",
            None: "Meta gave no list that covers this ad.",
        }[listed]
        word = {True: "listed", False: "unlisted", None: "no list"}[listed]
        word += {True: " up", False: "", None: " unknown"}[up]
        found[name] = dict(
            ad=name,
            listed=listed,
            cost_up=up,
            meta=meta + "." * (listed is True),
            kit=_cost_said(row, when, currency),
            together=FATIGUE_CASES[word] + SUMMARY * bool(summary),
            old=at.old,
        )
    return dict(
        sorted(found.items(), key=lambda item: (not item[1]["listed"], item[0]))
    )


def _asked(at):
    """Every question to Meta with what came of it."""
    rows = []
    for ask in at.now["asks"]:
        state = ask["state"] if ask["state"] in STATES else "malformed"
        name, why = STATES[state]
        if state in GIVEN:
            listed = ask["listed"]
            why = f"For {ask['given']} of {listed}."
        rows.append(
            dict(
                title=TITLES.get(ask["field"], ""),
                source=f"{ask['object']}.{ask['field']}",
                level=LEVELS.get(ask["level"], ""),
                state=state,
                name=name,
                why=why,
            )
        )
    return rows


def _say(sets, tired, at):
    """The short answer."""
    rated = sum(bool(_given(s["signals"], LABEL, SCORE, DATA)) for s in sets)
    lists = [a for key, a in at.asks.items() if key[2] == FATIGUED]
    why = lambda asks: STATES.get(
        next(
            (a["state"] for a in asks if a["state"] not in (*GIVEN, "empty")), "empty"
        ),
        STATES["malformed"],
    )[1]
    if rated:
        said = (
            f"Meta gave a diversity signal for {rated} of {many(len(sets), 'ad set')}."
        )
    else:
        asks = [
            a
            for (_, level, f), a in at.asks.items()
            if level == "adset" and f in (LABEL, SCORE)
        ]
        said = f"No diversity data for your ad sets. {why(asks)}"
    if not rated and any(one["before"] for s in sets for one in s["signals"]):
        said += " Its earlier answer is still there, with its date."
    named = sum(row["listed"] is True for row in tired.values())
    if any(ask["state"] in GIVEN for ask in lists):
        said += f" Its list of fatigued ads names {named or 'none'} of your loaded ads."
    else:
        said += " There is no list of fatigued ads"
        said += "." if why(lists) == why([]) else f". {why(lists)}"
    return said


def view(readings, ads, brand, guide, settings, *, ids, home=None, today):
    """Everything the page and the answers say about Meta's own signals."""
    if not readings:
        return dict(state="not_asked", say=NOT_ASKED)
    readings = [one for one in readings if _ours(one, ids, home)]
    if not readings:
        return dict(state="other_account", say=OTHER)
    readings = sorted(readings, key=lambda one: one["seen_at"])
    here = {ad["ad"] for ad in ads}
    called = {ident: name for ident, name in ids.items() if name in here}
    at = _View(readings, ads, called, today)
    sets, rows, place = [], {}, {}
    # If Meta didn't even say which ad is in which set, the last time it did counts.
    placed = [one for one in readings if one["place"] == "given"]
    for one in placed[-1]["sets"] if placed else []:
        names = [called[ident] for ident in one["ads"] if ident in called]
        if not names:
            continue
        about = at.about("adset", one["id"])
        kit = _kit(names, ads, brand, guide)
        rated = _given(about["signals"], LABEL, SCORE, DATA)
        key = f"set-{len(sets) + 1}"
        place |= dict.fromkeys(names, key)
        sets.append(
            dict(
                key=key,
                name=plain_name(one["name"]) or "An ad set without a name",
                campaign=plain_name(one["campaign"]),
                ads=names,
                others=len(one["ads"]) - len(names),
                **about,
                rated=bool(rated),
                kit=kit,
                together=[]
                if not rated or kit["alike"] is None
                else list(ALIKE if kit["alike"] else APART),
            )
        )
    names = [one["name"] for one in sets]
    # Two ad sets can have one name, and then the campaign tells them apart.
    for one in sets:
        if names.count(one["name"]) > 1 and one["campaign"]:
            one["name"] += f" ({one['campaign']})"
    account = at.now["account"]
    whole = at.about("account", account.get("id", ""))
    lists = _lists(at, sets, whole, ads, called)
    costs, when = _costs(ads)
    tired = _tired(at, ads, lists, costs, when, settings.get("currency", ""))
    for ident, name in called.items():
        if name in place:
            rows[name] = dict(set=place[name], **at.about("ad", ident))
    return dict(
        state="asked",
        say=_say(sets, tired, at),
        account=plain_name(account["name"]),
        when=_span(at.now["first"], at.now["last"]),
        read_on=at.now["seen_on"],
        read=_day(at.now["seen_on"]),
        version=at.now["version"],
        old=at.old,
        whole=whole,
        sets=sets,
        ads=rows,
        absent=sorted(here - rows.keys()),
        tired=list(tired.values()),
        asked=_asked(at),
        difference=DIFFERENCE,
        readings=len(readings),
    )


def _ours(reading, ids, home):
    """If a reading is from the account of these ads. Without a name, the ads say it."""
    account = reading["account"]
    if home:
        if home.get("id") and account.get("id"):
            return home["id"] == account["id"]
        return home["name"].casefold() == account["name"].casefold()
    return any(ad in ids for one in reading["sets"] for ad in one["ads"])


def _lists(at, sets, whole, ads, called):
    """For each ad: whose list names it, if a list covers it, and its own summary.

    A list of an ad set or the account names ads by their number. That is Meta's word
    about the ad. Nothing else of the ad set moves to its ads.
    """
    found = {}
    numbers = {name: ident for ident, name in called.items()}
    groups = [(f"the ad set “{s['name']}”", s["ads"], s["signals"]) for s in sets]
    groups.append(("the ad account", [ad["ad"] for ad in ads], whole["signals"]))
    for ad in ads:
        name = ad["ad"]
        own = at.about("ad", numbers[name])["signals"] if name in numbers else []
        by, covered = [], False
        for who, names, signals in [*groups, ("the ad itself", [name], own)]:
            for one in _given(signals, FATIGUED) if name in names else ():
                covered = True
                if name in one["names"] and who not in by:
                    by.append(who)
        found[name] = by, covered, bool(_given(own, FATIGUE))
    return found


def home(workspace):
    """The account of the ads in a workspace, or None if nobody noted it."""
    from .load_ads import _Folder

    try:
        found = _Folder(workspace).source.get("home")
        return found if isinstance(found, dict) and found.get("name") else None
    except (ValueError, OSError, AttributeError):
        return None


def shown(workspace, ads, brand, guide, state, today):
    """The view of a workspace. A file that can't be read never stops the page."""
    try:
        path = Path(workspace) / "ads" / meta_signals.FILE
        readings = meta_signals.load(path)
        return view(
            readings,
            ads,
            brand,
            guide,
            state.settings,
            ids=state.ids["ads"],
            home=home(workspace) if readings else None,
            today=today,
        )
    except (ValueError, LookupError, TypeError, AttributeError) as exc:
        said = str(exc) if str(exc).startswith("The saved signals") else ""
        said = said or "The saved signals of Meta can’t be read. Ask Meta again."
        print(said, file=sys.stderr)
        return dict(state="unreadable", say=f"No data. {said}")


def saved(workspace, ads, brand, guide):
    """The same as on the page, for an answer."""
    from .ad_import import _here
    from .ad_store import Store

    state = Store(workspace).load()
    return shown(workspace, ads, brand, guide, state, _here(state))


def one_ad(found, name):
    """What there is about one ad: its own signals, and its ad set as an ad set."""
    name = re.sub(r"-v\d+$", "", name)
    if found["state"] != "asked":
        return dict(say=found["say"])
    row = found["ads"].get(name)
    if not row:
        return dict(say="This ad didn’t run in the days Meta was asked about.")
    whole = next(one for one in found["sets"] if one["key"] == row["set"])
    return dict(
        signals=row["signals"],
        none=row["none"],
        tired=next((r for r in found["tired"] if r["ad"] == name), None),
        ad_set=whole,
    )
