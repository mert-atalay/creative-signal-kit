"""The weekly note: at most five lines, taken only from answers that exist.

It picks from the other questions and adds no rule or number of its own. My ads shows the
same lines, made here, so the page and the command can't say two things.
"""

from fractions import Fraction

from . import ad_briefs, brief_results, lessons
from .ad_days import back, between, length
from .ad_status import COST, FEW, moved, shifted, stands_out
from .ads_data import many

OLD = 7  # Numbers that end longer ago than this many days say little about now.
ABOUT = dict(
    cost="What changed",
    money="Stop or give more",
    test="Tests",
    make="Make next",
    data="What is missing",
)
SAVED = "week"  # A lesson that somebody took back is news for this long, in days.
NOTES = (
    "Say the lines in this order, in your own short words, and name the ad of each. Keep"
    " the numbers as they are.",
    "“Nothing is clear enough” is a good answer. Don’t look for a winner yourself.",
    "The note changes nothing and sends nothing. For more about one line, ask that"
    " question: stop, more, changed, make or ad.",
)


def saved(workspace, brand, ads, settings):
    """The briefs, and what the tests showed. None if that history can't be read."""
    briefs = ad_briefs.saved(workspace)
    return dict(
        briefs=briefs,
        tests=ad_briefs.tested(workspace, brand, settings, ads, briefs),
    )


def shown(workspace, ads, settings, brand, guide, lists, today):
    """The same note for My ads, or nothing before the first ad."""
    from .ad_questions import answer

    if not ads:
        return None
    found = answer(
        "week",
        ads,
        settings,
        brand,
        guide,
        lists,
        tests=saved(workspace, brand, ads, settings),
        today=today,
    )
    return dict(found["page"], lines=found["lines"])


def is_old(newest, today):
    """If the newest day is more than a week back. numbers.old does it on the page."""
    return length([newest, today]) - 1 > OLD


def note(at):
    """The lines for the chosen ads, which are all of them, and which days they're about."""
    from .ad_questions import _days  # Both files read each other.

    lines = [
        dict(key=key, about=ABOUT[key], parts=parts)
        for key, make in MAKERS.items()
        if (parts := make(at))
    ]
    if not at.loaded:
        said = "No results are loaded yet, so this note has no numbers."
        return dict(say=said, lines=lines, notes=[*NOTES], page=dict(say=said))
    two, (first, last) = at.periods(), at.loaded
    days = two[0] if two else [max(first, back(last, 6)), last]
    said = f"This note is about {_days(*days)}"
    said += f", next to {_days(*two[1])}." if two else "."
    if [first, last] != days and any(line["key"] == "money" for line in lines):
        said += f" What to stop or give more goes by all loaded days, {_days(first, last)}."
    old = (
        f"The newest numbers are from {_days(last, last)}, more than a week ago. Load"
        " newer days before you act on this."
    )
    late = is_old(last, at.today)
    return dict(
        say=f"{old} {said}" if late else said,
        days=days,
        old_numbers=late,
        lines=lines,
        notes=[*NOTES],
        page=dict(say=said, old=old, after=OLD, newest=last),
    )


def _ad(at, name, say):
    return dict(ad=name, name=at.title[name], say=say)


def _brief(brief, say, ad=None):
    row = dict(brief=brief["id"], name=brief["title"], say=say)
    return row | (dict(ad=ad) if ad else {})


def _shifts(at):
    """The ads whose cost clearly changed, and by how much, the biggest change first."""
    two = at.periods()
    if not two or not at.rule:
        return []
    rows = next(
        (
            row["ads"]
            for row in moved(at.fit, at.rule, two, at.shown)["lists"]
            if row["key"] == COST[0]
        ),
        [],
    )
    each = lambda row: Fraction(row["paid"]) / row["results"]
    found = []
    for row in rows:
        was, now = each(row["before"]), each(row["now"])
        if at.by[row["ad"]]["running"] is not False:
            found.append((max(was, now) / min(was, now) if min(was, now) else 0, row))
    found.sort(key=lambda pair: -pair[0])
    return [row for _, row in found]


def _compared(at, two):
    """How many ads have enough results in both weeks to change clearly."""
    enough = lambda ad, days: (between(ad, *days)["results"] or 0) >= FEW
    return sum(
        ad["running"] is not False and enough(ad, two[0]) and enough(ad, two[1])
        for ad in at.fit
    )


def _cost(at):
    from .ad_questions import _day

    two = at.periods()
    if not two or not at.rule:
        return []  # The last line says what is missing for it.
    some, among = _shifts(at), _compared(at, two)
    rows = [row for row in some if shifted(row["before"], row["now"], among)]
    if not rows:
        say = "No running ad’s cost per result clearly changed."
        if some:
            say += f" {many(len(some), 'ad')} moved, but with {many(among, 'ad')} to look at,"
            say += " luck alone often moves one that much."
        return [dict(say=say)]
    row, rest, days = rows[0], rows[1:], many(length(two[0]), "day")
    now, was = row["now"], row["before"]
    up = Fraction(now["paid"]) * was["results"] > Fraction(was["paid"]) * now["results"]
    say = f"A result cost {at.money(now['each'])}, {'up' if up else 'down'} from"
    say += f" {at.money(was['each'])} in the {days} before. That’s"
    say += f" {many(now['results'], 'result')} next to {was['results']}, and luck alone"
    say += " would rarely do it."
    changed = at.by[row["ad"]]["versions"][-1].get("changed")
    if changed and two[1][0] <= changed <= two[0][1]:
        say += f" The ad was edited on {_day(changed)}."
    if rest:
        say += f" {many(len(rest), 'other ad')} changed clearly too."
    if luck := len(some) - len(rows):
        say += f" {many(luck, 'other ad')} moved, but luck alone often moves one that much."
    return [_ad(at, row["ad"], say)]


def _money(at):
    """One ad to look at for stopping and one for more money, if that is clear."""
    from .ad_questions import _more, _none_runs, _stop

    if not at.loaded:
        return []
    rows = at.running() + at.running(None)
    if not rows:
        return [dict(say=_none_runs(at))]
    wait = sum(key in ("open", "early", None) for *_, key in rows)
    left = f" {many(wait, 'ad isn’t', 'ads aren’t')} clear yet." if wait else ""
    nothing = "Nothing is clear enough to stop."
    if why := at.unjudged(rows):
        return [dict(say=f"{nothing}{left} {why}")]
    stop, more, parts = _stop(at), _more(at), []
    if not at.running() or "ask_if_running" in {*stop, *more}:
        say = "Your files don’t say if every ad runs, so an ad that may not run isn’t"
        parts.append(dict(say=f"{say} named here. Look in Ads Manager."))
    judged = [row for row in rows if row[2] not in ("early", None)]
    lines = {name: row for name, row, _ in judged}
    clear = lambda some: [
        row for row in some if stands_out(lines[row["ad"]], at.rule, row["ad"], len(judged))
    ]
    luck = f"with {many(len(judged), 'ad')} to choose from, luck alone often makes one look"
    luck += " like this"
    # What the last week says can turn what all the days say. Then it has to wait.
    up, down = set(), set()
    for row in _shifts(at):
        paid, before = (Fraction(row[k]["paid"]) for k in ("now", "before"))
        rose = paid * row["before"]["results"] > before * row["now"]["results"]
        (up if rose else down).add(row["ad"])
    steady = lambda some, turned: [
        row for row in some if row["ad"].partition("-v")[0] not in turned
    ]
    dear = steady(stop["ads"], down)
    if found := clear(dear):
        row = found[0]
        over = row.get("above_goal") or row.get("above_others")
        say = f"Look at this one first if you want to stop one. {row['why']}"
        if row["results"]:
            say += f" Together, its results cost {over} more than expected."
        if weak := row.get("change_first"):
            say += f" Its weakest step is {weak['step']}, so you can change that first."
        parts.append(_ad(at, row["ad"], say))
    elif dear:
        say = f"{nothing} This one comes closest. {dear[0]['why']} But {luck}."
        parts.append(_ad(at, dear[0]["ad"], say))
    elif stop["ads"]:
        say = "It costs more over all loaded days, but its cost went down lately. So look"
        parts.append(_ad(at, stop["ads"][0]["ad"], f"{say} again before you stop it."))
    elif at.running():
        parts.append(dict(say=nothing + left))
    good = steady(more["ads"], up)
    if found := clear(good):
        say = f"This one could get more money, in a small step. {found[0]['why']}"
        parts.append(_ad(at, found[0]["ad"], say))
    elif good:
        say = f"This one is the first to watch for more money. {good[0]['why']} But {luck}."
        parts.append(_ad(at, good[0]["ad"], say))
    elif more["ads"]:
        row = more["ads"][0]
        say = "It works well over all loaded days, but its cost went up lately. So wait"
        parts.append(_ad(at, row["ad"], f"{say} before you give it more money."))
    if stop["ads"] and wait:
        parts.append(dict(say=left.strip()))
    return parts


def _test(at):
    """One thing about a test: a result that is due, or a lesson that doesn't hold."""
    from .ad_questions import _day

    if at.tests is None:
        say = "The saved test results can’t be read. Ask what happened to a brief to see"
        return [dict(say=f"{say} what is wrong.")]
    briefs, cards = {b["id"]: b for b in at.briefs}, {c["id"]: c for c in at.tests}
    newest = at.loaded and at.loaded[1]
    for brief, rows in _open_tests(at, cards):
        done = [row for row in rows if row["enough"]]
        if not done:
            continue
        title = at.title[done[0]["ad"].partition("-v")[0]]
        say = f"{title} started after you chose this brief, and has the days and the spend"
        say += " that its test asks for. If that’s the ad for it, check the result."
        if not _read(at, done[0]):
            say += " Some results can still come in, so first load them again on"
            say += f" {_day(done[0]['ready'])} or later."
        if done[1:]:
            say += f" {many(len(done) - 1, 'other ad')} could be it too."
        return [_brief(brief, say, done[0]["ad"])]
    alive = {b["id"] for b in at.briefs if b["status"] != "dropped"}
    used = lambda card: [name for name in card["used_by"] if name in alive]
    fresh = lambda card: card["on"] and length([card["on"], at.today]) - 1 <= OLD
    for card in cards.values():
        if card["state"] == "check":
            say = f"Its result no longer counts. {card['why']}"
            return [_brief(briefs[card["id"]], say, card["ad"])]
    for card in cards.values():
        wait = (briefs[card["id"]]["result_plan"]["target"]).get("wait")
        if card["state"] == "unclear" and wait is not None and newest:
            ready = brief_results.ready(card["period"], wait)
            if card["checked"] and card["checked"] < ready:
                return [_brief(briefs[card["id"]], card["why"], card["ad"])]
    for card in cards.values():
        if card["state"] == "withdrawn" and (used(card) or fresh(card)):
            say = f"You took its result back: {card['why']}".rstrip(".") + "."
            if names := used(card):
                say += f" {' and '.join(names)} still {'uses' if len(names) == 1 else 'use'}"
                say += " it, so read that again first."
            return [_brief(briefs[card["id"]], say, card["ad"])]
    for card in cards.values():
        both = [card, *(cards[name] for name in card["against"])]
        if card["against"] and any(used(one) or fresh(one) for one in both):
            say = f"It {lessons.STATES[card['state']].lower()}, and"
            say += f" {' and '.join(card['against'])} ended the other way for the same"
            say += " reason. One ad each can’t settle that."
            return [_brief(briefs[card["id"]], say, card["ad"])]
    return []


def _read(at, row):
    """If the numbers of these days were read late enough for all results to be in."""
    ad = next(ad for ad in at.every if ad["ad"] == row["ad"].partition("-v")[0])
    first, last = row["period"]
    reads = [
        day.get("read_on") or ""
        for on, day in ad["daily"].items()
        if first <= on <= last
    ]
    return min(reads) >= row["ready"]


def _open_tests(at, cards):
    """Chosen briefs without a saved result, each with the ads that could be it."""
    taken = {card["ad"] for card in cards.values() if card["state"] != "withdrawn"}
    for brief in at.briefs:
        if brief["status"] == "chosen" and brief["id"] not in cards:
            plan = brief.get("result_plan")
            rows = brief_results.could_be(plan, at.every) if plan else []
            yield brief, [row for row in rows if row["ad"] not in taken]


def _make(at):
    """One thing to make: a chosen brief without an ad, or else an idea."""
    from .ad_questions import _day, _make as ideas

    cards = {card["id"]: card for card in at.tests or ()}
    waiting = [
        (bool(rows), brief, rows)
        for brief, rows in _open_tests(at, cards)
        if not any(row["enough"] for row in rows)
        and not ad_briefs.made(brief, at.every)
    ]
    for maybe, brief, rows in sorted(waiting, key=lambda row: row[0]):
        say = f"You chose this brief on {_day(brief['decided'])}, and the kit sees no ad"
        say += " for it yet."
        if maybe:
            title = at.title[rows[0]["ad"].partition("-v")[0]]
            say = f"You chose this brief on {_day(brief['decided'])}. {title} started"
            say += " after that, so it may be the ad for it. If it isn’t, make this next."
        return [_brief(brief, f"{say} {brief['message']}")]
    if not at.loaded or not at.labelled():
        return []
    if not (found := ideas(at)["ideas"]):
        return []
    idea = found[0]
    name, _, rest = idea["why"][0].partition(" ")  # It starts with the ad. Say its title.
    why = f"{at.title.get(name, name)} {rest}"
    return [dict(say=f"An idea: {idea['theme']} as {idea['look']}. {why}")]


def _data(at):
    """What the numbers and the labels lack, in up to three sentences."""
    from .ad_questions import _nothing_before

    said = []
    if not at.loaded:
        said.append("No results are loaded. Without them, no ad can be judged.")
    elif not (two := at.periods()):
        said.append(_nothing_before(at))
    else:
        rows = [between(ad, two[1][0], two[0][1]) for ad in at.every]
        both = length([two[1][0], two[0][1]])
        for key, what in (("blank", "spend"), ("unknown", "results")):
            # If no day has one, nobody chose the result yet. The money line says that.
            if 0 < (count := sum(row[key] for row in rows)) < sum(r["days"] for r in rows):
                have = many(count, "ad day has", "ad days have")
                said.append(f"{have} no number for {what} in these {both} days.")
    bare = sum(not any(v["labels"] for v in ad["versions"]) for ad in at.every)
    if bare:
        have, them = ("has", "it") if bare == 1 else ("have", "them")
        said.append(f"{many(bare, 'ad')} {have} no labels, so no group counts {them}.")
    return [dict(say=" ".join(said))] if said else []


MAKERS = dict(cost=_cost, money=_money, test=_test, make=_make, data=_data)
