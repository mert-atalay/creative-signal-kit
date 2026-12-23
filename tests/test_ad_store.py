"""Keep many ads, their versions and their results. Every ad here is fictional."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import ads_folder as made
from src.creative_signal import ad_store
from src.creative_signal.ad_folder import read_folder
from src.creative_signal.ad_store import Store, built, plan
from src.creative_signal.contracts import ROOT, read
from src.creative_signal.metrics import _read
from src.creative_signal.onboard import onboard
from src.creative_signal.review import validate_inventory

TODAY = "2026-12-01"


class Case(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.ads = self.home / "my-ads"
        self.workspace = self.home / "brand"
        onboard(self.workspace, read(ROOT / "examples/onboarding.json"))
        self.brand = read(self.workspace / "brand.json")
        self.tax = read(self.workspace / "taxonomy.json")
        self.store = Store(self.workspace)

    def plan(self, today=TODAY, **options):
        folder = read_folder(self.ads)
        return plan(self.store, folder, self.brand, today=today, **options)

    def run_import(self, today=TODAY, **options):
        planned = self.plan(today, **options)
        self.store.commit(planned)
        return planned

    def built(self):
        return built(self.store.load(), self.brand, TODAY)

    def ad(self, name="ad-001"):
        return next(row for row in self.built().ads if row["ad"] == name)


class ManyAds(Case):
    def test_ads_with_everything_are_ready(self):
        made.write(self.ads, [made.ad(1), made.ad(2)], made.days(1) + made.days(2))
        self.run_import()
        result = self.built()
        self.assertEqual([row["ready"] for row in result.ads], [True, True])
        self.assertEqual(
            [u["revision_id"] for u in result.batch["units"]], ["ad-001", "ad-002"]
        )
        unit = result.batch["units"][0]
        self.assertEqual((unit["format"], unit["status"]), ("static", "active"))
        self.assertEqual(unit["last_delivery"], "2026-10-07")
        self.assertEqual(unit["copy"]["headline"], "Headline 1")
        validate_inventory(self.brand, self.tax, result.batch)

    def test_meta_ids_are_in_one_file_only(self):
        made.write(self.ads, [made.ad(1)], made.days(1))
        self.run_import()
        holding = [
            p.name
            for p in self.store.root.rglob("*.json")
            if made.ad_id(1) in p.read_text(encoding="utf8")
        ]
        self.assertEqual(holding, ["ids.json"])
        result = self.built()
        self.assertNotIn(made.ad_id(1), repr(result))

    def test_what_is_missing_is_said_and_the_other_ads_go_on(self):
        made.write(
            self.ads,
            [
                made.ad(1),
                made.ad(2, Button="", Question=""),
                made.ad(3, Files="a.png|b.png|c.png"),
            ],
        )
        (self.ads / "media/c.png").unlink()
        self.run_import()
        ready, words, cards = self.built().ads
        self.assertTrue(ready["ready"])
        self.assertEqual(
            [gap[0] for gap in words["versions"][0]["gaps"]], ["Button", "Question"]
        )
        self.assertEqual(
            cards["versions"][0]["gaps"], [("Files", "Add the picture for card 3.")]
        )

    def test_a_missing_picture_can_be_added_later(self):
        made.write(self.ads, [made.ad(1)], pictures=False)
        self.run_import()
        self.assertEqual(
            self.ad()["versions"][0]["gaps"], [("Files", "Add the picture.")]
        )
        made.picture(self.ads / "media/ad-1.png", 1)
        self.run_import()
        self.assertTrue(self.ad()["ready"])
        self.assertEqual(len(self.ad()["versions"]), 1)

    def test_a_picture_that_cannot_be_read_holds_back_only_its_ad(self):
        made.write(self.ads, [made.ad(1), made.ad(2)])
        (self.ads / "media/ad-1.png").write_text("not a picture")
        self.run_import()
        one, two = self.built().ads
        self.assertIn("can’t be read", one["versions"][0]["gaps"][0][1])
        self.assertTrue(two["ready"])

    def test_permission_is_never_guessed_and_does_not_hold_an_ad_back(self):
        ads = [made.ad(1, Permission=""), made.ad(2, Permission="no")]
        made.write(self.ads, ads)
        self.run_import()
        units = self.built().batch["units"]
        self.assertEqual(
            [u["checks"]["rights"] for u in units], ["unknown", "restricted"]
        )
        self.run_import(permission=True)
        units = self.built().batch["units"]
        self.assertEqual(
            [u["checks"]["rights"] for u in units], ["documented", "restricted"]
        )

    def test_a_question_is_answered_once_for_a_campaign(self):
        ads = [made.ad(n, Campaign="Autumn", Question="") for n in (1, 2, 3)]
        ads[1]["Question"] = "How do I choose the clay for my project?"
        made.write(self.ads, [*ads, made.ad(4, Campaign="Other", Question="")])
        self.run_import()
        self.assertEqual([a["ready"] for a in self.built().ads], [True] * 3 + [False])
        ads[2]["Question"] = "first_visit"
        made.write(self.ads, ads)
        self.run_import()
        self.assertEqual(
            [u["intent"]["need"] for u in self.built().batch["units"]],
            ["choose_clay", "first_visit"],
        )
        # Two answers in one campaign settle nothing for an ad without its own.
        self.assertFalse(self.ad("ad-001")["ready"])

    def test_an_answer_that_is_not_on_your_list_names_the_choices(self):
        made.write(self.ads, [made.ad(1, Question="sensitive")])
        with self.assertRaises(ValueError) as caught:
            self.plan()
        self.assertIn(
            "ads.csv, row 2: Question should be first_visit or choose_clay.",
            str(caught.exception),
        )
        self.assertNotIn("sensitive", str(caught.exception))

    def test_results_without_words_show_an_ad_with_things_missing(self):
        made.write(self.ads, [made.ad(1)], made.days(1) + made.days(9))
        self.run_import()
        stub = self.ad("ad-002")
        self.assertFalse(stub["ready"])
        self.assertEqual(stub["results"]["days"], 7)
        made.write(self.ads, [made.ad(9)])
        self.run_import()
        self.assertTrue(self.ad("ad-002")["ready"])
        self.assertEqual(len(self.ad("ad-002")["versions"]), 1)

    def test_mixed_ads_count_in_spend_but_are_not_compared(self):
        ads = [made.ad(1), made.ad(2, Format="mixed")]
        made.write(self.ads, ads, made.days(1) + made.days(2))
        self.run_import()
        result = self.built()
        self.assertEqual([u["revision_id"] for u in result.batch["units"]], ["ad-001"])
        self.assertTrue(self.ad("ad-002")["mixed"])
        rows = self.rows(result)
        self.assertEqual({r["revision_id"] for r in rows}, {"ad-001", ""})
        self.assertEqual(len(rows), 14)

    def rows(self, result):
        target = self.home / "delivery.csv"
        target.write_text(result.delivery, encoding="utf8")
        return list(_read(target, self.brand["workspace_id"])[0])

    def test_campaigns_and_ad_sets_keep_their_names_as_short_ones(self):
        made.write(self.ads, [made.ad(1, Campaign="Autumn sale 12021900000001")])
        made.table(self.ads / "results.csv", made.RESULTS, made.days(1))
        self.run_import()
        row = self.rows(self.built())[0]
        self.assertEqual((row["campaign_id"], row["adset_id"]), ("autumn-sale", "west"))

    def test_no_more_than_500_versions(self):
        with patch.object(ad_store, "LIMIT", 2):
            made.write(self.ads, [made.ad(n) for n in (1, 2, 3)])
            with self.assertRaisesRegex(ValueError, "up to 2 ad versions"):
                self.plan()


class EditedAds(Case):
    def edit(self, **changes):
        made.write(self.ads, [made.ad(1, **changes)], pictures=False)

    def first(self):
        made.write(self.ads, [made.ad(1)], made.days(1, 10))
        self.run_import("2026-10-11")
        (self.ads / "results.csv").unlink()

    def test_new_words_make_a_second_version_and_keep_the_first(self):
        self.first()
        self.edit(Headline="New words", **{"Version start date": "2026-10-05"})
        planned = self.run_import("2026-10-20")
        self.assertEqual(planned.edited, ["ad-001"])
        one, two = self.ad()["versions"]
        self.assertEqual(
            (one["headline"], two["headline"]), ("Headline 1", "New words")
        )
        # The day of the change belongs to neither.
        self.assertEqual((one["days"], two["days"]), (4, 5))
        self.assertEqual(self.ad()["results"]["unassigned"], 1)
        units = self.built().batch["units"]
        self.assertEqual([u["revision_id"] for u in units], ["ad-001", "ad-001-v2"])
        self.assertEqual([u["status"] for u in units], ["archived", "active"])

    def test_without_a_date_only_the_days_between_the_two_imports_are_unclear(self):
        self.first()
        made.table(self.ads / "results.csv", made.RESULTS, made.days(1, 20))
        self.edit(Headline="New words")
        self.run_import("2026-10-20")
        made.table(self.ads / "results.csv", made.RESULTS, made.days(1, 30))
        self.run_import("2026-10-31")
        one, two = self.ad()["versions"]
        # Seen as version 1 on the 11th and as version 2 on the 20th.
        self.assertEqual((one["days"], two["days"]), (10, 10))
        self.assertEqual(self.ad()["results"]["unassigned"], 10)
        self.assertIn("Version start date", [gap[0] for gap in two["gaps"]])
        self.assertTrue(two["ready"])

    def test_the_same_picture_saved_again_is_not_an_edit(self):
        made.write(self.ads, [made.ad(1, Files="ad-1.jpg")])
        made.picture(self.ads / "media/ad-1.jpg", 1, quality=95)
        self.run_import()
        made.picture(self.ads / "media/ad-1.jpg", 1, quality=80)
        self.run_import()
        self.assertEqual(len(self.ad()["versions"]), 1)

    def test_a_small_change_in_the_picture_is_an_edit(self):
        made.write(self.ads, [made.ad(1, Files="ad-1.jpg")])
        made.picture(self.ads / "media/ad-1.jpg", 1, quality=95)
        self.run_import()
        made.picture(self.ads / "media/ad-1.jpg", 1, quality=95, mark=(200, 30, 30))
        self.run_import()
        self.assertEqual(len(self.ad()["versions"]), 2)

    def test_both_versions_can_be_in_one_file(self):
        rows = [
            made.ad(1),
            made.ad(1, Headline="Later", **{"Version start date": "2026-10-04"}),
        ]
        made.write(self.ads, rows, made.days(1), pictures=False)
        made.picture(self.ads / "media/ad-1.png", 1)
        for _ in range(2):
            self.run_import()
            versions = self.ad()["versions"]
            self.assertEqual([v["days"] for v in versions], [3, 3])

    def test_a_corrected_typo_is_not_an_edit_even_when_the_old_file_is_read_again(self):
        self.first()
        head = ["Ad", "Version", "Headline"]
        made.table(self.ads / "to-fix.csv", head, [["ad-001", 1, "Corrected"]])
        self.run_import()
        self.assertEqual([v["headline"] for v in self.ad()["versions"]], ["Corrected"])
        (self.ads / "to-fix.csv").unlink()
        self.run_import()
        self.assertEqual([v["headline"] for v in self.ad()["versions"]], ["Corrected"])

    def test_the_fix_sheet_fills_only_the_missing_cards(self):
        made.write(self.ads, [made.ad(1, Files="a.png|b.png|c.png")])
        (self.ads / "media/b.png").unlink()
        self.run_import()
        made.picture(self.ads / "media/found.png", 7)
        head = ["Ad", "Version", "Files"]
        made.table(self.ads / "to-fix.csv", head, [["ad-001", 1, "found.png"]])
        self.run_import()
        self.assertTrue(self.ad()["ready"])
        self.assertEqual(len(self.built().batch["units"][0]["parts"]), 3)


class Results(Case):
    def spend(self):
        return self.ad()["results"]["spend"]

    def test_newer_results_replace_older_ones_for_the_same_day(self):
        made.write(self.ads, [made.ad(1)], made.days(1, 3, spend="10"))
        self.run_import("2026-10-05")
        made.table(self.ads / "results.csv", made.RESULTS, made.days(1, 2, spend="11"))
        self.run_import("2026-10-06")
        self.assertEqual(self.spend(), "32")
        # An older file can't undo that.
        made.table(self.ads / "results.csv", made.RESULTS, made.days(1, 3, spend="1"))
        self.run_import("2026-10-07", read_on="2026-10-04")
        self.assertEqual(self.spend(), "32")

    def test_recent_days_can_still_change(self):
        made.write(self.ads, [made.ad(1)], made.days(1, 7))
        self.run_import("2026-10-31")
        self.assertEqual(self.ad()["results"]["changing"], 4)

    def test_results_from_the_future_are_refused(self):
        made.write(self.ads, [made.ad(1)], made.days(1, 7))
        with self.assertRaisesRegex(ValueError, "after the day they were read"):
            self.plan("2026-10-03")

    def test_an_empty_cell_holds_back_its_ad_until_someone_confirms_the_zero(self):
        rows = made.days(1, 3) + made.days(2, 3)
        rows[1][-1] = ""
        made.write(self.ads, [made.ad(1), made.ad(2)], rows)
        self.run_import()
        self.assertEqual(self.ad()["results"]["empty"], ["2026-10-02"])
        self.assertNotIn("ad-001", self.built().delivery)
        self.assertIn("ad-002", self.built().delivery)
        self.run_import(zeros=True)
        self.assertEqual(self.ad()["results"]["empty"], [])
        self.assertIn("ad-001", self.built().delivery)
        # The next export has the same gap. The answer stays.
        self.run_import("2026-12-02")
        self.assertEqual(self.ad()["results"]["empty"], [])

    def test_only_clicks_can_be_confirmed_as_zero(self):
        rows = made.days(1, 2)
        rows[0][2] = ""
        made.write(self.ads, [made.ad(1)], rows)
        self.run_import(zeros=True)
        self.assertEqual(self.ad()["results"]["empty"], ["2026-10-01"])

    def test_two_currencies_are_never_added_up(self):
        made.write(self.ads, [made.ad(1)], made.days(1))
        self.run_import()
        head = [h.replace("USD", "EUR") for h in made.RESULTS]
        made.table(self.ads / "results.csv", head, made.days(1))
        with self.assertRaisesRegex(ValueError, "USD"):
            self.plan()

    def test_it_asks_for_a_currency_it_cannot_see(self):
        head = [h.replace(" (USD)", "") for h in made.RESULTS]
        made.write(self.ads, [made.ad(1)])
        made.table(self.ads / "results.csv", head, made.days(1))
        with self.assertRaisesRegex(ValueError, "--currency"):
            self.plan()
        self.run_import(currency="CAD")
        self.assertIn(",CAD,", self.built().delivery)


class StopAndContinue(Case):
    def everything(self, store):
        files = [store.root / "ids.json", store.root / "settings.json"]
        files += sorted((store.root / "records").iterdir())
        media = sorted(p.name for p in (store.root / "media").iterdir())
        return [p.read_text(encoding="utf8") for p in files], media

    def test_a_stopped_import_continues_to_the_same_result(self):
        ads = [made.ad(n) for n in range(1, 6)]
        results = [row for n in range(1, 6) for row in made.days(n)]
        made.write(self.ads, ads, results)
        whole = Store(self.home / "whole")
        whole.root.parent.mkdir()
        full = plan(whole, read_folder(self.ads), self.brand, today=TODAY)
        whole.commit(full)

        real = ad_store.write_current
        with patch.object(
            ad_store, "write_current", lambda p, t: self._stop(p, t, real)
        ):
            self.saved = 0
            with self.assertRaises(OSError):
                self.store.commit(self.plan())
        self.assertEqual(len(list((self.store.root / "records").iterdir())), 2)
        again = self.plan()
        # The code a person already checked still fits.
        self.assertEqual(again.code, full.code)
        self.store.commit(again)
        self.assertEqual(self.everything(self.store), self.everything(whole))

    def _stop(self, path, text, real):
        if path.parent.name == "records":
            if self.saved == 2:
                raise OSError("stopped")
            self.saved += 1
        return real(path, text)

    def test_running_it_twice_changes_nothing(self):
        made.write(self.ads, [made.ad(1), made.ad(2)], made.days(1))
        self.run_import()
        before = self.everything(self.store)
        planned = self.run_import()
        self.assertEqual(self.everything(self.store), before)
        self.assertEqual((planned.new, planned.edited), ([], []))

    def test_a_picture_that_changes_during_the_import_is_not_saved(self):
        made.write(self.ads, [made.ad(1)])
        planned = self.plan()
        made.picture(self.ads / "media/ad-1.png", 5)
        with self.assertRaisesRegex(ValueError, "changed while"):
            self.store.commit(planned)
        self.assertFalse(list((self.store.root / "records").glob("*")))

    def test_a_different_folder_has_a_different_code(self):
        made.write(self.ads, [made.ad(1)])
        first = self.plan().code
        made.write(self.ads, [made.ad(1, Headline="Other")])
        self.assertNotEqual(self.plan().code, first)

    def test_a_large_account_is_quick_enough(self):
        ads = [made.ad(n, Files="same.png") for n in range(1, 301)]
        made.write(self.ads, ads, [r for n in range(1, 301) for r in made.days(n, 28)])
        self.run_import()
        result = self.built()
        self.assertEqual(len(result.batch["units"]), 300)
