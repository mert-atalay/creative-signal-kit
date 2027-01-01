"""What a row of several ads says: a count of its ads' answers, and maybe a lead.

Every expected value here was worked out by hand or by `Oracle` below. That is a second
way to the same rule with exact fractions. It reads plain lists and uses nothing from the
kit. Python and the page's own code both have to agree with it. All ads are fictional.
"""

import copy
import json
import random
import re
from functools import cache
from fractions import Fraction
from math import comb, exp, fsum, lgamma, log
from pathlib import Path
from unittest import TestCase

from page_numbers import looks
from test_ad_groups import BRAND, GUIDE, ad, day
from test_same_numbers import LISTS, Same
from test_same_numbers import account as odd_account
from src.creative_signal import ad_days, ad_groups, ad_ideas, ad_patterns, ad_status
from src.creative_signal.ads_data import figures

FILE = Path(__file__).parent / "cases" / "clear_results.json"
CASES = json.loads(FILE.read_text(encoding="utf8"))["groups"]
THEME, LOOK, HOOK = "messaging_theme", "visual_format", "hook_tactic"
IN, OUT = "orientation", "materials"  # Most tests are about the first of these.
SCENE, STEPS = "still_scene", "step_sequence"
MILLION = 10**6
NAMES = dict(good="Worth a test", costly="Often costs more", usual="No pattern")
FIELDS = {"key", "name", "why", "tally", "says", "ads", "judged"}
FIELDS |= {"cheaper_half", "dearer_half"}
NEVER = r"(?i)works? well|significan|confiden|p-value|posterior|winner|—"


# Ads in plain words. A day is its spend, its results and if somebody knows them.


def part(spend, results, length=10, **labels):
    """One version: everything on its first day, and nothing on the others."""
    days = [(spend, results, False)] + [("0.00", 0, False)] * (length - 1)
    return dict(days=days, labels=labels.pop("labels", labels))


def one(
    spend, results, theme=None, length=10, *, campaign="Autumn", running=True, **more
):
    """An ad with one version. Without a theme it has no labels at all."""
    kind, mixed = more.pop("kind", "static"), more.pop("mixed", False)
    head = more.pop("head", "")
    labels = {THEME: theme, **more} if theme or more else None
    version = part(spend, results, length, labels=labels)
    version.update(kind=kind, mixed=mixed, head=head)
    return dict(versions=[version], campaign=campaign, running=running)


def edited(first, second, **more):
    """An ad that somebody changed after the first version."""
    for version in (first, second):
        version.update(kind=version.get("kind", "static"), mixed=False, head="")
    return dict(dict(campaign="Autumn", running=True), versions=[first, second], **more)


def same(count, spend, results, theme=None, length=10, **more):
    return [one(spend, results, theme, length, **more) for _ in range(count)]


def line(results, theme=None, spend="400.00", length=10, **more):
    """One ad for each number of results, all with the same spend."""
    return [one(spend, n, theme, length, **more) for n in results]


def build(plain):
    """The same ads as the kit loads them."""
    ads = []
    for n, row in enumerate(plain, 1):
        days = [
            day(spend, leads=results, **(dict(unknown=True) if unknown else {}))
            for version in row["versions"]
            for spend, results, unknown in version["days"]
        ]
        made = ad(n, days, campaign=row["campaign"], running=row["running"])
        (base,), keys, start = made["versions"], list(made["daily"]), 0
        made["versions"] = []
        for k, version in enumerate(row["versions"], 1):
            labels = version["labels"]
            found = labels is not None and {
                axis: dict(zip(("state", "value"), _said(value)), seen=[])
                for axis, value in labels.items()
                if value
            }
            on = keys[start : start + len(version["days"])]
            start += len(on)
            made["versions"].append(
                dict(
                    base,
                    name=base["name"] + (f"-v{k}" if k > 1 else ""),
                    n=k,
                    on=on,
                    days=len(on),
                    sums=ad_groups.sums(made["daily"][key] for key in on),
                    labels=found or None,
                    format="mixed" if version["mixed"] else version["kind"],
                    mixed="mixed" if version["mixed"] else None,
                    headline=version["head"],
                    text="",
                )
            )
        ads.append(dict(made, kind=made["versions"][-1]["format"]))
    return ads


def _said(value):
    return value if isinstance(value, tuple) else ("sure", value)


# The rule again, from the specification and with nothing from the kit.


@cache
def micros(text):
    return int(Fraction(text) * MILLION)


def luck(N, H, n, k):
    """Both whole numbers of the chance that k or more of n ads are among these H."""
    some = range(max(k, 0), min(H, n) + 1)
    return sum(comb(H, i) * comb(N - H, n - i) for i in some), comb(N, n)


def rare(*numbers):
    some, all_ = luck(*numbers)
    return 20 * some <= all_


class Oracle:
    def __init__(self, plain, settings=None, *, first=1, last=99):
        self.goal = (settings or {}).get("goal")
        self.own = (settings or {}).get("minimum")
        self.ads = {}
        for n, row in enumerate(plain, 1):
            versions, at = [], 0
            for version in row["versions"]:
                some = [(k, *cells) for k, cells in enumerate(version["days"], at + 1)]
                at += len(some)
                some = [cells for cells in some if first <= cells[0] <= last]
                if some:
                    versions.append(dict(version, days=some))
            if versions:
                self.ads[n] = versions
        everyone = [
            cells for some in self.ads.values() for v in some for cells in v["days"]
        ]
        measured = {cells[0] for cells in everyone if cells[2] is not None}
        count = len(measured or {cells[0] for cells in everyone})
        self.quick = 0 if self.own or count > 7 else count
        self.whole = {n: self.add(some) for n, some in self.ads.items()}
        self.pool = {
            n: (row["paid"], row["count"])
            for n, row in self.whole.items()
            if row["known"] and not row["unknown"] and not row["blank"]
        }
        self.paid = sum(paid for paid, _ in self.pool.values())
        self.count = sum(count for _, count in self.pool.values())
        self.rule = bool(self.paid and (self.count or self.own and self.goal))
        if self.own:
            self.minimum = micros(self.own)
        elif self.rule:
            enough = Fraction(5 * self.paid, self.count * MILLION)
            self.minimum = round(enough, 0 if enough >= 10 else 2) * MILLION
        self.seen = {}

    @staticmethod
    def add(versions):
        days = [cells for version in versions for cells in version["days"]]
        known = [cells for cells in days if cells[2] is not None]
        return dict(
            days=len(days),
            known=len(known),
            count=sum(cells[2] for cells in known),
            paid=sum(micros(cells[1] or "0") for cells in known),
            spend=sum(micros(cells[1] or "0") for cells in days),
            blank=any(cells[1] is None for cells in days),
            unknown=any(cells[3] for cells in days),
        )

    def fair(self, row):
        """Complete numbers and enough spend, so an ad can be ranked."""
        few = not self.own and row["known"] < row["days"] and row["known"] <= 7
        gone = row["blank"] or row["unknown"] or not row["known"] or few
        return not gone and min(row["paid"], row["spend"]) >= self.minimum

    def verdict(self, n, row):
        """What one ad says by itself. The specification of single ads has the steps."""
        key = n, *row.values()
        if key not in self.seen:
            self.seen[key] = self._verdict(n, row)
        return self.seen[key]

    def _verdict(self, n, row):
        if self.quick or not self.fair(row):
            return "early"
        paid, count = row["paid"], row["count"]
        if self.goal:
            goal = micros(self.goal)
            expected = Fraction(paid, goal)
            if count and paid <= goal * count:
                return "good" if poisson(expected, count, Fraction(6, 5)) else "open"
            if 5 * paid >= 6 * goal * count:
                return "costly" if poisson(expected, count, 1, False) else "open"
            return "usual" if expected + 8 >= 43 else "open"
        own, came = self.pool.get(n, (0, 0))
        spend, others = self.paid - own, self.count - came
        if not spend or not others:
            return "early"
        expected = Fraction(paid * others, spend)
        cheaper, dearer = binomial(expected, count, others)
        if count and 5 * expected <= 4 * count:
            return "good" if cheaper else "open"
        if 5 * expected >= 6 * count:
            return "costly" if dearer else "open"
        enough = 1 / (1 / (expected + 8) + Fraction(1, others)) >= 43
        return "usual" if enough or cheaper or dearer else "open"

    def row(self, fits):
        """The answer for all versions that fit, or None if there is no rule."""
        if not self.rule:
            return None
        mine = {
            n: self.add(some)
            for n, versions in self.ads.items()
            if (some := [version for version in versions if fits(version)])
        }
        tally = dict.fromkeys(("good", "usual", "costly", "early", "open"), 0)
        for n, row in mine.items():
            tally[self.verdict(n, row)] += 1
        ranked = [
            (Fraction(row["paid"], row["count"]) if row["count"] else None, n, row)
            for n, row in (self.whole | mine).items()
            if self.fair(row)
        ]
        # Brute force. Each ad counts who is cheaper, who is dearer and who is the same.
        below = lambda a, b: a is not None and (b is None or a < b)
        N, sides = len(ranked), ([], [])
        half = N // 2
        for cost, n, _ in ranked:
            less = sum(below(other, cost) for other, *_ in ranked)
            more = sum(below(cost, other) for other, *_ in ranked)
            # All places that ads of this cost take are on one side of the border.
            if N - more <= half:
                sides[0].append(n)
            if N - less <= half:
                sides[1].append(n)
        label = [row for _, n, row in ranked if n in mine]
        rest = [row for _, n, row in ranked if n not in mine]
        cheap, dear = (sum(n in mine for n in side) for side in sides)
        key = "usual"
        if self.quick or len(label) < 5 or not rest:
            key = "early"
        else:
            add = lambda rows, name: sum(row[name] for row in rows)
            left = add(label, "paid") * add(rest, "count")
            right = add(rest, "paid") * add(label, "count")
            if 5 * left <= 4 * right and rare(N, len(sides[0]), len(label), cheap):
                key = "good"
            elif 5 * left >= 6 * right and rare(N, len(sides[1]), len(label), dear):
                key = "costly"
        early = "Too early to say" if self.quick else "Too few ads"
        found = dict(key=key, name=NAMES.get(key, early), tally=tally, ads=len(mine))
        if not self.quick:  # Nobody says what the other three are after a few days.
            found.update(judged=len(label), cheaper_half=cheap, dearer_half=dear)
        return found


def sure(chance, exact):
    """If a chance is 0.9 or more. Close to that, only the exact one can tell."""
    return exact() if abs(chance - 0.9) < 1e-7 else chance > 0.9


def binomial(expected, count, others):
    """If an ad is clearly cheaper, and if it's clearly dearer, than the others."""
    top, share = count + 7, (expected + 8) / (expected + 8 + others)
    tries = top + others
    p, q = log(share), log(1 - share)
    ways = lambda i: lgamma(tries + 1) - lgamma(i + 1) - lgamma(tries - i + 1)
    terms = lambda some: fsum(exp(ways(i) + i * p + (tries - i) * q) for i in some)

    def exact(some):
        a, b = share.numerator, share.denominator
        found = sum(comb(tries, i) * a**i * (b - a) ** (tries - i) for i in some)
        return 10 * found >= 9 * b**tries

    low, high = range(top + 1), range(top + 1, tries + 1)
    return tuple(sure(terms(some), lambda: exact(some)) for some in (low, high))


def poisson(expected, count, times, cheaper=True):
    """The same next to a fixed cost."""
    mean = float((expected + 8) / times)
    low = fsum(exp(i * log(mean) - mean - lgamma(i + 1)) for i in range(count + 8))
    chance = low if cheaper else 1 - low
    assert abs(chance - 0.9) > 1e-7, "Choose other numbers. This is too close to tell."
    return chance > 0.9


# Both sides of the kit.


def from_python(ads, settings, choice, groups):
    choice = dict(choice)
    first, last = choice.pop("first", None), choice.pop("last", None)
    kind = choice.pop("kind", None)
    fit = ad_days.fitting(ad_days.fitting(ads, **choice), kind=kind)
    shown = ad_days.within(fit, first, last) if first else fit
    some = bool(first or kind or len(fit) < len(ads))
    quick = ad_status.quick_look(shown)
    rule = ad_status.rule(shown, settings, quick, some=some)
    judge = ad_patterns.judge(shown, rule)
    pages = ad_groups.axes(shown, BRAND, GUIDE, LISTS, every=ads, judge=judge)
    span = [first, last] if first else ad_days.loaded(ads)
    return dict(
        pages={
            page["key"]: {row["value"]: row["status"] for row in page["groups"]}
            for page in pages
        },
        looks=ad_ideas.by_look(shown, rule, BRAND, GUIDE),
        words=ad_ideas.repeated(shown, ad_ideas.wordings(ads), rule),
        detail=[
            ad_status.detail(shown, *group, rule, span, BRAND, GUIDE)["pairs"]
            for group in groups
        ],
    )


def from_page(view):
    return dict(
        pages={
            key: {row["value"]: row["status"] for row in rows}
            for key, rows in view["pages"].items()
        },
        looks=view["looks"],
        words=view["words"],
        detail=[found["pairs"] for found in view["detail"]],
    )


class Both(Same, TestCase):
    """Ask Python and the page the same, and compare them before anything else."""

    maxDiff = 2000

    def views(self, cases, groups=((THEME, IN),)):
        """Each case is ads, settings and a choice. The last two can be left out."""
        cases = [(*case, {}, {})[:3] for case in cases]
        calls = []
        for ads, settings, choice in cases:
            said = dict(choice)
            if "kind" in said:  # The page names a kind the way a person sees it.
                said["kind"] = ad_groups.FORMATS[said["kind"]]
            settings = dict(settings, currency="USD")
            calls.append([figures(ads, BRAND, GUIDE, LISTS, settings), said])
        pages = looks(calls, groups)
        for (ads, settings, choice), page in zip(cases, pages, strict=True):
            settings = dict(settings, currency="USD")
            python = from_python(ads, settings, choice, groups)
            self.compare(python, from_page(page), f"{choice}")
            yield python

    def view(self, plain, settings=None, **choice):
        return next(self.views([(build(plain), settings or {}, choice)]))

    def themes(self, plain, settings=None, **choice):
        return self.view(plain, settings, **choice)["pages"][THEME]

    def status(self, plain, settings=None, **choice):
        return self.themes(plain, settings, **choice)[IN]

    def statuses(self, *cases):
        """The first theme of several accounts, from one run of the page."""
        some = [(build(plain), *more) for plain, *more in cases]
        return [view["pages"][THEME][IN] for view in self.views(some)]

    def check(self, status, want=None, **more):
        """`halves` stands for both of its numbers. A tally can leave out the zeros."""
        want = dict(want or {}, **more)
        self.assertIsNotNone(status)
        self.assertLessEqual(FIELDS, set(status))
        if halves := want.pop("halves", None):
            want.update(cheaper_half=halves[0], dearer_half=halves[1])
        if "tally" in want:
            keys = ("good", "usual", "costly", "early", "open")
            want["tally"] = dict.fromkeys(keys, 0) | want["tally"]
        self.assertEqual({key: status[key] for key in want}, want, status)
        self.words(status)

    def words(self, status):
        """What the sentences have to say, whatever their words are."""
        tally, ads = status["tally"], status["ads"]
        self.assertEqual(sum(tally.values()), ads)
        names = (NAMES[status["key"]],) if status["key"] in NAMES else ()
        self.assertIn(status["name"], names or ("Too few ads", "Too early to say"))
        self.assertRegex(status["says"], rf"^{ads} ad{'' if ads == 1 else 's'}\b")
        if "all" not in status["says"]:
            said = sorted(map(int, re.findall(r"\d+", status["says"])[1:]))
            self.assertEqual(said, sorted(filter(None, tally.values())), status)
        for key, verb in (("good", r"works? well"), ("costly", r"costs? more")):
            found = re.search(verb, status["says"]) is not None
            self.assertEqual(found, tally[key] > 0, status["says"])
        self.assertTrue(status["why"].strip())
        self.assertNotRegex(status["why"], NEVER)
        self.assertNotRegex(status["says"], r"(?i)—|significan|confiden|p-value")
        side = dict(good="cheaper", costly="dearer").get(status["key"])
        if side:
            self.assertIn(f"{side} half", status["why"])
            self.assertIn("Meta", status["why"])  # It chose who saw each ad.
            self.assertIn("test", status["why"])
            numbers = re.findall(r"\d+", status["why"])
            for number in (status[f"{side}_half"], status["judged"]):
                self.assertIn(str(number), numbers)


FIVE = [30, 29, 28, 31, 27]  # Cheaper than each of the seven others.
SEVEN = [20, 19, 18, 21, 22, 17, 16]
LEAD = line(FIVE, IN) + line(SEVEN, OUT)  # The smallest pattern in twelve ads.


class FixedCases(Both):
    def test_the_ten_accounts(self):
        cases = []
        for case in CASES:
            rows = case["ads"]
            self.assertEqual([r["ad"] for r in rows], sorted(r["ad"] for r in rows))
            cases.append(
                [one(r["spend"], r["results"], IN if r["label"] else OUT) for r in rows]
            )
        self.assertEqual(len(cases), 10)
        found = self.statuses(*((plain,) for plain in cases))
        for case, plain, status in zip(CASES, cases, found, strict=True):
            with self.subTest(case["name"]):
                want = {k: case[k] for k in ("judged", "cheaper_half", "dearer_half")}
                want.update(key=case["want"], tally=case["own_verdicts"])
                self.check(status, want, ads=sum(r["label"] for r in case["ads"]))
                # The second way to the rule has to fit the fixed numbers too.
                fits = lambda version: version["labels"][THEME] == IN
                self.check(status, Oracle(plain).row(fits))

    def test_the_luck_in_the_fixed_cases(self):
        """So the ten accounts also prove the sum that the other tests here use."""
        for case in CASES:
            if case["luck"] is None:
                continue
            total = lambda label, key: sum(
                float(r[key]) for r in case["ads"] if r["label"] is label
            )
            group, rest = (
                total(label, "spend") / total(label, "results")
                for label in (True, False)
            )
            side = "cheaper_half" if group < rest else "dearer_half"
            N = len(case["ads"])
            # In one account, nine ads cost the same as the middle. One is cheaper.
            H = {"the middle is a tie": 1}.get(case["name"], N // 2)
            some, all_ = luck(N, H, case["judged"], case[side])
            self.assertAlmostEqual(some / all_, case["luck"], 6, case["name"])

    def test_the_sentence_of_the_first_account(self):
        rows = CASES[0]["ads"]
        status = self.status(
            [one(r["spend"], r["results"], IN if r["label"] else OUT) for r in rows]
        )
        self.assertEqual(
            status["says"], "8 ads: 3 work well, 1 costs more, 4 not clear yet."
        )
        self.assertRegex(status["why"], r"\b7 of the 8 ads\b")

    def test_one_giant_ad_makes_no_lead(self):
        """It has 900 of the 985 results. All together, its group costs far less."""
        case = next(case for case in CASES if case["name"] == "one big ad")
        rows = [row for row in case["ads"] if row["label"]]
        self.assertEqual(sum(row["results"] for row in rows), 985)
        status = self.status(
            [
                one(r["spend"], r["results"], IN if r["label"] else OUT)
                for r in case["ads"]
            ]
        )
        self.check(status, key="usual", halves=(1, 7), tally=dict(good=1, costly=7))


class Halves(Both):
    def test_who_is_in_which_half(self):
        """All ads spent the same, so more results are cheaper. None are the dearest."""
        cases = (
            # An even number, and nobody at the border costs the same.
            ("even", [30, 29, 28, 16, 15], [27, 26, 25, 20, 19, 18, 17], (3, 2)),
            # Places six and seven cost the same. Each half keeps five ads.
            ("even, a tie", [30, 29, 28, 27, 26, 20], [20, 19, 18, 17, 16, 15], (5, 0)),
            (
                "even, its other side",
                [30, 20, 20, 16, 15],
                [29, 28, 27, 26, 19, 18, 17],
                (1, 2),
            ),
            # Two that cost the same inside a half change nothing.
            (
                "a tie inside a half",
                [30, 30, 29, 16, 16],
                [28, 27, 26, 20, 19, 18, 17],
                (3, 2),
            ),
            # The ad in the middle of thirteen is in neither half.
            ("odd", [30, 29, 28, 27, 24], [26, 25, 20, 19, 18, 17, 16, 15], (4, 0)),
            # It costs the same as the last one of the cheaper half only.
            (
                "odd, a tie before",
                [25, 25, 20, 19, 18],
                [30, 29, 28, 27, 26, 17, 16, 15],
                (0, 3),
            ),
            # It costs the same as the first one of the dearer half only.
            (
                "odd, a tie behind",
                [28, 26, 25, 24, 24],
                [30, 29, 27, 19, 18, 17, 16, 15],
                (3, 0),
            ),
            # On both sides, and far into the halves.
            (
                "odd, a tie on both sides",
                [30, 24, 24, 24, 15],
                [24, 24, 24, 24, 24, 16, 17, 29],
                (1, 1),
            ),
            ("everything is the same", [20] * 6, [20] * 6, (0, 0)),
            ("the same, odd", [20] * 6, [20] * 7, (0, 0)),
            # Nobody knows which of several ads without a result is the dearest.
            ("seven without a result", [30, 29, 28, 27, 26], [0] * 7, (5, 0)),
            (
                "six without a result",
                [0, 0, 0, 0, 0],
                [20, 21, 22, 23, 24, 25, 0],
                (0, 5),
            ),
            ("one without a result", [0, 20, 20, 20, 20], [20] * 7, (0, 1)),
        )
        plains = [line(mine, IN) + line(rest, OUT) for _, mine, rest, _ in cases]
        settings = dict(minimum="50")  # So the average leaves nobody out.
        found = self.statuses(*((plain, settings) for plain in plains))
        for (name, mine, _, halves), plain, status in zip(cases, plains, found):
            with self.subTest(name):
                self.check(status, judged=len(mine), halves=halves)
                fits = lambda version: version["labels"][THEME] == IN
                self.check(status, Oracle(plain, settings).row(fits))

    def test_a_cost_is_the_same_only_if_it_is_exactly_the_same(self):
        middle = lambda one_, other: (
            line([30, 29, 28, 27, 26], IN)
            + [one_, other]
            + line([11, 10, 9, 8, 7], OUT)
        )
        mine = lambda spend, results: one(spend, results, IN)
        rest = lambda spend, results: one(spend, results, OUT)
        cases = (
            # 100 / 3 and 200 / 6 are the same, and have no end as a decimal number.
            (mine("100.00", 3), rest("200.00", 6), (5, 0)),
            # They look the same with two places. One is cheaper by a tiny bit.
            (mine("400.000000", 12), rest("400.000001", 12), (6, 0)),
            (mine("400.000001", 12), rest("400.000000", 12), (5, 1)),
            # A third number for the same: ten results for 333.333333, or a bit less.
            (mine("333.333333", 10), rest("666.666666", 20), (5, 0)),
            (mine("333.333333", 10), rest("666.666667", 20), (6, 0)),
        )
        settings = dict(minimum="50")
        found = self.statuses(*((middle(a, b), settings) for a, b, _ in cases))
        for (*_, halves), status in zip(cases, found, strict=True):
            self.check(status, judged=6, halves=halves)

    def test_the_spend_does_not_rank_ads_without_results(self):
        """One of the seven is in the group and spent the least. It’s no cheaper."""
        plain = line([30, 29, 28, 27, 26, 0], IN)
        plain += [one(f"{n}00.00", 0, OUT) for n in range(5, 11)]
        status = self.status(plain, dict(minimum="50"))
        self.check(status, key="good", judged=6, halves=(5, 0))

    def test_the_order_of_the_ads_changes_nothing(self):
        plain = line([30, 24, 24, 24, 15, 0], IN) + line([24, 24, 17, 29, 0, 0], OUT)
        want = self.status(plain, dict(minimum="50"))
        mix = random.Random(5)
        for _ in range(3):
            mix.shuffle(plain)
            self.assertEqual(self.status(plain, dict(minimum="50")), want)


def cheap_ads(N, H, n, k):
    """An account where k of the n labelled ads are among the H cheapest of N.

    All others cost the same. So the cheaper half has these H ads, also if that's less
    than half of all.
    """
    top = [one("400.00", 400 + i, IN if i < k else OUT) for i in range(H)]
    return top + [one("400.00", 20, IN if i < n - k else OUT) for i in range(N - H)]


def dear_ads(N, H, n, k):
    top = [one("400.00", 1 + i, IN if i < k else OUT) for i in range(H)]
    return top + [one("400.00", 400, IN if i < n - k else OUT) for i in range(N - H)]


class Luck(Both):
    def both_sides(self, rows):
        """Each row has N, H, n and k, and if luck does that rarely enough."""
        settings = dict(minimum="1")
        cases = [
            (made(*numbers), settings)
            for numbers, _ in rows
            for made in (cheap_ads, dear_ads)
        ]
        found = iter(self.statuses(*cases))
        for (N, H, n, k), clear in rows:
            for key, side in (("good", 0), ("costly", 1)):
                with self.subTest(N=N, H=H, n=n, k=k, key=key):
                    # The ads that cost the same are a half of their own, or in none.
                    rest = n - k if N == 2 * H else 0
                    halves = (k, rest) if side == 0 else (rest, k)
                    want = key if clear else "usual"
                    self.check(next(found), key=want, judged=n, halves=halves)

    def test_exactly_five_in_a_hundred_is_rare_enough(self):
        self.assertEqual(luck(25, 2, 6, 2), (8855, 177100))
        self.assertEqual(20 * 8855, 177100)
        self.both_sides([((25, 2, 6, 2), True)])

    def test_right_next_to_five_in_a_hundred(self):
        """Both are 5% when rounded. Only the first one is rare enough."""
        self.assertEqual(luck(31, 12, 19, 10), (7054320, 141120525))
        self.assertEqual(20 * 7054320 - 141120525, -34125)  # 4.9988 in 100.
        self.assertEqual(luck(31, 15, 24, 14), (131560, 2629575))
        self.assertEqual(20 * 131560 - 2629575, 1625)  # 5.0031 in 100.
        self.both_sides([((31, 12, 19, 10), True), ((31, 15, 24, 14), False)])

    def test_every_number_in_many_ads(self):
        """Here the whole numbers are far above what a page can count without BigInt."""
        rows = []
        for N, n in ((12, 5), (13, 6), (20, 8), (80, 40), (101, 30)):
            H = N // 2
            first = next(k for k in range(n + 1) if rare(N, H, n, k))
            rows += [((N, H, n, first), True), ((N, H, n, first - 1), False)]
        self.assertGreater(comb(80, 40), 2**53)
        self.both_sides(rows)

    def test_a_half_that_a_tie_made_small_counts_as_it_is(self):
        """Two of two in the cheaper half is rare only if it really has two ads."""
        self.assertFalse(rare(12, 2, 5, 2))
        self.assertTrue(rare(12, 5, 5, 5))
        self.both_sides([((12, 2, 5, 2), False), ((12, 5, 5, 5), True)])


class Costs(Both):
    def account(self, mine, rest, last=None, results=(50, 40)):
        """Five ads next to seven. `last` is what the fifth one spent."""
        group = same(4, mine, results[0], IN) + [one(last or mine, results[0], IN)]
        return group + same(7, rest, results[1], OUT)

    def test_eighty_and_a_hundred_and_twenty_percent(self):
        cases = (
            (self.account("400.00", "400.00"), "good"),  # 8.00 next to 10.00.
            (self.account("400.00", "400.00", "400.000001"), "usual"),
            (self.account("400.00", "400.00", "399.999999"), "good"),
            # 12.00 next to 10.00.
            (self.account("480.00", "400.00", results=(40, 40)), "costly"),
            (self.account("480.00", "400.00", "479.999999", (40, 40)), "usual"),
            (self.account("480.00", "400.00", "480.000001", (40, 40)), "costly"),
            # The same for less than a cent.
            (self.account("0.40", "0.40", results=(50, 40)), "good"),
            (self.account("0.40", "0.40", "0.400001"), "usual"),
            (self.account("4.00", "4.00", results=(5000, 4000)), "good"),
            (self.account("4.00", "4.00", "4.000001", (5000, 4000)), "usual"),
        )
        found = self.statuses(*((plain,) for plain, _ in cases))
        for (_, key), status in zip(cases, found, strict=True):
            side = (5, 0) if status["cheaper_half"] else (0, 5)
            self.check(status, key=key, judged=5, halves=side)

    def test_what_the_ads_cost_together_and_not_on_average(self):
        """All money divided by all results. Here the mean of the five costs is lower."""
        mine = [one("4000.00", 190, IN), *same(4, "400.00", 40, IN)]
        plain = mine + same(7, "400.00", 20, OUT)
        # 5600 for 350 results is 16.00, exactly 80% of 20.00.
        self.check(self.status(plain), key="good", halves=(4, 1))
        mine[0] = one("4000.000001", 190, IN)
        self.check(self.status(mine + plain[5:]), key="usual")

    def test_very_large_amounts_and_counts(self):
        """One millionth of a hundred billion. A page number has no place for that."""
        big, million = "100000000000.000000", 10**6
        less, eighty = "99999999999.999999", "80000000000.000000"
        self.assertEqual(float(micros(less)), float(micros(big)))
        account = lambda mine, last=None: self.account(mine, big, last, (million,) * 2)
        cases = (
            (account(eighty), "good", (5, 0)),
            (account(eighty, "80000000000.000001"), "usual", (5, 0)),
            (account("120000000000.000000"), "costly", (0, 5)),
            (account("120000000000.000000", "119999999999.999999"), "usual", (0, 5)),
            (account(less), "usual", (5, 0)),  # Each of them is cheaper by that bit.
            (account(big), "usual", (0, 0)),
        )
        found = self.statuses(*((plain,) for plain, *_ in cases))
        for (_, key, halves), status in zip(cases, found, strict=True):
            self.check(status, key=key, judged=5, halves=halves)

    def test_free_results_are_not_ranked(self):
        """They spent less than the minimum, as for a single ad."""
        plain = same(5, "0.00", 50, IN) + line(SEVEN, OUT)
        want = dict(key="early", name="Too few ads", ads=5, judged=0, halves=(0, 0))
        self.check(self.status(plain), want, tally=dict(early=5))
        # Nor do they push the ones with a cost out of the cheaper half.
        plain = line(FIVE, IN) + line(SEVEN, OUT) + same(9, "0.00", 50, OUT)
        self.check(self.status(plain, dict(minimum="50")), key="good", halves=(5, 0))

    def test_results_for_less_than_a_cent(self):
        mine = [one("10.00", 4000 + n, IN) for n in range(5)]
        rest = [one("10.00", 2400 + n, OUT) for n in range(7)]
        want = dict(key="good", ads=5, judged=5, halves=(5, 0), tally=dict(good=5))
        self.check(self.status(mine + rest), want)


class WhoCounts(Both):
    def test_five_ads_with_the_label_are_enough_and_four_are_not(self):
        cases = (
            (line(FIVE, IN) + line(SEVEN, OUT), "good", 5),
            (line(FIVE[:4], IN) + line(SEVEN, OUT), "early", 4),
            (line(FIVE[:1], IN) + line(SEVEN, OUT), "early", 1),
            # One other ad is enough to compare with. Here luck does it too often.
            (line(FIVE, IN) + line([20], OUT), "usual", 5),
        )
        found = self.statuses(*((plain,) for plain, *_ in cases))
        for (_, key, judged), status in zip(cases, found, strict=True):
            self.check(status, key=key, ads=judged, judged=judged)
            if key == "early":
                self.assertEqual(status["name"], "Too few ads")

    def test_nobody_outside_the_group(self):
        """Also if there are others, but none of them can be ranked."""
        alone = line([30, 29, 28, 27, 26, 20], IN)
        cases = (
            (alone,),
            (alone + [one("20.00", 4, OUT)],),
            (alone + [one(None, 4, OUT)],),
        )
        for status in self.statuses(*cases):
            want = dict(key="early", name="Too few ads", ads=6, judged=6)
            self.check(status, want, halves=(3, 3))

    def with_last(self, version):
        """Four ads of the group, one more, and the seven others."""
        last = dict(one("1.00", 1, IN), versions=[version])
        return line(FIVE[:4], IN) + [last] + line(SEVEN, OUT)

    def odd(self, days):
        return dict(
            part("0", 0, labels={THEME: IN}),
            days=days,
            kind="static",
            mixed=False,
            head="",
        )

    def test_an_ad_without_a_fair_chance_is_counted_and_not_ranked(self):
        zero = ("0.00", 0, False)
        full = [("400.00", 27, False)] + [zero] * 9
        cases = dict(
            complete=(full, 5),
            little_spend=([("60.00", 27, False)] + [zero] * 9, 4),
            no_spend_on_one_day=(full[:9] + [(None, 0, False)], 4),
            no_results_on_one_day=(full[:9] + [("0.00", None, True)], 4),
            # Seven days with results and three without, and nobody calls them unknown.
            results_on_few_days=(full[:7] + [("0.00", None, False)] * 3, 4),
            # Most of its spend is from days without the column for results.
            spend_without_results=(
                [("20.00", 27, False), *[zero] * 7, ("380.00", None, False), zero],
                4,
            ),
            no_results_at_all=([("40.00", None, False)] * 10, 4),
        )
        plains = [self.with_last(self.odd(days)) for days, _ in cases.values()]
        found = self.statuses(*((plain,) for plain in plains))
        fits = lambda version: version["labels"][THEME] == IN
        for (name, (_, judged)), plain, status in zip(cases.items(), plains, found):
            with self.subTest(name):
                key = "good" if judged == 5 else "early"
                self.check(status, key=key, ads=5, judged=judged)
                self.assertEqual(status["tally"]["early"], 5 - judged)
                self.check(status, Oracle(plain).row(fits))

    def test_the_minimum_itself_is_enough(self):
        for spend, judged in (("400.00", 5), ("399.999999", 4), ("400.000001", 5)):
            plain = self.with_last(
                self.odd([(spend, 27, False)] + [("0.00", 0, False)] * 9)
            )
            status = self.status(plain, dict(minimum="400"))
            self.check(status, ads=5, judged=judged)
            self.assertEqual(status["tally"]["early"], 5 - judged)

    def test_an_ad_with_nothing_to_compare_it_with_still_has_a_cost(self):
        """Only one ad has results. By itself it's too early. Its place is clear."""
        plain = [one("400.00", 40, IN), *same(5, "400.00", 0, IN)]
        plain += same(6, "400.00", 0, OUT)
        status = self.status(plain, dict(minimum="50"))
        # The others spent 4,400 for 40 results. So 400 would bring about 3 or 4, and
        # none at all can still be luck.
        tally = dict(early=1, open=5)
        self.check(status, ads=6, judged=6, halves=(1, 0), key="usual", tally=tally)

    def test_no_results_anywhere_and_a_goal(self):
        """There is no average. A goal and an own amount still judge each ad."""
        plain = same(6, "600.00", 0, IN) + same(6, "600.00", 0, OUT)
        status = self.status(plain, dict(minimum="200", goal="30"))
        want = dict(key="usual", ads=6, judged=6, halves=(0, 0), tally=dict(costly=6))
        self.check(status, want)

    def test_ads_without_a_clear_label_get_no_answer_and_count_as_others(self):
        unclear = [("check", IN), ("unclear", IN), None, ("check", OUT)]
        rest = [
            one("400.00", results, unclear[n % 4])
            for n, results in enumerate(SEVEN[:6])
        ]
        rest.append(one("400.00", SEVEN[6], mixed=True))  # It differs by placement.
        view = self.view(line(FIVE, IN) + rest)
        themes = view["pages"][THEME]
        self.check(themes.pop(IN), key="good", ads=5, judged=5, halves=(5, 0))
        self.assertEqual(themes, {"@check": None, "@unclear": None, "@none": None})
        self.assertIsNone(view["pages"]["page"]["@nolink"])

    def test_without_a_rule_nothing_has_an_answer(self):
        labels = {LOOK: SCENE, "head": "Come and see"}
        view = self.view(
            same(6, "400.00", 0, IN, **labels) + same(6, "400.00", 0, OUT, **labels)
        )
        for page in view["pages"].values():
            self.assertEqual(set(page.values()) - {None}, set())
        cells = [cell for row in view["looks"]["rows"] for cell in row["cells"]]
        rows = [*cells, *view["words"]["headline"], *view["detail"][0][LOOK]]
        self.assertEqual([row["status"] for row in rows], [None] * 4)


class Versions(Both):
    def version(self, spend, results, theme, **more):
        return dict(part(spend, results, 5, **{THEME: theme}), **more)

    def test_two_versions_in_one_group_are_one_ad(self):
        """Each half of the ad spent less than the minimum. Together it's enough."""
        both = [self.version("60.00", n, IN) for n in (5, 4)]
        plain = line(FIVE[:4], IN) + [edited(*both)] + line(SEVEN, OUT)
        fits = lambda version: version["labels"][THEME] == IN
        oracle = Oracle(plain)
        self.assertLess(60 * MILLION, oracle.minimum)
        self.assertLess(oracle.minimum, 120 * MILLION)
        status = self.status(plain)
        self.check(status, oracle.row(fits), key="good", ads=5, judged=5)
        self.check(status, halves=(5, 0))
        # If one of them has too little spend alone, the sum still counts.
        both[1] = self.version("0.000000", 0, IN)
        plain[4] = edited(*both)
        self.check(self.status(plain), key="early", ads=5, judged=4)

    def test_only_the_version_with_the_label_counts(self):
        """The same ad did badly before, with another label. That isn't this group."""
        old, new = self.version("4000.00", 10, OUT), self.version("400.00", 27, IN)
        for versions in ((old, new), (new, old)):
            plain = line(FIVE[:4], IN) + [edited(*map(dict, versions))]
            plain += line(SEVEN, OUT)
            found = self.themes(plain, dict(minimum="50"))
            # Twelve ads are ranked. The edited one has one place, with one number.
            self.check(found[IN], key="good", ads=5, judged=5, halves=(5, 0))
            # For the other label, the same ad stands there with its bad numbers.
            self.check(found[OUT], ads=8, judged=8, halves=(2, 6))
            for theme in (IN, OUT):
                fits = lambda version: version["labels"][THEME] == theme
                want = Oracle(plain, dict(minimum="50")).row(fits)
                self.check(found[theme], want)

    def test_an_ad_in_the_group_is_never_among_the_others(self):
        """Every ad has the label in one version. So there is nobody to compare with."""
        two = lambda n: edited(
            self.version("400.00", n, IN), self.version("400.00", 10, OUT)
        )
        status = self.status([two(n) for n in (30, 29, 28, 27, 26, 25)])
        want = dict(key="early", name="Too few ads", ads=6, judged=6, halves=(3, 3))
        self.check(status, want)
        # Nor does it come back as one of them if its part of the group is too small.
        small = [
            edited(self.version("5.00", 1, IN), self.version("900.00", n, OUT))
            for n in (40, 41)
        ]
        plain = line(FIVE, IN) + small
        self.check(self.status(plain), key="early", ads=7, judged=5, halves=(2, 2))

    def test_others_count_once_with_all_their_versions(self):
        rest = [
            edited(self.version("200.00", n, OUT), self.version("200.00", n, OUT))
            for n in (10, 9, 8, 11, 7, 6, 5)
        ]
        plain = line(FIVE, IN) + rest
        self.check(self.status(plain), key="good", judged=5, halves=(5, 0))

    def test_a_version_is_judged_without_its_own_ad(self):
        """As for a single ad. So its other version is none of the others."""
        versions = [self.version("1000.00", 100, IN), self.version("1000.00", 20, OUT)]
        plain = [edited(*versions), one("2000.00", 100, OUT)]
        found = self.themes(plain)
        self.check(found[IN], key="early", tally=dict(good=1))
        fits = lambda version: version["labels"][THEME] == OUT
        self.check(found[OUT], Oracle(plain).row(fits), key="early", ads=2)


class Judge(TestCase):
    """The function itself, with pairs that no page would give it in this order."""

    def pairs(self, ads, value=IN):
        return [
            (row["ad"], version["sums"])
            for row in ads
            for version in row["versions"]
            if version["labels"][THEME]["value"] == value
        ]

    def setUp(self):
        half = lambda n: part("200.00", n, 5, **{THEME: IN})
        self.ads = build(
            line(FIVE[:4], IN) + [edited(half(13), half(14))] + line(SEVEN, OUT)
        )
        self.rule = ad_status.rule(self.ads, {}, ad_status.quick_look(self.ads))
        self.judge = ad_patterns.judge(self.ads, self.rule)

    def test_parts_of_an_ad_can_stand_anywhere(self):
        pairs = self.pairs(self.ads)
        self.assertEqual(len(pairs), 6)
        want = self.judge(pairs)
        self.assertEqual((want["key"], want["ads"], want["judged"]), ("good", 5, 5))
        self.assertEqual(self.judge(pairs[::-1]), want)
        self.assertEqual(self.judge([pairs[5], *pairs[:5]]), want)

    def test_asking_changes_none_of_the_numbers(self):
        """One function answers every row of a page, and the page adds up after it."""
        pairs = self.pairs(self.ads)
        ads, before = copy.deepcopy(self.ads), copy.deepcopy(pairs)
        first = self.judge(pairs)
        self.judge(self.pairs(self.ads, OUT))
        self.assertEqual((pairs, self.ads), (before, ads))
        self.assertEqual(self.judge(pairs), first)

    def test_without_a_rule(self):
        self.assertIsNone(ad_patterns.judge(self.ads, None)(self.pairs(self.ads)))


class Views(Both):
    def test_a_filter_also_leaves_out_who_it_compares_with(self):
        """Twelve ads that nobody chose are cheaper than all of the others."""
        for key, mine, rest, choice in (
            ("campaign", "Autumn", "Spring", "Autumn"),
            ("running", True, False, True),
            ("kind", "video", "static", "video"),
        ):
            with self.subTest(key):
                plain = line(FIVE, IN, **{key: mine}) + line(SEVEN, OUT, **{key: mine})
                plain += same(12, "400.00", 60, OUT, **{key: rest})
                want = dict(ads=5, judged=5)
                # Of 24 ads, the cheaper half is the other twelve.
                every, some = self.status(plain), self.status(plain, **{key: choice})
                self.check(every, want, key="costly", halves=(0, 5))
                self.check(some, want, key="good", halves=(5, 0))

    def days(self, *parts):
        """An ad with ten days for each pair of spend and results."""
        theme = parts[0]
        row = one("1.00", 1, theme)
        days = []
        for spend, results in parts[1:]:
            days += [(spend, results, False)] + [("0.00", 0, False)] * 9
        row["versions"][0]["days"] = days
        return row

    def test_chosen_days(self):
        """Cheap in the first ten days and dear in the next ten."""
        plain = [self.days(IN, ("400.00", n), ("400.00", 40 - n)) for n in FIVE]
        plain += [self.days(OUT, ("400.00", n), ("400.00", 40 - n)) for n in SEVEN]
        first, last = "2026-10-01", "2026-10-20"
        ads = build(plain)
        choices = (
            (dict(first=first, last="2026-10-10"), "good", (5, 0)),
            (dict(first="2026-10-11", last=last), "costly", (0, 5)),
            (dict(first=first, last=last), "usual", (0, 0)),
            ({}, "usual", (0, 0)),
        )
        found = self.views([(ads, {}, choice) for choice, *_ in choices])
        for (choice, key, halves), view in zip(choices, found, strict=True):
            with self.subTest(choice):
                status = view["pages"][THEME][IN]
                self.check(status, key=key, judged=5, halves=halves)
        # A week of it is too short, even if the whole account isn't.
        week = self.status(plain, first=first, last="2026-10-07")
        want = dict(key="early", name="Too early to say", tally=dict(early=5))
        self.check(week, want, why="7 days are too short to say.")
        days = self.status(plain, first=first, last="2026-10-08")
        self.check(days, key="good", judged=5, halves=(5, 0))

    def test_only_the_part_that_was_a_video(self):
        """As a picture the ad was hopeless. Nobody asked about that."""
        picture = dict(part("4000.00", 5, 5, **{THEME: IN}), kind="static")
        video = dict(part("400.00", 27, 5, **{THEME: IN}), kind="video")
        plain = line(FIVE[:4], IN, kind="video") + [edited(picture, video)]
        plain += line(SEVEN, OUT, kind="video")
        every, videos = self.status(plain), self.status(plain, kind="video")
        self.check(videos, key="good", ads=5, judged=5, halves=(5, 0))
        self.check(every, key="usual", ads=5, judged=5, halves=(4, 1))

    def test_seven_days_are_too_short_and_eight_are_not(self):
        account = lambda length: [
            one("400.00", n, IN if k < 5 else OUT, length)
            for k, n in enumerate(FIVE + SEVEN)
        ]
        want = dict(key="early", name="Too early to say", ads=5, tally=dict(early=5))
        one_day, seven, eight, own = self.statuses(
            (account(1),),
            (account(7),),
            (account(8),),
            (account(7), dict(minimum="50")),  # As today, their own amount decides.
        )
        self.check(one_day, want, why="One day is too short to say.")
        self.check(seven, want, why="7 days are too short to say.")
        self.check(eight, key="good", judged=5, halves=(5, 0))
        self.check(own, key="good", judged=5, halves=(5, 0))

    def test_few_days_with_results_keep_their_sentence(self):
        plain = copy.deepcopy(LEAD)
        for row in plain:
            days = row["versions"][0]["days"]
            days[3:] = [("10.00", None, False)] * 7
        status = self.status(plain)
        self.check(status, key="early", name="Too early to say", tally=dict(early=5))
        self.assertIn("Only 3 of 10 days have a number of results.", status["why"])

    def test_a_goal_changes_what_each_ad_says_and_not_the_pattern(self):
        rows = CASES[0]["ads"]
        plain = [one(r["spend"], r["results"], IN if r["label"] else OUT) for r in rows]
        fits = lambda version: version["labels"][THEME] == IN
        goals = [
            dict(),
            dict(goal="40"),
            dict(goal="8"),
            dict(goal="15", minimum="100"),
        ]
        found = self.statuses(*((plain, settings) for settings in goals))
        pattern = lambda status: {k: status[k] for k in FIELDS - {"tally", "says"}}
        for settings, status in zip(goals, found, strict=True):
            with self.subTest(settings):
                self.assertEqual(pattern(status), pattern(found[0]))
                self.check(status, Oracle(plain, settings).row(fits), key="good")
        self.assertEqual(found[1]["tally"]["good"], 8)
        self.assertEqual(found[2]["tally"]["costly"], 8)
        self.assertEqual(found[0]["tally"]["costly"], 1)


class OtherRows(Both):
    """Each row that adds up ads follows the same rule, next to all ads in view."""

    def test_a_box_of_a_theme_and_a_look(self):
        """The others have the same theme, the same look, other labels or none."""
        plain = line(FIVE, IN, visual_format=SCENE)
        plain += line(SEVEN[:2], IN, visual_format=STEPS)
        plain += line(SEVEN[2:4], OUT, visual_format=SCENE)
        plain += line(SEVEN[4:5], OUT) + line(SEVEN[5:])
        view = self.view(plain)["looks"]
        columns = [column["value"] for column in view["columns"]]
        cells = {
            (row["value"], columns[n]): cell
            for row in view["rows"]
            for n, cell in enumerate(row["cells"])
        }
        self.check(cells[IN, SCENE]["status"], key="good", judged=5, halves=(5, 0))
        few = dict(key="early", name="Too few ads", ads=2, judged=2)
        self.check(cells[IN, STEPS]["status"], few)
        self.check(cells[OUT, SCENE]["status"], few)
        self.assertIsNone(cells[OUT, STEPS])

    def test_ads_with_the_same_words(self):
        plain = line(FIVE, IN, head="Come and see") + line(SEVEN[:2], IN, head="A pot")
        plain += line(SEVEN[2:], head="")
        found = {row["text"]: row for row in self.view(plain)["words"]["headline"]}
        self.assertEqual(set(found), {"Come and see", "A pot"})
        want = dict(key="good", ads=5, judged=5, halves=(5, 0))
        self.check(found["Come and see"]["status"], want)
        self.check(found["A pot"]["status"], key="early", ads=2, judged=2)

    def test_what_else_the_ads_of_a_group_have(self):
        """All ads of the group have this look. The others are outside the group."""
        plain = line(FIVE, IN, visual_format=SCENE, hook_tactic="question")
        plain += line(SEVEN, OUT, visual_format=SCENE, hook_tactic="number")
        (pairs,) = self.view(plain)["detail"]
        for axis, value in ((LOOK, SCENE), (HOOK, "question")):
            (row,) = pairs[axis]
            self.assertEqual(row["value"], value)
            want = dict(key="good", ads=5, judged=5, halves=(5, 0))
            self.check(row["status"], want)

    def test_part_of_a_group_next_to_the_rest_of_it(self):
        plain = line(FIVE, IN, visual_format=SCENE)
        plain += line(SEVEN[:6], IN, visual_format=STEPS) + line(SEVEN[6:], OUT)
        (pairs,) = self.view(plain)["detail"]
        found = {row["value"]: row["status"] for row in pairs[LOOK]}
        self.check(found[SCENE], key="good", ads=5, judged=5, halves=(5, 0))
        self.check(found[STEPS], key="costly", ads=6, judged=6, halves=(1, 5))

    def test_labels_mean_the_same_on_every_page(self):
        plain = line(FIVE, IN, visual_format=SCENE, kind="video", head="Come and see")
        plain += line(SEVEN, OUT, visual_format=STEPS, head="A pot")
        view = self.view(plain)
        want = view["pages"][THEME][IN]
        self.check(want, key="good")
        pages = view["pages"]
        self.assertEqual(pages[LOOK][SCENE], want)
        self.assertEqual(pages["format"]["video"], want)
        (row,) = view["detail"][0][LOOK]
        self.assertEqual(row["status"], want)
        words = {row["text"]: row["status"] for row in view["words"]["headline"]}
        self.assertEqual(words["Come and see"], want)


class Ideas(Both):
    def ideas(self, plain, settings=None):
        found = self.view(plain, settings)["looks"]
        boxes = {
            (row["value"], column["value"]): cell and cell["status"]
            for row in found["rows"]
            for column, cell in zip(found["columns"], row["cells"])
        }
        return boxes, {
            (idea["theme"]["value"], idea["look"]["value"]): idea
            for idea in found["ideas"]
        }

    def has(self, found, **want):
        self.assertEqual({key: found[key] for key in want}, want)

    def test_an_idea_starts_from_one_ad_and_names_it(self):
        """Its box has no pattern, because one ad can’t make one."""
        plain = [
            one("1000.00", 100, IN, visual_format=SCENE),  # 10.00, works well.
            one("1000.00", 40, OUT, visual_format=STEPS),  # 25.00, costs more.
        ]
        boxes, ideas = self.ideas(plain)
        self.check(boxes[IN, SCENE], key="early", tally=dict(good=1))
        self.assertEqual(set(ideas), {(IN, STEPS), (OUT, SCENE)})
        first, second = ideas[IN, STEPS], ideas[OUT, SCENE]
        best = dict(ad="ad-001", each="10.00", spend="1000.00")
        self.assertEqual(first["message"], dict(best, name="Still scene"))
        self.assertIsNone(first["seen"])
        self.assertEqual(second["seen"], dict(best, name="Orientation"))
        self.assertIsNone(second["message"])
        self.has(first["against"], ad="ad-002", name="Materials", each="25.00")
        self.has(second["against"], ad="ad-002", name="Step sequence", each="25.00")

    def test_the_numbers_are_those_of_the_ad_and_not_of_its_box(self):
        plain = [
            one("1000.00", 100, IN, visual_format=SCENE),
            one("3000.00", 60, IN, visual_format=SCENE),  # The box costs 25.00.
            one("1000.00", 50, OUT, visual_format=STEPS),
        ]
        _, ideas = self.ideas(plain)
        want = dict(ad="ad-001", each="10.00", spend="1000.00", name="Still scene")
        self.assertEqual(ideas[IN, STEPS]["message"], want)

    def test_a_lead_without_an_ad_that_works_well_is_no_start(self):
        """Each ad isn’t clear yet. Their box is worth a test, and nothing more."""
        plain = line([13] * 5, IN, "200.00", visual_format=SCENE)
        plain += line([10, 10, 9, 9, 8, 8, 8], OUT, "200.00", visual_format=STEPS)
        boxes, ideas = self.ideas(plain)
        self.check(boxes[IN, SCENE], key="good", tally=dict(open=5))
        self.check(boxes[OUT, STEPS], key="costly", tally=dict(open=7))
        self.assertEqual(ideas, {})

    def test_two_reasons_come_first(self):
        plain = [
            one("1000.00", 100, IN, visual_format=SCENE),
            one("1000.00", 100, OUT, visual_format=STEPS),
            one("5000.00", 100, "wheel", visual_format="text_card"),
        ]
        _, ideas = self.ideas(plain)
        both = ideas[IN, STEPS]
        self.assertIn(list(ideas)[0], {(IN, STEPS), (OUT, SCENE)})
        self.has(both["message"], ad="ad-001", name="Still scene")
        self.has(both["seen"], ad="ad-002", name="Materials")
        self.assertIsNone(both["against"])

    def test_nothing_speaks_against_it_once_an_ad_did_better_there(self):
        """The look cost more for one theme. For another one it works well, or is fine."""
        base = [
            one("1000.00", 100, IN, visual_format=SCENE),
            one("1000.00", 20, OUT, visual_format=STEPS),
        ]
        _, ideas = self.ideas(base)
        self.has(ideas[IN, STEPS]["against"], ad="ad-002", name="Materials")
        for results, key in ((110, "good"), (75, "usual")):
            more = one("1000.00", results, "wheel", visual_format=STEPS)
            boxes, ideas = self.ideas([*base, *same(4, "1000.00", 75), more])
            self.assertEqual(boxes["wheel", STEPS]["tally"][key], 1, results)
            self.assertIsNone(ideas[IN, STEPS]["against"])

    def test_an_idea_never_mixes_two_versions_of_an_ad(self):
        """One version works well in this box. The other one did badly in another."""
        good = part("1000.00", 100, 5, messaging_theme=IN, visual_format=SCENE)
        bad = part("4000.00", 20, 5, messaging_theme=OUT, visual_format=STEPS)
        plain = [edited(good, bad), one("2000.00", 100, "wheel", visual_format=STEPS)]
        boxes, ideas = self.ideas(plain)
        self.check(boxes[IN, SCENE], tally=dict(good=1))
        self.check(boxes[OUT, STEPS], tally=dict(costly=1))
        for idea in ideas.values():  # All its versions together cost 41.67.
            for reason in (idea["message"], idea["seen"]):
                if reason and reason["ad"].startswith("ad-001"):
                    self.assertEqual(reason["each"], "10.00")


HEADS = ("Come and see", "A pot", "")


def made_up(seed):
    """A small account with everything that can be odd about an ad."""
    dice = random.Random(seed)
    length = dice.choice([10] * 7 + [9, 8, 7])
    # In some accounts the theme decides the cost, so there is a pattern to find.
    pull = dice.choice([1, 1.3, 1.8, 2.5, 0.5, 0.4, 0.3, 0.3])
    many = dice.choice([1, 2, 2, 4])  # With more results, more ads are about average.
    plain = []
    for _ in range(dice.randint(9, 20)):
        labels = {}
        for axis, values in (
            (THEME, (IN, OUT)),
            (LOOK, (SCENE, STEPS)),
            (HOOK, ("question", "number")),
        ):
            state = dice.choice(["sure"] * 12 + ["check", "unclear"])
            labels[axis] = (state, dice.choice(values))
        cut = length if dice.random() < 0.8 else dice.randint(1, length - 1)
        versions = []
        for size in filter(None, (cut, length - cut)):
            mine = dict(labels)
            if versions and dice.random() < 0.7:
                mine[THEME] = ("sure", dice.choice((IN, OUT)))
            spend = dice.choice([100, 120, 200, 240, 300]) * (
                size if cut < length else 10
            )
            better = pull if mine[THEME] == ("sure", IN) else 1
            hope = better * many * spend / 200
            results = max(0, round(dice.gauss(hope, hope**0.5 * 0.6)))
            results = dice.choice([results] * 12 + [0])
            days = [["0.00", 0, False] for _ in range(size)]
            for _ in range(results):
                days[dice.randrange(size)][1] += 1
            for _ in range(4):
                place = days[dice.randrange(size)]
                place[0] = f"{float(place[0]) + spend / 4:.2f}"
            if dice.random() < 0.03:
                days[dice.randrange(size)][0] = None
            elif dice.random() < 0.03:
                days[dice.randrange(size)][1:] = [None, True]
            elif dice.random() < 0.05 and cut == length:
                for row in days[dice.randint(1, 8) :]:
                    row[1] = None
            bare = dice.random() < 0.04
            versions.append(
                dict(
                    days=[tuple(row) for row in days],
                    labels=None if bare else mine,
                    kind="static",
                    mixed=False,
                    head=dice.choice(HEADS),
                )
            )
        plain.append(
            dict(
                versions=versions,
                campaign=dice.choice(["Autumn", "Autumn", "Spring"]),
                running=dice.choice([True, True, True, False]),
            )
        )
    settings = dice.choice([{}] * 5 + [dict(minimum="900"), dict(goal="180")])
    settings = settings or dice.choice([{}, {}, dict(minimum="500", goal="260")])
    choice = dice.choice(
        [{}] * 4 + [dict(campaign="Autumn"), dict(running=True), "days"]
    )
    if choice == "days":
        last = f"2026-10-{length:02d}"
        choice = dict(first="2026-10-02", last=last)
    return plain, settings, choice


class ManyAccounts(Both):
    COUNT = 200

    def test_python_the_page_and_the_second_way_agree(self):
        cases = [made_up(seed) for seed in range(self.COUNT)]
        cases = [case for case in cases if self.someone_is_there(case)]
        built = [(build(plain), settings, choice) for plain, settings, choice in cases]
        seen, rows = {}, 0
        for case, view in zip(cases, self.views(built), strict=True):
            plain, settings, choice = case
            some = [row for row in plain if self.chosen(row, choice)]
            days = {k: int(choice[k][-2:]) for k in ("first", "last") if k in choice}
            oracle = Oracle(some, settings, **days)
            for where, fits, status in self.rows(view):
                with self.subTest(where, settings=settings, choice=choice):
                    want = oracle.row(fits)
                    if want is None:
                        self.assertIsNone(status)
                        continue
                    self.check(status, want)
                    rows += 1
                    seen[want["name"]] = seen.get(want["name"], 0) + 1
                    for key, count in want["tally"].items():
                        seen[key] = seen.get(key, 0) + count
        # These accounts are of no use if they don't reach every kind of answer.
        self.assertGreater(rows, 2000)
        for name in (*NAMES.values(), "Too few ads", "Too early to say"):
            self.assertGreater(seen.get(name, 0), 30, seen)
        for key in ("good", "usual", "costly", "early", "open"):
            self.assertGreater(seen.get(key, 0), 30, seen)

    def chosen(self, row, choice):
        return all(
            row[key] == choice[key] for key in ("campaign", "running") if key in choice
        )

    def someone_is_there(self, case):
        plain, _, choice = case
        return any(self.chosen(row, choice) for row in plain)

    def rows(self, view):
        """Every row with an answer, and which versions belong to it."""
        is_ = lambda axis, value: (
            lambda version: (version["labels"] or {}).get(axis) == ("sure", value)
        )
        all_of = lambda *some: lambda version: all(fits(version) for fits in some)
        for axis in (THEME, LOOK, HOOK):
            for value, status in view["pages"][axis].items():
                if value.startswith("@"):
                    self.assertIsNone(status)
                else:
                    yield value, is_(axis, value), status
        columns = [column["value"] for column in view["looks"]["columns"]]
        for row in view["looks"]["rows"]:
            for column, cell in zip(columns, row["cells"], strict=True):
                if cell:
                    fits = all_of(is_(THEME, row["value"]), is_(LOOK, column))
                    yield f"{row['value']} {column}", fits, cell["status"]
        for row in view["words"]["headline"]:
            fits = lambda version, text=row["text"]: version["head"] == text
            yield row["text"], fits, row["status"]
        for axis, rows in view["detail"][0].items():
            for row in rows:
                fits = all_of(is_(THEME, IN), is_(axis, row["value"]))
                yield f"{IN} and {row['value']}", fits, row["status"]

    def test_odd_accounts_are_the_same_on_both_sides(self):
        """With days that belong to no version, empty cells, links and kinds of ads."""
        cases = []
        for seed in range(700, 712):
            ads = odd_account(seed)
            cases.append((ads, {}, {}))
            cases.append((ads, dict(minimum="120"), dict(running=True)))
            cases.append((ads, dict(goal="25", minimum="40"), dict(kind="static")))
        for view in self.views(cases, [(THEME, IN), ("format", "static")]):
            for page in view["pages"].values():
                for value, status in page.items():
                    if value.startswith("@") or status is None:
                        self.assertIsNone(status)
                    else:
                        self.words(status)
