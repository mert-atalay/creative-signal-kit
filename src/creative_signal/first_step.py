"""Where a person is with the kit, and the one thing to do next.

It reads what is saved and changes nothing. An assistant can begin each talk with it, so
nobody has to know the commands or remember what was done last time.
"""

import json
import os
from datetime import date
from pathlib import Path

from .ad_groups import wait_for_yes
from .ads_data import many, titles
from .contracts import NOT_SORTED
from .review import check
from .week import is_old

ROUTES = [
    dict(
        want="See how your Meta ads do, and what to make next",
        need="A Meta ad account, or files from Ads Manager",
        say="Load my ads",
    ),
    dict(
        want="Find out if a few pictures are really different ads",
        need="2 to 5 pictures with their words. No account and no results",
        say="Compare these ads",
    ),
    dict(
        want="Look around first",
        need="Nothing. The ads are made up",
        say="Show me the example",
    ),
    dict(
        want="Plan the first ad of a brand that has no ads yet",
        need="The questions that customers ask",
        say="Set up my brand",
    ),
]


def _here():
    """Workspaces in the usual folder. The name doesn't matter, the file in it does."""
    found = []
    for base in dict.fromkeys((Path.cwd(), Path(__file__).resolve().parents[2])):
        private = base / "private"
        if private.is_dir() and not private.is_symlink():
            found += sorted(
                folder
                for folder in private.iterdir()
                if (folder / "workspace.json").is_file() and not folder.is_symlink()
            )
    return list(dict.fromkeys(found))


def _kit(words):
    kit = "uv run --locked kit.py" if os.environ.get("UV") else "python kit.py"
    return f"{kit} {words}"


def _opened(folder):
    """The brand of a workspace, or an error that says which file is damaged."""
    from .workspace import load_workspace

    try:
        return load_workspace(folder)[0]
    except (ValueError, OSError, KeyError) as exc:
        for path in sorted(Path(folder).glob("*.json")):
            try:
                json.loads(path.read_text("utf8"))
            except (ValueError, OSError):
                name = f"{Path(folder).name}/{path.name}"
                raise ValueError(
                    f"{name} can’t be read. Restore it from a copy. Don’t set the brand up"
                    " again, because its ads and results are still there."
                ) from None
        why = f" {exc}" if type(exc) is ValueError else ""
        raise ValueError(f"{Path(folder).name} can’t be opened.{why}") from None


def start(workspace=None):
    """The state of one workspace, or the ways to begin."""
    reply = dict(network=False, saved=False)
    if workspace is None:
        found = _here()
        if len(found) > 1:
            brands, damaged = [], []
            for folder in found:
                try:
                    brands.append(
                        dict(brand=_opened(folder)["brand_name"], folder=str(folder))
                    )
                except ValueError as exc:
                    damaged.append(str(exc))
            return dict(
                reply,
                say=" ".join([f"There are {len(found)} brands here.", *damaged]),
                brands=brands,
                then="Ask which brand this is about. Then run start again with"
                " --workspace and its folder.",
            )
        workspace = found[0] if found else None
    elif not (Path(workspace) / "workspace.json").is_file():
        check(
            not Path(workspace).exists() or Path(workspace).is_dir(),
            "Name a folder after --workspace.",
        )
        workspace = None
    if not workspace:
        return dict(
            reply,
            say="Nothing is set up yet. You can begin in four ways.",
            routes=ROUTES,
            then="Ask which one they want, in one short message. If they already said it,"
            " begin with that one. AGENTS.md has the steps for each.",
        )
    return dict(reply, **_state(Path(workspace)))


def _state(workspace):
    from .load_ads import _kit as kit

    brand = _opened(workspace)
    about = dict(brand=brand["brand_name"], workspace=str(workspace))
    if not (workspace / "ads/ids.json").is_file():
        return dict(
            about,
            say=f"{brand['brand_name']} is set up. No ads are loaded yet.",
            next=dict(say="Load my ads", run=kit(workspace, "load-ads")),
            also=[dict(say="Write a brief", run=kit(workspace, "status"))],
        )
    from .ad_import import _today, load

    brand, _, ads, _, settings = load(workspace)
    days = sorted({day for ad in ads for day in ad["daily"]})
    today = _today(settings.get("timezone", "UTC"))
    steps = list(
        _steps(workspace, brand, ads, settings, days, today, kit)
    )
    shown = [f"{many(len(ads), 'ad')} loaded"]
    if days:
        shown.append(f"results from {days[0]} to {days[-1]}")
    labelled = sum(bool(ad["versions"][-1]["labels"]) for ad in ads)
    shown.append(f"{labelled} of {len(ads)} with labels")
    return dict(
        about,
        say=f"{brand['brand_name']}: {', '.join(shown)}.",
        next=steps[0],
        also=steps[1:4],
        page=str(workspace / "ads/index.html"),
    )


def _steps(workspace, brand, ads, settings, days, today, kit):
    """What is worth doing, the most useful first."""
    from . import ad_briefs, brief_results
    from .new_ads import Drafts

    named = titles(ads)
    ready = [ad for ad in ads if ad["versions"][-1]["ready"]]
    if days and not settings.get("result"):
        yield dict(
            say="Choose which result counts",
            why="Without it, nothing can be called good or too expensive.",
            run=kit(workspace, "load-ads"),
        )
    for new in Drafts(workspace).saved():
        decided = (new.get("decisions") or [{}])[-1]
        if not decided.get("kind"):
            yield dict(
                say=f"Finish the check of “{new['headline'] or new['id']}”",
                why="Nobody has read it next to your ads yet, so it’s not clear if it’s"
                " really different.",
                run=kit(workspace, f"check-ad {new['id']}"),
            )
            break
    left = [ad for ad in ready if not ad["versions"][-1]["labels"]]
    if left:
        first = set(brand["needs"]) == {NOT_SORTED}
        yield dict(
            say="Label my ads",
            why=f"{many(len(left), 'ad has', 'ads have')} no labels."
            + (" The kit needs your customer questions first." if first else ""),
            run=kit(workspace, "save-topics" if first else "save-labels"),
        )
    if open_ := wait_for_yes(ads):
        yield dict(
            say="Ask me about the labels that aren’t clear",
            why=f"{many(open_, 'ad waits', 'ads wait')} for your yes about what they say"
            " or who they speak to. Until then, the groups stay half empty.",
            run=kit(workspace, "save-labels"),
        )
    briefs = ad_briefs.saved(workspace)
    chosen = [b for b in briefs if b["status"] == "chosen"]
    try:
        past = {b["id"]: b for b in briefs}
        rows = brief_results.learned(workspace, brand, ads, settings, past)
        tested = {row["brief"] for row in rows}
    except ValueError:
        tested = None
        yield dict(
            say="Look at the saved test results",
            why="Their file can’t be read. Restore it from a copy.",
            run=kit(workspace, "ask-ads learned"),
            guide="docs/brief-results.md",
        )
    if tested is not None:
        # Before there are numbers from a day after the choice, nothing can have happened.
        open_ = [
            b
            for b in chosen
            if b["id"] not in tested
            and "result_plan" in b
            and days
            and days[-1] > b["decided"]
        ]
        if open_:
            one = open_[0]
            yield dict(
                say=f"What happened to “{one['title']}”?",
                why="You chose this brief, and it has no result yet. If its ad ran, tell"
                " which one it is.",
                run=kit(workspace, "ask-ads learned"),
                guide="docs/brief-results.md",
            )
    if days:
        if is_old(days[-1], today):
            age = (date.fromisoformat(today) - date.fromisoformat(days[-1])).days
            yield dict(
                say="Load the newest days",
                why=f"The last results are from {days[-1]}, {age} days ago.",
                run=kit(workspace, "load-ads"),
            )
    if not brand["forbidden_terms"] and not brand["claims"]:
        yield dict(
            say="Add my brand rules",
            why="The kit doesn’t know yet what your ads may never say, and which promises"
            " are approved.",
            run=kit(workspace, "brand-rules"),
        )
    if days:
        yield dict(
            say="What needs a look this week?",
            why="Your numbers are in. This is at most five lines.",
            run=kit(workspace, "ask-ads week"),
        )
    if not chosen and any(ad["versions"][-1]["labels"] for ad in ads):
        yield dict(
            say="Suggest my next briefs",
            why="Each idea starts from your own ads and says what speaks for it.",
            run=kit(workspace, "next-briefs"),
        )
    newest = next(iter(named.values()), "")
    yield dict(
        say="Check my new ad",
        why="Before you publish, see if it’s really different"
        + (f" from ads such as “{newest}”." if newest else "."),
        run=kit(workspace, "check-ad PICTURE --headline … --text …"),
    )
