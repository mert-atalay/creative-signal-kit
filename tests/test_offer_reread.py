"""A fictional one-picture ad, read again without approval or provider calls."""

from copy import deepcopy
from hashlib import sha256
from unittest import TestCase

from src.creative_signal import ad_groups
from src.creative_signal.offer_reread import inventory, translate

STILL = b"fictional artwork"
DISCOUNT = "price_reduction"
TITLE, CTA = "Clay tools", "See details"
SAVE, LIMIT = "Save 20%.", "On orders over USD 75."
BODY, BUTTON, ART = "primary:1", "platform_cta:1", "ocr:1"


def still(post=SAVE, art=LIMIT):
    scene = dict(
        id="scene",
        source="pixels",
        part=1,
        box=None,
        start_ms=None,
        end_ms=None,
        note="A set of blue tools.",
    )
    vision = dict(
        prompt_version="evidence-v10",
        source="model",
        evidence=[
            scene,
            dict(scene, id="card", source="ocr", note=art, box=[0, 0.5, 1, 0.8]),
        ],
        inspection=[dict(part=1, surface="picture", state="inspected")],
        axes=dict(
            asset_type=dict(value="graphic", confidence=0.9, evidence_ids=["scene"]),
            offer_type=dict(value="unclear", confidence=None, evidence_ids=[]),
        ),
        segments=[],
    )
    return dict(
        revision_id="ad-007",
        checks=dict(rights="documented"),
        copy=dict(headline=TITLE, primary=post, cta=CTA),
        format="static",
        parts=[
            dict(
                part=1,
                media="image",
                duration_ms=None,
                sha256=sha256(STILL).hexdigest(),
            )
        ],
        completeness="full",
        vision=vision,
    )


def reading(unit, verdict="complete", **changes):
    result = dict(
        code=inventory(unit, STILL)["code"],
        confidence=0.98,
        verdict=verdict,
        lines=[
            dict(id="headline:1", role="unrelated"),
            dict(id=BODY, role="incentive"),
            dict(id=BUTTON, role="unrelated"),
            dict(id=ART, role="condition"),
        ],
        value=DISCOUNT,
        conditions=[],
        minimum="stated",
        amounts=[
            dict(id=BODY, role="saving", quote="20%"),
            dict(id=ART, role="minimum", quote="USD 75"),
        ],
    )
    result.update(changes)
    return result


def applied(unit, reply):
    candidate = translate(unit, reply, STILL)
    updated = deepcopy(unit)
    updated["vision"]["axes"]["offer_type"] = candidate["tag"]
    updated["vision"]["evidence"] = candidate["evidence"]
    return updated


def status(unit, reply):
    return ad_groups.labels(applied(unit, reply), 0.75)["offer_type"]


def negative(unit, verdict="none", price=None):
    prices = [] if price is None else [dict(id=BODY, role="price", quote=price)]
    reply = reading(
        unit,
        verdict,
        value="unclear" if verdict == "unknown" else "none",
        minimum="none",
        amounts=prices,
    )
    for line in reply["lines"]:
        line["role"] = "unrelated"
    return reply


class Reread(TestCase):
    def test_exact_lines_even_when_repeated_and_in_the_button(self):
        unit = still(f"{TITLE}\n{TITLE}", TITLE)
        packet = inventory(unit, STILL)
        self.assertEqual(
            [line["text"] for line in packet["lines"]], [TITLE] * 3 + [CTA, TITLE]
        )
        self.assertEqual(
            [line["id"] for line in packet["lines"]],
            ["headline:1", BODY, "primary:2", BUTTON, ART],
        )
        reply = negative(unit)
        rows = reply["lines"] + [dict(id="primary:2", role="unrelated")]
        self.assertEqual(
            status(unit, dict(reply, lines=rows))["offer_status"], "not_offered"
        )
        for i, line in enumerate(rows):
            with self.subTest(missing=line["id"]), self.assertRaises(ValueError):
                translate(unit, dict(reply, lines=rows[:i] + rows[i + 1 :]), STILL)
        for extra in (rows[-1], dict(id="ocr:9", role="unrelated")):
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                translate(unit, dict(reply, lines=[*rows, extra]), STILL)

    def test_stale_evidence_and_other_originals_are_refused(self):
        unit = still()
        reply = reading(unit)
        old = dict(
            unit, parts=[dict(unit["parts"][0], sha256=sha256(b"old").hexdigest())]
        )
        for changed in (
            dict(unit, revision_id="ad-007-v2"),
            still(art=TITLE),
            dict(unit, copy=dict(unit["copy"], cta="Select")),
            old,
        ):
            with self.assertRaises(ValueError):
                translate(changed, reply)
        for raw in (b"", b"old"):
            with self.assertRaises(ValueError):
                translate(unit, reply, raw)
        for change in (
            dict(format="video"),
            dict(parts=unit["parts"] * 2),
            dict(completeness="partial"),
            dict(checks=dict(rights="restricted")),
        ):
            with self.assertRaises(ValueError):
                inventory(dict(unit, **change), STILL)
        for change in (
            dict(part=2),
            dict(start_ms=1),
            dict(box=[0, 0.5, 1, 0.2]),
            dict(id="scene"),
        ):
            bad = still()
            bad["vision"]["evidence"][1].update(change)
            with self.assertRaises(ValueError):
                inventory(bad, STILL)

    def test_supported_mixed_reading_preserves_sources_and_sibling_labels_on_replay(
        self,
    ):
        unit = still(art=f"“{LIMIT}”")
        original = deepcopy(unit)
        reply = reading(unit)
        after = applied(unit, reply)
        self.assertEqual(unit, original)
        self.assertEqual(applied(after, reading(after)), after)
        self.assertEqual(
            after["vision"]["evidence"][:2], original["vision"]["evidence"]
        )
        labels = ad_groups.labels(after, 0.75)
        self.assertEqual(
            labels["asset_type"], ad_groups.labels(unit, 0.75)["asset_type"]
        )
        row = labels["offer_type"]
        self.assertTrue(row["commercially_supported"], row)
        self.assertNotIn("agreed", row)
        self.assertEqual(row["offer"]["not_terms"], [TITLE, CTA])
        self.assertEqual(row["offer"]["source_kind"], "both")
        self.assertEqual(row["offer"]["amounts"][1]["evidence_id"], "card")

    def test_incomplete_and_unknown_cannot_count_as_a_current_offer(self):
        unit = still(art="On orders over USD")
        reply = reading(unit, "incomplete", minimum="missing")
        reply["amounts"][1]["quote"] = None
        row = status(unit, reply)
        self.assertEqual(row["creative_offer"], DISCOUNT)
        self.assertEqual(row["offer_status"], "unverified")
        self.assertFalse(row["commercially_supported"])
        with self.assertRaises(ValueError):
            translate(unit, dict(reply, verdict="complete"), STILL)
        unit = still()
        for reply in (reading(unit), negative(unit)):
            reply["lines"][2]["role"] = "unknown"
            self.assertIn(
                status(unit, reply)["offer_status"], {"unknown", "unverified"}
            )
        self.assertEqual(
            status(unit, negative(unit, "unknown"))["offer_status"], "unknown"
        )
        unit["vision"].pop("inspection")
        self.assertFalse(status(unit, reading(unit))["commercially_supported"])
        self.assertEqual(status(unit, negative(unit))["offer_status"], "unknown")

    def test_price_and_denial_need_all_the_sources(self):
        for words, verdict, quote in (
            ("List price USD 85.", "ordinary_price", "USD 85"),
            ("The discount ended.", "denied", None),
        ):
            unit = still(words, TITLE)
            reply = negative(unit, verdict, quote)
            row = status(unit, reply)
            self.assertEqual(row["offer_status"], "not_offered")
            self.assertIn("button", row["checked_sources"])
            self.assertIsNone(row["creative_offer"])
            unit["vision"]["evidence"][0]["box"] = [0, 0, 0.4, 0.4]
            reply = negative(unit, verdict, quote)
            self.assertEqual(status(unit, reply)["offer_status"], "unknown")

    def test_ordinary_price_must_be_cited_intact(self):
        unit = still("List price USD 85.", TITLE)
        for quote in (None, "8", "USD", "85", "USD 86"):
            with self.subTest(quote=quote), self.assertRaises(ValueError):
                translate(unit, negative(unit, "ordinary_price", quote), STILL)

    def test_no_invented_source_wrong_role_or_borrowed_minimum(self):
        unit = still()
        for index, change in (
            (0, dict(role="price")),
            (0, dict(id=ART)),
            (0, dict(quote="30%")),
            (1, dict(role="price")),
            (1, dict(id=BUTTON)),
            (1, dict(id="primary:9")),
        ):
            reply = reading(unit)
            reply["amounts"][index].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                translate(unit, reply, STILL)
        reply = reading(unit, minimum="none")
        reply["amounts"][1]["role"] = "price"
        self.assertFalse(status(unit, reply)["commercially_supported"])
