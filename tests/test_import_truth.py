"""What an import may say and change: spend, a corrected page, odd cells. Fictional."""

import json
from itertools import permutations, product

import ads_folder as made
import fake_meta as fake
import test_load_ads as loaded
from pottery import MUG, SHELF, SPEND, Studio, of
from src.creative_signal import ad_store as store

CLASSES = "harbour.kilnleaf.example/classes"
SUMMER = "harbour.kilnleaf.example/summer"
SPRING = "harbour.kilnleaf.example/spring"


class UnknownSpend(Studio):
    def say(self):
        return self.run_kit("load-ads", "--route", "files")["say"]

    def blank(self, where=lambda row: True):
        self.results(lambda row: row.update({SPEND: ""}), where)

    def test_no_spend_at_all_is_unknown_and_not_zero(self):
        self.blank()
        said = self.say()
        self.assertIn("spend unknown", said)
        self.assertNotIn("0.00", said)
        self.assertIn("333 class bookings", said.casefold())

    def test_some_spend_is_a_least_amount(self):
        self.blank(lambda row: of(row, MUG))
        known = sum(float(row[SPEND] or 0) for row in self.rows("results.csv"))
        self.assertIn(f"at least USD {known:,.2f} spent", self.say())

    def test_the_preview_says_how_many_days_have_no_spend(self):
        self.blank(lambda row: of(row, MUG))
        days = sum(of(row, MUG) for row in self.rows("results.csv"))
        found = self.run_kit("add-ads", self.ads, "--read-on", "2026-11-02")
        self.assertEqual(found["results"]["unknown_spend"], days)
        self.blank()
        found = self.run_kit("add-ads", self.ads, "--read-on", "2026-11-02")
        self.assertIsNone(found["results"]["spend"])

    def test_the_costs_after_saving_have_no_made_up_zero(self):
        self.blank(lambda row: of(row, MUG))
        costs = {row["ad"]: row for row in self.load()["costs"]}
        self.assertIsNone(costs["Mug"]["spend"])
        self.assertEqual(costs["Door"]["spend"], "578.64")
        self.assertNotIn("days_without_spend", costs["Door"])

    def test_an_ad_with_some_spend_says_how_many_days_have_none(self):
        self.blank(lambda row: of(row, MUG) and row["Day"] > "2026-10-30")
        costs = {row["ad"]: row for row in self.load()["costs"]}
        self.assertEqual(costs["Mug"]["days_without_spend"], 2)
        self.assertGreater(float(costs["Mug"]["spend"]), 0)

    def test_views_and_clicks_are_unknown_in_the_same_way(self):
        empty = {"Impressions": "", "Outbound clicks": ""}
        self.results(lambda row: row.update(empty))
        said = self.say()
        self.assertIn("impressions unknown", said)
        self.assertIn("outbound clicks unknown", said)
        self.assertIn("USD 5,289.29 spent", said)

    def test_a_real_zero_stays_a_zero(self):
        self.results(lambda row: row.update({SPEND: "0"}))
        said = self.say()
        self.assertIn("USD 0.00 spent", said)
        self.assertNotIn("unknown", said)
        self.assertNotIn("at least USD", said)

    def test_whole_numbers_are_said_as_before(self):
        self.assertIn("USD 5,289.29 spent", self.say())


class NewerCorrection(Studio):
    def link(self, link):
        def change(rows):
            for row in rows:
                if of(row, SHELF):
                    row["Link"] = "https://" + link

        self.edit("ads.csv", change)

    def correct(self, link, on):
        def change(rows):
            for row in rows:
                if row["Ad"] == f"ad-{SHELF:03d}":
                    row["Link"] = "https://" + link

        self.edit("to-fix.csv", change)
        self.load(on)

    def leads_to(self):
        return self.record(SHELF)["versions"][-1]["page"]

    def test_an_older_file_with_an_unseen_page_does_not_undo_it(self):
        self.load("2026-11-02")
        self.correct(CLASSES, "2026-11-10")
        self.link(SUMMER)
        self.load("2026-11-02")
        self.assertEqual(self.leads_to(), CLASSES)

    def test_that_older_page_does_not_come_back_later(self):
        self.load("2026-11-02")
        self.correct(CLASSES, "2026-11-10")
        self.link(SUMMER)
        self.load("2026-11-02")
        self.load("2026-11-12")  # The same words, so nothing in the ad is new.
        self.assertEqual(self.leads_to(), CLASSES)

    def test_a_newer_page_replaces_it(self):
        self.load("2026-11-02")
        self.correct(CLASSES, "2026-11-10")
        self.link(SPRING)
        self.load("2026-11-12")
        self.assertEqual(self.leads_to(), SPRING)

    def test_an_older_file_does_not_undo_a_newer_page_either(self):
        self.load("2026-11-02")
        self.link(SPRING)
        self.load("2026-11-12")
        self.link(SUMMER)
        self.load("2026-11-05")
        self.assertEqual(self.leads_to(), SPRING)

    def test_it_holds_against_the_file_that_comes_with_it(self):
        """A new export and a filled in sheet, both in the folder at once."""
        for before in ("harbour.kilnleaf.example/clay-guide", ""):
            with self.subTest(before=before):
                self.setUp()
                self.bare() if not before else self.link(before)
                self.load("2026-11-02")
                self.link(SPRING)
                self.correct(CLASSES, "2026-11-12")
                self.assertEqual(self.leads_to(), CLASSES)
                # The person has already said no to that link, so it stays out later too.
                self.rename("again")
                self.load("2026-11-13")
                self.assertEqual(self.leads_to(), CLASSES)
                self.link(SUMMER)  # Nobody has seen this one.
                self.load("2026-11-13")
                self.assertEqual(self.leads_to(), SUMMER)

    def bare(self):
        rows = self.rows("ads.csv")
        self.write(
            "ads.csv", [row | {"Link": ""} if of(row, SHELF) else row for row in rows]
        )

    def test_of_two_older_files_the_later_one_counts(self):
        """The newest file has no link, and the two before it come in any order."""
        for order in permutations(
            [("2026-11-26", ""), ("2026-11-11", SUMMER), ("2026-11-13", SPRING)]
        ):
            with self.subTest(order):
                self.setUp()
                for day, page in order:
                    self.link(page) if page else self.bare()
                    self.rename(day)
                    self.load(day)
                self.assertEqual(self.leads_to(), SPRING)

    def test_a_correction_from_before_the_dates_stays(self):
        self.load("2026-11-02")
        self.correct(CLASSES, "2026-11-10")
        path = self.workspace / f"ads/records/ad-{SHELF:03d}.json"
        record = json.loads(path.read_text("utf8"))
        version = record["versions"][0]
        version["linked"] = True
        version.pop("page_on", None)
        path.write_text(json.dumps(record), encoding="utf8")
        self.load("2026-11-11")
        self.assertEqual(self.leads_to(), CLASSES)
        self.link(SPRING)
        self.load("2026-11-12")
        self.assertEqual(self.leads_to(), SPRING)

    def files(self, *steps):
        """Files and corrections in the order somebody loads them, and where it ends."""
        for kind, day, page in steps:
            if kind == "file":
                self.link(page)
                self.rename(day)  # So there is always something new to save.
                self.load(day)
            else:
                self.correct(page, day)
        return self.leads_to()

    def rename(self, name):
        def change(rows):
            for row in rows:
                if of(row, MUG):
                    row["Ad name"] = f"Mug {name}"

        self.edit("ads.csv", change)

    def test_a_file_from_before_the_last_look_does_not_undo_it(self):
        """The link was the same on Nov 12, so what a file from Nov 11 says is over."""
        first = next(r["Link"] for r in self.rows("ads.csv") if of(r, SHELF))
        first = first.removeprefix("https://")
        start = [("file", "2026-11-02", first), ("fix", "2026-11-10", CLASSES)]
        same = ("file", "2026-11-12", first)
        late = ("file", "2026-11-11", SPRING)
        self.assertEqual(self.files(*start, same, late), CLASSES)
        # A link that is new after that still counts.
        self.assertEqual(self.files(("file", "2026-11-13", SPRING)), SPRING)

    def test_results_alone_are_no_look_at_the_link(self):
        self.load("2026-11-02")
        self.correct(CLASSES, "2026-11-10")
        path, rows = self.ads / "ads.csv", self.rows("ads.csv")
        path.unlink()
        self.load("2026-11-12")
        made.table(path, list(rows[0]), [list(row.values()) for row in rows])
        self.link(SPRING)
        self.load("2026-11-11")
        self.assertEqual(self.leads_to(), SPRING)

    def test_a_newer_file_with_nothing_else_new_still_counts_as_a_look(self):
        """load-ads would say that nothing is new, and forget when it looked."""
        self.load("2026-11-02")
        self.correct(CLASSES, "2026-11-10")
        look = self.run_kit("add-ads", self.ads, "--read-on", "2026-11-12")
        self.assertFalse(look["nothing_new"])
        self.load("2026-11-12")
        look = self.run_kit("add-ads", self.ads, "--read-on", "2026-11-12")
        self.assertTrue(look["nothing_new"])

    def test_every_order_of_files_and_a_correction(self):
        """Four files and a correction, loaded in every order. A is the first link."""
        planner = object.__new__(store._Planner)
        days = ("2026-11-05", "2026-11-11", "2026-11-12", "2026-11-12")
        count, held, new_ones = 0, 0, 0
        for pages in product("ABD", repeat=len(days)):
            steps = [*zip(days, pages), ("2026-11-10", "C")]
            for order in permutations(steps):
                version = store._new_version(1, "2026-11-02")
                planner._leads(version, "A", "2026-11-02")
                last, shown, corrected = "2026-11-02", {"A"}, ""
                for day, page in order:
                    before, count = version["page"], count + 1
                    if page == "C":
                        planner._correct(version, page, day)
                        corrected = day
                        continue
                    planner._leads(version, page, day)
                    # `shown` is what the person could see when they corrected it.
                    if not corrected or day <= corrected:
                        shown.add(page)
                    if day < max(last, corrected) or corrected and page in shown:
                        self.assertEqual(version["page"], before, order)
                        held += bool(corrected)
                    else:
                        self.assertEqual(version["page"], page, order)
                        shown.add(page)
                        new_ones += bool(corrected)
                        corrected = ""
                    last = max(last, day)
        self.assertGreater(min(count - held, held, new_ones), 500)


class OlderFile(Studio):
    """A file from before the last one may add what is missing. It undoes nothing."""

    FACTS = {
        "Ad name": ("Shelf two", "name"),
        "Campaign": ("Winter", "campaign"),
        "Ad set": ("Evening", "adset"),
        "Goal": ("Awareness", "goal"),
        "Format": ("carousel", "format"),
        "Market": ("harbour", "market"),
    }

    def change(self, **cells):
        def every(rows):
            return [row | cells if of(row, SHELF) else row for row in rows]

        self.edit("ads.csv", every)

    def fact(self, key):
        record = self.record(SHELF)
        return record[key] if key in record else record["versions"][-1][key]

    def test_no_fact_of_a_newer_file_goes_back(self):
        columns = self.rows("ads.csv")[0].keys()
        found = [name for name in self.FACTS if name in columns]
        self.assertIn("Goal", found)
        before = next(row for row in self.rows("ads.csv") if of(row, SHELF))
        self.load("2026-11-02")
        old = {key: self.fact(self.FACTS[key][1]) for key in found}
        self.change(**{key: self.FACTS[key][0] for key in found})
        self.load("2026-11-12")
        new = {key: self.fact(self.FACTS[key][1]) for key in found}
        self.assertNotEqual(old, new)
        self.change(**{key: before[key] for key in found})
        self.load("2026-11-11")
        self.assertEqual(new, {key: self.fact(self.FACTS[key][1]) for key in found})
        # A newer file still does.
        self.change(**{key: before[key] for key in found})
        self.load("2026-11-13")
        self.assertEqual(old, {key: self.fact(self.FACTS[key][1]) for key in found})

    def test_the_day_an_ad_was_made_does_not_go_back_either(self):
        """From that day on an ad can count as new."""
        for day, on in (("2026-10-20", "2026-11-12"), ("2026-09-01", "2026-11-11")):
            self.edit("ads.csv", lambda rows: [row | {"Created": day} for row in rows])
            self.load(on)
        self.assertEqual(self.record(SHELF)["created"], "2026-10-20")

    def test_pictures_of_other_placements_stay_as_the_newest_file_has_them(self):
        """Another picture in stories means that nobody can tell which one worked."""
        mug = next(row for row in self.rows("ads.csv") if of(row, MUG))["Files"]
        for newest, older in ((mug, ""), ("", mug)):
            with self.subTest(newest=bool(newest)):
                self.setUp()
                placed = lambda name: self.edit(
                    "ads.csv",
                    lambda rows: [
                        row | {"Other placements": name if of(row, SHELF) else ""}
                        for row in rows
                    ],
                )
                placed(newest)
                self.load("2026-11-12")
                found = lambda: self.record(SHELF)["versions"][-1].get("others", [])
                self.assertEqual(len(found()), bool(newest))
                placed(older)
                self.load("2026-11-11")
                self.assertEqual(len(found()), bool(newest))
                self.load("2026-11-13")
                self.assertEqual(len(found()), bool(older))

    def test_an_older_file_fills_what_nobody_said(self):
        before = next(row for row in self.rows("ads.csv") if of(row, SHELF))
        self.change(Campaign="")
        self.load("2026-11-12")
        self.assertEqual(self.fact("campaign"), "")
        self.change(Campaign=before["Campaign"])
        self.load("2026-11-11")
        self.assertEqual(self.fact("campaign"), before["Campaign"])

    def test_of_two_older_files_the_later_one_counts(self):
        """What the newest file leaves empty, in every order of the files."""
        mug = next(row for row in self.rows("ads.csv") if of(row, MUG))["Files"]
        names = [*self.rows("ads.csv")[0], "Created", "Other placements"]
        old = {"Campaign": "Winter", "Goal": "Awareness", "Created": "2026-09-01"}
        new = {"Campaign": "Spring", "Goal": "Leads", "Created": "2026-10-01"}
        files = [
            ("2026-11-26", dict.fromkeys(new, "")),
            ("2026-11-11", old),
            ("2026-11-13", new | {"Other placements": mug}),
        ]
        for order in permutations(files):
            with self.subTest([day for day, _ in order]):
                self.setUp()
                rows = self.rows("ads.csv")
                for day, cells in order:
                    here = [name for name in names if name in {**rows[0], **cells}]
                    self.write(
                        "ads.csv",
                        [
                            {name: row.get(name, "") for name in here}
                            | (cells if of(row, SHELF) else {})
                            for row in rows
                        ],
                    )
                    self.load(day)
                self.assertEqual(self.fact("campaign"), "Spring")
                self.assertEqual(self.fact("goal"), "conversion")
                self.assertEqual(self.fact("created"), "2026-10-01")
                others = self.record(SHELF)["versions"][-1].get("others", [])
                self.assertEqual(len(others), 1)

    def test_a_name_from_the_sheet_holds_against_the_file_next_to_it(self):
        """ads.csv always has a name too. The next newer file says it again."""
        self.load("2026-11-02")

        def name(rows):
            for row in rows:
                if row["Ad"] == f"ad-{SHELF:03d}":
                    row["Ad name"] = "Tall shelf"

        self.edit("to-fix.csv", name)
        self.load("2026-11-12")
        self.assertEqual(self.fact("name"), "Tall shelf")
        self.change(Campaign="Winter")
        self.load("2026-11-12")
        self.assertEqual(self.fact("name"), "Tall shelf")
        self.change(**{"Ad name": "Shelf two"})
        self.load("2026-11-13")
        self.assertEqual(self.fact("name"), "Shelf two")

    def test_a_name_from_the_sheet_holds_when_older_files_come_after_it(self):
        """The newest file was there first, so the person had seen what it says."""
        self.load("2026-11-28")

        def name(rows):
            for row in rows:
                if row["Ad"] == f"ad-{SHELF:03d}":
                    row["Ad name"] = "Tall shelf"

        self.edit("to-fix.csv", name)
        self.load("2026-11-18")
        self.change(**{"Ad name": "Shelf two"})
        self.load("2026-11-20")
        self.assertEqual(self.fact("name"), "Tall shelf")
        self.load("2026-11-29")
        self.assertEqual(self.fact("name"), "Shelf two")

    def test_a_workspace_from_before_the_dates_keeps_what_it_has(self):
        before = next(row for row in self.rows("ads.csv") if of(row, SHELF))
        self.change(Campaign="Winter")
        self.load("2026-11-12")
        path = self.workspace / f"ads/records/ad-{SHELF:03d}.json"
        record = json.loads(path.read_text("utf8"))
        record.pop("said_on", None)
        for version in record["versions"]:
            version.pop("said_on", None)
        path.write_text(json.dumps(record), encoding="utf8")
        self.change(Campaign=before["Campaign"])
        self.load("2026-11-11")
        self.assertEqual(self.fact("campaign"), "Winter")
        self.load("2026-11-13")
        self.assertEqual(self.fact("campaign"), before["Campaign"])


class OwnCells(loaded.Case):
    """The kit takes off the marks that it made, and no others."""

    def words(self):
        path = self.work / "ads/records/ad-001.json"
        versions = json.loads(path.read_text("utf8"))["versions"]
        return versions[-1]["headline"], versions[-1]["text"]

    def loaded(self, **words):
        self.signed_in()
        odd = fake.ad(1, fake.creative(1, **words))
        self.meta.ads = {fake.ad_id(1): odd}
        look = self.load("--route", "api")
        self.load("--confirm", look["confirmation"], "--permission", "yes")

    def files(self):
        look = self.load("--route", "files")
        self.load("--confirm", look["confirmation"])

    def replace(self, change):
        path = self.ads / "ads.csv"
        rows = self.rows("ads.csv")
        change(rows[0])
        made.table(path, list(rows[0]), [list(row.values()) for row in rows])

    def test_another_file_with_the_same_columns_keeps_its_apostrophes(self):
        self.loaded(name="Clay", message="Come and see")
        self.replace(lambda row: row.update({"Headline": "'=2+2"}))
        self.files()
        self.assertEqual(self.words()[0], "'=2+2")

    def test_also_if_the_kit_marked_another_text_there(self):
        self.loaded(name="=1+1", message="Come and see")
        self.replace(lambda row: row.update({"Headline": "'=2+2"}))
        self.files()
        self.assertEqual(self.words()[0], "'=2+2")

    def test_a_file_of_the_kit_with_one_changed_cell_keeps_its_marks(self):
        self.loaded(name="=1+1", message="'@Clay")
        self.replace(lambda row: row.update({"Ad name": "Another name"}))
        self.files()
        self.assertEqual(self.words(), ("=1+1", "'@Clay"))

    def test_the_file_of_the_kit_comes_back_as_it_was(self):
        self.loaded(name="=1+1", message="'@Clay")
        look = self.kit("add-ads", self.ads)
        self.kit("add-ads", self.ads, "--confirm", look["confirmation"])
        self.assertEqual(self.words(), ("=1+1", "'@Clay"))
