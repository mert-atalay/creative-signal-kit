"""Independent checks of a brief's frozen plan, its days and its result. All fictional.

They were written from the specification by somebody who didn't write the code. The
chances come from a count by hand in this file and never from the kit's own function.
"""

import atexit
import base64
import json
import shutil
import subprocess
import sys
from copy import copy
from datetime import date, timedelta
from decimal import Decimal, localcontext
from fractions import Fraction
from functools import cache
from math import comb, exp, lgamma, log
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import ads_folder as made
import kit
import test_next_briefs as fixtures
from src.creative_signal import brief_finish, brief_results, evidence_context
from src.creative_signal import learning, result_writer, studio_run
from src.creative_signal.benchmark import digest
from test_ad_groups import ad, day

CASES = Path(__file__).parent / "cases"
TOOL = Path(kit.__file__).resolve().parent / "tools" / "brief_result.py"
LEADS = "Website leads, 7-day click"
FIRST = date(2026, 10, 17)  # The first day after the choice.
SETTLED = "2026-11-21"  # Every late result is in by then.
LAST_IMPORT = "2026-11-28"
OTHER_PLACE = "hillside"
REASONS = ("how_it_works", "objection", "comparison", "benefit", "proof")


# The count by hand. An ad starts as an ordinary one with 8 results, so its rate is a
# gamma variable with the shape 8 + results. The rate of the others is one with their
# results as its shape. The chance is where their ratio lies, added up exactly.


def beats(paid, results, spend, count, times=1):
    """The chance that the ad costs less than `times` what the others cost."""
    paid, spend, times = Fraction(paid), Fraction(spend), Fraction(times)
    shape, money = 8 + results, paid + 8 * spend / count
    share = times * spend / (money + times * spend)
    up, down, tries = share.numerator, share.denominator, shape + count - 1
    # Of all results so far, the others need to have at least as many as they do.
    some = sum(
        comb(tries, n) * up ** (tries - n) * (down - up) ** n for n in range(shape)
    )
    return Fraction(some, down**tries)


def meets(paid, results, goal, times=1):
    """The same for a goal, which is a fixed cost."""
    due = (Fraction(paid) / Fraction(goal) + 8) / Fraction(times)
    with localcontext(prec=60):
        mean = Decimal(due.numerator) / due.denominator
        term = total = Decimal(1)
        for n in range(1, 8 + results):
            term *= mean / n
            total += term
        return Fraction(total * (-mean).exp())


def by_hand(paid, results, behind=None, goal=None):
    """Worked, missed or inconclusive, straight from the written rule."""
    paid, sure = Fraction(paid), Fraction(9, 10)
    if goal:
        limit, dear = Fraction(goal), Fraction(goal) * Fraction(6, 5)
        good = lambda: meets(paid, results, goal, Fraction(6, 5)) >= sure
        bad = lambda: 1 - meets(paid, results, goal) >= sure
    else:
        each = Fraction(behind["spend"]) / behind["results"]
        limit, dear = each * Fraction(4, 5), each * Fraction(6, 5)
        chance = lambda: beats(paid, results, behind["spend"], behind["results"])
        good, bad = (lambda: chance() >= sure), (lambda: 1 - chance() >= sure)
    if results and paid / results <= limit:
        return "worked" if good() else "inconclusive"
    if not results or paid / results >= dear:
        return "missed" if bad() else "inconclusive"
    return "inconclusive"


def borders(spend, behind=None, goal=None, most=120):
    """From how many results on it's clearly good, and up to how many clearly bad."""
    found = [by_hand(spend, n, behind, goal) for n in range(most)]
    good = found.index("worked") if "worked" in found else None
    bad = max((n for n, word in enumerate(found) if word == "missed"), default=None)
    return good, bad


class CountByHand(TestCase):
    """The count in this file has to be right before it can judge anything."""

    def test_it_agrees_with_the_written_examples(self):
        for case in json.loads((CASES / "clear_results.json").read_text("utf8"))["briefs"]:
            target = case["target"]
            if case["want"] == "too_early":
                continue
            with self.subTest(spend=case["spend"], results=case["results"]):
                self.assertEqual(
                    by_hand(
                        case["spend"],
                        case["results"],
                        target.get("behind"),
                        target.get("good_cost"),
                    ),
                    case["want"],
                )

    def test_it_agrees_with_the_area_under_two_gamma_curves(self):
        """Another way to the same number: cut the curve of the others into thin slices."""
        paid, results, spend, count = 84, 15, 497, 70
        shape, money = 8 + results, paid + 8 * spend / count
        top, steps = 3 * count / spend, 6000
        width = top / steps
        area = 0.0
        for n in range(1, steps):
            rate = n * width
            curve = exp(count * log(spend * rate) - spend * rate - lgamma(count)) / rate
            mean = money * rate  # The ad's own rate is above this one.
            above = sum(exp(k * log(mean) - mean - lgamma(k + 1)) for k in range(shape))
            area += curve * above * width
        self.assertAlmostEqual(area, float(beats(paid, results, spend, count)), 6)


@cache
def start(two_places):
    """Two labelled ads with two weeks of results. It's made once, and each test copies it."""
    case = fixtures.Briefs()
    with patch("src.creative_signal.ad_import._today", return_value="2026-10-15"):
        case.setUp()
        atexit.register(case.doCleanups)
        if two_places:
            path = case.workspace / "brand.json"
            brand = json.loads(path.read_text("utf8"))
            brand["locations"][OTHER_PLACE] = brand["locations"]["harbour"]
            path.write_text(json.dumps(brand), encoding="utf8")
            here, there = dict(Market="harbour"), dict(Market=OTHER_PLACE)
            ads = [made.ad(1, **here), made.ad(2, **here), made.ad(3, **there)]
            made.write(case.ads, ads)
        case.with_results()
        case.tag()
    return case


class Account(TestCase):
    """Two ads that ran before the choice. Later ones come with `ran`. It has no tests."""

    two_places = False  # With a second place, each ad has to say where it runs.

    def setUp(self):
        self.case = copy(start(self.two_places))
        home = Path(self.enterContext(TemporaryDirectory())) / "home"
        shutil.copytree(self.case.home, home)
        self.case.home, self.case.ads = home, home / "my-ads"
        self.workspace = self.case.workspace = home / "brand"
        self.history = self.workspace / "ads/brief-results.jsonl"
        self.kit = self.case.run_kit

    def ad(self, n, place="harbour"):
        return made.ad(n, **(dict(Market=place) if self.two_places else {}))

    def idea(self, n, **changes):
        """Each idea has its own promise. Its reason is the same unless told otherwise."""
        return self.case.brief(
            **dict(
                title=f"Idea {n}",
                message=f"Promise number {n}.",
                show=f"Picture number {n}.",
                evidence="research",
                judge_by="result",
                format="static",
            )
            | changes
        )

    def begin(self, *briefs, on="2026-10-16", choose=True):
        """Save the briefs and choose them, on a day before their ads run."""
        with patch("src.creative_signal.ad_briefs._today", return_value=on):
            names = self.case.save(*(briefs or [self.idea(1)]))["added"]
            if choose:
                return self.kit("next-briefs", "--choose", *names)["result_targets"]

    def ran(self, counts, on=SETTLED, spend="10.50", place="harbour"):
        """Import the days of some ads. A number stands for 10 days with so many results.

        The kit numbers ads in the order they come, so the first new one is ad 3.
        """
        rows = []
        for n, some in counts.items():
            some = [some] * 10 if isinstance(some, int) else some
            paid = spend.get(n, "10.50") if isinstance(spend, dict) else spend
            paid = [paid] * len(some) if isinstance(paid, str) else paid
            for k, (count, money) in enumerate(zip(some, paid, strict=True)):
                if count is None:
                    continue  # No row at all for this day.
                seen = 0 if money in ("0", "0.00") else 1000
                day = (FIRST + timedelta(k)).isoformat()
                rows.append([made.ad_id(n), day, money, seen, seen // 50, count])
        before = [self.ad(1), self.ad(2)]
        if self.two_places:
            before.append(self.ad(3, OTHER_PLACE))
        self.bring([*before, *(self.ad(n, place) for n in counts)], rows, on)

    def bring(self, ads, rows, on=SETTLED):
        """Import these ads and these days, each with its number of results at the end."""
        made.write(self.case.ads, ads)
        head = (*made.RESULTS, f"Results ({LEADS})")
        made.table(self.case.ads / "results.csv", head, rows)
        self.case.confirm("--read-on", on)

    def see(self, brief="brief-001", ad=None, *days, **options):
        return brief_results.result(self.workspace, brief, ad, *days, **options)

    def save(self, brief="brief-001", ad="ad-003-v1", *days, **options):
        code = self.see(brief, ad, *days, **options)["preview_code"]
        return self.see(brief, ad, *days, confirm=True, preview_code=code, **options)

    def withdraw(self, brief="brief-001", reason="This was the wrong ad"):
        code = brief_results.withdraw(self.workspace, brief, reason)["preview_code"]
        return brief_results.withdraw(
            self.workspace, brief, reason, confirm=True, preview_code=code
        )

    def learned(self):
        return {row["brief"]: row for row in self.kit("next-briefs")["what_we_learned"]}

    def shown(self):
        """The briefs as the page has them, by name."""
        return {brief["id"]: brief for brief in self.case.data()["briefs"]}

    def saved(self):
        text = (self.workspace / "ads/briefs.json").read_text("utf8")
        return {brief["id"]: brief for brief in json.loads(text)["briefs"]}

    def rewrite(self, name, change):
        """Change a saved brief as another version of the kit would have written it."""
        path = self.workspace / "ads/briefs.json"
        data = json.loads(path.read_text("utf8"))
        change(next(brief for brief in data["briefs"] if brief["id"] == name))
        path.write_text(json.dumps(data), encoding="utf8")

    def command(self, *words, fails=False):
        """The command as an assistant runs it. It may never end with a traceback."""
        done = subprocess.run(
            [sys.executable, "-B", str(TOOL), "--workspace", str(self.workspace), *words],
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertNotIn("Traceback", done.stderr)
        self.assertEqual(done.returncode != 0, fails, done.stderr + done.stdout[:300])
        return done.stderr if fails else json.loads(done.stdout)


def others(count):
    """So many ads, each with 100 results for 2000.00. A result costs 20.00."""
    return [ad(n, [day("2000.00", 5000, 100, 100)]) for n in range(1, count + 1)]


def spread(results, days=8):
    """So many results over so many days."""
    return [results // days + (n < results % days) for n in range(days)]


def old_line(brief):
    """What version 1.7.0 wrote: a line without the two new parts."""
    for key in ("clear", "behind"):
        brief["finish"].pop(key, None)


def old_plan(brief):
    for key in ("sure", "behind", "wait"):
        brief["result_plan"]["target"].pop(key, None)


class Line(TestCase):
    def line(self, ads, **settings):
        from src.creative_signal import ad_status
        from test_brief_finish import brief

        rule = ad_status.rule(ads, dict(currency="USD") | settings, 0)
        return brief_finish.line(brief(judge_by="result"), ads, rule)

    def test_the_written_example(self):
        """The others have 300 results for 6000.00. The new ad gets 200.00."""
        found = self.line(others(3))
        self.assertEqual(
            found["clear"],
            "At USD 200.00, 17 results or more are clearly good, 5 or fewer clearly bad.",
        )
        self.assertEqual(Decimal(found["behind"]["spend"]), 6000)
        self.assertEqual(found["behind"]["results"], 300)

    def test_the_older_parts_of_the_line_keep_every_letter(self):
        found = self.line(others(3))
        self.assertEqual(
            [found[key] for key in ("after", "good", "weak")],
            [
                "At least 8 days and USD 200.00 of spend, about what 10 results cost.",
                "USD 16.00 or less. Your average is USD 20.00.",
                "USD 24.00 or more, or no result.",
            ],
        )

    def test_a_goal_needs_no_other_ads(self):
        found = self.line(
            others(2),
            goal="30",
            minimum="300",
        )
        self.assertNotIn("behind", found)
        good, bad = borders("300", goal="30")
        self.assertEqual((good, bad), (13, 5))
        self.assertIn(f"{good} results or more are clearly good", found["clear"])
        self.assertIn(f"{bad} or fewer clearly bad", found["clear"])

    def test_the_numbers_match_a_count_by_hand(self):
        """Many and few results behind it, much and little spend, and tiny amounts."""
        for spend, others, count in (
            ("200.00", "6000.00", 300),
            ("72.00", "497.00", 70),
            ("72.00", "350.00", 14),
            ("50.00", "20.00", 1),
            ("1.00", "6000.00", 300),
            ("0.01", "6000.00", 300),
            ("900.00", "6000.00", 300),
            ("0.05", "6.00", 1000),
            ("33.33", "99.999999", 7),
        ):
            behind = dict(spend=others, results=count)
            with self.subTest(**behind, at=spend):
                self.assertEqual(
                    brief_finish.clear_at(spend, behind, None), borders(spend, behind)
                )
        for spend, goal in (("300", "30"), ("5", "30"), ("0.01", "30"), ("1500", "30")):
            with self.subTest(goal=goal, at=spend):
                self.assertEqual(
                    brief_finish.clear_at(spend, None, goal), borders(spend, goal=goal)
                )

    def test_a_very_small_minimum_cannot_show_a_bad_ad(self):
        """No result for a few cents says nothing. So the line may not call it bad."""
        ads = others(3)
        found = self.line(ads, minimum="0.50")
        good, bad = borders("0.50", found["behind"])
        self.assertIsNone(bad)
        self.assertIn(f"{good} results or more are clearly good", found["clear"])
        self.assertIn("even no result isn’t clearly bad", found["clear"])


class Plan(Account):
    def test_it_freezes_what_the_line_says(self):
        target = self.begin()["brief-001"]
        finish = self.saved()["brief-001"]["finish"]
        self.assertEqual(target["sure"], 90)
        self.assertEqual(target["behind"], finish["behind"])
        self.assertEqual(Decimal(target["behind"]["spend"]), 497)
        self.assertEqual(target["behind"]["results"], 70)
        self.assertEqual(target["wait"], 7)
        good, bad = borders(target["minimum"], target["behind"])
        self.assertIn(f" {good} results or more are clearly good", finish["clear"])
        self.assertIn(f" {bad} or fewer clearly bad", finish["clear"])
        self.assertIn(finish["clear"], self.case.page())

    def test_the_wait_comes_from_the_attribution_setting(self):
        for rule, days in (
            ("1-day click", 1),
            ("7-day click or 1-day view", 7),
            ("28-day click", 28),
            ("all conversions", 28),
        ):
            with self.subTest(rule=rule):
                self.assertEqual(self.waits(rule), days)

    def waits(self, rule):
        case = Account()
        case.setUp()
        self.addCleanup(case.doCleanups)
        head = (*made.RESULTS, f"Results (Website leads, {rule})")
        rows = [[*row, 4] for row in made.days(1, 14)]
        rows += [[*row, 1] for row in made.days(2, 14, spend="20.00")]
        made.table(case.case.ads / "results.csv", head, rows)
        case.case.confirm("--read-on", "2026-10-15")
        return case.begin()["brief-001"]["wait"]

    def test_a_goal_leaves_out_the_other_ads(self):
        self.kit("good-cost", "6")
        target = self.begin()["brief-001"]
        self.assertNotIn("behind", target)
        self.assertEqual((target["sure"], Decimal(target["good_cost"])), (90, 6))
        for results in range(8, 31):
            self.assertEqual(
                brief_results._outcome(target, Decimal("84.00"), results),
                by_hand("84.00", results, goal="6"),
                results,
            )

    def test_every_written_case_from_the_import_to_the_answer(self):
        """The cases in the file, for a new plan and for one from before."""
        cases = json.loads((CASES / "clear_results.json").read_text("utf8"))["briefs"]
        self.begin()
        plan = self.saved()["brief-001"]["result_plan"]["target"]
        self.ran_all(cases)
        for n, case in enumerate(cases, 3):
            ad = f"ad-{n:03d}-v1"
            keys = ("good_cost", "amount", "weak", "minimum", "behind")
            target = {**plan, "good_cost": None, "behind": None} | {
                key: case["target"][key] for key in keys if key in case["target"]
            }
            target = {k: v for k, v in target.items() if k != "behind" or v}
            with self.subTest(ad=ad, spend=case["spend"], results=case["results"]):
                put = lambda brief: brief["result_plan"].update(target=dict(target))
                self.rewrite("brief-001", put)
                new = self.see("brief-001", ad)
                self.assertEqual(new["outcome"], case["want"])
                self.assertEqual(new["clear"], case["want"] in ("worked", "missed"))
                self.rewrite("brief-001", old_plan)
                last = str(FIRST + timedelta(case["active_days"] - 1))
                old = self.see("brief-001", ad, str(FIRST), last)
                self.assertEqual(old["outcome"], case["today"])
                sure = case.get("old_plan", dict(clear=False))
                self.assertEqual(old["clear"], sure["clear"])
                self.assertEqual(old["clear"], "unclear" not in old)

    def ran_all(self, cases):
        """Each case is an ad with its spend on the last day it ran."""
        rows = []
        for n, case in enumerate(cases, 3):
            for k, some in enumerate(spread(case["results"], case["active_days"])):
                paid = case["spend"] if k == case["active_days"] - 1 else "0.00"
                on = str(FIRST + timedelta(k))
                rows.append([made.ad_id(n), on, paid, 1000, 20, some])
        self.bring([self.ad(n) for n in range(1, len(cases) + 3)], rows)

    def test_later_changes_of_the_account_change_no_plan_and_no_outcome(self):
        self.begin(self.idea(1), self.idea(2))
        before = {k: v["result_plan"] for k, v in self.saved().items()}
        self.ran({3: 5, 4: 0})
        self.assertEqual(self.save()["outcome"], "worked")
        self.assertEqual(self.save("brief-002", "ad-004-v1")["outcome"], "missed")
        lines = self.history.read_bytes()
        answers = {k: (v["outcome"], v["clear"]) for k, v in self.learned().items()}
        self.kit("good-cost", "0.10")
        self.kit("minimum-spend", "5000")
        self.ran({5: 90, 6: 90}, on=LAST_IMPORT, spend="1.00")  # Now most ads are cheap.
        self.kit("good-cost", "500")
        self.assertEqual(
            answers, {k: (v["outcome"], v["clear"]) for k, v in self.learned().items()}
        )
        self.assertEqual(answers["brief-001"], ("worked", True))
        self.assertEqual(answers["brief-002"], ("missed", True))
        self.assertEqual(before, {k: v["result_plan"] for k, v in self.saved().items()})
        self.assertEqual(self.history.read_bytes(), lines)

    def test_a_new_line_or_a_second_choice_keeps_the_plan(self):
        self.begin()
        plan = self.saved()["brief-001"]["result_plan"]
        self.ran({3: 5})
        self.save()
        self.kit("next-briefs", "--renew", "brief-001")
        self.assertNotEqual(
            self.saved()["brief-001"]["finish"]["behind"], plan["target"]["behind"]
        )
        self.kit("next-briefs", "--drop", "brief-001")
        self.assertEqual(self.learned(), {})
        self.kit("next-briefs", "--choose", "brief-001")
        self.assertEqual(self.saved()["brief-001"]["result_plan"], plan)
        row = self.learned()["brief-001"]
        self.assertEqual((row["outcome"], row["clear"]), ("worked", True))

    def test_an_old_line_keeps_the_old_rule_even_if_chosen_today(self):
        self.begin(choose=False)
        self.rewrite("brief-001", old_line)
        with patch("src.creative_signal.ad_briefs._today", return_value="2026-10-16"):
            target = self.kit("next-briefs", "--choose", "brief-001")
        target = target["result_targets"]["brief-001"]
        self.assertFalse({"sure", "behind", "wait"} & target.keys())
        # 105.00 for 19 results is cheap enough for the old rule. By hand it can be luck.
        self.ran({3: [1, *[2] * 9]})
        behind = dict(spend="497", results=70)
        self.assertEqual(by_hand("105", 19, behind), "inconclusive")
        days = (str(FIRST), "2026-10-26")
        with self.assertRaisesRegex(ValueError, "--from"):
            self.see("brief-001", "ad-003-v1")
        found = self.save("brief-001", "ad-003-v1", *days)
        self.assertEqual((found["outcome"], found["clear"]), ("worked", False))
        self.assertIn("luck", found["unclear"])
        self.assertFalse(self.learned()["brief-001"]["can_use"])

    def test_a_cheap_ad_with_few_results_is_luck_in_a_new_plan(self):
        self.begin()
        self.ran({3: spread(15)}, spend="10.50")
        self.assertEqual(
            by_hand("84", 15, dict(spend="497", results=70)), "inconclusive"
        )
        found = self.save()
        self.assertEqual(found["observed"]["cost_per_result"], "5.60")
        self.assertEqual((found["outcome"], found["clear"]), ("inconclusive", False))
        self.assertTrue(found["unclear"])

    def test_no_result_is_bad_only_once_enough_was_spent(self):
        self.begin()
        self.ran({3: 0})
        found = self.save()
        self.assertEqual((found["outcome"], found["clear"]), ("missed", True))
        self.assertIsNone(found["observed"]["cost_per_result"])

    def test_no_result_for_a_very_small_minimum_is_not_clear(self):
        self.kit("minimum-spend", "0.50")
        target = self.begin()["brief-001"]
        self.assertEqual(Decimal(target["minimum"]), Decimal("0.5"))
        self.assertIsNone(borders("0.50", target["behind"])[1])
        self.assertIn(
            "even no result isn’t clearly bad", self.saved()["brief-001"]["finish"]["clear"]
        )
        self.ran({3: 0}, spend="0.07")
        found = self.save()
        self.assertEqual((found["outcome"], found["clear"]), ("inconclusive", False))


class Days(Account):
    def setUp(self):
        super().setUp()
        self.begin()

    def period(self, counts, spend="10.50", **options):
        self.ran({3: counts}, spend={3: spend}, **options)
        found = self.see("brief-001", "ad-003-v1")
        return found["period"], found["outcome"]

    def test_eight_days_and_the_minimum_are_both_needed(self):
        """72.00 of spend. At 10.50 a day it's there first, and at 6.00 it takes longer."""
        self.assertEqual(
            self.period([5] * 20), (["2026-10-17", "2026-10-24"], "worked")
        )
        self.ran({4: [5] * 20}, spend="6.00")
        found = self.see("brief-001", "ad-004-v1")
        self.assertEqual(found["period"], ["2026-10-17", "2026-10-28"])
        self.assertEqual(Decimal(found["observed"]["spend"]), 72)
        self.assertTrue(found["clear"])

    def test_they_start_with_the_first_delivery_and_count_only_active_days(self):
        money = ["0.00", "0.00", *["10.50"] * 4, "0.00", *["10.50"] * 6]
        counts = [0, 0, 5, 5, 5, 5, 0, *[5] * 6]
        self.assertEqual(
            self.period(counts, money), (["2026-10-19", "2026-10-27"], "worked")
        )
        found = self.see("brief-001", "ad-003-v1")
        self.assertEqual(found["observed"]["active_days"], 8)
        self.assertEqual(found["observed"]["days"], 9)

    def test_a_day_before_the_end_it_is_too_early(self):
        period, outcome = self.period([5] * 7)
        self.assertEqual((period[0], outcome), ("2026-10-17", "too_early"))
        found = self.see("brief-001", "ad-003-v1")
        self.assertFalse(found["clear"])
        self.assertTrue(found["unclear"])
        with self.assertRaises(ValueError):
            self.save()

    def test_an_ad_that_still_runs_is_too_early(self):
        """Nobody chose a day here. So the answer can't be that the days are wrong."""
        with patch("src.creative_signal.ad_import._today", return_value="2026-10-20"):
            self.ran({3: [5] * 4}, on="2026-10-20")
            found = self.see("brief-001", "ad-003-v1")
        self.assertEqual((found["outcome"], found["clear"]), ("too_early", False))

    def test_results_for_less_than_a_cent_each(self):
        self.ran({3: 5000})
        found = self.save()
        self.assertEqual((found["outcome"], found["clear"]), ("worked", True))
        self.assertEqual(Decimal(found["observed"]["cost_per_result"]), Decimal("0.0021"))
        self.assertEqual(self.shown()["brief-001"]["tested"]["state"], "worked")

    def test_a_part_of_a_cent_below_the_minimum_is_not_enough(self):
        """71.999992 is shown as 72.00. It still isn't 72.00."""
        period, outcome = self.period([5] * 8, "8.999999")
        self.assertEqual(outcome, "too_early")
        period, outcome = self.period([5] * 9, "8.999999", on=LAST_IMPORT)
        self.assertEqual((period[1], outcome), ("2026-10-25", "worked"))

    def test_other_days_give_an_outcome_and_no_lesson(self):
        self.ran({3: 5})
        for days in (("2026-10-17", "2026-10-26"), ("2026-10-18", "2026-10-25")):
            with self.subTest(days=days):
                found = self.see("brief-001", "ad-003-v1", *days)
                self.assertEqual((found["outcome"], found["clear"]), ("worked", False))
                self.assertIn("2026-10-17 to 2026-10-24", found["unclear"])
        found = self.save("brief-001", "ad-003-v1", "2026-10-18", "2026-10-25")
        self.assertFalse(found["clear"])
        row = self.learned()["brief-001"]
        self.assertEqual((row["clear"], row["can_use"]), (False, False))
        # The same days as planned count, also if somebody typed them.
        same = self.withdraw() and self.see(
            "brief-001", "ad-003-v1", "2026-10-17", "2026-10-24", correct=True
        )
        self.assertTrue(same["clear"])

    def test_numbers_from_before_the_wait_are_not_clear_until_a_later_export(self):
        """The last day is 24 October. Seven days later is the 31st."""
        self.ran({3: 5}, on="2026-10-30")
        found = self.save()
        self.assertEqual((found["outcome"], found["clear"]), ("worked", False))
        self.assertIn("2026-10-31", found["unclear"])
        self.assertFalse(self.learned()["brief-001"]["can_use"])
        saved = self.history.read_bytes()
        self.ran({3: 5}, on="2026-10-31")
        self.assertTrue(self.see()["clear"])
        row = self.learned()["brief-001"]
        self.assertEqual((row["clear"], row["can_use"]), (True, True))
        self.assertEqual(self.history.read_bytes(), saved)
        self.assertEqual(self.shown()["brief-001"]["tested"]["state"], "worked")

    def test_late_results_need_a_correction(self):
        self.ran({3: 5}, on="2026-10-30")
        self.save()
        self.ran({3: [*[5] * 7, 6, 5, 5]}, on=SETTLED)
        row = self.learned()["brief-001"]
        self.assertEqual((row["outcome"], row["clear"]), ("cannot_compare", False))
        self.assertTrue(self.save(correct=True)["clear"])

    def test_a_version_that_ran_before_the_choice_is_refused(self):
        rows = [[*row, 5] for row in made.days(1, 10, start=FIRST)]
        self.bring([self.ad(1), self.ad(2)], rows)
        found = self.see("brief-001", "ad-001-v1")
        self.assertEqual(found["outcome"], "cannot_compare")
        self.assertFalse(found["clear"])
        self.assertIn("before you chose", found["unclear"])
        with self.assertRaises(ValueError):
            self.save("brief-001", "ad-001-v1")
        self.assertFalse(self.history.exists())

    def test_only_one_exact_version_has_days(self):
        self.ran({3: 5})
        for name in ("ad-003", "ad-003-v2", "ad-077-v1", "nonsense"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                self.see("brief-001", name)

    def test_a_day_without_spend_outside_the_chosen_days_stops_nothing(self):
        """The plan's own days can't be worked out then. That's no reason to fail."""
        self.ran({3: 5}, spend={3: ["", *["10.50"] * 9]})
        days = ("2026-10-18", "2026-10-26")
        found = self.save("brief-001", "ad-003-v1", *days)
        self.assertEqual((found["outcome"], found["clear"]), ("worked", False))
        self.assertFalse(self.learned()["brief-001"]["can_use"])


class Answers(Account):
    def setUp(self):
        super().setUp()
        self.begin(self.idea(1), self.idea(2))

    def has_an_answer(self, found):
        self.assertIn("clear", found)
        self.assertIsInstance(found["clear"], bool)
        self.assertEqual(found["clear"], "unclear" not in found)
        if not found["clear"]:
            self.assertTrue(found["unclear"].strip())

    def test_each_reply_about_numbers_says_if_it_is_clear(self):
        self.ran({3: 5, 4: [5] * 3})
        for found in (
            self.see("brief-001", "ad-003-v1"),
            self.save(),
            self.see(),
            self.see("brief-002", "ad-004-v1"),
            *self.learned().values(),
        ):
            self.has_an_answer(found)
        self.ran({3: 1}, on=LAST_IMPORT)
        self.has_an_answer(self.see())
        self.has_an_answer(self.see("brief-001", "ad-003-v1", correct=True))

    def test_a_brief_without_a_result_says_so_too(self):
        self.has_an_answer(self.see())

    def test_taking_a_result_back_says_so_too(self):
        self.ran({3: 5})
        self.save()
        self.has_an_answer(
            brief_results.withdraw(self.workspace, "brief-001", "The wrong ad")
        )
        self.has_an_answer(self.withdraw())
        self.has_an_answer(self.see())


class Withdraw(Account):
    def setUp(self):
        super().setUp()
        self.begin(self.idea(1), self.idea(2))
        self.ran({3: 5, 4: 0})
        self.save()

    def test_it_shows_first_and_saves_only_after_a_yes(self):
        before = self.history.read_bytes()
        words = ("brief-001", "--withdraw", "This was the wrong ad")
        seen = self.command(*words)
        self.assertEqual((seen["saved"], seen["outcome"]), (False, "withdrawn"))
        self.assertEqual(seen["was"], "worked")
        self.command(*words, "--confirm", fails=True)
        self.command(*words, "--preview-code", seen["preview_code"], fails=True)
        other = ("brief-001", "--withdraw", "Another reason", "--confirm")
        self.command(*other, "--preview-code", seen["preview_code"], fails=True)
        self.assertEqual(self.history.read_bytes(), before)
        done = self.command(*words, "--confirm", "--preview-code", seen["preview_code"])
        self.assertTrue(done["saved"])
        self.assertTrue(self.history.read_bytes().startswith(before))
        self.assertEqual(result_writer.inspect_history(self.workspace)["receipts"], 2)
        now = self.command("brief-001")
        self.assertEqual(
            [row["outcome"] for row in now["history"]], ["worked", "withdrawn"]
        )
        self.assertEqual(now["history"][0]["observed"]["results"], 40)
        self.assertEqual((now["outcome"], now["clear"]), ("withdrawn", False))
        self.assertIn("wrong ad", now["unclear"])

    def test_the_command_takes_nothing_else_with_it(self):
        for more in (
            ("--ad", "ad-003-v1"),
            ("--correct",),
            ("--from", "2026-10-17", "--to", "2026-10-24"),
        ):
            with self.subTest(more=more):
                self.command("brief-001", "--withdraw", "Wrong", *more, fails=True)

    def test_a_reason_is_one_plain_sentence(self):
        for bad in ("", "   ", "One line\nand another", "A tab\there", "x" * 301, None):
            with self.subTest(reason=bad), self.assertRaises((ValueError, TypeError)):
                brief_results.withdraw(self.workspace, "brief-001", bad)
        self.command("brief-001", "--withdraw", "One line\nand another", fails=True)
        self.assertEqual(len(self.history.read_text("utf8").splitlines()), 1)

    def test_there_must_be_a_result_that_still_counts(self):
        with self.assertRaisesRegex(ValueError, "no saved result"):
            brief_results.withdraw(self.workspace, "brief-002", "Wrong")
        with self.assertRaises(ValueError):
            brief_results.withdraw(self.workspace, "brief-077", "Wrong")
        self.withdraw()
        with self.assertRaises(ValueError):
            brief_results.withdraw(self.workspace, "brief-001", "Wrong again")

    def test_it_stops_counting_everywhere(self):
        self.withdraw()
        row = self.learned()["brief-001"]
        self.assertEqual((row["outcome"], row["clear"]), ("withdrawn", False))
        self.assertFalse(row["can_use"])
        self.assertIsNone(row["observed"])
        card = self.shown()["brief-001"]["tested"]
        self.assertEqual((card["state"], card["observed"]), ("withdrawn", None))
        self.assertIn("wrong ad", card["why"])

    def test_the_right_ad_can_take_its_place_and_the_wrong_one_is_free(self):
        with self.assertRaisesRegex(ValueError, "another brief"):
            self.see("brief-002", "ad-003-v1")
        with self.assertRaises(ValueError):
            self.see("brief-001", "ad-004-v1", correct=True)
        self.withdraw()
        with self.assertRaises(ValueError):
            self.see("brief-001", "ad-004-v1")  # It's still a correction.
        found = self.save("brief-001", "ad-004-v1", correct=True)
        self.assertEqual((found["outcome"], found["clear"]), ("missed", True))
        found = self.save("brief-002", "ad-003-v1")
        self.assertEqual((found["outcome"], found["clear"]), ("worked", True))
        rows = self.learned()
        self.assertEqual(
            {name: row["ad"] for name, row in rows.items()},
            {"brief-001": "ad-004-v1", "brief-002": "ad-003-v1"},
        )
        self.assertEqual(result_writer.inspect_history(self.workspace)["receipts"], 4)

    def test_the_wrong_ad_is_free_before_the_right_one_is_known(self):
        self.withdraw()
        self.assertEqual(self.save("brief-002", "ad-003-v1")["outcome"], "worked")
        # And now it's taken again, by the other brief.
        with self.assertRaisesRegex(ValueError, "another brief"):
            self.see("brief-001", "ad-003-v1", correct=True)

    def test_the_same_ad_can_come_back_with_the_same_numbers(self):
        self.withdraw()
        found = self.save(correct=True)
        self.assertEqual((found["outcome"], found["clear"]), ("worked", True))
        self.assertTrue(self.learned()["brief-001"]["can_use"])

    def test_numbers_that_changed_can_be_taken_back_too(self):
        self.ran({3: 1}, on=LAST_IMPORT)
        self.assertEqual(self.learned()["brief-001"]["outcome"], "cannot_compare")
        self.withdraw()
        self.assertEqual(self.learned()["brief-001"]["outcome"], "withdrawn")


class Writers(Account):
    def setUp(self):
        super().setUp()
        self.begin(self.idea(1), self.idea(2))
        self.ran({3: 5, 4: 0})

    def race(self, *orders):
        """Start every command before any of them can end."""
        started = [
            subprocess.Popen(
                [sys.executable, "-B", str(TOOL), "--workspace", str(self.workspace)]
                + [*order, "--confirm"],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
            )
            for order in orders
        ]
        ends = [(one.communicate(timeout=60), one.returncode) for one in started]
        for (_, said), _ in ends:
            self.assertNotIn("Traceback", said)
        return [code == 0 for _, code in ends]

    def test_two_at_once_save_one_result(self):
        code = self.see("brief-001", "ad-003-v1")["preview_code"]
        order = ("brief-001", "--ad", "ad-003-v1", "--preview-code", code)
        self.assertEqual(sum(self.race(order, order, order)), 1)
        self.assertEqual(len(self.see()["history"]), 1)

    def test_a_correction_and_a_withdrawal_at_once_keep_one_of_them(self):
        self.save()
        self.ran({3: 1}, on=LAST_IMPORT)
        new = self.see("brief-001", "ad-003-v1", correct=True)["preview_code"]
        why = "The wrong ad"
        old = brief_results.withdraw(self.workspace, "brief-001", why)["preview_code"]
        done = self.race(
            ("brief-001", "--ad", "ad-003-v1", "--correct", "--preview-code", new),
            ("brief-001", "--withdraw", why, "--preview-code", old),
        )
        self.assertEqual(sum(done), 1)
        self.assertEqual(len(self.see()["history"]), 2)
        self.assertEqual(result_writer.inspect_history(self.workspace)["receipts"], 2)

    def test_a_result_that_slips_in_before_the_lock_is_not_lost(self):
        """Somebody else saves after the last look and before this one may write."""
        self.save()
        why, lock = "The wrong ad", brief_results.result_writer
        code = brief_results.withdraw(self.workspace, "brief-001", why)["preview_code"]

        def late(root):
            brief_results.result_writer = lock
            self.save("brief-002", "ad-004-v1")
            return lock(root)

        with patch.object(brief_results, "result_writer", late):
            with self.assertRaisesRegex(ValueError, "History changed"):
                brief_results.withdraw(
                    self.workspace, "brief-001", why, confirm=True, preview_code=code
                )
        self.assertEqual(len(self.see("brief-002")["history"]), 1)
        self.assertEqual(self.see()["outcome"], "worked")

    def test_nothing_is_saved_while_another_one_writes(self):
        self.save()
        before = self.history.read_bytes()
        why = "The wrong ad"
        code = brief_results.withdraw(self.workspace, "brief-001", why)["preview_code"]
        with result_writer.result_writer(self.workspace / "ads"):
            with self.assertRaisesRegex(ValueError, "Another result"):
                brief_results.withdraw(
                    self.workspace, "brief-001", why, confirm=True, preview_code=code
                )
        self.assertEqual(self.history.read_bytes(), before)

    def test_a_code_from_before_a_correction_no_longer_works(self):
        self.save()
        why = "The wrong ad"
        code = brief_results.withdraw(self.workspace, "brief-001", why)["preview_code"]
        self.ran({3: 1}, on=LAST_IMPORT)
        self.save(correct=True)
        with self.assertRaisesRegex(ValueError, "Preview"):
            brief_results.withdraw(
                self.workspace, "brief-001", why, confirm=True, preview_code=code
            )

    def damaged(self, text):
        """No command may read on, and the page says so instead of showing an outcome."""
        self.history.write_text(text, encoding="utf8")
        for call in (
            lambda: self.see(),
            lambda: self.see("brief-002", "ad-004-v1"),
            lambda: brief_results.withdraw(self.workspace, "brief-001", "Wrong"),
            lambda: self.kit("next-briefs"),
            lambda: result_writer.inspect_history(self.workspace),
        ):
            with self.assertRaises(ValueError):
                call()
        self.assertEqual(self.history.read_text("utf8"), text)
        self.ran({5: 1}, on=LAST_IMPORT)  # An import still works and makes the page.
        self.assertEqual(self.shown()["brief-001"]["tested"]["state"], "unreadable")

    def test_a_line_that_was_cut_off(self):
        self.save()
        text = self.history.read_text("utf8")
        self.damaged(text[: len(text) // 2])
        self.command("brief-001", fails=True)

    def test_a_last_line_without_its_end(self):
        self.save()
        self.withdraw()
        self.damaged(self.history.read_text("utf8").rstrip("\n"))

    def test_a_changed_reason_breaks_the_receipt(self):
        self.save()
        self.withdraw()
        text = self.history.read_text("utf8")
        self.damaged(text.replace("This was the wrong ad", "This was the right ad"))

    def test_a_missing_withdrawal_in_the_middle_breaks_the_chain(self):
        self.save()
        self.withdraw()
        self.save("brief-001", "ad-004-v1", correct=True)
        first, _, last = self.history.read_text("utf8").splitlines(keepends=True)
        self.damaged(first + last)

    def test_a_plan_changed_afterwards_breaks_its_receipts(self):
        self.save()
        easier = lambda brief: brief["result_plan"]["target"].update(sure=10)
        self.rewrite("brief-001", easier)
        self.command("brief-001", fails=True)


class Evidence(Account):
    """What a draft or a picture review may use about one assignment."""

    def setUp(self):
        super().setUp()
        path = self.workspace / "workspace.json"
        config = json.loads(path.read_text("utf8"))
        path.write_text(json.dumps({**config, "primary_metric": "cost_per_inquiry"}))
        self.begin(self.idea(1), self.idea(2))

    def linked(self, on=SETTLED):
        self.ran({3: 5, 4: 0}, on)
        self.save()
        self.link()

    def link(self, brief="brief-001", assignment="flight-a"):
        asked = dict(
            workspace=self.workspace,
            brief_id=brief,
            assignment=assignment,
            metric="cost_per_inquiry",
        )
        code = evidence_context.link(**asked)["confirmation"]
        return evidence_context.link(**asked, confirm=code)

    def view(self, assignment="flight-a"):
        return evidence_context.resolve_context(
            self.workspace, assignment=assignment, metric="cost_per_inquiry"
        )

    def test_it_says_how_sure_each_outcome_is(self):
        self.linked()
        (row,) = self.view()["observations"]
        self.assertEqual((row["outcome"], row["certainty"]), ("worked", {"clear": True}))

    def test_an_outcome_that_is_not_clear_says_so(self):
        self.linked(on="2026-10-30")
        (row,) = self.view()["observations"]
        self.assertEqual((row["outcome"], row["certainty"]["clear"]), ("worked", False))
        self.assertIn("2026-10-31", row["certainty"]["unclear"])

    def test_a_reminder_for_another_model_says_if_it_is_clear(self):
        """It gets no numbers. “Worked” alone would be a lesson that nobody has."""
        self.linked(on="2026-10-30")
        payload = {}
        learning._writing_observations(
            dict(evidence_context=self.view()), payload, True, True
        )
        self.assertNotEqual(payload.get("prior_outcome"), ["worked"])

    def test_a_withdrawn_result_is_gone(self):
        self.linked()
        self.withdraw()
        view = self.view()
        self.assertEqual(view["observations"], [])
        self.assertNotEqual(view["status"], "current")
        # The link names the wrong ad. The right one doesn't slip in under it.
        self.save("brief-001", "ad-004-v1", correct=True)
        self.assertEqual(self.view()["observations"], [])

    def test_an_older_review_sees_no_change_because_of_the_new_answer(self):
        self.linked()
        now = self.view()
        older = json.loads(json.dumps(now))
        for row in older["observations"]:
            del row["certainty"]
        self.assertEqual(studio_run._facts(now), studio_run._facts(older))
        self.assertEqual(evidence_context.facts(now), evidence_context.facts(older))
        older["observations"][0]["results"] += 1  # A real change still counts.
        self.assertNotEqual(studio_run._facts(now), studio_run._facts(older))
        self.withdraw()
        self.assertNotEqual(studio_run._facts(now), studio_run._facts(self.view()))


class FromVersion170(TestCase):
    """Files that version 1.7.0 itself wrote. They have to open as they are."""

    DAYS = ("2026-10-17", "2026-10-26")

    def setUp(self):
        self.home = Path(self.enterContext(TemporaryDirectory()))
        self.workspace = self.home / "brand"
        text = (CASES / "saved_by_1_7_0.json").read_text("utf8")
        self.old = json.loads(text)
        files = {name: text.encode() for name, text in self.old["text"].items()}
        files |= {k: base64.b64decode(v) for k, v in self.old["media"].items()}
        for name, content in files.items():
            path = self.workspace / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
        self.case = fixtures.Briefs()
        self.case.home, self.case.ads = self.home, self.home / "my-ads"
        self.case.workspace = self.workspace
        self.kit = self.case.run_kit
        self.lines = files["ads/brief-results.jsonl"]

    def see(self, brief, *given, **options):
        return brief_results.result(self.workspace, brief, *given, **options)

    def saved(self):
        text = (self.workspace / "ads/briefs.json").read_text("utf8")
        return {brief["id"]: brief for brief in json.loads(text)["briefs"]}

    def correct(self, brief, *given):
        code = self.see(brief, *given, correct=True)["preview_code"]
        return self.see(brief, *given, correct=True, confirm=True, preview_code=code)

    def test_it_is_really_from_before(self):
        for brief in self.saved().values():
            self.assertFalse({"clear", "behind"} & brief["finish"].keys())
            target = brief.get("result_plan", {}).get("target", {})
            self.assertFalse({"sure", "behind", "wait"} & target.keys())
        self.assertNotIn("certainty", str(self.old["review_memory"]))

    def test_outcomes_and_receipts_stay_as_they_are(self):
        old = [json.loads(line) for line in self.lines.decode().splitlines()]
        self.assertEqual(
            result_writer.inspect_history(self.workspace)["receipts"], len(old)
        )
        for name, outcome, clear, results in (
            ("brief-001", "worked", True, [40]),
            ("brief-002", "worked", False, [20]),
            ("brief-003", "worked", True, [0, 50]),
        ):
            with self.subTest(brief=name):
                found = self.see(name)
                self.assertEqual((found["outcome"], found["clear"]), (outcome, clear))
                self.assertEqual(
                    [row["observed"]["results"] for row in found["history"]], results
                )
                self.assertEqual(
                    [row["receipt"] for row in found["history"]],
                    [row["receipt"] for row in old if row["brief"] == name],
                )
        self.assertEqual(self.see("brief-004")["outcome"], "pending")
        plans = {k: v.get("result_plan") for k, v in self.saved().items()}
        self.kit("next-briefs")
        path = self.workspace / "ads/brief-results.jsonl"
        self.assertEqual(path.read_bytes(), self.lines)
        self.assertEqual(plans, {k: v.get("result_plan") for k, v in self.saved().items()})

    def test_luck_in_an_old_result_is_no_lesson(self):
        self.assertEqual(
            by_hand("105", 20, dict(spend="497", results=70)), "inconclusive"
        )
        rows = {r["brief"]: r for r in self.kit("next-briefs")["what_we_learned"]}
        self.assertEqual(
            {name: row["can_use"] for name, row in rows.items()},
            {"brief-001": True, "brief-002": False, "brief-003": True},
        )

    def test_the_page_opens_with_the_old_line_and_says_nothing_new_about_it(self):
        from src.creative_signal import ad_import

        ad_import.refresh(self.workspace)
        briefs = {brief["id"]: brief for brief in self.case.data()["briefs"]}
        self.assertEqual(briefs["brief-001"]["tested"]["state"], "worked")
        self.assertEqual(briefs["brief-002"]["tested"]["state"], "unclear")
        self.assertEqual(briefs["brief-004"]["tested"]["state"], "waiting")
        self.assertNotIn("clear", briefs["brief-001"]["finish"])

    def test_an_open_plan_ends_by_its_own_rule(self):
        found = self.see("brief-004", "ad-006-v1", *self.DAYS)
        self.assertEqual(found["observed"]["results"], 30)
        self.assertEqual((found["outcome"], found["clear"]), ("worked", True))

    def test_a_brief_chosen_only_now_keeps_the_rule_of_its_line(self):
        reply = self.kit("next-briefs", "--choose", "brief-005")
        self.assertNotIn("sure", reply["result_targets"].get("brief-005", {}))
        self.assertEqual(self.see("brief-001")["outcome"], "worked")

    def test_a_correction_and_a_withdrawal_go_on_from_the_old_receipt(self):
        rows = [[*row, 1] for row in made.days(3, 10, start=FIRST)]
        made.write(self.case.ads, [made.ad(n) for n in range(1, 7)])
        head = (*made.RESULTS, f"Results ({LEADS})")
        made.table(self.case.ads / "results.csv", head, rows)
        self.case.confirm("--read-on", LAST_IMPORT)
        self.assertEqual(self.see("brief-001")["outcome"], "cannot_compare")
        found = self.correct("brief-001", "ad-003-v1", *self.DAYS)
        # 10.50 is over the old upper limit of 8.52. With 10 results it can be luck.
        self.assertEqual((found["outcome"], found["clear"]), ("missed", False))
        old = json.loads(self.lines.decode().splitlines()[0])
        last = json.loads(
            (self.workspace / "ads/brief-results.jsonl").read_text("utf8").splitlines()[-1]
        )
        seal = last.pop("receipt")
        plan = self.saved()["brief-001"]["result_plan"]
        self.assertEqual(seal, digest([plan, last, old["receipt"]]))
        code = brief_results.withdraw(self.workspace, "brief-002", "Wrong ad")
        brief_results.withdraw(
            self.workspace,
            "brief-002",
            "Wrong ad",
            confirm=True,
            preview_code=code["preview_code"],
        )
        now = (self.workspace / "ads/brief-results.jsonl").read_bytes()
        self.assertTrue(now.startswith(self.lines))
        self.assertEqual(result_writer.inspect_history(self.workspace)["receipts"], 6)

    def test_what_a_finished_review_remembered_is_still_the_same(self):
        before = self.old["review_memory"]
        scope = before["scope"]
        now = evidence_context.resolve_context(
            self.workspace,
            assignment=scope["assignment"],
            metric=scope["metric"],
            as_of=scope["as_of"],
        )
        self.assertEqual(now["observations"][0]["certainty"], {"clear": True})
        self.assertEqual(studio_run._facts(now), studio_run._facts(before))
        self.assertEqual(now["snapshot"], before["snapshot"])
