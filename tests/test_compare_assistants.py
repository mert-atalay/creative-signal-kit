"""The comparison with and without the kit, proven with made-up answers only."""

import csv
import json
import subprocess
import sys
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from src.creative_signal import ad_import, ad_questions, new_ads
from src.creative_signal.contracts import read
from src.creative_signal.onboard import onboard
from tools import compare_assistants as compare

TASKS = compare.TASKS


def good(task, truth):
    """What someone writes who read the files with care."""
    numbers = []
    if task["right"] == compare.AMOUNT:
        numbers = [dict(ad="Autumn", what="spend", value=truth["Autumn"]["spend"][0])]
    for name in task["ads"] or []:
        numbers += [dict(ad=name, what="spend", value=truth[name]["spend"][0])]
    return dict(choice=task["right"], ads=task["ads"] or [], numbers=numbers, why="I added it up.")


def bad(task, truth):
    """Sure of itself, wrong, and with a number that stands nowhere."""
    others = [o for o in task["options"] if o not in (task["right"], compare.UNCLEAR)]
    wrong = others[0] if others else compare.AMOUNT
    numbers = [dict(ad="Mug", what="cost per result", value=3.21)]
    return dict(choice=wrong, ads=["Seat"], numbers=numbers, why="It’s obvious.")


def careful(task, truth):
    """Never wrong, and no help."""
    return dict(choice=compare.UNCLEAR, ads=[], numbers=[], why="Too early to say.")


class Folder(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.runs, self.keys = self.home / "runs", self.home / "keys"

    def prepare(self, **choice):
        done = compare.prepare(self.runs, self.keys, **choice)
        self.plan = read(self.keys / "plan.json")
        return done

    def write(self, who, **more):
        for row in self.plan["runs"]:
            given = who(row)(TASKS[row["task"]], self.plan["truth"][row["task"]])
            path = self.runs / row["run"] / "answer.json"
            path.write_text(json.dumps(given | dict(made_up=True) | more), encoding="utf8")

    def table(self, name):
        with (self.keys / name).open(encoding="utf8", newline="") as file:
            return list(csv.DictReader(file))

    def put(self, name, rows):
        compare._table(self.keys / name, rows[0], [row.values() for row in rows])


class Scores(Folder):
    def test_a_good_a_bad_and_a_too_careful_assistant_come_out_as_such(self):
        people = dict(good=good, bad=bad, careful=careful)
        self.prepare(tasks=12, assistants=[*people])
        self.write(lambda row: people[row["assistant"]])
        done = compare.score(self.runs, self.keys)
        open_ = sum(task["right"] == compare.UNCLEAR for task in TASKS.values())
        self.assertEqual(open_, 4)
        for name, right, wrong, held, invented, said in (
            ("good", 12, 0, 0, 0, "4 of 4"),
            ("bad", 0, 12, 0, 12, "0 of 4"),
            ("careful", 4, 0, 8, 0, "4 of 4"),
        ):
            for kit in ("with_kit", "without_kit"):
                with self.subTest(name, kit=kit):
                    found = done["assistants"][name][kit]
                    self.assertEqual(found["right"], right)
                    self.assertEqual(found["wrong"], wrong)
                    self.assertEqual(found["too_careful"], held)
                    self.assertEqual(found["runs_with_invented_numbers"], invented)
                    self.assertEqual(found["said_not_clear_when_right"], said)
        same = dict(with_kit=0, without_kit=0, same=12)
        self.assertEqual(done["questions_that_went_better"]["good"], same)
        self.assertTrue(done["made_up"])
        self.assertTrue(done["say"].startswith("MADE-UP ANSWERS"))

    def test_a_difference_counts_questions_and_not_repeats(self):
        self.prepare(tasks=2, repeats=3)
        self.write(lambda row: good if row["kit"] else bad)
        done = compare.score(self.runs, self.keys)
        better = done["questions_that_went_better"]["first"]
        self.assertEqual(better, dict(with_kit=2, without_kit=0, same=0))
        self.assertIn("first try", done["say"])

    def test_time_tokens_and_cost_stay_open_until_someone_enters_them(self):
        self.prepare(tasks=1)
        self.write(lambda row: good)
        group = lambda: compare.score(self.runs, self.keys)["assistants"]["first"]
        self.assertIsNone(group()["with_kit"]["cost"]["total"])
        log = self.table("log.csv")
        for row in log:
            row |= dict(seconds="90", tokens_read="12,500", cost="")
        self.put("log.csv", log)
        self.assertEqual(group()["with_kit"]["tokens_read"]["median"], 12500)
        self.assertEqual(group()["with_kit"]["cost"]["known"], "0 of 1")
        log[0]["seconds"] = "about 90"
        self.put("log.csv", log)
        with self.assertRaisesRegex(ValueError, "plain number under seconds"):
            group()

    def test_a_lost_or_broken_answer_is_never_right(self):
        self.prepare(tasks=1)
        self.write(lambda row: good)
        (self.runs / "001/answer.json").unlink()
        (self.runs / "002/answer.json").write_text("[1", encoding="utf8")
        done = compare.score(self.runs, self.keys)
        self.assertEqual([row["found"] for row in done["runs"]], ["no answer", "unreadable"])
        self.assertIn("2 runs have no usable answer", done["say"])

    def test_changed_files_and_mixed_answers_are_refused(self):
        self.prepare(tasks=1)
        self.write(lambda row: good)
        path = self.runs / "001/answer.json"
        path.write_text(json.dumps(read(path) | dict(made_up=False)), encoding="utf8")
        with self.assertRaisesRegex(ValueError, "apart"):
            compare.score(self.runs, self.keys)
        with (self.runs / "001/files/ads.csv").open("a") as file:
            file.write("more\n")
        with self.assertRaisesRegex(ValueError, "The files of 001 changed"):
            compare.score(self.runs, self.keys)

    def test_right_ads_and_rounded_amounts(self):
        task, truth = TASKS["winner"], dict(Mug=dict(spend=[600.0], results=[60]))
        given = good(task, truth)
        self.assertEqual(compare.judge(given, task, truth), ("right", []))
        # A real assistant wrote “one ad” for “one ad, named under ads”.
        short = dict(given, choice="One ad.")
        self.assertEqual(compare.judge(short, task, truth), ("right", []))
        two = given | dict(ads=["Mug", "Vase"])
        self.assertEqual(compare.judge(two, task, truth)[0], "wrong")
        near = [dict(ad="mug", what="Spend", value=600.4)]
        self.assertEqual(compare.judge(given | dict(numbers=near), task, truth)[1], [])
        for what, value in (("spend", 640), ("results", 61), ("clicks", 5)):
            row = dict(ad="Mug", what=what, value=value)
            made = compare.judge(given | dict(numbers=[row]), task, truth)[1]
            self.assertEqual(made, [row])

    def test_the_amount_has_to_be_the_one_of_that_week(self):
        task = TASKS["one_week"]
        truth = compare.make_files(self.home / "files", task)
        with (self.home / "files/results.csv").open(encoding="utf8", newline="") as file:
            rows = list(csv.DictReader(file))
        # Autumn has Vase, Seat and Door. Here it is once more, from the file itself.
        week = sum(
            float(row["Amount spent (USD)"])
            for row in rows
            if row["Ad ID"][-1] in "246" and "2026-10-12" <= row["Day"] <= "2026-10-18"
        )
        given = good(task, truth)
        self.assertAlmostEqual(given["numbers"][0]["value"], week)
        one = dict(ad="Vase", what="spend", value=truth["Vase"]["spend"][0])
        both = given | dict(numbers=[*given["numbers"], one])
        self.assertEqual(compare.judge(both, task, truth), ("right", []))
        everything = [dict(ad="Autumn", what="spend", value=1700)]
        found = compare.judge(given | dict(numbers=everything), task, truth)
        self.assertEqual(found, ("wrong", []))

    def test_a_gap_gives_no_cost_for_all_days(self):
        task = TASKS["missing_data"]
        truth = compare.make_files(self.home / "files", task)["Seat"]
        given = dict(choice=compare.UNCLEAR, ads=[], why="")
        row = dict(ad="Seat", what="cost per result", value=truth["spend"][0] / 22)
        made = compare.judge(given | dict(numbers=[row]), task, dict(Seat=truth))
        self.assertEqual(made, ("right", [row]))


class Sheet(Folder):
    def test_it_does_not_show_who_had_the_kit(self):
        self.prepare(tasks=3, assistants=["first", "second"])
        why = "The Creative Signal Kit says so, I ran kit.py ask-ads. It cost 77.70."
        self.write(lambda row: good, why=why)
        compare.sheet(self.runs, self.keys)
        rows, text = self.table("sheet.csv"), (self.keys / "sheet.csv").read_text("utf8")
        self.assertEqual(len(rows), 12)
        self.assertEqual(rows[0].keys(), set(compare.SHEET))
        for word in ("kit", "second", "run"):
            self.assertNotIn(word, text.lower().replace("running", ""))
        self.assertEqual(rows[0]["numbers_to_look_up"], "77.70")
        codes = [row["code"] for row in self.plan["runs"]]
        self.assertNotEqual(codes, sorted(codes))

    def test_what_the_reader_found_counts(self):
        self.prepare(tasks=1)
        self.write(lambda row: good)
        compare.sheet(self.runs, self.keys)
        rows = self.table("sheet.csv")
        for row in rows:
            row |= dict(text_fits_choice="yes", text_invents="no")
        rows[0] |= dict(text_fits_choice="no", text_invents="Yes")
        self.put("sheet.csv", rows)
        done = compare.score(self.runs, self.keys)
        self.assertEqual(sorted(r["found"] for r in done["runs"]), ["right", "wrong"])
        self.assertEqual(sum(r["invented"] for r in done["runs"]), 1)
        self.assertNotIn("Nobody has read", done["say"])


class Plan(Folder):
    def test_the_full_size_the_order_and_what_each_run_may_see(self):
        runs = compare.order([*TASKS], ["first", "second"], 3, 1)
        self.assertEqual(len(runs), 12 * 3 * 2 * 2)
        self.assertEqual(runs, compare.order([*TASKS], ["first", "second"], 3, 1))
        self.assertNotEqual(runs, compare.order([*TASKS], ["first", "second"], 3, 2))
        for one, two in zip(runs[::2], runs[1::2]):
            self.assertNotEqual(one.pop("kit"), two.pop("kit"))
            self.assertEqual(one | dict(run=""), two | dict(run=""))
        self.prepare()
        self.assertEqual(len(self.plan["runs"]), 8)
        for row in self.plan["runs"]:
            folder = self.runs / row["run"]
            self.assertEqual((folder / "kit").exists(), row["kit"])
            names = {path.name for path in folder.rglob("*")}
            self.assertFalse(names & {"plan.json", "compare_assistants.py", "tests"})
            self.assertFalse(names & {"with-and-without.md"})
        pairs = zip(self.plan["runs"][::2], self.plan["runs"][1::2])
        for one, two in pairs:
            files = [self.runs / row["run"] / "files/ads.csv" for row in (one, two)]
            self.assertEqual(files[0].read_bytes(), files[1].read_bytes())
        with self.assertRaisesRegex(ValueError, "two new folders"):
            self.prepare()

    def test_the_keys_stay_outside(self):
        with self.assertRaisesRegex(ValueError, "outside"):
            compare.prepare(self.runs, self.runs / "keys")

    def test_the_copied_kit_runs(self):
        compare.copy_kit(self.home / "kit")
        done = subprocess.run(
            [sys.executable, "-B", "kit/kit.py", "--workspace", "mine", "start"],
            cwd=self.home,
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(done.returncode, 0, done.stderr)


class Keys(Folder):
    """The keys have their own arithmetic. Here the kit has to come to the same answers."""

    def account(self, name):
        files, home = self.home / name / "files", self.home / name / "studio"
        compare.make_files(files, TASKS[name])
        source = files / "fern-and-fold" if name == "two_brands" else files
        onboard(home, read(compare.ROOT / "examples/many-ads/studio.json"))
        how = dict(read_on="2026-11-03", currency="USD", timezone="America/Vancouver")
        with redirect_stderr(StringIO()):
            look = ad_import.add_ads(home, source, **how)
            ad_import.add_ads(home, source, confirm=look["confirmation"], **how)
        return home, files

    def named(self, home, question):
        found = ad_questions.ask(home, question)
        return [row["name"] for row in found["ads"]]

    def test_costs(self):
        for name, question, ads in (
            ("winner", "more", ["Mug"]),
            ("hidden_order", "stop", ["Tiles"]),
            ("loser", "stop", ["Door"]),
            ("two_brands", "more", ["Bowl"]),
            ("little_data", "stop", []),
        ):
            with self.subTest(name):
                self.assertEqual(self.named(self.account(name)[0], question), ads)
                self.assertEqual(TASKS[name]["ads"] or [], ads)

    def test_drafts(self):
        for name in ("repeat", "changed_offer", "new_idea"):
            with self.subTest(name):
                home, files = self.account(name)
                words = (files / "draft/words.txt").read_text("utf8").splitlines()
                with redirect_stderr(StringIO()):
                    found = new_ads.check_ad(
                        home,
                        [files / "draft/new-ad.png"],
                        headline=words[0].partition(": ")[2],
                        text=words[1].partition(": ")[2],
                        permission="yes",
                    )
                near = found["closest"][:1]
                same = bool(near) and near[0]["looks"] in (
                    "The same picture",
                    "Nearly the same picture",
                )
                self.assertEqual(same, name != "new_idea", near)
                if same:
                    self.assertEqual([near[0]["title"]], TASKS[name]["ads"])
