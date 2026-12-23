"""Read a folder of many ads. Every ad here is fictional."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import ads_folder as made
from src.creative_signal.ad_folder import read_folder

SECRET = "sensitive"


class ReadFolder(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name) / "my-ads"

    def problems(self):
        with self.assertRaises(ValueError) as caught:
            read_folder(self.home)
        self.assertNotIn(SECRET, str(caught.exception))
        return str(caught.exception)

    def test_it_reads_words_pictures_and_results(self):
        made.write(self.home, [made.ad(1), made.ad(2)], made.days(1, 2))
        found = read_folder(self.home)
        first = found.ads[0]
        self.assertEqual(first["id"], made.ad_id(1))
        self.assertEqual(
            (first["headline"], first["text"], first["button"]),
            ("Headline 1", "Words above ad 1.", "Learn more"),
        )
        # Only the website is kept. The rest of a link can hold tracking codes.
        self.assertEqual(first["host"], "harbour.kilnleaf.example")
        self.assertNotIn("source=made-up", repr(found.ads))
        self.assertEqual([p.name for p in first["files"]], ["ad-1.png"])
        self.assertEqual(first["permission"], "documented")
        self.assertEqual(found.currency, "USD")
        self.assertEqual(
            found.results[0],
            dict(
                id=made.ad_id(1),
                day="2026-10-01",
                spend="10.50",
                impressions=1000,
                clicks=21,
            ),
        )

    def test_it_reads_the_columns_and_the_file_type_of_an_ads_manager_export(self):
        made.picture(self.home / "media/bag.png", 1)
        made.table(
            self.home / "ads.csv",
            ["Ad ID", "Ad Name", "Campaign Name", "Campaign Objective", "Ad Status"]
            + ["Title", "Body", "Image", "Link", "Age Min", "Custom Audiences"],
            [
                ["a:" + made.ad_id(1), "One", "Autumn", "OUTCOME_LEADS", "PAUSED"]
                + ["A title", "A body", "bag.png", "shop.example", "25", SECRET]
            ],
            encoding="utf-16",
            delimiter="\t",
        )
        found = read_folder(self.home)
        ad = found.ads[0]
        self.assertEqual(ad["id"], made.ad_id(1))
        self.assertEqual((ad["headline"], ad["text"]), ("A title", "A body"))
        self.assertEqual((ad["campaign"], ad["goal"]), ("Autumn", "conversion"))
        self.assertEqual((ad["running"], ad["host"]), (False, "shop.example"))
        self.assertEqual(ad["files"][0].name, "bag.png")
        self.assertEqual(ad["button"], "")
        self.assertNotIn(SECRET, repr(found))

    def test_cards_keep_their_order_and_a_missing_one_keeps_its_place(self):
        row = made.ad(1, Files="b.png | a.png | c.png", **{"Card headlines": "B|A|C"})
        made.write(self.home, [row])
        (self.home / "media/a.png").unlink()
        ad = read_folder(self.home).ads[0]
        self.assertEqual([p and p.name for p in ad["files"]], ["b.png", None, "c.png"])
        self.assertEqual(ad["cards"], ["B", "A", "C"])

    def test_pictures_named_after_the_ad_need_no_file_names(self):
        made.write(self.home, [made.ad(1, Files=""), made.ad(2, Files="")])
        made.picture(self.home / f"media/{made.ad_id(1)}.png", 1)
        for k in range(10, 0, -1):
            made.picture(self.home / f"media/{made.ad_id(2)}-{k}.png", k)
        one, two = read_folder(self.home).ads
        self.assertEqual([p.stem for p in one["files"]], [made.ad_id(1)])
        self.assertEqual(
            [p.stem[-2:] for p in two["files"]],
            [f"-{k}" for k in range(1, 10)] + ["10"],
        )

    def test_a_file_name_cannot_leave_the_media_folder(self):
        made.picture(self.home / "outside.png", 1)
        made.write(self.home, [made.ad(1, Files="../outside.png")], pictures=False)
        self.assertEqual(read_folder(self.home).ads[0]["files"], [None])

    def test_none_means_the_ad_has_no_button_link_or_headline(self):
        row = made.ad(1, Button="none", Link="None", Headline="none")
        made.write(self.home, [row])
        ad = read_folder(self.home).ads[0]
        self.assertEqual(
            (ad["button"], ad["headline"]), ("(no button)", "(no headline)")
        )
        self.assertEqual(ad["host"], "none")

    def test_an_empty_result_stays_empty(self):
        rows = [[made.ad_id(1), "2026-10-01", "5", "100", ""]]
        made.write(self.home, [made.ad(1)], rows)
        self.assertIsNone(read_folder(self.home).results[0]["clicks"])

    def test_a_total_row_is_left_out(self):
        rows = [*made.days(1, 2), ["", "", "21.00", "2000", "42"]]
        made.write(self.home, [made.ad(1)], rows)
        found = read_folder(self.home)
        self.assertEqual((len(found.results), found.totals), (2, 1))

    def test_every_wrong_row_is_named_at_once(self):
        rows = [
            [made.ad_id(1), "01/10/2026", "5", "100", "1"],
            [made.ad_id(1), "2026-10-02", SECRET, "100", "1"],
            [made.ad_id(1), "2026-10-03", "5", "100", "101.5"],
            [made.ad_id(1), "2026-10-04", "5", "0", "3"],
        ]
        made.write(self.home, [made.ad(1, Permission=SECRET)], rows)
        text = self.problems()
        self.assertIn("ads.csv, row 2: Permission should be yes, no or empty.", text)
        self.assertIn("results.csv, row 2: Day should look like 2026-10-31.", text)
        self.assertIn("results.csv, row 3: Amount spent", text)
        self.assertIn("results.csv, row 4: Outbound clicks", text)
        self.assertIn("results.csv, row 5: It has clicks but no impressions.", text)

    def test_two_rows_for_one_ad_and_day_stop_the_import(self):
        rows = [*made.days(1, 1), *made.days(1, 1, spend="3")]
        made.write(self.home, [made.ad(1)], rows)
        self.assertIn(
            "results.csv, row 3: This ad already has a row for that day. Export"
            " without breakdowns such as age or placement.",
            self.problems(),
        )

    def test_a_spreadsheet_that_shortened_the_ids_is_found(self):
        made.write(self.home, [made.ad(1, **{"Ad ID": "9.9E+13"})])
        self.assertIn(
            "ads.csv, row 2: A spreadsheet shortened the ad ID.", self.problems()
        )
        rounded = [
            made.ad(n, **{"Ad ID": f"12021{n}000000000000"}) for n in range(1, 4)
        ]
        made.write(self.home, rounded)
        self.assertIn("A spreadsheet rounded the ad IDs.", self.problems())

    def test_other_click_columns_are_refused(self):
        made.write(self.home, [made.ad(1)])
        head = ["Ad ID", "Day", "Amount spent (USD)", "Impressions", "Link clicks"]
        made.table(self.home / "results.csv", head, made.days(1, 1))
        self.assertIn("results.csv has no column for Outbound clicks.", self.problems())

    def test_it_needs_a_folder_with_a_table(self):
        self.assertIn("Can't find that folder", self.problems())
        self.home.mkdir()
        self.assertIn("Put ads.csv or results.csv in the folder", self.problems())

    def test_the_fix_sheet_names_ads_the_kit_s_way(self):
        made.write(self.home, [made.ad(1)])
        made.table(
            self.home / "to-fix.csv",
            ["Ad", "Version", "What is missing", "Button"],
            [["ad-007", "2", "Button", "Book now"]],
        )
        fix = read_folder(self.home).fixes[0]
        self.assertEqual((fix["ad"], fix["version"]), ("ad-007", 2))
        self.assertEqual(fix["button"], "Book now")
