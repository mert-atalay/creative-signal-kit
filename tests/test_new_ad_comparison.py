"""What a comparison of a new ad says it checked, and what it leaves open.

All fictional. They use the
commands and the data of the page.
"""

import json
import re
import shlex
import shutil
from unittest.mock import patch

import ads_folder as made
import codes
import kit
from full_reading import looked_at, other_lines
from new_case import Base, scene
from PIL import Image, ImageDraw
from pottery import EXAMPLE, SAVED_AGAIN, film

HEAD = "Your first bowl starts on Friday."
FREE = "Your first class is free."
TEXT = f"{FREE} Bring an apron and an old shirt."
OTHER_HEAD = "Glaze the mug you made last week."
OTHER_TEXT = "Forty colours stand on the wall. Dip, wipe the foot and wait."
BUTTON = "See the classes"
UNDECIDED = ("One step left", "Not clear yet")
CODE = re.compile(r"\b(?=[0-9a-f]*\d)[0-9a-f]{8,}\b")  # A revision or content code.
SPEND = "31.07"  # A canary: 7 days of it are 217.49.


def card(title, line, *, photo="bowl", size=(600, 600), turned=False):
    """An ad with a title band, a picture and a button. `turned` has them elsewhere."""
    wide, high = size
    image = Image.new("RGB", size, "#F3E9D6")
    draw, hue = ImageDraw.Draw(image), "#224466"
    if photo == "hill":
        draw.rectangle((0, 150, wide, high), fill="#0F7A5A")
        draw.polygon([(0, 440), (300, 170), (600, 440)], fill="#E9F04A")
    top = high - 150 if turned else 0
    draw.rectangle((0, top, wide, top + 150), fill=hue)
    draw.text((40, top + 20), title, fill="#FFFFFF", font_size=44)
    draw.text((40, top + 90), line, fill="#FFD27A", font_size=28)
    y = 40 if turned else 190
    if photo == "bowl":
        draw.ellipse((150, y, 450, y + 260), fill="#B5533C")
        draw.ellipse((220, y + 20, 380, y + 80), fill="#5A2A1E")
    elif photo == "mug":
        draw.rectangle((200, y, 400, y + 260), fill="#B5533C")
        draw.rectangle((400, y + 60, 460, y + 180), fill="#5A2A1E")
    y = 330 if turned else high - 120
    draw.rounded_rectangle((360, y, 560, y + 70), 18, fill=hue)
    draw.text((385, y + 18), "Book now", fill="#FFFFFF", font_size=30)
    draw.text((40, y + 18), "Kiln Leaf", fill=hue, font_size=32)
    return image


TITLE = ("Your first bowl", "Two hours, one wheel")
BOWL = card(*TITLE)
MUG = card("Glaze it yourself", "Forty colours to try", photo="mug")  # The same design.
HILL = card(*TITLE, photo="hill")  # Only the layout of the words comes back.
TURNED = card(*TITLE, photo="hill", turned=True)  # Nothing in common.
CLIP = EXAMPLE / "my-ads/media/wheel.mp4"


def ending(picture):
    return ".png" if isinstance(picture, Image.Image) else picture.suffix


class Pair(Base):
    """One loaded ad, or more, and one new ad next to it."""

    def setUp(self):
        super().setUp()
        if not shutil.which("ffprobe"):
            reader = patch("src.creative_signal.ad_store.mp4", film)
            reader.start()
            self.addCleanup(reader.stop)

    # What ran

    def row(self, n=1, headline=HEAD, text=TEXT, button=BUTTON, **more):
        words = {"Post text": text, "Button": button}
        return made.ad(n, Headline=headline, **words, **more)

    def ran(self, *rows, on=None, **files):
        """Load these ads. `files` are pictures or paths, by the name of the file."""
        rows = rows or (self.row(),)
        numbers = [int(row["Ad ID"][-3:]) for row in rows]
        days = [
            day for n in dict.fromkeys(numbers) for day in made.days(n, spend=SPEND)
        ]
        made.write(self.ads, rows, days, pictures=False)
        for name, picture in files.items():
            name = name.replace("_", ".")
            self.save(picture, self.ads / "media" / name)
        self.confirm(*(("--read-on", on) if on else ()))

    def save(self, picture, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(picture, Image.Image):
            picture.save(path)
        else:
            shutil.copyfile(picture, path)
        return path

    # The new one

    def draft(self, *shown, headline=HEAD, text=TEXT, button=BUTTON, more=()):
        """Check a new ad, as its own command."""
        self.made = getattr(self, "made", 0) + 1
        paths = [
            self.save(one, self.home / f"new-{self.made}-{n}{ending(one)}")
            for n, one in enumerate(shown, 1)
        ]
        words = ("--headline", headline, "--text", text, "--button", button)
        return self.checked(*paths, *words, "--permission", "yes", *more)

    def checked(self, *words):
        """What the command says. The page has to say the same."""
        result = self.run_kit("check-ad", *words)
        page = next(ad for ad in self.fresh_data() if ad["id"] == result["ad"])
        self.assertEqual(page["title"], result["answer"])
        self.assertEqual(page["decision"], result["decision"])
        self.assertEqual(page["compared"], result["compared"])
        if "to_label" not in result:
            self.assertEqual(page["comparisons"], result["comparisons"])
        return result

    def fresh_data(self):
        return self.data()["fresh"]

    # Labels

    def tags(
        self, headline=HEAD, text=TEXT, button=BUTTON, parts=1, offer=None, **axes
    ):
        """The whole answer for one ad. Every note quotes a whole field."""
        seen = [
            dict(id="head", source="headline", note=f"“{headline}”"),
            dict(id="post", source="primary", note=f"“{text}”"),
            dict(id="push", source="platform_cta", note=f"“{button}”"),
        ] + [
            dict(
                id=f"look{n}",
                source="pixels",
                part=n,
                box=[0, 0, 1, 1],
                note="All of it",
            )
            for n in range(1, parts + 1)
        ]
        some = self.axes(**axes)
        for tag in some.values():
            tag["evidence_ids"] = ["head", "post", "look1"]
        if offer:
            every = [one["id"] for one in seen]
            some["offer_type"] = dict(confidence=0.9, evidence_ids=every) | offer
        segments = [dict(part=n, tags={}) for n in range(1, parts + 1)]
        return dict(evidence=seen, axes=some, segments=segments)

    def label(self, name, **about):
        """Save labels for a loaded ad or for the new one."""
        path = codes.add(
            self.workspace, self.home / "labels.json", {name: self.tags(**about)}
        )
        given = ("--labels", path, "--assistant", "me")
        if name.startswith("new-"):
            return self.checked(name, *given)
        self.run_kit("save-labels", "--with", "assistant")
        return self.run_kit("save-labels", "--replace", *given)

    # What a comparison says

    def pair(self, result, ad="ad-001"):
        found = [row for row in result["comparisons"] if row["ad"] == ad]
        self.assertEqual(len(found), 1, [row["ad"] for row in result["comparisons"]])
        return found[0]

    def look(self, result, ad="ad-001"):
        """The facts about the picture. Both places have to say the same."""
        look = next(r for r in self.pair(result, ad)["rows"] if r["about"] == "Look")
        self.assertIsNotNone(result["decision"])
        check = next(c for c in result["decision"]["checks"] if c["about"] == "Picture")
        for row in (look, check):
            self.assertIn(row.get("artwork"), ("same", "near", "new", "unknown"))
            self.assertIn(
                row.get("resemblance"), ("same", "alike", "layout", "other", "unknown")
            )
        facts = lambda row: (row["artwork"], row["resemblance"], row["says"])
        self.assertEqual(facts(look), facts(check))
        return facts(look)

    def layout(self, result, ad="ad-001"):
        found = self.pair(result, ad).get("layout")
        self.assertIsInstance(found, dict)
        return self.sound(found)

    def sound(self, found):
        self.assertIn(found.get("state"), ("match", "no_match", "not_checked"))
        if found["state"] == "not_checked":
            self.assertTrue(found.get("reason"), "A skipped check needs its reason")
        return found


def as_test(result):
    checks = {c["about"]: c["says"] for c in result["decision"]["checks"]}
    return checks["As a test"]


NEW_ONE = r"(?i)\b(new|another|different|other|changed|replaced)\b"
DESIGN = r"(?i)\b(design|layout|template|composition)\b"


class Artwork(Pair):
    """If it is the same artwork, and how much the design looks alike: two facts."""

    def beside(self, mine, theirs=BOWL, **words):
        """Both ads have clear labels for one message, so each pair gets an answer."""
        self.ran(**{"ad-1_png": theirs})
        self.label("ad-001")
        self.draft(mine, **words)
        self.result = self.label("new-001", **words)
        return self.look(self.result)

    def test_the_identical_file(self):
        artwork, resemblance, _ = self.beside(BOWL)
        self.assertEqual((artwork, resemblance), ("same", "same"))

    def test_the_same_picture_saved_again(self):
        """Smaller and as a JPEG, as Meta gives it back."""
        path = self.home / "again.jpg"
        BOWL.resize((540, 540)).save(path, quality=80)
        artwork, resemblance, _ = self.beside(path)
        self.assertEqual((artwork, resemblance), ("same", "same"))

    def test_a_sign_on_the_same_picture(self):
        mine = BOWL.copy()
        ImageDraw.Draw(mine).rectangle((40, 200, 130, 240), fill="#2F6BFF")
        artwork, resemblance, _ = self.beside(mine)
        self.assertEqual(artwork, "near")
        self.assertIn(resemblance, ("same", "alike"))

    def test_another_photo_in_the_same_design(self):
        artwork, resemblance, says = self.beside(MUG)
        self.assertEqual((artwork, resemblance), ("new", "alike"))
        self.assertRegex(says, NEW_ONE)
        self.assertRegex(says, DESIGN)

    def test_another_picture_in_the_same_layout(self):
        artwork, resemblance, says = self.beside(HILL)
        self.assertEqual((artwork, resemblance), ("new", "layout"))
        self.assertRegex(says, NEW_ONE)
        self.assertRegex(says, DESIGN)

    def test_a_picture_with_nothing_in_common(self):
        artwork, resemblance, says = self.beside(TURNED)
        self.assertEqual((artwork, resemblance), ("new", "other"))
        self.assertNotRegex(says, r"(?i)alike|template|same (design|layout)")

    def test_only_another_headline(self):
        artwork, resemblance, _ = self.beside(BOWL, headline="Come on Friday.")
        self.assertEqual((artwork, resemblance), ("same", "same"))
        words = self.result["decision"]["checks"][1]
        self.assertEqual((words["about"], words["state"]), ("Words", "new"))

    def test_another_photo_and_another_headline(self):
        artwork, resemblance, _ = self.beside(MUG, headline="Come on Friday.")
        self.assertEqual((artwork, resemblance), ("new", "alike"))
        words = self.result["decision"]["checks"][1]
        self.assertEqual((words["about"], words["state"]), ("Words", "new"))
        self.assertNotIn("only that differs", as_test(self.result))

    def test_the_same_picture_in_another_shape(self):
        """Nobody can tell if somebody changed it. Both places have to say that."""
        artwork, resemblance, _ = self.beside(card(*TITLE, size=(600, 1066)))
        self.assertNotIn(artwork, ("same", "new"))
        self.assertNotEqual(resemblance, "other")

    def test_a_video_next_to_a_picture(self):
        """These need no labels. The words are the same, and so is the button."""
        self.ran(**{"ad-1_png": BOWL})
        self.label("ad-001")
        self.draft(CLIP, more=("--testing", "picture"))
        path = self.home / "labels.json"
        answer = self.tags()
        answer["evidence"][-1] |= dict(start_ms=0, end_ms=12000)
        answer["segments"] = [dict(part=1, tags={}, start_ms=0, end_ms=12000)]
        codes.add(self.workspace, path, {"new-001": answer})
        result = self.checked("new-001", "--labels", path, "--assistant", "me")
        artwork, resemblance, _ = self.look(result)
        self.assertEqual(artwork, "new")
        self.assertNotIn(resemblance, ("same", "alike", "layout"))

    def test_one_card_that_ran_alone(self):
        self.ran(**{"ad-1_png": BOWL})
        self.look(self.draft(HILL, BOWL))

    def test_without_any_label_both_places_agree_too(self):
        self.ran(**{"ad-1_png": BOWL})
        artwork, resemblance, _ = self.look(self.draft(MUG))
        self.assertEqual((artwork, resemblance), ("new", "alike"))


class Layout(Pair):
    """The check for a repeated layout: found, not found, or not done and why."""

    def review(self, left="new-001", right="ad-001"):
        """A second look at the pair, by someone who decides nothing."""
        job = self.run_kit("compare-ads", left, right)
        reply = dict(
            code=job["code"], promise="unclear", template="unclear", why="Open"
        )
        for side in ("left", "right"):
            reply[side] = dict(field="headline", quote=job[side]["headline"])
        path = self.home / "review.json"
        path.write_text(json.dumps(reply), encoding="utf8")
        return self.run_kit("compare-ads", left, right, "--review", path)

    def both(self, state, *mine, files, why="", labels=True, row=None):
        """The new-ad check and the review of the pair give one answer."""
        self.ran(row or self.row(), **files)
        n = len((row or self.row())["Files"].split("|"))
        if labels:
            self.label("ad-001", parts=n)
        result = self.draft(*mine)
        if labels:
            result = self.label("new-001", parts=len(mine))
        found = self.layout(result)
        self.assertEqual(found["state"], state, found)
        if why:
            self.assertRegex(found["reason"], why)
        flag = {"match": True, "no_match": False, "not_checked": None}[state]
        for left, right in (("new-001", "ad-001"), ("ad-001", "new-001")):
            review = self.review(left, right)
            self.assertIn("shared_layout_detected", review)
            self.assertIs(review["shared_layout_detected"], flag)
            self.assertEqual(self.sound(review.get("layout_check") or {}), found)

    def test_a_layout_that_comes_back(self):
        self.both("match", HILL, files={"ad-1_png": BOWL})

    def test_it_also_runs_if_the_pictures_look_alike(self):
        self.both("match", MUG, files={"ad-1_png": BOWL})

    def test_it_also_runs_for_the_same_file(self):
        self.both("match", BOWL, files={"ad-1_png": BOWL})

    def test_another_layout(self):
        self.both("no_match", TURNED, files={"ad-1_png": BOWL})

    def test_a_carousel_with_the_same_number_of_cards(self):
        row = self.row(Files="a.png|b.png")
        self.both("match", MUG, BOWL, files=dict(a_png=BOWL, b_png=HILL), row=row)

    def test_one_file_without_any_layout_is_never_a_difference(self):
        """A drawing without words has nothing to compare. It isn't another layout."""
        door = scene(self.home / "door.png", "door")
        self.ran(**{"ad-1_png": door})
        result = self.draft(door)
        self.assertNotEqual(self.layout(result)["state"], "no_match")
        self.assertIsNot(self.review()["shared_layout_detected"], False)

    def test_another_number_of_cards(self):
        why = r"(?i)card|number|count"
        with self.subTest("the new one has more"):
            self.both("not_checked", HILL, BOWL, files={"ad-1_png": BOWL}, why=why)
        with self.subTest("the new one has fewer"):
            self.setUp()
            row, files = self.row(Files="a.png|b.png"), dict(a_png=BOWL, b_png=HILL)
            self.both("not_checked", BOWL, files=files, why=why, row=row)

    def test_another_shape(self):
        for photo in ("bowl", "hill"):
            with self.subTest(photo):
                self.setUp()
                tall = card(*TITLE, photo=photo, size=(600, 1066))
                why = r"(?i)shape|size|format"
                self.both("not_checked", tall, files={"ad-1_png": BOWL}, why=why)

    def video(self, mine):
        """The same words, so this needs no labels."""
        row = self.row(Files="ad-1.mp4")
        more = dict(files={"ad-1_mp4": CLIP}, why="(?i)video", labels=False, row=row)
        self.both("not_checked", mine, **more)

    def test_the_same_video(self):
        self.video(CLIP)

    def test_another_video(self):
        again = self.home / "again.mp4"
        again.write_bytes(CLIP.read_bytes() + SAVED_AGAIN)
        self.ran(self.row(Files="ad-1.mp4"), **{"ad-1_mp4": CLIP})
        self.draft(again)
        review = self.review()
        self.assertIsNone(review["shared_layout_detected"])
        found = self.sound(review.get("layout_check") or {})
        self.assertEqual(found["state"], "not_checked")
        self.assertRegex(found["reason"], "(?i)video")

    def test_a_picture_next_to_a_video(self):
        self.ran(self.row(Files="ad-1.mp4"), **{"ad-1_mp4": CLIP})
        self.draft(BOWL)
        review = self.review()
        self.assertIsNone(review["shared_layout_detected"])
        self.assertRegex(
            (review.get("layout_check") or {}).get("reason", ""), "(?i)video"
        )

    def test_a_missing_file(self):
        """The ad had two cards, and nobody saved the second one."""
        self.ran(self.row(Files="a.png|never.png"), a_png=BOWL)
        found = self.layout(self.draft(BOWL, HILL))
        self.assertEqual(found["state"], "not_checked")
        self.assertRegex(found["reason"], r"(?i)file|missing")
        with self.assertRaisesRegex(ValueError, "missing"):
            self.run_kit("compare-ads", "new-001", "ad-001")

    def test_nothing_skipped_is_ever_false(self):
        """The old field stays for whoever reads it, and it can say nothing."""
        self.ran(self.row(Files="a.png|b.png"), a_png=BOWL, b_png=HILL)
        self.draft(BOWL)
        self.assertIsNone(self.review()["shared_layout_detected"])


class OldReplies(Pair):
    """A reply is about the two ads as they were. It never fits a later one."""

    def setUp(self):
        super().setUp()
        self.ran(**{"ad-1_png": BOWL})
        self.draft(HILL)
        self.pair_ = ("compare-ads", "new-001", "ad-001")
        job = self.run_kit(*self.pair_)
        reply = dict(code=job["code"], promise="same", template="same", why="As before")
        for side in ("left", "right"):
            reply[side] = dict(field="text", quote=FREE)
        self.reply = self.home / "reply.json"
        self.reply.write_text(json.dumps(reply), encoding="utf8")

    def refused(self, *pair):
        with self.assertRaisesRegex(ValueError, "(?i)changed|again"):
            self.run_kit(*(pair or self.pair_), "--review", self.reply)

    def test_control_it_counts_for_the_same_pair(self):
        for _ in range(2):
            result = self.run_kit(*self.pair_, "--review", self.reply)
            self.assertEqual(result["assessment"]["promise"], "same")
            self.assertFalse(result["saved"])

    def test_control_labels_and_the_plan_of_a_test_change_nothing(self):
        self.label("new-001")
        self.run_kit("check-ad", "new-001", "--testing", "picture")
        self.run_kit(*self.pair_, "--review", self.reply)

    def test_every_change_of_the_new_ad(self):
        for change in (
            ("--headline", "Your first bowl starts on Sunday."),
            ("--text", TEXT + " Then have tea."),
            ("--button", "Book now"),
        ):
            with self.subTest(change[0]):
                self.setUp()
                self.run_kit("check-ad", "new-001", *change)
                self.refused()

    def test_another_picture_in_the_new_ad(self):
        path = self.save(MUG, self.home / "swap.png")
        self.run_kit("check-ad", "new-001", path, "--permission", "yes")
        self.refused()

    def test_a_change_of_the_ad_that_ran(self):
        """Its text still has the quote."""
        row = ["ad-001", 1, TEXT + " Then have tea."]
        made.table(self.ads / "to-fix.csv", ["Ad", "Version", "Post text"], [row])
        self.confirm()
        text = json.dumps(self.run_kit("compare-ads", "new-001", "ad-001")["right"])
        self.assertIn("Then have tea", text)
        self.refused()

    def test_the_same_two_the_other_way_round(self):
        self.refused("compare-ads", "ad-001", "new-001")


class Coverage(Pair):
    """A match of files or words is an answer. It isn't a check of the message."""

    def counts(self, result):
        """The numbers of every kind, after what has to fit together."""
        compared, one = result["compared"], {}
        for kind in ("message", "offer"):
            self.assertIn(kind, compared)
            one[kind] = (compared[kind]["checked"], compared[kind]["not_checked"])
            checked, open_ = one[kind]
            self.assertEqual(checked + len(open_), compared["loaded"], kind)
            self.assertEqual(len(set(open_)), len(open_))
        self.assertEqual(
            sorted(result["missing"]["message_of"]), sorted(one["message"][1])
        )
        for pair in result["comparisons"]:
            if pair["scope"] == "Draft":
                continue
            settled = pair["message"] in ("same", "new")
            self.assertEqual(settled, pair["title"] not in one["message"][1])
            offer = next(r for r in pair["rows"] if r["about"] == "Offer")
            if offer["state"] in ("same", "new"):
                self.assertNotIn(pair["title"], one["offer"][1])
        if not one["message"][1]:
            self.assertFalse(result.get("to_compare_message"))
        return one

    ONE = (0, ["Made-up ad 1"])
    ALL = (1, [])
    OFFER = dict(
        value="trial",
        offers_now="yes",
        amounts=[],
        condition=None,
        full_sentence=FREE,
        source_kind="text",
        evidence_ids=["post"],
    )
    NONE = dict(value="none")


class Words(Coverage):
    """Nearly or exactly the same words, with labels on no side, one side or both."""

    NEAR = TEXT.replace("an old shirt", "a towel")

    def setUp(self):
        super().setUp()
        self.ran(**{"ad-1_png": BOWL})

    def unsettled(self, result, words=1):
        counts = self.counts(result)
        self.assertEqual(counts["message"], self.ONE)
        self.assertNotIn(result["answer"], UNDECIDED)
        # The quick answer about files and words stays.
        self.assertEqual(result["compared"]["checked"], words)
        self.assertEqual(self.pair(result)["message"], "unknown")
        self.assertTrue(result["direct_review"])
        self.assertTrue(result.get("to_compare_message"))
        return counts

    def test_labels_on_neither_side(self):
        for kind, text in (("identical", TEXT), ("near", self.NEAR)):
            with self.subTest(kind):
                result = self.draft(BOWL, text=text)
                counts = self.unsettled(result)
                self.assertEqual(counts["offer"], self.ONE)
                self.assertRegex(result["answer"], "(?i)almost the same|nearly|same")

    def test_labels_on_the_ad_that_ran_only(self):
        self.label("ad-001", offer=self.OFFER)
        for kind, text in (("identical", TEXT), ("near", self.NEAR)):
            with self.subTest(kind):
                counts = self.unsettled(self.draft(BOWL, text=text))
                self.assertEqual(counts["offer"], self.ONE)

    def test_labels_on_the_new_ad_only(self):
        for n, text in enumerate((TEXT, self.NEAR), 1):
            with self.subTest(text):
                self.draft(BOWL, text=text)
                result = self.label(f"new-{n:03d}", text=text, offer=self.OFFER)
                counts = self.unsettled(result)
                self.assertEqual(counts["offer"], self.ONE)

    def test_labels_on_both_sides(self):
        self.label("ad-001", offer=self.OFFER)
        for n, text in enumerate((TEXT, self.NEAR), 1):
            with self.subTest(text):
                self.draft(BOWL, text=text)
                result = self.label(f"new-{n:03d}", text=text, offer=self.OFFER)
                counts = self.counts(result)
                self.assertEqual(counts, dict(message=self.ALL, offer=self.ALL))
                self.assertEqual(self.pair(result)["message"], "same")
                offer = self.pair(result)["rows"][1]
                self.assertEqual((offer["about"], offer["state"]), ("Offer", "same"))

    def test_the_message_is_known_but_not_the_offer(self):
        """Two facts. One of them never answers for the other."""
        self.label("ad-001")
        self.draft(BOWL)
        counts = self.counts(self.label("new-001", offer=self.OFFER))
        self.assertEqual(counts, dict(message=self.ALL, offer=self.ONE))

    def test_labels_that_do_not_settle_it(self):
        """Everything but the customer question is clear."""
        self.label("ad-001", need=None)
        self.draft(BOWL)
        self.unsettled(self.label("new-001"))

    def test_labels_that_contradict_the_same_ad(self):
        """The same picture and the same words can't have two messages."""
        self.label("ad-001", need="first_visit", angle="how_it_works")
        self.draft(BOWL)
        self.unsettled(self.label("new-001"))


class Different(Coverage):
    def test_another_message_is_settled_too(self):
        """Control: checked means that somebody can tell, not that it is the same."""
        words = dict(headline=OTHER_HEAD, text=OTHER_TEXT)
        self.ran(**{"ad-1_png": BOWL})
        self.label("ad-001", offer=self.OFFER)
        self.draft(TURNED, **words)
        more = dict(need="first_visit", angle="how_it_works", offer=self.NONE)
        counts = self.counts(self.label("new-001", **words, **more))
        self.assertEqual(counts, dict(message=self.ALL, offer=self.ALL))

    def test_without_an_answer_it_still_asks_for_labels_first(self):
        """Control: other words and another picture need labels before anything else."""
        self.ran(**{"ad-1_png": BOWL})
        self.label("ad-001")
        result = self.draft(TURNED, headline=OTHER_HEAD, text=OTHER_TEXT)
        self.assertIn(result["answer"], UNDECIDED)
        self.assertEqual([one["ad"] for one in result["to_label"]], ["new-001"])
        self.assertEqual(result["comparisons"], [])
        self.assertEqual(self.counts(result)["message"], self.ONE)

    def test_other_terms_on_the_same_picture(self):
        """The change is the offer. No match of the file may hide that."""
        paid = "Your first class is $5."
        other = TEXT.replace(FREE, paid)
        self.ran(**{"ad-1_png": BOWL})
        result = self.draft(BOWL, text=other)
        self.assertEqual(self.counts(result), dict(message=self.ONE, offer=self.ONE))
        self.assertIn("free", result["answer"])
        self.assertIn("$5", result["answer"])
        self.assertEqual(self.look(result)[0], "same")
        self.assertEqual(result["decision"]["checks"][1]["state"], "new")
        self.label("ad-001", offer=self.OFFER)
        tag = dict(
            self.OFFER,
            value="price_reduction",
            full_sentence=paid,
            amounts=[dict(role="price", quote="$5", evidence_id="post")],
        )
        result = self.label("new-001", text=other, offer=tag)
        self.assertEqual(self.counts(result), dict(message=self.ALL, offer=self.ALL))
        self.assertEqual(self.pair(result)["rows"][1]["state"], "new")
        self.assertIn("$5", result["answer"])

    def test_every_ad_is_counted_on_its_own(self):
        """One the kit can settle, one with the same words, and one nobody labelled."""
        rows = [
            self.row(1),
            self.row(2, headline=OTHER_HEAD, text=OTHER_TEXT),
            self.row(3, headline="Wedge the clay first.", text="Then slap it down."),
        ]
        files = {"ad-1_png": BOWL, "ad-2_png": TURNED}
        files["ad-3_png"] = scene(self.home / "rings.png", "rings")
        self.ran(*rows, **files)
        other = dict(headline=OTHER_HEAD, text=OTHER_TEXT, need="first_visit")
        self.label("ad-002", **other, angle="how_it_works", offer=self.NONE)
        self.draft(BOWL)
        result = self.label("new-001", offer=self.OFFER)
        counts = self.counts(result)
        two = (1, ["Made-up ad 1", "Made-up ad 3"])
        self.assertEqual(counts, dict(message=two, offer=two))
        # Files and words settle the first one, but nothing settles the third.
        self.assertEqual(result["compared"]["checked"], 2)
        self.assertEqual(result["compared"]["not_checked"], ["Made-up ad 3"])


class Commands(Coverage):
    """What to do about an unknown message, for someone without any inside knowledge."""

    def setUp(self):
        super().setUp()
        self.ran(**{"ad-1_png": BOWL})

    def run_line(self, line):
        """Run a command as it is written there."""
        return kit.execute(kit.parser().parse_args(self.words(line)))

    def words(self, line):
        words = shlex.split(line)
        self.assertTrue(any(word.endswith("kit.py") for word in words), line)
        at = next(n for n, word in enumerate(words) if word.endswith("kit.py"))
        return words[at + 1 :]

    def lists(self, result):
        """Follow every command. Gives what each of them lists, by the name of the ad."""
        way, found = result.get("to_compare_message"), {}
        self.assertTrue(way, "An unknown message has no way out")
        self.assertTrue(way["why"].strip())
        self.assertTrue(way["commands"])
        for said in (way["why"], *way["commands"]):
            said = said.replace(str(self.workspace), "")
            self.assertNotRegex(said, CODE)
            self.assertNotRegex(said, "(?i)revision|sha256|to_compare")
        for line in way["commands"]:
            with self.subTest(line.replace(str(self.workspace), "…")):
                words = self.words(line)
                kit.parser().parse_args(words)  # Also one with FILE in it is real.
                if any(re.fullmatch(r"[A-Z]{3,}(_[A-Z]+)*|…", word) for word in words):
                    continue
                answer = self.run_line(line)
                if answer.get("step") == "choose":  # Who labels. A person says it once.
                    self.run_kit("save-labels", "--with", "assistant")
                    answer = self.run_line(line)
                self.assertTrue(answer.get("to_label"), "This lists nothing to label")
                found |= {one["ad"]: one for one in answer["to_label"]}
                self.no_results(answer)
        return found

    def no_results(self, answer):
        """How an ad did could sway whoever labels it."""
        text = json.dumps(answer)
        for number in (SPEND, "217.49"):
            self.assertNotIn(number, text)
        for row in answer.get("closest", ()):
            self.assertFalse(
                {"spend", "results", "each", "status", "cost_per_result"} & row.keys()
            )

    def test_neither_side_has_labels(self):
        found = self.lists(self.draft(BOWL))
        self.assertEqual(set(found), {"ad-001", "new-001"})

    def test_it_is_direct_once_somebody_chose_who_labels(self):
        self.run_kit("save-labels", "--with", "assistant")
        way = self.draft(BOWL).get("to_compare_message")
        self.assertTrue(way, "An unknown message has no way out")
        for line in way["commands"]:
            self.assertTrue(self.run_line(line).get("to_label"), line)

    def test_only_the_side_without_labels_is_listed(self):
        self.label("ad-001")
        self.assertEqual(set(self.lists(self.draft(BOWL))), {"new-001"})

    def test_only_the_ad_that_ran_is_listed(self):
        self.draft(BOWL)
        self.assertIn("ad-001", self.lists(self.label("new-001")))

    def test_labels_that_leave_the_question_open(self):
        """An ad with labels can need new ones too."""
        with self.subTest("the ad that ran"):
            self.label("ad-001", need=None)
            self.draft(BOWL)
            self.assertIn("ad-001", self.lists(self.label("new-001")))
        with self.subTest("the new ad"):
            self.setUp()
            self.label("ad-001")
            self.draft(BOWL)
            self.assertIn("new-001", self.lists(self.label("new-001", need=None)))

    def test_the_commands_alone_settle_the_message(self):
        """Only with what the lists give: the names, the codes and the choices."""
        result = self.draft(BOWL)
        for name, one in self.lists(result).items():
            labels = self.home / f"{name}.json"
            copy = (one["headline"], one["primary"], one["cta"])
            answer = self.tags(*copy, offer=self.OFFER)
            answer["inspection"] = looked_at([dict(media="image")])
            answer["axes"]["offer_type"]["not_terms"] = other_lines(self.OFFER, copy)
            labels.write_text(json.dumps({name: answer | dict(code=one["code"])}))
            given = ("--labels", labels, "--assistant", "me")
            new = name.startswith("new-")
            self.run_kit(*(["check-ad", name] if new else ["save-labels"]), *given)
        after = self.checked("new-001")
        counts = self.counts(after)
        self.assertEqual(counts, dict(message=self.ALL, offer=self.ALL))
        self.assertEqual(self.pair(after)["message"], "same")

    def test_the_list_of_a_new_ad_with_an_answer(self):
        self.draft(BOWL)
        try:
            found = self.run_kit("check-ad", "new-001", "--to-label")
        except SystemExit:
            self.fail("check-ad doesn’t know --to-label")
        (one,) = found["to_label"]
        self.assertEqual(one["ad"], "new-001")
        self.assertEqual((one["headline"], one["primary"]), (HEAD, TEXT))
        self.assertTrue(one["code"] and one["files"])
        for key in ("choices", "sources", "proof", "write"):
            self.assertTrue(found.get(key), key)
        self.no_results(found)
        # Asking for the list changes no answer.
        self.assertEqual(self.checked("new-001")["answer"], "Almost the same ad")

    def test_no_list_opens_a_picture_that_nobody_may_use(self):
        path = self.save(BOWL, self.home / "not-ours.png")
        words = ("--headline", HEAD, "--text", TEXT, "--button", BUTTON)
        for n, said in enumerate((("--permission", "no"), ()), 1):
            with self.subTest(said):
                self.run_kit("check-ad", path, *words, *said)
                try:
                    found = self.run_kit("check-ad", f"new-{n:03d}", "--to-label")
                except SystemExit:
                    self.fail("check-ad doesn’t know --to-label")
                except ValueError as refusal:
                    self.assertRegex(str(refusal), "(?i)permission|rights|may use")
                else:
                    self.assertFalse(found.get("to_label"))


class IntendedTests(Coverage):
    """A test of one thing stays a good plan, with labels or without."""

    def setUp(self):
        super().setUp()
        self.ran(**{"ad-1_png": BOWL})

    def test_a_new_picture_file_can_contain_several_changes(self):
        for name, picture in (("alike", MUG), ("layout", HILL), ("other", TURNED)):
            with self.subTest(name):
                self.setUp()
                result = self.draft(picture, more=("--testing", "picture"))
                self.assertEqual(
                    result["answer"],
                    "The picture file differs from “Made-up ad 1”. Check the artwork",
                )
                self.assertIn("A single change isn’t verified", as_test(result))
                self.assertIn("Check both pictures", result["decision"]["next"])
                self.assertEqual(self.look(result)[0], "new")
                self.assertEqual(self.counts(result)["message"], self.ONE)

    def test_only_the_headline_is_new(self):
        head = "Your first bowl can start on Friday."
        result = self.draft(BOWL, headline=head, more=("--testing", "headline"))
        self.assertIn("A test of the headline", result["answer"])
        self.assertEqual(
            as_test(result), "You test the headline, and only that differs."
        )
        self.assertEqual(self.look(result)[:2], ("same", "same"))
        self.assertEqual(self.counts(result)["message"], self.ONE)

    def test_matching_labels_do_not_certify_a_picture_test(self):
        self.label("ad-001", offer=self.OFFER)
        self.draft(HILL, more=("--testing", "picture"))
        result = self.label("new-001", offer=self.OFFER)
        self.assertIn("Check the artwork", result["answer"])
        self.assertIn("A single change isn’t verified", as_test(result))
        self.assertEqual(self.look(result)[:2], ("new", "layout"))
        self.assertEqual(self.counts(result), dict(message=self.ALL, offer=self.ALL))

    def test_control_two_changes_are_no_test_of_one(self):
        head = "Come on Friday."
        result = self.draft(MUG, headline=head, more=("--testing", "picture"))
        self.assertNotIn("A test of", result["answer"])
        self.assertIn("the headline differs too", as_test(result))


class Places(Coverage):
    """The same ad in another market is no repeat for the people here."""

    def setUp(self):
        super().setUp()
        path = self.workspace / "brand.json"
        brand = json.loads(path.read_text("utf8"))
        (self.here,) = brand["locations"]
        brand["locations"]["hillside"] = brand["locations"][self.here]
        path.write_text(json.dumps(brand), encoding="utf8")

    def two(self, first, second):
        rows = [
            self.row(1, Market=first),
            self.row(2, headline=OTHER_HEAD, text=OTHER_TEXT, Market=second),
        ]
        self.ran(*rows, **{"ad-1_png": BOWL, "ad-2_png": TURNED})

    def test_the_other_market_is_not_counted_here(self):
        self.two("hillside", self.here)
        result = self.draft(BOWL, more=("--market", self.here))
        counts = self.counts(result)
        self.assertEqual(result["compared"]["loaded"], 1)
        self.assertEqual(result["compared"]["elsewhere"], 1)
        self.assertEqual(counts["message"], (0, ["Made-up ad 2"]))
        self.assertNotEqual(result["answer"], "Almost the same ad")
        self.assertIn("Made-up ad 1", " ".join(result["notes"]))

    def test_control_the_same_market_is_a_repeat(self):
        self.two(self.here, self.here)
        result = self.draft(BOWL, more=("--market", self.here))
        self.assertEqual(result["answer"], "Almost the same ad")
        both = (0, ["Made-up ad 1", "Made-up ad 2"])
        self.assertEqual(self.counts(result)["message"], both)

    def test_only_another_market_has_ads(self):
        """Then they are still worth a look, and the facts about them are the same."""
        rows = [self.row(1, Market="hillside")]
        self.ran(*rows, **{"ad-1_png": BOWL})
        result = self.draft(BOWL, more=("--market", self.here))
        self.assertEqual(self.pair(result)["scope"], "Other market")
        self.assertEqual(self.look(result)[:2], ("same", "same"))
        self.assertEqual(self.counts(result)["message"], self.ONE)
