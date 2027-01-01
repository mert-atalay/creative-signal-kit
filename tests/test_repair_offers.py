"""Independent acceptance cases B1 to B8: what the kit may count as an offer.

A fictional pottery shop. Every reply is made up, and no model or network is used. The
same reading of an ad goes through the ordinary commands of each route: an assistant's
file, the same file with --replace, a hosted agent's file, Gemini behind a fake
transport, and a new ad with check-ad. Then the tests read what the kit saved and shows.

These tests check how the kit treats a reading. They don't show that a model sees well.
"""

import json
import os
import shutil
import sqlite3
from contextlib import closing
from copy import deepcopy
from datetime import timedelta
from decimal import Decimal
from unittest import TestCase
from unittest.mock import patch

import ads_folder as made
import codes
import test_many_ads as many
from full_reading import amount
from pottery import BOOKINGS, EXAMPLE, FILM, film
from test_gemini import message

from src.creative_signal import ad_groups, ad_import, gemini, ledger, new_ads
from src.creative_signal import vision_audit
from src.creative_signal.assistant_labels import PROMPT_VERSION
from src.creative_signal.contracts import schemas
from src.creative_signal.workspace import load_workspace

# Lines without an offer. A reading names them as lines that limit nothing.
HEAD = "Welche Glasur passt zur Kanne?"
TEXT = "Wir drehen jede Kanne langsam auf der Scheibe."
PLAIN = (HEAD, TEXT)
ALL = ("title", "body", "button", "look-1")
LOADED = ("assistant", "replace", "hosted", "gemini")
END = FILM["duration_ms"]
SPOT = [0.1, 0.2, 0.7, 0.4]

# What the kit has to say about an ad.
MENTION = "mention"  # Something is offered, and what limits it isn't clear.
UNKNOWN = "unknown"  # Nobody knows if there is an offer.
OUT = "out"  # It only mustn't count.
ABSENT = "absent"  # No offer in the checked material.


def quoted(*lines):
    return " ".join(f"“{line}”" for line in lines)


def note(ident, source, text, part=None, box=None, span=(None, None)):
    return dict(
        id=ident,
        source=source,
        note=text,
        part=part,
        box=box,
        start_ms=span[0],
        end_ms=span[1],
    )


def ocr(ident, text, part=1, box=SPOT, **more):
    return note(ident, "ocr", text, part, box, **more)


def gift(sentence, condition=None, *, cite=("body",), kind="text", **more):
    """A reading that is as sure of itself as it can be."""
    return (
        dict(
            value="gift",
            confidence=0.96,
            evidence_ids=list(cite),
            offers_now="yes",
            condition=condition,
            full_sentence=sentence,
            source_kind=kind,
            ending="complete",
            not_terms=[],
        )
        | more
    )


def stated(sentence, condition=None, *, amounts=(), not_terms=(), **more):
    """A shop label with its terms and the ordinary Learn more button accounted for."""
    return gift(
        sentence,
        condition,
        amounts=list(amounts),
        not_terms=[*not_terms, "Learn more"],
        **more,
    )


def none(*cite, sure=0.96):
    return dict(value="none", confidence=sure, evidence_ids=list(cite or ALL))


def ad(offer, *notes, headline=HEAD, text=TEXT, button="Learn more", **more):
    """One ad and one reading of it. A note with a known id replaces the usual one."""
    row = dict(offer=offer, headline=headline, text=text, button=button)
    return row | dict(notes=notes, cards=1, film=False, looked=None, leave=()) | more


def inspected(row):
    """Every picture and every sound of the ad was looked at in full."""
    found = [
        dict(surface="picture", part=n + 1, state="inspected")
        for n in range(row["cards"])
    ]
    if row["film"]:
        found.append(dict(surface="sound", part=1, state="inspected"))
    return found


def states(*found):
    """The inspection of a reply: (surface, part, state)."""
    return [dict(zip(("surface", "part", "state"), one)) for one in found]


def surface_notes(row):
    """One full note for each field, picture and sound, by its id."""
    span = (0, END) if row["film"] else (None, None)
    found = {}
    for ident, source, text in (
        ("title", "headline", row["headline"]),
        ("body", "primary", row["text"]),
        ("button", "platform_cta", row["button"]),
    ):
        if text:
            found[ident] = note(ident, source, quoted(text))
    for n in range(1, row["cards"] + 1):
        one = note(f"look-{n}", "pixels", "Clay pots on a shelf", n, [0, 0, 1, 1], span)
        found[one["id"]] = one
    if row["film"]:
        found["tone"] = note("tone", "sound", "A quiet wheel", 1, None, span)
    found |= {one["id"]: one for one in row["notes"]}
    return {key: one for key, one in found.items() if key not in row["leave"]}


class Shop(TestCase):
    """The commands of a person, and what comes out of them."""

    maxDiff = None
    strict = False  # Send the new fields even if the kit doesn't know them yet.

    run_kit, confirm, data = (
        getattr(many.Command, name) for name in ("run_kit", "confirm", "data")
    )

    def setUp(self):
        reader = patch("src.creative_signal.ad_store.mp4", film)
        reader.start()
        self.addCleanup(reader.stop)
        self.enterContext(patch.dict(os.environ, {"GEMINI_API_KEY": "fake-token"}))

    # ---------------------------------------------------------------- the ads

    def open(self, rows):
        """A fresh workspace with these ads. The spend of each one is different."""
        many.Command.setUp(self)
        self.names = {name: f"ad-{n:03d}" for n, name in enumerate(rows, 1)}
        self.write(rows)
        self.confirm()

    def write(self, rows):
        table, results = [], []
        for n, row in enumerate(rows.values(), 1):
            files = [f"shelf-{n}-{k}.png" for k in range(1, row["cards"] + 1)]
            if row["film"]:
                files = [f"wheel-{n}.mp4"]
                (self.ads / "media").mkdir(parents=True, exist_ok=True)
                shutil.copy(
                    EXAMPLE / "my-ads/media/wheel.mp4", self.ads / "media" / files[0]
                )
            words = {"Headline": row["headline"], "Post text": row["text"]}
            words["Button"] = row["button"] or "none"
            table.append(made.ad(n, Files=" | ".join(files), **words))
            for k in range(14):
                day = (made.START + timedelta(k)).isoformat()
                bookings = row.get("bookings", 2)
                results.append([made.ad_id(n), day, f"{n}.25", 1000, 20, bookings])
        made.write(self.ads, table)
        made.table(self.ads / "results.csv", [*made.RESULTS, BOOKINGS], results)

    # ------------------------------------------------------------ the readings

    def settings(self):
        return load_workspace(self.workspace)[:2]

    def reply(self, row):
        """What a reader says about one ad, the same facts for every route."""
        brand, tax = self.settings()
        found, offer = surface_notes(row), deepcopy(row["offer"])
        if "not_terms" in offer:
            mine = [line for line in PLAIN if line in (row["headline"], row["text"])]
            offer["not_terms"] = [*offer["not_terms"], *mine]
        looked = inspected(row) if row["looked"] is None else row["looked"]
        # Before the repair, the kit refuses a reply with fields it doesn't know. Then
        # the same reading goes in without them, so the test shows what it's about.
        known = "inspection" in schemas(brand, tax)["vision"]["properties"]
        if not known and not self.strict:
            offer.pop("not_terms", None)
        seen = [key for key in ("title", "look-1") if key in found]
        both = lambda value: dict(value=value, confidence=0.95, evidence_ids=seen)
        axes = dict(
            need=both("choose_clay"),
            intended_audience=both("first_time_visitors"),
            messaging_theme=both("material_choices"),
            visual_format=both("still_scene"),
            offer_type=offer,
        )
        span = (0, END) if row["film"] else (None, None)
        parts = [
            dict(
                part=n,
                start_ms=span[0],
                end_ms=span[1],
                tags=dict(
                    layout=dict(
                        value="full_bleed", confidence=0.95, evidence_ids=[f"look-{n}"]
                    )
                    if f"look-{n}" in found
                    else dict(value="unclear", confidence=None, evidence_ids=[])
                ),
            )
            for n in range(1, row["cards"] + 1)
        ]
        said = dict(evidence=[*found.values()], axes=axes, segments=parts)
        if known or self.strict:
            said["inspection"] = looked
        return said

    def wire(self, row):
        """The same reading, the way Gemini sends it."""
        said, tax = self.reply(row), self.settings()[1]
        blank = dict(value="unclear", confidence=None, evidence_ids=[])
        axes = {name: blank for name in tax["axes"]} | said["axes"]
        offer, first = axes["offer_type"], ("value", "confidence", "evidence_ids")
        context = {key: one for key, one in offer.items() if key not in first}
        axes["offer_type"] = {key: offer[key] for key in first}
        rows = lambda tags: [dict(name=key, **tag) for key, tag in tags.items()]
        said["axes"] = rows(axes)
        for part in said["segments"]:
            part["tags"] = rows({n: blank for n in tax["frames"]} | part["tags"])
        return said | dict(offer_context=context or None)

    def read(self, route, rows, names=None):
        """Label ads through one route. A refusal is a failure and no error."""
        names = names or self.names
        try:
            if route == "gemini":
                return self.gemini(rows)
            if route == "hosted":
                self.run_kit("save-labels", "--with", "hosted")
            who = "my-agent" if route == "hosted" else "claude"
            labels = {names[key]: self.reply(row) for key, row in rows.items()}
            path = codes.add(self.workspace, self.home / "reply.json", labels)
            words = ["save-labels", "--labels", path, "--assistant", who]
            if route == "replace":
                # Labels that say something else, and then the ones that count.
                first = {
                    names[key]: self.reply(row | dict(offer=none("title")))
                    for key, row in rows.items()
                }
                before = codes.add(self.workspace, self.home / "first.json", first)
                self.run_kit(*words[:2], before, *words[3:])
            return self.run_kit(*words, "--replace")
        except ValueError as problem:
            self.fail(f"The kit refused this reading ({route}): {problem}")

    def gemini(self, rows):
        replies = [message(json.dumps(self.wire(row))) for row in rows.values()]
        words = ("tag-batch", "--model", "gemini-test.0")
        with patch.object(gemini, "_post", side_effect=replies) as sent:
            code = self.run_kit(*words)["confirmation"]
            done = self.run_kit(*words, "--allow-upload", "--confirm", code)
        self.assertEqual(done["status"], "complete", done.get("failed"))
        self.assertEqual(sent.call_count, len(rows))
        return done

    # ------------------------------------------------------- what the kit shows

    def loaded(self):
        """Every version of every ad, read again from the saved files."""
        brand, tax, ads, guide, _ = ad_import.load(self.workspace)
        return brand, tax, ads, guide

    def version(self, name="ad-001"):
        ads = self.loaded()[2]
        return next(v for one in ads for v in one["versions"] if v["name"] == name)

    def label(self, name="ad-001", key="offer_type"):
        return self.version(name)["labels"][key]

    def path(self, name="ad-001"):
        return self.workspace / f"ads/records/{name}.json"

    def record(self, name="ad-001"):
        return json.loads(self.path(name).read_text("utf8"))

    def unit(self, name="ad-001"):
        batch = json.loads((self.workspace / "ads/batch.json").read_text("utf8"))
        return next(u for u in batch["units"] if u["revision_id"] == name)

    def reload(self):
        """Build every page again from the saved files alone."""
        self.run_kit("minimum-spend", "10")

    def board(self):
        page = (self.workspace / "ads/board.html").read_text("utf8")
        raw = page.split('id="snapshot">', 1)[1].split("</script>", 1)[0]
        return json.loads(raw)["names"]

    def tickets(self, unit):
        """Every answer with which somebody could try to say yes to this offer."""
        value = unit["vision"]["axes"]["offer_type"]["value"]
        row = ad_groups.labels(unit, 0.8)["offer_type"]
        found = [value, row.get("answer")]
        if whole := vision_audit.offer(unit):
            found.append(f"{value}:{whole['key']}")
        return [*dict.fromkeys(filter(None, found))]

    def assert_label(self, row, want):
        """`want` is one of the words above, or the offer and its exact condition."""
        status = row["state"], row["offer_status"], row["evidence_state"]
        if want == ABSENT:
            self.assertEqual(status, ("sure", "not_offered", "absent"), row)
            self.assertEqual(row["value"], "none")
        elif isinstance(want, tuple):
            value, limit = want
            self.assertEqual(status, ("sure", "available", "present"), row)
            self.assertEqual(row["value"], value)
            shown = " ".join((row["offer"]["condition"] or "").split())
            self.assertEqual(shown, limit or "")
            # Nothing else is shown as a term of this offer.
            self.assertFalse(row["offer"].get("additional_terms"), row["offer"])
        else:
            self.assertEqual(row["state"], "check", row)
            self.assertNotIn(row["offer_status"], ("available", "not_offered"), row)
            self.assertTrue(row.get("why"), row)
            if want == MENTION:
                self.assertEqual(row["offer_status"], "unverified", row)
                self.assertEqual(row.get("descriptive_value"), row["value"])
            if want == UNKNOWN:
                self.assertEqual(status[1:], ("unknown", "unknown"), row)

    def assert_no_yes(self, name):
        """Nobody is asked, and no answer or old overlay makes it count."""
        unit, saved = self.unit(name), self.path(name).read_bytes()
        waits = [one["answer"] for one in self.data()["check"]]
        for ticket in self.tickets(unit):
            answer = f"{name}:offer_type={ticket}"
            with self.assertRaises(ValueError, msg=answer):
                self.run_kit("save-labels", "--agree", answer)
            row = ad_groups.labels(unit, 0.8, {"offer_type": ticket})["offer_type"]
            self.assertNotEqual(row["state"], "sure", row)
            self.assertNotIn(answer, waits, "A person is asked to fill a gap")
        self.assertEqual(self.path(name).read_bytes(), saved)

    def follow(self, wants, rows):
        """From the saved reading to the label, the groups, the pages and the briefs."""
        self.reload()
        brand, tax, ads, guide = self.loaded()
        pages = {
            page["key"]: {group["value"]: group for group in page["groups"]}
            for page in ad_groups.axes(ads, brand, guide, ad_groups.choices(brand, tax))
        }
        spent = {v["name"]: v["sums"]["spend"] for one in ads for v in one["versions"]}
        everything = sum(spent.values())
        shown = {one["ad"]: one["labels"] for one in self.data()["ads"]}
        page = next(p for p in self.data()["pages"] if p["key"] == "offer_type")
        on_page = {g["value"]: g["ads"] for g in page["groups"]}
        briefs = {g["id"]: g for g in self.run_kit("next-briefs")["groups"]["Offers"]}
        board = self.board()
        # No spend gets lost, in the offers or in any other list.
        for key in ("offer_type", "need", "visual_format"):
            total = sum(Decimal(g["exact"]) for g in pages[key].values())
            self.assertEqual(total, everything, key)
        for key, want in wants.items():
            name = self.names[key]
            with self.subTest(key):
                self.assert_label(self.label(name), want)
                row = next(r for r in shown[name] if r["key"] == "offer_type")
                self.assert_label(row, want)
                counts = want == ABSENT or isinstance(want, tuple)
                group = "none" if want == ABSENT else want[0] if counts else "@check"
                here = [
                    value
                    for value, g in pages["offer_type"].items()
                    if name in g["ads"]
                ]
                self.assertEqual(here, [group])
                self.assertIn(name, on_page[group])
                # The list for the briefs has the same ads and the same spend.
                same, one = (
                    pages["offer_type"][group],
                    briefs[group if counts else None],
                )
                self.assertEqual(one["ads"], len(same["ads"]))
                self.assertEqual(
                    Decimal(one["spend"]), sum(spent[n] for n in same["ads"])
                )
                tags = board[name]["tags"]
                self.assertEqual(tags["offer_type"], group if counts else "unclear")
                # The other labels of the same reading still count.
                self.assertEqual(tags["need"], "choose_clay")
                self.assertIn(name, pages["need"]["choose_clay"]["ads"])
                # What the reader saw stays as it was given.
                kept = self.version(name)["vision"]
                given = self.reply(rows[key])["axes"]["offer_type"]
                self.assertEqual(kept["axes"]["offer_type"], given)
                if not counts:
                    self.assert_no_yes(name)
                    if want != OUT:
                        self.assertIs(row.get("needs_evidence"), True, row)

    def every_route(self, cases, routes=LOADED):
        """`cases` holds an ad with its reading, and what has to come out."""
        rows = {key: row for key, (row, _) in cases.items()}
        wants = {key: want for key, (_, want) in cases.items()}
        for route in routes:
            with self.subTest(route=route):
                self.open(rows)
                self.read(route, rows)
                self.follow(wants, rows)

    # -------------------------------------------------------------- a new ad

    def draft(self, row, route="assistant", ident="new-001"):
        """One new ad next to a loaded one that has no offer."""
        self.open({"loaded": ad(none())})
        self.read("assistant", {"loaded": ad(none())})
        pictures = [
            made.picture(self.home / f"new-{n}.png", 20 + n)
            for n in range(1, row["cards"] + 1)
        ]
        words = ("--headline", row["headline"], "--text", row["text"])
        words += ("--button", row["button"], "--permission", "yes")
        self.assertEqual(self.run_kit("check-ad", *pictures, *words)["ad"], ident)
        return self.read_draft(row, route, ident)

    def read_draft(self, row, route="assistant", ident="new-001"):
        if route == "gemini":
            self.read("gemini", {ident: row})
            return self.run_kit("check-ad", ident)
        path = codes.add(
            self.workspace, self.home / "new.json", {ident: self.reply(row)}
        )
        words = ("check-ad", ident, "--labels", path, "--assistant", "claude")
        try:
            return self.run_kit(*words)
        except ValueError as problem:
            self.fail(f"The kit refused this reading of a new ad: {problem}")

    def new_unit(self, ident="new-001"):
        brand = self.settings()[0]
        new = new_ads.Drafts(self.workspace).one(ident)
        return new_ads.unit(new, brand), new["agreed"]

    def new_label(self, ident="new-001"):
        unit, agreed = self.new_unit(ident)
        return ad_groups.labels(unit, 0.8, agreed)["offer_type"]

    def assert_draft(self, done, want):
        self.assert_label(self.new_label(), want)
        (row,) = (r for r in done["comparisons"][0]["rows"] if r["about"] == "Offer")
        if isinstance(want, tuple):
            self.assertEqual(row["state"], "new", row)
            return
        self.assertEqual(row["state"], "same" if want == ABSENT else "unknown", row)
        if want != ABSENT:
            for ticket in self.tickets(self.new_unit()[0]):
                with self.assertRaises(ValueError, msg=ticket):
                    words = ("check-ad", "new-001", "--agree")
                    self.run_kit(*words, f"new-001:offer_type={ticket}")
            self.assert_label(self.new_label(), want)


# ------------------------------------------------------------------ B1 · the amount

BECHER = "Gratis-Becher ab einem Einkauf von €"
TOTE = "Free tote on orders over $"
KUPA = "₺ üzeri siparişlerde ücretsiz kupa."


class B1(Shop):
    def unfinished(self, **more):
        both = ("body", "sign")
        sunday = "Pazar günü açığız."
        return {
            "headline": (
                ad(stated(BECHER, cite=("title",), **more), headline=BECHER),
                MENTION,
            ),
            "headline with its open condition": (
                ad(
                    stated(BECHER, "ab einem Einkauf von €", cite=("title",), **more),
                    headline=BECHER,
                ),
                MENTION,
            ),
            "post": (ad(stated(TOTE, "on orders over $", **more), text=TOTE), MENTION),
            "post with a line after it": (
                ad(
                    stated(KUPA, "₺ üzeri siparişlerde", not_terms=[sunday], **more),
                    text=f"{KUPA} {sunday}",
                ),
                MENTION,
            ),
            "picture": (
                ad(
                    stated(TOTE, cite=("sign",), kind="image", **more),
                    ocr("sign", quoted(TOTE)),
                ),
                MENTION,
            ),
            "picture with a line after it": (
                ad(
                    stated(
                        "Free tote on orders over £",
                        cite=("sign",),
                        kind="image",
                        not_terms=["Open on Sundays"],
                        **more,
                    ),
                    ocr(
                        "sign", quoted("Free tote on orders over £", "Open on Sundays")
                    ),
                ),
                MENTION,
            ),
            "post and picture": (
                ad(
                    stated(TOTE, cite=both, kind="both", **more),
                    ocr("sign", quoted(TOTE)),
                    text=TOTE,
                ),
                MENTION,
            ),
        }

    def test_B1_a_missing_amount_stays_open_even_if_it_is_called_complete(self):
        self.every_route(self.unfinished(ending="complete", confidence=1))

    def test_B1_a_missing_amount_stays_open_without_a_word_about_the_ending(self):
        cases = self.unfinished()
        for row, _ in cases.values():
            del row["offer"]["ending"]
        self.every_route(cases, routes=("assistant", "gemini"))

    def test_B1_a_new_ad_has_the_same_rule(self):
        for route in ("assistant", "gemini"):
            for key in ("headline", "post with a line after it"):
                row, want = self.unfinished()[key]
                with self.subTest(route=route, ad=key):
                    self.assert_draft(self.draft(row, route), want)

    def test_B1_control_punctuation_does_not_decide_about_a_whole_offer(self):
        cases = {}
        for said, limit, price in (
            ("Free tote on orders over $85", "on orders over $85", "$85"),
            ("Gratis-Becher ab 40 € Einkauf", "ab 40 € Einkauf", "40 €"),
        ):
            for end in ("", ".", "!"):
                want = ("gift", limit)
                line = said + end
                post = stated(line, limit, amounts=[amount("minimum", price)])
                title = stated(
                    line,
                    limit,
                    cite=("title",),
                    amounts=[amount("minimum", price, "title")],
                )
                cases[f"post {line}"] = ad(post, text=line), want
                cases[f"headline {line}"] = ad(title, headline=line), want
        self.every_route(cases)

    def test_B1_control_a_new_ad_with_the_amount(self):
        line = "₺900 üzeri siparişlerde ücretsiz kupa"
        reading = stated(
            line, "₺900 üzeri siparişlerde", amounts=[amount("minimum", "₺900")]
        )
        row = ad(reading, text=line)
        for route in ("assistant", "gemini"):
            with self.subTest(route=route):
                want = ("gift", "₺900 üzeri siparişlerde")
                self.assert_draft(self.draft(row, route), want)


# -------------------------------------------------------- B2 · what limits the offer

MONEY = ("Kostenlose Tasche heute.", "Nur bei Bestellungen über 85 EUR.")
GUESTS = ("Bugün ücretsiz çanta.", "Yalnızca yeni misafirler için.")
TOKYO = ("本日トート無料。", "新規のお客様限定。")


def uncovered(claim, limit):
    """The same two lines in different places. The reading forgets the second one."""
    seen = stated(claim, cite=("sign",), kind="image")
    return {
        "two notes": ad(seen, ocr("sign", quoted(claim)), ocr("small", quoted(limit))),
        "two quotes in one note": ad(seen, ocr("sign", quoted(claim, limit))),
        "one joined quote": ad(seen, ocr("sign", quoted(f"{claim} {limit}"))),
        "a second note without marks": ad(
            seen, ocr("sign", quoted(claim)), ocr("small", limit)
        ),
        "words after the quote": ad(seen, ocr("sign", f"{quoted(claim)} {limit}")),
        "a note about the picture": ad(
            seen,
            ocr("sign", quoted(claim)),
            note("small", "pixels", f"A tag that says {quoted(limit)}", 1, SPOT),
        ),
        "offer in the post": ad(stated(claim), ocr("small", quoted(limit)), text=claim),
        "offer in the picture": ad(seen, ocr("sign", quoted(claim)), headline=limit),
    }


class B2(Shop):
    def nothing_unconditional(self, claim, limit, routes=LOADED):
        cases = {key: (row, MENTION) for key, row in uncovered(claim, limit).items()}
        self.every_route(cases, routes=routes)

    def test_B2_a_minimum_that_the_reading_leaves_out(self):
        self.nothing_unconditional(*MONEY)

    def test_B2_a_restriction_without_a_number_that_it_leaves_out(self):
        self.nothing_unconditional(*GUESTS, routes=("replace", "gemini"))

    def test_B2_the_same_in_a_script_without_spaces(self):
        self.nothing_unconditional(*TOKYO, routes=("assistant", "gemini"))

    def test_B2_a_whole_post_line_and_a_button_can_limit_it_too(self):
        claim, limit = GUESTS
        cases = {
            "next line of the post": (
                ad(stated(claim), text=f"{claim}\n{limit}"),
                MENTION,
            ),
            "headline": (ad(stated(claim), headline=limit, text=claim), MENTION),
            "button with an amount": (
                ad(gift(claim, amounts=[]), text=claim, button="900 TL üzeri"),
                MENTION,
            ),
        }
        self.every_route(cases, routes=("assistant", "gemini"))

    def test_B2_spoken_words_can_limit_it_too(self):
        claim, limit = MONEY
        for said in (quoted(limit), limit):
            with self.subTest(said):
                voice = note("voice", "speech", said, 1, None, (6000, 9000))
                row = ad(stated(claim), voice, text=claim, film=True)
                self.every_route(
                    {"film": (row, MENTION)}, routes=("assistant", "gemini")
                )

    def test_B2_the_reason_names_the_line_that_nobody_explained(self):
        for route in ("assistant", "gemini"):
            for claim, limit in (MONEY, GUESTS):
                rows = {
                    key: uncovered(claim, limit)[key]
                    for key in ("two notes", "offer in the post")
                }
                with self.subTest(route=route, limit=limit):
                    self.open(rows)
                    self.read(route, rows)
                    for name in self.names.values():
                        why = self.label(name).get("why", "")
                        self.assertIn(limit.rstrip(". "), why)

    def test_B2_a_new_ad_has_the_same_rule(self):
        for route in ("assistant", "gemini"):
            for key in ("words after the quote", "offer in the post"):
                with self.subTest(route=route, ad=key):
                    row = uncovered(*GUESTS)[key]
                    self.assert_draft(self.draft(row, route), MENTION)

    def test_B2_control_a_named_restriction_stays_with_its_exact_words(self):
        cases = {}
        for claim, limit in (MONEY, GUESTS, TOKYO):

            def terms(source):
                return (
                    [amount("minimum", "85 EUR", source)] if limit == MONEY[1] else []
                )

            seen = stated(
                claim, limit, cite=("sign",), kind="image", amounts=terms("sign")
            )
            split = stated(
                claim,
                limit,
                cite=("body", "small"),
                kind="both",
                amounts=terms("small"),
            )
            want = ("gift", limit)
            cases |= {
                f"joined · {limit}": (
                    ad(seen, ocr("sign", quoted(f"{claim} {limit}"))),
                    want,
                ),
                f"two quotes · {limit}": (
                    ad(seen, ocr("sign", quoted(claim, limit))),
                    want,
                ),
                f"post · {limit}": (
                    ad(
                        stated(claim, limit, amounts=terms("body")),
                        text=f"{claim} {limit}",
                    ),
                    want,
                ),
                f"post and picture · {limit}": (
                    ad(split, ocr("small", quoted(limit)), text=claim),
                    want,
                ),
            }
        self.every_route(cases)

    def test_B2_control_other_lines_do_not_limit_it(self):
        claim, _ = GUESTS
        other = "Atölyemiz deniz kenarında."
        want = ("gift", None)
        cases = {
            "in the post": (
                ad(stated(claim, not_terms=[other]), text=f"{claim} {other}"),
                want,
            ),
            "in the picture": (
                ad(
                    stated(claim, cite=("sign",), kind="image", not_terms=[other]),
                    ocr("sign", quoted(claim, other)),
                ),
                want,
            ),
        }
        self.every_route(cases)

    def test_B2_other_lines_with_a_number_do_not_limit_it(self):
        """Only somebody who read the ad can tell. The kit can't guess it."""
        claim, _ = MONEY
        other = "Seit 1985 am Hafen."
        want = ("gift", None)
        cases = {
            "in the post": (
                ad(stated(claim, not_terms=[other]), text=f"{claim} {other}"),
                want,
            ),
            "in the picture": (
                ad(
                    stated(claim, cite=("sign",), kind="image", not_terms=[other]),
                    ocr("sign", quoted(claim, other)),
                ),
                want,
            ),
            "in the button": (
                ad(
                    gift(claim, not_terms=["Seit 1985"], amounts=[]),
                    text=claim,
                    button="Seit 1985",
                ),
                want,
            ),
        }
        self.every_route(cases, routes=("assistant", "gemini"))

    def test_B2_two_restrictions_can_both_be_named(self):
        claim, limit = MONEY
        second = "Nur für neue Gäste."
        for join in ("\n", " … "):
            with self.subTest(join=join):
                offer = stated(
                    claim,
                    f"{limit}{join}{second}",
                    amounts=[
                        amount("minimum", "85 EUR"),
                        amount("restriction", second),
                    ],
                    not_terms=["Wir sind am Hafen."],
                )
                text = f"{claim} {limit} Wir sind am Hafen. {second}"
                row = ad(offer, text=text)
                self.open({"two": row})
                self.read("assistant", {"two": row})
                label = self.label()
                self.assertEqual(label["offer_status"], "available", label)
                for one in (limit, second):
                    self.assertIn(one, label["offer"]["condition"])

    def test_B2_control_another_card_says_something_about_another_thing(self):
        claim, _ = MONEY
        course = "Kurse ab 120 EUR."
        cards = (
            ocr("sign", quoted(claim)),
            ocr("other", quoted(course), 2),
        )
        seen = stated(claim, cite=("sign",), kind="image", not_terms=[course])
        self.every_route({"cards": (ad(seen, *cards, cards=2), ("gift", None))})

    def test_B2_control_a_restriction_is_never_taken_from_another_card(self):
        claim, _ = MONEY
        course = "Kurse ab 120 EUR."
        cards = (ocr("sign", quoted(claim)), ocr("other", quoted(course), 2))
        cite = ("sign", "other")
        seen = stated(
            claim,
            course,
            cite=cite,
            kind="image",
            amounts=[amount("minimum", "120 EUR", "other")],
        )
        self.every_route({"cards": (ad(seen, *cards, cards=2), OUT)})

    def test_B2_another_card_that_nobody_explained(self):
        claim, limit = GUESTS
        cards = (ocr("sign", quoted(claim)), ocr("other", limit, 2))
        seen = stated(claim, cite=("sign",), kind="image")
        self.every_route(
            {"cards": (ad(seen, *cards, cards=2), MENTION)},
            routes=("assistant", "gemini"),
        )

    def test_B2_the_groups_with_costs_name_only_the_whole_offers(self):
        """The answers about what works never count a withheld offer."""
        claim, limit = GUESTS
        whole = ad(stated(claim, limit), text=f"{claim} {limit}", bookings=9)
        part = ad(
            stated(claim, value="trial"),
            ocr("small", limit),
            text=claim,
            bookings=9,
        )
        # It takes five ads to see a pattern. Both offers would show one, if they counted.
        rows = {f"whole {n}": whole for n in range(1, 6)}
        rows |= {f"part {n}": part for n in range(1, 6)}
        rows |= {f"none {n}": ad(none(), bookings=1) for n in range(1, 11)}
        for route in ("assistant", "gemini"):
            with self.subTest(route=route):
                self.open(rows)
                self.read(route, rows)
                works = self.run_kit("ask-ads", "works")
                (offers,) = (one for one in works["lists"] if one["title"] == "Offers")
                good = {row["name"]: row for row in offers["worth_a_test"]}
                self.assertEqual(good["Gift"]["ads"], 5)
                # The spend of the first five ads: 14 days of 1.25, 2.25 and so on.
                self.assertEqual(good["Gift"]["spend"], "USD 227.50")
                self.assertNotIn("Trial", json.dumps(works))


# ---------------------------------------------------------------- B3 · another amount


class B3(Shop):
    CASES = {
        "headline": ad(
            stated(
                "Heute kostenlose Tasche.",
                "Mindestbestellwert 7 USD.",
                cite=("title", "body"),
                amounts=[amount("minimum", "7 USD", "title")],
            ),
            headline="Mindestbestellwert 75 USD.",
            text="Heute kostenlose Tasche.",
        ),
        "the right line is there, but called no term": ad(
            stated(
                "Heute kostenlose Tasche.",
                "Mindestbestellwert 7 USD.",
                cite=("title", "body"),
                amounts=[amount("minimum", "7 USD", "title")],
                not_terms=["Mindestbestellwert 75 USD."],
            ),
            headline="Mindestbestellwert 75 USD.",
            text="Heute kostenlose Tasche.",
        ),
        "the same sentence": ad(
            stated(
                "Free tote on orders over USD 7.",
                "orders over USD 7",
                amounts=[amount("minimum", "USD 7")],
            ),
            text="Free tote on orders over USD 75.",
        ),
        "picture": ad(
            stated(
                "本日トート無料。",
                "¥750以上",
                cite=("sign",),
                kind="image",
                amounts=[amount("minimum", "¥750", "sign")],
            ),
            ocr("sign", quoted("本日トート無料。", "¥7,500以上")),
        ),
        "thousand": ad(
            stated(
                "Ücretsiz çanta.",
                "1 TL üzeri siparişlerde.",
                amounts=[amount("minimum", "1 TL")],
            ),
            text="Ücretsiz çanta. 1.000 TL üzeri siparişlerde.",
        ),
    }

    def test_B3_a_yes_never_supplies_an_amount(self):
        for doubt in (dict(), dict(confidence=0.5)):
            cases = {}
            for key, row in self.CASES.items():
                cases[key] = row | dict(offer=row["offer"] | doubt), OUT
            routes = ("replace", "gemini") if doubt else LOADED
            with self.subTest(**doubt):
                self.every_route(cases, routes=routes)

    def test_B3_the_page_never_asks_about_another_amount(self):
        rows = self.CASES
        for route in ("assistant", "gemini"):
            with self.subTest(route=route):
                self.open(rows)
                self.read(route, rows)
                rows_ = [r for r in self.data()["check"] if r["key"] == "offer_type"]
                self.assertEqual(rows_, [])
                done = self.run_kit("save-labels")
                again = {row["ad"] for row in done["offers_to_reread"]}
                self.assertEqual(again, {*self.names.values()})

    def test_B3_a_new_ad_has_the_same_rule(self):
        for route in ("assistant", "gemini"):
            with self.subTest(route=route):
                done = self.draft(self.CASES["headline"], route)
                self.assert_draft(done, OUT)

    def test_B3_control_the_right_amount_counts(self):
        text = "Heute kostenlose Tasche."
        limit = "Mindestbestellwert 75 USD."
        whole = "Free tote on orders over USD 75."
        cases = {
            "headline": (
                ad(
                    stated(
                        text,
                        limit,
                        cite=("title", "body"),
                        amounts=[amount("minimum", "75 USD", "title")],
                    ),
                    headline=limit,
                    text=text,
                ),
                ("gift", limit),
            ),
            "one sentence": (
                ad(
                    stated(
                        whole,
                        "orders over USD 75",
                        amounts=[amount("minimum", "USD 75")],
                    ),
                    text=whole,
                ),
                ("gift", "orders over USD 75"),
            ),
            "picture": (
                ad(
                    stated(
                        "本日トート無料。",
                        "¥7,500以上",
                        cite=("sign",),
                        kind="image",
                        amounts=[amount("minimum", "¥7,500", "sign")],
                    ),
                    ocr("sign", quoted("本日トート無料。", "¥7,500以上")),
                ),
                ("gift", "¥7,500以上"),
            ),
        }
        self.every_route(cases)

    def test_B3_control_a_yes_settles_a_doubt_about_whole_evidence(self):
        claim, limit = MONEY
        reading = stated(
            claim, limit, confidence=0.55, amounts=[amount("minimum", "85 EUR")]
        )
        row = ad(reading, text=f"{claim} {limit}")
        for route in LOADED:
            with self.subTest(route=route):
                self.open({"unsure": row})
                self.read(route, {"unsure": row})
                (ask,) = (r for r in self.data()["check"] if r["key"] == "offer_type")
                self.assertEqual(ask["ads"], ["ad-001"])
                self.assertIn("85 EUR", ask["sentence"])
                self.run_kit("save-labels", "--agree", ask["answer"])
                self.follow({"unsure": ("gift", limit)}, {"unsure": row})


# -------------------------------------------------------- B4 · a yes and other facts


class B4(Shop):
    CLAIM = "Kostenlose Tasche heute."
    LIMIT = "Ab 85 EUR Einkauf."

    def reading(self, raw=LIMIT, condition=LIMIT, *, second=False, **more):
        """The post has the offer and its minimum. The picture repeats the minimum in
        a note without quotation marks, such as a reader types it."""
        cite = ("body", "small")
        offer = stated(
            self.CLAIM,
            condition,
            cite=cite,
            kind="both",
            confidence=0.55,
            amounts=[
                amount("minimum", "85 EUR" if condition == self.LIMIT else "95 EUR")
            ],
        )
        text = f"{self.CLAIM} {self.LIMIT}"
        return ad(
            offer | more, ocr("small", raw, 2 if second else 1), text=text, cards=2
        )

    def agreed(self, route="assistant", row=None):
        row = row or self.reading()
        self.open({"one": row})
        self.read(route, {"one": row})
        (ask,) = (r for r in self.data()["check"] if r["key"] == "offer_type")
        self.run_kit("save-labels", "--agree", ask["answer"])
        self.assert_label(self.label(), ("gift", self.LIMIT))
        return ask["answer"]

    def assert_gone(self, answer):
        """The old yes is over, also after a replay, an old overlay and a reload."""
        self.assertNotEqual(self.label()["state"], "sure", self.label())
        saved = self.path().read_bytes()
        with self.assertRaises(ValueError):
            self.run_kit("save-labels", "--agree", answer)
        self.assertEqual(self.path().read_bytes(), saved)
        record = self.record()
        record["versions"][0]["agreed"] = {"offer_type": answer.rpartition("=")[2]}
        self.path().write_text(json.dumps(record), encoding="utf8")
        self.reload()
        self.assertNotEqual(self.label()["state"], "sure", self.label())
        self.assertEqual(self.board()["ad-001"]["tags"]["offer_type"], "unclear")
        self.assertNotIn("gift", [g["id"] for g in self.offers()])

    def offers(self):
        return self.run_kit("next-briefs")["groups"]["Offers"]

    def test_B4_a_yes_ends_when_only_a_note_without_marks_changes(self):
        for route in ("assistant", "gemini"):
            with self.subTest(first=route):
                answer = self.agreed(route)
                self.read("assistant", {"one": self.reading("Ab 95 EUR Einkauf.")})
                self.assert_gone(answer)

    def test_B4_a_yes_ends_when_words_next_to_a_quote_change(self):
        """The minimum stands next to the quote, and nobody named it."""
        claim, limit = self.CLAIM, "Ab 85 EUR Einkauf"
        sign = lambda raw: ad(
            stated(claim, cite=("body", "sign"), kind="both", confidence=0.55),
            ocr("sign", f"{quoted(claim)} {raw}"),
            text=claim,
        )
        for route in ("assistant", "gemini"):
            with self.subTest(route=route):
                self.open({"one": sign(limit)})
                self.read(route, {"one": sign(limit)})
                # A yes for this one is already wrong. If the kit takes it, go on.
                for ticket in self.tickets(self.unit()):
                    answer = f"ad-001:offer_type={ticket}"
                    try:
                        self.run_kit("save-labels", "--agree", answer)
                    except ValueError:
                        continue
                self.read("assistant", {"one": sign("Ab 95 EUR Einkauf")})
                self.reload()
                self.assert_label(self.label(), MENTION)

    def test_B4_control_a_yes_ends_with_the_place_or_the_kind_of_the_source(self):
        other = {
            "another card": self.reading(second=True),
            "not in the picture": self.reading() | dict(notes=()),
            "another minimum": self.reading(condition="Ab 95 EUR Einkauf."),
            "another claim": self.reading(value="trial"),
        }
        other["not in the picture"]["offer"] = stated(
            self.CLAIM,
            self.LIMIT,
            confidence=0.55,
            amounts=[amount("minimum", "85 EUR")],
        )
        for key, row in other.items():
            with self.subTest(key):
                answer = self.agreed()
                self.read("assistant", {"one": row})
                self.assert_gone(answer)

    def test_B4_control_a_yes_ends_with_another_picture_or_card_order(self):
        for swap in ("order", "picture"):
            with self.subTest(swap):
                answer = self.agreed()
                media = self.ads / "media"
                one, two = media / "shelf-1-1.png", media / "shelf-1-2.png"
                if swap == "order":
                    first, second = one.read_bytes(), two.read_bytes()
                    one.write_bytes(second), two.write_bytes(first)
                else:
                    made.picture(two, 33)
                self.confirm()
                newest = self.record()["versions"][-1]
                self.assertIsNone(newest["vision"])
                self.assertFalse(newest.get("agreed"))
                name = "ad-001" + (f"-v{newest['n']}" if newest["n"] > 1 else "")
                late = answer.replace("ad-001:", f"{name}:")
                with self.assertRaises(ValueError):
                    self.run_kit("save-labels", "--agree", late)
                self.names["one"] = name
                self.read("assistant", {"one": self.reading()})
                # The same words about another file wait for a yes of their own.
                self.assertNotEqual(self.label(name)["state"], "sure")

    def test_B4_control_ids_and_their_order_are_no_new_facts(self):
        self.agreed()
        row = self.reading()
        before = self.offers()
        said = self.reply(row)
        names = {e["id"]: f"z{n}" for n, e in enumerate(said["evidence"])}
        text = json.dumps(said, ensure_ascii=False)
        for old, new in names.items():
            text = text.replace(f'"{old}"', f'"{new}"')
        said = json.loads(text)
        said["evidence"].reverse()
        said["axes"]["offer_type"]["evidence_ids"].reverse()
        said["axes"]["offer_type"]["confidence"] = 0.6
        path = codes.add(self.workspace, self.home / "again.json", {"ad-001": said})
        words = ("--labels", path, "--assistant", "claude", "--replace")
        done = self.run_kit("save-labels", *words)
        self.assert_label(self.label(), ("gift", self.LIMIT))
        self.assertEqual([r for r in done["ask"] if r["label"] == "Offers"], [])
        self.assertEqual(self.offers(), before)

    def test_B4_a_yes_about_a_new_ad_ends_too(self):
        for route in ("assistant", "gemini"):
            with self.subTest(first=route):
                done = self.draft(self.reading(), route)
                (ask,) = (row for row in done["ask"] if row["label"] == "Offers")
                answer = ask["if_yes"].split("--agree ")[1]
                self.run_kit("check-ad", "new-001", "--agree", answer)
                self.assert_label(self.new_label(), ("gift", self.LIMIT))
                self.read_draft(self.reading("Ab 95 EUR Einkauf."))
                self.assertNotEqual(self.new_label()["state"], "sure", self.new_label())
                with self.assertRaises(ValueError):
                    self.run_kit("check-ad", "new-001", "--agree", answer)
                self.run_kit("check-ad", "new-001")
                self.assertNotEqual(self.new_label()["state"], "sure")


# -------------------------------------------------------- B5 and B6 · “no offer”

SLOW = "Langsam malen heute. Dazu 40 % Rabatt. Bring deine Freunde mit."
SKIPS = "“Langsam malen heute. … Bring deine Freunde mit.”"
FILMED = ("title", "body", "button", "look-1", "tone")


class B5(Shop):
    def gaps(self):
        full = [0, 0, 1, 1]
        gone = lambda text: note("look-1", "pixels", text, 1, full)
        mute = note("tone", "sound", "Audio unavailable.", 1, None, (0, END))
        still = lambda state: states(("picture", 1, state))
        clip = lambda picture, sound: states(
            ("picture", 1, picture), ("sound", 1, sound)
        )
        moving = dict(film=True)
        two = dict(cards=2)
        both = (*ALL, "look-2")
        picture, sound = "picture|image|video", "sound|audio"
        return {
            "the picture was not there": (
                ad(none(), gone("Image unavailable."), looked=still("unavailable")),
                picture,
            ),
            "a part of the picture": (ad(none(), looked=still("partial")), picture),
            "a note that says nothing": (
                ad(none(), gone("The picture"), looked=still("unknown")),
                picture,
            ),
            "no word about the picture": (ad(none(), looked=[]), picture),
            "no sound": (
                ad(
                    none(*FILMED),
                    mute,
                    looked=clip("inspected", "unavailable"),
                    **moving,
                ),
                sound,
            ),
            "no word about the sound": (
                ad(none(*FILMED), looked=clip("inspected", "x")[:1], **moving),
                sound,
            ),
            "some frames of the film": (
                ad(none(*FILMED), looked=clip("partial", "inspected"), **moving),
                picture,
            ),
            "only the first card": (
                ad(none(*both), looked=still("inspected"), **two),
                "2|second",
            ),
            "the second card in part": (
                ad(
                    none(*both),
                    looked=states(
                        ("picture", 1, "inspected"), ("picture", 2, "partial")
                    ),
                    **two,
                ),
                "2|second",
            ),
        }

    def test_B5_material_that_nobody_saw_in_full_stays_unknown(self):
        cases = {key: (row, UNKNOWN) for key, (row, _) in self.gaps().items()}
        self.every_route(cases, routes=("assistant", "hosted", "gemini"))

    def test_B5_the_reason_names_the_material(self):
        rows = {key: row for key, (row, _) in self.gaps().items()}
        rows["skipped words"] = ad(none(), note("body", "primary", SKIPS), text=SLOW)
        says = {key: say for key, (_, say) in self.gaps().items()}
        says["skipped words"] = "post|text"
        for route in ("assistant", "gemini"):
            with self.subTest(route=route):
                self.open(rows)
                self.read(route, rows)
                for key, name in self.names.items():
                    with self.subTest(key):
                        why = self.label(name).get("why", "")
                        self.assertRegex(why, f"(?i){says[key]}")

    def test_B5_an_ellipsis_never_stands_for_what_it_skips(self):
        long = (
            "Yavaşça boyayın ve sırın kenarda kırılışını izleyin."
            " Bugün ücretsiz kupa. Sonra arkadaşlarınızla kıyıya inin."
        )
        first, last = "“Yavaşça boyayın ve sırın …", "arkadaşlarınızla kıyıya inin.”"
        cases = {
            "three dots in one quote": (
                ad(none(), note("body", "primary", SKIPS), text=SLOW),
                UNKNOWN,
            ),
            "in another language": (
                ad(none(), note("body", "primary", f"{first} {last}"), text=long),
                UNKNOWN,
            ),
            "in the headline": (
                ad(
                    none(),
                    note(
                        "title", "headline", "“Langsam malen heute ... bis zum Abend”"
                    ),
                    headline="Langsam malen heute, gratis Tee, bis zum Abend",
                ),
                UNKNOWN,
            ),
        }
        self.every_route(cases)

    def test_B5_a_sign_that_the_quote_leaves_out(self):
        cases = {}
        for sign in ("🆓", "🎟️", "🎁"):
            text = f"Langsam malen {sign} mit deinen Freunden"
            quote = "“Langsam malen mit deinen Freunden”"
            cases[sign] = ad(none(), note("body", "primary", quote), text=text), UNKNOWN
        cases["at the end"] = (
            ad(
                none(),
                note("body", "primary", "“Langsam malen mit Freunden”"),
                text="Langsam malen mit Freunden 🆓",
            ),
            UNKNOWN,
        )
        self.every_route(cases, routes=("assistant", "gemini"))

    def test_B5_control_borrowed_ids_and_early_material_stay_unknown(self):
        early = [
            note("look-1", "pixels", "Clay pots", 1, [0, 0, 1, 1], (0, 2000)),
            note("tone", "sound", "A quiet wheel", 1, None, (0, END)),
        ]
        cases = {
            "ids of other labels": (ad(none("title", "look-1")), UNKNOWN),
            "no post": (ad(none("title", "button", "look-1")), UNKNOWN),
            "one card of two": (ad(none(), cards=2), UNKNOWN),
            "the start of a film": (
                ad(
                    none("title", "body", "button", "early", "tone"),
                    early[0] | dict(id="early"),
                    early[1],
                    film=True,
                ),
                UNKNOWN,
            ),
            "a corner": (
                ad(
                    none("title", "body", "button", "corner"),
                    note("corner", "pixels", "A corner", 1, [0, 0, 0.3, 0.3]),
                ),
                UNKNOWN,
            ),
        }
        self.every_route(cases)

    def test_B5_a_new_ad_has_the_same_rule(self):
        cases = {
            "skipped words": ad(none(), note("body", "primary", SKIPS), text=SLOW),
            "a part of the picture": self.gaps()["a part of the picture"][0],
        }
        for route in ("assistant", "gemini"):
            for key, row in cases.items():
                with self.subTest(route=route, ad=key):
                    self.assert_draft(self.draft(row, route), UNKNOWN)

    def test_B5_an_offer_needs_the_same_look_at_the_picture(self):
        """The post says something for free. Its minimum can be in the picture."""
        claim, _ = GUESTS
        cases = {}
        for state in ("partial", "unavailable", "unknown"):
            looked = states(("picture", 1, state))
            cases[state] = ad(stated(claim), text=claim, looked=looked), MENTION
        cases["not said"] = ad(stated(claim), text=claim, looked=[]), MENTION
        self.every_route(cases, routes=("assistant", "gemini"))


class B6(Shop):
    def test_B6_control_a_checked_ad_without_an_offer(self):
        lines = (
            "Wir drehen jede Kanne langsam auf der Scheibe und lassen sie neun Tage"
            " trocknen, bevor sie in den Ofen kommt.",
            "Danach kommt die Glasur. Vier Farben stehen im Regal, und jede bricht am"
            " Rand ein wenig anders.",
            "Nimm eine Kanne in die Hand, bevor du dich entscheidest.",
        )
        long = " ".join(lines)
        whole = [note(f"part-{n}", "primary", quoted(x)) for n, x in enumerate(lines)]
        parts = [e["id"] for e in whole]
        two = [
            note(
                "body",
                "primary",
                quoted("Wir drehen jede Kanne langsam", "auf der Scheibe."),
            ),
        ]
        cases = {
            "one quote each": (ad(none()), ABSENT),
            "several notes for one text": (
                ad(
                    none("title", *parts, "button", "look-1"),
                    *whole,
                    text=long,
                    leave=("body",),
                ),
                ABSENT,
            ),
            "several quotes in one note": (ad(none(), *two), ABSENT),
            "no button": (
                ad(none("title", "body", "look-1"), button=""),
                ABSENT,
            ),
            "both cards": (ad(none(*ALL, "look-2"), cards=2), ABSENT),
            "a film with its sound": (ad(none(*FILMED), film=True), ABSENT),
            "another script": (
                ad(none(), headline="粘土を選ぶ", text="ろくろは静かに回ります。"),
                ABSENT,
            ),
        }
        self.every_route(cases)

    def test_B6_control_a_whole_offer_with_and_without_punctuation(self):
        cases = {}
        for said in ("Free first class", "İlk ders ücretsiz", "初回レッスン無料"):
            for end in ("", "!"):
                line = said + end
                offer = stated(line, value="trial")
                cases[f"post {line}"] = ad(offer, text=line), ("trial", None)
                offer = stated(line, value="trial", cite=("sign",), kind="image")
                cases[f"picture {line}"] = (
                    ad(offer, ocr("sign", quoted(line))),
                    ("trial", None),
                )
        self.every_route(cases)

    def test_B6_control_a_new_ad_without_an_offer(self):
        for route in ("assistant", "gemini"):
            with self.subTest(route=route):
                self.assert_draft(self.draft(ad(none()), route), ABSENT)

    def test_B6_control_low_confidence_in_a_checked_absence_stays_a_question(self):
        """Nothing is missing, so this is no gap that needs another look."""
        row = ad(none(sure=0.5))
        for route in ("assistant", "gemini"):
            with self.subTest(route=route):
                self.open({"unsure": row})
                self.read(route, {"unsure": row})
                self.assertEqual(self.label()["state"], "check")
                self.assertFalse(self.label().get("needs_evidence"))
                self.run_kit("save-labels", "--agree", "offer_type=none")
                self.follow({"unsure": ABSENT}, {"unsure": row})

    def test_B6_the_new_fields_are_kept(self):
        """Interface only: every route takes the new fields and saves them as given."""
        self.strict = True
        claim, other = "Bugün ücretsiz çanta.", "Atölyemiz deniz kenarında."
        row = ad(stated(claim, not_terms=[other]), text=f"{claim} {other}")
        for route in ("assistant", "hosted", "gemini"):
            with self.subTest(route=route):
                self.open({"one": row})
                self.read(route, {"one": row})
                vision = self.record()["versions"][0]["vision"]
                self.assertEqual(vision["inspection"], inspected(row))
                kept = vision["axes"]["offer_type"]["not_terms"]
                self.assertEqual(kept, [other, "Learn more", HEAD])
        with self.subTest(route="check-ad"):
            self.draft(row)
            self.assertEqual(self.new_unit()[0]["vision"]["inspection"], inspected(row))


# ------------------------------------------------------------ B7 · what was saved before

CLASS = "Free first class"


class B7(Shop):
    ROWS = {
        "none": ad(none()),
        "offer": ad(stated(CLASS, value="trial"), text=CLASS),
        "sure of both": ad(
            stated(*MONEY, confidence=0.55, amounts=[amount("minimum", "85 EUR")]),
            text=" ".join(MONEY),
        ),
    }

    def make_old(self, name, version, agreed=None):
        """The shape that earlier versions saved: no inspection and no other lines."""
        record = self.record(name)
        saved = record["versions"][0]
        saved["vision"].pop("inspection", None)
        saved["vision"]["prompt_version"] = version
        for key in ("not_terms", "ending", "amounts"):
            saved["vision"]["axes"]["offer_type"].pop(key, None)
        if agreed:
            saved["agreed"] = {"offer_type": agreed}
        self.path(name).write_text(json.dumps(record), encoding="utf8")
        return saved["vision"]

    def test_B7_old_records_lose_what_nobody_checked(self):
        for version in (
            "assistant-v4",
            PROMPT_VERSION,
            "evidence-v10",
            gemini.PROMPT_VERSION,
        ):
            with self.subTest(version=version):
                rows = self.ROWS
                self.open(rows)
                self.read("assistant", rows)
                old = {}
                for key, name in self.names.items():
                    unit = self.unit(name)
                    ticket = self.tickets(unit)[-1] if key == "sure of both" else None
                    old[name] = self.make_old(name, version, ticket)
                self.reload()
                offers = self.run_kit("next-briefs")["groups"]["Offers"]
                self.assertEqual([one["id"] for one in offers], [None])
                board = self.board()
                for key, name in self.names.items():
                    with self.subTest(key):
                        want = UNKNOWN if key == "none" else OUT
                        self.assert_label(self.label(name), want)
                        self.assertEqual(board[name]["tags"]["offer_type"], "unclear")
                        self.assertEqual(board[name]["tags"]["need"], "choose_clay")
                        # The old reading itself stays as it is.
                        self.assertEqual(
                            self.record(name)["versions"][0]["vision"], old[name]
                        )

    def test_B7_the_same_files_twice_change_nothing(self):
        rows = self.ROWS
        self.open(rows)
        self.read("assistant", rows)
        for name in self.names.values():
            self.make_old(name, "assistant-v5", "trial")
        self.reload()
        saved = {name: self.record(name) for name in self.names.values()}
        shown = [self.label(name) for name in self.names.values()]
        spent = self.run_kit("next-briefs")["groups"]["Offers"]
        for _ in range(2):
            self.confirm()
        after = {name: self.record(name) for name in self.names.values()}
        self.assertEqual(after, saved)
        self.assertEqual([self.label(name) for name in self.names.values()], shown)
        self.assertEqual(self.run_kit("next-briefs")["groups"]["Offers"], spent)
        self.assertEqual([one["id"] for one in spent], [None])

    def test_B7_control_a_fresh_reading_restores_only_what_it_supports(self):
        rows = self.ROWS
        self.open(rows)
        self.read("assistant", rows)
        for name in self.names.values():
            self.make_old(name, "assistant-v5")
        self.reload()
        fresh = {
            "none": ad(none("title", "look-1")),
            "offer": rows["offer"],
        }
        self.read("assistant", fresh)
        self.reload()
        self.assert_label(self.label(self.names["offer"]), ("trial", None))
        self.assert_label(self.label(self.names["none"]), UNKNOWN)
        self.assert_label(self.label(self.names["sure of both"]), OUT)

    # The history of a workspace, where 1.7.0 left out the notes.

    DAY = "2026-11-20"

    def history(self, row):
        self.open({"one": row})
        self.read("assistant", {"one": row})
        batch = json.loads((self.workspace / "ads/batch.json").read_text("utf8"))
        (unit,) = batch["units"]
        unit["vision"]["observed_at"] = "2026-11-10T09:00:00Z"
        batch["as_of"] = "2026-11-10T10:00:00Z"
        self.db = self.home / "history.sqlite"
        return batch

    def ingest(self, batch):
        done = ledger.ingest(self.db, *self.settings(), batch)
        return done["added"]["observations"]

    def tags(self):
        workspace = self.settings()[0]["workspace_id"]
        (row,) = ledger.snapshot(self.db, workspace, self.DAY)["revisions"]
        return {key: tag["value"] for key, tag in row["tags"].items()}

    def rows_saved(self):
        with closing(sqlite3.connect(self.db)) as con:
            sql = "SELECT stamp, payload FROM history WHERE kind='observation'"
            return con.execute(sql).fetchall()

    def old_history(self, batch):
        """The row as 1.7.0 wrote it: the sentence, and no note to check it against."""
        vision = deepcopy(batch["units"][0]["vision"])
        vision["axes"]["offer_type"].pop("not_terms", None)
        vision["axes"]["offer_type"].pop("amounts", None)
        keep = ("id", "source", "part", "start_ms", "end_ms", "box")
        about = ("source", "model_ref", "prompt_version", "observed_at", "locale")
        payload = dict(
            audit_version="evidence-v1",
            observation={k: vision[k] for k in (*about, "taxonomy_version")},
            tags=vision["axes"],
            segments=vision["segments"],
            evidence=[{k: e[k] for k in keep} for e in vision["evidence"]],
        )
        with closing(sqlite3.connect(self.db)) as con, con:
            con.execute(
                "UPDATE history SET payload=? WHERE kind='observation'",
                (json.dumps(payload),),
            )

    def test_B7_the_history_withholds_an_old_offer(self):
        for key, row in (
            ("offer", self.ROWS["offer"]),
            ("a minimum that nobody named", uncovered(*MONEY)["offer in the post"]),
        ):
            with self.subTest(key):
                batch = self.history(row)
                self.assertEqual(self.ingest(batch), 1)
                self.old_history(batch)
                saved = self.rows_saved()
                self.assertIn(self.tags().get("offer_type"), (None, "unclear"))
                self.assertEqual(self.tags()["need"], "choose_clay")
                # The same reading again is the same row, and it adds no certainty.
                self.assertEqual(self.ingest(batch), 0)
                self.assertEqual(self.rows_saved(), saved)
                self.assertIn(self.tags().get("offer_type"), (None, "unclear"))

    def test_B7_the_history_withholds_an_old_absence(self):
        batch = self.history(self.ROWS["none"])
        self.ingest(batch)
        self.old_history(batch)
        self.assertIn(self.tags().get("offer_type"), (None, "unclear"))
        self.assertEqual(self.tags()["need"], "choose_clay")

    def test_B7_control_a_fresh_reading_enters_the_history_once(self):
        batch = self.history(self.ROWS["offer"])
        self.ingest(batch)
        self.old_history(batch)
        fresh = deepcopy(batch)
        fresh["units"][0]["vision"]["observed_at"] = "2026-11-12T09:00:00Z"
        fresh["as_of"] = "2026-11-12T10:00:00Z"
        self.assertEqual([self.ingest(fresh), self.ingest(fresh)], [1, 0])
        self.assertEqual(len(self.rows_saved()), 2)
        self.assertEqual(self.tags()["offer_type"], "trial")
        self.assertEqual(self.tags()["need"], "choose_clay")


# ------------------------------------------------- B8 · denied, ended and active offers


class B8(Shop):
    DENIED = "Bugün ücretsiz çanta yok."
    ENDED = "Die kostenlose Tasche gab es nur bis Mai."
    ACTIVE = "Kostenlose Tasche zu jeder Kanne."

    def test_B8_a_denied_or_ended_offer_never_counts(self):
        cases = {}
        for key, line in (("denied", self.DENIED), ("ended", self.ENDED)):
            for sure in (0.96, 0.5):
                offer = stated(line, offers_now="no", confidence=sure)
                cases[f"{key}, post, {sure}"] = ad(offer, text=line), OUT
                seen = offer | dict(evidence_ids=["sign"], source_kind="image")
                cases[f"{key}, picture, {sure}"] = (
                    ad(seen, ocr("sign", quoted(line))),
                    OUT,
                )
        self.every_route(cases)

    def test_B8_half_of_a_denial_never_counts(self):
        """The reader calls it an offer and leaves out the word that denies it."""
        half = "Bugün ücretsiz çanta"
        cases = {
            "post": (ad(stated(half), text=self.DENIED), OUT),
            "picture": (
                ad(
                    stated(half, cite=("sign",), kind="image"),
                    ocr("sign", quoted(self.DENIED)),
                ),
                OUT,
            ),
        }
        self.every_route(cases)

    def test_B8_control_the_active_offer_counts_next_to_them(self):
        cases = {}
        for sure in (0.81, 0.96, 1):
            offer = stated(
                self.ACTIVE,
                "zu jeder Kanne",
                amounts=[amount("restriction", "zu jeder Kanne")],
                confidence=sure,
            )
            cases[f"active {sure}"] = (
                ad(offer, text=self.ACTIVE),
                ("gift", "zu jeder Kanne"),
            )
        cases["none"] = ad(none()), ABSENT
        self.every_route(cases)

    def outcome(self, name):
        row = self.label(name)
        keys = ("value", "state", "offer_status", "evidence_state", "descriptive_value")
        return {key: row.get(key) for key in keys} | dict(asks="answer" in row)

    def test_B8_the_same_facts_have_the_same_outcome_in_every_route(self):
        claim, limit = GUESTS
        rows = {
            "active": ad(
                stated(
                    self.ACTIVE,
                    "zu jeder Kanne",
                    amounts=[amount("restriction", "zu jeder Kanne")],
                ),
                text=self.ACTIVE,
            ),
            "unsure": ad(
                stated(
                    self.ACTIVE,
                    "zu jeder Kanne",
                    amounts=[amount("restriction", "zu jeder Kanne")],
                    confidence=0.5,
                ),
                text=self.ACTIVE,
            ),
            "denied": ad(stated(self.DENIED, offers_now="no"), text=self.DENIED),
            "ended": ad(stated(self.ENDED, offers_now="no"), text=self.ENDED),
            "nobody can tell": ad(
                stated(
                    self.ACTIVE,
                    "zu jeder Kanne",
                    amounts=[amount("restriction", "zu jeder Kanne")],
                    offers_now="unclear",
                ),
                text=self.ACTIVE,
            ),
            "another amount": B3.CASES["headline"],
            "a line left out": uncovered(claim, limit)["two quotes in one note"],
            "none": ad(none()),
            "none in part": ad(none("title", "look-1")),
        }
        found, after = {}, {}
        for route in LOADED:
            self.open(rows)
            self.read(route, rows)
            found[route] = {k: self.outcome(n) for k, n in self.names.items()}
            # Then somebody says yes to everything that they can say yes to.
            for row in [r for r in self.data()["check"] if r["key"] == "offer_type"]:
                self.run_kit("save-labels", "--agree", row["answer"])
            after[route] = {k: self.outcome(n) for k, n in self.names.items()}
        for route in LOADED[1:]:
            for key in rows:
                with self.subTest(route=route, ad=key):
                    self.assertEqual(found[route][key], found["assistant"][key])
                    self.assertEqual(after[route][key], after["assistant"][key])

    def test_B8_a_yes_can_settle_what_the_reader_could_not_tell(self):
        """All the evidence is there. Only its meaning was in doubt."""
        limit = "zu jeder Kanne"
        offer = stated(
            self.ACTIVE,
            limit,
            amounts=[amount("restriction", limit)],
            offers_now="unclear",
        )
        row = ad(offer, text=self.ACTIVE)
        for route in LOADED:
            with self.subTest(route=route):
                self.open({"one": row})
                self.read(route, {"one": row})
                self.assert_label(self.label(), MENTION)
                asked = [r for r in self.data()["check"] if r["key"] == "offer_type"]
                self.assertEqual(len(asked), 1)
                self.run_kit("save-labels", "--agree", asked[0]["answer"])
                self.follow({"one": ("gift", limit)}, {"one": row})

    def test_B8_a_new_ad_with_a_denial(self):
        row = ad(stated(self.DENIED, offers_now="no"), text=self.DENIED)
        for route in ("assistant", "gemini"):
            with self.subTest(route=route):
                self.assert_draft(self.draft(row, route), OUT)

    def test_B8_control_another_label_changes_no_offer(self):
        row = ad(
            stated(
                self.ACTIVE,
                "zu jeder Kanne",
                amounts=[amount("restriction", "zu jeder Kanne")],
            ),
            text=self.ACTIVE,
        )
        self.open({"one": row})
        self.read("assistant", {"one": row})
        before = self.label()
        said = self.reply(row)
        said["axes"]["visual_format"]["value"] = "step_sequence"
        path = codes.add(self.workspace, self.home / "other.json", {"ad-001": said})
        words = ("--labels", path, "--assistant", "claude", "--replace")
        self.run_kit("save-labels", *words)
        self.assertEqual(self.label(), before)
        self.assertEqual(self.label(key="visual_format")["value"], "step_sequence")
