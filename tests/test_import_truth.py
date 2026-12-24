"""What an import may say and change: spend, a corrected page, odd cells. Fictional."""

import json

import ads_folder as made
import fake_meta as fake
import test_load_ads as loaded
from pottery import MUG, SHELF, SPEND, Studio, of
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



