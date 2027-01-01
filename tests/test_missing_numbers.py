"""A number nobody has stays unknown. It never turns into a zero or into a verdict."""

from itertools import product
from unittest import TestCase

import ads_folder as made
from test_load_ads_again import Again as Loading
from pottery import BOOKINGS, DOOR, MUG, SEAT, SHELF, SPEND, Studio, of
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
            return [{**row, "Spend (EUR)": row[SPEND]} | {SPEND: ""} for row in rows]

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


class NoStatus(Studio):
    """Without an average, the reason is the true one: unknown, zero or free."""

    CASES = (
        ({BOOKINGS: ""}, "261 ad days have no number of results", "unknown"),
        ({BOOKINGS: "0"}, "no result counts or none came", "none"),
        ({SPEND: "", BOOKINGS: ""}, "261 ad days have no number of results", "unknown"),
        ({SPEND: "0"}, "the results cost nothing", "free"),
        ({SPEND: ""}, "no spend", None),  # The days that are open.
    )

    def test_every_reason(self):
        for cells, reason, key in self.CASES:
            with self.subTest(cells):
                self.setUp()
                self.results(lambda row: row.update(cells))
                self.load()
                for words in (["stop"], ["more"], ["works"], ["ad", "--ad", "Door"]):
                    said = self.ask(*words)["say"]
                    self.assertIn(reason, said)
                    self.assertEqual("none came" in said, key == "none", said)
                found = self.view()
                self.assertEqual(found["none"] and found["none"]["key"], key)
                self.assertEqual(found["blocked"] is None, key is not None)
                self.assertIn(reason, self.run_kit("good-cost", "9")["rule"])


class Waiting(Studio):
    """What the ads that wait have cost, in the report and on the page."""

    def say(self):
        found = self.load()
        return found, self.data()["next"]["said"][-1]

    def test_with_every_number_it_is_an_amount(self):
        found, said = self.say()
        self.assertGreater(float(found["waiting_spend"]), 0)
        self.assertNotIn("waiting_days_without_spend", found)
        self.assertRegex(said, r"^USD [\d,]+\.\d\d isn’t compared yet")

    def test_with_some_missing_it_is_the_least(self):
        gone = lambda row: of(row, SHELF) and row["Day"] >= "2026-10-31"
        self.results(lambda row: row.update({SPEND: ""}), gone)
        found, said = self.say()
        self.assertEqual(found["waiting_days_without_spend"], 2)
        self.assertRegex(said, r"^At least USD [\d,]+\.\d\d isn’t compared yet")

    def test_with_all_of_it_missing_nobody_knows(self):
        self.results(lambda row: row.update({SPEND: ""}))
        found, said = self.say()
        self.assertIsNone(found["waiting_spend"])
        self.assertRegex(said, "^An unknown amount isn’t compared yet")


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
        # It was seen on the 25th, so the 30th isn't surely its first day either.
        self.assertEqual(self.seat(), [])


class Rules(TestCase):
    """The same rules on plain numbers."""

    def test_an_earlier_empty_day_leaves_the_start_open(self):
        rows = {"2026-10-05": day(None), "2026-10-06": day("5.00")}
        self.assertIsNone(days.began(rows, "2026-10-01"))
        # It was made that day and people saw it, so the next day is no sure start.
        self.assertIsNone(days.began(rows, "2026-10-01", "2026-10-05"))
        rows["2026-10-05"]["impressions"] = 0
        self.assertEqual(days.began(rows, "2026-10-01"), "2026-10-06")

    def test_unknown_spend_never_reads_as_too_little(self):
        rule = status.rule([ad(1, [day("100.00", leads=10)])], {})
        row = groups.total([groups.sums([day("5.00"), day(None)])])
        self.assertEqual(
            status.of(row, rule, "ad-002")["why"], "The spend of some days is missing."
        )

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


class Shares(TestCase):
    """A share of the spend needs every number of its own ad and a total above zero."""

    KINDS = dict(
        known=[day("30.00")],
        zero=[day("0.00")],
        half=[day("30.00"), day(None)],
        gone=[day(None)],
    )

    def test_every_mix_of_known_and_unknown(self):
        for one, other in product(self.KINDS, repeat=2):
            with self.subTest(ad=one, rest=other):
                mine, rest = (groups.sums(self.KINDS[key]) for key in (one, other))
                share = groups.share([mine], [mine, rest])
                if one in ("half", "gone") or not mine["spend"] + rest["spend"]:
                    self.assertIsNone(share)
                else:
                    whole = 30 * (one == "known") + 30 * (other in ("known", "half"))
                    self.assertAlmostEqual(share, 30 * (one == "known") / whole)

    def test_nothing_has_no_share(self):
        self.assertIsNone(groups.share([], []))


class Holes(Studio):
    """Empty cells of every kind, and all that the kit says about them."""

    MUG = staticmethod(lambda row: of(row, MUG))
    WEEK = staticmethod(lambda row: of(row, MUG) and row["Day"] >= "2026-10-26")
    ALL = staticmethod(lambda row: True)
    QUESTIONS = "stop more changed new lose works make alike".split()

    def answers(self):
        """Every answer, for all days and for the last week."""
        for words in ((), ("--days", "7")):
            for question in self.QUESTIONS:
                yield question, self.ask(question, *words)
            for name in ("Mug", "Door", "Apron"):
                yield name, self.ask("ad", "--ad", name, *words)

    def walk(self, value, all_):
        if isinstance(value, list):
            for one in value:
                self.walk(one, all_)
        elif isinstance(value, dict):
            self.numbers(value, all_)
            for one in value.values():
                self.walk(one, all_)
        elif isinstance(value, str) and "days_without_spend" in all_:
            self.assertNotRegex(value, r"\d% of (the |your )?spend")

    def numbers(self, row, all_):
        if "spend" in row and "cost_per_result" in row:
            for key, gone in (("spend", "spend"), ("results", "results")):
                said = str(row[key] or "")
                if row.get(f"days_without_{gone}"):
                    self.assertRegex(said, "^$|^at least ", row)
                    self.assertNotRegex(said, r"least (USD )?0(\.00)?$", row)
                else:
                    self.assertNotIn("at least", said, row)
        if "share_of_spend" in row:
            known = row.get("share_of_known_spend")
            if row.get("days_without_spend"):
                self.assertIsNone(row["share_of_spend"], row)
                self.assertIsNone(known, row)
            elif "days_without_spend" in all_:
                self.assertIsNone(row["share_of_spend"], row)
            else:
                self.assertNotIn("share_of_known_spend", row)
                self.assertRegex(row["share_of_spend"], r"^(under )?\d+%$", row)

    def test_no_answer_turns_an_unknown_number_into_one(self):
        cells = (SPEND,), (BOOKINGS,), (SPEND, BOOKINGS)
        self.load()
        self.label()
        whole = (self.ads / "results.csv").read_text("utf8")
        for n, (gone, where) in enumerate(product(cells, ("MUG", "WEEK", "ALL"))):
            (self.ads / "results.csv").write_text(whole, "utf8")
            empty = dict.fromkeys(gone, "")
            self.results(lambda row: row.update(empty), getattr(self, where))
            self.load(f"2026-11-{n + 3:02d}")
            for question, found in self.answers():
                with self.subTest(gone=gone, where=where, question=question):
                    self.walk(found, found["all"])

    def test_an_ad_without_spend_has_no_share(self):
        self.results(lambda row: row.update({SPEND: ""}), self.MUG)
        self.load()
        mug = self.ask("ad", "--ad", "Mug")["ad"]
        self.assertIsNone(mug["spend"])
        self.assertIsNone(mug["share_of_spend"])
        self.assertNotIn("share_of_known_spend", mug)
        self.assertEqual(mug["results"], 23)
        # By hand: the three ads took 1,525.74 and the two took 1,146.66 of 4,712.16.
        # The sentence only counts the ads that hold up among so many.
        self.assertIn("USD 1,525.74, 32% of the known spend", self.ask("stop")["say"])
        self.assertIn("USD 1,146.66, 24% of the known spend", self.ask("more")["say"])
        door = self.ask("ad", "--ad", "Door")["ad"]
        self.assertIsNone(door["share_of_spend"])
        self.assertRegex(door["share_of_known_spend"], r"^\d+%$")

    def test_an_ad_that_really_spent_nothing_has_zero(self):
        self.results(lambda row: row.update({SPEND: "0"}), self.MUG)
        self.load()
        mug = self.ask("ad", "--ad", "Mug")["ad"]
        self.assertEqual((mug["spend"], mug["share_of_spend"]), ("USD 0.00", "0%"))

    def test_no_spend_at_all_has_no_share(self):
        for cell in ("0", ""):
            with self.subTest(cell=cell):
                self.results(lambda row: row.update({SPEND: cell}))
                self.load("2026-11-03" if cell else "2026-11-04")
                self.assertIsNone(self.ask("ad", "--ad", "Mug")["ad"]["share_of_spend"])

    def test_the_briefs_say_it_too(self):
        self.results(lambda row: row.update({SPEND: "", BOOKINGS: ""}), self.MUG)
        self.load()
        self.label()
        job = self.run_kit("next-briefs")
        rows = [row for page in job["groups"].values() for row in page]
        self.assertTrue(any(row.get("days_without_spend") for row in rows))
        self.assertTrue(any(row.get("days_without_results") for row in rows))
        for row in rows:
            self.walk(row, dict(days_without_spend=1))
        self.assertIn("no number for spend", " ".join(job["notes"]))

    def test_the_closest_ad_says_what_is_missing(self):
        self.results(lambda row: row.update({SPEND: "", BOOKINGS: ""}), self.MUG)
        self.load()
        mug = next(row for row in self.rows("ads.csv") if of(row, MUG))
        words = ("--headline", mug["Headline"], "--text", mug["Post text"])
        words += ("--permission", "yes")
        found = self.run_kit("check-ad", self.ads / "media" / mug["Files"], *words)
        near = next(row for row in found["closest"] if row["title"] == "Mug")
        self.assertIsNone(near["spend"])
        self.assertIsNone(near["results"])
        self.assertEqual(near["days_without_spend"], 28)
        self.assertEqual(near["days_without_results"], 28)

    def test_a_goal_with_unknown_spend_is_not_the_main_one(self):
        """Nobody knows what most of the spend is for if some of it is unknown."""
        goal = lambda row: {
            "Goal": "Awareness" if row["Ad name"] == "Wheel video" else "Leads"
        }
        self.edit("ads.csv", lambda rows: [row | goal(row) for row in rows])
        self.load()
        self.assertIn("most of your spend is for", self.ask("stop")["say"])
        self.results(lambda row: row.update({SPEND: ""}), self.MUG)
        self.load("2026-11-03")
        self.assertNotIn("most of your spend is for", self.ask("stop")["say"])


class Preview(Studio):
    """What a person reads before the yes is what the kit saves and says later."""

    COLUMNS = dict(
        spend=SPEND,
        impressions="Impressions",
        outbound_clicks="Outbound clicks",
        results=BOOKINGS,
    )
    WORDS = dict(
        spend="spen[td]",
        impressions="impressions",
        outbound_clicks="outbound clicks",
        results="Class bookings",
    )
    WHERE = dict(
        nowhere=lambda row: False,
        one_ad=lambda row: of(row, MUG),
        everywhere=lambda row: True,
    )

    def setUp(self):
        super().setUp()
        # The example has one empty click cell. Here every cell has a number first.
        self.results(
            lambda row: row.update({"Outbound clicks": "0"}),
            lambda row: not row["Outbound clicks"],
        )
        self.whole = (self.ads / "results.csv").read_text("utf8")

    def cells(self, column, where, cell=""):
        (self.ads / "results.csv").write_text(self.whole, "utf8")
        self.results(lambda row: row.update({column: cell}), self.WHERE[where])
        return [row[column] for row in self.rows("results.csv")]

    def look(self, *words):
        return self.run_kit("add-ads", self.ads, *words)["results"]

    def test_each_column_known_in_part_and_not_at_all(self):
        for (key, column), where in product(self.COLUMNS.items(), self.WHERE):
            with self.subTest(column=key, empty=where):
                cells = self.cells(column, where)
                empty = cells.count("")
                found = self.look()
                self.assertEqual(found["empty_cells"], empty)
                self.assertEqual(found.get(f"unknown_{key}", 0), empty)
                there = sum(float(cell) for cell in cells if cell)
                if empty == len(cells):
                    self.assertIsNone(found[key])
                else:
                    self.assertAlmostEqual(float(found[key]), there, 2)
                say = self.run_kit("load-ads", "--route", "files")["say"]
                word = self.WORDS[key]
                least = rf"at least [^,.]*[\d.,]+ [^,.]*{word}"
                if empty == len(cells):
                    self.assertRegex(say, rf"{word}[^,.]* unknown")
                    self.assertNotRegex(say, rf"\b0 {word}")
                elif empty:
                    self.assertRegex(say, least)
                else:
                    self.assertNotRegex(say, "at least|unknown")

    def test_a_zero_that_somebody_gave_is_a_zero(self):
        self.cells(BOOKINGS, "everywhere", "0")
        found = self.look()
        self.assertEqual((found["results"], found["empty_cells"]), (0, 0))
        self.assertIn(
            "with 0 Class bookings", self.run_kit("load-ads", "--route", "files")["say"]
        )

    def test_zeros_next_to_empty_cells_prove_nothing(self):
        """“At least 0” says nothing, and after the yes the answer is “not known”."""
        for key, column in self.COLUMNS.items():
            with self.subTest(column=key):
                self.cells(column, "everywhere", "0")
                self.results(lambda row: row.update({column: ""}), self.WHERE["one_ad"])
                if key == "impressions":
                    self.results(lambda row: row.update({"Outbound clicks": ""}))
                empty = [row[column] for row in self.rows("results.csv")].count("")
                found = self.look()
                self.assertIsNone(found[key])
                self.assertEqual(found[f"unknown_{key}"], empty)
                say = self.run_kit("load-ads", "--route", "files")["say"]
                self.assertRegex(say, rf"{self.WORDS[key]}[^,.]* unknown")
                self.assertNotIn("at least 0", say)
                self.assertNotIn("at least USD 0", say)

    def test_briefs_keep_incomplete_click_rates_out_of_comparisons(self):
        self.cells("Impressions", "one_ad")
        self.load()
        self.label()
        job = self.run_kit("next-briefs")
        groups = [group for page in job["groups"].values() for group in page]
        missing = [g for g in groups if g.get("days_without_impressions")]
        self.assertTrue(missing)
        self.assertTrue(all(g["click_rate"] is None for g in missing))
        self.assertTrue(any(g["click_rate"] is not None for g in groups))
        self.assertIn("click rate", " ".join(job["notes"]))

    def test_clicks_count_without_the_impressions_of_that_day(self):
        """Only the click rate needs both. The clicks themselves are known."""
        for where, after in (("everywhere", ""), ("after", "2026-10-20")):
            with self.subTest(where):
                (self.ads / "results.csv").write_text(self.whole, "utf8")
                self.results(
                    lambda row: row.update({"Impressions": ""}),
                    lambda row: row["Day"] > after,
                )
                rows = self.rows("results.csv")
                clicks = sum(int(row["Outbound clicks"]) for row in rows)
                self.assertEqual(self.look()["outbound_clicks"], clicks)
                self.load()
                total = self.view()["total"]
                self.assertEqual((total["clicks"], total["unclicked"]), (clicks, 0))
                both = [row for row in rows if row["Impressions"]]
                seen = sum(int(row["Impressions"]) for row in both)
                rate = sum(int(row["Outbound clicks"]) for row in both)
                self.assertEqual(total["ctr"], rate / seen if seen else None)

    def test_checked_zeros_are_zeros_in_the_preview_too(self):
        for column, key in ((BOOKINGS, "results"), ("Outbound clicks",) * 2):
            key = key if key == "results" else "outbound_clicks"
            for where in ("one_ad", "everywhere"):
                with self.subTest(column=column, empty=where):
                    cells = self.cells(column, where)
                    found = self.look("--zeros-checked")
                    self.assertEqual(found[key], sum(int(c) for c in cells if c))
                    self.assertNotIn(f"unknown_{key}", found)
                    self.assertEqual(found["empty_cells"], 0)

    def test_a_zero_from_an_earlier_load_is_still_one(self):
        self.cells(BOOKINGS, "one_ad")
        self.assertEqual(self.look()["unknown_results"], 28)
        self.load("2026-11-02", "--zeros-checked")
        found = self.look()
        self.assertNotIn("unknown_results", found)
        self.assertEqual(found["empty_cells"], 0)

    def test_the_numbers_of_an_older_file_are_the_ones_in_it(self):
        """What is saved stays. The person still compares this file with Ads Manager."""
        self.load("2026-11-10")
        cells = self.cells(BOOKINGS, "one_ad")
        words = ("add-ads", self.ads, "--read-on", "2026-11-05")
        found = self.run_kit(*words)["results"]
        self.assertEqual(found["results"], sum(int(cell) for cell in cells if cell))
        self.assertEqual(found["unknown_results"], 28)

    def test_a_file_without_results_says_nothing_about_them(self):
        self.edit(
            "results.csv",
            lambda rows: [{k: v for k, v in r.items() if k != BOOKINGS} for r in rows],
        )
        found = self.look()
        self.assertNotIn("results", found)
        self.assertNotIn("unknown_results", found)

    def test_it_stays_unknown_after_the_yes(self):
        self.cells(BOOKINGS, "everywhere")
        self.load()
        found = self.ask("more")
        self.assertIsNone(found["all"]["results"])
        self.assertEqual(found["all"]["days_without_results"], 261)
        self.assertEqual(self.view()["total"]["unknown"], 261)

    def test_a_part_stays_a_part_after_the_yes(self):
        cells = self.cells(BOOKINGS, "nowhere")
        self.results(
            lambda row: row.update({BOOKINGS: ""}),
            lambda row: of(row, MUG) and row["Day"] >= "2026-10-26",
        )
        report = self.load()
        mug = next(row for row in report["costs"] if row["ad"] == "Mug")
        self.assertGreater(mug["results"], 0)
        self.assertEqual(mug["days_without_results"], 7)
        found = self.ask("more")
        self.assertRegex(found["all"]["results"], r"^at least \d+$")
        self.assertLess(int(found["all"]["results"][9:]), sum(map(int, cells)))
        self.assertIn("7 ad days have no number of results", " ".join(found["rules"]))
