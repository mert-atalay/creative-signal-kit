"""Ready questions about the loaded ads. The kit works out every number in the answer.

An assistant that adds up a long table by itself can get it wrong, or guess. So each
answer has one sentence that can be said as it is, and the numbers behind it. Nothing
here saves, sends or changes anything.
"""

import re
from datetime import date
from decimal import Decimal

from . import ad_ideas, ad_steps
from .ad_days import back, between, fitting, holes, kit_names, length, loaded, named
from .ad_days import only, periods, unsorted, within
from .ad_groups import PAGES, axes, known, least, percent, share, share_said, sums
from .ad_groups import CLICK_GAPS, click_numbers, total, variety, whole
from .ad_status import blocked, explain, few, money, moved, of, quick_look, rule
from .ad_status import no_status, started, verdict, whose
from .ads_data import ad_title, campaigns, many, old_status, plain_name, titles
from .review import check

QUESTIONS = {
    "stop": "Which ads should I stop?",
    "more": "Which ads could get more money?",
    "changed": "What changed in the last days?",
    "new": "How are my new ads doing?",
    "lose": "Where do my ads lose people?",
    "works": "Which messages and looks work?",
    "make": "What should I make next?",
    "alike": "Which of my ads are too much alike?",
    "ad": "What should I change in this ad?",
}
KINDS = {"image": "static", "carousel": "carousel", "video": "video"}
KINDS |= {"mixed": "mixed", "by-placement": "placed"}
RUNNING = {"yes": True, "no": False}
OTHERS = {"static": "images", "carousel": "carousels", "video": "videos"}
RULES = (
    "Use these numbers as they are. Don’t add any up and don’t work out a new one. For"
    " other days or ads, run the command again. `all` has the totals.",
    "Say which days and ads this is about, as looked_at says. The numbers end on"
    " newest_day. If that’s more than two days ago, say so. load-ads brings later days.",
    "The ads ran in different places and at different times. So a lower cost is a hint"
    " for the next test, not proof.",
)
GAP = (
    "There are no numbers for days_without_numbers. If ads ran then, those days still"
    " have to be loaded. Say so."
)

NO_LABELS = "Label your ads first. The groups come from those labels."
NEXT = (
    "This is the average so far. It doesn’t say what the next result costs if you move"
    " money."
)
YOURS = (
    "Stopping an ad is the person’s choice, and they do it in Ads Manager. The kit never"
    " changes anything in Meta."
)
NOBODY_KNOWS = " Ask the person before you name one to stop or to give more money."
LUCK = "With few results, luck alone can move a cost. Say how many results there were."
# The weakest step in a sentence, with its number at the front.
WEAKEST = dict(
    stop="{} of the times it was shown, someone watched 3 seconds.",
    click="{} of the times it was shown, someone went to your page.",
    result="{} of the clicks became a result.",
)
EARLIER = "The ad has changed since, so this says nothing about how it is now."
PLAYS = (
    "The numbers under watched are five separate counts of plays. Someone who jumps"
    " ahead counts at the later point only. So they don’t say how many people stayed or"
    " left, and no advice comes from them. Give the dates under days for each count."
    " The 3-second rate uses only rate_days, when both counts were reported and"
    " plays did not exceed impressions."
)
WATCHED = ("shown", "three_seconds", "quarter", "half", "three_quarters", "end")
FIRST = ("messaging_theme", "need")  # What people mean by a message comes first.


def _day(text):
    day = date.fromisoformat(text)
    return (
        f"{'JanFebMarAprMayJunJulAugSepOctNovDec'[day.month * 3 - 3 :][:3]} {day.day}"
    )


def _days(first, last):
    return _day(first) if first == last else f"{_day(first)} to {_day(last)}"


def _each_day(days, most=3):
    """Some days by name, and how many more there are."""
    more = f" and {len(days) - most} more days" if len(days) > most else ""
    return ", ".join(map(_day, days[:most])) + more


class _Answer:
    """The chosen ads and days, and the words and lines every answer uses."""

    def __init__(self, question, ads, settings, brand, guide, lists, command, choice):
        self.every, self.brand, self.guide = ads, brand, guide
        self.lists, self.command = lists, command
        self.name = choice.pop("ad")
        check(
            self.name is None or question == "ad",
            "Only one question looks at a single ad: ask-ads ad --ad NAME.",
        )
        check(ads, "Load your ads first. Then the kit can answer this.")
        self.title = titles(ads)
        self.loaded, self.missing = loaded(ads), holes(ads)
        check(
            self.loaded or question in ("alike", "make"),
            "Your ads have no results yet, so there are no numbers to answer this with."
            " Load their results first.",
        )
        self.stopped = choice["running"] == "no"
        self.fit, self.first, self.last = self._ads(ads, choice)
        if question == "changed" and not self.first and (two := self.periods()):
            self.first, self.last = two[0]  # So every number is about the same days.
        self.span = [self.first, self.last] if self.first else self.loaded
        self.shown = within(self.fit, *self.span) if self.first else self.fit
        check(self.shown, "No ad ran in these days.")
        quick = quick_look(self.shown)
        self.rule = rule(self.shown, settings, quick, some=len(self.fit) < len(ads))
        self.currency = settings.get("currency", "")
        self.counted = (settings.get("result") or {}).get("name")
        self.all = total(self.sums(ad) for ad in self.shown)
        self.by = {ad["ad"]: ad for ad in self.shown}
        self.before = {}  # What running() found for a changed ad: all of it, and now.
        self.rules = list(RULES)
        whole = self.numbers(self.all)
        without = Decimal(self.all["exact"]) - Decimal(self.all["paid"])
        if self.all["results"] is not None and without >= Decimal("0.01"):
            whole["spend_without_results"] = self.money(without)
            self.rules.append(
                f"{self.money(without)} of the spend is from days without a number of"
                " results. The cost per result leaves it out."
            )
        kind = choice["kind"] and KINDS[choice["kind"]]
        if apart := kind and unsorted(self.near, kind, *(self.span or ())):
            amount = least(apart["spend"], apart["blank"], self.money)
            amount = amount or "an unknown amount"
            self.rules.append(
                f"{amount[0].upper()}{amount[1:]} is left out here. It’s from"
                f" {many(apart['days'], 'ad day')} around a change, when an ad was"
                f" {choice['kind']} or something else, and nobody knows which."
            )
        if blank := self.all["blank"]:
            self.rules.append(
                f"{many(blank, 'ad day has', 'ad days have')} no number for spend. So the"
                " spend is at least what it says. A share is one of the known spend. An"
                " ad or a group that misses a day has no share. Say so with each share."
            )
        if gone := self.all["unknown"]:
            self.rules.append(
                f"{many(gone, 'ad day has', 'ad days have')} no number of results. So the"
                " results are at least what it says. Never say 0 for them."
            )
        self.head = dict(
            looked_at=self._looked_at(ads, choice),
            counted=self.counted,
            all=whole,
            status_rule=explain(self.rule),
        )

    def periods(self):
        return periods(self.loaded, self.first, self.last, missing=self.missing)

    def _ads(self, ads, choice):
        count, first, last = (choice[key] for key in ("days", "first", "last"))
        if span := self.loaded:
            first, last = self._chosen(span, count, first, last)
        campaign, kind = choice["campaign"], choice["kind"]
        if campaign is not None:
            name = _campaign(ads, campaign)
            ads = [ad for ad in ads if ad["campaign"] == name]
        if choice["running"] is not None:
            check(
                choice["running"] in RUNNING,
                "Use --running yes for the ads that run now, or --running no.",
            )
            ads = fitting(ads, running=RUNNING[choice["running"]])
        self.near, self.kind = ads, kind and KINDS[kind]
        ads = fitting(ads, kind=self.kind)
        check(ads, "No ad fits this choice.")
        return ads, first, last

    def _chosen(self, span, count, first, last):
        """The first and last day, from a number of days or from dates."""
        there = f"The loaded days are {span[0]} to {span[1]}."
        check(
            count is None or not (first or last),
            "Give a number of days or the dates, not both.",
        )
        if count is not None:
            most = length(span)
            check(0 < count <= most, f"Give --days a number from 1 to {most}. {there}")
            first = back(span[1], count - 1)
        if not (first or last):
            return None, None
        first, last = first or span[0], last or span[1]
        for day in (first, last):
            check(_real(day), f"Write a day as {span[1]}. {there}")
        check(first <= last, f"The first day comes after the last one. {there}")
        check(span[0] <= first and last <= span[1], there)
        return first, last

    def _looked_at(self, ads, choice):
        found = dict(ads=len(self.shown), of=len(ads))
        some = ("campaign", "kind", "running")
        found.update((key, choice[key]) for key in some if choice[key])
        if not self.span:
            return found
        first, last = self.span
        found = dict(first=first, last=last, days=length(self.span)) | found
        found["newest_day"] = self.loaded[1]
        if gaps := [gap for gap in self.missing if gap[0] <= last and gap[1] >= first]:
            found["days_without_numbers"] = gaps
            self.rules.append(GAP)
        return found

    def money(self, value):
        return None if value is None else money(value, dict(currency=self.currency))

    def sums(self, ad):
        return sums(ad["daily"].values())

    def spent(self, row):
        """What it cost, at least if a day has no number, or None if nobody knows."""
        return least(row["spend"], row["blank"], self.money)

    def numbers(self, row):
        if (row["unseen"] or row["unclicked"]) and CLICK_GAPS not in self.rules:
            self.rules.append(CLICK_GAPS)
        return known(row, self.money) | dict(
            cost_per_result=self.money(row["each"]),
            **click_numbers(row, percent(row["ctr"], 2)),
        )

    def share(self, *rows):
        """What part of the spend some rows have, for the fields of an answer."""
        return share_said(share(rows, [self.all]), self.all["blank"])

    def part(self, *rows):
        """The same in a sentence, or nothing if nobody can tell."""
        said = share(rows, [self.all])
        known_ = "known " if self.all["blank"] else ""
        return "" if said is None else f"{percent(said)} of the {known_}spend"

    def line(self, name, row=None):
        """One ad with its numbers and its status."""
        row = row or total([self.sums(self.by[name])])
        state = of(row, self.rule) or {}
        return dict(
            ad=name,
            name=self.title[name],
            **self.numbers(row),
            **self.share(row),
            status=state.get("name"),
            why=state.get("why"),
        )

    def running(self, state=True):
        """The ads that run, with their status, the most spend first.

        With None, it's the ads where the files don't say it.
        """
        rows = []
        for ad in self.shown:
            if ad["running"] is not state or self.kind not in (
                None,
                whole(ad)[-1]["format"],
            ):
                continue
            row = self.judged(ad)
            # What an earlier version did is no reason to stop or to push this one.
            if now := self.now(ad["ad"]):
                self.before[ad["ad"]] = row[2], now[2]
                row = now if now[0] else (ad["ad"], total([]), None)
            rows.append(row)
        return sorted(rows, key=lambda row: -Decimal(row[1]["spend"]))

    def changed(self, key, rows):
        """Ads that would be in an answer if their earlier versions counted."""
        mine = {re.sub(r"-v\d+$", "", name) for name, *_ in rows}
        return [
            name
            for name, (was, now) in self.before.items()
            if name in mine and was == key != now
        ]

    def with_whole(self, line):
        """A line about a version also says what the whole ad did."""
        base = re.sub(r"-v\d+$", "", line["ad"])
        if base == line["ad"]:
            return line
        return line | dict(whole_ad=self.numbers(total([self.sums(self.by[base])])))

    def judged(self, ad):
        row = total([self.sums(ad)])
        return ad["ad"], row, (of(row, self.rule) or {}).get("key")

    def version(self, ad, version):
        """One version of an ad, so a question can be about it alone."""
        found = only(ad, version)
        if not found["daily"]:
            return None
        self.by[found["ad"]] = found
        self.title[found["ad"]] = f"{self.title[ad['ad']]}, version {version['n']}"
        return found

    def now(self, name):
        """What the version that runs now did, if the ad had another one before."""
        ad = self.by[name]
        if len(whole(ad)) < 2:
            return None
        found = self.version(ad, whole(ad)[-1])
        return self.judged(found) if found else (None, None, None)

    def among(self, name):
        """The ads to compare one with. A version never stands next to its own ad."""
        mine = self.by[name]
        base = re.sub(r"-v\d+$", "", name)
        return [mine if ad["ad"] == base else ad for ad in self.shown]

    def unsure(self):
        """If the files leave open for an ad whether it runs."""
        return any(ad["running"] is None for ad in self.shown)

    def nobody_knows(self):
        """Which ads that is, for the assistant to ask about."""
        open_ = [self.title[ad["ad"]] for ad in self.shown if ad["running"] is None]
        if not open_:
            return []
        if len(open_) == len(self.shown):
            return ["The files don’t say which ads are running." + NOBODY_KNOWS]
        some = f"{', '.join(open_[:10])}" + " and others" * (len(open_) > 10)
        one = len(open_) == 1
        return [
            f"The files don’t say if {some} {'runs' if one else 'run'}.{NOBODY_KNOWS}"
        ]

    def known_on(self):
        """From which day the kit knows who runs, if the numbers are newer."""
        return " " + said if (said := old_status(self.fit, self.loaded)) else ""

    def unjudged(self):
        """Why no ad can get a verdict yet, or nothing."""
        if not self.rule:
            return self.open_days() or no_status(self.shown)
        if self.rule["quick"]:
            more = "Load or choose more than 7 days"
            more += " with results." if self.rule["loaded"] else "."
            return f"{few(self.rule)} too short to say. {more}"
        if self.rule["ads"] == 1 and not self.rule["goal"]:
            return "There is no other ad with results to compare with."
        return ""

    def open_days(self):
        """The days that take every ad out of the average, and what helps."""
        if not (found := blocked(self.shown)):
            return ""
        said = (
            "Results came, but no ad has a cost per result. Each of them has a day with no"
            f" number of results or no spend: {_each_day(found['days'])}."
        )
        if not (span := found["span"]):
            return f"{said} Load these days again."
        return (
            f"{said} Load these days again, or look at {_days(*span)}, which has all its"
            f" numbers: --from {span[0]} --to {span[1]}."
        )

    def aim(self):
        """What a result may cost, in words."""
        if goal := self.rule["goal"]:
            return f"your goal of {self.money(goal)}"
        link = ", " if self.rule["some"] else " of "
        return whose(self.rule) + link + self.money(self.rule["average"])

    def labelled(self):
        return any(v["labels"] for ad in self.shown for v in ad["versions"])

    def unlabelled(self):
        """What a table of groups leaves out, in a sentence."""
        out = [ad for ad in self.shown if not any(v["labels"] for v in ad["versions"])]
        if not out:
            return ""
        took = self.part(*map(self.sums, out))
        have, are = ("has", "it isn’t") if len(out) == 1 else ("have", "they aren’t")
        said = f" {many(len(out), 'ad')}{took and f' with {took}'} {have} no labels,"
        return f"{said} so {are} in this."

    def ads_named(self, names):
        """The ads behind the names of their versions."""
        ids = dict.fromkeys(re.sub(r"-v\d+$", "", name) for name in names)
        return [dict(ad=name, name=self.title[name]) for name in ids]


def _plain(name):
    return plain_name(name).casefold()


def _campaign(ads, said):
    """The one campaign somebody means, by the name on the page or in the files."""
    called, wanted = campaigns(ads), said.strip().casefold()
    exact = [name for name, shown in called.items() if said in (name, shown)]
    hits = exact or [
        name
        for name, shown in called.items()
        if wanted in (name.casefold(), shown.casefold(), _plain(name))
    ]
    some = ", ".join(sorted(filter(None, called.values())))
    check(hits, f"There is no campaign with that name. There is: {some}.")
    several = ", ".join(called[name] for name in hits)
    check(len(hits) == 1, f"Several campaigns have that name. Use one of: {several}.")
    return hits[0]


def _none_runs(at):
    """No ad runs now. Somebody may have asked for exactly these."""
    if at.unsure():
        return "No ad is known to run now." + at.known_on()
    if at.stopped:
        return "None of these ads runs now. You chose the ones that don’t."
    return "No ad is running now." + at.known_on()


def _real(day):
    try:
        return date.fromisoformat(day).isoformat() == day
    except ValueError:
        return False


def _took(at, rows):
    """What some ads took together, so nobody has to add it up."""
    rows = [row for _, row, _ in rows]
    spend = sum(Decimal(row["exact"]) for row in rows)
    took = least(spend, sum(row["blank"] for row in rows), at.money)
    if took is None:
        return "an unknown amount"
    part = at.part(*rows)
    return f"{took}, {part}" if part else took


def _early(rows, more="more "):
    count = sum(key == "early" for *_, key in rows)
    verb = "is" if count == 1 else "are"
    return (
        f" {count} {more}{'ad' if count == 1 else 'ads'} {verb} too early to judge."
        * (count > 0)
    )


def _some(found, rows):
    """How many of the running ads, in words that also fit a single one."""
    if len(rows) == 1:
        return "Your only running ad"
    return f"{len(found)} of {many(len(rows), 'running ad')}"


def _was(at, names, did, so):
    """Ads whose earlier version did something, and the one that runs now didn't."""
    said = ""
    for name in names:
        key = at.before[name][1]
        now = verdict(key, at.rule) if key else "has no numbers for these days"
        said += f" {at.title[name]} {did} before, but the version that runs now {now}."
        said += f" {so}"
    return said


def _ask_first(at, rows, does):
    """Ads that may not run at all. Nobody should act on them before that is known."""
    if not rows:
        return "", {}
    names = [at.title[re.sub(r"-v\d+$", "", name)] for name, *_ in rows]
    some = ", ".join(names[:3]) + f" and {len(names) - 3} more" * (len(names) > 3)
    one = len(names) == 1
    said = f" The files don’t say if {some} {'runs' if one else 'run'}."
    if all(ad["running"] is None for ad in at.shown):
        said = ""  # The answer already starts with that.
    said += f" By the numbers so far, {some if not said else 'it' if one else 'they'}"
    said += f" {does[0] if one else does[1]}."
    said += " Find out first which ads run now."
    return said, dict(ask_if_running=[at.line(name, row) for name, row, _ in rows])


def _nobody(at, rows):
    """If no ad is known to run, and the files leave it open."""
    if rows or not at.unsure():
        return ""
    if all(ad["running"] is None for ad in at.shown):
        return "The files don’t say which ads are running."
    return _none_runs(at)


def _aside(at, first):
    """An ad that is made for something else isn't dear in the same way."""
    if at.all["blank"]:
        return ""  # Nobody knows what most of the spend is for.
    spend = {}
    for ad in at.shown:
        if ad["goal"]:
            spend[ad["goal"]] = spend.get(ad["goal"], 0) + at.sums(ad)["spend"]
    main, own = max(spend, key=spend.get, default=""), at.by[first]["goal"]
    if not own or own == main:
        return ""
    return (
        f" It’s made for {own}, and most of your spend is for {main}. So a high cost can"
        " be fine."
    )


def _stop(at):
    rows, open_ = at.running(), at.running(None)
    if said := "" if rows or open_ else _none_runs(at):
        return dict(say=said, ads=[])
    if said := at.unjudged():
        return dict(say=said, ads=[])
    aim = Decimal(at.rule["goal"] or at.rule["average"])
    # What its results cost beyond that. Without a result, it's all of the spend.
    above = lambda row: Decimal(row["paid"]) - row["results"] * aim
    dear, wait = (
        sorted(
            [row for row in some if row[2] == "costly"], key=lambda row: -above(row[1])
        )
        for some in (rows, open_)
    )
    beyond = f"at least 20% more than {at.aim()}"
    if said := _nobody(at, rows):
        pass
    elif not dear:
        said = f"No running ad costs {beyond}.{_early(rows, '')}"
    else:
        one, (name, first, _) = len(dear) == 1, dear[0]
        none = any(not row["results"] for _, row, _ in dear)
        said = f"{_some(dear, rows)} {'costs' if one else 'cost'} {beyond}"
        said += f"{', or brought no result' if none else ''}."
        said += f" {'It' if one else 'They'} took {_took(at, dear)}."
        said += f" Look at {at.title[name]} first."
        if first["results"]:
            than = "goal" if at.rule["goal"] else "average"
            said += (
                f" Its results cost {at.money(above(first))} more than they would at"
            )
            said += f" {'that' if at.rule['some'] else 'your'} {than}."
        else:
            said += " It brought no result."
        said += _aside(at, name) + _early(rows)
    said += _was(
        at,
        at.changed("costly", rows),
        "cost more",
        "So the old numbers are no reason to stop it.",
    )
    does = [f"{verb} {beyond}, or brought no result" for verb in ("costs", "cost")]
    asked, waiting = _ask_first(at, wait, does)
    said += asked + at.known_on()
    found, beyond = [], f"above_{'goal' if at.rule['goal'] else 'average'}"
    goals = {ad["goal"] for ad in at.shown if ad["goal"]}
    for name, row, _ in dear:
        line = at.with_whole(at.line(name, row)) | {beyond: at.money(above(row))}
        if len(goals) > 1:
            line["made_for"] = at.by[name]["goal"] or None
        weak = _weakest(at, name)
        found.append(line | ({"change_first": weak} if weak else {}))
    return dict(
        say=said,
        ads=found,
        **waiting,
        notes=[
            *at.nobody_knows(),
            YOURS,
            "Don’t suggest to stop all of them at once. Some ads always cost more than"
            " the average. Start with the first one.",
            NEXT,
            "Before they stop one, name its change_first if it has one. A better page or"
            " picture can be cheaper than a new ad.",
        ],
    )


def _more(at):
    rows, open_ = at.running(), at.running(None)
    if said := "" if rows or open_ else _none_runs(at):
        return dict(say=said, ads=[])
    if said := at.unjudged():
        return dict(say=said, ads=[])
    good, wait = ([row for row in some if row[2] == "good"] for some in (rows, open_))
    # A changed ad stands here as the version that runs now.
    as_now = [at.by[name] for name, row, _ in rows if row["days"]]
    others = [ad for ad in at.shown if ad["running"] is not True]
    lists = moved(at.fit, at.rule, None, as_now + others)["lists"]
    cheap = [
        row["ad"] for found in lists for row in found["ads"] if found["key"] == "cheap"
    ]
    named = {name for name, *_ in good}
    signs = [name for name, *_ in rows if name in cheap and name not in named]
    if said := _nobody(at, rows):
        pass
    elif good:
        said = f"{_some(good, rows)} {'works' if len(good) == 1 else 'work'} well."
        said += f" {'It' if len(good) == 1 else 'They'} took {_took(at, good)}."
    else:
        said = "No running ad works well yet."
    if signs:
        said += f" {many(len(signs), 'ad')} with little spend"
        said += f" {'has' if len(signs) == 1 else 'have'} a low cost so far."
    out = at.changed("good", rows)
    said += _was(at, out, "did well", "So leave it out.")
    asked, waiting = _ask_first(at, wait, ("works well", "work well"))
    said += asked + at.known_on()
    ads = [at.with_whole(at.line(name, row)) for name, row, _ in good]
    now = lambda name: at.line(found[0]) if (found := at.now(name))[0] else None
    return dict(
        say=said,
        ads=ads,
        left_out=[at.line(name) | dict(running_version=now(name)) for name in out],
        early_signs=[at.line(name) for name in signs],
        **waiting,
        notes=[
            *at.nobody_knows(),
            NEXT,
            "With more money, the cost can go up. Suggest a small step, and a look at it"
            " again after a week.",
            "early_signs have too little spend for a verdict. Say so.",
            YOURS,
        ],
    )


def _nothing_before(at):
    said = "There is nothing to compare with."
    if at.missing:
        gap = _days(*at.missing[-1])
        return (
            f"{said} There are no numbers for {gap}. If ads ran then, load those days."
        )
    return (
        f"{said} The days before aren’t all loaded. Load 14 days or more, or choose"
        " fewer days."
    )


def _part(at, span, row):
    return dict(first=span[0], last=span[1], **at.numbers(row))


def _changed(at):
    two = at.periods()
    if not two:
        return dict(say=_nothing_before(at), lists=[])
    (now, new), (before, old) = (
        (span, total(at.sums(ad) for ad in within(at.fit, *span))) for span in two
    )
    spent, was = Decimal(new["spend"]), Decimal(old["spend"])
    said = f"{'On' if now[0] == now[1] else 'From'} {_days(*now)} you spent"
    said += f" {at.money(spent)}"
    then = f"in the {many(length(now), 'day')} before"
    if length(now) == 1:
        then = "on the day before"
    change = was and percent(abs(spent - was) / was)
    if new["blank"] or old["blank"]:
        known = [at.spent(row) or "not known" for row in (new, old)]
        said = f"The spend for {_days(*now)} is {known[0]}, and {then} {known[1]}."
        said += " Some days have no number for it, so the kit doesn’t compare them."
    elif change and change != "0%":
        said += f", {change} {'more' if spent > was else 'less'} than {then}"
        said += f" ({at.money(was)})."
    else:
        said += f", and {then} {at.money(was)}."
    if new["each"] and old["each"]:
        said += f" A result cost {at.money(new['each'])} instead of"
        said += f" {at.money(old['each'])}."
    lists = []
    for row in moved(at.fit, at.rule, two, at.shown)["lists"]:
        if "now" not in row["ads"][0]:
            continue  # These compare cost and spend, not two times.
        found = [
            dict(
                ad=one["ad"],
                name=at.title[one["ad"]],
                now=at.numbers(one["now"]),
                before=at.numbers(one["before"]),
            )
            for one in row["ads"]
        ]
        lists.append(dict(title=row["title"], about=row["about"], ads=found))
    return dict(
        say=said,
        now=_part(at, now, new),
        before=_part(at, before, old),
        lists=lists,
        notes=[LUCK],
    )


def _new(at):
    found = started(at.shown, at.rule, at.span)
    rows, judged = found["ads"], not at.unjudged()
    enough, good = (sum(row[key] for row in rows) for key in ("enough", "good"))
    goal = at.rule and at.rule["goal"]
    reached = f"{('your goal' if goal else whose(at.rule)) if at.rule else ''} or less"
    if not rows:
        said = "The kit can’t be sure that any ad started in these days."
    else:
        said = f"{many(len(rows), 'ad')} started in these days."
        if not judged:
            said += f" {at.unjudged()}"
        elif len(rows) == 1:
            said += f" It {'has' if enough else 'doesn’t have'} enough spend to judge"
            said += "." if enough else " yet."
            said += f" It costs {reached} per result." if good else ""
        else:
            verb = "has" if enough == 1 else "have"
            said += f" {enough or 'None'} of them {verb} enough spend to judge"
            if enough:
                said += f", and {good or 'none'} {'cost' if good > 1 else 'costs'}"
                said += f" {reached} per result"
            said += "."
    weeks = [
        {
            "first": week["first"],
            "last": week["last"],
            "started": len(week["ads"]),
            "enough_spend": len(week["enough"]),
            f"{'goal' if goal else 'average'}_or_less": len(week["good"]),
        }
        for week in found["weeks"]
    ]
    return dict(
        say=said,
        ads=[at.line(row["ad"], row) | dict(started=row["began"]) for row in rows],
        weeks=weeks,
        start_not_known=len(found["unsure"]),
    )


def _read(at, name):
    """The steps of one ad, or of the version of it that the name or today asks for."""
    if re.search(r"-v\d+$", name):
        return ad_steps.steps(at.among(name), name)
    over = bool(at.first) and at.last < at.loaded[1]
    return ad_steps.advice(at.shown, name, at.kind, over)


def _step_name(at, name, found):
    """The ad or the version that these steps are about, and what people call it."""
    if not found.get("version"):
        return name, at.title[name]
    version = found["version"]
    return f"{name}-v{version}", f"{at.title[name]}, version {version}"


def _weakest(at, name, found=None):
    """The step where an ad does clearly worse than the person's other ads."""
    found = found or _read(at, name)
    row = next((r for r in found["steps"] if r["key"] == found["first"]), None)
    if not row:
        return None
    kind = at.by[name]["kind"]
    return dict(
        step=ad_steps.SAID[row["key"]]["title"],
        rate=percent(row["rate"], 2),
        usual=percent(row["usual"], 2),
        **{"try": ad_steps.change(row["key"], kind, found["page_works"])},
    )


def _playback(found):
    return dict(
        zip(WATCHED, found["watched"]),
        days=dict(zip(WATCHED, found["watched_days"])),
        rate_days=found["stop_days"],
    )


def _watched(at):
    """How often each video was played at five points, the most spend first."""
    films = [ad for ad in at.shown if ad["kind"] == "video"]
    rows = []
    for ad in sorted(films, key=lambda ad: -at.sums(ad)["spend"]):
        found = _read(at, ad["ad"])
        if found["watched"]:
            named = dict(zip(("ad", "name"), _step_name(at, ad["ad"], found)))
            rows.append(named | _playback(found))
    return rows[:20]


def _before(at, ad, now):
    """If an earlier version had a weak step, and why it's no advice any more."""
    for version in reversed(whole(ad)[: now["version"] - 1]):
        one = at.version(ad, version)
        was = one and ad_steps.steps(at.among(one["ad"]), one["ad"])
        if was and was["first"]:
            state = {row["key"]: row["state"] for row in now["steps"]}
            films = [v["format"] == "video" for v in (version, whole(ad)[-1])]
            if was["first"] not in state and films == [True, False]:
                continue  # A picture has no first seconds to be weak.
            clear = state.get(was["first"]) in ("usual", "strong")
            who = "that runs now" if ad["running"] else "that came after it"
            why = "doesn’t have it" if clear else "has too few numbers to say"
            if not clear and at.first and [at.first, at.last] != [*at.loaded]:
                why = "has too few numbers in these days"
            title = at.title[ad["ad"]]
            step = ad_steps.SAID[was["first"]]["title"]
            return (
                f" {title} had a weak step before it changed ({step}). The version"
                f" {who} {why}."
            )
    return ""


def _lose(at):
    found, compared, changed = [], 0, ""
    for ad in sorted(at.shown, key=lambda ad: -at.sums(ad)["spend"]):
        now = _read(at, ad["ad"])
        compared += any(
            row["usual"] is not None and row["state"] != "open" for row in now["steps"]
        )
        weak = _weakest(at, ad["ad"], now)
        if weak:
            name, title = _step_name(at, ad["ad"], now)
            line = dict(ad=name, name=title, **weak)
            if now["past"]:
                line["earlier_version"] = EARLIER
            found.append(line)
        elif now["version"]:
            changed += _before(at, ad, now)
    films = _watched(at)
    if not compared:
        said = (
            "There aren’t enough other ads to compare with yet. It takes three others"
        )
        said += " with the same goal and of the same kind."
        if films and len({tuple(d) for d in films[0]["days"].values()}) > 1:
            said += " Video counts cover different days. See the dates for each count."
        elif films and all(
            films[0][key] is not None for key in ("three_seconds", "half", "end")
        ):
            film = films[0]
            said += f" Meta counted {film['three_seconds']:,} plays of {film['name']}"
            said += f" at 3 seconds, {film['half']:,} at the middle and"
            said += f" {film['end']:,} at the end."
    elif not found:
        said = (
            f"No ad has a step that is clearly weaker than usual. {compared} could be"
        )
        said += " compared."
    else:
        said = f"{len(found)} of {many(compared, 'ad')}"
        said += f" {'has' if len(found) == 1 else 'have'} a step that is clearly weaker"
        said += " than usual."
        at_step = [row["step"] for row in found]
        steps = [row["title"] for row in ad_steps.SAID.values()]
        counts = [f"{step}: {at_step.count(step)}" for step in steps if step in at_step]
        said += f" {', '.join(counts)}."
        if past := [row["name"] for row in found if "earlier_version" in row]:
            said += f" These days are about an earlier version: {', '.join(past)}."
    return dict(
        say=said + changed,
        ads=found,
        not_compared=len(at.shown) - compared,
        **(dict(watched=films) if films else {}),
        notes=[
            "A weak step is the first place to look. It isn’t a proven cause.",
            *([PLAYS] if films else []),
        ],
    )


def _works(at):
    if said := at.unjudged() or (not at.labelled() and NO_LABELS):
        return dict(say=said, lists=[])
    lists, single = [], 0
    said = {"good": [], "costly": []}
    for page in axes(at.shown, at.brand, at.guide, at.lists, every=at.every):
        found = {"good": [], "costly": []}
        alone = {"good": [], "costly": []}
        for group in page["groups"]:
            key = (of(group, at.rule) or {}).get("key")
            if key not in found:
                continue
            if group["count"] == 1:
                alone[key].append(group["name"])
                single += 1
                continue
            row = dict(name=group["name"], ads=group["count"], **at.numbers(group))
            found[key].append(row | at.share(group))
            place = page["key"] not in FIRST, -Decimal(group["spend"])
            said[key].append((*place, f"{group['name']} ({page['title']})"))
        if any([*found.values(), *alone.values()]):
            row = dict(title=page["title"])
            row.update(works_well=found["good"], costs_more=found["costly"])
            names = dict(works_well=alone["good"], costs_more=alone["costly"])
            if names := {key: some for key, some in names.items() if some}:
                row["only_one_ad"] = names
            lists.append(row)
    top = lambda key: ", ".join(name for *_, name in sorted(said[key])[:3])
    parts = []
    if said["good"]:
        parts.append(f"These work well with two ads or more: {top('good')}.")
    else:
        parts.append("No group with two ads or more works well yet.")
    if said["costly"]:
        parts.append(f"These cost at least 20% more: {top('costly')}.")
    if single:
        stand = "group stands" if single == 1 else "groups stand"
        parts.append(
            f"{single} more {stand} out, but {'has' if single == 1 else 'have'} only"
            " one ad, so that’s no pattern yet."
        )
    return dict(
        say=" ".join(parts) + at.unlabelled(),
        lists=lists,
        notes=[
            "An ad is in several groups at once, one for each kind of label. So the"
            " same few ads can be behind several lines. Don’t add them up."
        ],
    )


def _make(at):
    if not at.labelled():
        return dict(say=NO_LABELS, ideas=[], then=at.command("save-labels"))
    table = ad_ideas.by_look(at.shown, at.rule, at.brand, at.guide)
    ideas = [
        dict(
            theme=idea["theme"]["name"],
            look=idea["look"]["name"],
            why=ad_ideas.reasons(idea, at.money),
        )
        for idea in table["ideas"]
    ]
    cells = [cell for row in table["rows"] for cell in row["cells"] if cell]
    if ideas:
        first = f"{ideas[0]['theme']} as {ideas[0]['look']}"
        said = f"There {'is' if len(ideas) == 1 else 'are'} {many(len(ideas), 'idea')}"
        said += f" next to what works well{', such as' if ideas[1:] else ':'} {first}."
        said += f" {ideas[0]['why'][0]}"
        aim = at.aim()
        name, amount = aim.rsplit(
            ", " if at.rule["some"] and not at.rule["goal"] else " of ", 1
        )
        said += f" {name[0].upper()}{name[1:]} is {amount}."
    elif said := at.unjudged():
        said += " So there is no idea from what works yet."
    elif any((cell["status"] or {}).get("key") == "good" for cell in cells):
        said = "You already have an ad for every mix with what works well, so there is"
        said += " no new idea from it. no_ad_yet shows what no ad has yet."
    else:
        said = "No mix of message and look works well yet, so there is no idea from it."
    left = variety(at.every, at.brand, at.guide)["open"]
    titles = {key: title for key, title, _ in PAGES}
    return dict(
        say=said + at.unlabelled(),
        ideas=ideas,
        no_ad_yet={titles[axis]: names for axis, names in left.items()},
        then="To turn this into briefs, run " + at.command("next-briefs") + ".",
        notes=[
            "Each idea keeps the message or the look of an ad that did well and changes"
            " the other one. That’s a reason to try it, not a promise. One ad alone is"
            " no pattern."
        ],
    )


def _alike(at):
    look = variety(at.shown, at.brand, at.guide)
    words = ad_ideas.repeated(at.shown, ad_ideas.wordings(at.every), at.rule)
    said = f"{many(look['ads'], 'ad')} {'has' if look['ads'] == 1 else 'have'}"
    said += f" {many(look['pictures'], 'different picture')}"
    if look["messages"]:
        said += f" and {many(look['messages'], 'different message')}"
    said += "."
    if look["message_unknown"]:
        have = "has" if look["message_unknown"] == 1 else "have"
        said += (
            f" The messages are those of {look['ads'] - look['message_unknown']} ads."
            f" {look['message_unknown']} {have} no clear labels for the question and the"
            " audience, so nobody can tell if one of them says the same."
        )
    if bare := look["no_picture"]:
        said += f" {bare} of them {'has' if bare == 1 else 'have'} no picture here."
    group = lambda row, **more: dict(
        more,
        ads=at.ads_named(row["ads"]),
        **share_said(row["share"], at.all["blank"]),
    )
    same = lambda rows: [
        dict(
            words=row["text"],
            differ=[
                dict(words=said, ads=at.ads_named(names))
                for said, names in row["differ"]
            ],
            ads=at.ads_named(row["ads"]),
            **at.numbers(row),
            **at.share(row),
        )
        for row in rows
    ]
    return dict(
        say=said,
        same_picture=[group(row, places=row["places"]) for row in look["alike"]],
        # Close to each other, but each looks more like another ad.
        nearly_the_same_picture=[at.ads_named(pair) for pair in look["edges"]],
        same_cards=[
            dict(ads=at.ads_named(row["ads"]), pictures=row["pictures"])
            for row in look["reused"]
        ],
        same_message=[
            group(row, says=row["says"], places=row["places"])
            for row in look["same_message"]
        ],
        same_headline=same(words["headline"]),
        same_text=same(words["text"]),
        no_picture=look["no_picture"],
        without_clear_labels=look["message_unknown"],
        notes=[
            "same_picture compares the first picture of each ad. same_cards is about all"
            " pictures of a carousel.",
            "The same ad in two places is no repeat, unless the same people see both.",
            "This compares the person’s own ads. It isn’t a score from Meta.",
        ],
    )


def _find(at):
    """The ad somebody means, by its name or the kit's name for it."""
    check(at.name, 'Say which ad, such as --ad ad-001 or --ad "Its name".')
    said = at.name.strip().casefold()
    alone = {ad["ad"]: ad_title(ad).casefold() for ad in at.every}
    # The kit's own name comes first. An ad in Meta can be called the same.
    if names := [name for name in kit_names(at.every) if name == said]:
        ad, version = named(at.every, said)
        names = [ad["ad"]]
    else:
        names = [
            name
            for name, title in at.title.items()
            if title.casefold() == said or alone[name] in (said, _plain(said))
        ]
        ad, version = (None, None) if names else named(at.every, said)
    if not names:
        ads = sorted(at.every, key=lambda ad: -at.sums(ad)["spend"])
        some = [f"{at.title[ad['ad']]} ({ad['ad']})" for ad in ads[:12]]
        more = f" and {len(ads) - 12} more" if ads[12:] else ""
        there = ", ".join(some) + more
        check(names, f"There is no ad called {plain_name(at.name)}. There is: {there}.")
    check(
        len(names) == 1,
        f"Several ads have that name: {', '.join(names)}. Use one of these.",
    )
    check(
        names[0] in at.by, "This ad isn’t one of the chosen ads, or it didn’t run then."
    )
    if version and len(whole(ad)) > 1:
        found = at.version(at.by[names[0]], version)
        check(found, "This version didn’t run in these days, or nobody can tell.")
        return found["ad"]
    return names[0]


def _namesake(at, name):
    """Another ad that is called like this one's name in the kit."""
    said = at.name.strip().casefold()
    return [
        f"Another ad has the name {said} in Meta. That one is {ad['ad']} here."
        for ad in at.every
        if ad_title(ad).casefold() == said and ad["ad"] != re.sub(r"-v\d+$", "", name)
    ]


def _lately(at, name):
    """The ad next to itself in the days before, or None."""
    if not (two := at.periods()):
        return None
    base = re.sub(r"-v\d+$", "", name)
    ad = every = next(ad for ad in at.fit if ad["ad"] == base)
    if base != name:
        ad = only(every, named([every], name)[1])
        first, last = two[1][0], two[0][1]
        if any(first <= day <= last for day in every["daily"].keys() - ad["daily"]):
            return None  # Another version ran on some of these days.
    now, before = (_part(at, span, between(ad, *span)) for span in two)
    return dict(now=now, before=before)


def _newest(at, name):
    """What the newest version did, if that isn't what the whole ad did."""
    *_, whole_ad = at.judged(at.by[name])
    newest, row, key = at.now(name)
    if not key or key == whole_ad:
        return ""
    who = {True: "The version that runs now", False: "The last version"}
    said = who.get(at.by[name]["running"], "The newest version")
    return f" {said} {verdict(key, at.rule)}. {at.line(newest, row)['why']}"


def _one(at):
    name = _find(at)
    line, found, lately = at.line(name), _read(at, name), _lately(at, name)
    weak, version = _weakest(at, name, found), found.get("version")
    counted = at.counted and f"{at.counted}, of those who clicked"
    steps = [
        dict(
            step=ad_steps.SAID[row["key"]]["title"],
            about=(row["key"] == "result" and counted)
            or ad_steps.SAID[row["key"]]["about"],
            rate=percent(row["rate"], 2),
            usual=percent(row["usual"], 2),
            state=ad_steps.STATES[row["state"]],
        )
        for row in found["steps"]
    ]
    # The numbers of the whole ad are true. They're no word about how it is now.
    called = line["name"] + (", all versions together" if version else "")
    said = f"{called}: {line['status']}. {line['why']}" if line["status"] else ""
    said = said or f"{called}: {at.open_days() or no_status(at.shown)}"
    if gone := [d for d, row in at.by[name]["daily"].items() if row["spend"] is None]:
        said += f" There is no number for spend for {_each_day(gone)}."
    if gone := [day for day, row in at.by[name]["daily"].items() if row.get("unknown")]:
        said += f" There is no number of results for {_each_day(gone)}."
    if "click_rate_on_paired_days" in line:
        daily = at.by[name]["daily"]
        said += " The click rate is incomplete."
        for field in ("impressions", "clicks"):
            missing = sorted(d for d, row in daily.items() if row[field] is None)
            if missing:
                said += f" Missing {field} on {_each_day(missing)}."
        unpaired = sum(
            row["clicks"] or 0 for row in daily.values() if row["impressions"] is None
        )
        if unpaired:
            said += f" The partial rate leaves out {many(unpaired, 'reported click')}."
    base, versions = re.sub(r"-v\d+$", "", name), []
    if base != name:
        first, last = at.span
        around = [d for d in at.by[name]["versions"][0]["maybe"] if first <= d <= last]
        if around:
            said += (
                f" {_each_day(around)} {'isn’t' if len(around) == 1 else 'aren’t'} in"
            )
            said += " it, because nobody can tell which version ran then."
        if name != f"{base}-v{whole(at.by[base])[-1]['n']}":
            said += f" {EARLIER}"
    elif len(whole(at.by[name])) > 1:
        found_ = [at.version(at.by[name], version) for version in whole(at.by[name])]
        versions = [at.line(one["ad"]) for one in found_ if one]
        said += _newest(at, name)
    if weak:
        what = WEAKEST[found["first"]].format(weak["rate"])
        if found["first"] == "result" and at.counted:
            what = what.replace("a result.", f"a result ({at.counted}).")
        others = OTHERS.get(at.by[name]["kind"], "ads of this kind")
        of_it = f" of version {version}" if version else ""
        said += f" The weakest step{of_it} is {weak['step']}. {what} With your other"
        said += f" {others}"
        said += f" it’s usually {weak['usual']}."
    elif any(
        row["state"] == "open" and row["key"] == "click" for row in found["steps"]
    ):
        said += " The click step can’t be compared."
    elif any(row["usual"] for row in steps):
        whose = f"No step of version {version}" if version else "No step"
        said += f" {whose} is clearly weaker than usual."
    elif version and not any(row["state"] == "few" for row in found["steps"]):
        said += f" Version {version} has too few numbers of its own"
        said += " in these days." if at.first else " so far."
    else:
        said += " There aren’t enough other ads to compare its steps with."
    if found.get("past"):
        said += f" {EARLIER}"
    if (
        lately
        and lately["now"]["cost_per_result"]
        and lately["before"]["cost_per_result"]
    ):
        now = lately["now"]
        span = now["first"], now["last"]
        said += (
            f" {'On' if span[0] == span[1] else 'From'} {_days(*span)} a result cost"
        )
        said += f" {now['cost_per_result']}, and in the {many(length(span), 'day')}"
        said += f" before {lately['before']['cost_per_result']}."
    return dict(
        say=said,
        ad=line,
        **(dict(versions=versions) if versions else {}),
        change_first=weak,
        **(dict(steps_of=f"{name}-v{version}") if version else {}),
        steps=steps,
        **(dict(watched=_playback(found)) if found["watched"] else {}),
        lately=lately,
        notes=[
            *_namesake(at, name),
            *([PLAYS] if found["watched"] else []),
            "Change one thing at a time. Otherwise nobody can tell what helped.",
            LUCK,
        ],
    )


ANSWERS = dict(
    stop=_stop,
    more=_more,
    changed=_changed,
    new=_new,
    lose=_lose,
    works=_works,
    make=_make,
    alike=_alike,
    ad=_one,
)


def answer(
    question,
    ads,
    settings,
    brand,
    guide,
    lists=None,
    *,
    command=lambda words: words,
    days=None,
    first=None,
    last=None,
    campaign=None,
    kind=None,
    running=None,
    ad=None,
):
    """One question about the chosen ads and days."""
    choice = dict(days=days, first=first, last=last)
    choice |= dict(campaign=campaign, kind=kind, running=running, ad=ad)
    at = _Answer(question, ads, settings, brand, guide, lists, command, choice)
    found = ANSWERS[question](at)
    return dict(
        network=False,
        saved=False,
        question=QUESTIONS[question],
        say=found.pop("say"),
        **at.head,
        **found,
        rules=at.rules,
    )


def ask(workspace, question=None, **choice):
    """Read the saved ads and answer. Without a question, list the ready ones."""
    from .ad_groups import choices
    from .ad_import import load
    from .load_ads import _kit

    command = lambda words: _kit(workspace, words)
    if not question:
        rows = [dict(ask=key, question=said) for key, said in QUESTIONS.items()]
        return dict(
            network=False,
            saved=False,
            questions=rows,
            then="Pick the one that is closest to what the person asked, such as "
            + command("ask-ads stop --days 14")
            + ". The question ad also needs --ad.",
            choices="--days N, --from DATE, --to DATE, --campaign NAME, --kind image,"
            " --running yes",
        )
    brand, tax, ads, guide, settings = load(workspace)
    lists = choices(brand, tax)
    return answer(
        question, ads, settings, brand, guide, lists, command=command, **choice
    )
