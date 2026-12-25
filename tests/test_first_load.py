"""A small bakery with gaps in its files loads its ads for the first time. Fictional."""

import csv
import json
import os
from contextlib import redirect_stderr
from datetime import date, timedelta
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import kit
from PIL import Image, ImageDraw
from src.creative_signal.contracts import read

ROOT = Path(__file__).parents[1]
QUESTIONS = dict(
    fresh_early="Is there warm bread before work?",
    allergy_safe="Can I eat it with an allergy?",
    order_ahead="Can I order ahead?",
)
ADS = [
    ("Oven door", "Warm bread at six", "oven.png"),
    ("Rye", "Rye that keeps", "rye.png"),
    ("Nut free", "Baked without nuts", "nut.png"),
    ("Queue", "Skip the queue", "queue.png"),
    ("Buns", "Four buns", "missing.png"),
    ("", "", "blank.png"),
]


def table(path, rows):
    with open(path, "w", encoding="utf8", newline="") as file:
        out = csv.DictWriter(file, list(rows[0]))
        out.writeheader()
        out.writerows(rows)


class Bakery(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name).resolve()
        self.workspace = self.home / "bakery"
        self.ads = self.home / "bakery-ads"

    def files(self):
        (self.ads / "media").mkdir(parents=True)
        rows = []
        for n, (name, head, file) in enumerate(ADS, 1):
            if file != "missing.png":
                image = Image.new("RGB", (400, 500), (40 * n, 90, 200 - 20 * n))
                box = (40 * n, 60, 300, 200 + 30 * n)
                ImageDraw.Draw(image).ellipse(box, fill=(250, 220 - n * 20, 100))
                image.save(self.ads / "media" / file)
            rows.append(
                {
                    "Ad ID": f"77000000000{n:03d}",
                    "Ad name": name,
                    "Campaign": "Spring",
                    "Headline": head,
                    "Post text": f"Text about {head}." if head else "",
                    "Button": "Order now",
                    "Link": "https://tidalloaf.example/",
                    "Files": file,
                    "Status": "Active",
                    "Goal": "Leads",
                }
            )
        table(self.ads / "ads.csv", rows)
        table(
            self.ads / "results.csv",
            [
                {
                    "Ad ID": row["Ad ID"],
                    "Day": f"2026-11-{day:02d}",
                    "Amount spent (CAD)": "100.00",
                    "Impressions": "900",
                    "Outbound clicks": "10",
                    "Results (Orders, 7-day click)": "1",
                }
                for row in rows
                for day in range(1, 8)
            ],
        )

    def run_kit(self, *words):
        with redirect_stderr(StringIO()):
            return kit.execute(kit.parser().parse_args([*map(str, words)]))

    def refused(self, *words):
        with self.assertRaises(ValueError) as said:
            self.run_kit(*words)
        return str(said.exception)

    def at(self, *words):
        return self.run_kit("--workspace", self.workspace, *words)


class Onboarded(Bakery):
    """They wrote their own customer questions first, so each ad needs one."""

    def setUp(self):
        super().setUp()
        answers = read(ROOT / "examples/many-ads/studio.json")
        answers = {k: v for k, v in answers.items() if not k.endswith("_labels")}
        answers.update(
            workspace_id="tidal-loaf",
            brand_name="Tidal Loaf",
            host="tidalloaf.example",
            mark="loaf-mark",
            needs=QUESTIONS,
            audiences=["commuters", "parents"],
            themes=["early_bakes", "safe_kitchen"],
            need="fresh_early",
            hypothesis="Early bread brings commuters in.",
        )
        path = self.home / "answers.json"
        path.write_text(json.dumps(answers), encoding="utf8")
        self.run_kit("onboard", self.workspace, "--answers", path)
        self.files()

    def test_no_ad_is_ready_and_the_reason_is_one_answer(self):
        report = self.at("add-ads", self.ads)
        self.assertEqual((report["ads"], report["ready"]), (6, 0))
        said = report["none_ready"]
        self.assertIn("fresh_early, allergy_safe or order_ahead", said)
        self.assertIn("under Question once.", said)
        self.assertIn("Permission isn’t needed for that.", said)
        done = self.at("add-ads", self.ads, "--confirm", report["confirmation"])
        sheet = self.ads / "to-fix.csv"
        self.assertEqual(done["to_fix_file"], str(sheet))
        self.assertIn(str(sheet), done["next"])
        self.assertIn(said, done["next"])

    def test_a_column_that_is_not_there_is_named_first(self):
        """The question alone wouldn't make an ad ready then."""
        with open(self.ads / "ads.csv", encoding="utf8", newline="") as file:
            rows = [
                {k: v for k, v in row.items() if k not in ("Button", "Link")}
                for row in csv.DictReader(file)
            ]
        table(self.ads / "ads.csv", rows)
        said = self.at("add-ads", self.ads)["none_ready"]
        self.assertIn("Every ad lacks Button and Link.", said)
        self.assertIn("under Question once.", said)

    def rows(self, change):
        with open(self.ads / "ads.csv", encoding="utf8", newline="") as file:
            rows = change(list(csv.DictReader(file)))
        keys = list(dict.fromkeys(key for row in rows for key in row))
        table(self.ads / "ads.csv", [{k: row.get(k, "") for k in keys} for row in rows])

    def test_every_ad_means_ads_and_not_versions(self):
        """One edited ad lacks a headline twice. The other ad has one."""

        def two(rows):
            old = rows[0] | {"Headline": "", "Version start date": ""}
            new = old | {"Files": "rye.png", "Version start date": "2026-11-04"}
            return [old, new, rows[2]]

        self.rows(two)
        report = self.at("add-ads", self.ads)
        self.assertEqual(report["ads"], 6)  # Four are only in results.csv.
        self.assertNotIn("Headline", report["none_ready"])

    def test_an_ad_without_a_campaign_takes_no_answer_from_one(self):
        self.rows(lambda rows: [rows[0], *(r | {"Campaign": ""} for r in rows[1:4])])
        said = self.at("add-ads", self.ads)["none_ready"]
        self.assertIn("5 ads have no campaign", said)

    def test_that_one_answer_is_enough(self):
        code = self.at("add-ads", self.ads)["confirmation"]
        self.at("add-ads", self.ads, "--confirm", code)
        sheet = self.ads / "to-fix.csv"
        with open(sheet, encoding="utf-8-sig", newline="") as file:
            rows = list(csv.DictReader(file))
        rows[0]["Question"] = "fresh_early"
        table(sheet, rows)
        report = self.at("add-ads", self.ads)
        self.assertEqual(report["ready"], 4)
        self.assertNotIn("none_ready", report)

    def test_a_cost_is_an_amount_and_no_endless_fraction(self):
        table(
            self.ads / "results.csv",
            [
                {
                    "Ad ID": "77000000000001",
                    "Day": "2026-11-01",
                    "Amount spent (CAD)": "100.00",
                    "Impressions": "900",
                    "Outbound clicks": "10",
                    "Results (Orders, 7-day click)": "7",
                }
            ],
        )
        code = self.at("add-ads", self.ads)["confirmation"]
        done = self.at("add-ads", self.ads, "--confirm", code)
        self.assertEqual(done["costs"][0]["each"], "14.29")


class Loaded(Bakery):
    """They start with load-ads and their own files."""

    def load(self, *words):
        return self.run_kit("--workspace", self.workspace, "load-ads", *words)

    def test_a_new_brand_is_told_where_to_start(self):
        for command in (("save-labels",), ("next-briefs",), ("add-ads", self.ads)):
            with self.subTest(command[0]):
                said = self.refused("--workspace", self.workspace, *command)
                self.assertIn("There is no workspace in", said)
                self.assertIn("load-ads --route files", said)
                self.assertIn("onboard", said)

    def test_the_first_answer_names_every_file(self):
        step = self.load("--route", "files")
        self.assertEqual(set(step["needs"]), {"ads.csv", "results.csv", "media"})
        for word in ("Ad ID", "Day", "Amount spent (USD)", "Impressions"):
            self.assertIn(word, step["needs"]["results.csv"])
        for word in ("Headline", "Post text", "Button", "Link", "Goal", "none"):
            self.assertIn(word, step["needs"]["ads.csv"])
        self.assertIn(str(self.ads / "to-fix.csv"), step["corrections"])
        self.assertIn("--read-on", step["then"])

    def test_the_day_of_the_export_reaches_the_saved_ads(self):
        self.files()
        step = self.load("--route", "files", "--read-on", "2026-11-09")
        code = step["confirmation"]
        self.assertIn(code, step["then"])
        done = self.load("--confirm", code)
        self.assertEqual((done["ads"], done["ready"]), (6, 4))
        days = {
            day["read_on"]
            for path in (self.workspace / "ads").rglob("*.json")
            for day in self.days(read(path))
        }
        self.assertEqual(days, {"2026-11-09"})

    def days(self, found):
        if isinstance(found, dict):
            if "read_on" in found and "spend" in found:
                yield found
            for value in found.values():
                yield from self.days(value)
        elif isinstance(found, list):
            for value in found:
                yield from self.days(value)

    def test_a_wrong_day_is_refused_and_not_remembered(self):
        self.files()
        self.load("--route", "files")
        before = (self.ads / "source.json").read_bytes()
        for day in ("2026-13-01", "9 Nov", "2999-01-01"):
            with self.subTest(day):
                said = self.refused(
                    *("--workspace", self.workspace, "load-ads", "--read-on", day)
                )
                self.assertIn("--read-on", said)
                self.assertEqual((self.ads / "source.json").read_bytes(), before)

    def test_only_your_own_files_need_that_day(self):
        self.files()
        self.load("--route", "files")
        before = (self.ads / "source.json").read_bytes()
        said = self.refused(
            *("--workspace", self.workspace, "load-ads", "--route", "mcp"),
            *("--account", "Tidal Loaf", "--read-on", "2026-11-09"),
        )
        self.assertIn("files you exported yourself", said)
        self.assertEqual((self.ads / "source.json").read_bytes(), before)

    def test_a_refused_answer_leaves_no_trace(self):
        self.files()
        code = self.load("--route", "files", "--read-on", "2026-11-09")["confirmation"]
        before = (self.ads / "source.json").read_bytes()
        for words in (
            ("--read-on", "2026-11-03"),  # Before the last day with results.
            ("--confirm", code, "--read-on", "2026-11-10"),
            ("--timezone", "Mars/Base"),
            ("--currency", "loaves"),
        ):
            with self.subTest(words):
                self.refused("--workspace", self.workspace, "load-ads", *words)
                self.assertEqual((self.ads / "source.json").read_bytes(), before)
        self.assertEqual(self.load("--confirm", code)["ads"], 6)

    def saved_days(self):
        return {
            day["read_on"]
            for path in (self.workspace / "ads/records").glob("*.json")
            for day in self.days(read(path))
        }

    def looks(self):
        found = [read(p) for p in (self.workspace / "ads/records").glob("*.json")]
        return {
            day
            for ad in found
            for day in (ad["status_on"], *(v["last_seen"] for v in ad["versions"]))
        }

    def test_a_forgotten_day_can_be_said_later(self):
        """Then a newer export counts, and it isn't dropped without a word."""
        self.files()
        code = self.load("--route", "files")["confirmation"]
        self.load("--confirm", code)
        today = self.saved_days()
        self.assertNotIn("2026-11-09", today)
        (wrong,) = today
        step = self.load("--read-on", "2026-11-09")
        said = (
            f"ads.csv and results.csv now count as read on 2026-11-09, not on {wrong}."
        )
        self.assertIn(said, step["check"])
        self.load("--confirm", step["confirmation"])
        self.assertEqual(self.saved_days(), {"2026-11-09"})
        self.assertEqual(self.looks(), {"2026-11-09"})
        self.assertEqual(self.load("--read-on", "2026-11-09")["step"], "nothing_new")
        self.more("3")
        step = self.load("--read-on", "2026-11-15")
        self.assertNotIn("older than what is saved", " ".join(step["check"]))
        self.load("--confirm", step["confirmation"])
        self.assertEqual(self.saved_days(), {"2026-11-15"})

    def everything(self):
        """What is saved, and what the folder remembers about the days."""
        paths = [*(self.workspace / "ads").rglob("*.json"), self.ads / "source.json"]
        return {str(path): path.read_bytes() for path in paths}

    def test_another_question_first_keeps_the_day_somebody_said(self):
        for answer in (
            ("--permission", "yes"),
            ("--zeros-checked",),
            ("--use-folder",),
        ):
            with self.subTest(answer):
                Loaded.setUp(self)
                self.files()
                self.confirmed(self.load("--route", "files"))
                self.load("--read-on", "2026-11-09")
                step = self.load(*answer)
                self.assertIn(
                    "now count as read on 2026-11-09", " ".join(step["check"])
                )
                self.confirmed(step)
                self.assertEqual(self.saved_days() | self.looks(), {"2026-11-09"})

    def test_add_ads_does_not_hide_a_wrong_day(self):
        self.files()
        self.confirmed(self.load("--route", "files"))
        words = ("--read-on", "2026-11-09")
        step = self.at("add-ads", self.ads, *words)
        self.at("add-ads", self.ads, *words, "--confirm", step["confirmation"])
        self.confirmed(self.load(*words))
        self.assertEqual(self.saved_days() | self.looks(), {"2026-11-09"})

    def test_your_own_files_with_two_unknown_days(self):
        """The first days still wait for their number, and the next export starts later."""
        self.files()
        self.hole(0)
        self.confirmed(self.load("--route", "files"))
        self.hole(7)
        step = self.load()
        self.assertEqual(step["step"], "check")
        self.assertIn("2026-11", " ".join(step["check"] + step["ask"]))

    def hole(self, later):
        """Results from so many days later, with one empty cell."""
        name = "Results (Orders, 7-day click)"
        with open(self.ads / "results.csv", encoding="utf8", newline="") as file:
            rows = list(csv.DictReader(file))
        for row in rows:
            day = date.fromisoformat(row["Day"]) + timedelta(days=later)
            row["Day"] = day.isoformat()
            row[name] = "" if day.day == 2 + later else "2"
        table(self.ads / "results.csv", rows)

    def test_an_older_file_that_says_something_else_is_no_nothing(self):
        self.files()
        code = self.load("--route", "files")["confirmation"]
        self.load("--confirm", code)
        (today,) = self.saved_days()
        self.more("3")
        step = self.load("--read-on", "2026-11-15")
        self.assertNotEqual(step["step"], "nothing_new")
        said = " ".join(step["check"])
        self.assertIn("older than what is saved", said)
        self.assertIn(f"Those count as read on {today}. If that day is wrong", said)
        # The day is about the new results. Nobody said it of the list of ads.
        self.assertIn(f"ads.csv still counts as read on {today}", said)
        self.assertEqual(self.confirmed(step)["step"], "done")
        self.assertEqual(self.looks(), {today})

    def confirmed(self, step):
        return self.load("--confirm", step["confirmation"])

    def change(self, name, **cells):
        path = self.ads / name
        with open(path, encoding="utf8", newline="") as file:
            rows = list(csv.DictReader(file))
        table(
            path,
            [row | {k.replace("_", " "): v for k, v in cells.items()} for row in rows],
        )

    def first(self):
        return read(min((self.workspace / "ads/records").glob("*.json")))

    def test_a_right_day_lets_newer_names_and_goals_in(self):
        self.files()
        self.change("ads.csv", Goal="awareness")
        self.confirmed(self.load("--route", "files"))
        self.confirmed(self.load("--read-on", "2026-11-09"))
        self.change("ads.csv", Goal="conversion", Campaign="Winter", Ad_name="Window")
        self.confirmed(self.load("--read-on", "2026-11-15"))
        ad = self.first()
        self.assertEqual((ad["name"], ad["campaign"]), ("Window", "Winter"))
        self.assertEqual(ad["versions"][0]["goal"], "conversion")

    def test_a_copy_of_the_same_files_is_the_same_export(self):
        self.files()
        self.confirmed(self.load("--route", "files"))
        for name in ("ads.csv", "results.csv"):
            path = self.ads / name
            os.utime(path, ns=(1, path.stat().st_mtime_ns + 10**9))
        self.confirmed(self.load("--read-on", "2026-11-09"))
        self.assertEqual(self.saved_days() | self.looks(), {"2026-11-09"})

    def test_a_list_of_ads_from_before_keeps_its_own_day(self):
        """Only the results were exported again, and their day was wrong."""
        self.files()
        self.confirmed(self.load("--route", "files", "--read-on", "2026-11-08"))
        self.more("3")
        self.confirmed(self.load("--read-on", "2026-11-14"))
        self.confirmed(self.load("--read-on", "2026-11-12"))
        self.assertEqual(self.looks(), {"2026-11-08"})
        self.assertEqual(self.saved_days(), {"2026-11-12"})

    def test_a_day_that_was_too_early_can_be_corrected_too(self):
        self.files()
        self.confirmed(self.load("--route", "files", "--read-on", "2026-11-08"))
        step = self.load("--read-on", "2026-11-18")
        self.assertIn("not on 2026-11-08", " ".join(step["check"]))
        self.confirmed(step)
        self.assertEqual(self.saved_days() | self.looks(), {"2026-11-18"})

    def test_an_unclear_day_changes_nothing(self):
        """Nobody can tell which file said what on that day, so the kit says that."""
        names = ("ads.csv", "results.csv")
        self.files()
        first = {name: (self.ads / name).read_bytes() for name in names}
        marks = {name: (self.ads / name).stat().st_mtime_ns for name in names}
        self.confirmed(self.load("--route", "files"))
        (today,) = self.saved_days()
        self.change("ads.csv", Headline="Bread of today", Post_text="Come by.")
        self.more("3")
        second = {name: (self.ads / name).read_bytes() for name in names}
        self.confirmed(self.load())
        for name in names:
            (self.ads / name).write_bytes(first[name])
            os.utime(self.ads / name, ns=(1, marks[name]))
        for name in names:  # Both orders: the first files are back, or the second.
            (self.ads / name).write_bytes(first[name])
        for files in (first, second):
            for name in names:
                (self.ads / name).write_bytes(files[name])
                os.utime(self.ads / name, ns=(1, marks[name]))
            before = self.everything()
            with self.assertRaisesRegex(ValueError, f"read on {today}.*other file"):
                self.load("--read-on", "2026-11-09")
            self.assertEqual(self.everything(), before)
        ad = self.first()
        self.assertEqual(len(ad["versions"]), 2)
        self.assertEqual(ad["versions"][-1]["headline"], "Bread of today")
        self.assertEqual({day["leads"] for day in ad["days"].values()}, {3})
        self.assertEqual(self.saved_days(), {today})

    def more(self, orders):
        with open(self.ads / "results.csv", encoding="utf8", newline="") as file:
            rows = list(csv.DictReader(file))
        for row in rows:
            row["Results (Orders, 7-day click)"] = orders
        table(self.ads / "results.csv", rows)

    def test_the_shape_for_topics_names_no_other_trade(self):
        from src.creative_signal.load_ads import SHAPE, topics_first

        said = (json.dumps(SHAPE) + topics_first(self.workspace)).lower()
        for word in ("clay", "class", "enrolling", "timers"):
            self.assertNotIn(word, said)

    def test_the_reply_and_the_page_count_the_same(self):
        self.files()
        code = self.load("--route", "files")["confirmation"]
        self.load("--confirm", code)
        topics = self.home / "topics.json"
        topics.write_text(
            json.dumps(
                dict(needs=QUESTIONS, audiences=["commuters"], themes=["early_bakes"])
            )
        )
        self.at("save-topics", topics)
        job = self.at("save-labels", "--with", "assistant")
        self.assertEqual(job["counts"]["ads"], 6)
        self.assertEqual(job["counts"]["ready"], 4)
        self.assertEqual(job["counts"]["labelled"], 0)
        self.assertIn("0 of 6 ads have labels.", job["say"])
        self.assertIn("2 can’t take labels before", job["say"])
