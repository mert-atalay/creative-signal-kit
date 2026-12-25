"""Check a new ad against the ads that ran, before it goes live. All fictional."""

import json
import os
from shutil import which
from unittest import TestCase, skipUnless
from unittest.mock import patch

import ads_folder as made
import codes
import test_loaded_labels as loaded
import test_next_briefs as briefs
from PIL import Image, ImageDraw, ImageOps
from src.creative_signal import gemini
from test_new_ad_answer import LABELS

NEW = "Bring a friend and share one wheel for the afternoon."
LONG = "Stoneware forgives a slow start while porcelain shows every single fingerprint you leave."


def scene(path, kind, *, size=(600, 600), sign=None):
    """Four drawings that nobody would mix up. `sign` puts another word on one."""
    image = Image.new("RGB", (600, 600), "#F6ECD8")
    draw = ImageDraw.Draw(image)
    if kind == "door":
        draw.rectangle((0, 0, 600, 600), fill="#BCD3D6")
        draw.rectangle((190, 90, 410, 560), fill="#183E38")
        draw.ellipse((360, 330, 390, 360), fill="#D9A066")
    elif kind == "stripes":
        for n in range(0, 600, 120):
            draw.rectangle((n, 0, n + 55, 600), fill="#763F2D")
    elif kind == "rings":
        for n, color in enumerate(("#8FA98F", "#F6ECD8", "#183E38", "#D9958A")):
            draw.ellipse((40 + n * 65, 40 + n * 65, 560 - n * 65, 560 - n * 65), color)
    else:
        for n in range(6):
            draw.rectangle((n * 100, 500 - n * 90, n * 100 + 99, 600), fill="#D9A066")
    if sign:
        draw.rectangle((30, 20, 170, 70), fill=sign)
    if size != (600, 600):
        # The same picture in a taller frame, as for stories.
        tall = Image.new("RGB", size, "#BCD3D6")
        tall.paste(image, ((size[0] - 600) // 2, (size[1] - 600) // 2))
        image = tall
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path)
    return path


class Loaded(TestCase):
    """A workspace without any ads."""

    run_kit, confirm, data = (
        getattr(briefs.many.Command, name) for name in ("run_kit", "confirm", "data")
    )

    def setUp(self):
        briefs.many.Command.setUp(self)
        brand = json.loads((self.workspace / "brand.json").read_text("utf8"))
        self.audience, self.theme = brand["audiences"][0], brand["themes"][0]


class Base(Loaded):
    """What puts labels on ads, without any test."""

    def axes(self, sure=0.9, unsure=(), **changes):
        values = {
            **briefs.OLD,
            "intended_audience": self.audience,
            "messaging_theme": self.theme,
            "hook_tactic": "question",
            **changes,
        }
        return {
            key: dict(
                value=value,
                confidence=0.3 if key in unsure else sure,
                evidence_ids=["words", "look"],
            )
            for key, value in values.items()
            if value
        }

    def file(self, found):
        path = self.home / "answer.json"
        box = [0, 0, 1, 1]
        seen = [
            dict(id="words", source="headline", note="The headline"),
            dict(id="look", source="pixels", part=1, box=box, note="The picture"),
        ]
        parts = [dict(part=1, tags={})]
        labels = {
            k: dict(evidence=seen, axes=v, segments=parts) for k, v in found.items()
        }
        return codes.add(self.workspace, path, labels)

    def write_labels(self, found):
        self.run_kit("save-labels", "--with", "assistant")
        path = self.file(found)
        return self.run_kit("save-labels", "--labels", path, "--assistant", "claude")


class Case(Base):
    """Two ads that ran: a door for beginners, and stripes for people who know clay."""

    def setUp(self):
        super().setUp()
        media = self.ads / "media"
        words = [
            ("Your first class starts here.", "Hang up your coat and pick an apron.")
        ]
        words.append(("Stoneware or porcelain?", LONG))
        rows = [
            made.ad(n, Headline=head, **{"Post text": text})
            for n, (head, text) in enumerate(words, 1)
        ]
        made.write(self.ads, rows, made.days(1) + made.days(2, spend="4.00"))
        scene(media / "ad-1.png", "door")
        scene(media / "ad-2.png", "stripes")
        self.confirm()
        first = dict(need="first_visit", angle="how_it_works")
        self.write_labels({"ad-001": self.axes(**first), "ad-002": self.axes()})

    def new(self, kind="rings", *more, name="new.png", headline=NEW, text=NEW, **how):
        path = scene(self.home / name, kind, **how)
        words = ("--headline", headline, "--text", text, "--permission", "yes")
        return self.run_kit("check-ad", path, *words, *more)

    def answer(self, ident="new-001", **axes):
        path = self.file({ident: self.axes(**axes)})
        return self.run_kit(
            "check-ad", ident, "--labels", path, "--assistant", "claude"
        )

    def fresh(self):
        return self.data()["fresh"]


class Answers(Case):
    def test_a_copy_is_found_at_once_without_labels(self):
        done = self.new(
            "door",
            sign="#FF0000",
            headline="Your first class starts here!",
            text="Hang up your coat and pick an apron.",
        )
        self.assertEqual(done["answer"], "Almost the same ad")
        self.assertEqual([row["ad"] for row in done["closest"]], ["ad-001"])
        self.assertNotIn("to_label", done)
        self.assertFalse(done["network"])

    def test_the_picture_comes_first_and_then_the_labels(self):
        done = self.new()
        self.assertEqual(done["answer"], "One step left")
        self.assertIn("No ad has nearly the same picture", done["because"])
        (job,) = done["to_label"]
        self.assertEqual((job["ad"], job["headline"]), ("new-001", NEW))
        fields = {*done["choices"]["axes"], *done["choices"]["frames"]}
        self.assertEqual(
            fields,
            {
                *("need", "intended_audience", "messaging_theme", "angle"),
                *("hook_tactic", "asset_type", "visual_format"),
            },
        )
        # A label for the frames has no place in this list, so nobody has to give one.
        self.assertNotIn("segments", done["write"]["name of the ad"])
        self.assertIn("Under 80%", done["then"])
        self.assertIn("check-ad new-001 --labels FILE --assistant NAME", done["then"])

    def test_what_an_ad_earned_stays_out_until_the_labels_are_in(self):
        """It could sway whoever labels the ad."""
        done = self.new("door")
        self.assertIn("to_label", done)
        self.assertEqual({*done["closest"][0]}, {"ad", "title", "looks", "says"})
        done = self.answer(need="first_visit", angle="how_it_works")
        self.assertIn("spend", done["closest"][0])

    def test_labels_need_no_empty_list_of_segments(self):
        self.new()
        path = self.file({"new-001": self.axes()})
        labels = json.loads(path.read_text("utf8"))
        del labels["new-001"]["segments"]
        path.write_text(json.dumps(labels), encoding="utf8")
        words = ("--labels", path, "--assistant", "claude")
        done = self.run_kit("check-ad", "new-001", *words)
        self.assertEqual(done["answer"], "The same idea again")

    def test_each_answer(self):
        second = dict(need="choose_clay", angle="comparison")
        other = dict(visual_format="side_by_side", asset_type="graphic")
        fifth = dict(need="first_visit", angle="objection")
        for title, kind, axes, ads in (
            ("New idea", "rings", fifth, []),
            ("The same idea again", "rings", second, ["ad-002"]),
            ("New look, same message", "rings", second | other, ["ad-002"]),
            ("New message, same look", "stripes", fifth, ["ad-002"]),
            ("New mix", "door", second | other, ["ad-001", "ad-002"]),
            (LABELS, "stripes", second, ["ad-002"]),
        ):
            with self.subTest(title):
                done = self.new(kind)
                if done["answer"] == "One step left":
                    done = self.answer(done["ad"], **axes)
                self.assertEqual(done["answer"], title)
                found = sorted(row["ad"] for row in done["closest"])
                self.assertEqual(found, ads)
                self.run_kit("check-ad", "--remove", done["ad"])

    def test_another_reason_for_the_same_people_is_a_new_message(self):
        self.new()
        done = self.answer(need="choose_clay", angle="objection")
        self.assertEqual(done["answer"], "New idea")

    def test_nearly_the_same_words_say_the_same_whatever_the_labels_are(self):
        self.new(headline="Stoneware or porcelain?", text=LONG.replace("slow", "bad"))
        done = self.answer(need="first_visit", visual_format="side_by_side")
        # Words and labels don't agree here, and neither of them wins.
        said = "“bad” here and “slow” in “Made-up ad 2”. Their labels disagree too"
        self.assertIn(said, done["answer"])
        self.assertIn("words are nearly the same", done["because"])

    def test_an_unsure_label_makes_nothing_new(self):
        self.new()
        done = self.answer(need="first_visit", angle="objection", unsure=["need"])
        self.assertEqual(done["answer"], "One step left")
        (row,) = done["ask"]
        self.assertEqual(row["label"], "Customer questions")
        self.assertIn("check-ad new-001 --agree need=first_visit", row["if_yes"])
        done = self.run_kit("check-ad", "new-001", "--agree", "need=first_visit")
        self.assertEqual(done["answer"], "New idea")

    def test_an_ad_that_does_not_show_who_it_is_for_is_still_compared(self):
        """Many ads never say it, and nobody should guess it from a picture."""
        self.new()
        bare = dict(need="first_visit", angle=None, intended_audience=None)
        done = self.answer(**bare)
        # One shared question is said, and it isn't taken for one shared idea.
        self.assertEqual(done["answer"], "The same question. The rest isn’t clear")
        self.assertIn("answers the same question", done["because"])
        self.assertIn("who it speaks to", " ".join(done["notes"]))
        path = self.file({"ad-001": self.axes(need=None)})
        words = ("--labels", path, "--assistant", "claude", "--replace")
        self.run_kit("save-labels", *words)
        done = self.answer(**bare)
        # It only claims what it compared.
        self.assertEqual(done["answer"], "No match in 1 of 2 ads")
        self.assertIn("1 couldn’t be checked: Made-up ad 1.", done["because"])

    def test_an_ad_without_a_clear_question_cannot_be_new(self):
        self.new()
        done = self.answer(need=None)
        self.assertEqual(done["answer"], "Not clear yet")
        self.assertIn("which question it answers", done["because"])
        self.assertIn("clearer headline or picture", done["then"])

    def test_a_copy_comes_with_what_no_ad_covers_yet(self):
        """Someone who wants a new idea should get a direction, not only a no."""
        self.new("stripes")
        done = self.answer(need="choose_clay", angle="comparison")
        self.assertEqual(done["answer"], LABELS)
        open_ = done["no_ad_covers"]
        self.assertEqual({*open_}, {"Audiences", "Themes", "Image or video"})
        self.assertEqual(open_["Image or video"], ["Carousel", "Video"])
        self.new("rings", name="other.png", headline="Come and try.", text="Now.")
        done = self.answer("new-002", need="first_visit", angle="objection")
        self.assertEqual(done["answer"], "New idea")
        self.assertNotIn("no_ad_covers", done)

    def test_too_few_clear_ads_make_nothing_new(self):
        rows = [
            made.ad(n, Headline=f"Word {n}", **{"Post text": f"Text {n} " * 9})
            for n in range(3, 7)
        ]
        kinds = ("rings", "stairs", "rings", "stairs")
        for n, kind in zip(range(3, 7), kinds):
            scene(self.ads / f"media/ad-{n}.png", kind, sign=f"#{n}{n}00FF")
        made.write(self.ads, rows, [day for n in range(3, 7) for day in made.days(n)])
        self.confirm()
        self.new("door", sign="#00FF00")
        done = self.answer(need="first_visit", angle="objection")
        self.assertEqual(done["answer"], "Not clear yet")
        self.assertIn("Only 2 of 6 loaded ads", done["because"])
        self.assertIn("save-labels", done["then"])
        self.assertIn("If nothing there can be labelled", done["then"])

    def test_a_picture_in_another_size_is_found(self):
        done = self.new("door", size=(600, 900))
        self.assertIn("looks like “Made-up ad 1” in another size", done["because"])
        words = (
            "Your first class starts here.",
            "Hang up your coat and pick an apron.",
        )
        words = dict(zip(("headline", "text"), words))
        done = self.new("door", size=(600, 900), **words)
        self.assertEqual(done["answer"], "Almost the same ad")

    def test_the_same_design_with_another_photo_looks_alike(self):
        source = scene(self.home / "one.png", "door")
        image = Image.open(source)
        ImageDraw.Draw(image).rectangle((190, 90, 410, 420), fill="#8FA98F")
        image.save(source)
        done = self.run_kit("check-ad", source, "--permission", "yes")
        self.assertIn("design looks like “Made-up ad 1”", done["because"])

    def test_the_same_picture_saved_as_jpeg_is_the_same_picture(self):
        source = scene(self.home / "one.png", "stripes")
        path = self.home / "again.jpg"
        ImageOps.fit(Image.open(source), (420, 420)).save(path, quality=60)
        done = self.run_kit("check-ad", path, "--permission", "yes")
        self.assertIn("nearly the same as in “Made-up ad 2”", done["because"])

    def test_ads_without_labels_are_counted_as_not_compared(self):
        rows = [made.ad(n) for n in (1, 2, 3)]
        rows[0].update({"Headline": "Your first class starts here."})
        rows[0].update({"Post text": "Hang up your coat and pick an apron."})
        rows[1].update({"Headline": "Stoneware or porcelain?", "Post text": LONG})
        made.write(self.ads, rows, made.days(1) + made.days(2) + made.days(3))
        scene(self.ads / "media/ad-1.png", "door")
        scene(self.ads / "media/ad-2.png", "stripes")
        scene(self.ads / "media/ad-3.png", "stairs")
        self.confirm()
        self.new()
        done = self.answer(need="first_visit", angle="objection")
        self.assertEqual(done["answer"], "No match in 2 of 3 ads")
        self.assertIn("1 couldn’t be checked: Made-up ad 3.", done["because"])

    def test_a_word_the_brand_does_not_use_is_named(self):
        path = self.workspace / "brand.json"
        brand = json.loads(path.read_text("utf8"))
        brand["forbidden_terms"] = ["guaranteed"]
        path.write_text(json.dumps(brand), encoding="utf8")
        done = self.new(headline="Guaranteed bowls")
        self.assertIn("doesn’t use “guaranteed”", " ".join(done["notes"]))


class Video(Case):
    @skipUnless(which("ffmpeg") and which("ffprobe"), "Needs ffmpeg and ffprobe")
    def test_of_a_video_the_kit_only_knows_the_file(self):
        path = made.clip(self.home / "new.mp4")
        words = ("--headline", NEW, "--text", NEW, "--permission", "yes")
        done = self.run_kit("check-ad", path, *words)
        self.assertIn("No ad uses this video file", done["because"])
        self.assertIn("same video file", " ".join(done["notes"]))
        self.assertEqual(self.fresh()[0]["art"], "Video")

    def test_a5_without_ffprobe_it_says_what_to_install(self):
        """This runs everywhere, because it takes the program away itself."""
        path, empty = self.home / "new.mp4", self.home / "no-programs"
        path.write_bytes(b"made-up clip")
        empty.mkdir()
        words = ("--headline", NEW, "--text", NEW, "--permission", "yes")
        with patch.dict(os.environ, PATH=str(empty)):
            with self.assertRaisesRegex(ValueError, "that ffprobe is installed"):
                self.run_kit("check-ad", path, *words)
        self.assertEqual(self.fresh(), [])


class Several(Case):
    def test_two_new_ads_are_compared_with_each_other(self):
        self.new()
        self.answer(need="first_visit", angle="objection")
        done = self.new(sign="#FF0000", name="second.png")
        self.assertEqual(done["twin"]["says"], "Almost the same as new-001")
        done = self.new("stairs", name="third.png", headline="Other", text=LONG)
        self.assertIsNone(done["twin"])

    def test_an_ad_without_words_shares_no_words(self):
        rows = [made.ad(n, Headline="none", **{"Post text": "none"}) for n in (1, 2)]
        made.write(self.ads, rows, made.days(1) + made.days(2))
        scene(self.ads / "media/ad-1.png", "door")
        scene(self.ads / "media/ad-2.png", "stripes")
        self.confirm()
        done = self.new("door", headline="none", text="none")
        self.assertNotIn("words are nearly the same", done["because"])


class Keeping(Case):
    def test_a_new_ad_never_counts_with_the_ads_that_ran(self):
        before = self.data()
        batch = json.loads((self.workspace / "ads/batch.json").read_text("utf8"))
        self.new()
        self.answer(need="first_visit", angle="objection")
        after = self.data()
        for key in ("ads", "pages", "open"):
            self.assertEqual(before[key], after[key], key)
        now = json.loads((self.workspace / "ads/batch.json").read_text("utf8"))
        self.assertEqual(
            [u["revision_id"] for u in batch["units"]],
            [u["revision_id"] for u in now["units"]],
        )

    def test_the_page_shows_the_answer_next_to_the_closest_ad(self):
        self.new("stripes")
        self.answer(need="first_visit", angle="objection")
        (row,) = self.fresh()
        self.assertEqual(
            (row["id"], row["title"]), ("new-001", "New message, same look")
        )
        self.assertIn(row["pic"], self.data()["pics"])
        (close,) = row["closest"]
        self.assertEqual(
            (close["ad"], close["looks"]), ("ad-002", "The same file")
        )
        named = {name: state for name, _, state in row["facts"]}
        self.assertEqual(named["Question"], "new")
        self.assertEqual(named["For"], "same")

    def test_a_better_picture_and_new_words_take_the_place_of_the_old_ones(self):
        self.new("stripes")
        self.answer()
        self.assertEqual(self.fresh()[0]["title"], LABELS)
        better = scene(self.home / "better.png", "rings")
        done = self.run_kit(
            "check-ad", "new-001", better, "--headline", "Pull up a stool."
        )
        self.assertEqual(done["answer"], "One step left")
        self.assertEqual(done["to_label"][0]["headline"], "Pull up a stool.")
        self.assertEqual(len(self.fresh()), 1)
        kept = list((self.workspace / "ads/new/media").iterdir())
        self.assertEqual(len(kept), 1)

    def test_checking_again_uses_the_ads_you_have_now(self):
        self.new("stairs")
        self.answer(need="first_visit", angle="objection")
        self.assertEqual(self.fresh()[0]["title"], "New idea")
        rows = [made.ad(n) for n in (1, 2)] + [
            made.ad(3, Headline=NEW, **{"Post text": NEW})
        ]
        made.write(self.ads, rows, made.days(1) + made.days(2) + made.days(3))
        for n, kind in enumerate(("door", "stripes", "stairs"), 1):
            scene(self.ads / f"media/ad-{n}.png", kind)
        self.confirm()
        # The page shows today's answer, and what the last check said.
        self.assertEqual(self.fresh()[0]["title"], "Almost the same ad")
        self.assertEqual(self.fresh()[0]["last"]["title"], "New idea")
        done = self.run_kit("check-ad", "new-001")
        self.assertEqual(done["answer"], "Almost the same ad")
        self.assertEqual(done["closest"][0]["ad"], "ad-003")

    def test_removing_one_keeps_a_picture_that_another_one_uses(self):
        self.new()
        self.new(headline="The same picture, other words entirely")
        self.run_kit("check-ad", "--remove", "new-001")
        self.assertEqual([row["id"] for row in self.fresh()], ["new-002"])
        self.assertEqual(len(list((self.workspace / "ads/new/media").iterdir())), 1)
        self.run_kit("check-ad", "--remove", "new-002")
        self.assertEqual(list((self.workspace / "ads/new/media").iterdir()), [])
        # A name isn't used twice, so nobody mixes up two ads.
        self.assertEqual(self.new()["ad"], "new-003")
        with self.assertRaisesRegex(ValueError, "There is no new-001"):
            self.run_kit("check-ad", "--remove", "new-001")

    def test_without_a_yes_nobody_opens_or_shows_the_picture(self):
        path = scene(self.home / "new.png", "rings")
        done = self.run_kit("check-ad", path, "--headline", "x", "--text", NEW)
        self.assertNotIn("to_label", done)
        self.assertIn("--permission yes", done["then"])
        (row,) = self.fresh()
        self.assertNotIn("pic", row)
        self.assertIn("Hidden", row["art"])

    def test_missing_words_are_asked_for(self):
        path = scene(self.home / "new.png", "rings")
        done = self.run_kit("check-ad", path, "--permission", "yes")
        self.assertIn("headline", done["then"])
        self.assertNotIn("to_label", done)
        done = self.run_kit("check-ad", "new-001", "--headline", NEW, "--text", "none")
        self.assertIn("to_label", done)

    def test_wrong_input_saves_nothing(self):
        square = scene(self.home / "a.png", "rings")
        tall = scene(self.home / "b.png", "rings", size=(675, 1200))
        for words, said in (
            ((square, tall), "one size"),
            ((self.home / "gone.png",), "gone.png"),
            ((self.home / "answer.json",), "PNG, JPEG"),
            (("new-007",), "There is no new-007"),
            (("new-007", "--agree", "need=first_visit"), "There is no new-007"),
        ):
            with self.subTest(said), self.assertRaisesRegex(ValueError, said):
                self.run_kit("check-ad", *words)
        self.assertEqual(self.fresh(), [])

    def test_a_label_outside_the_list_saves_nothing(self):
        self.new()
        with self.assertRaisesRegex(ValueError, "Nothing was saved"):
            self.answer(need="made_up_question")
        self.assertEqual(self.fresh()[0]["title"], "One step left")

    def test_one_file_can_hold_the_labels_of_several_new_ads(self):
        self.new()
        self.new("stairs", headline="Another one", text=LONG)
        axes = self.axes(need="first_visit", angle="objection")
        path = self.file({"new-001": axes, "new-002": self.axes()})
        words = ("--labels", path, "--assistant", "claude")
        done = self.run_kit("check-ad", "new-001", *words)
        self.assertEqual(done["answer"], "New idea")
        with self.assertRaisesRegex(ValueError, "under the name new-002"):
            self.run_kit("check-ad", "new-002", *words[:1], self.file({}), *words[2:])

    def test_without_a_picture_it_lists_the_new_ads(self):
        self.new()
        listed = self.run_kit("check-ad")
        self.assertEqual([row["ad"] for row in listed["new_ads"]], ["new-001"])


class NoAds(Loaded):
    def test_it_needs_ads_that_ran(self):
        path = scene(self.home / "new.png", "rings")
        with self.assertRaisesRegex(ValueError, "Load your ads first"):
            self.run_kit("check-ad", path)

    def test_ads_without_labels_come_first(self):
        made.write(self.ads, [made.ad(1), made.ad(2)], made.days(1) + made.days(2))
        self.confirm()
        path = scene(self.home / "new.png", "rings")
        words = ("--headline", NEW, "--text", NEW, "--permission", "yes")
        done = self.run_kit("check-ad", path, *words)
        self.assertNotIn("to_label", done)
        self.assertIn("Label your loaded ads first", done["then"])


class OwnAgent(Case):
    look, answers = loaded.Agent.look, loaded.Agent.answer

    def test_an_agent_someone_hosts_labels_the_new_ad_too(self):
        self.run_kit("save-labels", "--with", "hosted")
        done = self.new()
        self.assertEqual(done["to_label"][0]["ad"], "new-001")
        self.assertIn("the person’s own agent", done["then"])

    def test_the_agent_labels_a_new_ad_like_the_others(self):
        self.run_kit("save-labels", "--with", "gemini")
        done = self.new()
        self.assertNotIn("to_label", done)
        self.assertIn("tag-batch --model MODEL_ID", done["then"])
        self.assertIn("--revision new-001", done["then"])
        post = self.enterContext(patch.object(gemini, "_post"))
        self.enterContext(patch.dict(os.environ, {"GEMINI_API_KEY": "fake-token"}))
        post.side_effect = self.answers
        words = ("tag-batch", "--model", "gemini-test.0", "--revision", "new-001")
        first = self.run_kit(*words)
        self.assertEqual(first["planned_calls"], 1)
        post.assert_not_called()
        code = first["confirmation"]
        done = self.run_kit(*words, "--allow-upload", "--confirm", code)
        self.assertEqual(done["status"], "complete")
        record = json.loads((self.workspace / "ads/new/new-001.json").read_text("utf8"))
        self.assertEqual(record["vision"]["axes"]["need"]["value"], "choose_clay")
        self.assertEqual(done["new_ads"][0]["ad"], "new-001")


del Loaded, Case
