"""The page and the kit work out the same numbers. Node runs the page's own code.

Briefs and answers come from Python, and My ads adds up in the browser, for any days and
ads someone chooses. Both get the same made-up accounts here, with everything that can be
odd about a number, and every answer has to be the same.
"""

import random
from datetime import date, timedelta
from decimal import Decimal
from itertools import product
from unittest import TestCase

from src.creative_signal import ad_days as days
from src.creative_signal import ad_groups as groups
from src.creative_signal import ad_ideas as ideas
from src.creative_signal import ad_patterns as patterns
from src.creative_signal import ad_status as status
from src.creative_signal import ad_steps as steps
from src.creative_signal.ads_data import figures
from src.creative_signal.contracts import longer_list
import test_ad_steps as made
from page_numbers import looks
from test_ad_groups import BRAND, GUIDE, PHOTO, ad, day

LISTS = groups.choices(BRAND, longer_list()[0])
PAIRS = [["messaging_theme", "orientation"], ["format", "static"], ["need", "@none"]]
START = date(2026, 9, 7)
SETTINGS = dict(currency="USD")


def each(ads):
    return {ad["ad"]: groups.total([groups.sums(ad["daily"].values())]) for ad in ads}


def part(some, every):
    """The share of the known spend. An ad with an empty day has none, and never 0."""
    cells = lambda ads: [day["spend"] for a in ads for day in a["daily"].values()]
    whole = sum(Decimal(cell) for cell in cells(every) if cell is not None)
    if None in cells(some) or not whole:
        return None
    return float(sum(map(Decimal, cells(some))) / whole)


def campaigns(ads):
    """Each campaign with what its ads did, the biggest first."""
    rows = {}
    for one in ads:
        rows.setdefault(one["campaign"], []).append(one)
    spent = lambda some: sum(groups.sums(a["daily"].values())["spend"] for a in some)
    return [
        dict(
            groups.total(groups.sums(a["daily"].values()) for a in some),
            name=name,
            ads=[a["ad"] for a in some],
            share=part(some, ads),
        )
        for name, some in sorted(rows.items(), key=lambda row: -spent(row[1]))
    ]


def answers(ads, settings, choice):
    """The same from Python."""
    span = days.loaded(ads)
    chosen = dict(choice)
    first, last = chosen.pop("first", None), chosen.pop("last", None)
    kind = chosen.pop("kind", None)
    near = days.fitting(ads, **chosen)
    fit = days.fitting(near, kind=kind)
    shown = days.within(fit, first, last) if first else fit
    chosen_days = [first, last] if first else span
    quick = status.quick_look(shown)
    rule = status.rule(
        shown, settings, quick, some=bool(first or kind or len(fit) < len(ads))
    )
    missing = days.holes(ads)
    two = days.periods(span, first, last, missing=missing)
    pages = {}
    open_ = {}
    say = patterns.judge(shown, rule)
    for page in groups.axes(shown, BRAND, GUIDE, LISTS, every=ads, judge=say):
        if page["key"] in groups.READ:
            open_[page["key"]] = page["open"]
        pages[page["key"]] = page["groups"]
    look = groups.variety(shown, BRAND, GUIDE)
    del look["open"]  # What no ad has tried yet never depends on the days.
    before = None
    if first and two:
        before = dict(first=two[1][0], last=two[1][1])
        old = days.within(fit, *two[1])
        before["total"] = groups.total(groups.sums(a["daily"].values()) for a in old)
        before["each"] = each(old)
    return dict(
        span=chosen_days,
        missing=missing,
        quick=quick,
        rule=rule,
        blocked=status.blocked(shown),
        none=None if rule or status.blocked(shown) else status.no_average(shown),
        total=groups.total(groups.sums(one["daily"].values()) for one in shown),
        each=each(shown),
        own={
            one["ad"]: status.of(
                groups.total([groups.sums(one["daily"].values())]), rule, one["ad"]
            )
            for one in shown
        },
        before=before,
        time=days.over_time(shown, chosen_days),
        changes=days.changes(fit, two),
        started=status.started(shown, rule, chosen_days),
        moved=status.moved(fit, rule, two, shown),
        campaigns=campaigns(shown),
        detail=[
            status.detail(shown, *pair, rule, chosen_days, BRAND, GUIDE)
            for pair in PAIRS
        ],
        pages=pages,
        open=open_,
        unsorted=kind and days.unsorted(near, kind, *(chosen_days or ())),
        steps={one["ad"]: steps.steps(shown, one["ad"]) for one in shown},
        advice={
            one["ad"]: steps.advice(
                shown, one["ad"], kind, bool(first) and last < span[1]
            )
            for one in shown
        },
        variety=look,
        looks=ideas.by_look(shown, rule, BRAND, GUIDE),
        words=ideas.repeated(shown, ideas.wordings(ads), rule),
    )


class Same:
    """Compare two answers, and allow a share to differ far behind the comma."""

    def compare(self, one, two, where=""):
        if isinstance(one, float) or isinstance(two, float):
            self.assertIsNotNone(one, where)
            self.assertIsNotNone(two, where)
            self.assertAlmostEqual(one, two, 9, where)
        elif isinstance(one, dict) and isinstance(two, dict):
            self.assertEqual(sorted(one), sorted(two), where)
            for key in one:
                self.compare(one[key], two[key], f"{where} {key}")
        elif isinstance(one, (list, tuple)) and isinstance(two, list):
            self.assertEqual(len(one), len(two), f"{where}: {one} {two}")
            for n, pair in enumerate(zip(one, two)):
                self.compare(*pair, f"{where} {n}")
        else:
            self.assertEqual(one, two, where)


def account(seed, count=14, loaded=40):
    """Ads that ran at different times, with gaps, edits, odd cells and unsure labels."""
    luck = random.Random(seed)
    counts, ads = luck.random() < 0.85, []
    since = luck.choice([0, 0, 15])  # The first day somebody counted results.
    looks = [luck.getrandbits(64) for _ in range(4)]
    for n in range(1, count + 1):
        start, end = sorted(luck.sample(range(loaded), 2))
        if luck.random() < 0.3:
            start, end = 0, loaded - 1
        daily = {}
        for k in range(start, end + 1):
            if luck.random() < 0.05:
                continue
            seen = luck.randint(0, 3000)
            spend = luck.choice(["0.00", "10.00", "12.00", "0.004500", "7.333333"])
            if luck.random() < 0.7:
                spend = f"{luck.uniform(0, 90):.2f}"
            row = day(
                spend, seen, min(seen, luck.randint(0, 40) * (5 + n * 7 % 10) // 10)
            )
            if counts and k >= since:
                row["leads"] = luck.choice([0, 0, 1, 2, 5])
            odd = luck.random()
            if odd < 0.01:
                row["spend"] = None
            elif odd < 0.02:
                row["impressions"] = None
            elif odd < 0.04:
                row["clicks"] = None
            elif odd < 0.05 and counts:
                row.update(leads=None, unknown=True)
            row["read_on"] = (START + timedelta(loaded)).isoformat()
            daily[(START + timedelta(k)).isoformat()] = row
        labels = {}
        for axis, values in (
            ("need", ["first_visit", "choose_clay"]),
            ("intended_audience", ["first_timers", "regulars"]),
            ("messaging_theme", ["orientation", "materials"]),
            ("hook_tactic", ["question", "number", "none"]),
            ("visual_format", ["still_scene", "step_sequence"]),
            ("awareness_cue", ["problem", "situation", "decision"]),
        ):
            state = luck.choice(["sure"] * 6 + ["check", "unclear", "missing"])
            if state != "missing":
                labels[axis] = (state, luck.choice(values))
        look = luck.choice(looks) ^ luck.choice([0, 1, 0b1011, 0b111111111])
        one = ad(
            n,
            [],
            daily=daily,
            labels=labels if luck.random() < 0.9 else None,
            look=look if luck.random() < 0.9 else None,
            running=luck.choice([True] * 6 + [False] * 3 + [None]),
            campaign=luck.choice(["Autumn", "Spring", ""]),
            since=(START + timedelta(luck.choice([0, 0, 0, 7]))).isoformat(),
            created=luck.choice(["", "", "2026-05-01", "2026-09-10", "2026-09-25"]),
        )
        first = one["versions"][0]
        first.update(format=luck.choice(["static", "static", "carousel", "video"]))
        far = random.Random(seed * 100 + n)
        if first["parts"] and far.random() < 0.4:  # Cards that other ads can have too.
            for _ in range(far.randint(1, 3)):
                look = f"{far.choice(looks) ^ far.choice([0, 1, 0xFF, 0x1FF]):016x}"
                first["parts"].append(dict(media="image", dhash64=look, sha256=look))
        first["market"] = far.choice(["harbour", "hillside", ""])
        for version in one["versions"]:
            heads = ["Come and see", "Come in!", "", "A pot", "Ages 8+", "Ages 8"]
            version["headline"] = far.choice(heads)
            words = "Come in hang up your coat and pick an apron. See you in {}."
            place = far.choice(["Harbour", "Hillside", "spring or in summer or later"])
            version["text"] = far.choice([words.format(place), "", "Nothing like it"])
        one.update(goal=far.choice(["consideration"] * 4 + ["conversion", "", ""]))
        one.update(ms=far.choice([None, 4000, 9000, 12000, 15000, 15001, 40000]))
        first.update(ms=one["ms"])  # The kit writes it down for each version.
        for row in daily.values() if first["format"] == "video" else ():
            left = int((row["impressions"] or 700) * (0.3 + n * 5 % 9 / 10))
            row["video"] = []
            for _ in range(5):
                left = int(left * far.uniform(0.2, 1))
                row["video"].append(None if far.random() < 0.02 else left)
            if far.random() < 0.03:
                del row["video"]
        if n % 11 == 0:  # Nobody ever reached the end, and Meta doesn't say so.
            for row in daily.values():
                if row.get("video"):
                    row["video"][4] = None
        if n % 13 == 0:  # Nobody knows how often this one was shown.
            for row in daily.values():
                row["impressions"] = None
        first.update(page=luck.choice(["kiln.example/a", "kiln.example", "none"]))
        if luck.random() < 0.1:
            first.update(format="mixed", mixed="mixed", labels=None, ready=False)
        one.update(kind=first["format"])
        keys = list(daily)
        if len(keys) > 4 and luck.random() < 0.3:  # Edited while it ran.
            cut = luck.randrange(1, len(keys) - 1)
            newer = dict(first, name=first["name"] + "-v2", n=2, on=keys[cut + 1 :])
            first["on"] = keys[:cut]
            one["versions"].append(newer)
            if (
                first["mixed"] is None and far.random() < 0.7
            ):  # Now it's something else.
                newer.update(format=far.choice(["static", "carousel", "video"]))
                newer.update(page=far.choice(["kiln.example/a", "kiln.example/b"]))
                newer.update(ms=far.choice([None, 9000, 12000, 40000]))
                if len(newer["on"]) > 6:  # Nobody knows on which of these days.
                    cut, newer["on"] = cut + 3, newer["on"][3:]
                open_ = keys[len(first["on"]) : cut + 1]
                if far.random() < 0.8:
                    first["maybe"] = newer["maybe"] = open_
                one.update(kind=newer["format"])
        for version in one["versions"]:
            version["days"] = len(version["on"])
            version["sums"] = groups.sums(daily[key] for key in version["on"])
        ads.append(one)
    return ads


def week(first, count=7, **values):
    return {f"2026-10-{first + k:02d}": day(**values) for k in range(count)}


def ads_of(*rows, **more):
    """Ads that began on the tenth day. Each row is what an ad spent and got."""
    needs = ["first_visit", "choose_clay"]
    return [
        ad(
            n,
            [],
            daily=week(1, 9, spend="0.00", impressions=0, clicks=0, leads=0)
            | week(10, 1, spend=spend, leads=results),
            labels={"need": needs[n % 2], "intended_audience": "regulars"},
            **more,
        )
        for n, (spend, results) in enumerate(rows, 1)
    ]


class SameNumbers(Same, TestCase):
    def both(self, cases):
        """Each case has ads, settings and a choice."""
        calls = [
            [figures(ads, BRAND, GUIDE, LISTS, settings), self.words(choice)]
            for ads, settings, choice in cases
        ]
        found = looks(calls, PAIRS)
        for (ads, settings, choice), said in zip(cases, found, strict=True):
            with self.subTest(choice=choice):
                self.compare(answers(ads, settings, choice), said)

    def words(self, choice):
        """The page names a kind the way a person sees it."""
        kind = choice.get("kind")
        return choice | ({"kind": groups.FORMATS[kind]} if kind else {})

    def test_all_loaded_days(self):
        self.both([(account(seed), SETTINGS, {}) for seed in range(12)])

    def test_chosen_days(self):
        cases = []
        for seed, (first, last) in enumerate(
            [(33, 39), (26, 39), (10, 39), (5, 20), (7, 7), (0, 39), (39, 39), (20, 32)]
        ):
            choice = {
                key: (START + timedelta(k)).isoformat()
                for key, k in (("first", first), ("last", last))
            }
            cases += [(account(20 + seed), SETTINGS, choice)]
            cases += [(account(40 + seed), SETTINGS | {"minimum": "120"}, choice)]
            goal = {"goal": "25", "minimum": "40"}
            cases += [(account(80 + seed), SETTINGS | goal, choice)]
        self.both(cases)

    def copies(self, ads, *sets):
        """Give each set of ads the same picture and words, as in several places."""
        for one in ads:
            version = one["versions"][0]
            name = next((s[0] for s in sets if one["ad"] in s), one["ad"])
            mark = f"{int(name[3:]) * 0x9E3779B97F4A7C15 % 2**64:016x}"
            version["parts"] = [dict(media="image", dhash64=mark, sha256=mark * 4)]
            version["headline"] = version["text"] = f"About {name}"
        return ads

    def test_one_ad_in_many_places_is_one_ad_for_a_label(self):
        """A reviewer got “Worth a test” from one cheap ad that ran in six places."""
        cheap, dear, label = ("200.00", 40), ("200.00", 4), lambda n: n % 2
        rows = [cheap if n <= 16 and label(n) else dear for n in range(1, 21)]
        rows[1:4:2] = [("200.00", 30)] * 2  # Two of the others are cheap as well.
        name = lambda n: f"ad-{n:03d}"
        six = [name(n) for n in range(1, 12, 2)]
        found = {}
        for copied in ((), (six,), (six, [name(2), name(4)])):
            ads = self.copies(ads_of(*rows), *copied)
            self.both([(ads, SETTINGS, {})])
            page = answers(ads, SETTINGS, {})["pages"]["need"]
            found[len(copied)] = next(r for r in page if r["value"] == "choose_clay")
        alone, once = found[0]["status"], found[1]["status"]
        self.assertEqual((alone["key"], alone["judged"]), ("good", 10))
        self.assertEqual((once["key"], once["judged"]), ("usual", 10))
        self.assertIn("of the 5 different ads with this", once["why"])

    def test_copies_at_random_are_the_same_in_both(self):
        cases = []
        for seed in range(6):
            luck = random.Random(900 + seed)
            names = [f"ad-{n:03d}" for n in range(1, 25)]
            luck.shuffle(names)
            ads = account(900 + seed, 24)
            first = [one for one in ads if one["versions"][0]["parts"]]
            self.copies(first, names[:5], names[5:8], names[8:10])
            cases.append((ads, SETTINGS | {"minimum": "40"}, {}))
        self.both(cases)

    def test_days_without_the_column_for_results(self):
        """Only some days, of all ads or of a few, have the result that counts."""
        cases = []
        for seed in range(500, 516):
            luck, ads = random.Random(seed), account(seed)
            days = [(START + timedelta(k)).isoformat() for k in range(40)]
            kept = luck.sample(days, luck.choice([1, 4, 7, 8, 12]))
            for one in ads[:: luck.choice([1, 2])]:
                for key, row in one["daily"].items():
                    if key not in kept:
                        row.update(leads=None)
                        row.pop("unknown", None)
                for version in one["versions"]:
                    mine = (one["daily"][key] for key in version["on"])
                    version["sums"] = groups.sums(mine)
            settings = SETTINGS | luck.choice(
                [{}, {}, {"goal": "25"}, {"minimum": "9"}]
            )
            cases.append((ads, settings, {}))
            cases.append((ads, settings, dict(first=days[10], last=days[30])))
        found = [answers(*case) for case in cases]
        self.assertTrue(any((one["rule"] or {}).get("loaded") for one in found))
        self.both(cases)

    def test_chosen_ads(self):
        late = dict(first="2026-10-03", last="2026-10-16")
        self.both(
            [
                (account(60), SETTINGS, dict(campaign="Autumn")),
                (account(61), SETTINGS, dict(kind="video")),
                (account(62), SETTINGS, dict(running=False)),
                (account(63), SETTINGS, dict(running=True, campaign="Spring", **late)),
                (account(64), SETTINGS, dict(kind="static", **late)),
                (account(65), SETTINGS, dict(campaign="Nobody has this one")),
            ]
        )

    def test_ads_that_became_something_else(self):
        """From a picture to a video, to another page, or to a video of another length."""
        cases = []
        for seed in range(400, 406):
            ads = account(seed, count=18)
            for kind in ("static", "carousel", "video"):
                cases.append((ads, SETTINGS, dict(kind=kind)))
                late = dict(kind=kind, first="2026-09-20", last="2026-10-05")
                cases.append((ads, SETTINGS, late))
            cases.append((ads, SETTINGS, {}))
        self.both(cases)
        found = [answers(*case) for case in cases]
        self.assertGreater(sum(bool(one["unsorted"]) for one in found), 10)
        self.assertGreater(sum(one["open"]["page"]["days"] > 0 for one in found), 5)

    def test_days_that_nobody_loaded(self):
        """A gap between two loads, at every place next to the days someone chose."""
        cases = []
        for first in range(4, 24):
            ads = account(90 + first, count=5, loaded=28)
            lost = {(START + timedelta(first + k)).isoformat() for k in range(3)}
            for one in ads:
                one["daily"] = {k: d for k, d in one["daily"].items() if k not in lost}
                for version in one["versions"]:
                    version["on"] = [k for k in version["on"] if k not in lost]
                    row = groups.sums(one["daily"][k] for k in version["on"])
                    version.update(days=len(version["on"]), sums=row)
            chosen = [(START + timedelta(k)).isoformat() for k in (14, 20)]
            for choice in ({}, dict(first=chosen[0], last=chosen[1])):
                cases.append((ads, SETTINGS, choice))
        self.both(cases)
        gaps = [answers(*case)["moved"]["now"] is None for case in cases]
        self.assertGreater(sum(gaps), 10)
        self.assertGreater(gaps.count(False), 5)

    def test_results_counted_later_and_a_goal(self):
        """Most spend is from days without a number of results, or a result was free."""
        cases, luck = [], random.Random(3)
        for goal in (None, "4", "8", "0.004"):
            for _ in range(15):
                ads = []
                for n in range(1, 7):
                    late = [
                        day(luck.choice(["0.00", "0.02", "5.00", "60.00"]), leads=leads)
                        for leads in (luck.choice([0, 3, 5]), luck.choice([0, 9]))
                    ]
                    early = [day(luck.choice(["5.00", "90.00"]), leads=None)] * 9
                    ads.append(ad(n, early + late, running=luck.choice([True, None])))
                more = {"goal": goal} if goal else {}
                cases.append((ads, SETTINGS | more, {}))
        self.both(cases)

    def test_days_that_take_every_average_away(self):
        """Single days nobody has a number for, in the middle or at an end."""
        cases = []
        for seed, lost in enumerate(
            [[27], [0], [9], [3, 20], [12, 13, 14], [0, 27]] * 2
        ):
            ads, gone = account(300 + seed, count=6, loaded=28), {}
            for one in ads:
                for k in lost:
                    key = (START + timedelta(k)).isoformat()
                    gone[key] = (
                        day(None, leads=2)
                        if seed % 3 == 0
                        else day("5.00", leads=None, unknown=True)
                    )
                one["daily"] = dict(sorted((one["daily"] | gone).items()))
                known = {k for version in one["versions"] for k in version["on"]}
                for version in one["versions"]:
                    if version is one["versions"][-1]:
                        version["on"] = sorted({*version["on"], *(gone.keys() - known)})
                    row = groups.sums(one["daily"][k] for k in version["on"])
                    version.update(days=len(version["on"]), sums=row)
            cases.append((ads, SETTINGS, {}))
            chosen = dict(first="2026-09-10", last="2026-10-02")
            cases.append((ads, SETTINGS, chosen))
        self.both(cases)
        found = [answers(*case)["blocked"] for case in cases]
        self.assertGreater(sum(bool(one and one["span"]) for one in found), 5)

    def test_one_ad_alone(self):
        ads = ads_of(("50.00", 5), ("40.00", None))
        self.both([(ads, SETTINGS | {"minimum": "5"}, {})])
        ads = ads_of(("50.00", 5), ("40.00", 9))
        ads[0]["campaign"] = "Autumn"
        self.both([(ads, SETTINGS | {"minimum": "5"}, dict(campaign="Autumn"))])

    def test_one_ad_alone_with_a_goal(self):
        one = ads_of(("80.00", 10))
        for goal in ("5", "8", "7", "20"):
            self.both([(one, SETTINGS | {"goal": goal}, {})])

    def test_tiny_cost_and_exact_minimum(self):
        tiny = ads_of(("10.00", 1), ("0.001", 3000))
        settings = SETTINGS | {"minimum": "1"}
        state = answers(tiny, settings, {})["started"]["ads"][0]["status"]
        self.assertIn("less than USD 0.000001", state["why"])
        small = ads_of(("1.001", 5), ("6.00", 6))
        micro = SETTINGS | {"minimum": "1.001"}
        rows = answers(small, micro, {})["started"]["ads"]
        self.assertNotEqual(
            next(r for r in rows if r["ad"] == "ad-001")["status"]["key"], "early"
        )
        self.both([(tiny, settings, {}), (small, micro, {})])

    def test_a_cost_that_moved_by_exactly_a_fifth(self):
        """And an ad that started on the very first day of the later week."""
        cases = []
        for spend, got in (("12.00", 50), ("11.99", 50), ("8.00", 50), ("8.01", 50)):
            # Keep both exact borders and their one-cent neighbours above the chance gate.
            before = week(1, 7, spend="10.00", leads=50)
            moved = ad(1, [], daily=before | week(8, 7, spend=spend, leads=got))
            fresh = ad(2, [], daily=week(8, 7, spend="10.00", leads=5))
            fresh["began"] = "2026-10-08"
            young = ad(3, [], daily=week(5, 10, spend="10.00", leads=5))
            young["began"] = "2026-10-05"
            cases.append(([moved, fresh, young], SETTINGS, {}))
        lists = [
            {row["title"] for row in answers(*case)["moved"]["lists"]} for case in cases
        ]
        there = ["The cost changed" in titles for titles in lists]
        self.assertEqual(there, [True, False, True, False])
        self.both(cases)

    def test_a_page_that_works_for_other_ads(self):
        """The weakest step is the result, and the page is the same or another one."""
        cases, luck = [], random.Random(5)
        for _ in range(40):
            ads = []
            for n in range(1, 8):
                rate = luck.choice([0.03, 0.05, 0.1])
                one = ad(n, [day("90.00", 20_000, 1000, int(1000 * rate))])
                page = luck.choice(["kiln.example/a", "kiln.example/b", "none", ""])
                one["versions"][0]["page"] = page
                ads.append(one)
            cases.append((ads, SETTINGS, {}))
        self.both(cases)
        works = [
            steps.steps(ads, one["ad"])["page_works"]
            for ads, *_ in cases
            for one in ads
        ]
        self.assertGreater(sum(works), 5)
        self.assertGreater(works.count(False), 5)

    def test_a_short_load_and_no_load(self):
        self.both(
            [
                (account(70, loaded=7), SETTINGS, {}),
                (account(71, loaded=7), SETTINGS | {"minimum": "20"}, {}),
                (account(72, loaded=8), SETTINGS, {}),
                (account(73, loaded=2), {}, {}),
                ([ad(1, []), ad(2, [], labels={"need": "first_visit"})], SETTINGS, {}),
                ([], SETTINGS, {}),
            ]
        )

    def test_borders(self):
        """Exactly a fifth more, a cost of less than a cent, and halves to round."""
        cases = []
        for old, new, results in (
            ("10.00", "12.00", 3),
            ("10.00", "8.00", 1),
            ("10.00", "11.99", 2),
            ("0.10", "0.12", 90),
            ("0.125", "0.125", 1),
            ("0.000001", "0.000002", 1),
            ("999999999999.999999", "999999999999.99", 1),
            ("1234567.005", "1234567.015", 2),
        ):
            one = week(1, spend=old, leads=2) | week(8, spend=new, leads=results)
            two = week(1, spend="10.00", leads=2) | week(8, spend="10.00", leads=2)
            ads = [
                ad(n, [], daily=rows, labels={"need": need}, campaign="")
                for n, rows, need in (
                    (1, one, "first_visit"),
                    (2, two, "choose_clay"),
                    (3, two, "choose_clay"),
                )
            ]
            cases.append((ads, SETTINGS, {}))
            cases.append((ads, SETTINGS, dict(first="2026-10-08", last="2026-10-14")))
        self.both(cases)

    def test_steps_on_the_line(self):
        """Where a step is just enough, just weak, or weaker than another one."""
        image, film = made.image, made.film
        images = [image(n) for n in (2, 3, 4)]
        films = [film(n) for n in (2, 3, 4)]
        sets = [
            [image(1, *numbers), *images]
            for numbers in (
                (1000, 12, 1),
                (1000, 11, 1),
                (1250, 24, 1),
                (1200, 23, 1),
                (100_000, 1600, 1),
                (100_000, 1601, 1),
                (100_000, 2400, 1),
                (10_000, 100, 1),
            )
        ]
        sets += [
            [film(1, plays, half), *films]
            for plays, half in ((2100, 300), (1500, 700), (3000, 1500), (900, 90))
        ]
        sets += [[image(1), image(2, seen, 20), *images[1:]] for seen in (999, 1000)]
        sets += [[film(1), film(2, plays, 50), *films[1:]] for plays in (99, 100)]
        sets += [[film(n, ms=ms) for n in range(1, 5)] for ms in (5999, 6000, None)]
        sets += [[image(1), *images, image(5, clicks=300)]]
        sets += [[image(n, goal="") for n in range(1, 6)]]
        self.both([(ads, SETTINGS, {}) for ads in sets])

    def test_exactly_on_the_line(self):
        """The average, the lowest spend, and 20% less or more than the average."""
        lines = [
            [("80.00", 10), ("120.00", 10)],  # 8 and 12 each.
            [("56.00", 7), ("70.00", 7), ("84.00", 7)],
            [("50.00", 5), ("50.00", 5)],  # Just enough spend.
            [("49.99", 5), ("50.01", 5)],
            [("5.00", 5), ("4.00", 4)],  # 1.00 each.
            [("10.00", 5), ("8.00", 4)],  # Enough is 10.
            [("40.00", 8), ("120.00", 8)],  # Half of what an ad gets.
            [("60.00", 0), ("40.00", 1), ("10.00", 0)],  # More than most, not enough.
            [("300.00", 0), ("40.00", 8), ("10.00", 2)],
            [("0.00", 3), ("0.00", 2)],  # Results without any spend.
        ]
        self.both([(ads_of(*rows), SETTINGS, {}) for rows in lines])
        # The average is 3.33 on the page. One ad alone costs just what it says.
        for rows in ([("10.00", 3)], [("10.00", 3), ("3.34", 1), ("3.33", 1)]):
            self.both([(ads_of(*rows), SETTINGS | {"minimum": "1"}, {})])
        goals = [
            [("80.00", 10), ("120.00", 10)],
            [("80.10", 10), ("96.00", 10), ("95.90", 10)],
            [("3.00", 10), ("500.00", 0)],
        ]
        for goal in ("8", "8.00", "0.3"):
            self.both(
                [(ads_of(*rows), SETTINGS | {"goal": goal}, {}) for rows in goals]
            )

    def test_ideas_from_empty_boxes(self):
        """Few ads for many boxes, equal spend, and some that are clearly cheap."""
        themes = ["orientation", "materials", "glazes", "mixed"]
        looks = ["still_scene", "step_sequence", "flat_lay", "mixed", "montage"]
        cases, reasons = [], set()
        for seed in range(40):
            luck, ads = random.Random(seed), []
            for n in range(1, luck.choice([3, 5, 7, 10]) + 1):
                made_of = dict(
                    messaging_theme=luck.choice(themes),
                    visual_format=luck.choice(looks),
                )
                spend, got = (
                    luck.choice(["40.00", "40.00", "60.00"]),
                    luck.choice([1, 8, 20]),
                )
                ads.append(ad(n, [day(spend, leads=got)], labels=made_of))
            cases.append((ads, SETTINGS | {"minimum": "10"}, {}))
            found = answers(*cases[-1])["looks"]["ideas"]
            reasons |= {(bool(i["message"]), bool(i["seen"])) for i in found}
            reasons |= {"against" for i in found if i["against"]}
            reasons |= {len(found)}
        # Every kind of idea is in there, and a list that had to be cut.
        kinds = {(True, True), (True, False), (False, True)}
        self.assertLessEqual(kinds | {5, "against"}, reasons)
        self.both(cases)

    def test_every_mix_of_known_and_empty_cells(self):
        """Three ads, each with one kind of cells, in one group or in different ones."""
        cell = dict(known="30.00", zero="0.00", gone=None)
        kinds = [(one, two) for one, two in product(cell, repeat=2)]
        cases = []
        for number in ("spend", "impressions", "clicks", "leads"):
            for some in product(kinds, repeat=2):
                ads = []
                for n, two in enumerate((*some, ("known", "zero")), 1):
                    rows = []
                    for kind in two:
                        value = cell[kind]
                        if number != "spend" and value:
                            value = int(float(value))
                        elif number != "spend" and value is not None:
                            value = 0
                        row = day("20.00", 900, 40, leads=2) | {number: value}
                        gone = number == "leads" and value is None
                        rows.append(row | ({"unknown": True} if gone else {}))
                    labels = dict(
                        need="first_visit",
                        intended_audience="first_timers" if n < 3 else "regulars",
                        messaging_theme="orientation" if n < 3 else "glazes",
                    )
                    more = dict(
                        campaign=f"Campaign {n}", look=7 if n < 3 else 0xFFFF0000
                    )
                    ads.append(ad(n, rows, labels=labels, **more))
                cases.append((ads, SETTINGS, {}))
        self.both(cases)
        # The page says the same as this rule, for every ad.
        for ads, settings, choice in cases:
            for row in answers(ads, settings, choice)["campaigns"]:
                gone = any(
                    one["spend"] is None
                    for made_ in ads
                    if made_["campaign"] == row["name"]
                    for one in made_["daily"].values()
                )
                self.assertEqual(row["share"] is None, gone)

    def test_odd_accounts(self):
        late = dict(first="2026-10-08", last="2026-10-14")
        # Only an empty cell says that the ad may have run in these days.
        hidden = [
            ad(1, [], daily=week(1, 5) | week(9, 1, spend=None, impressions=0)),
            ad(2, [], daily=week(1, 5) | week(9, 1, spend="0.00", impressions=None)),
            ad(3, [], daily=week(1, 5) | week(9, 1, spend="0.00", impressions=0)),
        ]
        # Nobody knows which version ran on the only day.
        edited = ad(1, [], daily=week(5, 5), labels={"need": "first_visit"})
        first = edited["versions"][0]
        days_of = lambda keys: dict(
            on=keys, days=len(keys), sums=groups.sums(edited["daily"][k] for k in keys)
        )
        newer = dict(first, name="ad-001-v2", n=2, **days_of(["2026-10-09"]))
        newer["labels"] = {"need": dict(value="choose_clay", state="sure", seen=[])}
        first.update(days_of(["2026-10-05", "2026-10-06", "2026-10-07"]))
        edited["versions"].append(newer)
        change = dict(first="2026-10-08", last="2026-10-08")
        # No result came, but one day hides its number.
        unsure = ads_of(("500.00", 0), ("40.00", 4), ("10.00", 1))
        unsure[0]["daily"]["2026-10-02"].update(leads=None, unknown=True)
        unsure[0]["versions"][0]["sums"] = groups.sums(unsure[0]["daily"].values())
        # The same spend, listed from the last to the first.
        same = ads_of(*[("20.00", 2)] * 6)[::-1]
        # Two ads together spent as much as one.
        pair = ads_of(("10.00", 1), ("5.00", 1), ("8.00", 0), ("5.00", 1))
        pair[2]["versions"][0]["labels"]["need"]["value"] = "not_sorted"
        # A video only has the fingerprint of its file.
        films = [ad(n, [day()], labels={}) for n in (1, 2, 3)]
        for n, one in enumerate(films):
            name = "0" * 63 + str(n // 2)
            one["versions"][0]["parts"] = [dict(media="video", sha256=name)]
        # Pictures that only differ on one side.
        sides = [ad(n, [day()], labels={}) for n in (1, 2, 3)]
        for one, half in zip(sides, (0, 0xFFFFFFFF << 32, 0xFFFFFFFF)):
            part = dict(media="image", sha256=one["ad"], dhash64=f"{PHOTO ^ half:016x}")
            one["versions"][0]["parts"] = [part]
        self.both(
            [
                (hidden, SETTINGS, late),
                ([edited], SETTINGS, change),
                (unsure, SETTINGS, {}),
                (same, SETTINGS, {}),
                (pair, SETTINGS, {}),
                (films, SETTINGS, {}),
                (sides, SETTINGS, {}),
            ]
        )
