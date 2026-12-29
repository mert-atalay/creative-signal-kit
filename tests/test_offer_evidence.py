"""Independent acceptance cases for offers: does the kit only say what was checked?

A fictional pottery and tea shop. Every reply is made up. Two real routes get the same
material: the assistant's save_labels, and the Gemini adapter with a fake transport.
"""

import json
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from full_reading import amount, looked_at, other_lines
from test_gemini import image, message, wire_reply
from test_gemini_observations import anchor, tag

from src.creative_signal import ad_groups, assistant_labels, gemini
from src.creative_signal.contracts import ROOT, read
from src.creative_signal.provider import annotate_unit
from src.creative_signal.vision_audit import audit_unit

TAX = read(ROOT / "config/taxonomy.json")
BRAND = read(ROOT / "config/brand.example.json")
HEADLINE = "Which glaze suits a teapot?"
POST = "Pour slowly and watch the glaze break over the rim."
ROUTES = ("assistant", "gemini")
CLIP = b"\x00\x00\x00\x14ftypisom\x00\x00\x00\x00mp42teapot"
LINES = (
    "Our kiln has been warm since early morning and the shelves are filling up again.",
    "Every teapot is thrown on a slow wheel and dries for nine quiet days.",
    "Then we brush on one of four ash glazes and wait for the cone to bend.",
    "Come and hold one before you decide which spout pours best.",
)
LONG = " ".join(LINES)
EVERY = ("title", "body", "button", "art-1")


def quoted(text):
    return f"“{text}”"


def clip_part(end):
    return ("video", end)


def everything(headline=HEADLINE, post=POST, cta="Shop", parts=("image",)):
    """Evidence for each surface of an ad, by name, as a careful labeller gives it."""
    found = {}
    if headline:
        found["title"] = anchor("title", "headline", quoted(headline))
    if post:
        found["body"] = anchor("body", "primary", quoted(post[:210]))
    if cta:
        found["button"] = anchor("button", "platform_cta", quoted(cta))
    for n, part in enumerate(parts, 1):
        found[f"art-{n}"] = anchor(f"art-{n}", "pixels", "A teapot on a grey shelf", n)
        if part != "image":
            time = dict(start_ms=0, end_ms=part[1])
            found[f"art-{n}"].update(time)
            found[f"tone-{n}"] = anchor(f"tone-{n}", "sound", "Quiet room tone", n)
            found[f"tone-{n}"].update(time)
    return found


def tagged(
    route,
    offer,
    *,
    context=None,
    evidence=None,
    headline=HEADLINE,
    post=POST,
    cta="Shop",
    parts=("image",),
    others=None,
):
    """One ad with the reply of one route, bound by the kit's own code."""
    evidence = evidence or everything(headline, post, cta, parts)
    copy = dict(
        headline=headline or "(no headline)",
        primary=post or "(no post text)",
        cta=cta or "(no button)",
    )
    formats, media, bound, segments = ("PNG", "JPEG", "WEBP"), [], [], []
    for n, part in enumerate(parts, 1):
        still = part == "image"
        media.append(image(formats[n - 1]) if still else CLIP)
        time = dict(start_ms=None, end_ms=None)
        if not still:
            time = dict(start_ms=0, end_ms=part[1])
        bound.append(
            dict(
                part=n,
                asset_id=f"teapot-{n}",
                media="image" if still else "video",
                width=8,
                height=6,
                duration_ms=None if still else part[1],
                regions=[],
                sha256=sha256(media[-1]).hexdigest(),
                dhash64=None,
            )
        )
        # A careful labeller also names what it saw of each part for its layout.
        seen = [
            e["id"]
            for e in evidence.values()
            if e["part"] == n and e["source"] == "pixels"
        ]
        look = tag("full_bleed", 0.95, *seen) if seen else tag()
        tags = {name: tag() for name in TAX["frames"]} | dict(layout=look)
        segments.append(dict(part=n, **time, tags=tags))
    batch = deepcopy(read(ROOT / "examples/board/batch.json"))
    unit = batch["units"][0]
    batch["units"] = [unit]
    alone = "static" if parts[0] == "image" else "video"
    unit.update(
        format="carousel" if len(parts) > 1 else alone, parts=bound, vision=None
    )
    unit["copy"].update(copy)
    axes = {name: tag() for name in TAX["axes"]}
    if "title" in evidence:
        axes["headline_tactic"] = tag("question", 0.95, "title")
    axes.update(others or {})
    axes["offer_type"] = offer
    reply = deepcopy(
        dict(axes=axes, segments=segments, evidence=list(evidence.values()))
    )
    reply["inspection"] = looked_at(bound)
    if context and context.get("offers_now") and "not_terms" not in context:
        noted = [
            e["note"].strip("“”") for e in reply["evidence"] if e["source"] == "ocr"
        ]
        words = (*copy.values(), *noted)
        context = context | dict(not_terms=other_lines(context, words))
    if route == "assistant":
        reply["axes"]["offer_type"].update(deepcopy(context or {}))
        reply["code"] = assistant_labels.code_of(unit)
        with TemporaryDirectory() as folder:
            files = []
            for n, raw in enumerate(media):
                files.append(Path(folder) / f"teapot-{n}.bin")
                files[-1].write_bytes(raw)
            saved, _ = assistant_labels.save_labels(
                BRAND, TAX, batch, files, [{unit["revision_id"]: reply}], "made-up"
            )
        return saved["units"][0]
    wire = wire_reply(dict(vision=reply)) | dict(offer_context=context)
    with patch.object(gemini, "_post", return_value=message(json.dumps(wire))) as sent:
        vision = annotate_unit(
            unit=unit,
            media=tuple(media),
            brand=BRAND,
            taxonomy=TAX,
            observer=gemini.GeminiObserver("gemini-test"),
            model_ref="gemini-test",
            prompt_version=gemini.PROMPT_VERSION,
            locale="en",
            observed_at="2026-06-15T10:00:00Z",
            processing_authorized=True,
        )
    tagged.sent = sent.call_args.args[1]
    return dict(unit, vision=vision)


def label(unit, key="offer_type", agreed=None):
    return ad_groups.labels(unit, 0.8, agreed=agreed)[key]


def asked(unit, key="offer_type"):
    """What a person would be asked about this ad."""
    rows = [dict(versions=[dict(name="ad-001", labels=ad_groups.labels(unit, 0.8))])]
    return [row for row in ad_groups.to_check(rows, BRAND, {}) if row["key"] == key]


class Offers(TestCase):
    maxDiff = None

    def statuses(self, row):
        return row["state"] == "sure", row["offer_status"], row["evidence_state"]

    def assert_no_offer(self, unit):
        """The kit may say: this ad has no offer."""
        row = label(unit)
        self.assertEqual(self.statuses(row), (True, "not_offered", "absent"), row)
        self.assertFalse(row.get("needs_evidence"))
        self.assertEqual(audit_unit(unit, 0.8)["eligible_axes"]["offer_type"], "none")

    def assert_open(self, unit, names=None):
        """Nobody knows if there is an offer, and nobody is asked to guess."""
        row = label(unit)
        self.assertEqual(self.statuses(row), (False, "unknown", "unknown"), row)
        self.assertIs(row.get("needs_evidence"), True, row)
        self.assertEqual(asked(unit), [])
        self.assertNotIn("offer_type", audit_unit(unit, 0.8)["eligible_axes"])
        self.assertTrue(row.get("why"), row)
        if names:
            self.assertRegex(row["why"], f"(?i){names}")
        # A yes that somebody gave before can't fill the gap.
        after = label(unit, agreed={"offer_type": "none"})
        self.assertNotEqual(after["state"], "sure", after)
        self.assertEqual(after["offer_status"], "unknown")

    def assert_available(self, unit):
        row = label(unit)
        self.assertEqual(self.statuses(row), (True, "available", "present"), row)
        self.assertFalse(row.get("needs_evidence"))
        self.assertIn("offer_type", audit_unit(unit, 0.8)["eligible_axes"])

    def assert_unverified(self, unit):
        """An offer is mentioned, it doesn't count, and no yes makes it count."""
        row = label(unit)
        self.assertNotEqual(row["state"], "sure", row)
        self.assertEqual(row["offer_status"], "unverified", row)
        self.assertIs(row.get("needs_evidence"), True, row)
        self.assertEqual(asked(unit), [])
        self.assertNotIn("offer_type", audit_unit(unit, 0.8)["eligible_axes"])
        after = label(unit, agreed={"offer_type": row.get("answer", row["value"])})
        self.assertNotEqual(after["state"], "sure", after)
        self.assertNotEqual(after["offer_status"], "available")

    def assert_does_not_count(self, unit):
        """For a claim that was never shown. Then it can also be unknown."""
        row = label(unit)
        self.assertNotEqual(row["state"], "sure", row)
        self.assertIn(row["offer_status"], ("unverified", "unknown"), row)
        after = label(unit, agreed={"offer_type": row.get("answer", row["value"])})
        self.assertNotEqual(after["offer_status"], "available", after)

    def assert_sibling(self, unit):
        """One weak answer never takes the others with it."""
        row = label(unit, "headline_tactic")
        self.assertEqual((row["value"], row["state"]), ("question", "sure"))


# ---------------------------------------------------------------------- "none"


class Negatives(Offers):
    """The tag's own evidence has to name every surface of the ad."""

    def none(self, route, *ids, confidence=0.96, **ad):
        return tagged(route, tag("none", confidence, *ids), **ad)

    def test_every_surface_of_a_still_counts(self):
        for route in ROUTES:
            with self.subTest(route):
                unit = self.none(route, *EVERY)
                self.assert_no_offer(unit)
                self.assert_sibling(unit)

    def test_one_surface_or_all_but_one_does_not(self):
        gaps = {
            "title": "headline",
            "body": "post|text",
            "button": "button",
            "art-1": "picture|image",
        }
        for route in ROUTES:
            for name, ids, says in (
                ("only the picture", ("art-1",), "post|text"),
                ("only the post", ("body",), "picture|image"),
                ("only the headline", ("title",), "post|text"),
                *(
                    (f"without {gone}", tuple(i for i in EVERY if i != gone), says)
                    for gone, says in gaps.items()
                ),
            ):
                with self.subTest(route, case=name):
                    unit = self.none(route, *ids)
                    self.assert_open(unit, says)
                    self.assert_sibling(unit)

    def test_the_answer_of_the_model_stays_as_it_was(self):
        for route in ROUTES:
            for ids in (("art-1",), ("title", "body")):
                with self.subTest(route, ids=ids):
                    unit = self.none(route, *ids)
                    kept = unit["vision"]["axes"]["offer_type"]
                    self.assertEqual(kept, tag("none", 0.96, *ids))
                    self.assertEqual(label(unit)["value"], "none")
                    self.assert_open(unit)

    def test_no_ids_never_count_and_none_are_added(self):
        """The assistant's file is refused. Gemini's answer becomes unclear."""
        with self.assertRaisesRegex(ValueError, "evidence_ids"):
            self.none("assistant")
        unit = self.none("gemini")
        self.assertEqual(unit["vision"]["axes"]["offer_type"], tag())
        self.assertEqual(self.statuses(label(unit)), (False, "unknown", "unknown"))
        self.assertEqual(asked(unit), [])
        self.assert_sibling(unit)

    def test_a_note_has_to_hold_the_words_of_its_own_field(self):
        for route in ROUTES:
            for name, change in (
                ("generic", "I looked at the text above the ad."),
                ("without quotation marks", POST),
                ("irrelevant", "The mood is calm and warm."),
                ("the headline instead", quoted(HEADLINE)),
                ("a middle piece", quoted("watch the glaze break")),
                ("the start only", quoted("Pour slowly and watch")),
                ("the end only", quoted("break over the rim.")),
            ):
                with self.subTest(route, case=name):
                    evidence = everything()
                    evidence["body"]["note"] = change
                    self.assert_open(self.none(route, *EVERY, evidence=evidence))
            for note in (quoted(POST), f"{quoted(POST)} That is all it says."):
                with self.subTest(route, control=note):
                    evidence = everything()
                    evidence["body"]["note"] = note
                    self.assert_no_offer(self.none(route, *EVERY, evidence=evidence))

    def test_half_of_a_post_whose_other_half_gives_something_away(self):
        half, rest = "Pour slowly.", "The bamboo whisk is on us with any teapot."
        for route in ROUTES:
            with self.subTest(route):
                evidence = everything(post=f"{half} {rest}")
                evidence["body"]["note"] = quoted(half)
                unit = self.none(
                    route, *EVERY, post=f"{half} {rest}", evidence=evidence
                )
                self.assert_open(unit, "post|text")
                self.assert_sibling(unit)
            with self.subTest(route, control="the same sentence is the whole post"):
                self.assert_no_offer(self.none(route, *EVERY, post=half))

    def test_a_corner_is_not_the_picture(self):
        for route in ROUTES:
            for box, whole in (
                ([0.02, 0.02, 0.2, 0.15], False),
                ([0.0, 0.0, 1.0, 0.5], False),
                ([0.3, 0.0, 0.7, 1.0], False),
                ([0.0, 0.0, 1.0, 1.0], True),
                ([0.05, 0.08, 0.95, 0.94], True),
                (None, True),
            ):
                with self.subTest(route, box=box):
                    evidence = everything()
                    evidence["art-1"]["box"] = box
                    unit = self.none(route, *EVERY, evidence=evidence)
                    if whole:
                        self.assert_no_offer(unit)
                    else:
                        self.assert_open(unit, "picture|image|part")

    def test_words_seen_all_over_a_picture_count_as_the_picture(self):
        for route in ROUTES:
            with self.subTest(route):
                evidence = everything()
                evidence["sign"] = anchor(
                    "sign", "ocr", quoted("Ash glaze"), 1, [0.0, 0.0, 1.0, 1.0]
                )
                ids = ("title", "body", "button", "sign")
                self.assert_no_offer(self.none(route, *ids, evidence=evidence))

    def test_each_card_of_a_carousel(self):
        cards, copy = ("image",) * 3, ("title", "body", "button")
        order = {1: "1|first", 2: "2|second", 3: "3|third|last"}
        for route in ROUTES:
            for seen in ((1,), (1, 2), (1, 3), (2, 3)):
                with self.subTest(route, seen=seen):
                    ids = (*copy, *(f"art-{n}" for n in seen))
                    gone = sorted({1, 2, 3} - {*seen})
                    unit = self.none(route, *ids, parts=cards)
                    self.assert_open(unit, order[gone[0]])
                    self.assert_sibling(unit)
            with self.subTest(route, control="all cards"):
                ids = (*copy, "art-1", "art-2", "art-3")
                self.assert_no_offer(self.none(route, *ids, parts=cards))

    def test_a_video_needs_picture_and_sound_to_the_end(self):
        ids, parts = (*EVERY, "tone-1"), [clip_part(8000)]
        for route in ROUTES:
            for name, cited, spans in (
                ("no sound", EVERY, {}),
                ("no picture", ("title", "body", "button", "tone-1"), {}),
                ("sound stops", ids, {"tone-1": (0, 5000)}),
                ("picture starts late", ids, {"art-1": (700, 8000)}),
                ("sound starts late", ids, {"tone-1": (1000, 8000)}),
            ):
                with self.subTest(route, case=name):
                    evidence = everything(parts=parts)
                    for key, (start, end) in spans.items():
                        evidence[key].update(start_ms=start, end_ms=end)
                    self.assert_open(
                        self.none(route, *cited, parts=parts, evidence=evidence)
                    )
            with self.subTest(route, control="complete"):
                self.assert_no_offer(self.none(route, *ids, parts=parts))

    def test_a_gap_in_the_middle_of_a_video(self):
        ids, parts = (*EVERY, "late", "tone-1"), [clip_part(8000)]
        for route in ROUTES:
            for start, whole in ((3600, False), (3000, True), (2500, True)):
                with self.subTest(route, second_starts=start):
                    evidence = everything(parts=parts)
                    evidence["art-1"]["end_ms"] = 3000
                    evidence["late"] = anchor("late", "pixels", "A lid is lifted", 1)
                    evidence["late"].update(start_ms=start, end_ms=8000)
                    unit = self.none(route, *ids, parts=parts, evidence=evidence)
                    if whole:
                        self.assert_no_offer(unit)
                    else:
                        self.assert_open(unit)

    def test_a_long_post_by_its_first_and_last_words(self):
        for route in ROUTES:
            for note, whole in (
                # An offer can stand in what the dots skip, so these are open since 1.7.0.
                ("“Our kiln has been … which spout pours best.”", False),
                ("“Our kiln has … spout pours best”", False),
                ("“Our kiln … pours best.”", False),
                ("“Our kiln has been … dries for nine quiet days.”", False),
                ("“Every teapot is thrown … which spout pours best.”", False),
                ("“Our kiln has been warm since early morning”", False),
                ("“Our kiln has been …”", False),
            ):
                with self.subTest(route, note=note):
                    evidence = everything(post=LONG)
                    evidence["body"]["note"] = note
                    unit = self.none(route, *EVERY, post=LONG, evidence=evidence)
                    if whole:
                        self.assert_no_offer(unit)
                    else:
                        self.assert_open(unit, "post|text")

    def test_a_long_post_over_several_notes(self):
        one, two, three, four = LINES
        for route in ROUTES:
            for name, notes, whole in (
                ("each sentence", (one, two, three, four), True),
                ("two halves", (f"{one} {two}", f"{three} {four}"), True),
                ("a sentence left out", (one, two, four), False),
                ("the last one left out", (one, two, three), False),
                ("the first one left out", (two, three, four), False),
            ):
                with self.subTest(route, case=name):
                    evidence = everything(post=LONG)
                    del evidence["body"]
                    for n, note in enumerate(notes):
                        evidence[f"line-{n}"] = anchor(
                            f"line-{n}", "primary", quoted(note)
                        )
                    ids = ("title", "button", "art-1")
                    ids += tuple(key for key in evidence if key.startswith("line"))
                    unit = self.none(route, *ids, post=LONG, evidence=evidence)
                    if whole:
                        self.assert_no_offer(unit)
                    else:
                        self.assert_open(unit)

    def test_a_note_that_only_another_tag_uses_does_not_help(self):
        """All the notes are there, but this answer names only a part of them."""
        others = dict(call_to_action=tag("shop", 0.93, "button"))
        for route in ROUTES:
            with self.subTest(route):
                unit = self.none(route, "title", "body", "art-1", others=others)
                self.assert_open(unit, "button")
                row = label(unit, "call_to_action")
                self.assertEqual((row["value"], row["state"]), ("shop", "sure"))
            with self.subTest(route, control="named here too"):
                self.assert_no_offer(self.none(route, *EVERY, others=others))

    def test_a_field_that_the_ad_does_not_have_is_no_gap(self):
        for route in ROUTES:
            for gone, ids in (
                (dict(cta=None), ("title", "body", "art-1")),
                (dict(headline=None), ("body", "button", "art-1")),
                (dict(post=None), ("title", "button", "art-1")),
            ):
                with self.subTest(route, gone=gone):
                    self.assert_no_offer(self.none(route, *ids, **gone))
                    # What it does have still needs its own evidence.
                    self.assert_open(self.none(route, *ids[1:], **gone))

    def test_an_unsure_but_complete_answer_can_still_be_asked_about(self):
        for route in ROUTES:
            with self.subTest(route):
                unit = self.none(route, *EVERY, confidence=0.55)
                self.assertNotEqual(label(unit)["state"], "sure")
                self.assertEqual(len(asked(unit)), 1)
                yes = label(unit, agreed={"offer_type": label(unit)["answer"]})
                self.assertEqual(yes["offer_status"], "not_offered")
            with self.subTest(route, case="without the post"):
                ids = ("title", "button", "art-1")
                self.assert_open(self.none(route, *ids, confidence=0.55))


class OtherNegatives(Offers):
    """Gemini's other empty answers follow the rule. The assistant's stay as they are."""

    FIELDS = (("proof_type", "none"), ("seasonality", "evergreen"))

    def test_gemini_needs_the_same_for_proof_and_season(self):
        for key, value in self.FIELDS:
            for ids in (("art-1",), ("body",), ("title", "button", "art-1")):
                with self.subTest(key, ids=ids):
                    unit = tagged("gemini", tag(), others={key: tag(value, 0.95, *ids)})
                    row = label(unit, key)
                    self.assertNotEqual(row["state"], "sure", row)
                    self.assertEqual(row["evidence_state"], "unknown")
                    self.assertIs(row.get("needs_evidence"), True)
                    self.assertEqual(asked(unit, key), [])
                    kept = unit["vision"]["axes"][key]
                    self.assertEqual(kept, tag(value, 0.95, *ids))
                    self.assert_sibling(unit)
            with self.subTest(key, control="every surface"):
                others = {key: tag(value, 0.95, *EVERY)}
                row = label(tagged("gemini", tag(), others=others), key)
                self.assertEqual((row["state"], row["value"]), ("sure", value))
                self.assertEqual(row["evidence_state"], "absent")

    def test_gemini_without_ids_gets_none_from_the_kit(self):
        for key, value in self.FIELDS:
            with self.subTest(key):
                unit = tagged("gemini", tag(), others={key: tag(value, 0.95)})
                self.assertEqual(unit["vision"]["axes"][key], tag())
                row = label(unit, key)
                self.assertNotEqual(row["state"], "sure")
                self.assertEqual(row["evidence_state"], "unknown")
                self.assertEqual(asked(unit, key), [])

    def test_assistant_single_body_can_locate_proof_but_cannot_establish_evergreen(self):
        for key, value in self.FIELDS:
            with self.subTest(key):
                others = {key: tag(value, 0.95, "body")}
                unit = tagged("assistant", tag(), others=others)
                row = label(unit, key)
                if key == "seasonality":
                    self.assertEqual(row["state"], "check")
                    self.assertTrue(row["needs_evidence"])
                    self.assertEqual(row["evidence_state"], "unknown")
                else:
                    self.assertEqual((row["state"], row["value"]), ("sure", value))


class SavedBefore(Offers):
    """An answer that an earlier version of the kit saved is read with the same care."""

    OLD = ("assistant-v4", "assistant-v5", "evidence-v9", "evidence-v10")

    def saved(self, version, *ids, evidence=None, **vision):
        unit = tagged("assistant", tag("none", 0.97, *ids), evidence=evidence)
        unit["vision"].update(prompt_version=version, **vision)
        return unit

    def test_a_partial_none_does_not_count(self):
        """The notes that would fill the gap are there, but they belong to other tags."""
        for version in self.OLD:
            for ids in (("art-1",), ("body",), ("title", "body", "art-1")):
                with self.subTest(version, ids=ids):
                    unit = self.saved(version, *ids)
                    before = deepcopy(unit)
                    self.assert_open(unit)
                    self.assert_sibling(unit)
                    self.assertEqual(unit, before)

    def test_ids_that_the_kit_added_do_not_make_it_whole(self):
        """The four IDs are there. The post was only described, so nobody read it."""
        for version in self.OLD:
            for note in ("A post about glaze", quoted("Pour slowly")):
                with self.subTest(version, note=note):
                    evidence = everything()
                    evidence["body"]["note"] = note
                    self.assert_open(self.saved(version, *EVERY, evidence=evidence))

    def test_a_complete_none_of_an_older_assistant_still_counts(self):
        for version in ("assistant-v4", "assistant-v5"):
            with self.subTest(version):
                self.assert_no_offer(self.saved(version, *EVERY))

    def test_a_person_needs_the_same_evidence(self):
        """Who says “no offer” doesn't show what they looked at. Changed in 1.7.0."""
        self.assert_no_offer(self.saved("person-v1", *EVERY, source="human"))
        self.assert_open(self.saved("person-v1", "art-1", source="human"))

    def test_an_unfinished_last_line_does_not_count(self):
        for version in ("assistant-v4", "assistant-v5", "evidence-v10"):
            for last, whole in (
                ("Free apron on orders over", False),
                ("Free apron.", True),
            ):
                with self.subTest(version, last=last):
                    unit = said("assistant", last)
                    unit["vision"]["prompt_version"] = version
                    if whole:
                        self.assert_available(unit)
                    else:
                        self.assert_unverified(unit)


# ------------------------------------------------------------------- positives

OPENING = "Sit down at the wheel."


def said(
    route,
    sentence,
    condition=None,
    *,
    post=None,
    ending=None,
    confidence=0.96,
    ids=("body",),
    headline=HEADLINE,
    kind="text",
    others=None,
    amounts=(),
    **ad,
):
    """An offer in the post, as its last line unless `post` says otherwise."""
    post = f"{OPENING}\n{sentence}" if post is None else post
    evidence = everything(headline, post)
    if "body" in ids:
        evidence["body"]["note"] = quoted(sentence)
    context = dict(
        source_kind=kind,
        offers_now="yes",
        amounts=list(amounts),
        full_sentence=sentence,
        condition=condition,
    )
    if ending:
        context["ending"] = ending
    if others is not None:
        context["not_terms"] = others
    return tagged(
        route,
        tag("gift", confidence, *ids),
        context=context,
        headline=headline,
        post=post,
        evidence=evidence,
        **ad,
    )


class Endings(Offers):
    def test_a_last_line_with_its_own_ending_counts(self):
        terms = {
            "Free apron until 14 March 2027": dict(
                amounts=[amount("context", "14 March"), amount("context", "2027")]
            ),
            "Free apron and glaze cards at 100%": dict(
                amounts=[amount("saving", "100%")]
            ),
            "Free apron on orders over $40": dict(
                condition="on orders over $40", amounts=[amount("minimum", "$40")]
            ),
        }
        for route in ROUTES:
            for sentence in (
                "Free apron this week.",
                "Free apron this week!",
                "Free apron this week 🎉",
                "Free apron this week ❤️",
                "Free apron until 14 March 2027",
                "Free apron and glaze cards at 100%",
                "Free apron on orders over $40",
                "今週はエプロン無料。",
                "इस हफ़्ते एप्रन मुफ़्त।",
            ):
                with self.subTest(route, sentence=sentence):
                    unit = said(route, sentence, **terms.get(sentence, {}))
                    self.assert_available(unit)
                    self.assert_sibling(unit)

    def test_a_last_line_without_an_ending_needs_a_word_about_it(self):
        for route in ROUTES:
            for sentence in (
                "Free apron this week",
                "Free apron on orders of at least",
                "Free apron if your first order comes to",
                "Free apron for members with",
            ):
                with self.subTest(route, sentence=sentence):
                    unit = said(route, sentence)
                    self.assert_unverified(unit)
                    self.assert_sibling(unit)

    def test_complete_makes_a_clear_last_line_count(self):
        for route in ROUTES:
            with self.subTest(route):
                sentence = "Free apron this week"
                self.assert_available(said(route, sentence, ending="complete"))

    def test_the_labeller_can_always_say_that_it_is_cut_off(self):
        sentence = "Free apron this week."
        middle = f"{sentence} {OPENING}"
        for route in ROUTES:
            for ending in ("cut_off", "unclear"):
                for words, post in (
                    ("Free apron this week", None),
                    (sentence, None),
                    ("Free apron this week 🎉", None),
                    (sentence, middle),
                ):
                    with self.subTest(route, ending=ending, words=words, post=post):
                        unit = said(route, words, post=post, ending=ending)
                        self.assert_unverified(unit)
            with self.subTest(route, control="complete"):
                unit = said(route, sentence, post=middle, ending="complete")
                self.assert_available(unit)

    def test_an_offer_with_a_line_after_it_needs_no_word_about_its_end(self):
        for route in ROUTES:
            with self.subTest(route):
                post = f"Free apron this week\n{OPENING}"
                self.assert_available(said(route, "Free apron this week", post=post))

    def test_a_full_stop_that_only_the_labeller_wrote_is_not_there(self):
        for route in ROUTES:
            with self.subTest(route):
                post = f"{OPENING}\nFree apron on orders of at least"
                unit = said(route, "Free apron on orders of at least.", post=post)
                self.assert_unverified(unit)

    def test_dots_are_never_a_finished_offer(self):
        for route in ROUTES:
            for sentence in ("Free apron if you order…", "Free apron if you order..."):
                with self.subTest(route, sentence=sentence):
                    row = label(said(route, sentence))
                    self.assertNotEqual(row["state"], "sure")
                    self.assertEqual(row["offer_status"], "unverified")

    def test_a_money_sign_at_the_very_end_can_miss_its_amount(self):
        for route in ROUTES:
            for text, quote in (("$", None), ("€", None), ("40 €", "40 €")):
                limit = f"on orders over {text}"
                sentence = f"Free apron {limit}"
                terms = dict(condition=limit, amounts=[amount("minimum", quote)])
                with self.subTest(route, sentence=sentence):
                    self.assert_unverified(said(route, sentence, **terms))
            with self.subTest(route, control="complete"):
                unit = said(
                    route,
                    "Free apron on orders over 40 €",
                    "on orders over 40 €",
                    ending="complete",
                    amounts=[amount("minimum", "40 €")],
                )
                self.assert_available(unit)

    def test_the_request_tells_gemini_about_it(self):
        said("gemini", "Free apron this week.")
        self.assertIn(b"cut_off", tagged.sent)

    def test_another_word_for_the_ending_is_refused(self):
        for route in ROUTES:
            with self.subTest(route):
                with self.assertRaises(ValueError):
                    said(route, "Free apron this week", ending="finished")
                # Control: the field itself is fine.
                self.assert_available(said(route, "Free apron.", ending="complete"))


class Conditions(Offers):
    LIMIT = "with every wheel class"

    def test_a_stated_condition_with_a_full_stop(self):
        for route in ROUTES:
            with self.subTest(route):
                self.assert_available(
                    said(
                        route,
                        f"Free apron {self.LIMIT}.",
                        self.LIMIT,
                        amounts=[amount("restriction", self.LIMIT)],
                    )
                )

    def test_a_stated_condition_without_one(self):
        sentence = f"Free apron {self.LIMIT}"
        for route in ROUTES:
            with self.subTest(route):
                self.assert_unverified(
                    said(
                        route,
                        sentence,
                        self.LIMIT,
                        amounts=[amount("restriction", self.LIMIT)],
                    )
                )
            with self.subTest(route, control="complete"):
                unit = said(
                    route,
                    sentence,
                    self.LIMIT,
                    ending="complete",
                    amounts=[amount("restriction", self.LIMIT)],
                )
                self.assert_available(unit)

    def test_an_unfinished_minimum(self):
        limit = "if your order is at least"
        for route in ROUTES:
            for condition in (None, limit):
                for ending in (None, "cut_off", "unclear"):
                    with self.subTest(route, condition=condition, ending=ending):
                        unit = said(
                            route, f"Free apron {limit}", condition, ending=ending
                        )
                        self.assert_unverified(unit)
            with self.subTest(route, control="with its amount"):
                unit = said(
                    route,
                    f"Free apron {limit} 45.",
                    f"{limit} 45",
                    amounts=[amount("quantity", "45")],
                )
                self.assert_available(unit)

    def test_a_condition_that_is_the_end_of_another_field(self):
        """The offer is finished. Nobody can see if the headline is."""
        for route in ROUTES:
            for headline, ending, counts in (
                ("Only for members who", None, False),
                ("Only for new members", None, False),
                ("Only for new members", "complete", True),
                ("Only for new members.", None, True),
            ):
                with self.subTest(route, headline=headline, ending=ending):
                    unit = said(
                        route,
                        "Free apron this week.",
                        headline.rstrip("."),
                        headline=headline,
                        ids=("body", "title"),
                        ending=ending,
                    )
                    if counts:
                        self.assert_available(unit)
                    else:
                        self.assert_unverified(unit)

    def test_a_condition_that_the_label_drops(self):
        limit = "for orders over 30 cups"
        for route in ROUTES:
            for sentence, post in (
                ("Free apron", f"Free apron {limit}. {OPENING}"),
                ("Free apron today.", f"Free apron today. Only {limit}. {OPENING}"),
            ):
                with self.subTest(route, post=post):
                    # The label explains every line but this one.
                    others = [HEADLINE, OPENING, "Shop"]
                    row = label(said(route, sentence, post=post, others=others))
                    self.assertNotEqual(row["state"], "sure")
                    self.assertEqual(row["offer_status"], "unverified")
            with self.subTest(route, control="named"):
                sentence = f"Free apron {limit}."
                unit = said(
                    route,
                    sentence,
                    limit,
                    post=f"{sentence} {OPENING}",
                    amounts=[amount("quantity", "30 cups")],
                )
                self.assert_available(unit)

    def test_a_condition_that_the_ad_does_not_have(self):
        for route in ROUTES:
            with self.subTest(route):
                row = label(said(route, "Free apron today.", "only on Sundays"))
                self.assertNotEqual(row["state"], "sure")
                self.assertEqual(row["offer_status"], "unverified")

    def test_a_headline_and_a_post_that_disagree(self):
        for route in ROUTES:
            for post, counts in (
                ("There is no free apron in May. Come by.", False),
                ("Sit down at the wheel. Come by.", True),
            ):
                with self.subTest(route, post=post):
                    ad = dict(headline="Free apron", post=post, ids=("title",))
                    ad |= dict(ending="complete")  # The headline stops without a sign.
                    unit = said(route, "Free apron", **ad)
                    if counts:
                        self.assert_available(unit)
                    else:
                        self.assertNotEqual(label(unit)["state"], "sure")
                        self.assertEqual(label(unit)["offer_status"], "unverified")


class Agreement(Offers):
    """A person can settle a doubt about exact words, and nothing else."""

    LIMIT = "with every wheel class"
    SENTENCE = f"Free apron {LIMIT}."

    def unsure(self, route, sentence=SENTENCE, condition=LIMIT, **more):
        # These fixtures offer an apron with a class, without a monetary minimum.
        limits = [amount("restriction", condition)] if condition else []
        return said(route, sentence, condition, amounts=limits, confidence=0.6, **more)

    def yes(self, unit):
        """The answer that a person gives, taken from the question itself."""
        (row,) = asked(unit)
        return {"offer_type": row["answer"].split("=", 1)[1]}

    def test_a_yes_for_the_exact_words_counts(self):
        for route in ROUTES:
            with self.subTest(route):
                unit = self.unsure(route)
                self.assertNotEqual(label(unit)["state"], "sure")
                row = label(unit, agreed=self.yes(unit))
                self.assertEqual(self.statuses(row), (True, "available", "present"))

    def test_the_yes_ends_with_another_sentence_or_condition(self):
        for route in ROUTES:
            yes = self.yes(self.unsure(route))
            glaze = "with every glaze class"
            for name, sentence, limit in (
                ("sentence", f"Free apron and towel {self.LIMIT}.", self.LIMIT),
                ("condition", f"Free apron {glaze}.", glaze),
                ("condition dropped", self.SENTENCE, None),
            ):
                with self.subTest(route, changed=name):
                    row = label(self.unsure(route, sentence, limit), agreed=yes)
                    self.assertNotEqual(row["state"], "sure", row)
                    self.assertNotEqual(row["offer_status"], "available")

    def test_the_yes_stays_when_only_the_ending_is_added(self):
        for route in ROUTES:
            with self.subTest(route):
                yes = self.yes(self.unsure(route))
                unit = self.unsure(route, ending="complete")
                self.assertEqual(self.yes(unit), yes)
                self.assertEqual(label(unit, agreed=yes)["offer_status"], "available")

    def test_the_same_for_a_last_line_without_a_full_stop(self):
        """The yes can't count before the labeller says that the line is finished."""
        for route in ROUTES:
            for sentence, limit in (
                ("Free apron this week", None),
                (f"Free apron {self.LIMIT}", self.LIMIT),
            ):
                with self.subTest(route, sentence=sentence):
                    bare = self.unsure(route, sentence, limit)
                    self.assertEqual(asked(bare), [])
                    old = {"offer_type": label(bare)["answer"]}
                    self.assertNotEqual(label(bare, agreed=old)["state"], "sure")
                    done = self.unsure(route, sentence, limit, ending="complete")
                    self.assertEqual(self.yes(done), old)
                    row = label(done, agreed=old)
                    self.assertEqual(row["offer_status"], "available")
                    # And no yes outlives a labeller who says that it is cut off.
                    cut = self.unsure(route, sentence, limit, ending="cut_off")
                    row = label(cut, agreed=old)
                    self.assertNotEqual(row["offer_status"], "available")

    def test_a_yes_from_an_earlier_kit_has_to_be_given_again(self):
        """That question didn't name the lines and the pictures nobody had looked at."""
        for sentence, limit, code in (
            (self.SENTENCE, self.LIMIT, "gift:305a7d6a"),
            ("Free apron this week.", None, "gift:ce963a90"),
        ):
            for ending in (None, "complete"):
                with self.subTest(sentence, ending=ending):
                    unit = self.unsure("assistant", sentence, limit, ending=ending)
                    row = label(unit, agreed={"offer_type": code})
                    self.assertEqual(row["offer_status"], "unverified", label(unit))
                    self.assertEqual(len(asked(unit)), 1)


# --------------------------------------------------------- offers in the picture

SPOT = [0.1, 0.2, 0.8, 0.6]
PACK = "Only with a tea pack"
CLAIM = "Free linen pouch."


def spot(source, note, part=1, box=SPOT, span=None):
    return dict(source=source, note=note, part=part, box=box, span=span)


def pictured(
    route,
    spots,
    condition=None,
    *,
    sentence=CLAIM,
    kind="image",
    parts=("image",),
    ids=(),
    ending=None,
    amounts=(),
    post=POST,
):
    """`spots` are the places in the picture that the offer points to."""
    evidence, names = everything(post=post, parts=parts), list(ids)
    for n, one in enumerate(spots, 1):
        key = f"spot-{n}"
        names.append(key)
        evidence[key] = anchor(key, one["source"], one["note"], one["part"], one["box"])
        if one["span"]:
            evidence[key].update(start_ms=one["span"][0], end_ms=one["span"][1])
    context = dict(
        source_kind=kind,
        offers_now="yes",
        full_sentence=sentence,
        condition=condition,
        amounts=list(amounts),
    )
    if ending:
        context["ending"] = ending
    return tagged(
        route,
        tag("gift", 0.96, *names),
        context=context,
        evidence=evidence,
        parts=parts,
        post=post,
    )


SHOWS_CLAIM = quoted(CLAIM)
SHOWS_PACK = quoted(f"{PACK}.")
SHOWS_BOTH = quoted(f"{CLAIM} {PACK}.")


class InThePicture(Offers):
    def test_the_words_in_one_place_count(self):
        for route in ROUTES:
            for note, condition in ((SHOWS_CLAIM, None), (SHOWS_BOTH, PACK)):
                with self.subTest(route, condition=condition):
                    unit = pictured(route, [spot("ocr", note)], condition)
                    self.assert_available(unit)
                    self.assert_sibling(unit)

    def test_a_condition_that_nobody_showed(self):
        claim = spot("ocr", SHOWS_CLAIM)
        for route in ROUTES:
            for name, spots in (
                ("only the claim", [claim]),
                ("only the condition", [spot("ocr", SHOWS_PACK)]),
                ("a scene", [spot("pixels", "A blue linen pouch on a table")]),
                ("a scene next to the claim", [claim, spot("pixels", "A tea pack")]),
                ("as a description", [claim, spot("pixels", SHOWS_PACK)]),
            ):
                with self.subTest(route, case=name):
                    unit = pictured(route, spots, PACK)
                    self.assert_does_not_count(unit)
                    self.assertIs(label(unit).get("needs_evidence"), True)
                    self.assertEqual(asked(unit), [])
                    self.assert_sibling(unit)

    def test_a_scene_is_no_offer_even_without_a_condition(self):
        for route in ROUTES:
            for note in ("A blue linen pouch on a table", SHOWS_CLAIM):
                with self.subTest(route, note=note):
                    unit = pictured(route, [spot("pixels", note)])
                    self.assert_does_not_count(unit)

    def test_words_without_a_place(self):
        for route in ROUTES:
            with self.subTest(route):
                unit = pictured(route, [spot("ocr", SHOWS_CLAIM, box=None)])
                self.assert_does_not_count(unit)

    def test_a_condition_on_another_card(self):
        cards = ("image", "image")
        for route in ROUTES:
            with self.subTest(route):
                spots = [spot("ocr", SHOWS_CLAIM, 1), spot("ocr", SHOWS_PACK, 2)]
                self.assert_does_not_count(pictured(route, spots, PACK, parts=cards))
            with self.subTest(route, control="same card"):
                spots = [spot("ocr", SHOWS_BOTH, 2)]
                self.assert_available(pictured(route, spots, PACK, parts=cards))

    def test_a_condition_at_another_time(self):
        clip = [clip_part(8000)]
        for route in ROUTES:
            with self.subTest(route):
                spots = [
                    spot("ocr", SHOWS_CLAIM, span=(0, 2000)),
                    spot("ocr", SHOWS_PACK, span=(5000, 8000)),
                ]
                self.assert_does_not_count(pictured(route, spots, PACK, parts=clip))
            with self.subTest(route, control="same time"):
                spots = [spot("ocr", SHOWS_BOTH, span=(0, 2000))]
                self.assert_available(pictured(route, spots, PACK, parts=clip))

    def test_a_no_in_the_picture_is_not_an_offer(self):
        for route in ROUTES:
            for seen in ("No free linen pouch.", "Free linen pouch sold out."):
                with self.subTest(route, seen=seen):
                    unit = pictured(route, [spot("ocr", quoted(seen))])
                    self.assert_does_not_count(unit)
            with self.subTest(route, control="another sentence before it"):
                note = quoted(f"New here? {CLAIM}")
                self.assert_available(pictured(route, [spot("ocr", note)]))

    def test_image_words_without_an_ending(self):
        for route in ROUTES:
            for sentence, ending, counts in (
                ("Free linen pouch", None, False),
                ("Free linen pouch", "complete", True),
                ("Free linen pouch", "cut_off", False),
                ("Free linen pouch.", "cut_off", False),
                ("Free linen pouch!", None, True),
                ("Free linen pouch if you spend at least", None, False),
            ):
                with self.subTest(route, sentence=sentence, ending=ending):
                    spots = [spot("ocr", quoted(sentence))]
                    unit = pictured(route, spots, sentence=sentence, ending=ending)
                    if counts:
                        self.assert_available(unit)
                    else:
                        self.assert_unverified(unit)


class InBoth(Offers):
    """The claim is in the post, and the picture shows it or its condition."""

    def both(self, route, spots, condition=PACK, *, post=f"{CLAIM} {OPENING}", **more):
        how = dict(kind="both", ids=("body",), post=post, **more)
        return pictured(route, spots, condition, **how)

    def test_without_a_condition(self):
        for route in ROUTES:
            with self.subTest(route):
                unit = self.both(route, [spot("ocr", SHOWS_CLAIM)], None)
                self.assert_available(unit)

    def test_the_condition_in_the_post(self):
        for route in ROUTES:
            with self.subTest(route):
                post = f"{CLAIM} {PACK}. {OPENING}"
                unit = self.both(route, [spot("ocr", SHOWS_CLAIM)], post=post)
                self.assert_available(unit)

    def test_the_condition_in_the_only_picture(self):
        for route in ROUTES:
            for note in (SHOWS_BOTH, SHOWS_PACK):
                with self.subTest(route, note=note):
                    self.assert_available(self.both(route, [spot("ocr", note)]))

    def test_a_condition_that_is_nowhere_or_only_described(self):
        for route in ROUTES:
            for name, spots in (
                ("nowhere", [spot("ocr", SHOWS_CLAIM)]),
                ("described", [spot("pixels", "A linen pouch next to a tea pack")]),
                ("quoted from a scene", [spot("pixels", SHOWS_PACK)]),
                ("quoted with the claim", [spot("pixels", SHOWS_BOTH)]),
                ("without a place", [spot("ocr", SHOWS_BOTH, box=None)]),
            ):
                with self.subTest(route, case=name):
                    unit = self.both(route, spots)
                    self.assert_does_not_count(unit)
                    self.assert_sibling(unit)

    def test_the_condition_on_a_card_about_something_else(self):
        cards = ("image", "image")
        for route in ROUTES:
            for name, spots, counts in (
                ("another card", [spot("ocr", SHOWS_PACK, 2)], False),
                (
                    "claim here, condition there",
                    [spot("ocr", SHOWS_CLAIM, 1), spot("ocr", SHOWS_PACK, 2)],
                    False,
                ),
                ("one card with both", [spot("ocr", SHOWS_BOTH, 2)], True),
            ):
                with self.subTest(route, case=name):
                    unit = self.both(route, spots, parts=cards)
                    if counts:
                        self.assert_available(unit)
                    else:
                        self.assert_does_not_count(unit)

    def test_a_claim_that_the_post_does_not_make(self):
        for route in ROUTES:
            with self.subTest(route):
                spots = [spot("ocr", SHOWS_CLAIM)]
                self.assert_does_not_count(self.both(route, spots, None, post=OPENING))
