"""Offline checks for promise evidence, labeling instructions and repeated layouts."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase

import ads_folder as made
import new_case
from PIL import Image, ImageDraw

from src.creative_signal import assistant_labels, new_ads, provider
from src.creative_signal.contracts import ROOT, read


def landscape(day):
    image = Image.new("RGB", (600, 600), "#f1b67c" if day else "#263769")
    draw = ImageDraw.Draw(image)
    if day:
        draw.ellipse((60, 157, 243, 340), fill="#fff7b4")
        draw.polygon(
            [(0, 344), (152, 400), (530, 250), (600, 305), (600, 600), (0, 600)],
            fill="#853435",
        )
    else:
        draw.polygon(
            [(0, 510), (220, 147), (462, 430), (600, 345), (600, 600), (0, 600)],
            fill="#56868b",
        )
        draw.ellipse((420, 184, 495, 259), fill="#d6e4eb")
    return image


def poster(day):
    image = landscape(day)
    draw = ImageDraw.Draw(image)
    ink, paper, gold = "#162837", "#fff6ed", "#ffcb45"
    draw.rectangle((0, 0, 599, 120), fill=ink)
    draw.rectangle((0, 478, 599, 599), fill=paper)
    draw.ellipse((26, 25, 96, 95), fill=gold)
    draw.polygon([(36, 73), (61, 37), (86, 73)], fill=ink)
    draw.text((119, 22), "THE TRAIL CLUB", fill=paper, font_size=44)
    draw.text((122, 77), "Walks for first-time hikers", fill=gold, font_size=21)
    draw.text((26, 521), "Find a local walk", fill=ink, font_size=32)
    draw.rounded_rectangle((368, 501, 570, 575), 20, fill=ink)
    draw.text((393, 521), "Join today", fill=gold, font_size=29)
    return image


ENTRY = "Join a beginners' walking group in your area."
SKILL = "Use our map to navigate every trail without a signal."


def ad(folder, name, picture, text, benefit=None, angle=None):
    path = folder / f"{name}.png"
    picture.save(path)
    part = new_ads._part(path)
    part["file"] = path.name
    tags = (
        dict(
            need="walking",
            intended_audience="beginners",
            messaging_theme="day_hikes",
            benefit=benefit,
            angle=angle,
        )
        if benefit
        else {}
    )
    return dict(
        name=name,
        format="static",
        headline="Your first hike",
        text=text,
        button="Learn more",
        parts=[part],
        mixed=False,
        sums={"spend": 0},
        labels={k: dict(value=v, state="sure") for k, v in tags.items()},
        vision=dict(
            axes={k: dict(value=v, evidence_ids=["post"]) for k, v in tags.items()},
            evidence=[dict(id="post", source="primary", note=f"“{text}”")],
        ),
    )


def compare(folder, draft, old):
    store = SimpleNamespace(media=folder)
    ads = [dict(ad=old["name"], versions=[old])]
    return new_ads.compare(store, store, draft, ads, draft["labels"], {})


class Guidance(TestCase):
    def check_distinction(self, prompt):
        # Ignore the serialized list of allowed IDs. The prompt must explain
        # how to choose between obtaining something and what it lets you do.
        rule = prompt.lower().partition("benefit:")[2]
        self.assertTrue(rule, "Missing benefit guidance")
        self.assertRegex(rule, r"\baccess\b")
        self.assertRegex(rule, r"\bfunctional\b")
        self.assertRegex(
            rule, r"\b(participat|obtain|availab|opportunit|join|entry|get|enter)"
        )
        self.assertRegex(
            rule, r"\b(capab|perform|operat|improv|ability|can do|works?|use)"
        )

    def test_assistant_receives_the_distinction_in_the_job(self):
        brand = read(ROOT / "config/brand.example.json")
        tax = read(ROOT / "config/strategy.json")
        batch = read(ROOT / "examples/board/batch.json")
        for unit in batch["units"]:
            unit["vision"] = None
        art = (ROOT / "examples/board/art").glob("*.webp")
        job = assistant_labels.job(brand, tax, batch, art, fields={"benefit"})
        self.check_distinction(job["next"])

    def test_provider_receives_the_distinction_before_the_glossary(self):
        prompt = provider.instructions(read(ROOT / "config/strategy.json"))
        self.check_distinction(prompt.partition(provider._GUIDE)[0])

    def test_omitted_fields_do_not_get_the_rule(self):
        brand = read(ROOT / "config/brand.example.json")
        self.assertNotIn(
            "benefit:", assistant_labels.instructions_for({"angle"}, brand)
        )
        small = provider.instructions(read(ROOT / "config/focus.json"))
        self.assertNotIn("benefit:", small.partition(provider._GUIDE)[0])


class Pairs(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def test_two_changed_tags_on_the_same_quote_do_not_establish_novelty(self):
        draft = ad(
            self.folder, "draft", landscape(True), ENTRY, "access", "local_relevance"
        )
        old = ad(self.folder, "old", landscape(False), ENTRY, "functional", "benefit")
        for one, two in ((draft, old), (old, draft)):
            with self.subTest(draft=one["name"]):
                result = compare(self.folder, one, two)
                self.assertNotEqual(result["rows"][0]["message"], "new")
                self.assertNotEqual(result["key"], "new")

    def test_different_promises_supported_by_different_quotes(self):
        draft = ad(
            self.folder, "draft", landscape(True), ENTRY, "access", "local_relevance"
        )
        old = ad(self.folder, "old", landscape(False), SKILL, "functional", "benefit")
        for one, two in ((draft, old), (old, draft)):
            with self.subTest(draft=one["name"]):
                result = compare(self.folder, one, two)
                self.assertEqual(result["rows"][0]["message"], "new")

    def test_repeating_a_layout_does_not_prove_asset_or_message_reuse(self):
        # Even the post is repeated. No evidence establishes a shared promise.
        draft = ad(self.folder, "draft", poster(True), ENTRY)
        old = ad(self.folder, "old", poster(False), ENTRY)
        result = compare(self.folder, draft, old)
        row = result["rows"][0]
        self.assertTrue(row.get("template"))
        self.assertEqual(row["looks"], "other")
        self.assertEqual(row["shared"], 0)
        self.assertEqual(row["message"], "unknown")
        self.assertNotEqual(row["says"], "same")
        self.assertNotIn(result["key"], {"copy", "another"})
        report = new_ads._comparison(None, draft, {}, row, old, "Earlier", "Running")
        look = next(v for v in report["rows"] if v["about"] == "Look")
        self.assertIn("template", look["says"].lower())
        self.assertNotEqual(look["state"], "same")

    def test_a_real_file_match_remains_a_file_match(self):
        draft = ad(self.folder, "draft", poster(True), ENTRY)
        old = ad(self.folder, "old", poster(True), ENTRY)
        result = compare(self.folder, draft, old)
        self.assertEqual(result["rows"][0]["looks"], "file")
        self.assertEqual(result["key"], "copy")


def inset_title(frame, side=False):
    # Two different fictional product photographs from the shipped example.
    with Image.open(ROOT / f"examples/board/art/frame-{frame}.webp") as source:
        photo = source.convert("RGB")
    title = Image.new("RGBA", (476, 148))
    draw = ImageDraw.Draw(title)
    draw.rounded_rectangle((0, 0, 475, 147), radius=21, fill="#fff6ed")
    ink, accent = ("#203051", "#ac4137") if frame == 0 else ("#064936", "#442782")
    draw.text((28, 13), "YOUR FIRST POT", fill=ink, font_size=44)
    draw.text((29, 75), "FROM CLAY TO GLAZE", fill=accent, font_size=33)
    if side:
        title = title.transpose(Image.Transpose.ROTATE_90)
    photo.paste(title, (18, 18), title)
    return photo


class Templates(TestCase):
    def check_pair(self, left, right, expected):
        from src.creative_signal.templates import same_template

        self.assertIs(same_template(left, right), expected)
        self.assertIs(same_template(right, left), expected)

    def test_header_and_footer_survive_a_new_center_picture(self):
        self.check_pair(poster(True), poster(False), True)

    def test_inset_title_panel_can_recur_over_different_photos_and_ink_colors(self):
        self.check_pair(inset_title(0), inset_title(4), True)

    def test_moving_the_inset_title_to_the_side_changes_the_composition(self):
        self.check_pair(inset_title(0), inset_title(4, side=True), False)

    def test_same_palette_and_type_but_a_different_composition(self):
        # The same header and button now sit on opposite ends of the page.
        changed = poster(False)
        top = changed.crop((0, 0, 600, 122))
        bottom = changed.crop((0, 478, 600, 600))
        changed.paste(top, (0, 478))
        changed.paste(bottom, (0, 0))
        self.check_pair(poster(True), changed, False)

    def test_two_plain_brand_bands_are_not_enough(self):
        pictures = [landscape(True), landscape(False)]
        for picture in pictures:
            draw = ImageDraw.Draw(picture)
            draw.rectangle((0, 0, 599, 120), fill="#162837")
            draw.rectangle((0, 478, 599, 599), fill="#fff6ed")
        self.check_pair(*pictures, False)

    def test_plain_backgrounds_and_unframed_art_have_no_template(self):
        plain = Image.new("RGB", (600, 600), "#162837")
        self.check_pair(plain, plain.copy(), False)
        self.check_pair(landscape(True), landscape(False), False)


class AssistantReview(TestCase):
    def setUp(self):
        from src.creative_signal import pair_review

        self.review = pair_review
        self.left, self.right = (
            dict(
                headline="Your first hike",
                text=text,
                button="Learn more",
                format="static",
                parts=[dict(sha256=letter * 64, media="image", file=letter + ".png")],
            )
            for letter, text in (("a", ENTRY), ("b", SKILL))
        )
        self.packet = pair_review.packet(self.left, self.right)
        self.reply = dict(
            code=self.packet["code"],
            promise="different",
            template="unclear",
            left=dict(field="text", quote=ENTRY),
            right=dict(field="text", quote=SKILL),
            why="The first helps walkers join a group. The second helps them navigate offline.",
        )

    def test_source_bound_review_is_accepted(self):
        checked = self.review.validate(self.packet, self.reply)
        self.assertEqual(checked["promise"], "different")
        self.assertEqual(checked["template"], "unclear")

    def test_opposing_clear_judgments_keep_the_promise_open(self):
        for tags, direct in (("same", "different"), ("new", "same")):
            with self.subTest(tags=tags, direct=direct):
                self.assertEqual(
                    self.review.reconcile(tags, direct),
                    dict(decision="unclear", conflict=True),
                )

    def test_a_review_can_resolve_an_open_question_or_confirm_the_tags(self):
        for direct, agreeing in (("same", "same"), ("different", "new")):
            for tags in ("unknown", "question", agreeing):
                with self.subTest(tags=tags, direct=direct):
                    self.assertEqual(
                        self.review.reconcile(tags, direct),
                        dict(decision=direct, conflict=False),
                    )

    def test_an_unclear_review_stays_unclear_even_with_clear_tags(self):
        for tags in ("same", "new", "question", "unknown"):
            with self.subTest(tags=tags):
                self.assertEqual(
                    self.review.reconcile(tags, "unclear"),
                    dict(decision="unclear", conflict=False),
                )

    def test_a_quote_must_be_in_the_named_field_of_the_named_ad(self):
        for source in (
            dict(field="headline", quote=ENTRY),
            dict(field="text", quote=SKILL),
        ):
            with self.subTest(source=source), self.assertRaises(ValueError):
                self.review.validate(self.packet, dict(self.reply, left=source))

    def test_reversing_the_pair_needs_its_own_code_even_if_the_quotes_are_swapped(self):
        reversed_pair = self.review.packet(self.right, self.left)
        reply = dict(self.reply, left=self.reply["right"], right=self.reply["left"])
        with self.assertRaises(ValueError):
            self.review.validate(reversed_pair, reply)

    def test_an_edited_ad_invalidates_the_review_even_when_the_quote_survives(self):
        changed = dict(self.left["parts"][0], sha256="c" * 64)
        for edit in (dict(headline="Start walking"), dict(parts=[changed])):
            with self.subTest(edit=edit):
                updated = self.review.packet(dict(self.left, **edit), self.right)
                with self.assertRaises(ValueError):
                    self.review.validate(updated, self.reply)

    def test_a_visual_reference_cannot_name_a_nonexistent_card(self):
        reply = dict(self.reply, left=dict(part=2, detail="A map fills the top half."))
        with self.assertRaises(ValueError):
            self.review.validate(self.packet, reply)

    def test_a_video_claim_needs_a_time_range(self):
        part = dict(
            self.left["parts"][0], media="video", file="hike.mp4", duration_ms=7000
        )
        video = dict(self.left, format="video", parts=[part])
        packet = self.review.packet(video, self.right)
        seen = dict(part=1, detail="A welcome sign invites beginners to join a walk.")
        reply = dict(self.reply, code=packet["code"], left=seen)
        with self.assertRaises(ValueError):
            self.review.validate(packet, reply)
        timed = dict(seen, start_ms=1000, end_ms=3000)
        self.review.validate(packet, dict(reply, left=timed))


class Candidates(new_case.Base):
    def test_queue_has_only_three_distinct_permitted_references_after_labeling(self):
        # Five eligible references and one restricted reference with matching copy.
        rows = [
            made.ad(
                1, Permission="no", Headline=new_case.NEW, **{"Post text": new_case.NEW}
            )
        ]
        rows += [made.ad(n) for n in range(2, 7)]
        made.write(self.ads, rows, [day for n in range(1, 7) for day in made.days(n)])
        self.confirm()
        allowed = {f"ad-{n:03d}" for n in range(2, 7)}
        self.write_labels({name: self.axes() for name in sorted(allowed)})
        first = new_case.Case.new(self)
        self.assertFalse(first.get("direct_review"))
        commands = new_case.Case.answer(self)["direct_review"]
        self.assertEqual(len(commands), 3)
        references = set()
        for command in commands:
            verb, draft, ref = command.split()[-3:]
            self.assertEqual((verb, draft), ("compare-ads", "new-001"))
            self.assertIn(ref, allowed)
            references.add(ref)
        self.assertEqual(len(references), 3)


class ReviewCommand(new_case.Case):
    def test_conflicting_review_keeps_the_direct_answer_but_withholds_a_verdict(self):
        self.new()
        tagged = self.answer()
        pair = next(row for row in tagged["comparisons"] if row["ad"] == "ad-002")
        self.assertEqual(pair["message"], "same")
        args = ("compare-ads", "new-001", "ad-002")
        job = self.run_kit(*args)
        answer = dict(
            code=job["code"],
            promise="different",
            template="unclear",
            left=dict(field="headline", quote=new_case.NEW),
            right=dict(field="headline", quote="Stoneware or porcelain?"),
            why="The draft offers time together. The earlier ad helps people pick clay.",
        )
        review = self.home / "review.json"
        review.write_text(json.dumps(answer), encoding="utf8")
        result = self.run_kit(*args, "--review", review)
        self.assertEqual(result["assessment"]["promise"], "different")
        self.assertEqual(result["decision"], "unclear")
        self.assertIs(result["conflict"], True)

    def test_a_replacement_picture_cannot_inherit_the_old_permission(self):
        self.new()
        self.assertTrue(self.answer()["direct_review"])
        replacement = new_case.scene(self.home / "unapproved.png", "stairs")
        changed = self.run_kit("check-ad", "new-001", replacement)
        self.assertFalse(changed.get("direct_review"))
        self.assertNotIn("to_label", changed)
        with self.assertRaisesRegex(ValueError, "permission"):
            self.run_kit("compare-ads", "new-001", "ad-002")
        self.run_kit("check-ad", "new-001", "--permission", "yes")
        authorized = self.run_kit("compare-ads", "new-001", "ad-002")
        part = authorized["left"]["parts"][0]
        self.assertEqual(part["sha256"], new_ads._part(replacement)["sha256"])

    def test_loaded_ad_and_draft_are_reviewed_without_results_or_prior_labels(self):
        self.new()
        self.answer()
        args = ("compare-ads", "ad-001", "new-001")
        job = self.run_kit(*args)
        self.assertFalse(job["network"] or job["saved"])
        self.assertEqual(job["left"]["headline"], "Your first class starts here.")
        self.assertEqual(job["right"]["headline"], new_case.NEW)
        serialized = json.dumps(job)
        for key in (
            "labels",
            "vision",
            "axes",
            "sums",
            "spend",
            "results",
            "performance",
        ):
            self.assertNotIn(f'"{key}":', serialized)
        self.assertNotIn("first_visit", serialized)
        for side in ("left", "right"):
            path = Path(job["media_folders"][side]) / job[side]["parts"][0]["file"]
            self.assertTrue(path.is_file())
        answer = dict(
            code=job["code"],
            promise="different",
            template="unclear",
            left=dict(field="headline", quote=job["left"]["headline"]),
            right=dict(field="headline", quote=job["right"]["headline"]),
            why="The first welcomes beginners. The second offers a shared activity.",
        )
        review = self.home / "review.json"
        review.write_text(json.dumps(answer), encoding="utf8")
        result = self.run_kit(*args, "--review", review)
        self.assertFalse(result["network"] or result["saved"])
        self.assertEqual(result["assessment"], answer)

    def test_restricted_draft_exposes_neither_words_nor_files(self):
        path = new_case.scene(self.home / "restricted.png", "rings")
        self.run_kit(
            "check-ad",
            path,
            "--headline",
            "Private headline",
            "--text",
            "Private post",
            "--permission",
            "no",
        )
        with self.assertRaisesRegex(ValueError, "permission") as caught:
            self.run_kit("compare-ads", "ad-001", "new-001")
        for value in ("Private headline", "Private post", str(self.home), ".png"):
            self.assertNotIn(value, str(caught.exception))
