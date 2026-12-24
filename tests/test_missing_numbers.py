"""A number nobody has stays unknown. It never turns into a zero or into a verdict."""

from unittest import TestCase

import ads_folder as made
from test_load_ads_again import Again as Loading
from pottery import BOOKINGS, DOOR, SEAT, SPEND, Studio, of
from src.creative_signal import ad_days as days
from src.creative_signal import ad_groups as groups
from src.creative_signal import ad_status as status
from test_ad_groups import ad, day


class Columns(Studio):
    """Which column counts, if several could hold the same number."""

    def more(self, **columns):
        self.edit("results.csv", lambda rows: [row | columns for row in rows])

    def test_an_empty_column_gives_way_to_one_with_numbers(self):
        def swap(rows):
            return [
                {**row, "Spend (EUR)": row[SPEND]} | {SPEND: ""} for row in rows
            ]

        self.edit("results.csv", swap)
        self.load()
        self.assertEqual(self.data()["currency"], "EUR")
        self.assertEqual(self.ask("stop")["all"]["spend"], "EUR 5,289.29")

    def test_the_same_title_twice_is_fine_if_one_is_empty(self):
        self.edit(
            "results.csv",
            lambda rows: [
                {**row, "Amount spent (EUR)": row[SPEND]} | {SPEND: ""} for row in rows
            ],
        )
        self.load()
        self.assertEqual(self.data()["currency"], "EUR")

    def test_two_columns_with_numbers_stop_the_import(self):
        self.more(Inquiries="1")
        with self.assertRaisesRegex(ValueError, "Class bookings.* and Inquiries"):
            self.load()

    def test_two_currencies_with_numbers_stop_the_import(self):
        self.more(**{"Amount spent (EUR)": "1.00"})
        with self.assertRaisesRegex(ValueError, r"\(USD\) and Amount spent \(EUR\)"):
            self.load()

    def test_a_zero_is_a_number(self):
        self.more(Inquiries="0")
        with self.assertRaisesRegex(ValueError, "Keep the one that counts"):
            self.load()

    def test_a_total_row_does_not_fill_a_column(self):
        def swap(rows):
            rows = [{**row, "Spend (EUR)": row[SPEND]} | {SPEND: ""} for row in rows]
            return [*rows, dict.fromkeys(rows[0], "") | {SPEND: "5289.29"}]

        self.edit("results.csv", swap)
        self.load()
        self.assertEqual(self.data()["currency"], "EUR")

    def test_one_empty_column_stays_unknown(self):
        self.load()
        self.results(lambda row: row.update({BOOKINGS: ""}))
        self.load("2026-11-03")
        self.assertIsNone(self.ask("stop")["all"]["results"])
        self.assertIsNone(self.view()["rule"])


class Again(Studio):
    def test_a_file_without_results_keeps_the_open_day(self):
        blank = lambda row: of(row, DOOR) and row["Day"] == "2026-10-30"
        self.results(lambda row: row.update({BOOKINGS: ""}), blank)
        self.load()
        before = self.ask("ad", "--ad", "Door")["ad"]
        self.assertEqual(before["status"], "Too early to say")
        self.edit(
            "results.csv",
            lambda rows: [{k: v for k, v in r.items() if k != BOOKINGS} for r in rows],
        )
        self.load("2026-11-03")
        after = self.ask("ad", "--ad", "Door")["ad"]
        self.assertEqual(after, before)
        self.assertTrue(self.record(DOOR)["days"]["2026-10-30"]["unknown"])
        # The file didn't ask for it, so the preview doesn't ask about it either.
        self.assertNotIn("Meta left days empty", " ".join(self.preview["check"]))
        # A number that comes later still fills it.
        self.edit("results.csv", lambda rows: [{**r, BOOKINGS: "2"} for r in rows])
        self.load("2026-11-04")
        self.assertNotIn("unknown", self.record(DOOR)["days"]["2026-10-30"])


class Spend(Studio):
    """Days without a number for spend."""

    def test_a_week_without_spend_is_no_drop(self):
        late = lambda row: row["Day"] >= "2026-10-26"
        self.results(lambda row: row.update({SPEND: ""}), late)
        self.load()
        found = self.ask("changed", "--from", "2026-10-26", "--to", "2026-11-01")
        self.assertIn("is not known", found["say"])
        self.assertNotIn("%", found["say"])
        self.assertIsNone(found["now"]["spend"])
        titles = [row["title"] for row in found["lists"]]
        self.assertNotIn("Spend is dropping", titles)
        view = self.view(first="2026-10-26", last="2026-11-01")
        kinds = {change["kind"] for change in view["changes"].values()}
        self.assertFalse(kinds & {"up", "down", "steady"})
        self.assertEqual(view["total"]["blank"], view["total"]["days"])

    def test_a_total_says_what_is_missing(self):
        gone = lambda row: of(row, DOOR) and row["Day"] >= "2026-10-31"
        self.results(lambda row: row.update({SPEND: ""}), gone)
        self.load()
        found = self.ask("stop")
        self.assertRegex(found["all"]["spend"], r"^at least USD 5,2\d\d\.\d\d$")
        self.assertEqual(found["all"]["days_without_spend"], 2)
        self.assertIn("2 ad days have no number for spend", " ".join(found["rules"]))
        whole = self.ask("ad", "--ad", "Apron")["ad"]
        self.assertTrue(whole["spend"].startswith("USD"))

    def test_the_question_names_what_is_missing(self):
        gone = lambda row: of(row, DOOR) and row["Day"] == "2026-10-31"
        self.results(lambda row: row.update({SPEND: ""}), gone)
        shown = " ".join(self.run_kit("add-ads", self.ads)["check"])
        self.assertIn("1 ad has no number for spend (Door: 2026-10-31)", shown)
        self.assertIn("outbound clicks (Shelf: 2026-10-13)", shown)

    def test_empty_clicks_can_still_be_zero(self):
        gone = lambda row: of(row, DOOR) and row["Day"] == "2026-10-31"
        self.results(lambda row: row.update({"Outbound clicks": ""}), gone)
        shown = " ".join(self.run_kit("add-ads", self.ads)["check"])
        self.assertIn("no number for outbound clicks (Door: 2026-10-31; Shelf", shown)
        self.assertIn("--zeros-checked", shown)


class Few(Studio):
    """Days in between that nobody loaded don't make a history longer."""

    def test_two_days_far_apart_are_two_days(self):
        ends = ("2026-10-05", "2026-11-01")
        self.edit("results.csv", lambda rows: [r for r in rows if r["Day"] in ends])
        self.load()
        found = self.ask("stop")
        self.assertEqual(found["ads"], [])
        self.assertIn("2 days are too short to say", found["say"])
        view = self.view()
        self.assertEqual(view["quick"], 2)
        empty = [row for row in view["time"]["rows"] if not row["there"]]
        self.assertEqual(len(empty), 2)
        # A person's own amount still counts for a short load.
        self.run_kit("minimum-spend", "1")
        self.assertIsNotNone(self.ask("ad", "--ad", "Door")["ad"]["status"])
        self.assertEqual(self.view()["rule"]["quick"], 0)


class Open(Studio):
    """One day without results takes the average away. The answer says which one."""

    def setUp(self):
        super().setUp()
        last = lambda row: row["Day"] == "2026-11-01"
        self.results(lambda row: row.update({BOOKINGS: ""}), last)
        self.load()

    def test_the_answer_names_the_day_and_what_helps(self):
        found = self.ask("stop")
        self.assertEqual(found["ads"], [])
        self.assertIn("no number of results or no spend: Nov 1", found["say"])
        self.assertIn("Oct 5 to Oct 31", found["say"])
        self.assertIn("--from 2026-10-05 --to 2026-10-31", found["say"])
        self.assertIsNotNone(found["all"]["results"])
        # What it suggests works.
        words = ("--from", "2026-10-05", "--to", "2026-10-31")
        self.assertTrue(self.ask("stop", *words)["status_rule"])

    def test_the_page_says_the_same(self):
        blocked = self.view()["blocked"]
        self.assertEqual(blocked["days"], ["2026-11-01"])
        self.assertEqual(blocked["span"], ["2026-10-05", "2026-10-31"])
        self.assertIsNone(self.view(first="2026-10-05", last="2026-10-31")["blocked"])

    def test_one_ad_names_its_own_days(self):
        self.assertIn(
            "There is no number of results for Nov 1.",
            self.ask("ad", "--ad", "Door")["say"],
        )


class Started(Studio):
    def first(self, **cells):
        """Seat was made on 25 October, and has a row for that day."""
        self.edit(
            "ads.csv",
            lambda rows: [
                r | ({"Created": "2026-10-25"} if of(r, SEAT) else {}) for r in rows
            ],
        )

        def more(rows):
            one = next(row for row in rows if of(row, SEAT))
            new = dict.fromkeys(one, "") | {"Ad ID": one["Ad ID"], "Day": "2026-10-25"}
            return [*rows, new | cells]

        self.edit("results.csv", more)
        self.load()

    def seat(self, *words):
        rows = self.ask("new", *words)["ads"]
        return [row["started"] for row in rows if row["name"] == "Seat"]

    def test_a_day_without_spend_is_no_start(self):
        zero = {SPEND: "0", "Impressions": "1", "Outbound clicks": "0", BOOKINGS: "0"}
        self.first(**zero)
        self.assertEqual(self.seat(), ["2026-10-30"])
        self.assertEqual(self.seat("--days", "7"), ["2026-10-30"])
        # The day itself still counts in the totals.
        self.assertIn("2026-10-25", self.record(SEAT)["days"])

    def test_an_empty_cell_proves_no_start(self):
        self.first(Impressions="1")
        self.assertEqual(self.seat(), ["2026-10-30"])


class Rules(TestCase):
    """The same rules on plain numbers."""

    def test_an_earlier_empty_day_leaves_the_start_open(self):
        rows = {"2026-10-05": day(None), "2026-10-06": day("5.00")}
        self.assertIsNone(days.began(rows, "2026-10-01"))
        # Made after the first loaded day, so it can't be older than that.
        self.assertEqual(days.began(rows, "2026-10-01", "2026-10-05"), "2026-10-06")
        rows["2026-10-05"]["impressions"] = 0
        self.assertEqual(days.began(rows, "2026-10-01"), "2026-10-06")

    def test_unknown_spend_never_reads_as_too_little(self):
        rule = status.rule([ad(1, [day("100.00", leads=10)])], {})
        row = groups.total([groups.sums([day("5.00"), day(None)])])
        self.assertEqual(status.of(row, rule)["why"], "The spend of some days is missing.")

    def test_ads_with_unknown_spend_are_neither_cheap_nor_dear(self):
        ads = [ad(n, [day("50.00", leads=5)] * 10) for n in (1, 2)]
        ads.append(ad(3, [day("1.00", leads=5)] * 9 + [day(None)]))
        rule = status.rule(ads, {})
        named = lambda: [
            row["ad"]
            for found in status.moved(ads, rule, None)["lists"]
            for row in found["ads"]
        ]
        self.assertNotIn("ad-003", named())
        ads[2] = ad(3, [day("1.00", leads=5)] * 10)
        self.assertIn("ad-003", named())


class Loader(Loading):
    """load-ads asks about the number that is really missing."""

    def test_it_asks_for_spend_and_not_for_clicks(self):
        rows = made.days(1)
        rows[3][2] = ""
        made.write(self.ads, [made.ad(1, Question="")], rows)
        look = self.load("--route", "files")
        ask = " ".join(look["ask"])
        self.assertIn("no number for spend (Made-up ad 1: 2026-10-04)", ask)
        self.assertNotIn("Meta gives no number of outbound clicks", ask)
        self.assertNotIn("--zeros-checked", look["then"])
