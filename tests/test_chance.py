"""Check the two-ad chance reading against exact fractions. Node runs the page's own code."""

import csv
import json
from collections import Counter
from fractions import Fraction
from math import comb, log
from shutil import which
from subprocess import run
from unittest import TestCase, skipUnless

from src.creative_signal.contracts import ROOT

SCRIPT = ROOT / "src/creative_signal/chance.js"
# Fictional Northport pair used on the front page.
WHOLE = {"spend": 678.87, "leads": 119, "good": 57}
CLOSE = {"spend": 520.32, "leads": 91, "good": 61}


def ask(calls):
    """Run several calls in the page's code at once and return their answers."""
    source = SCRIPT.read_text(encoding="utf8")
    program = (
        source
        + "\nconst calls="
        + json.dumps(calls)
        + ";console.log(JSON.stringify(calls.map(([f,...a])=>chance[f](...a))));"
    )
    # Through stdin, because Windows limits the length of a command line.
    done = run(
        ["node", "-"],
        input=program,
        check=True,
        capture_output=True,
        encoding="utf8",
        timeout=30,
    )
    return json.loads(done.stdout)


def exact(weights, seen):
    """Total weight of every outcome no more likely than the one observed."""
    return float(Fraction(sum(w for w in weights if w <= weights[seen]), sum(weights)))


def exact_split(a, b, spend_a, spend_b):
    """Same cost per result. Results should split the way whole-number spend did."""
    n = a + b
    if not n:
        return 1.0
    return exact(
        [comb(n, k) * spend_b**k * spend_a ** (n - k) for k in range(n + 1)], b
    )


def exact_share(good_a, all_a, good_b, all_b):
    """Same share of good leads. Fisher's exact test."""
    good = good_a + good_b
    low = max(0, good - all_a)
    counts = [
        comb(all_b, k) * comb(all_a, good - k) for k in range(low, min(all_b, good) + 1)
    ]
    return exact(counts, good_b - low)


class CampaignExample(TestCase):
    def test_the_lead_inside_each_campaign_is_not_a_lucky_one(self):
        spend, good = Counter(), Counter()
        path = ROOT / "examples/board/groups.csv"
        with path.open(encoding="utf8", newline="") as f:
            for row in csv.DictReader(f):
                key = row["campaign_id"], row["revision_id"]
                spend[key] += round(float(row["spend"]) * 100)
                good[key] += int(row["qualified_inquiries"] or 0)
        for campaign in ("discovery", "returning"):
            whole, close = (campaign, "field"), (campaign, "detail")
            with self.subTest(campaign):
                self.assertLess(
                    exact_split(good[whole], good[close], spend[whole], spend[close]),
                    0.05,
                )


@skipUnless(which("node"), "The page's own calculation needs Node.js")
class ChanceReading(TestCase):
    def test_cost_matches_exact_fractions(self):
        cases = [
            (57, 61, 67887, 52032),
            (0, 7, 10, 10),
            (3, 0, 5, 1),
            (12, 12, 1, 1),
            (40, 75, 3, 2),
            (300, 361, 500, 500),
            (5, 900, 1, 90),
        ]
        got = ask([["cost", *c] for c in cases])
        for case, value in zip(cases, got, strict=True):
            with self.subTest(case):
                self.assertAlmostEqual(value, exact_split(*case), places=8)

    def test_share_matches_exact_fractions(self):
        cases = [
            (57, 119, 61, 91),
            (0, 20, 5, 20),
            (10, 10, 4, 10),
            (0, 9, 0, 4),
            (200, 1000, 260, 1000),
            (30, 60, 1, 700),
        ]
        got = ask([["share", *c] for c in cases])
        for case, value in zip(cases, got, strict=True):
            with self.subTest(case):
                self.assertAlmostEqual(value, exact_share(*case), places=8)

    def test_large_accounts_stay_quick_and_symmetric(self):
        up, down, clicks = ask(
            [
                ["cost", 4_000_000, 4_004_000, 1, 1],
                ["cost", 4_004_000, 4_000_000, 1, 1],
                ["share", 17_600_000, 1_000_000_000, 17_620_000, 1_000_000_000],
            ]
        )
        self.assertAlmostEqual(up, down, places=9)
        # Normal approximation. z = 4000 / sqrt(8004000)
        self.assertAlmostEqual(up, 0.1574, places=3)
        self.assertLess(clicks, 0.001)

    def test_results_needed_for_a_clear_answer(self):
        cost, share, none = ask(
            [
                ["neededForCost", 11.91, 8.53],
                ["neededForShare", 57 / 119, 61 / 91],
                ["neededForCost", 5, 5],
            ]
        )
        self.assertAlmostEqual(cost, 2 * (2.8016 / log(11.91 / 8.53)) ** 2, delta=0.1)
        self.assertAlmostEqual(share, 104, delta=0.5)
        self.assertIsNone(none)

    def test_front_page_pair_is_unsure_on_cost_and_clear_on_quality(self):
        [found] = ask([["compare", WHOLE, CLOSE]])
        self.assertEqual(found["status"], "ready")
        self.assertEqual(
            (found["cost"]["clear"], found["quality"]["clear"]), (False, True)
        )
        self.assertEqual(
            [found["cost"]["better"], found["quality"]["better"]], ["B", "B"]
        )
        self.assertAlmostEqual(
            found["cost"]["p"], exact_split(57, 61, 67887, 52032), places=8
        )
        self.assertAlmostEqual(
            found["quality"]["p"], exact_share(57, 119, 61, 91), places=8
        )
        self.assertEqual(round(found["cost"]["gap"] * 100), 28)
        # Leads per ad, so that it compares directly with the leads on screen.
        self.assertAlmostEqual(found["cost"]["needed"], 252, delta=2)

    def test_without_good_leads_only_cost_per_lead_is_read(self):
        [found] = ask(
            [["compare", {"spend": 500, "leads": 20}, {"spend": 500, "leads": 60}]]
        )
        self.assertEqual(found["unit"], "lead")
        self.assertIsNone(found["quality"])
        self.assertTrue(found["cost"]["clear"])
        self.assertEqual(found["cost"]["better"], "B")

    def test_unusable_inputs_are_explained_instead_of_calculated(self):
        cases = {
            "missing": [{"spend": 100, "leads": None}, {"spend": 100, "leads": 4}],
            "spend": [{"spend": 0, "leads": 3}, {"spend": 100, "leads": 4}],
            "good": [
                {"spend": 9, "leads": 3, "good": 4},
                {"spend": 9, "leads": 4, "good": 1},
            ],
            "one_good": [
                {"spend": 9, "leads": 3, "good": 1},
                {"spend": 9, "leads": 4},
            ],
            "empty": [{"spend": 9, "leads": 0}, {"spend": 9, "leads": 0}],
        }
        got = ask([["compare", *pair] for pair in cases.values()])
        self.assertEqual([row["status"] for row in got], list(cases))

    def test_no_lead_target_when_there_is_too_little_to_go_on(self):
        tiny, small, enough = ask(
            [
                [
                    "compare",
                    {"spend": 100, "leads": 3, "good": 3},
                    {"spend": 100, "leads": 3, "good": 0},
                ],
                ["compare", {"spend": 100, "leads": 1}, {"spend": 100, "leads": 7}],
                ["compare", {"spend": 100, "leads": 20}, {"spend": 100, "leads": 25}],
            ]
        )
        self.assertFalse(tiny["quality"]["clear"])
        self.assertIsNone(tiny["quality"]["needed"])
        self.assertIsNone(small["cost"]["needed"])
        self.assertGreater(enough["cost"]["needed"], 100)

    def test_the_lead_target_is_never_already_met(self):
        counts = [0, 1, 2, 4, 7, 11, 18, 26, 35, 50, 80, 140]
        plain = [
            ["compare", {"spend": spend, "leads": a}, {"spend": 100, "leads": b}]
            for spend in (100, 130, 250, 900)
            for a in counts
            for b in counts
        ]
        graded = [
            [
                "compare",
                {"spend": 100, "leads": a, "good": round(a * x)},
                {"spend": spend, "leads": b, "good": round(b * y)},
            ]
            for spend in (100, 220)
            for a in counts[3:]
            for b in counts[3:]
            for x, y in ((0.9, 0.7), (0.5, 0.35), (0.2, 0.1), (0.6, 0.6))
        ]
        targets = 0
        for call, found in zip(plain + graded, ask(plain + graded), strict=True):
            for part in (found.get("cost"), found.get("quality")):
                if not part or part["needed"] is None:
                    continue
                targets += 1
                with self.subTest(call):
                    # The page rounds the target to two digits.
                    size = 10 ** max(0, len(str(int(part["needed"]))) - 2)
                    shown = round(part["needed"] / size) * size
                    self.assertGreater(shown, min(found["leads"]))
        self.assertGreater(targets, 300)

    def test_the_lead_target_settles_it_about_3_times_in_4(self):
        # Every likely result for two ads with the front page's shares and 104 leads each.
        n, low, high = 104, 57 / 119, 61 / 91

        def likely(p):
            odds = [comb(n, k) * p**k * (1 - p) ** (n - k) for k in range(n + 1)]
            return [(k, w) for k, w in enumerate(odds) if w > 1e-6]

        pairs = [(a, b, v * w) for a, v in likely(low) for b, w in likely(high)]
        chances = ask([["share", a, n, b, n] for a, b, _ in pairs])
        clear = sum(w for (_, _, w), p in zip(pairs, chances, strict=True) if p < 0.05)
        self.assertAlmostEqual(clear, 0.75, delta=0.05)

    def test_part_leads_keep_their_exact_cost(self):
        [found] = ask(
            [["compare", {"spend": 100, "leads": 2.5}, {"spend": 100, "leads": 4}]]
        )
        self.assertEqual([found["cost"]["a"], found["cost"]["b"]], [40, 25])

    def test_absurd_counts_are_refused_instead_of_freezing_the_page(self):
        [found] = ask(
            [["compare", {"spend": 9, "leads": 10**15}, {"spend": 9, "leads": 4}]]
        )
        self.assertEqual(found["status"], "large")

    def test_an_ad_without_results_can_still_lose_clearly(self):
        few, many = ask(
            [
                ["compare", {"spend": 50, "leads": 0}, {"spend": 50, "leads": 3}],
                ["compare", {"spend": 50, "leads": 0}, {"spend": 50, "leads": 12}],
            ]
        )
        self.assertFalse(few["cost"]["clear"])
        self.assertTrue(many["cost"]["clear"])
        self.assertIsNone(few["cost"]["needed"])

    def test_chance_is_worded_as_times_in_100(self):
        cases = {
            0.0004: "less than 1 time in 1,000",
            0.0075: "less than 1 time in 100",
            0.012: "about 1 time in 100",
            0.046: "just under 5 times in 100",
            0.0503: "just over 5 times in 100",
            0.06: "about 6 times in 100",
            0.077: "about 8 times in 100",
            0.98: "about 98 times in 100",
            0.999: "almost every time",
        }
        self.assertEqual(ask([["often", p] for p in cases]), list(cases.values()))
