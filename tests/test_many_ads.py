"""From a folder of many ads to labels and a board, as a person runs it. All fictional."""

import csv
import io
import json
import shutil
from contextlib import redirect_stderr
from functools import cache
from html import unescape
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from unittest.mock import patch

import ads_folder as made
import codes
import kit
from src.creative_signal import ad_import
from src.creative_signal.contracts import ROOT, read
from src.creative_signal.onboard import onboard


def everything(folder):
    """Twelve ads: stills, a carousel, a video, an edited ad and some with gaps."""
    ads = [made.ad(n) for n in range(1, 13)]
    ads[2].update(
        {"Files": "c-1.png | c-2.png | c-3.png", "Card headlines": "One | Two | Three"}
    )
    ads[3]["Files"] = "clip.mp4"
    ads[10]["Button"] = ""
    ads[11]["Files"] = "not-there.png"
    rows = [row for n in range(1, 13) for row in made.days(n, 14)]
    made.write(folder, ads, rows)
    (folder / "media/not-there.png").unlink()
    made.clip(folder / "media/clip.mp4")
    return ads


@skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "Needs ffmpeg")
class Journey(TestCase):
    def test_twelve_ads_from_a_folder_to_labels_and_a_board(self):
        case = Command("test_the_first_run_saves_nothing")
        case.setUp()
        self.addCleanup(case.doCleanups)
        ads = everything(case.ads)
        first = case.run_kit("add-ads", case.ads)
        self.assertEqual(
            (first["ads"], first["ready"], first["saved"]), (12, 10, False)
        )
        self.assertFalse((case.workspace / "ads").exists())
        self.assertEqual(first["results"]["spend"], "1764.00")
        saved = case.confirm()
        self.assertEqual((saved["ready"], saved["saved"]), (10, True))

        # One ad is edited later.
        ads[0].update({"Headline": "New words", "Version start date": "2026-10-10"})
        made.write(case.ads, ads, pictures=False)
        self.assertEqual(case.confirm()["edited"], ["ad-001"])

        page = case.page()
        self.assertEqual(len(case.data()["ads"]), 12)
        self.assertIn("Three", page)
        job = case.run_kit("save-labels", "--with", "assistant")
        self.assertEqual(len(job["to_label"]), 11)
        done = case.label(job)
        self.assertEqual((done["versions_labelled"], done["versions_ready"]), (11, 11))
        # One ad has two versions, and two ads miss something. My ads counts ads.
        counts = done["counts"]
        self.assertEqual((counts["labelled"], counts["ads"]), (10, 12))
        self.assertIn("10 of 12 ads have labels.", done["say"])
        self.assertTrue((case.workspace / "ads/board.html").is_file())
        board = (case.workspace / "ads/board.html").read_text(encoding="utf8")
        self.assertIn("Labelled by AI", board)
        for name in ("ad-001", "ad-001-v2", "ad-010"):
            self.assertIn(f'"{name}"', board)
        for place in case.workspace.rglob("*.html"):
            self.assertNotIn(made.ad_id(1), place.read_text(encoding="utf8"))


class Command(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.ads = self.home / "my-ads"
        self.workspace = self.home / "brand"
        onboard(self.workspace, read(ROOT / "examples/onboarding.json"))

    def run_kit(self, *words):
        args = ["--workspace", str(self.workspace), *map(str, words)]
        with redirect_stderr(io.StringIO()):
            return kit.execute(kit.parser().parse_args(args))

    def confirm(self, *options):
        # This fixture represents a single import on one account day. Keep
        # the first date per zone until confirmation, even across midnight.
        with patch.object(ad_import, "_today", cache(ad_import._today)):
            code = self.run_kit("add-ads", self.ads, *options)["confirmation"]
            return self.run_kit("add-ads", self.ads, *options, "--confirm", code)

    def page(self, name="ads/index.html"):
        return unescape((self.workspace / name).read_text(encoding="utf8"))

    def data(self):
        """What the page shows, without the page around it."""
        raw = (self.workspace / "ads/index.html").read_text(encoding="utf8")
        return json.loads(raw.split('id="data">', 1)[1].split("</script>", 1)[0])

    def label(self, job):
        labels = {
            ad["ad"]: {
                "code": ad["code"],
                "evidence": [
                    {
                        "id": "words",
                        "source": "headline",
                        "note": f"“{ad['headline']}”",
                    }
                ],
                "axes": {
                    "need": {
                        "value": "choose_clay",
                        "confidence": 0.9,
                        "evidence_ids": ["words"],
                    }
                },
                "segments": [
                    {"part": n, "tags": {}, **time}
                    for n, _ in enumerate(ad["files"], 1)
                    for time in [
                        {"start_ms": 0, "end_ms": ad["duration_ms"]}
                        if "duration_ms" in ad
                        else {}
                    ]
                ],
            }
            for ad in job["to_label"]
        }
        path = self.home / "labels.json"
        path.write_text(json.dumps(labels), encoding="utf8")
        return self.run_kit("save-labels", "--labels", path, "--assistant", "claude")

    def sheet(self):
        with (self.ads / "to-fix.csv").open(encoding="utf-8-sig", newline="") as file:
            return list(csv.DictReader(file))

    def fill(self, rows):
        with (self.ads / "to-fix.csv").open("w", encoding="utf-8", newline="") as file:
            out = csv.DictWriter(file, rows[0])
            out.writeheader()
            out.writerows(rows)

    def test_the_first_run_saves_nothing(self):
        made.write(self.ads, [made.ad(1)], made.days(1))
        before = sorted(self.home.rglob("*"))
        result = self.run_kit("add-ads", self.ads)
        self.assertEqual(sorted(self.home.rglob("*")), before)
        self.assertFalse(result["network"])
        self.assertEqual(
            result["results"],
            dict(
                first_day="2026-10-01",
                last_day="2026-10-07",
                rows=7,
                spend="73.50",
                impressions=7000,
                outbound_clicks=147,
                empty_cells=0,
                currency="USD",
                timezone="UTC",
            ),
        )
        self.assertIn(result["confirmation"], result["next"])
        self.assertIn("changed while it ran", " ".join(result["check"]))

    def test_a_folder_that_changed_needs_a_new_look(self):
        made.write(self.ads, [made.ad(1)])
        code = self.run_kit("add-ads", self.ads)["confirmation"]
        made.write(self.ads, [made.ad(1, Headline="Other")])
        with self.assertRaisesRegex(ValueError, "Something changed"):
            self.run_kit("add-ads", self.ads, "--confirm", code)
        self.assertFalse((self.workspace / "ads").exists())

    def test_the_sheet_takes_the_missing_answers_and_goes_away(self):
        ads = [made.ad(1), made.ad(2, Button="", Question=""), made.ad(3)]
        made.write(self.ads, ads)
        result = self.confirm()
        self.assertEqual(result["to_fix"], 1)
        rows = self.sheet()
        self.assertEqual([(r["Ad"], r["Version"]) for r in rows], [("ad-002", "1")])
        self.assertIn("Add the button, or write none.", rows[0]["What is missing"])
        self.assertIn("first_visit or choose_clay", rows[0]["What is missing"])
        self.assertNotIn(made.ad_id(2), repr(rows))
        rows[0].update(Button="none", Question="first_visit")
        self.fill(rows)
        self.assertEqual(self.confirm()["ready"], 3)
        self.assertFalse((self.ads / "to-fix.csv").exists())

    def test_an_untouched_cell_in_the_sheet_does_not_become_a_fixed_answer(self):
        made.write(self.ads, [made.ad(1, Button="")])
        self.confirm()
        rows = self.sheet()
        rows[0]["Button"] = "none"
        self.fill(rows)
        self.confirm()
        made.write(self.ads, [made.ad(1, Button="", Question="first_visit")])
        self.confirm()
        batch = read(self.workspace / "ads/batch.json")
        self.assertEqual(batch["units"][0]["intent"]["need"], "first_visit")

    def test_the_page_hides_pictures_without_permission(self):
        made.write(self.ads, [made.ad(1, Permission=""), made.ad(2, Permission="no")])
        self.confirm()
        page = self.page()
        self.assertNotIn("data:image", page)
        self.assertIn("Hidden until you say you may use it", page)
        self.confirm("--permission", "yes")
        self.assertEqual(self.page().count("data:image/jpeg"), 1)

    def test_the_page_shows_what_each_ad_needs(self):
        ads = [made.ad(1), made.ad(2, Files="a.png|b.png|c.png"), made.ad(3, Button="")]
        rows = made.days(1) + made.days(3)
        rows[1][-1] = ""
        made.write(self.ads, ads, rows)
        (self.ads / "media/c.png").unlink()
        self.confirm()
        page = self.page()
        self.assertIn("Add the picture for card 3.", page)
        self.assertIn("Add the button, or write none.", page)
        self.assertIn("1 day has an empty cell", page)
        self.assertIn("Look it up in Ads Manager.", page)
        self.assertIn("2026-10-02", page)
        self.assertNotRegex(page, r"https?://(?!github\.com)")

    def test_confirmed_zeros_put_an_ad_on_the_board(self):
        rows = made.days(1)
        rows[1][-1] = ""
        made.write(self.ads, [made.ad(1)], rows)
        result = self.confirm()
        self.assertEqual(result["waiting_spend"], "73.50")
        self.assertFalse((self.workspace / "ads/board.html").exists())
        look = self.run_kit("add-ads", self.ads)["check"]
        self.assertIn("--zeros-checked", " ".join(look))
        self.assertEqual(self.confirm("--zeros-checked")["waiting_spend"], "0")
        self.assertTrue((self.workspace / "ads/board.html").is_file())

    def test_words_on_the_page_are_only_text(self):
        bad = "</script><img src=x onerror=alert(1)>"
        made.write(self.ads, [made.ad(1, Headline=bad, **{"Ad name": bad})])
        self.confirm()
        raw = (self.workspace / "ads/index.html").read_text(encoding="utf8")
        self.assertNotIn("<img src=x", raw)
        self.assertEqual(raw.count("</script>"), 2)

    def test_the_start_page_leads_to_my_ads(self):
        self.assertIn("add-ads", self.page("index.html"))
        made.write(self.ads, [made.ad(1), made.ad(2, Button="")])
        self.confirm()
        page = self.page("index.html")
        self.assertIn('href="ads/index.html"', page)
        self.assertIn("2 ads, 1 ready", page)
        self.assertRegex(page, r"kit\.py --workspace \S+ save-labels</code>")
        self.assertIn("The results of the ads in My ads come in with them.", page)

    def test_labels_are_kept_when_ads_are_added_again(self):
        made.write(self.ads, [made.ad(1)], made.days(1))
        self.confirm()
        self.label(self.run_kit("save-labels", "--with", "assistant"))
        self.confirm()
        unit = read(self.workspace / "ads/batch.json")["units"][0]
        self.assertEqual(unit["vision"]["model_ref"], "assistant-claude")
        # The labels were for the old words.
        head = ["Ad", "Version", "Headline"]
        made.table(self.ads / "to-fix.csv", head, [["ad-001", 1, "Corrected"]])
        self.confirm()
        self.assertIsNone(read(self.workspace / "ads/batch.json")["units"][0]["vision"])

    def test_the_label_job_says_what_to_do_in_this_workspace(self):
        made.write(self.ads, [made.ad(1, Permission="")])
        self.confirm()
        job = self.run_kit("save-labels", "--with", "assistant")
        self.assertNotIn("--output", job["next"])
        self.assertIn("--permission yes", job["next"])
        self.assertTrue(Path(job["to_label"][0]["files"][0]).is_file())

    def test_wrong_labels_save_nothing(self):
        made.write(self.ads, [made.ad(1)])
        self.confirm()
        path = self.home / "labels.json"
        path.write_text('{"ad-001": {"evidence": []}}', encoding="utf8")
        before = (self.workspace / "ads/records/ad-001.json").read_bytes()
        with self.assertRaisesRegex(ValueError, "Nothing was saved"):
            self.run_kit("save-labels", "--labels", codes.add(self.workspace, path), "--assistant", "claude")
        after = (self.workspace / "ads/records/ad-001.json").read_bytes()
        self.assertEqual(before, after)

    def test_save_labels_without_ads_says_what_to_do(self):
        with self.assertRaisesRegex(ValueError, "add-ads"):
            self.run_kit("save-labels")

    def test_it_needs_a_workspace(self):
        with self.assertRaisesRegex(ValueError, "--workspace"):
            kit.execute(kit.parser().parse_args(["add-ads", str(self.home)]))

    def test_new_settings_reach_the_page(self):
        made.write(self.ads, [made.ad(1)])
        self.confirm()
        brand = read(self.workspace / "brand.json")
        brand["brand_name"] = "Renamed Studio"
        (self.workspace / "brand.json").write_text(json.dumps(brand), encoding="utf8")
        self.run_kit("pages")
        self.assertIn("Renamed Studio", self.page())

    def test_a_board_that_cannot_be_made_does_not_undo_the_import(self):
        made.write(self.ads, [made.ad(1)], made.days(1))
        with patch(
            "src.creative_signal.board.board", side_effect=ValueError("Too much.")
        ):
            result = self.confirm()
        self.assertTrue(result["saved"])
        self.assertEqual(result["board"], "Not made. Too much.")

    def test_only_an_edit_nobody_mentioned_gets_a_question(self):
        ads = [
            made.ad(1),
            made.ad(1, Headline="Newer", **{"Version start date": "2026-10-10"}),
        ]
        made.write(self.ads, ads)
        said = " ".join(self.run_kit("add-ads", self.ads)["check"])
        self.assertNotIn("were found for ad-001", said)
        self.confirm()
        made.write(self.ads, [made.ad(1, Headline="Newest")])
        said = " ".join(self.run_kit("add-ads", self.ads)["check"])
        self.assertIn("were found for ad-001", said)

    def test_the_first_run_shows_the_goals_it_understood(self):
        made.write(self.ads, [made.ad(1, Goal="Sales"), made.ad(2, Goal="Traffic")])
        look = self.run_kit("add-ads", self.ads)
        self.assertEqual(look["goals"], {"conversion": 1, "consideration": 1})
