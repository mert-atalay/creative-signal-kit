"""Which ads are new: what the files, the API and older workspaces can tell. Fictional."""

import json
from datetime import date
from unittest import TestCase

import ads_folder as made
import fake_meta as fake
from page_numbers import data_of, view_of
from src.creative_signal import ad_folder
from src.creative_signal.contracts import read
import test_load_ads as loading
import test_many_ads as many


class Files(TestCase):
    setUp = many.Command.setUp
    run_kit, confirm, data = (
        getattr(many.Command, name) for name in ("run_kit", "confirm", "data")
    )

    def began(self):
        """The first day of each ad the page calls new."""
        text = (self.workspace / "ads/index.html").read_text(encoding="utf8")
        found = view_of(text)["started"]
        return {row["ad"]: row["began"] for row in found["ads"]}

    def later(self, n, first, count=3):
        return made.days(n, count, start=date.fromisoformat(first))

    def test_an_ad_that_starts_inside_the_loaded_days_is_new(self):
        rows = made.days(1, 14) + self.later(2, "2026-10-10")
        made.write(self.ads, [made.ad(1), made.ad(2)], rows)
        self.confirm()
        self.assertEqual(self.began(), {"ad-002": "2026-10-10"})

    def test_the_day_it_was_made_tells_the_two_apart(self):
        ads = [
            made.ad(1, Created="2026-10-01"),
            made.ad(2, Created="2026-08-02"),
            made.ad(3, Created="2026-10-09T08:15:00-0700"),
            made.ad(4, Created="last week"),
        ]
        rows = made.days(1, 14) + self.later(2, "2026-10-10")
        rows += self.later(3, "2026-10-10") + made.days(4, 14)
        made.write(self.ads, ads, rows)
        self.confirm()
        found = {"ad-001": "2026-10-01", "ad-003": "2026-10-10"}
        self.assertEqual(self.began(), found)
        # A file without that column doesn't take the answer away.
        for row in ads:
            del row["Created"]
        made.write(self.ads, ads, rows)
        self.confirm()
        self.assertEqual(self.began(), found)

    def test_an_ad_from_a_later_file_is_not_new_because_of_that(self):
        """The first file only had some of the ads, such as the 20 that spent the most."""
        made.write(self.ads, [made.ad(1)], made.days(1))
        self.confirm()
        rows = self.later(1, "2026-10-08", 7) + self.later(2, "2026-10-08", 7)
        rows += self.later(3, "2026-10-10")
        made.write(self.ads, [made.ad(1), made.ad(2), made.ad(3)], rows)
        self.confirm()
        self.assertEqual(self.began(), {"ad-003": "2026-10-10"})

    def test_earlier_days_can_show_when_it_started(self):
        rows = self.later(1, "2026-10-08", 7) + self.later(2, "2026-10-08", 7)
        made.write(self.ads, [made.ad(1), made.ad(2)], rows)
        self.confirm()
        self.assertEqual(self.began(), {})
        rows = made.days(1) + self.later(2, "2026-10-05")
        made.write(self.ads, [made.ad(1), made.ad(2)], rows)
        self.confirm()
        self.assertEqual(self.began(), {"ad-002": "2026-10-05"})

    def test_an_older_workspace_starts_from_its_first_loaded_day(self):
        rows = made.days(1, 14) + self.later(2, "2026-10-10")
        made.write(self.ads, [made.ad(1), made.ad(2)], rows)
        self.confirm()
        for path in (self.workspace / "ads/records").glob("ad-*.json"):
            record = read(path)
            del record["since"], record["created"]
            path.write_text(json.dumps(record), encoding="utf8")
        self.run_kit("minimum-spend", "auto")
        self.assertEqual(self.began(), {"ad-002": "2026-10-10"})
        rows = self.later(1, "2026-10-15", 7) + self.later(2, "2026-10-15", 7)
        rows += self.later(3, "2026-10-16")
        made.write(self.ads, [made.ad(1), made.ad(2), made.ad(3)], rows)
        self.confirm()
        self.assertEqual(self.began(), {"ad-002": "2026-10-10", "ad-003": "2026-10-16"})

    def test_a_person_can_say_what_a_good_cost_is(self):
        made.write(self.ads, [made.ad(1)])
        head = (*made.RESULTS, "Results (Website leads, 7-day click)")
        rows = [[*row, 10] for row in made.days(1, 14, spend="105.00")]
        made.table(self.ads / "results.csv", head, rows)
        self.confirm()
        done = self.run_kit("good-cost", "12.50")
        self.assertEqual((done["goal"], done["currency"]), ("12.50", "USD"))
        self.assertIn("goal of USD 12.50", done["rule"])
        status = lambda: view_of(self.data())["own"]["ad-001"]
        self.assertEqual(status()["name"], "Works well")
        self.confirm()  # It stays when results come in again.
        self.assertIn("Your goal is USD 12.50", status()["why"])
        self.run_kit("good-cost", "auto")
        # This is the only ad, so it can’t be cheaper than the others.
        self.assertIn("no other ad", status()["why"])
        # A goal for leads says nothing about another result.
        self.run_kit("good-cost", "12.50")
        head = (*made.RESULTS, "Results (Purchases, 7-day click)")
        made.table(self.ads / "results.csv", head, rows)
        look = self.run_kit("add-ads", self.ads)
        self.assertIn("goal of 12.50", json.dumps(look, ensure_ascii=False))
        self.confirm()
        self.assertIsNone(self.data()["goal"])


    def test_a_goal_set_before_any_result_stays(self):
        """There was no other result, so nothing is mixed up."""
        made.write(self.ads, [made.ad(1)])
        made.table(self.ads / "results.csv", made.RESULTS, made.days(1, 14))
        self.confirm()
        self.run_kit("good-cost", "40")
        head = (*made.RESULTS, "Results (Purchases, 7-day click)")
        rows = [[*row, 1] for row in made.days(1, 14)]
        made.table(self.ads / "results.csv", head, rows)
        look = self.run_kit("add-ads", self.ads)
        self.assertNotIn("another result", json.dumps(look, ensure_ascii=False))
        self.confirm()
        self.assertEqual(self.data()["goal"], "40")

    def test_a_time_in_another_zone_does_not_make_an_ad_new(self):
        """In UTC it can be the next day already. Then the earlier day counts."""
        read = lambda text: ad_folder._made(text)
        for text, day in (
            ("2026-10-09", "2026-10-09"),
            ("2026-10-09T08:15:00-0700", "2026-10-09"),
            ("2026-10-09 23:15", "2026-10-09"),
            ("2026-10-09T03:15:00+0000", "2026-10-08"),
            ("2026-10-09T03:15:00Z", "2026-10-08"),
            ("2026-10-09T15:15:00+0000", "2026-10-09"),
            ("last week", ""),
            ("", ""),
        ):
            self.assertEqual(read(text), day, text)


class Api(loading.Case):
    def test_the_day_an_ad_was_made_counts_where_the_account_is(self):
        """Vancouver is seven hours behind, so it was still the day before there."""
        self.meta.ads = {
            fake.ad_id(1): fake.ad(1, created_time="2026-10-24T05:30:00+0000"),
            fake.ad_id(2): fake.ad(2, created_time="2026-10-24T09:30:00+0000"),
            fake.ad_id(3): fake.ad(3, created_time="soon"),
            fake.ad_id(4): fake.ad(4),
        }
        self.signed_in()
        look = self.load("--route", "api", "--result", "none")
        self.assertTrue(
            any("created_time" in target for _, _, target, _ in self.meta.requests)
        )
        self.assertEqual(
            [row["Created"] for row in self.rows("ads.csv")],
            ["2026-10-23", "2026-10-24", "", ""],
        )
        self.load("--confirm", look["confirmation"])
        text = (self.work / "ads/index.html").read_text(encoding="utf8")
        self.assertNotIn("created_time", json.dumps(data_of(text)))
