"""How far people watched: from a file, from the API, and never guessed. Fictional."""

from unittest import TestCase

import ads_folder as made
import fake_meta as fake
import test_load_ads as loading
import test_many_ads as many
from page_numbers import data_of
from src.creative_signal.contracts import read
from src.creative_signal.ad_folder import FILMS

HEAD = (*made.RESULTS, *FILMS)


class Files(TestCase):
    setUp = many.Command.setUp
    run_kit, confirm, data = (
        getattr(many.Command, name) for name in ("run_kit", "confirm", "data")
    )

    def write(self, *numbers, head=HEAD):
        """An ad with a video that Meta can show without its file being here."""
        ads = [made.ad(1, Files="film.mp4", Format="video"), made.ad(2)]
        made.write(self.ads, ads)
        rows = [[*row, *cells] for row, cells in zip(made.days(1), numbers)]
        rows += [[*row, *[""] * (len(head) - 5)] for row in made.days(2, 3)]
        made.table(self.ads / "results.csv", head, rows)

    def days(self, ad="ad-001"):
        record = read(self.workspace / f"ads/records/{ad}.json")
        return [day.get("video") for day in record["days"].values()]

    def test_the_columns_have_metas_names(self):
        self.write([300, 250, 100, 50, 20], [310, 260, "", 60, 30])
        self.confirm()
        found = [[300, 250, 100, 50, 20], [310, 260, None, 60, 30]]
        self.assertEqual(self.days(), found)
        self.assertEqual(self.days("ad-002"), [None] * 3)
        rows = {ad["ad"]: ad["days"] for ad in self.data()["ads"]}
        self.assertEqual([row[7] for row in rows["ad-001"]], found)
        self.assertEqual({len(row) for row in rows["ad-002"]}, {7})

    def test_a_later_file_without_them_takes_nothing_away(self):
        self.write([300, 250, 100, 50, 20])
        self.confirm()
        made.table(self.ads / "results.csv", made.RESULTS, made.days(1))
        self.confirm()
        self.assertEqual(self.days(), [[300, 250, 100, 50, 20], *[None] * 6])

    def test_one_column_is_enough(self):
        self.write([300], [310], head=HEAD[:6])
        self.confirm()
        self.assertEqual(self.days()[0], [300, None, None, None, None])

    def test_a_video_that_cannot_be_read_is_still_a_video(self):
        ads = [made.ad(1, Files="film.mp4"), made.ad(2)]
        made.write(self.ads, ads)
        (self.ads / "media/film.mp4").write_bytes(b"Not really a video")
        self.confirm()
        self.assertEqual([ad["kind"] for ad in self.data()["ads"]], ["Video", "Image"])

    def test_a_wrong_number_is_named(self):
        self.write([300, 250, 100, 50, "20%"])
        with self.assertRaisesRegex(
            ValueError, "row 2: Video plays at 100% should be a whole number"
        ):
            self.run_kit("add-ads", self.ads)


class Api(loading.Case):
    def setUp(self):
        super().setUp()
        self.signed_in()
        film = {"id": "1", "object_story_spec": {"video_data": {"video_id": "55"}}}
        film["object_story_spec"]["video_data"].update(title="Watch", message="A bowl.")
        self.meta.ads = {fake.ad_id(n): fake.ad(n) for n in (1, 2)}
        self.meta.ads[fake.ad_id(3)] = fake.ad(3, film)
        self.meta.films = {fake.ad_id(3): lambda day: [500, 400, 300, 200, 100]}

    def cells(self, n):
        rows = [r for r in self.rows("results.csv") if r["Ad ID"] == fake.ad_id(n)]
        return [[row[name] for name in FILMS] for row in rows]

    def load_ads(self):
        return self.load("--route", "api", "--result", "none", "--days", "7")

    def test_a_video_brings_how_far_people_watched(self):
        self.load_ads()
        full = ["500", "400", "300", "200", "100"]
        self.assertEqual(self.cells(3), [full] * 7)
        self.assertEqual(self.cells(1)[0], [""] * 5)
        asked = [
            target for _, _, target, _ in self.meta.requests if "video_p25" in target
        ]
        self.assertTrue(asked)

    def test_a_day_that_meta_leaves_out_is_only_zero_with_proof(self):
        quiet = lambda day: [0 if day.day % 2 else 100] * 5
        self.meta.films = {fake.ad_id(3): quiet}
        self.load_ads()
        self.assertEqual(
            {tuple(row) for row in self.cells(3)}, {("0",) * 5, ("100",) * 5}
        )
        self.meta.hidden = 7  # The total of the ad says that something is missing.
        self.load("--route", "api", "--result", "none", "--days", "7")
        self.assertEqual(
            {tuple(row) for row in self.cells(3)}, {("",) * 5, ("100",) * 5}
        )

    def test_a_video_nobody_ever_stopped_for_stays_open(self):
        self.meta.films = {fake.ad_id(3): lambda day: [0] * 5}
        self.load_ads()
        self.assertEqual({tuple(row) for row in self.cells(3)}, {("",) * 5})

    def test_without_a_video_nobody_asks(self):
        del self.meta.ads[fake.ad_id(3)]
        self.load_ads()
        self.assertFalse(any("video_p25" in t for _, _, t, _ in self.meta.requests))
        self.assertNotIn(FILMS[0], self.rows("results.csv")[0])

    def test_everything_else_still_loads_if_meta_refuses_them(self):
        self.meta.no_films = 17  # Meta's number for too many requests.
        look = self.load_ads()
        self.assertEqual(look["step"], "check")
        self.assertIn("how far people watched your videos", " ".join(look["check"]))
        self.assertNotIn(FILMS[0], self.rows("results.csv")[0])
        self.load("--confirm", look["confirmation"])
        text = (self.work / "ads/index.html").read_text(encoding="utf8")
        self.assertEqual(len(data_of(text)["ads"]), 3)
