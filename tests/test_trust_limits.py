"""Second repair round: designer briefs, offers, reused cards and what to read again.

Independent acceptance tests, written from the contract. Everything is fictional, and no
model or network is used.
"""

import json
import os
import re
import shlex
from unittest.mock import patch

import kit
from full_reading import amount, looked_at
from new_case import scene
from test_gemini import message, wire_reply
from test_new_ad_comparison import (
    BOWL,
    BUTTON,
    HEAD,
    HILL,
    MUG,
    TEXT,
    TURNED,
    Pair,
)
from test_designer_handoff import BRIEF, EXAMPLE, Topics
from test_offer_evidence import (
    EVERY,
    OPENING,
    ROUTES,
    TAX,
    Offers,
    asked,
    everything,
    label,
    pictured,
    quoted,
    said,
    spot,
    tag,
    tagged,
)
from test_offer_commands import HEADLINE, POST, Studio, gift, none, sign

from src.creative_signal import gemini
from src.creative_signal.vision_audit import audit_unit

# ----------------------------------------------------------- A. the designer brief

AMOUNTS = (
    "CPA for 2050 leads",
    "CPA in 2031 dollars",
    "CPA since May 2031",
    "cost-per-lead 2050",
    "Leads cost $12 each",
    "We spent $4,200 this week",
    "Kosten pro Buchung 9,57 €",
)
# The same kind in other words.
MORE = (
    "CPL for 2040 sign-ups",
    "CPA in 2044 euros",
    "ROAS of 3.4 since June 2031",
    "cost-per-booking 2045",
    "Bookings cost €14 each",
    "We spent 3,900 € last month",
    "Kosten pro Lead 12,40 €",
)
# The sheet shows the name of an audience, and a name has only letters and digits.
GROUPS = (
    "cpa_for_2050_leads",
    "cpa_in_2031_dollars",
    "cpa_since_may_2031",
    "cost_per_lead_2050",
    "leads_cost_12_dollars_each",
    "we_spent_4200_this_week",
    "kosten_pro_buchung_957_euro",
    "cpl_for_2040_sign_ups",
    "bookings_cost_14_euros_each",
    "roas_of_3_since_june_2031",
)
LINES = ("title", "message", "show", "check")
WRITTEN = ("A booking cost us 2050 last month.", "We spent $4,200 on this.")
WRITTEN_MORE = ("A lead cost us 2045 in spring.", "We spent €3,900 on these ads.")
UNSURE = "Does the order cost more than $19.99?"


def shown(words):
    """The name of a group as people read it."""
    return words if " " in words else words.replace("_", " ")


class Lines(Topics):
    """Briefs with any words as the question, as the audience or as a written line."""

    def briefs(self, rows):
        """Like `make`, but several rows can share one question."""
        topics = json.loads((EXAMPLE / "topics.json").read_text("utf8"))
        asks, briefs = {}, []
        for n, row in enumerate(rows, 1):
            row = dict(row)
            words = row.pop("question", f"Can {n + 1} people come at once?")
            row["question"] = asks.setdefault(words, f"asked_{n}")
            row = dict(message=f"Message {n}.", show=f"Picture {n}.") | row
            if row.get("audience", BRIEF["audience"]) not in topics["audiences"]:
                topics["audiences"].append(row["audience"])
            briefs.append(BRIEF | row)
        topics["needs"] |= {key: words for words, key in asks.items()}
        self.run_kit("save-topics", self.give("topics.json", topics))
        for n in range(0, len(briefs), 10):
            path = self.give("briefs.json", dict(briefs=briefs[n : n + 10]))
            self.run_kit("next-briefs", "--briefs", path, "--assistant", "me")
        names = [f"brief-{n:03d}" for n in range(1, len(briefs) + 1)]
        self.run_kit("next-briefs", "--choose", *names)
        return names

    def row(self, line, words):
        return {line: [words] if line == "check" else words}

    def stay_in(self, line, every):
        for name, words in zip(self.briefs([self.row(line, w) for w in every]), every):
            with self.subTest(line=line, words=words):
                numbers = re.findall(r"\d[\d.,]*", words) if line == "audience" else ()
                self.held(name, words, *numbers)

    def go_out(self, line, every):
        for name, words in zip(self.briefs([self.row(line, w) for w in every]), every):
            with self.subTest(line=line, words=words):
                self.out(name, words)

    def out(self, name, words):
        """The person reads these words in the brief. Nothing goes out."""
        found = self.handed(name)
        brief = {k: v for k, v in found.brief.items() if k != "private"}
        said = json.dumps([brief, found.brief["private"]["given"]], ensure_ascii=False)
        self.assertIn(shown(words).casefold(), said.casefold())
        return found


class AmountsInTopics(Lines):
    def test_in_a_question(self):
        self.stay_in("question", AMOUNTS + MORE)

    def test_in_an_audience(self):
        self.stay_in("audience", GROUPS)


class AmountsInTitles(Lines):
    def test_in_a_title(self):
        self.stay_in("title", AMOUNTS + MORE + WRITTEN + WRITTEN_MORE)

    def test_in_a_message(self):
        self.stay_in("message", AMOUNTS + MORE + WRITTEN + WRITTEN_MORE)


class AmountsInLines(Lines):
    def test_in_what_people_see(self):
        self.stay_in("show", AMOUNTS + MORE + WRITTEN + WRITTEN_MORE)

    def test_in_what_to_check(self):
        self.stay_in("check", AMOUNTS + MORE + WRITTEN + WRITTEN_MORE)


class StaysReadable(Lines):
    """Controls: a customer who asks, a year and a number of people."""

    def test_a_customer_who_asks_for_themself(self):
        self.go_out(
            "question",
            [
                "What does a purchase cost me in 2026?",
                "Can I pay $45.50 per booking?",
                "What will a booking cost me in 2028?",
                "Can I pay €32.50 per order?",
            ],
        )

    def test_a_price_question(self):
        self.go_out(
            "question",
            ["Is $45 too much for a class?", "Is €60 too much for two evenings?"],
        )

    def test_years_and_numbers_of_people(self):
        self.go_out(
            "question",
            ["Which glazes come back in 2028?", "Can 12 people come in 2027?"],
        )
        self.setUp()
        self.go_out("audience", ["families_of_5", "people_who_started_in_2024"])

    def test_the_same_in_a_written_line(self):
        for line in LINES:
            with self.subTest(line):
                self.setUp()
                self.go_out(line, ["A table for 12 people", "New glazes in 2027"])


class Approving(Lines):
    """Approved words are kept for one brief, and they don't open any route."""

    def settled(self, line, words, group=None):
        (name,) = self.briefs([{line: group or words}])
        self.assertEqual(self.handed(name).brief["private"]["given"], {})
        self.approve(name, **{line: words})
        found = self.out(name, words)
        self.assertEqual(found.brief["private"]["given"], {line: words})

    def test_exactly_these_words_as_a_question(self):
        for words in (UNSURE, "Will an order cost more than €24.90?"):
            with self.subTest(words):
                self.setUp()
                self.settled("question", words)

    def test_exactly_these_words_as_an_audience(self):
        for group, words in (
            ("orders_over_20_dollars", "orders over 20 dollars"),
            ("orders_over_20_dollars", "People whose order costs more than $19.99"),
        ):
            with self.subTest(words):
                self.setUp()
                self.settled("audience", words, group)

    def two(self, line, words):
        """Two briefs about one topic."""
        other = dict(title="A shelf of cups", visual_format="flat_lay")
        other |= dict(show="One shelf from the front.", message="Pick your own cup.")
        first = dict(question="Is a class a nice evening?") | {line: words}
        return self.briefs([first, first | other])

    def topics(self):
        brand = json.loads((self.workspace / "brand.json").read_text("utf8"))
        return {k: brand[k] for k in ("needs", "audiences", "audience_labels")}

    def test_other_words_are_only_for_that_brief(self):
        for line, words, new in (
            ("question", "Is a class a nice evening?", "Is an evening here fun?"),
            ("audience", "people_with_time", "People who like clay"),
        ):
            with self.subTest(line):
                self.setUp()
                one, two = self.two(line, words)
                self.out(one, words)
                topics, before = self.topics(), self.handed(two)
                self.approve(one, **{line: new})
                found = self.out(one, new)
                self.assertEqual(found.brief["private"]["given"], {line: new})
                self.assertEqual(self.handed(two), before)
                self.assertEqual(self.topics(), topics)

    def test_other_words_for_a_line_that_stays_in(self):
        for line, words, new in (
            ("question", "CPA for 2050 leads", "Is an evening here fun?"),
            ("audience", "leads_cost_12_dollars_each", "People who like clay"),
        ):
            with self.subTest(line):
                self.setUp()
                one, two = self.two(line, words)
                topics = self.topics()
                self.approve(one, **{line: new})
                found = self.out(one, new)
                self.assertEqual(found.brief["private"]["given"], {line: new})
                self.held(two, words)
                self.assertEqual(self.topics(), topics)

    def test_the_same_words_are_approved_for_one_brief_alone(self):
        one, two = self.two("question", UNSURE)
        before = self.handed(two)
        self.approve(one, question=UNSURE)
        self.out(one, UNSURE)
        self.assertEqual(self.handed(two), before)


# --------------------------------------------------------------------- B. offers


class NumberBehindAnOffer(Offers):
    CASES = (
        ("Free trimming tool.", "With any order over $90."),
        ("Free linen pouch.", "From 3 tins of tea on."),
    )

    def offer(self, route, claim, rest, condition=None):
        spots = [spot("ocr", quoted(f"{claim} {rest}"))]
        counted = {
            "With any order over $90.": amount("minimum", "$90", "spot-1"),
            "From 3 tins of tea on.": amount("quantity", "3 tins", "spot-1"),
        }
        terms = [counted[rest]] if condition else []
        unit = pictured(route, spots, condition, sentence=claim, amounts=terms)
        # The label doesn't say what the other words in the picture mean.
        lines = unit["vision"]["axes"]["offer_type"]["not_terms"]
        lines[:] = [line for line in lines if line not in (claim, rest)]
        return unit

    def test_nobody_named_the_condition(self):
        for route in ROUTES:
            for claim, rest in self.CASES:
                with self.subTest(route, rest=rest):
                    unit = self.offer(route, claim, rest)
                    row = label(unit)
                    self.assertNotEqual(row["state"], "sure", row)
                    self.assertNotEqual(row["offer_status"], "available")
                    self.assertNotIn(
                        "offer_type", audit_unit(unit, 0.8)["eligible_axes"]
                    )
                    self.assertIn(rest.rstrip("."), row["why"])
                    self.assertEqual(asked(unit), [])

    def test_a_yes_cannot_name_it_either(self):
        """Changed in 1.7.0: a yes stands for no line that nobody explained."""
        for route in ROUTES:
            with self.subTest(route):
                unit = self.offer(route, *self.CASES[0])
                yes = label(unit, agreed={"offer_type": label(unit)["answer"]})
                self.assertEqual(yes["offer_status"], "unverified")

    def test_with_the_condition(self):
        for route in ROUTES:
            for claim, rest in self.CASES:
                with self.subTest(route, rest=rest):
                    unit = self.offer(route, claim, rest, rest.rstrip("."))
                    self.assert_available(unit)

    def test_control_words_without_a_number_or_nothing(self):
        for route in ROUTES:
            for rest in ("Kiln Leaf.", ""):
                with self.subTest(route, rest=rest):
                    spots = [spot("ocr", quoted(f"Free linen pouch. {rest}".strip()))]
                    self.assert_available(pictured(route, spots))


class QuestionAboutANumber(Studio):
    """The same through the commands and on the page."""

    posts = (POST, POST)

    def write(self, *posts):
        super().write(*posts)
        for n in range(1, len(posts) + 1):
            sign(self.ads / f"media/ad-{n}.png", f"Free trimming tool {n}")

    def test_the_person_reads_the_words(self):
        claim, rest = "Free trimming tool.", "With any order over $90"
        offer = gift(claim, ids=("sign",)) | dict(source_kind="image")
        named = dict(condition=rest, amounts=[amount("minimum", "$90", "sign")])
        path = self.write_reply({"ad-001": offer, "ad-002": offer | named})
        replies = json.loads(path.read_text("utf8"))
        for reply in replies.values():
            box = [0.1, 0.4, 0.7, 0.6]
            note = quoted(f"{claim} {rest}.")
            reply["evidence"].append(
                dict(id="sign", part=1, box=box, source="ocr", note=note)
            )
        path.write_text(json.dumps(replies), encoding="utf8")
        self.run_kit("save-labels", "--labels", path, "--assistant", "claude")
        self.assertEqual(self.groups()["gift"]["ads"], ["ad-002"])
        self.assertEqual(self.row("ad-002")["offer_status"], "available")
        self.assertNotEqual(self.row()["offer_status"], "available")
        self.assertIn(rest, self.row()["why"])
        (row,) = self.run_kit("save-labels")["offers_to_reread"]
        self.assertEqual(row["ad"], "ad-001")
        self.assertIn(rest, json.dumps(row, ensure_ascii=False))


class AfterTheOffer(Offers):
    BARE = "Free apron this week"
    TAILS = (
        "\n#pottery",
        "\n#pottery #clay",
        " #pottery",
        "\n@kilnleaf",
        "\nhttps://kilnleaf.example/apron",
        "\n#pottery @kilnleaf https://kilnleaf.example",
        "\n\n@kilnleaf\n#pottery",
    )
    POINTS = ("👉", "➡", "➡️", "👇", "👇🏽", "👉👉")

    def ad(self, route, tail, sentence=BARE, **more):
        post = f"{OPENING}\n{sentence}{tail}"
        return said(route, sentence, post=post, **more)

    def test_only_tags_names_or_links_follow(self):
        for route in ROUTES:
            for tail in self.TAILS:
                with self.subTest(route, tail=tail):
                    self.assert_does_not_count(self.ad(route, tail))
                with self.subTest(route, tail=tail, control="complete"):
                    # A tag in the same line belongs to what the labeller quotes.
                    ad = ("", self.BARE + tail) if tail[0] == " " else (tail,)
                    self.assert_available(self.ad(route, *ad, ending="complete"))

    def test_it_ends_in_a_pointing_emoji(self):
        for route in ROUTES:
            for point in self.POINTS:
                sentence = f"{self.BARE} {point}"
                with self.subTest(route, point=point):
                    self.assert_does_not_count(self.ad(route, "", sentence))
                with self.subTest(route, point=point, left_out_of="the sentence"):
                    self.assert_does_not_count(self.ad(route, f" {point}"))
                with self.subTest(route, point=point, control="complete"):
                    unit = self.ad(route, "", sentence, ending="complete")
                    self.assert_available(unit)

    def test_an_emoji_that_points_to_a_link(self):
        for route in ROUTES:
            with self.subTest(route):
                tail = " 👉 https://kilnleaf.example/apron"
                self.assert_does_not_count(self.ad(route, tail))

    def test_control_a_sentence_with_an_ending(self):
        for route in ROUTES:
            for sentence, tail in (
                (f"{self.BARE} 🎉", ""),
                (f"{self.BARE} 🎉", "\n#pottery"),
                (f"{self.BARE}.", "\n#pottery @kilnleaf"),
                (f"{self.BARE}!", "\n@kilnleaf"),
            ):
                with self.subTest(route, sentence=sentence, tail=tail):
                    self.assert_available(self.ad(route, tail, sentence))

    def test_control_an_ordinary_line_after_it(self):
        for route in ROUTES:
            for tail in (
                "\nCome by on Sunday.",
                "\nCome by on Sunday. #pottery",
                "\n#pottery\nCome by on Sunday.",
            ):
                with self.subTest(route, tail=tail):
                    self.assert_available(self.ad(route, tail))


class OnlyEmoji(Offers):
    WORDS = "🏺🎉🏺"

    def none(self, route, note):
        evidence = everything(post=self.WORDS)
        evidence["body"]["note"] = note
        offer = tag("none", 0.96, *EVERY)
        return tagged(route, offer, post=self.WORDS, evidence=evidence)

    def test_quoted_exactly(self):
        for route in ROUTES:
            with self.subTest(route):
                self.assert_no_offer(self.none(route, quoted(self.WORDS)))

    def test_not_quoted(self):
        for route in ROUTES:
            for note in (
                "Three emoji and no words",
                self.WORDS,
                quoted("🎁🎁🎁"),
                quoted("🏺"),
                quoted("Three emoji"),
            ):
                with self.subTest(route, note=note):
                    self.assert_open(self.none(route, note), "post|text")

    def test_not_cited(self):
        ids = tuple(name for name in EVERY if name != "body")
        for route in ROUTES:
            with self.subTest(route):
                unit = tagged(route, tag("none", 0.96, *ids), post=self.WORDS)
                self.assert_open(unit, "post|text")


# ------------------------------------------------------------------ C. check-ad


class Cards(Pair):
    def beside(self, ran, new, labels):
        """What both places say about these cards next to those that ran."""
        self.setUp()
        shown = {
            kind: scene(self.home / f"scene-{kind}.png", kind)
            for kind in ("door", "stripes", "rings", "stairs")
        }
        files = [f"card-{n}.png" for n in range(1, len(ran) + 1)]
        here = {name.replace(".", "_"): shown[k] for name, k in zip(files, ran)}
        self.ran(self.row(Files="|".join(files)), **here)
        if labels:
            self.label("ad-001", parts=len(ran))
        result = self.draft(*(shown[kind] for kind in new))
        if labels:
            result = self.label("new-001", parts=len(new))
        return self.look(result)[0]

    def all_are(self, artwork, *cases):
        # Without labels, the kit gives no answer about ads that share nothing.
        for ran, new in cases:
            for labels in (True,) if artwork == "new" else (False, True):
                with self.subTest(ran=ran, new=new, labels=labels):
                    self.assertEqual(self.beside(ran, new, labels), artwork)

    def test_the_same_cards_in_another_order(self):
        self.all_are(
            "near",
            (("door", "stripes"), ("stripes", "door")),
            (("door", "stripes", "rings"), ("rings", "door", "stripes")),
        )

    def test_one_card_comes_back(self):
        self.all_are(
            "near",
            (("door", "stripes"), ("door", "rings")),
            (("door", "stripes"), ("rings", "stripes")),
            (("door", "stripes"), ("rings", "door")),
            (("door", "stripes"), ("stripes",)),
            (("door",), ("rings", "door")),
        )

    def test_control_the_same_cards(self):
        self.all_are("same", (("door", "stripes"), ("door", "stripes")))

    def test_control_entirely_new(self):
        self.all_are(
            "new",
            (("door", "stripes"), ("rings", "stairs")),
            (("door",), ("rings",)),
            (("door", "stripes"), ("rings",)),
        )

    def test_control_another_picture_in_the_same_design(self):
        for name, picture in (("mug", MUG), ("hill", HILL), ("turned", TURNED)):
            with self.subTest(name):
                self.setUp()
                self.ran(**{"ad-1_png": BOWL})
                self.label("ad-001")
                self.draft(picture)
                self.assertEqual(self.look(self.label("new-001"))[0], "new")


class WithoutPermission(Pair):
    def setUp(self):
        super().setUp()
        self.ran(**{"ad-1_png": BOWL})

    def commands(self, result):
        return (result.get("to_compare_message") or {}).get("commands", [])

    def clean(self, result):
        """No command says yes for the person, and none lists the new ad to label."""
        self.assertEqual(self.pair(result)["message"], "unknown")
        for line in self.commands(result):
            with self.subTest(line.replace(str(self.workspace), "…")):
                self.assertNotRegex(line, r"--permission[ =]yes")
                words = shlex.split(line)
                about = "new-001" in words and any("label" in w for w in words)
                self.assertFalse(about, line)
                at = next(n for n, w in enumerate(words) if w.endswith("kit.py"))
                if {"FILE", "…"} & {*words}:
                    continue
                try:
                    done = kit.execute(kit.parser().parse_args(words[at + 1 :]))
                except ValueError:
                    continue
                names = [one["ad"] for one in done.get("to_label", ())]
                self.assertNotIn("new-001", names)

    def test_control_with_permission_the_new_ad_can_be_labelled(self):
        lines = self.commands(self.draft(BOWL))
        self.assertTrue([x for x in lines if "new-001" in x and "label" in x], lines)

    def test_a_no_later(self):
        self.draft(BOWL)
        self.clean(self.checked("new-001", "--permission", "no"))

    def test_a_no_from_the_start(self):
        path = self.save(BOWL, self.home / "ours.png")
        words = ("--headline", HEAD, "--text", TEXT, "--button", BUTTON)
        self.clean(self.checked(path, *words, "--permission", "no"))

    def test_a_no_when_the_other_ad_has_labels(self):
        self.label("ad-001")
        self.draft(BOWL)
        self.clean(self.checked("new-001", "--permission", "no"))


# --------------------------------------------------- D. offers to read again, Gemini


class Gemini(Studio):
    """A workspace that labels with Gemini. Every reply is made up here."""

    posts = (POST, POST, POST)

    def setUp(self):
        super().setUp()
        self.enterContext(patch.dict(os.environ, {"GEMINI_API_KEY": "fake-token"}))
        self.run_kit("save-labels", "--with", "gemini")

    def agent(self, *answers):
        """One reply for each ad, in their order. Each has the evidence of its “none”."""
        replies = []
        for ids in answers:
            evidence = everything(HEADLINE, POST, "Learn more")
            axes = {name: tag() for name in TAX["axes"]}
            axes["offer_type"] = tag("none", 0.95, *ids)
            tags = {name: tag() for name in TAX["frames"]}
            tags["layout"] = tag("full_bleed", 0.95, "art-1")
            part = dict(part=1, start_ms=None, end_ms=None, tags=tags)
            vision = dict(axes=axes, segments=[part], evidence=[*evidence.values()])
            wire = wire_reply(dict(vision=vision)) | dict(offer_context=None)
            wire["inspection"] = looked_at([dict(media="image")])
            replies.append(message(json.dumps(wire)))
        with patch.object(gemini, "_post", side_effect=replies) as sent:
            words = ("tag-batch", "--model", "gemini-test.0")
            code = self.run_kit(*words)["confirmation"]
            done = self.run_kit(*words, "--allow-upload", "--confirm", code)
        self.assertEqual(done["status"], "complete")
        self.assertEqual(sent.call_count, len(answers))

    def test_an_offer_without_proof(self):
        self.agent(EVERY, ("art-1",), ("body", "art-1"))
        self.assertEqual(self.row("ad-002")["offer_status"], "unknown")
        done = self.run_kit("save-labels")
        self.assertIn("offers_to_reread", done)
        rows = {row["ad"]: row["why"] for row in done["offers_to_reread"]}
        self.assertEqual({*rows}, {"ad-002", "ad-003"})
        self.assertTrue(all(rows.values()))

    def test_nothing_to_read_again(self):
        self.agent(EVERY, EVERY, EVERY)
        self.assertEqual(self.row()["offer_status"], "not_offered")
        self.assertNotIn("offers_to_reread", self.run_kit("save-labels"))

    def test_before_there_are_any_labels(self):
        self.assertNotIn("offers_to_reread", self.run_kit("save-labels"))

    def test_labels_from_an_assistant_before_the_change_to_gemini(self):
        """The list is about the ads, not about who labels from now on."""
        full = none("title", "body", "button", "look")
        path = self.write_reply(
            {"ad-001": none("look"), "ad-002": full, "ad-003": full}
        )
        self.run_kit("save-labels", "--with", "assistant")
        self.run_kit("save-labels", "--labels", path, "--assistant", "claude")
        self.run_kit("save-labels", "--with", "gemini")
        done = self.run_kit("save-labels")
        self.assertIn("offers_to_reread", done)
        self.assertEqual([row["ad"] for row in done["offers_to_reread"]], ["ad-001"])


# Unittest would run the tests of these a second time here.
del Topics, Offers, Studio, Pair
