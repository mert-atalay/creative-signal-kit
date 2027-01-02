"""Prepare the pilot with made-up ads, and add up the forms that people saved.

It invites nobody and sends nothing. See docs/pilot.md.
"""

import argparse
import json
import re
import shutil
import sys
from datetime import date
from math import ceil
from pathlib import Path
from statistics import median

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.creative_signal import ad_import
from src.creative_signal.ads_html import as_data, policy
from src.creative_signal.contracts import read
from src.creative_signal.intake import save
from src.creative_signal.load_ads import _kit, save_topics
from src.creative_signal.onboard import onboard
from src.creative_signal.operations import speak_utf8
from src.creative_signal.review import check

ROOT = Path(__file__).resolve().parents[1]
HERE, STUDIO = ROOT / "examples/pilot", ROOT / "examples/many-ads"
FORM = "creative-signal/pilot-form-v1"
FIELDS = {"schema", "made_up", "person", "round", "day", "setup_minutes", "setup_help"}
FIELDS |= {"used_between", "private_seen", "tasks"}
MINUTES = 10  # The setup should take less.
BACK = range(6, 11)  # Days until the second time. Seven is the plan.
ENOUGH = 5  # With fewer people, one person changes the whole answer.
MOST = 0.8  # So many of them have to manage it.
DRAFTS = """Two made-up drafts of Kilnleaf Studio. They aren't published.

vase-draft.png
Headline: Tall vases need grog.
Post text: Ground, fired clay helps a tall wall stand up.

gift-draft.png
Headline: Give them an afternoon with clay.
Post text: One class, one bowl, wrapped for you.
"""


def form():
    """The form as one page that needs no network. It holds no right answer."""
    part = lambda name: (HERE / name).read_text(encoding="utf8")
    tasks = {
        name: {key: task[key] for key in ("ask", "answers")}
        for name, task in read(HERE / "key.json")["tasks"].items()
    }
    page, style, script = part("form.html"), part("form.css"), part("form.js")
    for name, text in (
        ("policy", policy([style], [script], "img-src 'none'")),
        ("style", style),
        ("script", script),
        ("tasks", as_data(dict(tasks=tasks))),
    ):
        page = page.replace(f"@{name}@", text)
    return page


def setup(folder):
    """My ads of the made-up studio with its labels, two drafts to drop, and the form."""
    folder = Path(folder)
    check(not folder.exists(), "This folder is there already. Use another name.")
    home = folder / "studio"
    onboard(home, read(STUDIO / "studio.json"))
    ads = shutil.copytree(STUDIO / "my-ads", folder / "studio-ads")
    look = ad_import.add_ads(home, ads)
    ad_import.add_ads(home, ads, confirm=look["confirmation"])
    save_topics(home, read(STUDIO / "topics.json"))
    asked = ad_import.label_ads(home, None, None, labeller="assistant")["to_label"]
    given, labels = read(STUDIO / "labels.json"), folder / "labels.json"
    # Without ffprobe the video waits, and then it takes no labels.
    save(labels, json.dumps({row["ad"]: given[row["ad"]] for row in asked}))
    ad_import.label_ads(home, [labels], "example")
    labels.unlink()
    drafts = folder / "drafts"
    drafts.mkdir(mode=0o700)
    for name in ("vase", "gift"):
        picture = {"vase": "vase-new"}.get(name, name)
        shutil.copyfile(
            STUDIO / f"new-ads/{picture}.png", drafts / f"{name}-draft.png"
        )
    save(drafts / "words.txt", DRAFTS)
    save(folder / "form.html", form())
    return dict(
        network=False,
        made_up=True,
        drafts=str(drafts),
        form=str(folder / "form.html"),
        then="Open the form and My ads for the person. Leave this running: "
        + _kit(home, "desk"),
    )


def _form(path, key):
    """One saved form. A person can change the file, so nothing in it is taken as given."""
    told, given = f"{Path(path).name} isn’t a form of this pilot.", read(Path(path))
    check(isinstance(given, dict) and set(given) == FIELDS, told)
    first = given["round"] == "first"
    number = lambda value, most: type(value) is int and 0 <= value <= most
    fits = (
        given["schema"] == FORM
        and given["round"] in ("first", "later")
        and number(given["person"], 99)
        and isinstance(given["day"], str)
        and re.fullmatch(r"\d{4}-\d\d-\d\d", given["day"])
        and type(given["made_up"]) is type(given["private_seen"]) is bool
        and isinstance(given["tasks"], dict)
        and set(given["tasks"]) == set(key)
    )
    check(fits, told)
    if first:
        fits = number(given["setup_minutes"], 600) and type(given["setup_help"]) is bool
    else:
        fits = type(given["used_between"]) is bool
    for name, task in given["tasks"].items():
        known = {*key[name]["answers"], "unsure"}
        fits = fits and isinstance(task, dict) and set(task) == {"answer", "seconds"}
        fits = fits and task["answer"] in known and number(task["seconds"], 86400)
    check(fits, told)
    date.fromisoformat(given["day"])
    return given


def _tasks(forms, key):
    """For each question: who was right, what they said, and how long it took."""
    found = {}
    for name, task in key.items():
        rows = [form["tasks"][name] for form in forms]
        said = [row["answer"] for row in rows]
        found[name] = dict(
            right=f"{said.count(task['right'])} of {len(rows)}",
            answers={one: said.count(one) for one in sorted(set(said))},
            median_seconds=median(row["seconds"] for row in rows) if rows else None,
        )
    return found


def count(paths):
    """What the forms show. It names the numbers, and no winner with too few people."""
    key = read(HERE / "key.json")["tasks"]
    forms = [_form(path, key) for path in paths]
    check(forms, "Give the saved forms.")
    seen = [(form["person"], form["round"]) for form in forms]
    check(len(set(seen)) == len(seen), "One person has two forms for the same time.")
    made_up = {form["made_up"] for form in forms}
    check(len(made_up) == 1, "Keep made-up forms and real ones apart.")
    first = {form["person"]: form for form in forms if form["round"] == "first"}
    later = {form["person"]: form for form in forms if form["round"] == "later"}
    lost = sorted(later.keys() - first.keys())
    check(not lost, f"There is no first form from person {', '.join(map(str, lost))}.")
    day = lambda form: date.fromisoformat(form["day"])
    back = [
        person for person in later if (day(later[person]) - day(first[person])).days in BACK
    ]
    ready = [
        person
        for person, form in first.items()
        if form["setup_minutes"] < MINUTES and not form["setup_help"]
    ]
    right = lambda form: sum(
        form["tasks"][name]["answer"] == task["right"] for name, task in key.items()
    )
    # A repeat that someone takes for new is the mistake the kit should prevent.
    fooled = [
        person
        for person in first
        if any(
            form["tasks"]["repeat"]["answer"] in ("gift", "neither")
            for form in (first[person], later.get(person))
            if form
        )
    ]
    solved = [person for person, form in first.items() if right(form) == len(key)]
    people, private = len(first), any(form["private_seen"] for form in forms)
    need = ceil(MOST * people)
    all_parts = {*ready} & {*solved} & {*back}
    if private:
        decision = "stop"
        say = "Something private appeared. Stop the pilot, and find out how."
    elif len(fooled) > 1:
        decision = "stop"
        say = f"{len(fooled)} people took the repeat for a new ad. Fix that first."
    elif people < ENOUGH:
        decision = "too few people"
        say = (
            f"{people} of at least {ENOUGH} people. That’s too few to say if the kit"
            " works for marketers. Use it only to find what to fix."
        )
    elif len(all_parts) >= need:
        decision = "go on"
        say = (
            f"{len(all_parts)} of {people} people managed every part. That’s enough for"
            " the next step here, and no proof for a claim in public."
        )
    else:
        decision = "fix first"
        say = f"{len(all_parts)} of {people} people managed every part. It takes {need}."
    if made_up == {True}:
        say = "MADE-UP FORMS, no result of a real pilot. " + say
    return dict(
        made_up=made_up == {True},
        decision=decision,
        say=say,
        people=people,
        managed_every_part=f"{len(all_parts)} of {people}",
        setup=dict(
            alone_under_ten_minutes=f"{len(ready)} of {people}",
            median_minutes=median(form["setup_minutes"] for form in first.values()),
        ),
        all_right=f"{len(solved)} of {people}",
        first=_tasks(first.values(), key),
        came_back_after_seven_days=f"{len(back)} of {people}",
        used_between=f"{sum(form['used_between'] for form in later.values())} of {people}",
        later=_tasks(later.values(), key),
    )


def main():
    speak_utf8()
    parser = argparse.ArgumentParser(description=__doc__)
    steps = parser.add_subparsers(dest="step", required=True)
    step = steps.add_parser("setup", help="Make the made-up studio for one person")
    step.add_argument("folder", type=Path)
    step = steps.add_parser("count", help="Add up the saved forms")
    step.add_argument("forms", type=Path, nargs="+")
    args = parser.parse_args()
    try:
        done = setup(args.folder) if args.step == "setup" else count(args.forms)
    except (OSError, KeyError, ValueError) as problem:
        said = str(problem) if type(problem) is ValueError else type(problem).__name__
        parser.exit(2, f"Stopped. {said}\n")
    print(json.dumps(done, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
