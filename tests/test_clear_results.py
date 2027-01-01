"""Independent, fixed examples for single-ad verdicts in Python and My ads."""

import json
from decimal import Decimal
from pathlib import Path
from shutil import which
from subprocess import run
from unittest import SkipTest, TestCase

from page_numbers import SCRIPT, looks
from test_ad_groups import BRAND, GUIDE, ad, day
from test_same_numbers import LISTS
from src.creative_signal import ad_days, ad_status
from src.creative_signal.ad_groups import sums, total
from src.creative_signal.ads_data import figures

FILE = Path(__file__).parent / "cases" / "clear_results.json"
CASES = json.loads(FILE.read_text(encoding="utf8"))
UNIT = 1_000_000


def days(row, length):
    return [day(row["spend"], leads=row["results"])] + [
        day("0.00", leads=0) for _ in range(length - 1)
    ]


def account(case):
    return [
        ad(int(r["ad"][3:]), days(r, case.get("days", 10)), since="2026-09-20")
        for r in case["ads"]
    ]


def versions(case):
    first, second = case["versions"]
    edited = ad(1, days(first, 10) + days(second, 10))
    original = edited["versions"][0]
    edited["versions"].append(dict(original, name="ad-001-v2", n=2))
    for i, version in enumerate(edited["versions"]):
        on = list(edited["daily"])[i * 10 : i * 10 + 10]
        version.update(on=on, days=len(on), sums=sums(edited["daily"][k] for k in on))
    return [edited, ad(2, days(case["others"], 20))]


def weeks():
    return [
        ad(n, days(row["before"], 7) + days(row["now"], 7))
        for n, row in enumerate(CASES["weeks"], 1)
    ]


def rule(ads, settings):
    return ad_status.rule(ads, settings, ad_status.quick_look(ads))


def page(ads, settings=None):
    return figures(ads, BRAND, GUIDE, LISTS, dict(settings or {}, currency="USD"))


def page_calls(body, data=None):
    """Expose private helpers only inside the test process, without shipping test APIs."""
    if not which("node"):
        raise SkipTest("Node runs the page's own numbers")
    source = SCRIPT.read_text(encoding="utf8")
    source = source.replace(
        "return { look,",
        "return { chance, millionths, adVerdict, statusOf, total, look,",
    )
    program = (
        source
        + """
const cases = JSON.parse(require('node:fs').readFileSync(process.argv[2], 'utf8'));
const {chance, millionths, adVerdict, statusOf, total, look} = numbers;
"""
    )
    program += f"const data = {json.dumps(data)};\n" + body
    process = run(
        ["node", "-", str(FILE)],
        input=program,
        encoding="utf8",
        capture_output=True,
        timeout=60,
    )
    if process.returncode:
        raise AssertionError(process.stderr[:1000])
    return json.loads(process.stdout)


class ClearResults(TestCase):
    def check_status(self, actual, example):
        self.assertEqual(actual["key"], example["want"], example)
        if "leans" in example:
            self.assertEqual(actual["leans"], example["leans"])
            self.assertEqual(actual["in_100"], example.get("in_100"))
        if actual["key"] == "open":
            self.assertEqual(actual["name"], "Not clear yet")
            if example.get("leans"):
                self.assertLess(actual["in_100"], 90)
                self.assertIn(f" {example['in_100']} in 100", actual["why"])
            else:
                self.assertNotIn("in 100", actual["why"])

    def test_seven_day_reason_stays_the_same(self):
        case = next(c for c in CASES["accounts"] if c["name"] == "seven days")
        ads = account(case)
        rule_now = rule(ads, case["settings"])
        started = ad_status.started(ads, rule_now, ad_days.loaded(ads))
        browser = looks([(page(ads, case["settings"]), {})])[0]["started"]
        for result in (started, browser):
            self.assertEqual(len(result["ads"]), 2)
            for row in result["ads"]:
                self.assertEqual(row["status"]["key"], "early")
                self.assertEqual(row["status"]["why"], "7 days are too short to say.")

    def test_only_clear_free_results_can_make_the_low_spend_list(self):
        # With twenty results in the other ad, four free results can be luck.
        for count, listed in [(4, []), (5, ["ad-001"])]:
            ads = [
                ad(1, days(dict(spend="0.00", results=count), 10)),
                ad(2, days(dict(spend="400.00", results=20), 10)),
            ]
            python = ad_status.moved(ads, rule(ads, {}), None)
            browser = looks([(page(ads), {})])[0]["moved"]
            for result in (python, browser):
                cheap = [
                    ad["ad"]
                    for group in result["lists"]
                    if group["key"] == "cheap"
                    for ad in group["ads"]
                ]
                self.assertEqual(cheap, listed)

    def test_explicit_goal_and_minimum_with_no_results(self):
        # A goal supplies the comparison. No average can be invented.
        ads = [ad(1, days(dict(spend="600.00", results=0), 10), since="2026-09-20")]
        settings = dict(minimum="200", goal="30")
        bench = rule(ads, settings)
        browser, unjudged = looks(
            [(page(ads, settings), {}), (page(ads, {"minimum": "200"}), {})]
        )
        self.assertIsNone(rule(ads, {"minimum": "200"}))
        self.assertIsNone(unjudged["rule"])
        self.assertIsNone(unjudged["started"]["ads"][0]["status"])
        self.assertIsNotNone(bench)
        self.assertIsNone(bench["average"])
        self.assertEqual(browser["rule"], dict(bench, currency="USD"))
        python = ad_status.started(ads, bench, ad_days.loaded(ads))
        for result in (python, browser["started"]):
            state = result["ads"][0]["status"]
            self.assertEqual(state["key"], "costly")
            self.assertNotIn("in 100", state["why"])

    def test_ad_and_reference_chances(self):
        for case in CASES["chance"]:
            with self.subTest(case=case):
                other = case.get("others", {})
                cost = other["spend"] if other else case["fixed_cost"]
                value = ad_status.chance(
                    int(Decimal(case["spend"]) * UNIT),
                    case["results"],
                    int(Decimal(cost) * UNIT),
                    other.get("results"),
                    float(case["times"]),
                )
                self.assertAlmostEqual(value, case["want"], delta=1e-9)

    def test_page_chances(self):
        values = page_calls("""
console.log(JSON.stringify(cases.chance.map(r => chance(
  millionths(r.spend), r.results, millionths(r.others?.spend ?? r.fixed_cost),
  r.others?.results ?? null, Number(r.times)))));
""")
        for value, case in zip(values, CASES["chance"], strict=True):
            with self.subTest(case=case):
                self.assertAlmostEqual(value, case["want"], delta=1e-9)

    def check_limits(self, case, keys):
        """Test every count from zero through the first clear win and one beyond."""
        latest, earliest = case["costs_more_up_to"], case["works_well_from"]
        middle = case.get("about_average") or case.get("near_the_goal")
        expected = ["open"] * (earliest + 2)
        if latest is not None:
            for n in range(latest + 1):
                expected[n] = "costly"
        if middle:
            for n in range(middle[0], middle[1] + 1):
                expected[n] = "usual"
        expected[earliest:] = ["good", "good"]
        self.assertEqual(keys, expected, case)

    def test_limits_without_the_spend_gate(self):
        for case in CASES["limits"]:
            with self.subTest(case=case):
                count = case.get("others_results")
                # Set the reference cost to exactly one currency unit.
                keys = [
                    ad_status.ad_verdict(
                        case["expected"] * UNIT, n, (count or 1) * UNIT, count
                    )["key"]
                    for n in range(case["works_well_from"] + 2)
                ]
                self.check_limits(case, keys)

    def test_page_limits_without_the_spend_gate(self):
        rows = page_calls("""
console.log(JSON.stringify(cases.limits.map(r => {
  const count = r.others_results ?? null;
  return Array.from({length: r.works_well_from + 2}, (_, n) =>
    adVerdict(millionths(String(r.expected)), n, millionths(String(count ?? 1)), count).key);
})));
""")
        for case, keys in zip(CASES["limits"], rows, strict=True):
            with self.subTest(case=case):
                self.check_limits(case, keys)

    def test_accounts(self):
        for case in CASES["accounts"]:
            ads = account(case)
            bench = rule(ads, case["settings"])
            for expected, item in zip(case["ads"], ads, strict=True):
                with self.subTest(account=case["name"], ad=item["ad"]):
                    row = total([sums(item["daily"].values())])
                    self.check_status(ad_status.of(row, bench, item["ad"]), expected)

    def test_page_accounts(self):
        views = page_calls(
            """
console.log(JSON.stringify(data.map(d => {
  const v = look(d), started = new Map(v.started.ads.map(row => [row.ad, row]));
  return d.ads.map(({ad}) => {
    // New ads omits a zero-spend ad. Check its verdict separately.
    const row = started.get(ad);
    return row ? [row.status, row.enough] : [statusOf(v.each[ad], v.rule, d.said, ad), null];
  });
})));
""",
            [page(account(c), c["settings"]) for c in CASES["accounts"]],
        )
        for case, rows in zip(CASES["accounts"], views, strict=True):
            for expected, (state, enough) in zip(case["ads"], rows, strict=True):
                with self.subTest(account=case["name"], ad=expected["ad"]):
                    self.check_status(state, expected)
                    if expected["spend"] != "0.00":
                        self.assertIs(enough, expected["want"] != "early")
                    else:
                        self.assertIsNone(enough)

    def test_versions_leave_the_whole_ad_out(self):
        for case in CASES["versions"]:
            ads = versions(case)
            bench = rule(ads, {})
            for version, expected in zip(
                ads[0]["versions"], case["versions"], strict=True
            ):
                with self.subTest(version=version["name"], expected=expected):
                    state = ad_status.of(
                        total([version["sums"]]), bench, version["name"]
                    )
                    self.check_status(state, expected)

    def test_page_versions_leave_the_whole_ad_out(self):
        views = page_calls(
            """
console.log(JSON.stringify(data.map(d => {
  const v = look(d);
  return v.ads[0].runs.map(r => statusOf(total([r.sums]), v.rule, d.said, r.name));
})));
""",
            [page(versions(c)) for c in CASES["versions"]],
        )
        for case, rows in zip(CASES["versions"], views, strict=True):
            for expected, state in zip(case["versions"], rows, strict=True):
                with self.subTest(version=expected):
                    self.check_status(state, expected)

    def check_lists(self, lists, changes):
        def members(found, key):
            group = next(row for row in found["lists"] if row["key"] == key)
            return [item["ad"] for item in group["ads"]]

        expected = CASES["lists"]["want"]
        self.assertCountEqual(
            members(lists, "cheap"), expected["little_spend_low_cost"]
        )
        self.assertCountEqual(members(lists, "dear"), expected["high_spend_high_cost"])
        self.assertCountEqual(
            members(changes, "cost"),
            [f"ad-{n:03d}" for n, r in enumerate(CASES["weeks"], 1) if r["want"]],
        )

    def test_spend_lists_and_weekly_changes(self):
        def moved(ads):
            return ad_status.moved(
                ads, rule(ads, {}), ad_days.periods(ad_days.loaded(ads))
            )

        self.check_lists(moved(account(CASES["lists"])), moved(weeks()))

    def test_page_spend_lists_and_weekly_changes(self):
        lists, changes = looks(
            [(page(account(CASES["lists"])), {}), (page(weeks()), {})]
        )
        self.check_lists(lists["moved"], changes["moved"])
