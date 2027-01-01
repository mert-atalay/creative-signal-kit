"""What earlier tests showed, as cards that a person and an assistant can both read.

A card is one chosen brief, the ad that ran for it and its latest checked numbers. It's
built again each time from the saved briefs and results, so a corrected number or a
withdrawn result changes every place that uses it. Nothing here is a cause.
"""

from .ad_days import named

# What a card is worth for the next brief.
STATES = dict(
    worked="Worked",
    missed="Missed",
    unclear="Not clear",
    check="Check again",
    withdrawn="Withdrawn",
)
# The reason an ad gives. Two tests of it that end differently are a conflict.
REASON = ("question", "audience", "angle")
ABOUT = (*REASON, "theme", "hook", "visual_format", "format")
# An earlier test that has no card any more, and what to say when a card gives no reason.
GONE = dict(dropped="Dropped", unreadable="Can’t be read")
WHY = dict(
    dropped="You dropped that brief since.",
    unreadable="The file with the saved results is damaged. Restore it from a copy.",
    corrected="Its numbers were corrected since.",
)
MOST = 5  # Earlier tests that one brief can build on.


def state(row):
    """Only a clear result is an example of what works or doesn't."""
    if row["outcome"] == "withdrawn":
        return "withdrawn"
    if not row.get("observed"):
        return "check"
    return row["outcome"] if row["clear"] else "unclear"


def cards(rows, briefs):
    """One card for each test with a saved result, and the tests that disagree with it.

    `rows` come from brief_results.learned, and `briefs` are all the saved ones by name.
    """
    found = []
    for row in rows:
        brief, target = briefs[row["brief"]], row["target"]
        found.append(
            dict(
                id=row["brief"],
                title=brief["title"],
                state=state(row),
                about={key: brief[key] for key in ABOUT if key in brief},
                promise=row["promise"],
                changes=brief.get("changes", ""),
                ad=row["ad"],
                period=row["period"],
                market=target["market"],
                goal=target["goal"],
                currency=target["currency"],
                counted=target["result"],
                observed=row.get("observed"),
                good=target["amount"],
                weak=target["weak"],
                checked=(row.get("last_read") or row.get("read_on") or [None])[-1],
                why=row.get("unclear") or row.get("reason") or "",
                receipt=row.get("receipt"),
                on=(row.get("recorded") or "")[:10],
                used_by=[
                    other["id"]
                    for other in briefs.values()
                    if any(
                        use["brief"] == row["brief"]
                        for use in other.get("learned_from", ())
                    )
                ],
            )
        )
    for card in found:
        card["against"] = [
            other["id"] for other in found if _disagree(card, other)
        ]
    return found


def _disagree(one, other):
    """Two clear results for the same reason, place and goal that end differently."""
    return {one["state"], other["state"]} == {"worked", "missed"} and all(
        a == b
        for a, b in [
            (one["market"], other["market"]),
            (one["goal"], other["goal"]),
            *((one["about"].get(key), other["about"].get(key)) for key in REASON),
        ]
    )


def _ended(why):
    """A person's own reason may have no full stop."""
    return why if not why or why[-1] in ".!?" else why + "."


def faults(brief, known, ads):
    """What is wrong with the earlier tests that a new brief says it uses."""
    given = brief.get("learned_from")
    if given is None:
        return []
    shape = isinstance(given, list) and 0 < len(given) <= MOST
    if not shape or not all(
        isinstance(use, dict)
        and use.keys() == {"brief", "why"}
        and isinstance(use["brief"], str)
        and isinstance(use["why"], str)
        and 0 < len(use["why"].strip()) <= 300
        and use["why"].isprintable()
        for use in given
    ):
        return [
            f"Give learned_from as a list of 1 to {MOST} tests, each with brief and why."
        ]
    said, by_id, places = [], {card["id"]: card for card in known}, set()
    for name in brief.get("based_on") or ():
        try:
            _, version = named(ads, name) if isinstance(name, str) else (None, None)
        except ValueError:
            continue
        for ad in ads:
            if ad["ad"] == str(name).partition("-v")[0]:
                version = version or ad["versions"][-1]
        if version:
            places.add((version["market"], version["goal"]))
    for use in given:
        name, card = use["brief"], by_id.get(use["brief"])
        if not card:
            said.append(f"{name} has no saved result, so nothing was learned from it.")
        elif card["state"] not in ("worked", "missed"):
            said.append(
                f"{name} is no lesson. {_ended(card['why'])}".strip()
                + " Leave it out of learned_from. You can mention it in why."
            )
        elif (card["market"], card["goal"]) not in places:
            said.append(
                f"{name} ran in another place or for another goal than the ads this"
                " brief is based on, so it says nothing about this one."
            )
        elif left := [other for other in card["against"] if other not in use["why"]]:
            said.append(
                f"{name} {card['state']}, but {' and '.join(left)} ended the other way"
                " for the same reason. Name that in why too."
            )
    names = [use["brief"] for use in given]
    if len({*names}) < len(names):
        said.append("Name each earlier test once in learned_from.")
    return said


def keep(brief, known):
    """Save which numbers the brief saw, so a later correction can be noticed."""
    by_id = {card["id"]: card for card in known}
    if brief.get("learned_from", ()) is None:
        del brief["learned_from"]  # A form can come back with an empty part.
    for use in brief.get("learned_from", ()):
        card = by_id[use["brief"]]
        use.update(
            ad=card["ad"], said=card["state"], receipt=card["receipt"]
        )


def uses(brief, known):
    """The earlier tests behind a brief, and what became of each since then.

    `known` is None if nobody can read the saved results.
    """
    by_id, found = {card["id"]: card for card in known or ()}, []
    for use in brief.get("learned_from", ()):
        card = by_id.get(use["brief"])
        # Only a chosen brief has a card. A saved result itself never goes away.
        gone = "dropped" if known is not None else "unreadable"
        now = card["state"] if card else gone
        row = dict(
            brief=use["brief"],
            title=card["title"] if card else "",
            ad=use["ad"],
            why=use["why"],
            said=STATES[use["said"]],
            still=now == use["said"],
        )
        if not row["still"]:
            row["now"] = (STATES | GONE)[now]
            row["because"] = (card["why"] if card else WHY[now]) or WHY["corrected"]
        elif card["ad"] != use["ad"]:
            row["because"] = f"Another ad counts for it now, {card['ad']}. It ended the same way."
        elif card["receipt"] != use["receipt"]:
            row["because"] = "Its numbers were corrected since. The answer is the same."
        found.append(row)
    return found


def reply(workspace):
    """All cards for a person who asks what they learned so far. It only reads."""
    from . import ad_briefs, brief_results
    from .ad_import import load

    brand, _, ads, _, settings = load(workspace)
    briefs = {brief["id"]: brief for brief in ad_briefs.saved(workspace)}
    known = cards(brief_results.learned(workspace, brand, ads, settings, briefs), briefs)
    shown = {card["id"] for card in known}
    waiting = [
        dict(id=brief["id"], title=brief["title"])
        for brief in briefs.values()
        if brief["status"] == "chosen"
        and brief.get("result_plan")
        and brief["id"] not in shown
    ]
    count = lambda key: sum(card["state"] == key for card in known)
    said = [f"{count(key)} {name.lower()}" for key, name in STATES.items() if count(key)]
    if waiting:
        said.append(f"{len(waiting)} without a saved result")
        then = (
            "Ask which ad ran for each brief under waiting, and follow"
            " docs/brief-results.md to check what happened."
        )
    elif not known:
        then = "Suggest their next briefs, and let them choose one before its ad runs."
    return dict(
        network=False,
        saved=False,
        say=", ".join(said) + "."
        if said
        else "No brief with a cost goal is chosen yet, so there is no test to learn from.",
        rules=[
            "Only worked and missed are lessons. Each is about one ad in one place, and"
            " nobody knows the cause.",
            "If against names another test, tell the person both.",
            "Don’t copy these into your own memory. They can change or be withdrawn, so"
            " ask the kit again each time.",
        ],
        cards=[
            {key: value for key, value in card.items() if key != "receipt"}
            for card in known
        ],
        **(dict(waiting=waiting) if waiting else {}),
        **(dict(then=then) if waiting or not known else {}),
    )
