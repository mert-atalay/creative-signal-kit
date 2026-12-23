"""A story version that looks different. Only a person can say it's the same idea."""

import json
from io import BytesIO
from unittest.mock import patch

from PIL import Image, ImageDraw

import fake_meta as fake
from src.creative_signal.contracts import ROOT, read
from src.creative_signal.shapes import same_picture
from test_load_ads_again import Again

ART = ROOT / "examples/board/art"
BRAND = [(12, 60, 120), (230, 70, 60), (120, 40, 140)]
SIZES = [(1080, 1920), (1080, 1080), (1200, 628)]


def h(n):
    return fake.image_hash(n)


def save(image):
    out = BytesIO()
    image.convert("RGB").save(out, "PNG")
    return out.getvalue()


def designed(photo, size, color):
    """The photo, smaller, on the brand's color with a block of text under it."""
    wide, high = size
    page = Image.new("RGB", size, color)
    small = photo.copy()
    small.thumbnail((wide * 0.55, high * 0.55))
    page.paste(small, ((wide - small.width) // 2, high // 12))
    draw = ImageDraw.Draw(page)
    for line in range(4):
        top = high * (0.76 + 0.05 * line)
        draw.rectangle((wide * 0.1, top, wide * 0.85, top + high * 0.03), "white")
    return page


class SameIdea(Again):
    def setUp(self):
        super().setUp()
        self.meta.ads = {}
        for n in (1, 2, 3):
            with Image.open(ART / f"frame-{n}.webp") as image:
                photo = image.convert("RGB")
            self.meta.pictures[h(n)] = save(photo)
            others = [10 * n + k for k in range(3)]
            for k, other in enumerate(others):
                page = designed(photo, SIZES[k], BRAND[(n + k) % 3])
                self.meta.pictures[h(other)] = save(page)
            content = fake.everywhere(n, *others)
            self.meta.ads[fake.ad_id(n)] = fake.ad(n, content)

    def ask(self, *words, day="2026-10-31"):
        return self.on(day, *words, save=False)

    def answer(self, *words, day="2026-10-31"):
        """Look, then save with the answer, as the kit says."""
        with patch("src.creative_signal.ad_import._today", return_value=day):
            look = self.load("--route", "api")
            code = look["confirmation"]
            words = ("--confirm", code, "--permission", "yes", *words)
            return look, self.load(*words)

    def page(self):
        return (self.work / "ads/index.html").read_text(encoding="utf8")

    def question(self, look):
        found = [q for q in look["ask"] if "same ad idea" in q]
        self.assertLessEqual(len(found), 1)
        return found[0] if found else ""

    def test_it_asks_once_and_a_yes_counts_for_all(self):
        look, done = self.answer("--same-idea", "yes")
        self.assertEqual(look["ready"], 0)
        self.assertIn("In 3 ads", self.question(look))
        self.assertIn("--same-idea", look["then"])
        self.assertEqual((done["ready"], done["not_compared"]), (3, []))
        self.assertEqual(self.page().count("You confirmed"), 3)
        self.assertEqual(self.ask()["step"], "nothing_new")
        later = self.ask(day="2026-11-01")
        self.assertEqual((later["ready"], self.question(later)), (3, ""))

    def test_they_stay_apart_until_someone_answers(self):
        _, done = self.answer()
        self.assertEqual((done["ready"], len(done["not_compared"])), (0, 3))
        again = self.ask()
        self.assertEqual(again["step"], "nothing_new")
        self.assertIn("--same-idea", again["then"])
        self.assertIn("In 3 ads", again["then"])
        look = self.ask("--same-idea", "yes")
        self.assertEqual((look["step"], look["ready"]), ("check", 3))
        self.assertIn("--same-idea yes", look["then"])
        self.assertEqual(self.question(look), "")

    def test_a_yes_for_the_ads_they_name(self):
        _, done = self.answer("--same-idea", "made-up ad 2", "ad-003")
        self.assertEqual(done["ready"], 2)
        self.assertEqual([r["ad"] for r in done["not_compared"]], ["Made-up ad 1"])
        self.assertEqual(self.question(self.ask(day="2026-11-01")), "")

    def test_a_no_is_remembered_and_can_change(self):
        _, done = self.answer("--same-idea", "no")
        self.assertEqual(done["ready"], 0)
        self.assertEqual(self.question(self.ask(day="2026-11-01")), "")
        self.assertEqual(self.ask("--same-idea", "Made-up ad 1")["ready"], 1)
        self.assertEqual(self.ask("--same-idea", "yes")["ready"], 3)

    def test_an_unknown_or_shared_name_stops(self):
        with self.assertRaisesRegex(ValueError, "Summer"):
            self.answer("--same-idea", "Summer")
        for ad in self.meta.ads.values():
            ad["name"] = "Copy"
        with self.assertRaisesRegex(ValueError, "ad-001"):
            self.answer("--same-idea", "Copy")

    def test_a_new_picture_asks_again(self):
        self.answer("--same-idea", "yes")
        with Image.open(BytesIO(self.meta.pictures[h(2)])) as photo:
            page = designed(photo, SIZES[0], (250, 215, 60))
        self.meta.pictures[h(90)] = save(page)
        content = fake.everywhere(1, 90, 11, 12)
        self.meta.ads[fake.ad_id(1)] = fake.ad(1, content)
        look = self.ask(day="2026-11-05")
        self.assertIn("In 1 ad,", self.question(look))
        self.assertIn("Made-up ad 1", self.question(look))
        self.assertEqual(look["ready"], 2)

    def test_the_same_file_name_with_another_picture_asks_again(self):
        self.answer("--same-idea", "yes")
        name = next(p for p in (self.ads / "media").iterdir() if h(10) in p.name)
        name.write_bytes((ART / "frame-3.webp").read_bytes())
        self.assertIn("In 1 ad,", self.question(self.ask("--use-folder")))

    def test_an_answer_sticks_after_a_corrected_feed_picture(self):
        self.answer("--same-idea", "yes")
        path = self.work / "ads/records/ad-001.json"
        record = read(path)
        for other in record["versions"][0]["others"]:
            other["beside"][1] = "0" * 64  # As a correction in to-fix.csv leaves it.
        path.write_text(json.dumps(record))
        with patch("src.creative_signal.ad_store.same_picture", return_value=False):
            self.assertIn("In 1 ad,", self.question(self.ask()))
            look = self.ask("--same-idea", "yes")
            self.load("--confirm", look["confirmation"], "--same-idea", "yes")
            self.assertNotIn("--same-idea", self.ask()["then"])

    def test_other_words_mixes_and_videos_are_not_overruled(self):
        words = fake.placed(1, 10, words="Other words.")
        self.meta.ads[fake.ad_id(1)] = fake.ad(1, words)
        mix = fake.placed(2, 20, asset_customization_rules=[])
        self.meta.ads[fake.ad_id(2)] = fake.ad(2, mix)
        clip = fake.placed(3, 30)
        feed = clip["asset_feed_spec"]
        rule = feed["asset_customization_rules"][0]
        label = rule["video_label"] = rule.pop("image_label")
        feed["videos"] = [{"video_id": "55", "adlabels": [label]}]
        feed["images"] = feed["images"][1:]
        self.meta.ads[fake.ad_id(3)] = fake.ad(3, clip)
        look, done = self.answer("--same-idea", "yes")
        self.assertEqual(self.question(look), "")
        self.assertEqual(done["ready"], 0)
        with self.assertRaisesRegex(ValueError, "Made-up ad 2"):
            self.ask("--same-idea", "Made-up ad 2")

    def test_confirmed_ads_can_be_labelled(self):
        self.answer("--same-idea", "yes")
        batch = self.kit("add-ads", str(self.ads), "--timezone", "America/Vancouver")
        self.assertEqual(batch["ready"], 3)
        self.assertEqual(len(read(self.work / "ads/batch.json")["units"]), 3)
        self.assertIn("ready for labels", self.page())

    def test_an_unrelated_picture_still_does_not_pass(self):
        with Image.open(ART / "frame-3.webp") as image:
            other = designed(image.convert("RGB"), SIZES[0], BRAND[0])
        path = self.home / "other.png"
        path.write_bytes(save(other))
        self.assertIsNot(same_picture(ART / "frame-0.webp", path), True)


del Again
