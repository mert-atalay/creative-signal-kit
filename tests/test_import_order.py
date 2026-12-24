"""Files in any order, as people load them. What was seen last counts. All fictional."""

import os
from itertools import permutations
from unittest.mock import patch

from pottery import BOOKINGS, MUG, SHELF, SPEND, Studio, of
from src.creative_signal.ad_store import owner

SITE = "harbour.kilnleaf.example/"
DAY = "2026-10-05"


class Alone(Studio):
    """Only the ad Mug, with its first result of USD 23.73."""

    def setUp(self):
        super().setUp()
        for name in ("ads.csv", "results.csv"):
            self.edit(name, lambda rows: [r for r in rows if of(r, MUG)][:1])
        self.first = self.rows("ads.csv")[0], self.rows("results.csv")[0]

    def spend(self):
        return self.record(1)["days"][DAY]["spend"]

    def facts(self):
        record = self.record(1)
        return record["campaign"], record["versions"][-1]["page"], self.spend()


class SameExportAgain(Alone):
    """An export that says the same again proves that it was still so on that day."""

    def again(self, *names, day="2026-11-20"):
        """New copies of these files, which load-ads reads on that day."""
        for name in names:
            path = self.ads / name
            before = path.stat().st_mtime_ns
            path.write_bytes(path.read_bytes())
            os.utime(path, ns=(before + 2 * 10**9, before + 2 * 10**9))
            self.assertNotEqual(path.stat().st_mtime_ns, before)
        with patch("src.creative_signal.ad_import._today", return_value=day):
            return self.run_kit("load-ads", "--route", "files")

    def older(self, on="2026-11-10"):
        ad, result = self.first
        self.write("ads.csv", [ad | dict(Campaign="Stale", Link=f"https://{SITE}nov")])
        self.write("results.csv", [result | {SPEND: "50.00"}])
        self.load(on)

    def test_an_older_export_does_not_undo_what_it_confirmed(self):
        self.load("2026-11-02")
        before = self.facts()
        said = self.again("ads.csv", "results.csv")
        self.assertEqual(said["step"], "nothing_new")
        self.assertEqual(self.record(1)["days"][DAY]["read_on"], "2026-11-20")
        self.older()
        self.assertEqual(self.facts(), before)

    def test_a_newer_export_still_counts_after_it(self):
        self.load("2026-11-02")
        self.again("ads.csv", "results.csv")
        self.older(on="2026-11-21")
        self.assertEqual(self.facts(), ("Stale", SITE + "nov", "50.00"))

    def test_the_same_files_read_twice_stay_as_old_as_they_are(self):
        self.load("2026-11-02")
        self.again("ads.csv", "results.csv")
        before = self.record(1)
        for day in ("2026-11-25", "2026-11-28"):
            self.again(day=day)
            self.assertEqual(self.record(1), before)
        self.older(
            on="2026-11-22"
        )  # Newer than the files, whenever someone reads them.
        self.assertEqual(self.facts(), ("Stale", SITE + "nov", "50.00"))

    def test_files_nobody_touched_are_no_new_export(self):
        """add-ads read them before, so load-ads knows nothing newer."""
        self.load("2026-11-02")
        before = self.record(1)
        self.assertEqual(self.again()["step"], "nothing_new")
        self.assertEqual(self.record(1), before)
        self.older()
        self.assertEqual(self.facts(), ("Stale", SITE + "nov", "50.00"))

    def test_new_results_alone_say_nothing_about_the_ad(self):
        self.load("2026-11-02")
        self.again()  # Both files are in now, from the day they were first read.
        before = self.facts()
        self.again("results.csv", day="2026-12-05")
        self.assertEqual(self.record(1)["days"][DAY]["read_on"], "2026-12-05")
        self.older(on="2026-12-01")
        self.assertEqual(self.facts(), ("Stale", SITE + "nov", before[2]))

    def test_a_new_list_of_ads_alone_says_nothing_about_the_results(self):
        self.load("2026-11-02")
        self.again()
        before = self.facts()
        self.again("ads.csv", day="2026-12-05")
        self.older(on="2026-12-01")
        self.assertEqual(self.facts(), (*before[:2], "50.00"))

    def test_a_column_that_is_not_there_was_not_looked_at(self):
        """Spend is from the newest file. It has no bookings, so an older one counts."""
        ad, result = self.first
        self.load("2026-11-02")
        only = {key: value for key, value in result.items() if key != BOOKINGS}
        for first, last in (("2026-11-20", "2026-11-10"), ("2026-11-10", "2026-11-20")):
            with self.subTest(first=first):
                self.setUp()
                self.load("2026-11-02")
                for day in (first, last):
                    late = day == "2026-11-20"
                    row = only if late else result | {SPEND: "50.00", BOOKINGS: "3"}
                    self.write("ads.csv", [{k: ad[k] for k in ad if k != "Campaign"}])
                    self.write("results.csv", [row])
                    self.load(day)
                kept = self.record(1)["days"][DAY]
                self.assertEqual((kept["spend"], kept["leads"]), (result[SPEND], 3))

    def test_a_field_that_is_not_there_keeps_its_own_day(self):
        self.load("2026-11-02")
        ad = self.first[0]
        self.write("ads.csv", [{k: ad[k] for k in ad if k != "Campaign"}])
        self.load("2026-11-20")
        self.older()
        self.assertEqual(self.facts()[0], "Stale")


class CameBack(Alone):
    """A ran, then B, then A again. The files come in any order."""

    B = {"Headline": "Old autumn mug copy."}

    def ad(self, day, **cells):
        self.write("ads.csv", [self.first[0] | cells])
        self.write("results.csv", [self.first[1]])
        self.load(day)

    def result(self, day, on="2026-11-22"):
        """USD 10 and one booking, from a file with results only."""
        (self.ads / "ads.csv").unlink(missing_ok=True)
        row = {"Day": day, SPEND: "10.00", BOOKINGS: "1"}
        self.write("results.csv", [self.first[1] | row])
        self.load(on)

    def headlines(self):
        return [version["headline"] for version in self.record(1)["versions"]]

    def who(self, day):
        """The headline that ran that day, or nothing if nobody can know."""
        found = owner(self.record(1)["versions"], f"2026-{day}")
        return found and found["headline"]

    def test_an_older_export_does_not_become_the_ad_of_today(self):
        a, b = self.first[0]["Headline"], self.B["Headline"]
        self.ad("2026-11-02")
        self.ad("2026-11-20")
        self.ad("2026-11-10", **self.B)
        self.result("2026-11-21")
        self.assertEqual(self.headlines(), [a, b, a])
        self.assertEqual(self.who("11-21"), a)
        for day in ("11-05", "11-10", "11-15", "11-20"):
            self.assertIsNone(self.who(day), day)
        self.assertEqual(self.who("10-05"), a)
        said = self.ask("ad", "--ad", "ad-001")
        self.assertEqual(said["ad"]["spend"], "USD 33.73")
        self.assertEqual(said["ad"]["results"], 2)
        spent = {row["ad"]: row["spend"] for row in said["versions"]}
        self.assertEqual(spent["ad-001-v3"], "USD 10.00")
        self.assertNotIn("USD 10.00", spent.get("ad-001-v2", ""))

    def test_every_order_of_the_files_gives_the_same_days(self):
        a, b = self.first[0]["Headline"], self.B["Headline"]
        files = [("2026-11-02", {}), ("2026-11-10", self.B), ("2026-11-20", {})]
        for order in permutations(files):
            with self.subTest([day for day, _ in order]):
                self.setUp()
                for day, cells in order:
                    self.ad(day, **cells)
                self.assertEqual(self.headlines(), [a, b, a])
                days = [f"11-{day:02d}" for day in (1, 2, 6, 10, 15, 20, 21, 30)]
                self.assertEqual(
                    [self.who(day) for day in days], [a, *[None] * 5, a, a]
                )

    def test_two_versions_that_took_turns_in_every_order(self):
        a, b = self.first[0]["Headline"], self.B["Headline"]
        files = [("11", {}), ("19", self.B), ("23", {}), ("26", self.B)]
        for order in permutations(files):
            with self.subTest([day for day, _ in order]):
                self.setUp()
                for day, cells in order:
                    self.ad(f"2026-11-{day}", **cells)
                self.assertEqual(self.headlines(), [a, b, a, b])
                days = ("10", "15", "20", "24", "27")
                found = [self.who(f"11-{day}") for day in days]
                self.assertEqual(found, [a, None, None, None, b])

    def test_every_order_of_two_versions_too(self):
        """Nobody came back here. Each file fits the version it shows."""
        a, b = self.first[0]["Headline"], self.B["Headline"]
        files = [("2026-11-02", {}), ("2026-11-10", self.B), ("2026-11-20", self.B)]
        for order in permutations(files):
            with self.subTest([day for day, _ in order]):
                self.setUp()
                for day, cells in order:
                    self.ad(day, **cells)
                self.assertEqual(self.headlines(), [a, b])
                self.assertEqual([self.who(d) for d in ("11-01", "11-21")], [a, b])
                self.assertIsNone(self.who("11-06"))

    def test_three_versions_in_every_order(self):
        words = {"02": "One.", "10": "Two.", "20": "Three."}
        for order in permutations(words):
            with self.subTest(order):
                self.setUp()
                for day in order:
                    self.ad(f"2026-11-{day}", Headline=words[day])
                self.assertEqual(self.headlines(), [*words.values()])
                self.assertEqual(self.who("11-01"), "One.")
                self.assertEqual(self.who("11-21"), "Three.")
                self.assertIsNone(self.who("11-15"))

    def test_numbers_and_what_a_person_approved_stay_with_the_first_one(self):
        self.ad("2026-11-02", Permission="yes")
        self.ad("2026-11-20", Permission="yes")
        before = self.record(1)["versions"][0]
        self.assertEqual(before["permission"], "documented")
        self.ad("2026-11-10", **self.B, Permission="")
        first, other, back = self.record(1)["versions"]
        self.assertEqual([first["n"], other["n"], back["n"]], [1, 2, 3])
        self.assertEqual(first["permission"], "documented")
        for version in (other, back):
            self.assertEqual((version["permission"], version["vision"]), ("", None))
        same = ("headline", "text", "button", "page", "goal", "market", "question")
        self.assertEqual([first[k] for k in same], [back[k] for k in same])

    def test_a_start_date_in_the_older_file_is_used(self):
        a, b = self.first[0]["Headline"], self.B["Headline"]
        self.ad("2026-11-02")
        self.ad("2026-11-20")
        head = {"Version start date": ""}
        old, new = self.first[0] | head, self.first[0] | head | self.B
        self.write("ads.csv", [old, new | {"Version start date": "2026-11-08"}])
        self.load("2026-11-10")
        self.assertEqual(self.headlines(), [a, b, a])
        found = [self.who(day) for day in ("11-07", "11-08", "11-09", "11-15", "11-21")]
        self.assertEqual(found, [a, None, b, None, a])

    def test_the_day_it_came_back_can_be_filled_in(self):
        a, b = self.first[0]["Headline"], self.B["Headline"]
        for day, cells in (("02", {}), ("20", {}), ("10", self.B)):
            self.ad(f"2026-11-{day}", **cells)
        rows = [
            {"Ad": "ad-001", "Version": n, "Version start date": f"2026-11-{day}"}
            for n, day in ((2, "05"), (3, "15"))
        ]
        self.write("to-fix.csv", rows)
        self.load("2026-11-22")
        found = [self.who(day) for day in ("11-04", "11-06", "11-14", "11-15", "11-16")]
        self.assertEqual(found, [a, b, b, None, a])

    def test_a_workspace_that_already_mixed_them_up_gives_nobody_those_days(self):
        """An older release put B last, although A was seen after it."""
        version = lambda n, first, last: dict(
            n=n,
            changed=None,
            first_seen=f"2026-11-{first}",
            last_seen=f"2026-11-{last}",
        )
        mixed = [version(1, "02", "20"), version(2, "10", "10")]
        self.assertEqual(owner(mixed, "2026-11-01")["n"], 1)
        for day in ("10", "15", "20", "21", "29"):
            self.assertIsNone(owner(mixed, f"2026-11-{day}"))
        mixed[1]["last_seen"] = "2026-11-25"  # A newer file has shown it since.
        self.assertIsNone(owner(mixed, "2026-11-24"))
        self.assertEqual(owner(mixed, "2026-11-26")["n"], 2)


class SameDay(Studio):
    """A person corrected a link. Another file of that day doesn't know about it."""

    RIGHT, OTHER = SITE + "classes", SITE + "spring"

    def file(self, on, page, name="Mug"):
        def change(rows):
            for row in rows:
                if of(row, SHELF):
                    row["Link"] = "https://" + page
                if of(row, MUG):
                    row["Ad name"] = name

        self.edit("ads.csv", change)
        self.load(on)

    def correct(self, on="2026-11-10"):
        def change(rows):
            for row in rows:
                if row["Ad"] == f"ad-{SHELF:03d}":
                    row["Link"] = "https://" + self.RIGHT

        self.edit("to-fix.csv", change)
        self.load(on)

    def page(self):
        version = self.record(SHELF)["versions"][-1]
        return version["page"], bool(version.get("linked"))

    def test_the_correction_holds_in_both_orders(self):
        for first in ("file", "correction"):
            with self.subTest(first=first):
                self.setUp()
                self.load("2026-11-02")
                if first == "file":
                    self.file("2026-11-10", self.OTHER)
                self.correct()
                self.file("2026-11-10", self.OTHER, name="Mug again")
                self.assertEqual(self.page(), (self.RIGHT, True))
                # That link was there when the person decided, so it stays out.
                self.file("2026-11-12", self.OTHER, name="Mug later")
                self.assertEqual(self.page(), (self.RIGHT, True))

    def test_a_link_that_is_new_the_day_after_counts(self):
        self.load("2026-11-02")
        self.correct()
        self.file("2026-11-10", self.OTHER)
        self.file("2026-11-11", SITE + "summer")
        self.assertEqual(self.page(), (SITE + "summer", False))

    def test_the_file_next_to_the_correction_does_not_undo_it(self):
        self.load("2026-11-02")

        def change(rows):
            for row in rows:
                if of(row, SHELF):
                    row["Link"] = "https://" + self.OTHER

        self.edit("ads.csv", change)
        self.correct()
        self.assertEqual(self.page(), (self.RIGHT, True))

    def test_a_link_nobody_corrected_follows_the_files_of_that_day(self):
        self.load("2026-11-02")
        for page in (self.RIGHT, self.OTHER):
            self.file("2026-11-10", page)
            self.assertEqual(self.page(), (page, False))
