"""Briefs for new ads: suggested from the groups, then chosen by a person. Offline.

An assistant reads what ran and what has no ad yet, and writes a few briefs. The kit
refuses one that gives the same reason in the same look as an ad that already ran.
Nothing here makes a picture.
"""

import re
from datetime import datetime, timezone
from pathlib import Path

from .ad_days import holes, loaded, over_time, periods
from .ad_ideas import by_look
from .ad_groups import FORMATS, axes, choices, coverage, known, naming, share_said
from .ad_groups import variety
from .ad_status import cents, explain, moved, quick_look, rule
from .ad_store import _dump
from .ad_status import of as status
from .ad_steps import STEPS, advice
from .ads_data import campaigns, many, titles
from . import brief_sheet as sheets
from .brief_finish import EVIDENCE, faults, line, now_counts, order, rests_on
from .brief_finish import since, works
from .contracts import NOT_SORTED, read, vocab
from .quotes import spelled
from .review import check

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
WORDS = {"title": 80, "message": 300, "show": 600, "why": 600, "if_it_fails": 300}
LISTS = {"based_on": 20, "check": 10}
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
        )
    ]
)
RULES = (
    "Suggest 3 to 5 briefs. Give each one another reason to care: another question,"
    " audience or angle. If a reason already works for them, show it in another way.",
    "Start from groups, moved, who_and_what and no_ad_yet. Say in why what you saw"
    " there, with the numbers.",
    "Go by what speaks for an idea, the best reason first, and say which it is in"
    " evidence. own_result: an ad or a group they have works well, and this shows it in"
    " another way, as under ideas. own_gap: none of the ads with clear labels does"
    " this. research: their"
    " customers say so, in reviews, calls or a survey. competitor: another brand does"
    " it, which says little about what works. For the last two, say in why where it"
    " comes from. The kit refuses own_result if the numbers don’t show it.",
    "Choose in judge_by the one number the idea should move: result, click, or for a"
    " video also stop or watch. If weak_steps names a step of an ad it’s based on, take"
    " that one. The kit adds when to judge and what is good. Don’t write numbers for"
    " that yourself.",
    "Take something from no_ad_yet only if it fits a customer question. Nobody has to"
    " try every hook or format.",
    "looked_at says how many ads have clear labels. Say “none of the 10 ads with clear"
    " labels”, with that number. Never say that no ad does something if some ads have no"
    " clear labels.",
    "Name in based_on the version that the numbers come from, if an ad changed while it"
    " ran: ad-001-v1 or ad-001-v2. ad-001 alone means the newest version.",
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


def listed(workspace):
    """What an assistant needs to suggest briefs. No Meta IDs and no pictures."""
    brand, tax, ads, guide, settings = _loaded(workspace)
    # The first version of an edited ad has the name of the ad. Here they’re apart.
    first = {ad["ad"]: ad["ad"] + "-v1" for ad in ads if len(ad["versions"]) > 1}
    rows = over_time(ads)["rows"]
    groups, now = {}, rule(ads, settings, quick_look(ads))
    pages = axes(ads, brand, guide, choices(brand, tax))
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
                click_rate=group["ctr"] and round(group["ctr"], 5),
                which=[first.get(name, name) for name in group["ads"][:10]],
                status=(status(group, now) or {}).get("name"),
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
    if blank:
        notes.append(
            f"{many(blank, 'ad day has', 'ad days have')} no number for spend. So the"
            " spend is at least what it says, and each share here is one of the known"
            " spend. A share of null means that nobody knows it."
        )
    # What to do comes first. A long reply can get cut off at the end.
    job = dict(
        whole_list=f"If this reply is cut off, all of it is in {where(path)}.",
        next="Write the briefs to a JSON file in the shape under write. Then run "
        + _kit(workspace, "next-briefs --briefs FILE --assistant NAME")
        + ".",
        write=shape,
        rules=list(RULES),
        choices=allowed,
        **(dict(notes=[*filter(None, notes)]) if any(notes) else {}),
        network=False,
        saved=False,
        period=period,
        currency=settings.get("currency"),
        counted=(settings.get("result") or {}).get("name"),
        looked_at=_looked_at(ads),
        status_rule=explain(now),
        ideas=by_look(ads, now, brand, guide)["ideas"],
        weak_steps=_weak(ads),
        questions={k: v for k, v in brand["needs"].items() if k != NOT_SORTED},
        briefs=[
            {k: b[k] for k in ("id", "status", "title", *REASON, *LOOK)}
            for b in saved(workspace)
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
    write_current(path, _dump(job))
    return job


def _unlabelled(ads):
    """Which ads a brief could copy without anybody noticing."""
    names = [ad["ad"] for ad in ads if not ad["versions"][-1]["labels"]]
    if not names:
        return ""
    some = ", ".join(names[:5]) + (f" and {len(names) - 5} more" if names[5:] else "")
    have = "has" if len(names) == 1 else "have"
    return (
        f"{many(len(names), 'ad')} {have} no labels: {some}. The kit can’t see if a"
        " brief says and shows the same as one of them. So look yourself."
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
        f"Leave out {key}. The kit doesn’t know it." for key in brief.keys() - every
    ]
    said += [f"Add {key}." for key in every if key not in brief]
    for key in choices:
        if key in brief and brief[key] not in choices[key]:
            said.append(f"Choose {key} from: {', '.join(choices[key])}.")
    for key, most in WORDS.items():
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
    text = " ".join(str(brief.get(key, "")) for key in WORDS).casefold()
    said += [f"The brand doesn’t use “{t}”." for t in forbidden if t.casefold() in text]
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
    """If the reason is new, or only the look, or nothing. Then also which ad it is."""
    reason, look = (
        tuple(brief[field] for field in fields) for fields in (REASON, LOOK)
    )
    # A label nobody is sure of can't make an idea new.
    same = lambda theirs, mine: all(t in (None, m) for t, m in zip(theirs, mine))
    before = [(other, name) for why, other, name in ran if same(why, reason)]
    for other, name in before:
        if same(other, look):
            return None, name
    return ("new_look" if before else "new_reason"), None


def _today():
    return datetime.now(timezone.utc).date().isoformat()


def _finish(brief, ads, now, settings, brand, guide):
    """The line for a new ad, with what it rests on. It stays with the brief."""
    found = line(brief, ads, now, settings.get("result"))
    if proof := works(brief, ads, now, brand, guide):
        found["works"] = proof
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
    names = {ad["ad"] for ad in ads}
    names |= {f"{ad['ad']}-v{v['n']}" for ad in ads for v in ad["versions"]}
    ran, wrong, ideas = _ideas(ads), [], {}
    idea = lambda brief: tuple(brief[field] for field in (*REASON, *LOOK))
    for brief in before:
        if brief["status"] != "dropped":
            ideas[idea(brief)] = brief["id"]
    for place, brief in enumerate(new, 1):
        said = _faults(brief, choices, names, brand["forbidden_terms"])
        if said and isinstance(brief, dict):  # Say all that's wrong at once.
            said += faults(brief, ads, now, brand, guide)
        elif not said:
            brief["kind"], same = _kind(brief, ran)
            twin = ideas.setdefault(idea(brief), f"Brief {place}")
            if spelled(brief["title"]).casefold() in taken:
                said = [
                    "The title is the name of an ad or a campaign you have. Give the"
                    " idea a title of its own."
                ]
            elif same:
                said = [
                    f"It gives the same reason in the same look as {same}. Change the"
                    " question, the audience or the angle. Or show it in another way:"
                    " change picture_type, visual_format or format."
                ]
            elif twin != f"Brief {place}":
                said = [f"{twin} has the same reason and look. Keep one of them."]
            said += faults(brief, ads, now, brand, guide)
            if not said:
                brief["finish"] = _finish(brief, ads, now, settings, brand, guide)
        wrong += [f"Brief {place}: {text}" for text in said]
    if wrong:
        raise ValueError(
            "\n- ".join(["Nothing was saved. Fix this and run it again:", *wrong])
        )
    first = max((int(b["id"].split("-")[1]) for b in before), default=0) + 1
    added = [
        dict(
            dict(id=f"brief-{n:03d}", status="suggested", by=who, on=_today()),
            looked_at=_looked_at(ads),
            **brief,
        )
        for n, brief in enumerate(new, first)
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


def approve(workspace, file):
    """Keep the words and pictures a person approved, for the sheet of a brief."""
    from .ad_import import load, refresh
    from .load_ads import _kit

    check(
        isinstance(file, dict) and file,
        'Give what was approved for each brief: {"brief-001": {"headline": "..."}}.',
    )
    brand, _, ads, *_ = load(workspace)
    briefs, there = saved(workspace), {ad["ad"] for ad in ads}
    for name, given in file.items():
        brief, said = _picked(briefs, name), sheets.faults(given)
        if not said:
            for picture in given.get("pictures") or ():
                if picture not in there:
                    said.append(f"There is no {picture} to take a picture from.")
            text = " ".join(str(value) for value in given.values()).casefold()
            said += [
                f"The brand doesn’t use “{term}”."
                for term in brand["forbidden_terms"]
                if term.casefold() in text
            ]
        check(not said, "\n- ".join([f"Nothing was saved. {name}:", *said]))
        brief.setdefault("approved", []).append(dict(on=_today(), **given))
    _write(workspace, briefs)
    refresh(workspace)
    first = next(iter(file))
    return dict(
        network=False,
        saved=True,
        approved={
            name: sorted(sheets.approved(_picked(briefs, name))) for name in file
        },
        then="Save the sheet for whoever makes the ad with "
        + _kit(workspace, f"next-briefs --sheet {first} --output {first}.html")
        + ". The page has the same sheet under Briefs.",
    )


def save_sheet(workspace, name, output):
    """One chosen brief as a file of its own, for someone without this workspace."""
    from .ad_import import load, small

    brand, _, ads, guide, settings = load(workspace)
    brief = _picked(saved(workspace), name)
    account = _account(workspace, ads)
    row = _shown(brief, brand, guide, settings, ads, small(workspace), account)
    found = row["sheet"]
    check(
        "text" in found,
        "\n- ".join(
            [
                "Nothing was saved. This brief can’t go out yet:",
                *found.get("stops", ()),
                "The person can give other words with next-briefs --approve.",
            ]
        ),
    )
    output = Path(output)
    check(not output.exists(), f"{output.name} is there already. Choose another name.")
    check(output.parent.is_dir(), f"There is no folder {output.parent.name}.")
    page = output.suffix.lower() in (".html", ".htm")
    output.write_text(found["page" if page else "text"], encoding="utf8")
    late = row.get("finish", {})
    return dict(
        network=False,
        saved=True,
        file=str(output),
        missing=found["missing"],
        notes=[
            *found["left"],
            *filter(None, [late.get("other")]),
            *late.get("since", ()),
        ],
        text=found["text"],
        then="Tell the person what is missing. Only they can approve words, an offer or"
        " a proof. Read the file first, together with them. The kit stops the names, IDs"
        " and paths it knows, but not every way to say the same. Then they can send this"
        " one file.",
    )


def _renewed(brief, ads, settings, brand, guide):
    """The line with today's numbers, if it says something else, and what is wrong."""
    now, was = rule(ads, settings, quick_look(ads)), brief["finish"]
    if said := faults(brief, ads, now, brand, guide):
        return None, said
    new = _finish(brief, ads, now, settings, brand, guide)
    own = {"written", "rests_on", "from"}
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
    for name in [*chosen, *dropped]:
        status = "chosen" if name in chosen else "dropped"
        if known[name]["status"] != status:
            known[name].update(status=status, decided=_today())
    _write(workspace, briefs)
    refresh(workspace)
    of = lambda status: [b["id"] for b in briefs if b["status"] == status]
    return dict(
        network=False,
        saved=True,
        chosen=of("chosen"),
        dropped=of("dropped"),
        waiting=of("suggested"),
        then="The chosen briefs are on the page under Briefs, ready for whoever makes"
        " the ad. Each one says when to judge the ad and what is good then. If the"
        " person asks, write the headline and post text from a chosen"
        " brief. Save the words they say yes to with next-briefs --approve FILE, in this"
        ' shape: {"' + chosen[0] + '": {"headline": "...", "text": "...", "offer":'
        ' "...", "proof": "...", "pictures": ["ad-001"]}}. Then next-briefs --sheet'
        " saves one file for the designer, without anything else from the account."
        " Making the picture with AI is in development. docs/create-ad.md says"
        " what can be tried."
        if chosen
        else "Saved.",
    )


def _account(workspace, ads):
    """The names and numbers of this account, which stay here when a brief goes out."""
    from .ad_store import Store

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
    return dict(names=[*filter(None, dict.fromkeys(named))], ids=[*state.ids["ads"]])


def _shown(brief, brand, guide, settings, ads, small, account):
    """One brief with names in place of ids. A chosen one also has its sheet."""
    names = {
        field: naming(axis, brief[field], brand, guide)[0]
        for field, axis in (CHOSEN | KNOWS).items()
        if field in brief
    }
    more = dict(names=names)
    if "evidence" in brief:  # A brief from before version 1.6.0 has none.
        names["evidence"] = EVIDENCE[brief["evidence"]]
    if "finish" in brief:
        more["finish"] = now_counts(brief, settings)
        if brief["status"] != "dropped" and "other" not in more["finish"]:
            now = rule(ads, settings, quick_look(ads))
            said = since(brief, ads, now, settings, brand, guide)
            if twin := _made(brief, ads):
                said.append(twin)
            if said:
                more["finish"] = more["finish"] | dict(since=said)
            if said and brief["status"] == "chosen":
                new, wrong = _renewed(brief, ads, settings, brand, guide)
                if new and not wrong:
                    more["finish"]["renew"] = True
    if brief["status"] == "chosen":
        about = (ads, account, settings.get("currency", ""), small)
        more["sheet"] = sheets.sheet(brief, names, *about, brand["brand_name"])
    return brief | more


def _made(brief, ads):
    """If an ad has the reason and the look of this brief by now, a sentence."""
    _, name = _kind(brief, _ideas(ads))
    if not name:
        return None
    title = titles(ads)[re.sub(r"-v\d+$", "", name)]
    return (
        f"“{title}” gives the same reason in the same look. If that is the ad from this"
        " brief, it’s done."
    )


def shown(workspace, brand, guide, settings, ads, small):
    """The briefs for the page. `small` makes the copy of a picture that can go out."""
    briefs = saved(workspace)
    about = (brand, guide, settings, ads, small, briefs and _account(workspace, ads))
    return sorted((_shown(brief, *about) for brief in briefs), key=order)
