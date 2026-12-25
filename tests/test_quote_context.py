"""A quote can be word for word right and still say the opposite. All fictional.

tests/cases/quote_context.json holds each case with its answer, written by hand. Python and
the page's own reader both run through all of them.
"""

import json
import random
from pathlib import Path
from shutil import which
from subprocess import run
from unittest import TestCase, skipUnless

import test_new_ad_answer as answer
from src.creative_signal.quotes import quotes, turned
from src.creative_signal.vision_audit import audit_unit

CASES = json.loads(
    (Path(__file__).parent / "cases/quote_context.json").read_text("utf8")
)
READER = answer.pottery.EXAMPLE.parents[1] / "src/creative_signal/chat_labels.js"
Case = answer.Twins.__base__


def page(rows):
    """What the page's own reader finds for each text with its quotes."""
    program = (
        f"{READER.read_text('utf8')}\n"
        f"console.log(JSON.stringify({json.dumps(rows)}"
        ".map(([text, quoted]) => chatLabels.turned(quoted, text))));"
    )
    done = run(
        ["node", "-"], input=program, check=True, capture_output=True, encoding="utf8"
    )
    return json.loads(done.stdout)


class Table(TestCase):
    def test_the_clause_that_turns_a_quote_is_found(self):
        for case, text, quoted, clause in CASES["turned"]:
            with self.subTest(case):
                self.assertEqual(turned(quoted, text), clause)

    def test_an_honest_quote_is_left_alone(self):
        for case, text, quoted in CASES["fine"]:
            with self.subTest(case):
                self.assertIsNone(turned(quoted, text))

    @skipUnless(which("node"), "Node runs the page's own reader")
    def test_the_page_gives_the_same_answers(self):
        rows = [row[1:3] for key in ("turned", "fine") for row in CASES[key]]
        expected = [row[3] for row in CASES["turned"]] + [None] * len(CASES["fine"])
        for case, found, clause in zip(
            CASES["turned"] + CASES["fine"], page(rows), expected
        ):
            with self.subTest(case[0]):
                self.assertEqual(found, clause)

    @skipUnless(which("node"), "Node runs the page's own reader")
    def test_both_readers_agree_on_any_sentence(self):
        """Random sentences find a rule that only one of them has."""
        luck = random.Random(162)
        words = (
            "no not never without don’t can't isn't is are and or nor but for to a the"
            " free trial refund deposit class need miss only available included longer"
            " excluded why except wait offer you we currently risk obligation have been"
            " better regret go wrong pay more $4.99 20% 5:30 1.5% don`t isn′t 8+ kids"
        ).split()
        marks = [" "] * 9 + [", ", ". ", " – ", "? ", "; ", ": ", " (", ") "]
        rows = []
        for _ in range(3000):
            said = [luck.choice(words) for _ in range(luck.randint(2, 11))]
            text = "".join(word + luck.choice(marks) for word in said).strip()
            at = luck.randrange(len(said))
            rows.append([text, [" ".join(said[at : at + luck.randint(1, 2)])]])
        found = [turned(quoted, text) for text, quoted in rows]
        self.assertGreater(sum(clause is not None for clause in found), 300)
        self.assertGreater(found.count(None), 300)
        for row, here, there in zip(rows, found, page(rows)):
            self.assertEqual(here, there, row)

    @skipUnless(which("node"), "Node runs the page's own reader")
    def test_the_page_only_looks_in_the_field_that_the_answer_names(self):
        """The post says no to something else. The headline does promise it."""
        ask = dict(n=1, field="offer_type", group="axes", ask="Offer")
        setup = dict(
            questions=[ask | dict(options=[["trial", "Trial"]])],
            floor=0.8,
            ad=None,
            headline="Free trial for new families",
            primary="No free trial on camps.",
            cta="",
        )
        states = []
        for where in ("Headline: “Free trial”", "Text: “free trial”"):
            table = f"| 1 | Trial | {where} | 95% |"
            done = run(
                ["node", "-"],
                input=f"{READER.read_text('utf8')}\nconsole.log(chatLabels.read("
                f"{json.dumps(table)}, {json.dumps(setup)}).rows[0].state);",
                check=True,
                capture_output=True,
                encoding="utf8",
            )
            states.append(done.stdout.strip())
        self.assertEqual(states, ["ready", "turned"])


class Import(Case):
    """The labels of an assistant for a new ad and for the ads that ran."""

    def about(self, headline, note):
        name = self.new(headline=headline)["ad"]
        labels = self.of_gift()
        labels["evidence"][0]["note"] = note
        return self.reply(labels, name)

    def test_half_a_sentence_waits_for_a_person(self):
        done = self.about("No free trial available.", "“free trial” is an offer")
        self.assertEqual(done["answer"], "One step left")
        (ask, *_) = done["ask"]
        self.assertIn("No free trial available", ask["why"])
        self.assertIn("“free trial”", ask["why"])
        # The person can still say that the label is right.
        agreed = self.run_kit(
            "check-ad", done["ad"], "--agree", ask["if_yes"].split("--agree ")[1]
        )
        self.assertNotIn(ask["label"], [row["label"] for row in agreed.get("ask", [])])

    def test_the_quote_that_is_turned_is_the_one_it_names(self):
        done = self.about(
            "Free glazing. No free delivery.",
            "“Free glazing” and “free delivery” are the offer",
        )
        why = done["ask"][0]["why"]
        self.assertIn("It only quotes “free delivery”", why)
        self.assertNotIn("Free glazing", why)

    def test_the_whole_sentence_counts(self):
        done = self.about(
            "No free trial available.", "“No free trial available” says no to it"
        )
        self.assertNotEqual(done["answer"], "One step left")

    def test_invented_words_are_still_refused(self):
        for note in ("“free delivery”", "“40% off”"):
            with self.subTest(note), self.assertRaises(ValueError):
                self.about("No free trial available.", note)

    def test_a_loaded_ad_is_held_back_and_joins_no_group(self):
        """The label is saved, and no page compares by it before someone looked."""
        self.correct("We do not offer a guarantee.")
        labels = json.loads(self.labelled.read_text("utf8"))["ad-007"]
        labels["evidence"][0]["note"] = "“guarantee” takes the risk away"
        self.assertEqual(labels["axes"]["need"]["evidence_ids"], ["words"])
        listed = self.run_kit("save-labels", "--replace")["to_label"]
        labels["code"] = next(r["code"] for r in listed if r["ad"] == "ad-007")
        path = self.home / "again.json"
        path.write_text(json.dumps({"ad-007": labels}), encoding="utf8")
        words = ("--labels", path, "--assistant", "example", "--replace")
        done = self.run_kit("save-labels", *words)
        said = json.dumps(done, ensure_ascii=False)
        self.assertIn("the ad says “We do not offer a guarantee”", said)
        ad = next(ad for ad in self.data()["ads"] if ad["ad"] == "ad-007")
        label = next(row for row in ad["labels"] if row["key"] == "need")
        self.assertEqual(label["state"], "check")
        self.assertIn("We do not offer a guarantee", label["why"])


class Audit(TestCase):
    def unit(self, note, source="headline", by="model"):
        part = 1 if source == "ocr" else None
        anchor = dict(id="a", source=source, note=note, part=part, box=None)
        anchor |= dict(start_ms=None, end_ms=None)
        tag = dict(value="offer", confidence=0.95, evidence_ids=["a"])
        return dict(
            completeness="full",
            copy=dict(headline="No free trial available.", primary="", cta="Book now"),
            parts=[dict(part=1, media="image", duration_ms=None)],
            vision=dict(
                source=by,
                prompt_version="evidence-v4",
                evidence=[anchor],
                axes=dict(messaging_theme=tag, hook_tactic=tag),
                segments=[],
            ),
        )

    def test_every_route_uses_the_same_check(self):
        """Older labels and other routes too, because the ad still says no."""
        audit = audit_unit(self.unit("“free trial”"), 0.7)
        self.assertEqual(audit["axis_issues"], {"messaging_theme": "needs_context"})
        self.assertEqual(audit["eligible_axes"], {"hook_tactic": "offer"})

    def test_what_a_picture_shows_and_a_note_without_quotes_stay(self):
        for unit in (
            self.unit("“free trial” stands on the sign", source="ocr"),
            self.unit("It is about the trial"),
            self.unit("“No free trial available”"),
        ):
            self.assertEqual(audit_unit(unit, 0.7)["axis_issues"], {})

    def test_a_note_of_the_exact_words_needs_no_marks(self):
        audit = audit_unit(self.unit("free trial"), 0.7)
        self.assertEqual(audit["axis_issues"], {"messaging_theme": "needs_context"})
        self.assertEqual(quotes("free trial"), [])


del Case
