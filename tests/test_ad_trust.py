"""Cases where a number could end up beside the wrong ad, or an answer could get lost."""

import csv

from PIL import ImageDraw, ImageFont

import ads_folder as made
from page_numbers import data_of
from src.creative_signal.ads_data import OPEN
from src.creative_signal.contracts import read
from test_many_ads import Command as Base


class Trust(Base):
    def write(self, ads, results=None, **options):
        return made.write(self.ads, ads, results, **options)

    def on(self, day, *options, save=True):
        """Run the import as if today is `day`."""
        from unittest.mock import patch

        with patch("src.creative_signal.ad_import._today", return_value=day):
            return (
                self.confirm(*options)
                if save
                else self.run_kit("add-ads", self.ads, *options)
            )

    def record(self, n=1):
        return read(self.workspace / f"ads/records/ad-{n:03d}.json")

    def owned(self, n=1):
        """How many days each headline got, by the page's own count."""
        from src.creative_signal.ad_store import owner

        record, found = self.record(n), {}
        for day in record["days"]:
            who = owner(record["versions"], day)
            found.setdefault(who and who["headline"], []).append(day[-2:])
        return found

    def test_an_old_file_does_not_prove_what_ran_today(self):
        self.write([made.ad(1)], made.days(1, 4))
        self.on("2026-10-04")
        made.table(self.ads / "results.csv", made.RESULTS, made.days(1, 19))
        self.on("2026-10-20")  # The same ads.csv as on 4 October.
        self.write([made.ad(1, Headline="Newer")], pictures=False)
        made.table(self.ads / "results.csv", made.RESULTS, made.days(1, 24))
        self.on("2026-10-25")
        self.assertEqual(self.owned()["Headline 1"], ["01", "02", "03"])
        self.assertEqual(self.owned().get("Newer"), None)

    def test_the_day_of_the_export_counts_for_the_words_too(self):
        self.write([made.ad(1)], made.days(1, 4))
        self.on("2026-10-20", "--read-on", "2026-10-04")
        self.write([made.ad(1, Headline="Newer")], made.days(1, 24), pictures=False)
        self.on("2026-10-25")
        self.assertEqual(self.owned()["Headline 1"], ["01", "02", "03"])

    def test_history_can_be_added_after_the_first_import(self):
        self.write([made.ad(1, Headline="Now")], made.days(1, 10))
        self.confirm()
        start = {"Version start date": "2026-10-06"}
        self.write(
            [made.ad(1, Headline="Before"), made.ad(1, Headline="Now", **start)],
            pictures=False,
        )
        self.confirm()
        self.assertEqual(
            self.owned(),
            {
                "Before": ["01", "02", "03", "04", "05"],
                None: ["06"],
                "Now": ["07", "08", "09", "10"],
            },
        )
        self.confirm()
        self.assertEqual(len(self.record()["versions"]), 2)

    def test_words_that_come_back_are_a_third_version(self):
        rows = [
            made.ad(1),
            made.ad(1, Headline="B", **{"Version start date": "2026-10-04"}),
            made.ad(1, **{"Version start date": "2026-10-08"}),
        ]
        self.write(rows, made.days(1, 10))
        self.confirm()
        self.confirm()
        self.assertEqual(len(self.record()["versions"]), 3)

    def test_a_start_date_on_the_first_version_counts(self):
        start = {"Version start date": "2026-10-06"}
        self.write([made.ad(1, **start)], made.days(1, 10))
        self.confirm()
        self.assertEqual(self.owned()["Headline 1"], ["07", "08", "09", "10"])

    def test_newest_first_stops(self):
        start = {"Version start date": "2026-10-06"}
        self.write([made.ad(1, Headline="New", **start), made.ad(1)], made.days(1))
        with self.assertRaisesRegex(ValueError, "oldest first"):
            self.confirm()

    def test_the_same_row_twice_is_one_version(self):
        self.write([made.ad(1), made.ad(1)], made.days(1))
        self.confirm()
        self.assertEqual(len(self.record()["versions"]), 1)

    def test_a_card_in_both_places_keeps_the_other_cards(self):
        cards = made.ad(1, Files="a.png|b.png|c.png")
        self.write([cards], made.days(1))
        (self.ads / "media/c.png").unlink()
        self.confirm()
        made.picture(self.ads / "media/c.png", 90)
        rows = self.sheet()
        rows[0]["Files"] = "c.png"
        self.fill(rows)
        self.confirm()
        self.assertEqual(len(self.record()["versions"][0]["parts"]), 3)
        self.fill(rows)  # As if the first run stopped before it cleaned up.
        self.confirm()
        self.assertEqual(len(self.record()["versions"][0]["parts"]), 3)
        rows[0]["Files"] = "a.png"
        made.picture(self.ads / "media/other.png", 77)
        rows[0]["Files"] = "other.png"
        self.fill(rows)
        with self.assertRaisesRegex(ValueError, "all 3 files"):
            self.confirm()

    def test_cells_nobody_touched_in_the_sheet_change_nothing(self):
        self.write([made.ad(1, Button="")])
        self.confirm()
        self.write([made.ad(1, Button="", Permission="no", Goal="sales")])
        self.confirm()
        version = self.record()["versions"][0]
        self.assertEqual(version["permission"], "restricted")
        self.assertEqual(version["goal"], "conversion")
        self.assertNotIn("data:image", self.page())

    def test_answers_for_a_folder_stay_with_that_folder(self):
        rows = made.days(1)
        rows[0][-1] = ""
        self.write([made.ad(1, Permission="")], rows)
        self.confirm()
        self.ads = self.home / "second"
        rows = made.days(2)
        rows[0][-1] = ""
        self.write([made.ad(2, Permission="")], rows)
        self.confirm("--permission", "yes", "--zeros-checked")
        self.assertEqual(self.record(1)["versions"][0]["permission"], "")
        self.assertIsNone(self.record(1)["days"]["2026-10-01"]["clicks"])
        self.assertEqual(self.record(2)["versions"][0]["permission"], "documented")
        self.assertEqual(self.record(2)["days"]["2026-10-01"]["clicks"], 0)

    def test_a_start_date_corrected_in_the_sheet_stays(self):
        start = {"Version start date": "2026-10-06", "Button": ""}
        rows = [made.ad(1), made.ad(1, Headline="New", **start)]
        self.write(rows, made.days(1, 10))
        self.confirm()
        sheet = self.sheet()
        sheet[0].update({"Version start date": "2026-10-03", "Button": "none"})
        self.fill(sheet)
        self.confirm()
        self.confirm()
        self.assertEqual(self.record()["versions"][1]["changed"], "2026-10-03")

    def test_an_older_file_does_not_replace_newer_results(self):
        self.write([made.ad(1)], made.days(1, spend="10.50"))
        self.on("2026-10-08")
        made.table(self.ads / "results.csv", made.RESULTS, made.days(1, spend="12.00"))
        look = self.on("2026-10-20", save=False)
        self.assertIn("7 saved days change", " ".join(look["check"]))
        self.on("2026-10-20")
        made.table(self.ads / "results.csv", made.RESULTS, made.days(1, spend="10.50"))
        look = self.on("2026-10-25", save=False)
        self.assertIn("older than what is saved", " ".join(look["check"]))
        self.on("2026-10-25")
        self.assertEqual(self.record()["days"]["2026-10-01"]["spend"], "12.00")

    def test_the_same_file_later_is_not_newer(self):
        self.write([made.ad(1)], made.days(1))
        self.on("2026-10-08")
        self.on("2026-12-20")
        (ad,) = data_of(self.page())["ads"]
        self.assertEqual([bool(day[5] & OPEN) for day in ad["days"]], [True] * 7)

    def test_nobody_read_a_file_tomorrow(self):
        self.write([made.ad(1)], made.days(1))
        with self.assertRaisesRegex(ValueError, "later than today"):
            self.confirm("--read-on", "2099-01-01")

    def test_an_export_without_leads_keeps_the_saved_leads(self):
        rows = [[*row, 4] for row in made.days(1)]
        self.write([made.ad(1)], rows)
        made.table(self.ads / "results.csv", (*made.RESULTS, "Leads"), rows)
        self.confirm()
        made.table(self.ads / "results.csv", made.RESULTS, made.days(1, spend="11.00"))
        self.confirm()
        day = self.record()["days"]["2026-10-01"]
        self.assertEqual((day["spend"], day["leads"]), ("11.00", 4))

    def test_a_gap_in_numbered_cards_is_a_missing_card(self):
        name = made.ad_id(1)
        self.write([made.ad(1, Files="", Format="carousel")])
        for n in (1, 3):
            made.picture(self.ads / f"media/{name}-{n}.png", n * 9)
        self.confirm()
        self.assertIn("Add the picture for card 2.", self.page())
        made.picture(self.ads / f"media/{name}-2.png", 50)
        self.confirm()
        self.assertEqual(len(self.record()["versions"]), 1)

    def test_rounded_ids_in_one_file_are_seen(self):
        ids = ["120210000000000000", "120220000000000000"]
        self.write([made.ad(n, **{"Ad ID": i}) for n, i in enumerate(ids, 1)])
        rows = [["120210000000000417", *made.days(1)[0][1:]]]
        made.table(self.ads / "results.csv", made.RESULTS, rows)
        with self.assertRaisesRegex(ValueError, "rounded"):
            self.confirm()

    def test_the_advice_for_a_typing_mistake_works(self):
        self.write([made.ad(1, Headline="Tpyo")])
        self.confirm()
        self.write([made.ad(1, Headline="Typo")], pictures=False)
        made.table(
            self.ads / "to-fix.csv",
            ["Ad", "Version", "Headline"],
            [["ad-001", 1, "Typo"]],
        )
        self.confirm()
        self.confirm()
        self.assertEqual([v["headline"] for v in self.record()["versions"]], ["Typo"])

    def test_the_page_says_which_spend_is_not_on_the_board(self):
        self.write([made.ad(1), made.ad(2, Format="mixed", Goal="", Campaign="Alone")])
        made.table(self.ads / "results.csv", made.RESULTS, made.days(1) + made.days(2))
        self.confirm()
        page = self.page()
        self.assertIn("USD 73.50 isn’t compared yet", page)
        self.assertNotIn("Its spend still counts", page)
        self.assertEqual([row["Ad"] for row in self.sheet()], ["ad-002"])

    def test_new_card_headlines_are_a_new_version(self):
        ad = made.ad(1, Files="a.png|b.png", **{"Card headlines": "One | Two"})
        self.write([ad])
        self.confirm()
        self.write([{**ad, "Card headlines": "Free | Now half price"}])
        self.assertEqual(self.confirm()["edited"], ["ad-001"])
        self.confirm()
        self.assertEqual(len(self.record()["versions"]), 2)

    def test_a_small_price_change_in_a_picture_is_seen(self):
        for size in (16, 24, 40):
            for ink in ("black", (150, 150, 150)):
                with self.subTest(size=size, ink=ink):
                    self.setUp()
                    self.write([made.ad(1)])
                    path = self.ads / "media/ad-1.png"
                    for price in ("$49", "$89"):
                        from PIL import Image

                        image = Image.new("RGB", (1080, 1080), "white")
                        font = ImageFont.load_default(size)
                        ImageDraw.Draw(image).text((500, 500), price, ink, font)
                        image.save(path)
                        found = self.confirm()["edited"]
                    self.assertEqual(found, ["ad-001"])

    def test_a_picture_saved_again_is_said_to_look_the_same(self):
        self.write([made.ad(1, Files="ad-1.jpg")])
        self.confirm()
        made.picture(self.ads / "media/ad-1.jpg", 1, quality=70)
        look = self.run_kit("add-ads", self.ads)
        self.assertEqual(look["edited"], [])
        self.assertIn("looks the same", " ".join(look["check"]))

    def test_a_sheet_from_another_workspace_stops(self):
        self.write([made.ad(1, Button=""), made.ad(2, Button="")])
        self.confirm()
        self.workspace = self.home / "other"
        from src.creative_signal.contracts import ROOT
        from src.creative_signal.onboard import onboard

        onboard(self.workspace, read(ROOT / "examples/onboarding.json"))
        self.write([made.ad(2, Button=""), made.ad(1, Button="")])
        with self.assertRaisesRegex(ValueError, "another workspace"):
            self.confirm()

    def test_labels_for_earlier_words_are_refused(self):
        self.write([made.ad(1)])
        self.confirm()
        job = self.run_kit("save-labels", "--with", "assistant")
        made.table(
            self.ads / "to-fix.csv",
            ["Ad", "Version", "Headline"],
            [["ad-001", 1, "New"]],
        )
        self.confirm()
        with self.assertRaisesRegex(ValueError, "changed after"):
            self.label(job)
        self.assertIsNone(self.record()["versions"][0]["vision"])

    def test_a_corrected_answer_reaches_the_rest_of_the_campaign(self):
        ads = [made.ad(1), made.ad(3, Goal="", Question="")]
        self.write(ads)
        self.confirm()
        self.write([made.ad(1, Goal="sales"), ads[1]])
        self.confirm()
        units = read(self.workspace / "ads/batch.json")["units"]
        self.assertEqual({u["intent"]["objective"] for u in units}, {"conversion"})

    def test_an_id_in_a_name_stays_off_the_page(self):
        name = f"Copy of {made.ad_id(1)}"
        self.write([made.ad(1, Headline="", Campaign=name, **{"Ad name": name})])
        self.confirm()
        self.assertNotIn(made.ad_id(1), self.page())

    def test_meta_image_column_counts_beside_an_empty_video_column(self):
        self.write([made.ad(1)])
        with (self.ads / "ads.csv").open(encoding="utf8", newline="") as file:
            head, row = list(csv.reader(file))
        head = [h.replace("Files", "Image") for h in head] + ["Video file name"]
        made.table(self.ads / "ads.csv", head, [[*row, ""]])
        self.assertEqual(self.confirm()["ready"], 1)

    def test_a_mixed_ad_stays_mixed_after_an_edit(self):
        self.write([made.ad(1, Button="")])
        self.confirm()
        rows = self.sheet()
        rows[0]["Format"] = "mixed"
        self.fill(rows)
        self.confirm()
        self.write([made.ad(1, Headline="Other")], pictures=False)
        self.assertEqual(self.confirm()["ready"], 0)

    def test_the_board_does_not_start_a_test_history(self):
        self.write([made.ad(1)], made.days(1))
        self.confirm()
        self.assertFalse((self.workspace / "learning/history.sqlite").exists())


# Only the cases above. The journeys of the base class run in their own file.
for name in dir(Base):
    if name.startswith("test_"):
        setattr(Trust, name, None)
del Base
