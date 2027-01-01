"""Briefs for new ads: suggested from the groups, then chosen by a person. Offline.

An assistant reads what ran and what has no ad yet, and writes a few briefs. Labels help
to find and explain an idea. They never decide if it's new: two different promises can
have the same labels. The kit only refuses the same words a second time. Nothing here
makes a picture.
"""

import re
from datetime import datetime, timezone
from pathlib import Path

from .ad_days import holes, loaded, over_time, periods
from .ad_ideas import by_look
from .ad_groups import FORMATS, axes, choices, coverage, known, naming, share_said
from .ad_groups import CLICK_GAPS, click_numbers, variety
from .ad_status import cents, explain, moved, quick_look, rule
from .ad_store import _dump
from .ad_patterns import judge
from .ad_steps import STEPS, advice
from .ads_data import campaigns, many, titles
from . import brief_results, brief_sheet as sheets, lessons
from .brief_finish import EVIDENCE, faults, line, now_counts, order, rests_on
from .brief_finish import since, support
from .contracts import NOT_SORTED, read, vocab
from .quotes import MONEY, spelled
from .review import check, says

STATUS = ("suggested", "chosen", "dropped")
MOST = 10  # In one go. More than a person can choose from isn't a help.
# A field of a brief and the label it is chosen from.
CHOSEN = {
    "question": "need",
    "audience": "intended_audience",
    "theme": "messaging_theme",
    "angle": "angle",
    "hook": "hook_tactic",
    "picture_type": "asset_type",
    "visual_format": "visual_format",
    "format": "format",
}
# Only in a workspace whose tag list has it.
KNOWS = {"knows": "awareness_cue"}
REASON = ("question", "audience", "angle")
LOOK = ("picture_type", "visual_format", "format")
# What the next request says about a brief, so an idea isn't told by its labels alone.
REMEMBERED = (
    *("id", "status", "title", "message", "show", "hook", "changes", "keeps"),
    *("kind", "beside", "learned_from", *REASON, *LOOK),
)
WORDS = {"title": 80, "message": 300, "show": 600, "why": 600, "if_it_fails": 300}
LISTS = {"based_on": 20, "check": 10}
# A brief can say these too. Without them, nobody said it.
MORE = {"changes": 300, "keeps": 300}
SAID = ("message", "show", "format")  # Two briefs with these the same are one idea.
SHAPE = dict(
    briefs=[
        dict(
            title="A short name for the idea",
            question="an id from choices",
            audience="an id from choices",
            theme="an id from choices",
            angle="an id from choices",
            hook="an id from choices",
            picture_type="an id from choices",
            visual_format="an id from choices",
            format="static, carousel or video",
            message="The one thing this ad says",
            show="What a person sees, from the first moment to the last",
            why="What in the ads that ran led to this",
            based_on=["ad-001"],
            check=["A fact somebody has to confirm before the ad is made"],
            evidence="an id from choices",
            judge_by="an id from choices",
            if_it_fails="The one thing to change first, and what stays",
            changes="What is different from the ad it’s based on: the promise, the"
            " opening or something else. You can leave this out",
            keeps="What stays the same on purpose. You can leave this out",
            learned_from=[
                dict(
                    brief="brief-001",
                    why="What its result says about this idea. Leave the whole list out"
                    " if no earlier test has can_use",
                )
            ],
        )
    ]
)
RULES = (
    "Read the ads first, the words and the pictures, and note what each one promises."
    " Only then look at their labels and results below.",
    "Suggest 3 to 5 briefs. Give people another reason to care, or show a reason that"
    " already works for them in another way, such as with another opening.",
    "Decide by what people read and see if an idea is new, not by its labels. Two"
    " promises can have the same labels, and a label alone can’t prove a new idea."
    " Say in changes what is different and in keeps what stays the same on purpose.",
    "Use groups, moved, who_and_what and no_ad_yet to find ideas and to explain them."
    " Say in why what you saw there, with the numbers.",
    "Go by what speaks for an idea, the best reason first, and say which it is in"
    " evidence. own_result: an ad they have works well by itself, or a label of it is"
    " worth a test, and this shows it in another way, as under ideas. own_gap: none of the ads with clear labels does"
    " this. research: their"
    " customers say so, in reviews, calls or a survey. competitor: another brand does"
    " it, which says little about what works. For the last two, say in why where it"
    " comes from. The kit refuses own_result if the numbers don’t show it.",
    "Choose in judge_by the one number the idea should move: result, click, or for a"
    " video also stop. If weak_steps names a step of an ad it’s based on, take"
    " that one. The kit adds when to judge and what is good. Don’t write numbers for"
    " that yourself.",
    "Take something from no_ad_yet only if it fits a customer question. Nobody has to"
    " try every hook or format.",
    "looked_at says how many ads have clear labels. Say “none of the 10 ads with clear"
    " labels”, with that number. Never say that no ad does something if some ads have no"
    " clear labels.",
    "Name in based_on the version that the numbers come from, if an ad changed while it"
    " ran: ad-001-v1 or ad-001-v2. ad-001 alone means the newest version.",
    "A group never works well or badly. “Worth a test” is an idea and no lesson. each_ad"
    " says how each of its ads does, and “not clear yet” is an answer.",
    "Don’t call an ad or a group a winner. These numbers come from ads that ran in"
    " different places and at different times.",
    "Don’t make up facts, prices, dates, reviews or results. What has to be true goes"
    " in check.",
    "Don’t make a picture. The person chooses first.",
    "This isn’t a score from Meta, and nobody can promise how Meta will show an ad.",
)


def _path(workspace):
    return Path(workspace) / "ads/briefs.json"


def saved(workspace):
    path = _path(workspace)
    return read(path)["briefs"] if path.exists() else []


def _choices(brand, tax):
    lists = vocab(brand, tax)["axes"]
    leave = {"unclear", "inapplicable", NOT_SORTED}
    found = {
        field: [v for v in lists[axis] if v not in leave]
        for field, axis in (CHOSEN | KNOWS).items()
        if axis in lists
    }
    return dict(
        found, format=list(FORMATS), evidence=list(EVIDENCE), judge_by=list(STEPS)
    )


def _loaded(workspace):
    from .ad_import import load

    brand, tax, ads, guide, settings = load(workspace)
    check(
        any(version["labels"] for ad in ads for version in ad["versions"]),
        "Label your ads first. The briefs come from the groups those labels make.",
    )
    return brand, tax, ads, guide, settings


def listed(workspace, *, assignment=None):
    """What an assistant needs to suggest briefs. No Meta IDs and no pictures."""
    brand, tax, ads, guide, settings = _loaded(workspace)
    # The first version of an edited ad has the name of the ad. Here they’re apart.
    first = {ad["ad"]: ad["ad"] + "-v1" for ad in ads if len(ad["versions"]) > 1}
    rows = over_time(ads)["rows"]
    groups, now = {}, rule(ads, settings, quick_look(ads))
    pages = axes(ads, brand, guide, choices(brand, tax), judge=judge(ads, now))
    blank = sum(day["spend"] is None for ad in ads for day in ad["daily"].values())
    for page in pages:
        groups[page["title"]] = [
            dict(
                # Ads without a clear label have no id that a brief could use.
                id=None if group["value"].startswith("@") else group["value"],
                name=group["name"],
                ads=group["count"],
                **known(group),
                **share_said(group["share"], blank),
                cost_per_result=cents(group["each"]),
                **click_numbers(group, group["ctr"] and round(group["ctr"], 5)),
                which=[first.get(name, name) for name in group["ads"][:10]],
                **_pattern(group["status"]),
            )
            for group in page["groups"]
        ]
    found, allowed = variety(ads, brand, guide), _choices(brand, tax)
    shape = SHAPE
    if "knows" in allowed:
        shape = dict(briefs=[SHAPE["briefs"][0] | {"knows": "an id from choices"}])
    period = [rows[0]["first"], rows[-1]["last"]] if rows else None
    from .learning import write_current
    from .load_ads import _kit
    from .pages import shown as where

    path = Path(workspace) / "ads/to-brief.json"
    notes = [_unlabelled(ads)]
    if any(
        "click_rate_on_paired_days" in group
        for page in groups.values()
        for group in page
    ):
        notes.append(CLICK_GAPS)
    if blank:
        notes.append(
            f"{many(blank, 'ad day has', 'ad days have')} no number for spend. So the"
            " spend is at least what it says, and each share here is one of the known"
            " spend. A share of null means that nobody knows it."
        )
    earlier = {b["id"]: b for b in saved(workspace)}
    learned = brief_results.learned(workspace, brand, ads, settings, earlier)
    tests = lessons.cards(learned, earlier)
    for row, card in zip(learned, tests):
        row.update(
            can_use=card["state"] in ("worked", "missed"), against=card["against"]
        )
    # What to do comes first. A long reply can get cut off at the end.
    job = dict(
        whole_list=f"If this reply is cut off, all of it is in {where(path)}.",
        next="Write the briefs to a JSON file in the shape under write. Then run "
        + _kit(workspace, "next-briefs --briefs FILE --assistant NAME")
        + ".",
        write=shape,
        rules=list(RULES),
        what_we_learned=learned,
        choices=allowed,
        **(dict(notes=[*filter(None, notes)]) if any(notes) else {}),
        network=False,
        saved=False,
        period=period,
        currency=settings.get("currency"),
        counted=(settings.get("result") or {}).get("name"),
        looked_at=_looked_at(ads),
        status_rule=explain(now),
        ideas=_from_exact(by_look(ads, now, brand, guide)["ideas"], first),
        weak_steps=_weak(ads),
        questions={k: v for k, v in brand["needs"].items() if k != NOT_SORTED},
        briefs=[
            {k: b[k] for k in REMEMBERED if k in b}
            # What became of the tests it used. The saved words can be out of date.
            | ({"learned_from": lessons.uses(b, tests)} if "learned_from" in b else {})
            for b in earlier.values()
        ],
        almost_the_same=dict(
            ads=found["ads"],
            different_pictures=found["pictures"],
            different_messages=found["messages"],
            pictures=[
                dict(ads=f["ads"], **share_said(f["share"], blank))
                for f in found["alike"]
            ],
            messages=[
                dict(ads=f["ads"], says=f["says"]) for f in found["same_message"]
            ],
        ),
        no_ad_yet={
            page["title"]: [row["name"] for row in page["left"]]
            for page in pages
            if page["left"]
        },
        who_and_what=found["grid"],
        moved=moved(ads, now, periods(loaded(ads), missing=holes(ads)))["lists"],
        groups=groups,
    )
    if learned:
        job["rules"].append(
            "Read what_we_learned before suggesting another test. Compare the actual"
            " promise, goal and market. Name the relevant brief and version. Treat a"
            " proposed change as a suggestion and any explanation as a guess. If clear is"
            " false, luck can explain the outcome, so don’t repeat or avoid an idea"
            " because of it. Name the tests you use in learned_from and say why. The kit"
            " takes only those with can_use. If against names a test, it ended the other"
            " way for the same reason, so name both. Don’t copy a result into your own"
            " memory, because it can change or be withdrawn."
        )
    from .evidence_context import resolve_context

    if (
        learned
        or assignment is not None
        or (Path(workspace) / "learning/history.sqlite").exists()
    ):
        view = resolve_context(workspace, assignment=assignment)
        job["evidence_context"] = view
        if (
            assignment is not None
            or view["status"] == "review"
            or "choose_an_assignment" in view["excluded"]
        ):
            current = {x["source_revision"] for x in view["observations"]}
            job["what_we_learned"] = [v for v in learned if v.get("receipt") in current]
        job["rules"].append(
            "Use the current evidence_context for this assignment. A withheld or"
            " unlinked result is not verified guidance. Keep observations separate"
            " from explanations. No current observation proves a cause."
        )
    from .pair_review import opening_history
    from .workspace import load_workspace

    # Each pair's own market must also match the assignment being drafted.
    # A new workspace can have saved openings before it has a learning DB.
    _, _, _, working_brief, _ = load_workspace(Path(workspace))
    opening = opening_history(workspace, market=working_brief["location_id"])
    if opening:
        job["opening_comparisons"] = opening
    write_current(path, _dump(job))
    return job


def _from_exact(ideas, first):
    """Each idea with the exact version that it starts from."""
    for idea in ideas:
        for key in ("message", "seen", "against"):
            if idea[key]:
                name = idea[key]["ad"]
                idea[key] = dict(idea[key], ad=first.get(name, name))
    return ideas


def _pattern(status):
    """What the ads of a group show together, and how each of them does."""
    if not status:
        return dict(status=None)
    return dict(status=status["name"], why=status["why"], each_ad=status["says"])


def _unlabelled(ads):
    """The ads that the kit can't put next to a brief."""
    names = [ad["ad"] for ad in ads if not ad["versions"][-1]["labels"]]
    if not names:
        return ""
    some = ", ".join(names[:5]) + (f" and {len(names) - 5} more" if names[5:] else "")
    have = "has" if len(names) == 1 else "have"
    return (
        f"{many(len(names), 'ad')} {have} no labels: {some}. So the kit can’t name them"
        " next to a brief that is like one of them. Look yourself."
    )


def _weak(ads):
    """Ads with a step that is clearly weaker than usual, so a brief can mend it.

    For an ad that changed, it's the step of its newest version, under that name.
    """
    found = []
    for ad in ads:
        now = advice(ads, ad["ad"])
        name = ad["ad"] + (f"-v{now['version']}" if now["version"] else "")
        found.append(dict(ad=name, step=now["first"]))
    return [row for row in found if row["step"]]


def _faults(brief, choices, names, forbidden):
    """What is wrong with one brief, each in a sentence."""
    if not isinstance(brief, dict):
        return ["Give it as a group of named answers."]
    every = [*choices, *WORDS, *LISTS]
    said = [
        f"Leave out {key}. The kit doesn’t know it."
        for key in sorted(brief.keys() - {*every, *MORE, "learned_from"}, key=str)
    ]
    said += [f"Add {key}." for key in every if key not in brief]
    for key in choices:
        if key in brief and brief[key] not in choices[key]:
            said.append(f"Choose {key} from: {', '.join(choices[key])}.")
    for key, most in (WORDS | MORE).items():
        text = brief.get(key, "x")
        if not isinstance(text, str) or not text.strip():
            said.append(f"Write a sentence for {key}.")
        elif len(text) > most or re.search(r"[\x00-\x1f\x7f]", text):
            said.append(f"Keep {key} on one line of up to {most} characters.")
    for key, most in LISTS.items():
        rows = brief.get(key, [])
        good = isinstance(rows, list) and len(rows) <= most
        if not good or not all(
            isinstance(r, str) and 0 < len(r.strip()) <= 300 for r in rows
        ):
            said.append(f"Give {key} as a list of up to {most} short lines.")
        elif key == "based_on":
            unknown = [r for r in rows if r not in names]
            if not rows or unknown:
                said.append(
                    f"Name the ads it’s based on. There is no {', '.join(unknown)}."
                    f" Use names such as {min(names)}."
                    if unknown
                    else "Name at least one ad it’s based on."
                )
    text = " ".join(str(brief.get(key, "")) for key in WORDS | MORE).casefold()
    said += [f"The brand doesn’t use “{t}”." for t in forbidden if says(t, text)]
    return said


def _ideas(ads):
    """The reason and the look of each ad, as far as its labels say."""
    found = []
    for ad in ads:
        version = ad["versions"][-1]
        values = {
            axis: label["value"]
            for axis, label in (version["labels"] or {}).items()
            if label["state"] == "sure"
        } | {"format": version["format"]}
        reason, look = (
            tuple(values.get(CHOSEN[field]) for field in fields)
            for fields in (REASON, LOOK)
        )
        if (
            None not in reason[:2]
        ):  # Without a question and an audience, it says little.
            found.append((reason, look, version["name"]))
    return found


def _kind(brief, ran):
    """What the labels of a brief say next to the ads, and the ads with the same ones.

    It only finds and explains. Labels can't say if two promises are the same.
    """
    reason, look = (
        tuple(brief[field] for field in fields) for fields in (REASON, LOOK)
    )
    # A label nobody is sure of can't make an idea new.
    same = lambda theirs, mine: all(t in (None, m) for t, m in zip(theirs, mine))
    before = [(other, name) for why, other, name in ran if same(why, reason)]
    if beside := [name for other, name in before if same(other, look)]:
        return "variation", beside
    if before:
        return "new_look", []
    if any(why[:2] == reason[:2] for why, *_ in ran):
        return "angle_variation", []
    return "new_reason", []


def _words(brief):
    """Compare the copy itself. Matching tags or tokens can't settle its meaning."""
    from .new_ads import _visible_copy

    def display(text):
        # Keep internal punctuation, questions and ellipses. A final period is optional.
        text = _visible_copy(text).replace("％", "%")
        if text.endswith(".") and not text.endswith(".."):
            text = text[:-1].rstrip()
        # Ignore spacing between a quantity and its sign, never inside the number.
        text = re.sub(rf"(?<=[{MONEY}]) (?=\d)", "", text)
        text = re.sub(rf"(?<=\d) (?=[%‰٪{MONEY}])|(?<=\d\+) (?=[%‰٪])", "", text)
        # Preserve case in short units following a quantity (MB and Mb differ).
        units = tuple(re.findall(r"(?<=\d) ?([a-zA-Z]{1,3})\b", text))
        return text.lower(), units

    return tuple(display(brief[key]) for key in SAID)


def _today():
    return datetime.now(timezone.utc).date().isoformat()


def _finish(brief, ads, now, settings, brand, guide):
    """The line for a new ad, with what it rests on. It stays with the brief."""
    found = line(brief, ads, now, settings.get("result"))
    if proof := support(brief, ads, now, brand, guide):
        found.update(proof)
    return dict(found, written=_today(), rests_on=rests_on(brief, ads))


def _looked_at(ads):
    """The ads that an idea was held against, and all of them."""
    found = coverage(ads)
    return dict(ads=found["ads"], clear=found["clear"])


def save_briefs(workspace, files, assistant):
    """Check every brief first. Save all of them or none."""
    from .ad_import import refresh

    who = re.sub(r"[^a-z0-9]+", "-", assistant.lower()).strip("-")[:40]
    check(who, "Give the assistant’s name in plain letters, such as claude.")
    brand, tax, ads, guide, settings = _loaded(workspace)
    now = rule(ads, settings, quick_look(ads))
    taken = {spelled(name).casefold() for name in _account(workspace, ads)["names"]}
    new = []
    for file in files:
        check(
            isinstance(file, dict)
            and file.keys() == {"briefs"}
            and isinstance(file["briefs"], list),
            'Give the briefs as {"briefs": [...]}. Run next-briefs to see the shape.',
        )
        new += file["briefs"]
    check(0 < len(new) <= MOST, f"Give 1 to {MOST} briefs at a time.")
    choices, before = _choices(brand, tax), saved(workspace)
    past = {brief["id"]: brief for brief in before}
    tests = lessons.cards(
        brief_results.learned(workspace, brand, ads, settings, past), past
    )
    names = {ad["ad"] for ad in ads}
    names |= {f"{ad['ad']}-v{v['n']}" for ad in ads for v in ad["versions"]}
    ran, wrong, ideas, alike = _ideas(ads), [], {}, {}
    tags = lambda brief: tuple(brief[field] for field in (*REASON, *LOOK))
    for brief in before:
        if brief["status"] != "dropped":
            ideas[_words(brief)] = brief["id"]
            alike.setdefault(tags(brief), []).append(brief["id"])
    # Two in this file can have the same labels too. Each one names the other.
    first = max((int(b["id"].split("-")[1]) for b in before), default=0) + 1
    ids = [f"brief-{n:03d}" for n, _ in enumerate(new, first)]
    for place, brief in enumerate(new, 1):
        said = _faults(brief, choices, names, brand["forbidden_terms"])
        if said and isinstance(brief, dict):  # Say all that's wrong at once.
            said += faults(brief, ads, now, brand, guide)
            said += lessons.faults(brief, tests, ads)
        elif not said:
            brief["kind"], brief["beside"] = _kind(brief, ran)
            alike.setdefault(tags(brief), []).append(ids[place - 1])
            twin = ideas.setdefault(_words(brief), f"Brief {place}")
            if spelled(brief["title"]).casefold() in taken:
                said = [
                    "The title is the name of an ad or a campaign you have. Give the"
                    " idea a title of its own."
                ]
            elif twin != f"Brief {place}":
                said = [
                    f"{twin} has the same message and shows the same. Another title or"
                    " label doesn’t change the idea. Keep one of them."
                ]
            said += faults(brief, ads, now, brand, guide)
            said += lessons.faults(brief, tests, ads)
            if not said:
                lessons.keep(brief, tests)
                brief["finish"] = _finish(brief, ads, now, settings, brand, guide)
        wrong += [f"Brief {place}: {text}" for text in said]
    if wrong:
        raise ValueError(
            "\n- ".join(["Nothing was saved. Fix this and run it again:", *wrong])
        )
    for name, brief in zip(ids, new):
        if others := [other for other in alike[tags(brief)] if other != name]:
            brief.update(kind="variation", beside=[*brief["beside"], *others])
    added = [
        dict(
            dict(id=name, status="suggested", by=who, on=_today()),
            looked_at=_looked_at(ads),
            **brief,
        )
        for name, brief in zip(ids, new)
    ]
    _write(workspace, before + added)
    refresh(workspace)
    from .load_ads import _kit

    return dict(
        network=False,
        saved=True,
        added=[brief["id"] for brief in added],
        page=str(Path(workspace) / "ads/index.html"),
        **(dict(notes=[unlabelled]) if (unlabelled := _unlabelled(ads)) else {}),
        then="Open the page and go to Briefs. Tell the person each idea in one"
        " sentence, and ask which ones they want. Then run "
        + _kit(workspace, f"next-briefs --choose {added[0]['id']}")
        + " with the ones they said, and --drop for the ones they don’t want.",
    )


def _write(workspace, briefs):
    from .learning import write_current

    write_current(_path(workspace), _dump(dict(briefs=briefs)))


def _picked(briefs, name):
    """A brief that the person chose. Only that one goes any further."""
    brief = next((row for row in briefs if row["id"] == name), None)
    check(brief, f"There is no {name}. Run next-briefs to see them.")
    check(brief["status"] == "chosen", f"Choose {name} first.")
    return brief


def _film(name, ads):
    """If this ad shows a video now."""
    version = next(ad["versions"][-1] for ad in ads if ad["ad"] == name)
    return any(part and part["media"] == "video" for part in version["parts"])


def approve(workspace, file):
    """Keep the words and pictures a person approved, next to a brief. Private."""
    from .ad_import import load, refresh

    check(
        isinstance(file, dict) and file,
        'Give what was approved for each brief: {"brief-001": {"headline": "..."}}.',
    )
    brand, _, ads, *_ = load(workspace)
    briefs, there = saved(workspace), {ad["ad"] for ad in ads}
    for name, given in file.items():
        brief, said = _picked(briefs, name), sheets.faults(given)
        if not said:
            names = [*dict.fromkeys(given.get("pictures") or ())]
            found = [name in there and sheets.bound(name, ads) for name in names]
            for picture, one in zip(names, found):
                if picture not in there:
                    said.append(f"There is no {picture} to take a picture from.")
                elif not one:
                    film = _film(picture, ads)
                    said.append(
                        f"{picture} is a video, and a brief only takes pictures. Name an ad"
                        " with a picture, or leave pictures out."
                        if film
                        else f"{picture} has no picture."
                    )
            text = " ".join(str(value) for value in given.values()).casefold()
            said += [
                f"The brand doesn’t use “{term}”."
                for term in brand["forbidden_terms"]
                if says(term, text)
            ]
        check(not said, "\n- ".join([f"Nothing was saved. {name}:", *said]))
        kept = given | (dict(pictures=found) if found else {})
        brief.setdefault("approved", []).append(dict(on=_today(), **kept))
    _write(workspace, briefs)
    refresh(workspace)
    first = next(iter(file))
    return dict(
        network=False,
        saved=True,
        approved={
            name: sorted(sheets.approved(_picked(briefs, name))) for name in file
        },
        then=f"Open My ads. Under Briefs, {first} shows these words to the person."
        " Sharing a brief with a designer is on hold, so don’t copy it into a file or a"
        " message for somebody else.",
    )


def save_sheet(workspace, name, output):
    """On hold. It reads nothing and writes nothing, whatever is asked."""
    raise ValueError(sheets.ON_HOLD)


def _renewed(brief, ads, settings, brand, guide):
    """The line with today's numbers, if it says something else, and what is wrong."""
    if brief["judge_by"] == "watch":
        return None, [now_counts(brief, settings)["good"]]
    now, was = rule(ads, settings, quick_look(ads)), brief["finish"]
    if said := faults(brief, ads, now, brand, guide):
        return None, said
    new = _finish(brief, ads, now, settings, brand, guide)
    own = {"written", "rests_on", "from", "works", "clear", "behind"}
    fixed = lambda row: {key: row[key] for key in row if key not in own}
    late = since(brief, ads, now, settings, brand, guide)
    return (new if fixed(new) != fixed(was) or late else None), []


def renew(workspace, name):
    """Take today's numbers for a chosen brief. The line from before stays on record."""
    from .ad_import import refresh

    brand, tax, ads, guide, settings = _loaded(workspace)
    briefs = saved(workspace)
    brief = _picked(briefs, name)
    check(
        "finish" in brief,
        f"{name} has no line to renew, because an older version of the kit wrote it."
        " Save the idea as a new brief.",
    )
    was = brief["finish"]
    new, said = _renewed(brief, ads, settings, brand, guide)
    check(not said, "\n- ".join([f"The line of {name} stays as it is:", *said]))
    check(new, f"The line of {name} still says the same with today’s numbers.")
    brief["earlier"] = [*brief.get("earlier", ()), was | dict(until=_today())]
    brief["finish"] = new
    _write(workspace, briefs)
    refresh(workspace)
    return dict(
        network=False,
        saved=True,
        brief=name,
        was={key: was[key] for key in ("after", "good", "weak") if key in was},
        now={key: new[key] for key in ("after", "good", "weak") if key in new},
        then="The first line stays on the page, under the new one. If the ad already"
        " ran, judge it by the line it started with.",
    )


def mark(workspace, chosen=(), dropped=()):
    """What the person said about the briefs. Only they choose."""
    from .ad_import import refresh

    briefs = saved(workspace)
    known = {brief["id"]: brief for brief in briefs}
    unknown = [name for name in [*chosen, *dropped] if name not in known]
    check(
        not unknown, f"There is no {', '.join(unknown)}. Run next-briefs to see them."
    )
    both = set(chosen) & set(dropped)
    check(not both, f"Choose or drop {', '.join(sorted(both))}, not both.")
    if chosen:
        from .ad_import import load

        brand, _, ads, _, settings = load(workspace)
    for name in [*chosen, *dropped]:
        status = "chosen" if name in chosen else "dropped"
        if known[name]["status"] != status:
            known[name].update(status=status, decided=_today())
            if status == "chosen":
                brief_results.pin(known[name], brand, ads, settings)
    _write(workspace, briefs)
    refresh(workspace)
    of = lambda status: [b["id"] for b in briefs if b["status"] == status]
    based = [name for name in chosen if known[name].get("learned_from")]
    changed = {}
    if based:  # A lesson can change between the suggestion and the yes.
        tests = tested(workspace, brand, settings, ads, briefs)
        for name in based:
            uses = lessons.uses(known[name], tests)
            if gone := [use for use in uses if not use["still"]]:
                changed[name] = gone
    return dict(
        network=False,
        saved=True,
        chosen=of("chosen"),
        **(
            dict(
                lessons_changed=changed,
                say_first="Tell the person now which earlier test under lessons_changed no"
                " longer says what the brief was built on, and why. Ask if they still want"
                " the brief. If not, run next-briefs --drop with its name.",
            )
            if changed
            else {}
        ),
        result_targets={
            name: known[name]["result_plan"]["target"]
            for name in chosen
            if "result_plan" in known[name]
        },
        dropped=of("dropped"),
        waiting=of("suggested"),
        then="The chosen briefs are on the page under Briefs. Each one says when to"
        " judge the ad and what is good then. If the person asks, write the headline"
        " and post text from a chosen brief. Save the words they say yes to with next-briefs --approve FILE, in this"
        ' shape: {"' + chosen[0] + '": {"headline": "...", "text": "...", "offer":'
        ' "...", "proof": "...", "pictures": ["ad-001"]}}. They stay private. Sharing a'
        " brief with a designer is on hold."
        " Making the picture with AI is in development. docs/create-ad.md says"
        " what can be tried."
        if chosen
        else "Saved.",
    )


def _account(workspace, ads):
    """The names of this account, for a title, and the files somebody said no to."""
    from .ad_store import Store
    from .new_ads import Drafts

    state = Store(workspace).load()
    sources = [v["source"] for r in state.records.values() for v in r["versions"]]
    named = [
        *titles(ads).values(),
        *(record["name"] for record in state.records.values()),
        *campaigns(ads).values(),
        *state.ids["campaigns"],
        *(key.partition("|")[2] for key in state.ids["adsets"]),
        *(name for source in sources for name in source.get("names", ())),
        Path(workspace).resolve().name,
    ]
    # A no for a new ad is about the same file too.
    refused = Drafts(workspace).refused()
    return dict(
        names=[*filter(None, dict.fromkeys(named))],
        refused=refused,
    )


def _shown(brief, brand, guide, settings, ads, small, account, tests=()):
    """One brief with names in place of ids, for the person alone.

    A chosen one also has the words and pictures they approved so far.
    """
    names = {
        field: naming(axis, brief[field], brand, guide)[0]
        for field, axis in (CHOSEN | KNOWS).items()
        if field in brief
    }
    more = dict(names=names)
    if beside := brief.get("beside"):
        named = titles(ads)
        more["beside"] = [
            named.get(re.sub(r"-v\d+$", "", name), name) for name in beside
        ]
    if "evidence" in brief:  # A brief from before version 1.6.0 has none.
        names["evidence"] = EVIDENCE[brief["evidence"]]
    if "finish" in brief:
        more["finish"] = now_counts(brief, settings)
        if brief["status"] != "dropped" and "other" not in more["finish"]:
            now = rule(ads, settings, quick_look(ads))
            said = since(brief, ads, now, settings, brand, guide)
            if twin := made(brief, ads):
                said.append(twin)
            if said:
                more["finish"] = more["finish"] | dict(since=said)
            if said and brief["status"] == "chosen":
                new, wrong = _renewed(brief, ads, settings, brand, guide)
                if new and not wrong:
                    more["finish"]["renew"] = True
    if "learned_from" in brief:
        more["uses"] = lessons.uses(brief, tests)
    if "result_plan" in brief:
        card = next((card for card in tests or () if card["id"] == brief["id"]), None)
        if brief["status"] == "chosen":
            more["tested"] = card or dict(
                state="waiting" if tests is not None else "unreadable"
            )
    if brief["status"] == "chosen":
        more["private"] = _approved(brief, ads, small, account)
    # An earlier kit could keep a finished file for a designer here. It stays closed.
    kept = {
        k: row
        for k, row in brief.items()
        if k not in ("approved", "sheet", "result_plan", "learned_from")
    }
    return kept | more


def _approved(brief, ads, small, account):
    """What counts as approved now, for the page of the person."""
    given = sheets.approved(brief)
    rows = given.pop("pictures", ())
    found, left = sheets.references(rows, ads, small, account.get("refused") or {})
    return dict(
        given=given,
        pictures=[dict(ad=one["ad"], pic=one["data"]) for one in found],
        left=left,
    )


def made(brief, ads):
    """If an ad got the same labels since this brief was written, a sentence."""
    _, names = _kind(brief, _ideas(ads))
    names = [name for name in names if name not in brief.get("beside", ())]
    if not names:
        return None
    title = titles(ads)[re.sub(r"-v\d+$", "", names[0])]
    return (
        f"“{title}” has the same labels as this brief. That alone doesn’t say that the"
        " brief was made. Read the ad next to it."
    )


def shown(workspace, brand, guide, settings, ads, small):
    """The briefs for the page. `small` gives the copy of a picture for that page."""
    briefs = saved(workspace)
    about = (brand, guide, settings, ads, small, briefs and _account(workspace, ads))
    tests = tested(workspace, brand, settings, ads, briefs)
    return sorted((_shown(brief, *about, tests) for brief in briefs), key=order)


def tested(workspace, brand, settings, ads, briefs):
    """The cards of the tests so far, or none if their saved history can't be read."""
    past = {brief["id"]: brief for brief in briefs}
    try:
        rows = brief_results.learned(workspace, brand, ads, settings, past)
    except ValueError:
        return None  # The command for results says what is wrong with it.
    return lessons.cards(rows, past)
