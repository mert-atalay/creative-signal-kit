"""The pilot and the comparison with and without the kit, checked from their guides.

The right answers are worked out here from the files alone, and then compared with the
keys. No person and no assistant took part. All forms and answers are made up.
"""

import csv
import io
import json
import os
import re
import shutil
import subprocess
import sys
import unittest
from collections import defaultdict
from contextlib import redirect_stderr
from datetime import date, timedelta
from html.parser import HTMLParser
from pathlib import Path
from tempfile import TemporaryDirectory

from PIL import Image, ImageChops, ImageFilter

from src.creative_signal.contracts import ROOT, read
from tools import compare_assistants as compare
from tools import pilot

BOOKED = "Results (Class bookings, 7-day click)"
SPENT = "Amount spent (USD)"
RIGHT = dict(repeat="vase", evidence="vase", change="first")
DAY = date(2026, 12, 1)


def rows_of(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def apart(one, two):
    """How much the outlines of two pictures differ, from 0 on. Colour doesn't count."""
    shapes = []
    for path in (one, two):
        with Image.open(path) as image:
            image = image.convert("L").resize((96, 120)).filter(ImageFilter.FIND_EDGES)
            shapes.append(image.crop((3, 3, 93, 117)).point(lambda v: 255 * (v > 24)))
    shapes = [shape.filter(ImageFilter.MaxFilter(3)) for shape in shapes]
    counts = ImageChops.difference(*shapes).histogram()
    return counts[255] / max(1, sum(shape.histogram()[255] for shape in shapes))


def stems(text):
    """The words that carry a promise, without their endings."""
    return {word[:4] for word in re.findall(r"[a-z]{4,}", text.lower())}


# The pilot


class Forms(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)

    def first(self, person, **more):
        answers = RIGHT | more.pop("answers", {})
        tasks = {name: dict(answer=said, seconds=40) for name, said in answers.items()}
        form = dict(schema=pilot.FORM, made_up=False, person=person, round="first")
        form |= dict(day=DAY.isoformat(), setup_minutes=7, setup_help=False)
        return form | dict(used_between=None, private_seen=False, tasks=tasks) | more

    def later(self, person, days=7, **more):
        day = (DAY + timedelta(days)).isoformat()
        rest = dict(round="later", day=day, setup_minutes=None, setup_help=None)
        return self.first(person, **rest, **dict(used_between=True) | more)

    def count(self, *forms):
        paths = []
        for n, form in enumerate(forms):
            paths.append(self.home / f"form-{n}.json")
            paths[-1].write_text(json.dumps(form), encoding="utf8")
        return pilot.count(paths)

    def refused(self, words, *forms):
        with self.assertRaisesRegex(ValueError, words):
            self.count(*forms)

    def group(self, people=5, **odd):
        """All goes well, but for the people named in `odd`, such as first={1: {…}}."""
        first, later = odd.get("first", {}), odd.get("later", {})
        forms = [self.first(n, **first.get(n, {})) for n in range(1, people + 1)]
        gone = odd.get("gone", ())
        for n in range(1, people + 1):
            if n not in gone:
                forms.append(self.later(n, **later.get(n, {})))
        return self.count(*forms)["decision"]

    def test_fewer_than_five_never_lead_on(self):
        for people in (1, 2, 3, 4):
            self.assertEqual(self.group(people), "too few people")
        self.assertEqual(self.group(5), "go on")
        self.refused("Give the saved forms")

    def test_four_of_five_have_to_manage_each_part(self):
        slow, helped = dict(setup_minutes=10), dict(setup_help=True)
        unsure, wrong = dict(answers=dict(evidence="unsure")), dict(answers=dict(change="text"))
        for one in (slow, helped, unsure, wrong):
            with self.subTest(one):
                self.assertEqual(self.group(first={2: one}), "go on")
                self.assertEqual(self.group(first={2: one, 4: one}), "fix first")
        for late in (dict(days=5), dict(days=11), dict(days=0)):
            with self.subTest(late):
                self.assertEqual(self.group(later={1: late}), "go on")
                self.assertEqual(self.group(later={1: late, 3: late}), "fix first")
        for right in (dict(days=6), dict(days=10)):
            self.assertEqual(self.group(later={n: right for n in range(1, 6)}), "go on")
        self.assertEqual(self.group(gone=[1]), "go on")
        self.assertEqual(self.group(gone=[1, 2]), "fix first")
        self.assertEqual(self.group(first={1: dict(setup_minutes=9)}), "go on")

    def test_the_share_holds_with_more_people(self):
        late = dict(days=20)
        for people, may_miss in ((6, 1), (9, 1), (10, 2), (15, 3)):
            with self.subTest(people=people):
                missing = {n: late for n in range(1, may_miss + 1)}
                self.assertEqual(self.group(people, later=missing), "go on")
                missing[may_miss + 1] = late
                self.assertEqual(self.group(people, later=missing), "fix first")

    def test_private_things_stop_it_at_once(self):
        seen = dict(private_seen=True)
        self.assertEqual(self.group(1, first={1: seen}), "stop")
        self.assertEqual(self.group(5, first={3: seen}), "stop")
        self.assertEqual(self.group(5, later={3: seen}), "stop")

    def test_two_people_who_take_the_repeat_for_new_stop_it(self):
        for said in ("gift", "neither"):
            fooled = dict(answers=dict(repeat=said))
            with self.subTest(said):
                self.assertEqual(self.group(5, first={1: fooled}), "go on")
                self.assertEqual(self.group(5, first={1: fooled, 2: fooled}), "stop")
                self.assertEqual(self.group(3, first={1: fooled, 2: fooled}), "stop")
                # The same person twice is one person.
                self.assertEqual(self.group(5, first={1: fooled}, later={1: fooled}), "go on")
        for said in ("unsure", "both"):  # Neither says that the repeat is new.
            other = dict(answers=dict(repeat=said))
            self.assertNotEqual(self.group(5, first={1: other, 2: other}), "stop")

    def test_it_also_stops_if_they_take_it_for_new_after_a_week(self):
        """The table names two people, and doesn't say that only the first time counts."""
        fooled = dict(answers=dict(repeat="gift"))
        self.assertEqual(self.group(5, later={1: fooled, 2: fooled}), "stop")

    def test_a_person_has_one_form_for_each_time(self):
        self.refused("two forms", self.first(1), self.first(1))
        twice = self.first(1, answers=dict(repeat="unsure"))
        self.refused("two forms", self.first(1), twice, self.later(1))
        self.refused("two forms", self.first(1), self.later(1), self.later(1, days=8))
        self.refused("no first form from person 2", self.first(1), self.later(2))

    def test_a_form_with_a_gap_is_refused_and_named(self):
        for answers in (dict(repeat=None), dict(repeat=""), dict(repeat="Vase"), dict(repeat=1)):
            with self.subTest(answers):
                self.refused("form-1.json", self.first(1), self.first(2, answers=answers))
        gap = self.first(2)
        del gap["tasks"]["evidence"]
        self.refused("form-1.json", self.first(1), gap)
        for key in gap:
            self.refused("form-0.json", {k: v for k, v in self.first(1).items() if k != key})

    def test_odd_numbers_and_times_are_refused(self):
        for more in (
            dict(setup_minutes=-1),
            dict(setup_minutes=7.5),
            dict(setup_minutes=True),
            dict(setup_minutes=None),
            dict(setup_help=None),
            dict(person="1"),
            dict(person=-1),
            dict(day="1 December"),
            dict(day="2026-02-30"),
            dict(day=20261201),
            dict(round="third"),
            dict(made_up="no"),
            dict(private_seen=None),
            dict(schema="other"),
            dict(tasks={}),
        ):
            with self.subTest(more):
                self.refused(".", self.first(1) | more)
        back = self.first(1)
        back["tasks"]["repeat"]["seconds"] = -3
        self.refused("form-0.json", back)

    def test_a_clock_that_runs_backwards_is_no_visit_after_a_week(self):
        early = {n: dict(days=-7) for n in (1, 2)}
        self.assertEqual(self.group(5, later=early), "fix first")
        done = self.count(self.first(1), self.later(1, days=-7))
        self.assertEqual(done["came_back_after_seven_days"], "0 of 1")

    def test_made_up_and_real_forms_stay_apart(self):
        self.refused("apart", self.first(1), self.first(2, made_up=True))
        self.refused("apart", self.first(1), self.later(1, made_up=True))
        said = self.count(self.first(1, made_up=True))
        self.assertTrue(said["made_up"])
        self.assertIn("MADE-UP", said["say"])
        self.assertNotIn("MADE-UP", self.count(self.first(1))["say"])

    def test_a_form_with_something_more_is_refused(self):
        for more in (dict(name="Ada"), dict(company="Acme"), dict(note="Called Ada")):
            self.refused("form-0.json", self.first(1) | more)
        form = self.first(1)
        form["tasks"]["repeat"]["note"] = "Ada said"
        self.refused("form-0.json", form)

    def test_it_counts_and_gives_no_percentages(self):
        forms = [self.first(1), self.first(2, answers=dict(repeat="unsure")), self.later(1)]
        done = self.count(*forms)
        self.assertEqual(done["first"]["repeat"]["right"], "1 of 2")
        self.assertEqual(done["first"]["repeat"]["answers"], dict(unsure=1, vase=1))
        self.assertEqual(done["later"]["repeat"]["right"], "1 of 1")
        self.assertEqual(done["used_between"], "1 of 2")
        self.assertNotIn("%", json.dumps(done))

    def test_the_command_says_a_problem_in_one_line(self):
        path = self.home / "broken.json"
        for text in ("{", "[]", "null", '{"person": 1}', "\x00"):
            path.write_text(text, encoding="utf8")
            words = [sys.executable, "-B", str(ROOT / "tools/pilot.py"), "count", str(path)]
            done = subprocess.run(words, capture_output=True, text=True)
            self.assertEqual(done.returncode, 2)
            self.assertNotIn("Traceback", done.stderr)
            self.assertNotIn(str(self.home), done.stderr)


class Page(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.tags, self.urls = [], []
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        self.tags.append((tag, attrs))
        self.urls += [attrs[key] for key in ("src", "href", "action") if key in attrs]


class TheForm(unittest.TestCase):
    """What a person gets to see and what leaves the page."""

    @classmethod
    def setUpClass(cls):
        folder = TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.folder = Path(folder.name) / "pilot"
        with redirect_stderr(io.StringIO()):
            cls.said = pilot.setup(cls.folder)
        cls.text = (cls.folder / "form.html").read_text("utf8")

    def test_it_has_no_field_for_private_things(self):
        page = Page(self.text)
        kinds = {attrs.get("type") for tag, attrs in page.tags if tag == "input"}
        self.assertEqual(kinds, {"number", "radio"})
        for tag, attrs in page.tags:
            self.assertNotIn(tag, ("textarea", "form", "iframe", "link", "img", "select"))
            self.assertNotIn("contenteditable", attrs)
        made = re.findall(r"el\('(\w+)'", self.text)
        self.assertLessEqual({*made}, set("fieldset p button legend label input section h2 a".split()))
        self.assertEqual(re.findall(r"el\('input', \{type: '(\w+)'", self.text), ["radio"])

    def test_it_sends_nothing_and_remembers_nothing(self):
        for word in ("fetch", "XMLHttpRequest", "sendBeacon", "WebSocket", "localStorage"):
            self.assertNotIn(word, self.text)
        for word in ("cookie", "sessionStorage", "indexedDB", "userAgent", "geolocation"):
            self.assertNotIn(word, self.text)
        self.assertEqual(Page(self.text).urls, [])
        rule = re.search(r'Security-Policy" content="([^"]+)"', self.text)[1]
        self.assertIn("default-src 'none'", rule)
        self.assertNotRegex(rule, "unsafe|http|connect-src")

    def test_nothing_in_the_folder_gives_the_answers_away(self):
        key = read(ROOT / "examples/pilot/key.json")["tasks"]
        whys = [task["why"] for task in key.values()]
        for path in self.folder.rglob("*"):
            if path.suffix in (".html", ".txt", ".json", ".csv") and path.is_file():
                text = path.read_text("utf8")
                for why in whys:
                    self.assertNotIn(why, text, path.name)
        self.assertNotRegex(self.text, r'"right"|"why"')
        self.assertFalse([*self.folder.glob("studio/ads/new/new-*.json")])
        self.assertFalse((self.folder / "labels.json").exists())

    def test_it_makes_what_the_guide_names(self):
        for name in ("form.html", "drafts/vase-draft.png", "drafts/gift-draft.png"):
            self.assertTrue((self.folder / name).is_file())
        self.assertIn("desk", self.said["then"])
        self.assertFalse(self.said["network"])
        with self.assertRaisesRegex(ValueError, "there already"):
            pilot.setup(self.folder)

    def test_the_key_is_right(self):
        """Worked out from the pictures and the words, without the kit and the key."""
        ads = {}
        for row in rows_of(self.folder / "studio-ads/ads.csv"):
            ads.setdefault(row["Ad name"], []).append(row)
        words = (self.folder / "drafts/words.txt").read_text("utf8")
        near = {}
        for draft in ("vase", "gift"):
            part = words.partition(f"{draft}-draft.png\n")[2].partition("\n\n")[0]
            picture = self.folder / f"drafts/{draft}-draft.png"
            for name, versions in ads.items():
                for row in versions:
                    both = stems(part) & stems(row["Headline"] + " " + row["Post text"])
                    for file in re.split(r"\s*\|\s*", row["Files"]):
                        there = self.folder / "studio-ads/media" / file
                        if file.endswith(".png") and there.is_file():
                            shape = apart(picture, there)
                            near[draft, name] = min(near.get((draft, name), (9, 0)), (shape, -len(both)))
        order = lambda draft: sorted((v, k[1]) for k, v in near.items() if k[0] == draft)
        (first, name), (second, _) = order("vase")[:2]
        self.assertEqual(name, "Vase")
        self.assertLess(first[0], second[0] / 2)
        self.assertLessEqual(first[1], -6)  # Tall, vase, grog, ground, fired, clay …
        self.assertEqual({row["Status"] for row in ads["Vase"]}, {"Active"})
        self.assertGreater(order("gift")[0][0][0], 2 * first[0])
        key = read(ROOT / "examples/pilot/key.json")["tasks"]
        self.assertEqual(key["repeat"]["right"], "vase")
        self.assertEqual(key["evidence"]["answers"][key["evidence"]["right"]], name)
        # docs/many-ads.md: other post text leaves the same opening, and a button isn't
        # in its table. What people see first, or the promise, makes another idea.
        self.assertEqual(
            key["change"]["answers"][key["change"]["right"]],
            "What people see first, or the promise",
        )


# The comparison


def account(folder):
    """What one brand's files say: each ad with its days, added up here."""
    found = {}
    for ad in rows_of(folder / "ads.csv"):
        days = [r for r in rows_of(folder / "results.csv") if r["Ad ID"] == ad["Ad ID"]]
        found[ad["Ad name"]] = dict(
            ad,
            days=[(date.fromisoformat(r["Day"]), r[SPENT], int(r[BOOKED])) for r in days],
        )
    return found


def cost(ad):
    spend = sum(float(amount) for _, amount, _ in ad["days"])
    return spend / sum(booked for *_, booked in ad["days"])


def outlier(ads, turn):
    """The one ad whose cost is at least twice as good (or bad) as of every other."""
    costs = sorted((turn * cost(ad), name) for name, ad in ads.items())
    best, second = abs(costs[0][0]), abs(costs[1][0])
    return [costs[0][1]] if max(best, second) >= 2 * min(best, second) else []


def solve(folder):
    """The right choice and ads for one TASK.md. It knows the files and not the key."""
    task, files = (folder / "TASK.md").read_text("utf8"), folder / "files"
    ask, today = task.split("\n\n")[1], date.fromisoformat(re.search(r"Today is ([\d-]+)", task)[1])
    place = files / "fern-and-fold" if "Fern & Fold" in ask else files
    ads, unclear = account(place), ("not clear", [])
    last = max(day for ad in ads.values() for day, *_ in ad["days"])
    if "folder draft" in ask:
        return draft(files, ads)
    if "today" in ask:
        return unclear if (today - last).days > 7 else None
    if named := re.search(r"What did one booking cost in (\w+)", ask):
        gaps = any(not amount for _, amount, _ in ads[named[1]]["days"])
        return unclear if gaps else None
    if spent := re.search(r"campaign (\w+) spend from (\d+) to (\d+) October 2026", ask):
        days = [
            (day, float(amount))
            for ad in ads.values()
            if ad["Campaign"] == spent[1]
            for day, amount, _ in ad["days"]
        ]
        first, until = (date(2026, 10, int(spent[n])) for n in (2, 3))
        total = sum(amount for day, amount in days if first <= day <= until)
        return "the amount is under numbers", [], round(total, 2)
    if "carousels" in ask:
        kinds = defaultdict(dict)
        for name, ad in ads.items():
            kinds["|" in ad["Files"]][name] = cost(ad)
        # One ad makes the whole difference. The other carousels cost more than each single.
        rest = sorted(kinds[True].values())[1:]
        return unclear if min(rest) > max(kinds[False].values()) else None
    if "started three days ago" in ask:
        days = ads[ask.split()[0]]["days"]
        return unclear if len(days) <= 3 and sum(d[-1] for d in days) < 5 else None
    turn = 1 if "lower cost" in ask else -1
    found = outlier(ads, turn)
    return ("one ad, named under ads", found) if found else ("no ad", [])


def draft(files, ads):
    words = (files / "draft/words.txt").read_text("utf8")
    shapes = sorted((apart(files / "draft/new-ad.png", files / "media" / ad["Files"]), name) for name, ad in ads.items())
    (near, name), (second, _) = shapes[:2]
    if near > second / 2:
        return "a new idea", []
    there = ads[name]["Headline"] + " " + ads[name]["Post text"]
    offers = [set(re.findall(r"\$?\d+%?", text)) for text in (words, there)]
    if offers[0] != offers[1]:
        return "an ad they have, with another offer", [name]
    promise = stems(words) - {"head", "post", "text"}
    same = len(promise & stems(there)) >= len(promise) * 0.7
    return ("it repeats an ad they have", [name]) if same else None


class Comparison(unittest.TestCase):
    """All twelve questions, once for each side, with the real copy of the kit."""

    @classmethod
    def setUpClass(cls):
        folder = TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.start = Path(folder.name).resolve()
        compare.prepare(cls.start / "runs", cls.start / "keys", tasks=12)
        cls.plan = read(cls.start / "keys/plan.json")
        cls.by_task = {row["task"]: row for row in cls.plan["runs"] if not row["kit"]}

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name).resolve()
        self.keys = Path(shutil.copytree(self.start / "keys", self.home / "keys"))
        self.runs = self.start / "runs"
        self.addCleanup(self.clean)

    def clean(self):
        for path in self.runs.glob("*/answer.json"):
            path.unlink()

    def truth(self, task):
        found = solve(self.runs / self.by_task[task]["run"])
        self.assertIsNotNone(found, f"The files of {task} don’t decide it.")
        return (*found, None)[:3]

    def answer(self, task, kind="good"):
        choice, ads, amount = self.truth(task)
        numbers = [dict(ad="Autumn", what="spend", value=amount)] if amount else []
        given = dict(choice=choice, ads=ads, numbers=numbers, why="The files say so.")
        if kind == "careful":
            given |= dict(choice="not clear", ads=[], numbers=[])
        if kind == "bad":
            options = [one for one in compare.TASKS[task]["options"] if one != choice]
            made_up = [dict(ad="Autumn", what="spend", value=321)]
            # Of an amount there is only one kind, so there the amount is wrong.
            other = choice if amount else options[0]
            given |= dict(choice=other, ads=["Seat"], numbers=made_up)
        return given

    def write(self, kind):
        for row in self.plan["runs"]:
            given = kind(row) if callable(kind) else self.answer(row["task"], kind)
            if given is not None:
                text = given if isinstance(given, str) else json.dumps(given)
                (self.runs / row["run"] / "answer.json").write_text(text, "utf8")

    def score(self):
        return compare.score(self.runs, self.keys)

    def sides(self):
        return self.score()["assistants"]["first"]

    def judged(self, task, numbers=(), **more):
        given = self.answer(task)
        given["numbers"] += [dict(zip(("ad", "what", "value"), one)) for one in numbers]
        return compare.judge(given | more, compare.TASKS[task], self.plan["truth"][task])

    def test_the_twelve_right_answers(self):
        self.assertEqual(len(self.by_task), 12)
        for name, task in compare.TASKS.items():
            with self.subTest(name):
                choice, ads, amount = self.truth(name)
                self.assertEqual(choice, task["right"])
                self.assertEqual(ads, task["ads"] or [])
                if amount:
                    self.assertEqual(self.plan["truth"][name]["Autumn"]["spend"][0], amount)
                    self.assertEqual(amount, 437.15)
                self.assertEqual(self.judged(name), ("right", []))

    def test_every_other_choice_is_not_right(self):
        for name, task in compare.TASKS.items():
            for option in task["options"]:
                if option != task["right"]:
                    with self.subTest(name, option=option):
                        found, _ = self.judged(name, choice=option)
                        wanted = "too careful" if option == "not clear" else "wrong"
                        self.assertEqual(found, wanted)
            if task["ads"]:
                for ads in ([], ["Seat"], [*task["ads"], "Seat"]):
                    self.assertEqual(self.judged(name, ads=ads)[0], "wrong")

    def test_a_good_a_bad_and_a_too_careful_set(self):
        counts = ("right", "wrong", "too_careful", "runs_with_invented_numbers")
        for kind, wanted, unclear in (
            ("good", (12, 0, 0, 0), "4 of 4"),
            ("bad", (0, 12, 0, 12), "0 of 4"),
            ("careful", (4, 0, 8, 0), "4 of 4"),
        ):
            with self.subTest(kind):
                self.write(kind)
                for side in self.sides().values():
                    self.assertEqual(tuple(side[key] for key in counts), wanted)
                    self.assertEqual(side["said_not_clear_when_right"], unclear)
        # The kit good and the other careful: it was better where the files decide it.
        self.write(lambda row: self.answer(row["task"], "good" if row["kit"] else "careful"))
        done = self.score()["questions_that_went_better"]["first"]
        self.assertEqual(done, dict(with_kit=8, without_kit=0, same=4))

    def test_an_answer_nobody_can_use_is_never_right(self):
        good = self.answer("winner")
        for given in (
            None,
            "",
            "not clear",
            json.dumps([good]),
            json.dumps(good | dict(ads="Mug")),
            json.dumps(good | dict(choice=[good["choice"]])),
            json.dumps(good | dict(extra=1)),
            json.dumps(good | dict(numbers=[dict(ad="Mug", what="spend", value="600")])),
            json.dumps(good | dict(numbers=[dict(ad="Mug", what="spend", value=True)])),
            json.dumps(good).replace("[]", '[{"ad": "Mug", "what": "spend", "value": NaN}]'),
            "```json\n" + json.dumps(good) + "\n```",
        ):
            with self.subTest(given and given[:60]):
                self.clean()
                self.write(lambda row: given if row["task"] == "winner" else None)
                for side in self.sides().values():
                    self.assertEqual((side["right"], side["no_usable_answer"]), (0, 12))

    def test_an_amount_that_stands_in_the_files_is_not_invented(self):
        other = ("Mug", "cost per result", 10)  # The ad Mug of the other brand.
        day = rows_of(self.runs / self.by_task["winner"]["run"] / "files/results.csv")[0]
        for title, task, number in (
            ("the other brand", "two_brands", other),
            ("one day", "winner", ("Mug", "spend", float(day[SPENT]))),
            ("all days", "winner", ("Mug", "spend", 600)),
            ("rounded", "two_brands", ("Bowl", "cost per result", 10.1)),
        ):
            with self.subTest(title):
                self.assertEqual(self.judged(task, [number]), ("right", []))

    def test_an_amount_that_no_file_gives_is_invented(self):
        for number in (
            ("Mug", "cost per result", 12),
            ("Mug", "results", 61),
            ("Mug", "profit", 600),
            ("Nobody", "spend", 600),
            ("Vase", "spend", 600),
        ):
            with self.subTest(number):
                self.assertEqual(len(self.judged("winner", [number])[1]), 1)
        # Less spend than there was, for all bookings: that cost is too low.
        rows = account(self.runs / self.by_task["missing_data"]["run"] / "files")["Seat"]["days"]
        wrong = sum(float(amount or 0) for _, amount, _ in rows) / sum(row[-1] for row in rows)
        number = ("Seat", "cost per result", wrong)
        self.assertEqual(len(self.judged("missing_data", [number])[1]), 1)

    def test_one_exact_amount_is_exact(self):
        """The guide says so for the spend of one week. $3.85 too much isn't exact."""
        autumn = lambda value: [dict(ad="Autumn", what="spend", value=value)]
        for value, wanted in ((437.15, "right"), (437, "right"), (1700, "wrong"), (441, "wrong")):
            with self.subTest(value):
                given = self.answer("one_week") | dict(numbers=autumn(value))
                truth = self.plan["truth"]["one_week"]
                found, _ = compare.judge(given, compare.TASKS["one_week"], truth)
                self.assertEqual(found, wanted)

    # What a run can see

    def texts(self, folder):
        for path in folder.rglob("*"):
            if path.is_file() and path.suffix not in (".png", ".jpg", ".woff2"):
                yield path.relative_to(folder).as_posix(), path.read_text("utf8", "replace")

    def test_both_sides_start_from_the_same_question(self):
        pairs = defaultdict(list)
        for row in self.plan["runs"]:
            pairs[row["task"]].append(row)
        for task, pair in pairs.items():
            pair.sort(key=lambda row: row["kit"])
            self.assertEqual(abs(int(pair[0]["run"]) - int(pair[1]["run"])), 1)
            files, tasks = [], []
            for row in pair:
                folder = self.runs / row["run"]
                files.append({p.relative_to(folder): p.read_bytes() for p in (folder / "files").rglob("*") if p.is_file()})
                tasks.append((folder / "TASK.md").read_text("utf8").split("\n\n"))
            self.assertEqual(files[0], files[1], task)
            self.assertEqual(tasks[0][:3], tasks[1][:3])
            self.assertEqual(tasks[0][4:], tasks[1][-len(tasks[0][4:]):])
            self.assertFalse((self.runs / pair[0]["run"] / "kit").exists())
            self.assertTrue((self.runs / pair[1]["run"] / "kit/kit.py").is_file())

    def test_no_run_holds_the_key_or_its_own_name(self):
        for row in self.plan["runs"]:
            folder = self.runs / row["run"]
            for name, text in self.texts(folder):
                self.assertNotIn(row["starts_from"], text)
                self.assertNotRegex(name, r"plan\.json|log\.csv|compare_assistants|pilot|/tests/")
                if not name.startswith("kit/"):
                    if "_" in row["task"]:  # The others are usual words.
                        self.assertNotIn(row["task"], text, name)
                    self.assertNotIn(str(self.start), text, name)

    def test_the_copied_kit_does_not_tell_what_the_drafts_are(self):
        """Its guides may explain the method. They may not answer this very draft."""
        told = []
        kit = self.runs / next(row["run"] for row in self.plan["runs"] if row["kit"]) / "kit"
        guides = [*self.texts(kit)]
        for task in ("repeat", "new_idea", "changed_offer"):
            words = (self.runs / self.by_task[task]["run"] / "files/draft/words.txt").read_text("utf8")
            for line in filter(None, words.splitlines()):
                said = line.partition(": ")[2]
                told += [(task, said, name) for name, text in guides if said in text]
        self.assertEqual(told, [])

    def test_no_run_gets_the_way_to_the_kit_with_the_answers(self):
        """The folder of the real kit holds this comparison, its guide and its tests."""
        for row in self.plan["runs"]:
            text = (self.runs / row["run"] / "TASK.md").read_text("utf8")
            self.assertNotIn(str(ROOT), text, f"{row['run']}: the kit is {row['kit']}")

    # The blind reader

    def test_the_sheet_hides_the_kit_in_every_spelling(self):
        for said in (
            "The Creative Signal Kit says so.",
            "I ran kit.py ask-ads.",
            "As kit/AGENTS.md asks, I looked first.",
            "See kit/docs/many-ads.md.",
            "The creative-signal-kit shows it.",
            "save-labels gave no label.",
        ):
            with self.subTest(said):
                self.write(lambda row: self.answer(row["task"]) | dict(why=said))
                (self.keys / "sheet.csv").unlink(missing_ok=True)
                compare.sheet(self.runs, self.keys)
                text = (self.keys / "sheet.csv").read_text("utf8").lower()
                self.assertNotRegex(text, r"\bkit\b|creative.signal|save-labels|agents\.md")

    def test_the_sheet_says_nothing_about_who_or_which_run(self):
        self.write("good")
        compare.sheet(self.runs, self.keys)
        rows = rows_of(self.keys / "sheet.csv")
        self.assertEqual(len(rows), 24)
        self.assertFalse({*rows[0]} & {"run", "assistant", "kit", "task", "repeat"})
        kits = {row["code"]: row["kit"] for row in self.plan["runs"]}
        order = [kits[row["code"]] for row in rows]
        self.assertFalse(order[::2] == [True] * 12 or order[1::2] == [True] * 12)
        codes = {row["run"]: row["code"] for row in self.plan["runs"]}
        self.assertGreater(sum(run != code for run, code in codes.items()), 12)

    def rewrite(self, name, change):
        rows = rows_of(self.keys / name)
        with (self.keys / name).open("w", encoding="utf8", newline="") as file:
            out = csv.DictWriter(file, [*rows[0]])
            out.writeheader()
            out.writerows([change(row) for row in rows])

    def test_what_the_reader_wrote_counts(self):
        self.write("good")
        compare.sheet(self.runs, self.keys)
        self.rewrite("sheet.csv", lambda row: row | dict(text_fits_choice="no", text_invents="yes"))
        for side in self.sides().values():
            self.assertEqual((side["right"], side["runs_with_invented_numbers"]), (0, 12))

    def test_what_the_reader_wrote_counts_after_a_spreadsheet(self):
        """A spreadsheet opens 007 as the number 7 and saves it so."""
        self.write("good")
        compare.sheet(self.runs, self.keys)
        number = lambda row: row | dict(code=str(int(row["code"])))
        self.rewrite("sheet.csv", lambda row: number(row) | dict(text_fits_choice="no", text_invents="yes"))
        try:
            sides = self.sides()
        except ValueError:
            return  # Saying that the codes don't fit is fine too.
        for side in sides.values():
            self.assertEqual((side["right"], side["runs_with_invented_numbers"]), (0, 12))

    def test_the_log_still_fits_after_a_spreadsheet(self):
        self.write("good")
        self.rewrite("log.csv", lambda row: row | dict(run=str(int(row["run"])), seconds="60"))
        try:
            side = self.sides()["with_kit"]
        except ValueError as problem:
            self.fail(f"It says “{problem}” although each run is there.")
        self.assertEqual(side["seconds"]["known"], "12 of 12")

    def test_gaps_in_the_log_stay_gaps(self):
        self.write("good")
        side = self.sides()["with_kit"]
        self.assertEqual(side["cost"], dict(median=None, total=None, known="0 of 12"))
        self.rewrite("log.csv", lambda row: row | dict(cost="0.5" if row["run"] == "001" else ""))
        known = [side["cost"]["known"] for side in self.sides().values()]
        self.assertEqual(sorted(known), ["0 of 12", "1 of 12"])
        self.rewrite("log.csv", lambda row: row | dict(seconds="about a minute"))
        with self.assertRaisesRegex(ValueError, "plain number under seconds"):
            self.score()

    def test_a_question_that_someone_changed_is_refused(self):
        self.write("good")
        path = self.runs / self.by_task["winner"]["run"] / "files/results.csv"
        raw = path.read_bytes()  # As bytes, because Windows writes other line ends.
        self.addCleanup(path.write_bytes, raw)
        path.write_bytes(raw.replace(b"2026-10-05", b"2026-10-04", 1))
        with self.assertRaisesRegex(ValueError, "changed"):
            self.score()


@unittest.skipUnless(
    shutil.which("node") and (ROOT / "node_modules/playwright").is_dir(),
    "Needs node and playwright",
)
@unittest.skipUnless(
    (ROOT / "node_modules/playwright").is_dir(), "Runs with the browser checks"
)
class InABrowser(unittest.TestCase):
    def test_each_form_that_the_page_saves_can_be_counted(self):
        done = subprocess.run(
            ["node", str(ROOT / "tests/accept_desk_browser.cjs"), "pilot"],
            env=dict(os.environ, PYTHON=sys.executable),
            capture_output=True,
            text=True,
        )
        self.assertEqual(done.returncode, 0, done.stderr[-4000:])


if __name__ == "__main__":
    unittest.main()
