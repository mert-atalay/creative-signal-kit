"""The right file for an ad, a link that stays corrected, and cells a sheet can't run."""

import hashlib
import json
import shutil

import ads_folder as made
import fake_meta as fake
import test_load_ads as loaded
from pottery import MUG, SHELF, Studio, of
from src.creative_signal.sheet_cells import mark, unmark

ODD = ("=1+1", "+2+2", "@Clay", "-20% on clay", "'=1+1", "''Clay", "'Clay'", "’80s")
CLASSES = "harbour.kilnleaf.example/classes"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class RightFile(Studio):
    def of_mug(self, name):
        def change(rows):
            for row in rows:
                if of(row, MUG):
                    row["Files"] = name

        self.edit("ads.csv", change)
        self.load()
        return self.record(MUG)["versions"][0]["parts"]

    def copy(self, source, name):
        shutil.copy(self.ads / "media" / source, self.ads / "media" / name)

    def test_the_exact_name_wins(self):
        self.copy("mug.png", "Pottery  ad.png")
        self.copy("apron.png", "Pottery ad.png")
        (part,) = self.of_mug("Pottery  ad.png")
        self.assertEqual(part["sha256"], digest(self.ads / "media/mug.png"))

    def test_the_order_of_the_files_does_not_matter(self):
        self.copy("apron.png", "Pottery  ad.png")
        self.copy("mug.png", "Pottery ad.png")
        (part,) = self.of_mug("Pottery ad.png")
        self.assertEqual(part["sha256"], digest(self.ads / "media/mug.png"))

    def test_two_similar_names_mean_the_picture_is_missing(self):
        self.copy("mug.png", "Pottery  ad.png")
        self.copy("apron.png", "Pottery   ad.png")
        self.assertEqual(self.of_mug("Pottery ad.png"), [None])

    def test_one_similar_name_is_still_found(self):
        self.copy("mug.png", "Pottery  ad.png")
        (part,) = self.of_mug("pottery ad.PNG")
        self.assertEqual(part["sha256"], digest(self.ads / "media/mug.png"))


class CorrectedLink(Studio):
    def setUp(self):
        super().setUp()
        self.load()
        self.first = next(r["Link"] for r in self.rows("ads.csv") if of(r, SHELF))

    def correct(self, link):
        def change(rows):
            for row in rows:
                if row["Ad"] == f"ad-{SHELF:03d}":
                    row["Link"] = link

        self.edit("to-fix.csv", change)
        self.load()

    def link(self, link, on="2026-11-02"):
        def change(rows):
            for row in rows:
                if of(row, SHELF):
                    row["Link"] = link

        self.edit("ads.csv", change)
        self.load(on)

    def leads_to(self):
        return self.record(SHELF)["versions"][-1]["page"]

    def test_it_stays_at_the_next_load(self):
        self.correct("https://" + CLASSES)
        self.assertEqual(self.leads_to(), CLASSES)
        self.load()
        self.assertEqual(self.leads_to(), CLASSES)

    def test_the_tracking_part_is_no_other_page(self):
        self.correct("https://" + CLASSES)
        self.link(self.first + "?utm_source=meta")
        self.assertEqual(self.leads_to(), CLASSES)

    def test_a_new_page_in_the_ads_file_counts(self):
        """From the day after. A file of the same day may be from before the correction."""
        self.correct("https://" + CLASSES)
        self.link("https://harbour.kilnleaf.example/spring")
        self.assertEqual(self.leads_to(), CLASSES)
        self.link("https://harbour.kilnleaf.example/summer", "2026-11-03")
        self.assertEqual(self.leads_to(), "harbour.kilnleaf.example/summer")

    def test_an_old_file_does_not_undo_it(self):
        self.link("https://harbour.kilnleaf.example/spring")
        self.correct("https://" + CLASSES)
        self.link(self.first)
        self.assertEqual(self.leads_to(), CLASSES)

    def test_a_workspace_from_before_keeps_a_new_correction(self):
        path = self.workspace / f"ads/records/ad-{SHELF:03d}.json"
        record = json.loads(path.read_text("utf8"))
        record["versions"][0]["source"].pop("pages")
        path.write_text(json.dumps(record), encoding="utf8")
        self.correct("https://" + CLASSES)
        self.load()
        self.assertEqual(self.leads_to(), CLASSES)


class Cells(Studio):
    def test_every_text_comes_back(self):
        for text in (*ODD, " =1", "' =1", "'", "", "Clay", "＝1+1", "-5", "''''-"):
            with self.subTest(text):
                self.assertEqual(unmark(mark(text)), text)
                self.assertEqual(unmark(unmark(mark(mark(text)))), text)
                self.assertNotIn(mark(text).strip()[:1], tuple("=+-@＝"))

    def sheet(self):
        return next(r for r in self.rows("to-fix.csv") if r["Ad"] == f"ad-{SHELF:03d}")

    def odd(self, headline):
        def change(rows):
            for row in rows:
                if of(row, SHELF):
                    row.update({"Ad name": "=1+1", "Headline": headline})
                    row["Post text"] = "@Clay"

        self.edit("ads.csv", change)

    def test_two_rounds_through_the_sheet_change_nothing(self):
        for headline in ODD:
            with self.subTest(headline):
                self.setUp()
                self.odd(headline)
                self.load()
                before = self.record(SHELF)
                for _ in range(2):
                    row = self.sheet()
                    for name in ("Ad name", "Headline", "Post text"):
                        self.assertNotIn(row[name][:1], tuple("=+-@"))
                    self.edit("to-fix.csv", lambda rows: rows)  # Opened and saved.
                    self.load()
                self.assertEqual(self.record(SHELF), before)
                self.assertEqual(before["versions"][0]["headline"], headline)
                self.assertEqual(before["name"], "=1+1")

    def test_a_correction_of_such_a_text_counts(self):
        self.odd("+2+2")
        self.load()
        self.edit(
            "to-fix.csv",
            lambda rows: [
                {**r, "Headline": "'+3+3"} if r["Ad"] == f"ad-{SHELF:03d}" else r
                for r in rows
            ],
        )
        self.load()
        self.assertEqual(self.record(SHELF)["versions"][0]["headline"], "+3+3")

    def test_a_file_from_somewhere_else_is_read_as_it_is(self):
        self.odd("'=1+1")
        self.load()
        self.assertEqual(self.record(SHELF)["versions"][0]["headline"], "'=1+1")

    def test_a_sheet_from_before_is_read_as_it_is(self):
        """An older kit wrote no marks, so there are none to take off."""
        self.odd("'=1+1")
        self.load()
        row = self.sheet()
        old = {**row, "Headline": "'=1+1", "Key": row["Key"].replace("m-", "k-")}
        made.table(self.ads / "to-fix.csv", list(old), [list(old.values())])
        self.load()
        self.assertEqual(self.record(SHELF)["versions"][0]["headline"], "'=1+1")


class LoadedCells(loaded.Case):
    def test_the_files_of_load_ads_have_the_marks_too(self):
        self.signed_in()
        odd = fake.ad(1, fake.creative(1, name="=1+1", message="'@Clay"))
        self.meta.ads = {fake.ad_id(1): odd}
        look = self.load("--route", "api")
        row = self.rows("ads.csv")[0]
        self.assertEqual((row["Headline"], row["Post text"]), ("'=1+1", "''@Clay"))
        self.load("--confirm", look["confirmation"], "--permission", "yes")
        for _ in range(2):
            self.load()
        path = self.work / "ads/records/ad-001.json"
        versions = json.loads(path.read_text("utf8"))["versions"]
        self.assertEqual(
            [(v["headline"], v["text"]) for v in versions], [("=1+1", "'@Clay")]
        )

    def test_an_own_file_put_in_its_place_is_read_as_it_is(self):
        self.signed_in()
        look = self.load("--route", "api")
        self.load("--confirm", look["confirmation"], "--permission", "yes")
        head = ["Ad ID", "Headline"]
        made.table(self.ads / "ads.csv", head, [[fake.ad_id(1), "'=1+1"]])
        look = self.load("--route", "files")
        self.load("--confirm", look["confirmation"])
        path = self.work / "ads/records/ad-001.json"
        versions = json.loads(path.read_text("utf8"))["versions"]
        self.assertIn("'=1+1", [v["headline"] for v in versions])
