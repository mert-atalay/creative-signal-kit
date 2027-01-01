"""Acceptance: the last round, as the guides promise it. Every ad and number is made up.

The tests run the kit's real commands. Pictures are drawn with Pillow, and readings are
what a made-up reader would send back. No model and no network are used.
"""

import json
import re
import shlex
import shutil
from random import Random
from unittest import main
from unittest.mock import patch

import ads_folder as made
import draft_case
import films
import kit
import pottery
import test_new_ad_answer as answers
from PIL import Image, ImageDraw, ImageOps

MIDDLE = ("need", "intended_audience", "messaging_theme")
BOOKED = "Results (Class bookings, 7-day click)"
DISTINCT = "distinct_concept"


def run(command):
    """A command exactly as the kit printed it."""
    return kit.execute(kit.parser().parse_args(shlex.split(command)[2:]))


def example_labels():
    return json.loads((pottery.EXAMPLE / "labels.json").read_text("utf8"))


# 1. One short question after the labels, and 2. topics


class Question(pottery.Studio):
    def setUp(self):
        super().setUp()
        self.load()
        self.run_kit("save-topics", pottery.EXAMPLE / "topics.json")
        self.run_kit("save-labels", "--with", "assistant")

    def send(self, labels):
        path = self.home / "labels-reply.json"
        path.write_text(json.dumps(labels), encoding="utf8")
        return self.run_kit("save-labels", "--labels", path, "--assistant", "example")

    def unsure(self, axes=MIDDLE, *, sure=(), without=()):
        """Label the studio, with the middle labels unsure."""
        labels = example_labels()
        for ad, row in labels.items():
            for axis in axes:
                if axis in row["axes"]:
                    row["axes"][axis]["confidence"] = 0.9 if ad in sure else 0.6
        return self.send({k: v for k, v in labels.items() if k not in without})

    def state(self, ad, axis):
        row = next(x for x in self.data()["ads"] if x["revision"] == ad)
        return next(x["state"] for x in row["labels"] if x["key"] == axis)

    def waiting(self, text):
        found = re.search(r"(\d+) (?:ads )?wait", text)
        return int(found[1]) if found else 0

    def test_1_questions_people_and_themes_are_asked_first_in_a_short_list(self):
        reply = self.unsure()
        keys = [row["answer"].split("=")[0] for row in reply["ask"]]
        self.assertEqual(keys[0], "need")
        first = [k for k in keys if k in MIDDLE]
        self.assertEqual(keys[: len(first)], first, "something else came in between")
        self.assertEqual(first, sorted(first, key=MIDDLE.index))
        self.assertLessEqual(len(keys), 12)
        self.assertTrue(all(row["says"] and row["ads"] for row in reply["ask"]))

    def test_1_one_yes_really_fills_the_groups(self):
        reply = self.unsure()
        self.assertEqual(self.state("ad-007", "need"), "check")
        run(reply["yes_to_all"])
        for row in reply["ask"]:
            axis = row["answer"].split("=")[0]
            for ad in [a for a in row["ads"] if a != "ad-001"]:  # The old version.
                with self.subTest(ad=ad, axis=axis):
                    self.assertEqual(self.state(ad, axis), "sure")
        said = self.run_kit("ask-ads", "alike")["say"]
        self.assertIn("10 of them have clear labels", said)

    def test_1_a_label_above_the_bar_is_not_asked_about(self):
        reply = self.unsure(sure=("ad-007",))
        asked = [row for row in reply["ask"] if row["answer"].split("=")[0] in MIDDLE]
        self.assertTrue(asked)
        for row in asked:
            self.assertNotIn("ad-007", row["ads"], row["answer"])
        self.assertEqual(self.state("ad-007", "need"), "sure")

    def test_1_a_second_yes_does_no_harm(self):
        reply = self.unsure()
        run(reply["yes_to_all"])
        before = self.data()["ads"]
        try:
            run(reply["yes_to_all"])
        except ValueError:
            pass  # It may say that nothing waits any more.
        self.assertEqual(self.data()["ads"], before)

    def test_1_the_yes_of_one_row_leaves_the_other_rows_open(self):
        reply = self.unsure()
        row = next(x for x in reply["ask"] if x["answer"] == "need=teacher_time")
        run(row["if_yes"])
        self.assertEqual(self.state("ad-005", "need"), "sure")
        self.assertEqual(self.state("ad-005", "intended_audience"), "check")
        self.assertEqual(self.state("ad-007", "need"), "check")

    # Failed at first. ad-010 was labelled after the question was shown, and the old
    # yes_to_all command accepted its customer question too, although nobody was asked.
    def test_1_an_old_yes_never_accepts_an_ad_that_was_not_asked_about(self):
        first = self.unsure(("need",), without=("ad-010",))
        self.assertTrue(all("ad-010" not in row["ads"] for row in first["ask"]))
        code = next(
            u["code"]
            for u in self.run_kit("save-labels", "--with", "assistant")["to_label"]
            if u["ad"] == "ad-010"
        )
        late = example_labels()["ad-010"]
        late["code"] = code
        late["axes"]["need"]["confidence"] = 0.6
        self.send({"ad-010": late})
        try:
            run(first["yes_to_all"])
        except ValueError:
            pass  # Refusing the old command is fine.
        self.assertEqual(self.state("ad-010", "need"), "check")

    def test_1_start_the_page_and_ask_ads_say_the_same_numbers(self):
        reply = self.unsure()
        start = self.run_kit("start")["next"]
        page = " ".join(self.data()["next"]["said"])
        self.assertEqual(self.waiting(reply["say"]), 10)
        self.assertEqual(self.waiting(start["why"]), 10)
        self.assertIn("For 10 ads it isn’t clear", page)
        alike = self.run_kit("ask-ads", "alike")["say"]
        self.assertIn("None of them has clear labels", alike)
        run(reply["yes_to_all"])
        self.assertNotIn("wait for a yes", self.run_kit("save-labels")["say"])
        page = json.dumps(self.data()["next"], ensure_ascii=False)
        self.assertNotIn("isn’t clear yet what they say", page)
        self.assertNotIn(
            "labels that aren’t clear", self.run_kit("start")["next"]["say"]
        )

    def test_2_topics_without_a_file_show_what_the_ads_say_and_save_nothing(self):
        path = self.workspace / "brand.json"
        before = path.read_bytes()
        reply = self.run_kit("save-topics")
        self.assertFalse(reply["saved"] or reply["network"])
        self.assertEqual(path.read_bytes(), before)
        mug = next(x for x in reply["ads"] if x["ad"] == "ad-007")
        self.assertEqual(mug["headline"], "A mug wants stoneware.")
        self.assertIn("pull a handle", mug["primary"])
        door = [x["headline"] for x in reply["ads"] if x["ad"].startswith("ad-001")]
        self.assertEqual(door, ["The red door is ours."], "only the version that runs")
        self.assertNotIn(
            "USD", json.dumps(reply["ads"]), "no results next to the words"
        )

    def test_2_topics_in_use_are_shown_with_the_form_for_new_ones(self):
        reply = self.run_kit("save-topics")
        self.assertIn("first_visit", reply["in_use"]["needs"])
        self.assertTrue({"needs", "audiences", "themes"} <= set(reply["write"]))
        self.assertIn("save-topics FILE", reply["next"])


# 3. An offer that stands in the picture and in the text

OPENS = "It holds its shape while you learn to pull a handle."
SAVING = "Up to 30% off mugs."
OTHER_LINES = ["A mug wants stoneware.", OPENS, "Explore classes"]


class Offers(pottery.Studio):
    """The mug ad with an offer in its post text."""

    def mug(self, more="", *, art=None, amounts=()):
        text = " ".join(x for x in (OPENS, SAVING, more) if x)

        def every(rows):
            for row in rows:
                if pottery.of(row, 7):
                    row["Post text"] = text

        self.edit("ads.csv", every)
        self.load()
        self.run_kit("save-topics", pottery.EXAMPLE / "topics.json")
        form = self.run_kit("save-labels", "--with", "assistant")
        labels = example_labels()
        row = labels["ad-007"]
        row["code"] = next(u["code"] for u in form["to_label"] if u["ad"] == "ad-007")
        row["evidence"] = [e for e in row["evidence"] if e["id"] != "all-text"]
        row["evidence"].append(dict(id="body", source="primary", note=f"“{text}”"))
        cited = ["body"]
        if art:
            seen = dict(id="art", source="ocr", part=1, box=[0, 0, 1, 1])
            row["evidence"].append(seen | dict(note=f"“{art}”"))
            cited.append("art")
        saving = dict(role="saving", quote="30%", evidence_id="body")
        row["axes"]["offer_type"] = dict(
            value="price_reduction",
            confidence=0.9,
            evidence_ids=cited,
            offers_now="yes",
            condition=None,
            full_sentence=SAVING,
            source_kind="both" if art else "text",
            ending="complete",
            not_terms=[*OTHER_LINES, *(x for x in (art, more) if x)],
            amounts=[saving, *amounts],
        )
        path = self.home / "labels-reply.json"
        path.write_text(json.dumps(labels), encoding="utf8")
        self.reply = self.run_kit(
            "save-labels", "--labels", path, "--assistant", "example"
        )
        return self.offer("ad-007")

    def offer(self, ad):
        row = next(x for x in self.data()["ads"] if x["revision"] == ad)
        return next(x for x in row["labels"] if x["key"] == "offer_type")

    def held(self, offer):
        self.assertFalse(offer.get("commercially_supported"), "it counts as it is")

    def test_3_the_same_offer_in_the_picture_and_in_the_text_counts(self):
        offer = self.mug(art="UP TO 30% OFF")
        self.assertTrue(offer["commercially_supported"], offer.get("why"))

    def test_3_the_repeated_amount_may_also_be_listed(self):
        again = dict(role="saving", quote="30%", evidence_id="art")
        offer = self.mug(art="UP TO 30% OFF", amounts=[again])
        self.assertTrue(offer["commercially_supported"], offer.get("why"))

    def test_3_another_amount_off_in_a_second_line_is_held(self):
        self.held(self.mug("15% off for members."))

    # Failed at first. The offer was held, but the reason said “Copy the whole sentence”
    # and never asked which of the two offers the label is about.
    def test_3_for_a_second_offer_the_kit_asks_which_one_is_meant(self):
        why = self.mug("15% off for members.")["why"]
        self.assertRegex(why, r"(?i)which|second offer|two offers")

    # Failed at first. With “Members save 15%.” under not_terms, 30% counted for everyone.
    def test_3_a_second_amount_in_other_words_is_asked_about(self):
        self.held(self.mug("Members save 15%."))

    # Failed at first. The picture says 40% and the text 30%, and nobody was asked.
    def test_3_another_amount_in_the_picture_is_asked_about(self):
        self.held(self.mug(art="UP TO 40% OFF"))

    def test_3_a_minimum_in_the_sentence_with_the_saving_is_not_lost(self):
        self.held(self.mug("30% off when you spend USD 40."))

    # Failed at first. It counted without a condition, and the minimum was gone.
    def test_3_a_minimum_order_in_a_line_of_its_own_is_not_lost(self):
        offer = self.mug("Minimum order USD 30.")
        self.assertTrue(
            not offer["commercially_supported"] or offer["offer"]["condition"],
            "USD 30 is needed, and the offer counts without it",
        )


class VideoOffer(pottery.Studio):
    def video_offer(self, seen):
        sentence = "Up to 30% off eight weeks."

        def every(rows):
            for row in rows:
                if pottery.of(row, 4):
                    row["Post text"] += " " + sentence

        self.edit("ads.csv", every)
        self.load()
        self.run_kit("save-topics", pottery.EXAMPLE / "topics.json")
        form = self.run_kit("save-labels", "--with", "assistant")
        labels = example_labels()
        row = labels["ad-004"]
        row["code"] = next(u["code"] for u in form["to_label"] if u["ad"] == "ad-004")
        row["evidence"] = [e for e in row["evidence"] if e["id"] != "all-text"]
        row["evidence"].append(dict(id="body", source="primary", note=f"“{sentence}”"))
        for part in row["inspection"]:
            part["state"] = seen
        row["axes"]["offer_type"] = dict(
            value="price_reduction",
            confidence=0.9,
            evidence_ids=["body"],
            offers_now="yes",
            condition=None,
            full_sentence=sentence,
            source_kind="text",
            ending="complete",
            not_terms=[
                "Watch a bowl take shape.",
                "Eight weeks of clay work start with one slow turn of the wheel.",
                "Explore classes",
            ],
            amounts=[dict(role="saving", quote="30%", evidence_id="body")],
        )
        path = self.home / "labels-reply.json"
        path.write_text(json.dumps(labels), encoding="utf8")
        return self.run_kit("save-labels", "--labels", path, "--assistant", "example")

    def offer(self):
        row = next(x for x in self.data()["ads"] if x["revision"] == "ad-004")
        return next(x for x in row["labels"] if x["key"] == "offer_type")

    def test_3_the_offer_of_a_video_seen_only_in_stills_waits_for_a_person(self):
        reply = self.video_offer("partial")
        self.assertFalse(self.offer()["commercially_supported"])
        row = next(x for x in reply["ask"] if "offer_type" in x["answer"])
        self.assertEqual(row["sentence"], "Up to 30% off eight weeks.")
        self.assertIn("whole video", row["why"])

    def test_3_a_person_can_confirm_the_offer_of_a_video(self):
        reply = self.video_offer("partial")
        run(next(x for x in reply["ask"] if "offer_type" in x["answer"])["if_yes"])
        self.assertTrue(self.offer()["commercially_supported"])


# 4. A still for a video


class Stills(pottery.Studio):
    def video_ad(self, *scenes):
        films.stand_in(self)
        films.video(self.ads / "media", "kiln-film", *scenes, ms=8000)

        def every(rows):
            for row in rows:
                if pottery.of(row, 4):
                    row["Files"] = "kiln-film.mp4"

        self.edit("ads.csv", every)
        self.load()
        self.run_kit("check-ad", "ad-004", "--in-order")
        data = self.data()
        ad = next(x for x in data["ads"] if x["revision"] == "ad-004")
        shown = []
        for name in ad.get("pics") or []:
            from base64 import b64decode
            from io import BytesIO

            raw = b64decode(data["pics"][name].split(",")[1])
            shown.append(Image.open(BytesIO(raw)).convert("L").getextrema()[1])
        return shown

    def test_4_a_black_start_is_not_the_picture_of_the_video(self):
        shown = self.video_ad([0, "black"], [1000, "black"], [2000, "kiln"])
        self.assertEqual(len(shown), 1)
        self.assertGreater(shown[0], 100, "the picture on the page is black")

    def test_4_a_video_black_for_three_seconds_gets_no_black_picture(self):
        shown = self.video_ad([0, "black"], [4000, "kiln"])
        self.assertTrue(all(light > 100 for light in shown), shown)

    def test_4_and_7_one_command_puts_every_video_on_the_sheets(self):
        films.stand_in(self)
        films.video(self.ads / "media", "second", [0, "glaze"], ms=8000)

        def every(rows):
            for row in rows:
                if pottery.of(row, 5):
                    row["Files"] = "second.mp4"

        self.edit("ads.csv", every)
        self.load()
        new = films.video(self.home, "fresh", [0, "lantern"], ms=5000)
        words = ("--headline", "Spin a pot", "--text", "none", "--permission", "yes")
        ident = self.run_kit("check-ad", new, *words)["ad"]
        sheets = self.run_kit("check-ad", ident, "--look-at-all")
        videos = lambda reply: [
            x["ad"] for x in reply["not_on_a_sheet"] if "video" in x["why"]
        ]
        self.assertEqual(len(videos(sheets)), 2)
        run(sheets["see_videos"])
        run(sheets["see_it"])
        again = self.run_kit("check-ad", ident, "--look-at-all")
        self.assertEqual(videos(again), [])
        self.assertGreaterEqual(again["pictures"], sheets["pictures"] + 2)
        self.assertTrue(all(x.endswith(".png") for x in again["new_picture"]))


# 5, 6 and 7: a new ad next to loaded ads


def photo(seed, size=(600, 750)):
    """A made-up picture with much in it, a different one for each seed."""
    some = Random(seed)
    image = Image.new("RGB", (30, 38))
    dots = [tuple(some.randrange(40, 220) for _ in range(3)) for _ in range(30 * 38)]
    image.putdata(dots)
    image = image.resize(size, Image.BICUBIC)
    pen = ImageDraw.Draw(image)
    for _ in range(60):
        x, y = some.randrange(size[0]), some.randrange(size[1])
        box = (x, y, x + some.randrange(15, 140), y + some.randrange(15, 140))
        color = tuple(some.randrange(256) for _ in range(3))
        (pen.ellipse if some.random() < 0.5 else pen.rectangle)(box, fill=color)
    return image


def panel(inner):
    """The same words panel under any picture."""
    image = inner.resize((600, 750)).copy()
    pen = ImageDraw.Draw(image)
    pen.rectangle((0, 520, 600, 750), fill=(20, 40, 30))
    for k in range(6):
        pen.rectangle((40 + k * 85, 600, 100 + k * 85, 660), fill=(250, 240, 210))
    return image


def logo(inner):
    image = inner.copy()
    pen = ImageDraw.Draw(image)
    pen.rectangle((20, 20, 200, 110), fill=(255, 255, 255))
    pen.ellipse((30, 30, 100, 100), fill=(0, 0, 0))
    pen.rectangle((110, 50, 190, 80), fill=(0, 0, 0))
    return image


class Reader:
    """What a made-up reader sends back about a new ad."""

    def look(self, names=(), same=(), ident="new-001"):
        """Save a look at all pictures that names these ads."""
        form = self.run_kit("check-ad", ident, "--look-at-all")
        path = self.home / "looked.json"

        def save(close, photo_of):
            row = lambda n: dict(n=n, detail="The same clay and shelf")
            reply = dict(form["write"], same_photo=photo_of, same_layout=[])
            reply["comes_close"] = [row(n) for n in close]
            path.write_text(json.dumps(reply), encoding="utf8")
            return self.run_kit("check-ad", ident, "--looked", path)

        wanted, numbers = {*names, *same}, {}
        for n in range(1, form["pictures"] + 1):
            if wanted <= set(numbers):
                break
            found = save([n], [])["found_by"]["comes_close"]
            if found:
                numbers.setdefault(found[0], n)
        again = [dict(n=numbers[a], detail="The same drawing") for a in same]
        return save([numbers[a] for a in names], again)

    def read(self, ad, ident="new-001"):
        """Another promise and another look, as a whole and in the opening."""
        self.whole(ident, ad, "different", "different")
        self.first(ident, ad, "different", "different")

    def now(self, ident="new-001"):
        return self.run_kit("check-ad", ident)

    def listed(self, reply):
        return [command.split()[-1] for command in reply.get("direct_review") or []]


class Account(Reader, draft_case.Draft):
    """A few ads without labels, each with a picture drawn here."""

    setUp = pottery.Studio.setUp

    def account(self, *pictures):
        shutil.rmtree(self.ads)
        numbers = range(1, len(pictures) + 1)
        rows = [row for n in numbers for row in made.days(n)]
        made.write(self.ads, [made.ad(n) for n in numbers], rows, pictures=False)
        (self.ads / "media").mkdir(exist_ok=True)
        for n, picture in zip(numbers, pictures):
            picture.save(self.ads / "media" / f"ad-{n}.png")
        self.load("2026-10-10")

    def check_new(self, *pictures, headline="Quiet Sundays at the wheel"):
        files = []
        for n, picture in enumerate(pictures):
            files.append(self.home / f"fresh-{len([*self.home.iterdir()])}-{n}.png")
            picture.save(files[-1])
        words = ("--headline", headline, "--text", "none", "--permission", "yes")
        return self.run_kit("check-ad", *files, *words)

    def hinted(self, reply):
        found = reply["found_by"]
        return [x for x in (found["maybe_photo"] or []) if x.startswith("ad-")]


class SamePhoto(Account):
    def copy_is_found(self, change):
        picture = photo("a")
        self.account(photo("b"), picture)
        reply = self.check_new(change(picture))
        self.assertEqual(self.hinted(reply), ["ad-002"])
        self.assertIsNone(reply["different"]["kind"], "a hint became an answer")
        self.assertIn("compare-ads new-001 ad-002", reply["run_next"])

    def test_5_a_cut_photo_is_named_and_is_no_answer(self):
        self.copy_is_found(lambda image: image.crop((60, 90, 480, 620)))

    def test_5_a_mirrored_photo_is_named(self):
        self.copy_is_found(ImageOps.mirror)

    def test_5_a_recolored_photo_is_named(self):
        self.copy_is_found(lambda image: Image.merge("RGB", image.split()[::-1]))

    def test_5_a_photo_above_a_panel_is_named(self):
        self.copy_is_found(panel)

    def test_5_a_photo_on_a_card_of_a_carousel_is_named(self):
        picture = photo("a")
        self.account(picture, photo("b"))
        reply = self.check_new(photo("c"), picture.crop((50, 60, 500, 640)))
        self.assertEqual(self.hinted(reply), ["ad-001"])

    def test_5_a_photo_at_the_start_of_a_new_video_is_named_once_it_has_stills(self):
        real = films.scene

        def scene(name, size=(432, 540)):
            return (
                photo(name[3:]).resize(size) if name[:3] == "ph-" else real(name, size)
            )

        patched = patch("films.scene", scene)
        patched.start()
        self.addCleanup(patched.stop)
        self.account(photo("b"), photo("c"))
        films.stand_in(self)
        video = films.video(self.home, "moving", [0, "ph-b"], ms=5000)
        words = ("--headline", "Moving", "--text", "none", "--permission", "yes")
        ident = self.run_kit("check-ad", video, *words)["ad"]
        self.run_kit("check-ad", ident, "--in-order")
        self.assertEqual(self.hinted(self.now(ident)), ["ad-001"])

    def test_5_the_same_panel_or_logo_on_other_photos_is_no_hint(self):
        self.account(logo(photo("a")), panel(photo("b")))
        for change, picture in ((logo, photo("c")), (panel, photo("d"))):
            with self.subTest(change.__name__):
                self.assertEqual(self.hinted(self.check_new(change(picture))), [])

    def test_5_plain_pictures_are_no_hint(self):
        self.account(Image.new("RGB", (600, 750), (240, 240, 240)), photo("a"))
        reply = self.check_new(Image.new("RGB", (600, 750), (250, 250, 250)))
        self.assertEqual(self.hinted(reply), [])

    def test_5_not_distinct_while_the_hinted_ad_is_unread_and_free_after_it(self):
        picture = photo("a")
        self.account(photo("b"), photo("c"), photo("d"), picture)
        self.check_new(ImageOps.mirror(picture))
        for ad in ("ad-001", "ad-002", "ad-003"):
            self.read(ad)
        waiting = self.now()
        self.assertIsNone(waiting["different"]["kind"])
        self.assertIn("ad-004", waiting["different"]["test"])
        self.read("ad-004")
        self.assertEqual(self.now()["different"]["kind"], DISTINCT)

    def test_5_and_6_two_readers_who_disagree_about_one_photo_leave_it_open(self):
        self.account(*(photo(x) for x in "bcde"))
        self.check_new(photo("new"))
        for ad in ("ad-001", "ad-002", "ad-003"):
            self.read(ad)
        self.look(["ad-004"], same=["ad-004"])
        self.read("ad-004")
        open_ = self.now()["different"]
        self.assertIsNone(open_["kind"])
        self.assertIn("don’t agree", open_["says"])
        form = ("different", "different")
        self.first("new-001", "ad-004", *form, *form)
        self.assertEqual(self.now()["different"]["kind"], DISTINCT)


class OnlyThatPair(Account):
    def setUp(self):
        super().setUp()
        self.account(*(photo(x) for x in "abcdef"))
        self.check_new(photo("new"))

    # Failed at first. Nothing had labels, one of six ads was read, and check-ad
    # answered “Distinct concept”. The guide asks for three read ads.
    def test_6_one_read_ad_is_not_enough_when_the_labels_are_open(self):
        self.read("ad-001")
        self.assertNotEqual(self.now()["different"]["kind"], DISTINCT)

    # Failed at first, the same with two of six ads read.
    def test_6_two_read_ads_are_not_enough_when_the_labels_are_open(self):
        self.read("ad-001")
        self.read("ad-002")
        self.assertNotEqual(self.now()["different"]["kind"], DISTINCT)

    def test_6_three_read_ads_can_make_it_distinct(self):
        for ad in ("ad-001", "ad-002", "ad-003"):
            self.read(ad)
        reply = self.now()["different"]
        self.assertEqual(reply["kind"], DISTINCT)
        self.assertIn("3 of your 6 ads", reply["read"])

    def test_6_a_close_variation_names_the_ad_it_is_about(self):
        self.whole("new-001", "ad-002", "same", "same")
        self.first("new-001", "ad-002", "similar", "similar")
        reply = self.now()["different"]
        self.assertEqual(reply["kind"], "close_variation")
        self.assertIn("Made-up ad 2", json.dumps(reply, ensure_ascii=False))

    def test_6_the_order_of_the_two_readings_of_a_pair_does_not_matter(self):
        self.first("new-001", "ad-002", "similar", "different")
        self.whole("new-001", "ad-002", "different", "same")
        early = self.now()["different"]
        self.assertEqual(early["kind"], "message_variation")
        self.check_new(photo("newer"), headline="Another evening with clay")
        self.whole("new-002", "ad-002", "different", "same")
        self.first("new-002", "ad-002", "similar", "different")
        self.assertEqual(self.now("new-002")["different"]["kind"], early["kind"])

    def test_6_a_close_ad_read_later_still_gives_the_answer_about_it(self):
        for ad in ("ad-001", "ad-002", "ad-003"):
            self.read(ad)
        self.whole("new-001", "ad-004", "same", "same")
        self.first("new-001", "ad-004", "similar", "similar")
        self.assertEqual(self.now()["different"]["kind"], "close_variation")

    def test_6_readings_of_one_new_ad_say_nothing_about_a_second(self):
        self.read("ad-001")
        second = self.check_new(photo("newer"), headline="Another evening with clay")
        self.assertIn("0 of your 6 ads", second["different"]["read"])
        self.assertIsNone(second["different"]["kind"])


class ClosestFirst(Reader, draft_case.Draft):
    """The labelled studio with new-001, a gift ad that nobody has read."""

    def named(self):
        listed = self.listed(self.now())
        others = [f"ad-{n:03d}" for n in (7, 8, 9, 10, 2, 5)]
        return [ad for ad in others if ad not in listed][:3]

    def test_7_naming_ads_gives_no_answer_by_itself(self):
        reply = self.look(self.named())
        self.assertIsNone(reply["different"]["kind"])
        self.assertIn("0 of your 12", reply["different"]["read"])

    def test_7_the_named_ads_are_next_and_run_next_does_that_step(self):
        named = self.named()
        reply = self.look(named)
        self.assertEqual(self.listed(reply)[:3], named)
        self.assertIn(named[0], reply["different"]["test"])
        self.assertTrue(reply["run_next"].endswith(f"compare-ads new-001 {named[0]}"))
        self.assertIn("code", run(reply["run_next"])["write"])

    def test_7_not_distinct_before_every_named_ad_is_read(self):
        listed = self.listed(self.now())
        named = self.named()
        self.look(named)
        for ad in [*listed, *named[:2]]:
            self.read(ad)
            with self.subTest(after=ad):
                self.assertNotEqual(self.now()["different"]["kind"], DISTINCT)
        self.read(named[2])
        self.assertEqual(self.now()["different"]["kind"], DISTINCT)

    def test_7_a_read_pair_leaves_the_list(self):
        named = self.named()
        self.look(named)
        self.read(named[0])
        reply = self.now()
        self.assertNotIn(named[0], self.listed(reply))
        self.assertTrue(reply["run_next"].endswith(named[1]), reply["run_next"])

    def test_7_after_the_whole_ads_run_next_asks_for_the_openings(self):
        named = self.named()[:1]
        self.look(named)
        self.whole("new-001", named[0], "different", "different")
        command = self.now()["run_next"]
        self.assertTrue(command.endswith(f"{named[0]} --opening-only"), command)
        self.assertIn("openings", run(command))

    def test_7_an_answer_from_an_older_form_without_the_list_still_counts(self):
        form = self.run_kit("check-ad", "new-001", "--look-at-all")
        reply = dict(form["write"], same_photo=[], same_layout=[])
        del reply["comes_close"]
        path = self.home / "older.json"
        path.write_text(json.dumps(reply), encoding="utf8")
        done = self.run_kit("check-ad", "new-001", "--looked", path)
        self.assertIn("pictures", done["different"]["looked"])

    def test_7_another_new_ad_can_be_named_and_removing_it_ends_the_wait(self):
        other = self.add(self.plain("other.png", (10, 90, 60)), "Clay for two")
        self.look([other])
        reply = self.now()
        self.assertIn(other, reply["different"]["test"])
        self.assertEqual(self.listed(reply)[0], other)
        self.run_kit("check-ad", "--remove", other)
        reply = self.now()
        self.assertNotIn(other, json.dumps(reply, ensure_ascii=False))

    def test_7_an_edited_named_ad_is_still_to_be_read(self):
        named = self.named()[:1]
        self.look(named)
        self.one_ad(int(named[0][-3:]), Headline="Other words for this one.")
        reply = self.now()
        self.assertIsNone(reply["different"]["kind"])
        self.assertIn(named[0], " ".join(self.listed(reply)))

    def test_7_a_named_ad_that_lost_its_picture_still_holds_up_the_answer(self):
        named = self.named()[:1]
        self.look(named)
        shown = self.run_kit("compare-ads", "new-001", named[0])["right"]
        digest = re.search(r"[0-9a-f]{64}", json.dumps(shown))[0]
        next((self.workspace / "ads/media").glob(digest + "*")).unlink()
        reply = self.now()
        self.assertIsNone(reply["different"]["kind"])
        self.assertIn("picture", reply["different"]["test"])
        self.assertIn(named[0], reply["different"]["test"])

    def test_7_four_named_ads_are_refused(self):
        form = self.run_kit("check-ad", "new-001", "--look-at-all")
        reply = dict(form["write"], same_photo=[], same_layout=[])
        reply["comes_close"] = [dict(n=n, detail="Close") for n in (1, 2, 3, 4)]
        path = self.home / "four.json"
        path.write_text(json.dumps(reply), encoding="utf8")
        with self.assertRaises(ValueError):
            self.run_kit("check-ad", "new-001", "--looked", path)

    def test_6_labels_that_are_unsure_wait_for_more_than_one_read_ad(self):
        labels = json.loads(json.dumps(answers.OF_GIFT))
        for axis in MIDDLE:
            labels["axes"][axis]["confidence"] = 0.5
        ident = self.add(self.plain("unsure.png", (20, 60, 90)))
        code = self.run_kit("check-ad", ident, "--to-label")["to_label"][0]["code"]
        row = dict(labels, segments=[dict(part=1, tags={})], code=code)
        path = self.home / "unsure.json"
        path.write_text(json.dumps({ident: row}), encoding="utf8")
        self.run_kit("check-ad", ident, "--labels", path, "--assistant", "example")
        self.read("ad-007", ident)
        self.assertNotEqual(self.now(ident)["different"]["kind"], DISTINCT)


# 8. Luck among many ads


class Luck(pottery.Studio):
    """Ads that spend the same. Results come by chance at the rate given for each."""

    def ask_about(self, rates, seed, question="stop"):
        some = Random(seed)
        shutil.rmtree(self.ads)
        numbers = range(1, len(rates) + 1)
        rows = []
        for n, rate in zip(numbers, rates):
            for row in made.days(n, 28, spend="20.00"):
                rows.append(row + [sum(some.random() < rate / 10 for _ in range(10))])
        made.write(self.ads, [made.ad(n) for n in numbers], rows, pictures=False)
        made.table(self.ads / "results.csv", [*made.RESULTS, BOOKED], rows)
        for n in numbers:
            made.picture(self.ads / "media" / f"ad-{n}.png", n)
        self.load("2026-10-30")
        return self.ask(question)

    def watch_only(self, question):
        reply = self.ask_about([1.0] * 30, 1, question)
        self.assertTrue(reply["ads"], "this made-up account lists one ad by luck")
        self.assertFalse(any(row["clear_among_all"] for row in reply["ads"]))
        self.assertIn("watch", reply["say"])
        self.assertIn("one of 30 ads", reply["say"])

    def test_8_a_lucky_ad_to_stop_is_only_to_watch(self):
        self.watch_only("stop")

    def test_8_a_lucky_ad_for_more_money_is_only_to_watch(self):
        self.watch_only("more")

    # Failed at first. The first sentence was “1 of 30 running ads costs more.”, and luck
    # only came in the fourth, after “Look at Made-up ad 4 first”.
    def test_8_luck_is_in_the_first_sentence_when_nothing_really_differs(self):
        said = self.ask_about([1.0] * 30, 1)["say"]
        self.assertIn("luck", said.split(". ")[0])

    def test_8_one_ad_that_really_costs_more_is_named_in_the_first_sentence(self):
        reply = self.ask_about([1.0] * 29 + [0.15], 7)
        first = reply["say"].split(". ")[0]
        self.assertIn("clearly costs more: Made-up ad 30", first)
        clear = [row["ad"] for row in reply["ads"] if row["clear_among_all"]]
        self.assertEqual(clear, ["ad-030"])

    def test_8_a_long_list_of_luck_says_that_none_stands_out(self):
        said = self.ask_about([1.0] * 60, 3)["say"]
        self.assertIn("none of these stands out", said)

    def test_8_three_equal_ads_name_none_to_stop(self):
        reply = self.ask_about([1.0] * 3, 5)
        self.assertEqual(reply["ads"], [])
        self.assertIn("No running ad clearly costs more", reply["say"])


if __name__ == "__main__":
    main()
