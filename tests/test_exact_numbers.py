"""Numbers are rounded once, when somebody reads them. All fictional.

Each expected number is worked out by hand and stands here as text. None of them comes from
the functions that these tests check.
"""

import json
from shutil import which
from subprocess import run
from unittest import TestCase, skipUnless

from page_numbers import SCRIPT, view_of
from pottery import SPEND, Studio
from src.creative_signal import ad_days as days
from src.creative_signal import ad_groups as groups
from src.creative_signal import ad_status as status
from src.creative_signal import brief_finish as finish
from test_ad_groups import ad, day
from test_brief_finish import brief, image

# A part of 1, the places, and what a person reads. A half goes up.
READS = [
    (29 / 200, 0, "15%"),  # 14.5
    (29 / 2000, 0, "1%"),  # 1.45
    (57 / 200, 0, "29%"),  # 28.5
    (43 / 200, 0, "22%"),  # 21.5
    (1 / 8, 0, "13%"),  # 12.5
    (9 / 200, 2, "4.50%"),
    (9 / 8000, 2, "0.11%"),  # 0.1125
    (41 / 40000, 2, "0.10%"),  # 0.1025
    (69 / 40000, 2, "0.17%"),  # 0.1725
    (43 / 8000, 2, "0.54%"),  # 0.5375
    (57 / 20000, 2, "0.29%"),  # 0.285
    (1 / 1_000_000, 2, "0.00%"),
    (0, 0, "0%"),
    (1, 0, "100%"),
]


class Percent(TestCase):
    def test_a4_a_half_goes_up(self):
        for part, places, said in READS:
            with self.subTest(said):
                self.assertEqual(groups.percent(part, places), said)

    @skipUnless(which("node"), "Node runs the page's own numbers")
    def test_a4_the_page_rounds_the_same_way(self):
        rows = [row[:2] for row in READS]
        program = (
            f"{SCRIPT.read_text('utf8')}\nconsole.log(JSON.stringify("
            f"{json.dumps(rows)}.map((row) => numbers.percent(...row))));"
        )
        done = run(
            ["node", "-"], input=program, check=True, capture_output=True, text=True
        )
        self.assertEqual(json.loads(done.stdout), [said for *_, said in READS])

    def test_a4_a_little_is_still_not_nothing(self):
        self.assertEqual(groups.percent(0.004), "under 1%")
        self.assertIsNone(groups.percent(None))


class Shares(Studio):
    def spend(self, *amounts):
        """Two ads on one day, with these amounts. The others spent nothing."""

        def change(rows):
            first = min(row["Day"] for row in rows)
            rows = [row for row in rows if row["Day"] == first][: len(amounts)]
            for row, amount in zip(rows, amounts):
                row[SPEND] = amount
            return rows

        self.edit("results.csv", change)
        self.load("2026-10-06")
        self.label()

    def said(self, *names):
        return [self.ask("ad", "--ad", name)["ad"]["share_of_spend"] for name in names]

    def names(self):
        """The two ads in the order of their amounts above."""
        return sorted(ad["ad"] for ad in self.data()["ads"] if ad["days"])

    def test_a4_a_change_is_rounded_once(self):
        """124.496 after 100 is 24.496% more. Rounded to 24.5% first, it was 25%."""
        ad = dict(ad="ad-001", running=True, began=None)
        ad["daily"] = {
            "2026-10-01": dict(spend="100"),
            "2026-10-02": dict(spend="124.496"),
        }
        two = (("2026-10-02", "2026-10-02"), ("2026-10-01", "2026-10-01"))
        found = days.changes([ad], two)["ad-001"]["spend"]
        self.assertEqual(groups.percent(found), "24%")

    def test_a4_29_of_200_is_15_percent(self):
        self.spend("29.00", "171.00")
        self.assertEqual(self.said(*self.names()), ["15%", "86%"])

    def test_a4_shares_of_less_than_a_cent(self):
        self.spend("0.004", "0.006")
        self.assertEqual(self.said(*self.names()), ["40%", "60%"])
        one = self.ask("ad", "--ad", self.names()[0])["ad"]
        self.assertEqual(one["spend"], "USD 0.004")
        found = view_of(self.data())
        spent = [found["each"][name]["spend"] for name in self.names()]
        self.assertEqual(spent, ["0.004000", "0.006000"])

    def test_a4_a_missing_number_is_no_zero(self):
        self.spend("", "100.00")
        first, other = self.names()
        self.assertIsNone(self.said(first)[0])
        line = self.ask("ad", "--ad", other)["ad"]
        self.assertIsNone(line["share_of_spend"])
        self.assertEqual(line["share_of_known_spend"], "100%")

    def test_a4_a_zero_is_a_zero(self):
        self.spend("0.00", "100.00")
        self.assertEqual(self.said(*self.names()), ["0%", "100%"])


class Target(TestCase):
    """What a result may cost has to be the same amount after it was saved."""

    settings = dict(currency="USD", result=dict(name="leads", rule=""))

    def line(self, ads, **settings):
        rule = status.rule(ads, self.settings | settings, 0)
        found = finish.line(brief(judge_by="result"), ads, rule, dict(name="leads"))
        return json.loads(json.dumps(found))

    def test_a4_a_target_under_a_cent_is_kept(self):
        # USD 50 for 12,500 results is 0.004 each, and 20% less is 0.0032.
        found = self.line([image(n, 5000, 100, 12_500) for n in range(1, 5)])
        self.assertIn("USD 0.0032 or less", found["good"])
        self.assertEqual(found["counts"]["amount"], "0.0032")

    def test_a4_ordinary_targets_look_as_before(self):
        ads = [image(n, 5000, 100, 5) for n in range(1, 5)]
        self.assertEqual(self.line(ads)["counts"]["amount"], "8.00")
        self.assertEqual(self.line(ads, goal="3")["counts"]["amount"], "3.00")

    def test_a4_an_earlier_brief_with_a_rounded_target_is_mended_or_named(self):
        """1.6.1 saved 0.00 there. The words next to it have the right amount."""
        found = self.line([image(n, 5000, 100, 12_500) for n in range(1, 5)])
        found["counts"]["amount"] = "0.00"
        shown = finish.now_counts(dict(judge_by="result", finish=found), self.settings)
        self.assertNotIn("other", shown)
        self.assertIn("USD 0.0032 or less", shown["good"])


class Start(TestCase):
    """The Apron case: what a day without a number for spend can hide."""

    fifth = dict(impressions=2581, clicks=25, leads=2)

    def began(self, spend, created="2026-10-05", **more):
        rows = {"2026-10-05": day(spend, **(self.fifth | more))}
        rows["2026-10-06"] = day("12.00")
        return days.began(rows, "2026-10-05", created)

    def test_a4_a_day_that_was_seen_without_spend_leaves_the_start_open(self):
        self.assertIsNone(self.began(None))
        self.assertIsNone(self.began(None, impressions=None, clicks=None, leads=None))

    def test_a4_a_known_first_day_is_the_start(self):
        self.assertEqual(self.began("9.00"), "2026-10-05")

    def test_a4_a_day_when_nobody_saw_it_is_no_start(self):
        nothing = dict(impressions=0, clicks=0, leads=0)
        self.assertEqual(self.began("0.00", **nothing), "2026-10-06")
        self.assertEqual(self.began(None, **nothing), "2026-10-06")

    def test_a4_a_day_before_it_was_made_hides_nothing(self):
        self.assertEqual(self.began(None, created="2026-10-06"), "2026-10-06")

    def test_a4_an_open_start_is_in_no_week_and_no_list_of_new_ads(self):
        rows = {"2026-10-05": day(None, **self.fifth), "2026-10-06": day("12.00")}
        apron = ad(1, [], daily=rows, since="2026-10-05", created="2026-10-05")
        found = status.started([apron], None, ["2026-10-05", "2026-10-06"])
        self.assertEqual((found["ads"], found["unsure"]), ([], ["ad-001"]))
        self.assertEqual(sum(len(week["ads"]) for week in found["weeks"]), 0)
