"""The six questions somebody has about a new ad, answered from what was really read.

Is it different? What is it like, and why? What to change, what to keep, what to test
next? Only a reading of two ads, or the same file with the same words, gives a class.
Labels and fingerprints find the ads to read. They never decide.
"""

from typing import NamedTuple

from . import lineup as sheets_
from .ad_groups import total
from .ad_status import of as status
from .problems import MIXED, listed
from .quotes import from_catalog, given, words

# Closest first. The answer for a new ad is the closest one that somebody found.
CLASSES = {
    "close_variation": (
        "Close variation",
        "It says the same and looks the same as an ad you have.",
    ),
    "message_variation": (
        "Message variation",
        "It gives another reason to care, in a look you already have.",
    ),
    "visual_refresh": (
        "Visual refresh",
        "It says what an ad of yours says, in a new look.",
    ),
    "distinct_concept": (
        "Distinct concept",
        "What people see first and what it promises are both new next to the ads that"
        " were read.",
    ),
    None: (
        "Insufficient evidence",
        "Nobody has read it closely enough next to your other ads to say.",
    ),
}
CHANGE = {
    "close_variation": "Change what people see first, or the promise. Other post text"
    " alone doesn’t make a new idea.",
    "message_variation": "Nothing has to change if you want to test this promise. For a"
    " new idea, give it a new look too.",
    "visual_refresh": "Nothing has to change if you want a fresh look for this promise."
    " For a new idea, change the promise too.",
    "distinct_concept": "Nothing has to change to make it different.",
}
KEEP = {
    "close_variation": "the promise or the look, whichever you don’t change",
    "message_variation": "the look",
    "visual_refresh": "the promise",
}
TEST = {
    "close_variation": "Change one thing people see at once and leave the rest. Then"
    " check it again before you spend money on it.",
    "message_variation": "Run it next to {ad} for the same people and days. Only the"
    " promise should differ.",
    "visual_refresh": "Run it next to {ad} for the same people and days. Only the look"
    " should differ.",
    "distinct_concept": "Run it as an idea of its own. Several things differ at once, so"
    " the result says if this ad works, not which part of it does.",
}
# The promise is new, but nobody sees that at first. So it's still a close variation.
# The same file with the same words. Nobody has to read it, and nothing can be closer.
COPY = "The picture file and the words are the same."
AGAIN = (
    "Don’t load it as a new ad, because people would see the same one twice. For a test,"
    " change one thing people see at once, and check it again."
)
BUTTON = (
    "Load it only if you want to test the button. Then run it next to {ad} and leave"
    " everything else the same."
)
TWICE = (
    "Keep one of the two new ads and remove the other one. Then check the one you keep"
    " again, because this answer is only about the two."
)
COPIED = ", and nobody has to, because the files settle it."
LATE = dict(
    says="It starts like an ad you have.",
    change="Show the new promise in the picture or the first seconds, so people notice it"
    " before they read.",
    keep="Keep the new promise.",
    test="Show the new promise at once and leave the rest. Then check it again before you"
    " spend money on it.",
)
FIRST = "From the first impression."
# What two ads of a class share at once. A reading that saw more of it than that could
# still make the pair closer.
SHARES = {
    "close_variation": {"look", "promise"},
    "message_variation": {"look"},
    "visual_refresh": {"promise"},
    "distinct_concept": set(),
}
SPLIT = (
    "The readings with and without the sound don’t agree on how close the two are, so this"
    " stays open."
)
SAME_PHOTO = (
    "One reader saw the same photo in both, and another one says that they look different."
)
# Why an ad is worth reading next, the strongest reason first.
POINTS = {
    "other_drafts": "This new ad of yours has the same picture or nearly the same words.",
    "same_file": "It has the same picture file.",
    "same_card": "The two share one of their pictures.",
    "same_start": "People see the same thing first in both.",
    "same_photo": "A reader saw the same photo in both.",
    "comes_close": "Somebody who looked at all the pictures says that it comes close.",
    "looks_alike": "The two pictures look nearly the same.",
    "maybe_photo": "It seems to show the same photo, cut or with other words.",
    "same_words": "The words are the same or nearly the same.",
    "same_labels": "The labels say that it has the same message.",
    "same_layout": "It has the same layout.",
}
# Something in the files or a reader's own eyes says that these are close. While one of them
# waits, nobody can call an ad new. A layout only says what to read next.
CLOSE = (
    *("other_drafts", "same_file", "same_card", "same_start", "same_photo", "comes_close"),
    *("looks_alike", "maybe_photo", "same_words"),
)
# These say that the look is the same. The others say that an ad is worth reading.
ALIKE = (
    *("other_drafts", "same_file", "same_card", "same_start", "same_photo"),
    *("looks_alike", "maybe_photo"),
)
# In a small account many ads can share one message, so a few of them are enough.
ENOUGH = 3
# Many ads with one card or one background share a design. Then a few of them are enough too.
DESIGN = {
    "same_card": "The two share one of their pictures, and so do {n} of your ads, so"
    " {few} of them are enough.",
    "maybe_photo": "It seems to show the same photo or the same background, and so do {n} of"
    " your ads. So it can be one design, and {few} of them are enough.",
}
FEW = 3  # So many names fit into one sentence.
NO_LABELS = "Its labels are open, so the kit can’t tell which ads have the same message."
FEW_LABELS = (
    "Most of your ads have no clear labels, so the kit can’t tell which ones have the same"
    " message."
)
SHARED = {"Look": "the look", "Offer": "the offer", "Proof": "the proof"}
# Two ads without one of them have nothing in common there.
NO_OFFER, NO_PROOF = "Neither ad shows a special offer.", "Neither shows additional proof."


NO_CLOSEST = (
    "Nobody said which ads come closest. Look at the sheets again and name one to three of"
    " them under comes_close."
)


class Step(NamedTuple):
    """What to do next, in words and as the command for it, if there is one.

    With `never`, nothing can be done: nobody can read that ad.
    """

    says: str = ""
    run: str = ""
    never: bool = False


def _read(desk, new, name, row=None, *, opening=False):
    """The command that reads a pair. A pair that was read before keeps its order."""
    pair = " ".join(row["order"] if row else (new["id"], name))
    return desk.command(f"compare-ads {pair}{' --opening-only' * opening}")


def of_reading(entry, mine=None):
    """The class of one saved reading and what it rests on. A gap stays a gap.

    `mine` is the new ad somebody asks about. Two new ads can each be the new one.
    """
    if entry.get("split"):
        return None, SPLIT
    found, full = entry["diversity"], entry.get("full")
    if kind := found["overall_diversity"]:
        said = FIRST
        whole = full["promise"] if full else found["semantic_diversity"]["full_message"]
        if kind == "close_variation" and whole in ("different", "different_emphasis"):
            said += (
                " The full ads promise different things, but people see the same"
                " opening first."
            )
        elif kind == "distinct_concept" and whole == "same":
            said += " Later, both ads promise the same."
        return kind, said
    if found.get("silent") and full and full["promise"] in ("same", "different"):
        return _without_words(entry, found, full["promise"] == "same", mine)
    # What a reader left open in the two openings stays open. Whole ads can't fill it in.
    if entry["opened"]:
        return None, " ".join(found["blockers"][:1]) or "The reading left it open."
    if full and full["promise"] == "same" and full["template"] != "unclear":
        kind = (
            "close_variation" if full["template"] == "same" else "visual_refresh"
        )
        return kind, "From reading both whole ads. The openings weren’t read apart."
    if full and full["promise"] == "different":
        look = {
            "same": " They look alike, so it’s no distinct concept.",
            "different": " They look different too.",
        }.get(full["template"], "")
        return None, (
            f"The whole ads promise different things.{look} Nobody checked if people see"
            " the new promise at once, so read the openings."
        )
    return None, " ".join(found["blockers"][:1]) or "The reading left it open."


def _without_words(entry, found, same, mine):
    """A picture without words shows no promise, and a reader saw that. So nothing is open.

    What people meet first is the look. A new promise counts only if the new ad shows it
    at once, and not if it waits in the post text.
    """
    alike = found["visual_diversity"] == "similar"
    if same:
        said = " A picture shows no promise by itself, and the whole ads promise the same."
        return "close_variation" if alike else "visual_refresh", f"{FIRST}{said}"
    is_new = lambda name: name == mine if mine else str(name).startswith("new-")
    new = [side for side in ("left", "right") if is_new(entry.get(side))]
    if len(new) == 1 and new[0] not in found["silent"]:
        said = " The new ad shows its promise at once, and the other picture shows none."
        said += " The whole ads promise different things."
        return "message_variation" if alike else "distinct_concept", f"{FIRST}{said}"
    hides = [entry[side] for side in new if side in found["silent"]]
    if alike:
        said = " The full ads promise different things, but people can’t notice that at first."
        if len(new) == 2 and len(hides) == 1:
            said = f" The full ads promise different things, but {hides[0]} doesn’t show its"
            said += " promise at once."
        return "close_variation", f"{FIRST}{said}"
    which = "the picture of the new one" if len(new) == 1 else "one of the pictures"
    which = f"the picture of {hides[0]}" if len(new) == 2 and len(hides) == 1 else which
    which = "no picture" if len(found["silent"]) == 2 else which
    shows = "shows" if which == "no picture" else "doesn’t show"
    return None, (
        f"The whole ads promise different things, but {which} {shows} a promise at once."
        " So people can’t notice the difference at first."
    )


def joined(entries, mine=None):
    """One entry for one pair. With and without sound, the openings are two readings.

    The closest class counts, so a pair that looked alike once is never called new. That is
    also true if the other reading stayed open. A whole reading goes with any of them,
    since it has no sound setting.
    """
    full = next((entry["full"] for entry in entries if entry.get("full")), None)
    every = [dict(entry, full=full) for entry in entries]
    opened = [e for e in every if e["opened"]] or every
    class_of = lambda entry: of_reading(entry, mine)[0]
    order = [*CLASSES]
    best = min(opened, key=lambda entry: order.index(class_of(entry)))
    if kind := class_of(best):
        waits = [entry for entry in opened if not class_of(entry)]
        if any(_shared(entry) - SHARES[kind] for entry in waits):
            return dict(best, split=True)
    return best


def _shared(entry):
    """What a reader saw as alike in two openings, also if the rest stayed open."""
    found = entry["diversity"]
    alike = dict(
        look=found["visual_diversity"],
        promise=found["semantic_diversity"]["opening_promise"],
    )
    return {part for part, said in alike.items() if said == "similar"}


def same_file(twins):
    """The new ads with the same picture files and the same words. They need no reader."""
    return [
        twin["ad"]
        for twin in twins
        if twin["file"] and twin["words"] and not twin["differ"]
    ]


def _by_file(result):
    """Each ad with the same picture files and the same words. Labels have no say."""
    main = result["main"]
    found = same_file(result["twins"])
    if (
        result["key"] == "copy"
        and main["looks"] == "file"
        and main["words"]
        and not main["differ"]
    ):
        found.insert(0, main["ad"])
    return found


def pairs(desk, new, result, lineup=None):
    """Each ad that somebody or the files compared with this one, the closest first."""
    found, entries = {}, {}
    named = {row["ad"] for row in (lineup or {}).get("comes_close", ())}
    photos = {row["ad"] for row in (lineup or {}).get("same_photo", ())}
    for entry in result["read"]:
        other = entry["right"] if entry["left"] == new["id"] else entry["left"]
        entries.setdefault(other, []).append(entry)
    for other, rows in entries.items():
        entry = joined(rows, new["id"])
        kind, said = of_reading(entry, new["id"])
        why = (entry["full"] or {}).get("why", "") or _saw(desk, new, entry)
        whole = entry["full"] or {}
        late = whole.get("promise") == "different"
        apart = late and whole.get("template") == "different" and not entry["opened"]
        # The same photo in another treatment can be a new look, and two readers settle that.
        photo = other in photos or sheets_.saw_photo(desk, other, new["id"])
        clash = clashes(entry, kind, photo)
        split = bool(entry.get("split"))
        silent = bool(entry["opened"] and entry["diversity"].get("silent"))
        hides = late and silent and not (kind or clash or split)
        if clash:
            kind, said = None, SAME_PHOTO
        found[other] = dict(
            ad=other, kind=kind, basis=said, why=why, read=True, late=late, apart=apart,
            hides=hides, clash=clash, split=split, opened=bool(entry["opened"]),
            could=_could(entry, apart), order=(entry["left"], entry["right"]),
            changed=entry["diversity"].get("changed") or [],
        )
    for same in _by_file(result):
        other = _version(desk, same)
        if _catalog(new) or _catalog(other):
            continue  # People saw other words than these, and nobody knows which.
        # A fact about the files. No reading of this pair or of another one is closer.
        row = found.get(same) or dict(read=False, why="", order=(new["id"], same))
        found[same] = dict(
            row,
            ad=same,
            kind="close_variation",
            basis=COPY,
            copy=True,
            button=_other_button(new, other),
            late=False,
            apart=False,
            hides=False,
            clash=False,
            split=False,
            opened=bool(row.get("opened")),
            could="close_variation",
            changed=[],
        )
    order = [*CLASSES]
    # An ad that also promises the same is closer than one that only starts the same way.
    near = lambda row: (
        *(_copy(desk, row), order.index(row["kind"]), row["late"]),
        # Of two that are just as close, somebody read one and named it as closest by sight.
        *(row["ad"] not in named, row["ad"]),
    )
    rows = sorted(found.values(), key=near)
    for row in rows:
        row["title"] = _called(desk, row["ad"])
        row["draft"] = row["ad"] not in desk.versions
        row["says"] = CLASSES[row["kind"]][0]
    return rows


def _copy(desk, row):
    """First a loaded copy, then one with another button, then a copy among the new ads."""
    if not row.get("copy"):
        return 3
    return 2 if row["ad"] not in desk.versions else int(bool(row["button"]))


def _catalog(ad):
    """If Meta fills in a part of its words, so nobody knows what people read."""
    filled = any(from_catalog(ad.get(key) or "") for key in ("headline", "text"))
    return bool(filled or ad.get("from_catalog"))


def _other_button(new, other):
    """The two buttons, if they differ. Everything else of the two ads is the same."""
    mine, theirs = (given("button", ad.get("button")) for ad in (new, other))
    return (mine, theirs) if mine and theirs and words(mine) != words(theirs) else None


def _once_more(near):
    """What to say and do about an ad that is there already, with the same file and words."""
    first, called = near[0], f"“{near[0]['title']}”"
    says = f"It’s {called} once more, with the same file and the same words."
    if first["draft"]:
        return f"You have this new ad twice. {says}", TWICE
    if first["button"]:
        mine, theirs = first["button"]
        says += f" Only the button differs: “{mine}” here and “{theirs}” there."
        return says, BUTTON.format(ad=called)
    return says, AGAIN


def clashes(entry, kind, one_photo):
    """If one reader saw the same photo in both and another one says they look different."""
    new_look = kind in ("visual_refresh", "distinct_concept")
    return bool(one_photo and new_look and not entry.get("second"))


def _could(entry, apart):
    """The closest class that an open pair can still get, from what a reader saw so far."""
    if entry.get("split"):
        return "close_variation"
    if not entry["opened"]:
        return "distinct_concept" if apart else "close_variation"
    found = entry["diversity"]
    other = found["semantic_diversity"]["opening_promise"] == "different"
    if found["visual_diversity"] == "different":
        return "distinct_concept" if other else "visual_refresh"
    return "message_variation" if other else "close_variation"


def _no_closer(row, rows, way=""):
    """If this pair can't bring the answer closer, so nobody has to read it once more."""
    kind, could = rows[0]["kind"], row["could"]
    if kind in (None, "distinct_concept"):
        return False
    if way in ALIKE and not row["opened"]:
        could = "close_variation"  # The openings can look the same, and nobody read them.
    order = [*CLASSES]
    return order.index(could) >= order.index(kind)


def _saw(desk, new, entry):
    """What a reader wrote down about the two openings, when nobody gave a reason."""
    seen = entry["diversity"].get("evidence") or {}
    said = []
    for side in ("left", "right"):
        cue, name = seen.get(side) or {}, entry[side]
        whose = "here" if name == new["id"] else "there"
        if cue.get("detail"):
            gain = f", for “{cue['gain']}”" if cue.get("gain") else ""
            said.append((whose, f"{cue['detail']}{gain}"))
    return ". ".join(f"Seen first {whose}: {text}" for whose, text in sorted(said))


def _called(desk, name):
    """What a person calls a loaded ad or another new one."""
    given = {draft["id"]: draft["name"] for draft in desk.drafts.saved()}
    return desk.titles.get(name) or given.get(name) or name


def _why(desk, result, near, lineup, close):
    """What the closest ad and this one share, each with where that comes from.

    `close` are the ads that came close at a first look and that nobody read yet.
    """
    said = []
    for row in near:
        if row["why"]:
            said.append(f"The reader’s words, next to “{row['title']}”: {row['why']}")
    names = {row["ad"] for row in near}
    for pair in result["comparisons"]:
        if pair["ad"] not in names:
            continue
        shared = [
            SHARED[line["about"]]
            for line in pair["rows"]
            if line["about"] in SHARED
            and line["state"] in ("same", "near")
            and line["says"] not in (NO_OFFER, NO_PROOF)
        ]
        if shared:
            said.append(
                f"By its files and labels, it shares {listed(shared)} with"
                f" “{pair['title']}”."
            )
    for row in (result["same_start"] or ())[:3]:
        said.append(f"Next to “{_called(desk, row['ad'])}”: {row['says']}")
    for find, called in (("same_photo", "photo"), ("same_layout", "layout")):
        for row in (lineup or {}).get(find, ())[:3]:
            other = f"“{_called(desk, row['ad'])}”"
            said.append(f"The same {called} as {other}: {row['detail']}")
    for row in close:
        said.append(f"Close to “{_called(desk, row['ad'])}”: {row['detail']}")
    return said


def _keep(desk, kind, near, said=""):
    """What to leave as it is. How an ad did counts only after somebody read the pair."""
    if kind not in KEEP:
        return "What makes it different, in the picture and in the promise."
    said = said or f"Keep {KEEP[kind]}."
    did = {row["ad"]: _did(desk, row) for row in near}
    good = next((row["title"] for row in near if did[row["ad"]] == "good"), None)
    costly = next((row["title"] for row in near if did[row["ad"]] == "costly"), None)
    if good and costly:
        return (
            f"{said} “{good}” works well by itself, and “{costly}” costs more than your other"
            " ads. So what both share isn’t what makes the difference."
        )
    if good:
        return f"{said} “{good}” works well by itself."
    if costly:
        return (
            f"{said} But “{costly}” costs more than your other ads, so look at both before"
            " you build on it."
        )
    return said


def _did(desk, row):
    """How a loaded ad did by itself, or None if nobody can tell or it never ran."""
    if row["ad"] not in desk.versions:
        return None
    version = desk.versions[row["ad"]][1]
    own = status(total([version["sums"]]), desk.rule, row["ad"])
    return own and own["key"]


# What else can differ when only the look should. Each is a part that people read.
_WORDS = dict(headline="the headline", text="the post text", button="the button")


def _test(desk, kind, near):
    """The next test, next to the closest ad or the one of them that works well."""
    good = [row for row in near if _did(desk, row) == "good"]
    beside = (good or near)[0]
    said = TEST[kind].format(ad=f"“{beside['title']}”")
    also = [_WORDS[key] for key in beside["changed"] if key in _WORDS]
    if kind == "visual_refresh" and also:
        said = said.replace(
            " Only the look should differ.",
            f" Now {listed(also)} {'differs' if len(also) == 1 else 'differ'} too. Use the"
            " same words in both, or the result is about the whole ad and not about the look.",
        )
    return said


def answer(desk, new, result, lineup=None):
    """The card for the page and for the assistant. None if the picture is gone."""
    if result["draft_missing"]:
        return None
    rows = pairs(desk, new, result, lineup)
    settled = [row for row in rows if row["kind"]]
    kind = settled[0]["kind"] if settled else None
    near = [row for row in settled if row["kind"] == kind]
    if copies := [row for row in near if row.get("copy")]:
        near = [row for row in copies if _copy(desk, row) == _copy(desk, copies[0])]
    # The look of one ad and the promise of another. Then only the two together are new.
    told = [row for row in settled if row["kind"] == "visual_refresh"]
    told = told if kind == "message_variation" else []
    loaded = [row for row in rows if row["read"] and row["ad"] in desk.versions]
    read = len({desk.versions[row["ad"]][0]["ad"] for row in loaded})
    # An ad that is open could still be closer than the ones that were read.
    waits = [row for row in rows if not row["kind"]]
    if kind == "distinct_concept":
        found = _needed(leads(desk, result, lineup), rows)
        close = {ad for way in CLOSE for ad in found[way] or ()}
        # People notice the new promise at once, and that is a fact about the new ad. So an
        # ad that differs as a whole needs no second reading, unless something looks close.
        every = lineup and lineup["seen"] >= lineup["pictures"]
        waits = [r for r in waits if not (every and r["apart"] and r["ad"] not in close)]
    if kind == "distinct_concept" and waits:
        kind, near = None, []
    lead = None
    if kind == "distinct_concept":
        lead = _unread(desk, new, result, rows, lineup, CLOSE)
    if kind == "distinct_concept" and not lead and not read and result["ads"]:
        lead = _first_one(desk, new, result, rows)
    if kind == "distinct_concept" and not lead:
        same = {*leads(desk, result, lineup)["same_labels"]}
        if len(same & {row["ad"] for row in settled}) < min(ENOUGH, len(same)):
            lead = _unread(desk, new, result, rows, lineup, ("same_labels",))
        elif result["blind"] and read < ENOUGH:
            # The labels can't name the ads with the same message, so read a few more.
            done = {row["ad"] for row in rows}
            why = FEW_LABELS if result["open_"] == [] else NO_LABELS
            for name in [n for n in result["references"] if n not in done][:1]:
                says = f"Read it next to {name} too. {why}"
                lead = Step(says, _read(desk, new, name))
    if kind == "distinct_concept" and not lead and lineup and lineup["unnamed"]:
        # Somebody has to say which ads come closest. The same photo is such an answer too.
        if not lineup["same_photo"]:
            lead = Step(NO_CLOSEST, desk.command(f"check-ad {new['id']} --look-at-all"))
    if lead:
        kind = None
    new_idea = kind == "distinct_concept"
    unseen = _unseen(desk, result, near if new_idea else [])
    hidden = new_idea and unseen
    if hidden:  # Nobody can call an ad new for a part that nobody saw or heard.
        kind, waits = None, near
    named, known = (lineup or {}).get("comes_close", ()), {row["ad"] for row in rows}
    close = [row for row in named if row["ad"] not in known]
    title, says = CLASSES[kind]
    if hidden:
        says = "What people saw so far is new next to the ads that were read. But a part"
        says += " of it is still open."
    elif lead:
        says = "It’s new next to the ads that were read. But another one could be closer,"
        says += " and nobody read that one yet."
        if not read:
            says = "It’s new next to the new ads that were read. But nobody read one of your"
            says += " loaded ads next to it yet."
    elif not kind and any(row["clash"] for row in waits):
        waits = [row for row in waits if row["clash"]]
        says = "The readings don’t agree if it looks new, so this stays open."
    elif not kind and waits:
        says = "Somebody read it next to your ads, and one thing is still open."
    basis = [row["basis"] for row in near[:1]] or [row["basis"] for row in waits[:1]]
    todo = Step() if copies else lead or _todo(desk, new, result, rows, lineup)
    if copies:
        says, again = _once_more(near)
    late = kind == "close_variation" and near[0]["late"]
    if hidden:
        todo = Step(unseen[0]["step"])
    found = dict(
        kind=kind,
        title=title,
        says=says,
        basis=" ".join(basis),
        read=f"{read} of your {result['ads']} ads here {'was' if read == 1 else 'were'}"
        f" read next to it{COPIED if copies else '.'}"
        f"{_others(rows) if kind in SHARES and not new_idea else ''}"
        f"{_never(desk, result, rows, lineup)}",
        like=[
            {key: row[key] for key in ("ad", "title", "says", "draft")}
            for row in settled
            if row["kind"] != "distinct_concept"
        ],
        why=_why(desk, result, [*near, *told] or waits, lineup, () if kind else close),
        unseen=[gap["says"] for gap in unseen],
        change=CHANGE.get(kind, ""),
        keep=_keep(desk, kind, near) if kind else "",
        test=again if copies else _test(desk, kind, near) if kind else todo.says,
        todo=todo.says if kind else "",
        run=todo.run,
        looked="",
    )
    if late:
        found.update(LATE, keep=_keep(desk, kind, near, LATE["keep"]))
    if told:
        there = f"“{told[0]['title']}”"
        found.update(
            says=f"It looks like “{near[0]['title']}”, and {there} already gives this"
            " reason to care. So only the two together are new.",
            change="For a new idea, change the look and the promise."
            f" {there} already makes this one.",
        )
    if lineup:
        found["looked"] = (
            f"A reader looked at {lineup['seen']} of {lineup['pictures']} pictures for"
            " the same photo or layout."
        )
    return found


def _others(rows):
    """What the other readings said. One answer stands on top, and it isn't all of them."""
    said = []
    for some, says in (
        ([row for row in rows if row["kind"] == "distinct_concept"], "it’s a distinct concept"),
        ([row for row in rows if not row["kind"]], "it stays open"),
    ):
        names = [f"“{row['title']}”" for row in some]
        if len(names) > FEW:
            names = [*names[:FEW], f"{len(names) - FEW} more"]
        if names:
            said.append(f" Next to {listed(names)} {says}.")
    return "".join(said)


def _unseen(desk, result, near):
    """What nobody saw or heard of this ad, and of each ad its answer rests on."""
    found = list(result["unseen"])
    for row in near:
        version = desk.versions.get(row["ad"])
        other = version[1] if version else desk.drafts.one(row["ad"])
        read = [e for e in result["read"] if row["ad"] in (e["left"], e["right"])]
        for gap in desk.unseen(other, read):
            says = f"In “{row['title']}”: {gap['says']}"
            found.append(dict(gap, says=says, step=f"{says} {gap['step']}"))
    return found


def _first_one(desk, new, result, rows):
    """A loaded ad to read, if only other new ads were read so far."""
    done = {row["ad"] for row in rows}
    names = [*result["references"], *(row["ad"] for row in result["every"])]
    for name in names:
        if name in desk.versions and name not in done and desk.readable(name):
            says = f"Read it next to {name}. Nobody read one of your loaded ads next to it yet."
            return Step(says, _read(desk, new, name))
    return Step("None of your loaded ads can be read next to it, so this stays open.", never=True)


def _needed(found, rows):
    """The ads to read. If many share one card or one background, a few say enough."""
    settled, found = {row["ad"] for row in rows if row["kind"]}, dict(found)
    for way in DESIGN:
        names = found[way] or ()
        if len(names) > ENOUGH and len(settled & {*names}) >= ENOUGH:
            found[way] = []
    return found


def _point(way, names):
    """Why an ad is worth reading."""
    if way in DESIGN and len(names) > ENOUGH:
        return DESIGN[way].format(n=len(names), few=ENOUGH)
    return POINTS[way]


def _unread(desk, new, result, rows, lineup, ways):
    """The strongest hint at an ad that nobody read next to this one, or nothing.

    An ad that somebody may open comes first. The others need something before that. The
    last ones are those that nobody can ever read. Whoever looked at all the pictures names
    the closest ones by sight, so there the next closest one counts instead.
    """
    by_name = {row["ad"]: row for row in rows}
    every = leads(desk, result, lineup)
    found, later, never = _needed(every, rows), None, None
    for way in ways:
        for name in found[way] or ():
            why = _point(way, every[way])
            row = by_name.get(name)
            if row and (row["kind"] or row["hides"] or row["clash"]):
                continue  # It was read, so reading it once more changes nothing.
            if row and _no_closer(row, rows, way):
                continue
            if row and _left_open(row):
                continue  # A reader couldn't tell, and the same question helps nobody.
            if says := _no_reader(desk, name):
                if way != "comes_close":
                    never = never or Step(f"{says} So this stays open. {why}", never=True)
            elif not desk.readable(name):
                later = later or Step(f"{_closed(desk, name)} {why}")
            elif row:
                again = _again(desk, new, row)
                return again._replace(says=f"{again.says} {why}")
            else:
                says = f"Read it next to {name}. {why}"
                return Step(says, _read(desk, new, name))
    return later or never


def _left_open(row):
    """If somebody read the two openings and couldn't tell. Then it can stay open."""
    return row["opened"] and not (row["kind"] or row["split"] or row["clash"] or row["hides"])


def _again(desk, new, row):
    """How to read a pair again that is still open."""
    says = f"Read the opening next to “{row['title']}” on its own."
    if _left_open(row):
        # No command. Whoever follows each next step would read the same two for ever.
        return Step(
            f"The opening next to “{row['title']}” was read, and it stayed open. That can"
            " stay open. To settle it, make it clearer what people see and get, or let a"
            " fresh reader look at it."
        )
    if row["split"]:
        says = f"Read the openings next to “{row['title']}” again, with and without the"
        says += " sound."
    return Step(says, _read(desk, new, row["ad"], row, opening=True))


def _version(desk, name):
    return desk.versions[name][1] if name in desk.versions else desk.drafts.one(name)


def _no_reader(desk, name):
    """Why nobody can ever read this ad next to another one, or nothing."""
    version = _version(desk, name)
    if version.get("permission") == "restricted":
        return f"You said that nobody may use the picture of {name}, so nobody can read it."
    if mixed := version.get("mixed"):
        return f"Nobody can read {name} next to it. {MIXED[mixed]}"
    return ""


def _never(desk, result, rows, lineup):
    """The closest ads by sight that nobody can read, said once."""
    done = {row["ad"] for row in rows}
    names = leads(desk, result, lineup)["comes_close"] or ()
    said = []
    for name in names:
        if name not in done and _no_reader(desk, name):
            called = _called(desk, name)
            said.append(
                f" “{called}” comes close too, but nobody can read it. "
                + (
                    "You said that nobody may use its picture."
                    if _version(desk, name).get("permission") == "restricted"
                    else MIXED[_version(desk, name)["mixed"]]
                )
            )
    return "".join(said)


def _closed(desk, name):
    """What an ad needs before somebody can read it next to this one."""
    version = _version(desk, name)
    if version.get("permission") != "documented":
        return f"Say if you may use the picture of {name}, so that somebody can read it."
    return f"Add the picture of {name} again, so that somebody can read it."


def _todo(desk, new, result, rows, lineup):
    """The next thing to do, while something closer could still be there.

    Questions about an ad that looks close come first. To change the picture comes after
    them, because reading costs less.
    """
    waits = [row for row in rows if not row["kind"]]
    closest = rows and rows[0]["kind"] == "close_variation"
    sheets = desk.command(f"check-ad {new['id']} --look-at-all")
    if (clash := [row for row in waits if row["clash"]]) and not closest:
        return Step(
            f"Look at both pictures again, next to “{clash[0]['title']}”. If it isn’t the"
            " same photo, look at all your pictures once more and leave it out. If it is,"
            " and it still looks different, let a second reader read the two openings too.",
            _read(desk, new, clash[0]["ad"], clash[0], opening=True),
        )
    # No ad can come closer than a close variation, so nobody has to look for one then.
    ways = [way for way in CLOSE if not (closest and way == "comes_close")]
    never = None
    if lead := _unread(desk, new, result, rows, lineup, ways):
        if not lead.never:
            return lead
        never = lead  # Nothing can be done about it, so the other steps come first.
    if split := [row for row in waits if row["split"]]:
        return _again(desk, new, split[0])
    if waits and waits[0]["hides"]:
        return Step(
            "Show the promise in the picture or the first seconds, because people can’t"
            " notice it there. Then check it again."
        )
    ways = [way for way in POINTS if way not in CLOSE]
    if lead := _unread(desk, new, result, rows, lineup, ways):
        if not lead.never:
            return lead
        never = never or lead
    if not lineup and sheets_.possible(desk, new):
        says = "Look at all your pictures once for the same photo or layout."
        return Step(says, sheets)
    if lineup and lineup["open_sheets"]:
        some = ", ".join(map(str, lineup["open_sheets"]))
        return Step(f"Look at the sheets that nobody opened yet: {some}.", sheets)
    done = {row["ad"] for row in rows if row["kind"]}
    waits = [row for row in waits if not row["clash"] and not row["hides"]]
    if waits := [row for row in waits if not _no_closer(row, rows)]:
        return _again(desk, new, waits[0])
    known = {row["ad"] for row in rows}
    left = [n for n in result["references"] if n not in known and desk.readable(n)]
    if left and not done:
        says = f"Read it next to {left[0]}. Nothing looks close, so it’s only a start."
        if lineup and lineup["comes_close"]:
            says = f"Read it next to {left[0]}, because nobody can read the ads that look close."
        return Step(says, _read(desk, new, left[0]))
    if lineup and lineup["unnamed"] and not closest:
        return Step(NO_CLOSEST, sheets)
    return never or Step()


def leads(desk, result, lineup):
    """Where each candidate comes from, so finding an ad and judging it stay apart.

    An ad that was edited stands here as the version that somebody can read.
    """
    now = lambda names: names and [*dict.fromkeys(map(desk.current, names))]
    return {way: now(names) for way, names in _leads(result, lineup).items()}


def _leads(result, lineup):
    rows = result["closest"]
    seen = lineup or {}
    return dict(
        # Two new ads are often made in one go, so they come first.
        other_drafts=[
            *dict.fromkeys(
                [twin["ad"] for twin in result["twins"]] + result["draft_pictures"]
            )
        ],
        same_file=[r["ad"] for r in rows if r["looks"] == "file"],
        # One of several cards, or the same ones in another order.
        same_card=result["same_card"],
        # None if nobody made stills of this video, which is another answer than no ad.
        same_start=result["same_start"]
        and [row["ad"] for row in result["same_start"]],
        looks_alike=[r["ad"] for r in rows if r["looks"] in ("same", "size", "alike")],
        # What the kit found in the files. What a reader saw on the sheets comes first.
        maybe_photo=result["one_photo"],
        same_photo=[r["ad"] for r in seen.get("same_photo", ())] if lineup else None,
        # What a reader of all the pictures would read first. It's no verdict either.
        comes_close=[r["ad"] for r in seen.get("comes_close", ())] if lineup else None,
        same_layout=sorted(
            {r["ad"] for r in rows if r["template"]}
            | {r["ad"] for r in seen.get("same_layout", ())}
        ),
        same_words=[
            *dict.fromkeys(
                # Exactly the same ones first, also if three other ads look closer.
                [r["ad"] for r in result["every"] if r["words"] and not r["differ"]][:ENOUGH]
                + [r["ad"] for r in rows if r["words"]]
            )
        ],
        same_labels=[r["ad"] for r in rows if r["message"] == "same"],
    )


def together(found):
    """What several new ads are next to each other. Each pair counts once."""
    names = [row["id"] for row in found]
    pairs_, entries, until, close = {}, {}, {}, {name: name for name in names}

    def top(name):
        while close[name] != name:
            name = close[name]
        return name

    for row in found:
        for entry in row.get("opening_comparisons", ()):
            pair = frozenset((entry["left"], entry["right"]))
            if len(pair) == 2 and pair <= {*names}:
                entries.setdefault(pair, []).append(entry)
    photos = {frozenset(two) for row in found for two in row.get("one_photo") or ()}
    for pair, rows in entries.items():
        entry = joined(rows)
        pairs_[pair] = of_reading(entry)[0]
        if clashes(entry, pairs_[pair], pair in photos):
            pairs_[pair] = None  # The card of each of the two says the same.
            continue
        # Each of the two can be the new one. If only one shows its promise at once, its
        # own card says more than the pair does, so the pair says what that depends on.
        seen = {name: of_reading(joined(rows, name), name)[0] for name in pair}
        if hides := [n for n in pair if seen[n] == pairs_[pair] and len({*seen.values()}) > 1]:
            until[pair] = f"until {hides[0]} shows its promise at once"
    for row in found:
        for twin in row.get("same_as") or ():
            pair = frozenset((row["id"], twin))
            pairs_[pair] = pairs_.get(pair) or "close_variation"
    for pair, kind in pairs_.items():
        if kind == "close_variation":
            one, other = sorted(pair)
            close[top(other)] = top(one)
    every = len(names) * (len(names) - 1) // 2
    settled = sum(bool(kind) for kind in pairs_.values())
    return dict(
        ads=len(names),
        pairs=every,
        read=settled,
        groups=len({top(name) for name in names}),
        rows=[
            dict(
                ads=sorted(pair),
                says=f"{CLASSES[kind][0] if kind else 'Open'} {until[pair]}"
                if pair in until
                else CLASSES[kind][0],
            )
            for pair, kind in sorted(pairs_.items(), key=lambda row: sorted(row[0]))
        ],
    )
