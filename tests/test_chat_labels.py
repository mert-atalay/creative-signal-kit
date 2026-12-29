"""A chat's answer becomes kit labels. Node runs the page's own reader on real answers.

The files in tests/answers are full replies from two Claude models to four made-up ads,
on 22 December 2026. "short" used the public prompt and "form" the one the campaign form
copies. "draft" used earlier versions of the form's prompt. The bike and detail ads are
photos. The plants and repot ads have a headline, a logo and a button in the picture.
"""

import json
import re
from collections import defaultdict
from copy import deepcopy
from shutil import which
from subprocess import run
from unittest import TestCase, skipUnless

from src.creative_signal import chat_labels
from src.creative_signal.contracts import ROOT, read, schemas, vocab
from src.creative_signal.review import ts, validate, verify_unit
from src.creative_signal.vision_audit import audit_unit

SCRIPT = ROOT / "src/creative_signal/chat_labels.js"
BRAND = read(ROOT / "config/brand.example.json")
FOCUS = read(ROOT / "config/focus.json")
UNITS = {u["revision_id"]: u for u in read(ROOT / "examples/board/batch.json")["units"]}
STAMP = "2026-12-22T22:00:00Z"
FLOOR = BRAND["policy"]["minimum_confidence"]
ANSWERS = sorted(path.stem for path in (ROOT / "tests/answers").glob("*.md"))
# A made-up plant shop with lists of its own and the full tag set.
SHOP = {
    **BRAND,
    "needs": {
        "low_care": "Which plant survives if I forget to water it?",
        "repot_help": "Who can repot my plant for me?",
    },
    "audiences": ["busy_beginners", "plant_owners"],
    "themes": ["easy_care", "repotting"],
    "allowed_ctas": ["Shop now", "Book now"],
}
FULL = read(ROOT / "config/taxonomy.json")
ADS = {
    "bike": {"ad": "Ad A", **UNITS["bike"]["copy"]},
    "detail": {"ad": "Ad B", **UNITS["detail"]["copy"]},
    "plants": {
        "ad": "Ad A",
        "headline": "Hard to kill. Easy to love.",
        "primary": "Busy week? These three plants need water once every three weeks."
        " Free delivery in Harbour until Sunday.",
        "cta": "Shop now",
    },
    "repot": {
        "ad": "Ad B",
        "headline": "Your plant has outgrown its pot.",
        "primary": "Roots coming out of the bottom? We repot it at your door in"
        " 15 minutes.",
        "cta": "Book now",
    },
}


def words(ad):
    return {k: ADS[ad][k] for k in ("ad", "headline", "primary", "cta")}


def answer(name):
    return (ROOT / "tests/answers" / (name + ".md")).read_text(encoding="utf8")


def ask(*calls, setup=None):
    """Run several calls in the page's code at once and return their answers."""
    program = (
        SCRIPT.read_text(encoding="utf8")
        + "\nconst setup="
        + json.dumps(setup)
        + ",calls="
        + json.dumps(calls)
        + ";console.log(JSON.stringify("
        + "calls.map(([f,...a])=>chatLabels[f](...a,...(setup?[setup]:[])))));"
    )
    # Through stdin, because Windows limits the length of a command line.
    done = run(
        ["node", "-"],
        input=program,
        check=True,
        capture_output=True,
        encoding="utf8",
        timeout=30,
    )
    return json.loads(done.stdout)


def setup(tax=FOCUS, brand=BRAND):
    return {
        "questions": chat_labels.questions(brand, tax),
        "floor": brand["policy"]["minimum_confidence"],
    }


def brand(ad):
    return SHOP if ad in ("plants", "repot") else BRAND


def tags(ad):
    return FULL if ad in ("plants", "repot") else FOCUS


def config(ad):
    """What the page gives the reader for one ad."""
    return {**setup(tags(ad), brand(ad)), **words(ad)}


def table(rows):
    """A chat's reply around the given rows of question, answer, where and how sure."""
    lines = ["| Question | Answer | Where in the ad | How sure |", "|---|---|---|---|"]
    lines += ["| " + " | ".join(row) + " |" for row in rows]
    return "Here is the table.\n\n" + "\n".join(lines) + "\n\nCheck these yourself: 4."


def bare(text):
    """The same answer from a chat that gives only the quotes, without their source."""
    lines = []
    for line in text.split("\n"):
        cells = line.split("|")
        if len(cells) > 5 and '"' in cells[3]:
            cells[3] = " " + " ".join(re.findall(r'"[^"]+"', cells[3])) + " "
        lines.append("|".join(cells))
    return "\n".join(lines)


def by_state(result):
    found = defaultdict(list)
    for row in result["rows"]:
        found[row["state"]].append(row["n"])
    return dict(found)


class Prompt(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.public = (ROOT / "examples/vision/prompt.txt").read_text(encoding="utf8")

    def test_it_is_the_public_prompt_with_the_brands_own_lists(self):
        before = self.public.splitlines()
        after = chat_labels.prompt(BRAND, FOCUS).splitlines()
        self.assertEqual(
            [(a, b) for a, b in zip(before, after, strict=False) if a != b],
            [
                (
                    "Answer these 13 questions in a table with four columns: Question,"
                    " Answer, Where in the ad, How sure (0 to 100%).",
                    # So an answer says which ad it is for.
                    "Answer these 13 questions in a table with four columns: Question,"
                    " Answer, Where in the ad, How sure (0 to 100%)."
                    ' Write "{ad}" in the top left cell.',
                ),
                (
                    "1. Who is it for? Only answer if the words or a clear task say so.",
                    "1. Who is it for? Only answer if the words or a clear task say so."
                    " Pick one: commuters, existing owners, first time buyers.",
                ),
                (
                    "2. What does the viewer need? A few words.",
                    "2. What does the viewer need? Pick one: repair (Which part can I"
                    " replace?), routine (Where does this fit in my commute?),"
                    " comparison (Which design detail should I compare?).",
                ),
                (
                    "3. What is it about? A few words.",
                    "3. What is it about? Pick one: small repairs, daily carry,"
                    " part comparison.",
                ),
                (
                    "6. What does the headline do? Pick one: question, feature, benefit,"
                    " command, specific result, comparison, testimonial, invitation,"
                    " none.",
                    # The picture can have a headline of its own.
                    "6. What does the headline do? Use the Headline I typed below. Pick"
                    " one: question, feature, benefit, command, specific result,"
                    " comparison, testimonial, invitation, none.",
                ),
                (
                    '- Under "Where in the ad", name the spot in the picture or quote'
                    " the exact words.",
                    '- Under "Where in the ad", name the spot in the picture or quote'
                    " the exact words. Start with Picture for anything in the picture,"
                    " even its own headline or button. Start with Text, Headline or"
                    " Button only for the words I typed below.",
                ),
                (
                    '- If you can\'t tell, answer "unclear" and leave "How sure" empty.',
                    "- If you can't tell, or nothing on the list fits, answer"
                    ' "unclear" and leave "How sure" empty.',
                ),
                ("My ad", "{ad}"),
            ],
        )
        # The page adds the ad's name in place of {ad}, and its words here.
        self.assertEqual(before[len(after) :], ["Text:", "Headline:", "Button:"])
        self.assertTrue(chat_labels.prompt(BRAND, FOCUS).endswith("\n{ad}\n"))

    def test_every_profile_asks_for_its_own_choices(self):
        for name in ("focus", "taxonomy", "strategy"):
            tax = read(ROOT / f"config/{name}.json")
            choices = vocab(BRAND, tax)
            asked = chat_labels.questions(BRAND, tax)
            lines = dict(
                re.findall(r"^(\d+)\. (.*)$", chat_labels.prompt(BRAND, tax), re.M)
            )
            self.assertEqual([q["n"] for q in asked], list(range(1, 14)))
            for q in asked:
                with self.subTest(profile=name, field=q["field"]):
                    # The last two are the kit's own ways to say nothing.
                    self.assertEqual(
                        [key for key, _ in q["options"]],
                        choices[q["group"]][q["field"]][:-2],
                    )
                    self.assertTrue(lines[str(q["n"])].startswith(q["ask"]))
                    for _, shown in q["options"]:
                        self.assertIn(shown, lines[str(q["n"])])

    def test_a_smaller_tag_set_asks_fewer_questions(self):
        tax = deepcopy(FOCUS)
        del tax["axes"]["offer_type"], tax["frames"]["layout"]
        self.assertEqual(
            [q["n"] for q in chat_labels.questions(BRAND, tax)],
            [1, 2, 3, 4, 5, 6, 8, 10, 11, 12, 13],
        )
        made = chat_labels.prompt(BRAND, tax)
        self.assertIn("Answer these 11 questions in a table", made)
        self.assertNotIn("What does it offer?", made)
        self.assertNotIn("How is the picture laid out?", made)

    def test_display_names_and_the_brands_floor_are_used(self):
        brand = deepcopy(BRAND)
        brand["theme_labels"] = {"small_repairs": "Fix it yourself"}
        brand["policy"]["minimum_confidence"] = 0.7
        made = chat_labels.prompt(brand, FOCUS)
        self.assertIn("Pick one: Fix it yourself, daily carry, part comparison.", made)
        self.assertIn("unclear or under 70% sure", made)
        self.assertIn(
            ["small_repairs", "Fix it yourself"],
            chat_labels.questions(brand, FOCUS)[2]["options"],
        )


@skipUnless(which("node"), "Node runs the page's reader")
class Reader(TestCase):
    def read(self, text, place="bike", **changes):
        return ask(["read", text, {**config(place), **changes}])[0]

    def rows(self, cells, **changes):
        """Read one row per test case, each as its own answer."""
        calls = [["read", table([row])] for row in cells]
        results = ask(*calls, setup={**setup(), **words("bike"), **changes})
        found = []
        for row, result in zip(cells, results, strict=True):
            number = int(re.match(r"\d+", row[0])[0])
            found.append(next(r for r in result["rows"] if r["n"] == number))
        return found

    def test_real_answers_to_the_public_prompt(self):
        # It has no list for the first three questions, so a person matches those.
        expected = {
            "bike-short-1": {
                "unlisted": [1, 2, 3],
                "unsure": [4, 5, 6, 13],
                "ready": [8, 9, 10, 11, 12],
                "offer": [7],
            },
            "bike-short-2": {
                "unlisted": [1, 2, 3],
                "unsure": [4, 5, 6, 9, 13],
                "ready": [8, 10, 11, 12],
                "offer": [7],
            },
            "detail-short-1": {
                "unclear": [1],
                "unlisted": [2, 3],
                "unsure": [4, 5, 8, 13],
                "offer": [7],
                "ready": [6, 9, 10, 11, 12],
            },
            "detail-short-2": {
                "unclear": [1],
                "unlisted": [2, 3],
                "unsure": [4, 5, 8, 13],
                "ready": [6, 9, 10, 11, 12],
                "offer": [7],
            },
        }
        for name, states in expected.items():
            with self.subTest(name):
                result = self.read(answer(name), name.partition("-")[0])
                self.assertEqual(result["status"], "ready")
                self.assertEqual(by_state(result), states)
        first = self.read(answer("bike-short-1"))["rows"]
        self.assertEqual(first[0]["said"], "People who ride to work")
        self.assertEqual(first[0]["sure"], 98)
        self.assertEqual(first[7]["value"], "person_using_product")
        self.assertEqual(first[3]["where"], 'Headline: "From bike lane to desk."')

    def test_real_answers_to_the_forms_prompt_are_all_on_the_brands_lists(self):
        expected = {
            "bike-draft-1": {
                "ready": [1, 2, 3, 8, 9, 10, 11, 12],
                "offer": [7],
                "unsure": [4, 5, 6, 13],
            },
            "bike-draft-2": {
                "ready": [1, 2, 3, 9, 10, 11, 12],
                "unsure": [4, 6, 8, 13],
                "unclear": [5],
                # “None” for the offer, with only the button to show for it.
                "unsourced": [7],
            },
            "detail-draft-1": {
                "ready": [2, 6, 9, 10, 11, 12],
                "offer": [7],
                "unsure": [1, 3, 4, 8, 13],
                "unclear": [5],
            },
            "detail-draft-2": {
                "ready": [2, 3, 6, 9, 10, 11, 12],
                "offer": [7],
                "unsure": [1, 4, 8, 13],
                "unclear": [5],
            },
            "bike-form-1": {
                "ready": [1, 2, 3, 8, 9, 10, 11, 12],
                "offer": [7],
                "unsure": [4, 5, 6, 13],
            },
            "bike-form-2": {
                "ready": [1, 3, 8, 9, 10, 11, 12],
                "offer": [7],
                "unsure": [2, 4, 5, 6, 13],
            },
            "detail-form-1": {
                "ready": [2, 3, 6, 9, 10, 11, 12],
                "offer": [7],
                "unsure": [4, 5, 8],
                "unclear": [1, 13],
            },
            "detail-form-2": {
                "ready": [1, 2, 3, 6, 9, 10, 11, 12],
                "offer": [7],
                "unsure": [4, 5, 8, 13],
            },
            "plants-form-1": {
                "ready": [2, 3, 9, 11, 12],
                "unsure": [4, 5, 6, 8, 10, 13],
                "offer": [7],
                "unclear": [1],
            },
            "plants-form-2": {
                "ready": [2, 3, 8, 12],
                "offer": [7],
                "unsure": [4, 5, 6, 9, 10, 11, 13],
                "unclear": [1],
            },
            "repot-form-1": {
                "ready": [1, 2, 3, 12],
                "offer": [7],
                "unsure": [4, 5, 8, 9, 10, 11, 13],
                "unclear": [6],
            },
            "repot-form-2": {
                "ready": [1, 2, 3, 11, 12],
                "offer": [7],
                "unsure": [4, 5, 6, 8, 9, 10, 13],
            },
        }
        for name, states in expected.items():
            with self.subTest(name):
                result = self.read(answer(name), name.partition("-")[0])
                self.assertEqual(result["status"], "ready")
                self.assertEqual(by_state(result), states)
                self.assertEqual([r["wrong"] for r in result["rows"]], [[]] * 13)
        rows = self.read(answer("bike-form-1"))["rows"]
        self.assertEqual(
            [r["value"] for r in rows[:4]],
            ["commuters", "routine", "daily_carry", "benefit"],
        )
        self.assertEqual(
            rows[2]["where"],
            'Text: "What do you carry on your morning route?" Picture: backpack worn on a'
            " bike ride",
        )
        self.assertEqual(rows[2]["from"], ["primary", "pixels"])
        # The picture's button is not the typed one.
        rows = self.read(answer("repot-form-2"), "repot")["rows"]
        self.assertEqual(
            rows[6]["where"],
            'Picture: "$25, at your door" and the "Book a visit" button',
        )
        self.assertEqual(rows[6]["from"], ["ocr", "pixels"])
        # The kit's own evidence rules agree with every "ready" on the page.
        for name in expected:
            ad = name.partition("-")[0]
            rows = self.read(answer(name), ad)["rows"]
            part = ask(["labels", rows, {}])[0]
            with self.subTest(audit=name):
                self.assertEqual(
                    audit(tags(ad), {"model": "chat-claude", **part}, ad),
                    {r["field"]: r["value"] for r in rows if r["state"] == "ready"},
                )

    def test_real_answers_to_ads_with_words_in_the_picture(self):
        expected = {
            "plants-draft-1": {
                "ready": [2, 3, 6, 8, 12],
                "unsure": [4, 5, 9, 10, 11, 13],
                "offer": [7],
                "unclear": [1],
            },
            "plants-draft-2": {
                # Calls the button in the picture "Button", then lists it as picture text.
                "ready": [2, 3, 8, 12],
                "unsure": [4, 5, 6, 9, 10, 11, 13],
                "offer": [7],
                "unclear": [1],
            },
            "repot-draft-1": {
                "ready": [1, 2, 3, 5, 9, 10, 11, 12, 13],
                "offer": [7],
                "unsure": [4, 8],
                "unclear": [6],
            },
            "repot-draft-2": {
                "ready": [2, 3, 12],
                "offer": [7],
                "unsure": [1, 4, 5, 8, 9, 10, 11, 13],
                # It judged the headline in the picture, not the typed one.
                "unsourced": [6],
            },
        }
        for name, states in expected.items():
            with self.subTest(name):
                result = self.read(answer(name), name.partition("-")[0])
                self.assertEqual(by_state(result), states)
                self.assertEqual([r["wrong"] for r in result["rows"]], [[]] * 13)
        rows = self.read(answer("repot-draft-2"), "repot")["rows"]
        self.assertEqual(rows[1]["where"].count("Headline:"), 1)
        self.assertEqual(rows[1]["from"], ["ocr"])

    def test_the_chats_own_list_says_which_words_are_in_the_picture(self):
        claim = ["4. Why", "benefit", 'Headline: "Half price"', "90%"]
        typed = ["6. Headline", "benefit", 'Headline: "From bike lane to desk."', "90%"]
        for listed, source, state in (
            (
                ["10. Text", "light", '"HALF PRICE today" on a sticker', "90%"],
                ["ocr"],
                0,
            ),
            (["11. Logo", "clear", '"Half Price"', "90%"], ["ocr"], 0),
            (["12. Action", "button", 'A button: "Half price"', "90%"], ["ocr"], 0),
            # Naming words to say they are not in the picture proves nothing.
            (["10. Text", "zero", 'Not "half price"', "90%"], [], 1),
            (["12. Action", "absent", '"Half price" is outside it', "90%"], [], 1),
            (["8. Main thing", "product", '"Half price" bag', "90%"], [], 1),
        ):
            with self.subTest(listed):
                row = self.read(table([claim, typed, listed]))["rows"][3]
                self.assertEqual(row["from"], source)
                self.assertEqual(row["state"], ["ready", "misquoted"][state])

    def test_an_answer_that_never_quotes_the_ads_own_words_is_questioned(self):
        """Pairs share the names Ad A and Ad B, so the words have to tell them apart."""
        rows = [
            ["1. Who", "commuters", "Rider on a bike", "90%"],
            ["7. Offer", "none", 'Button: "Explore the bag" has no price', "90%"],
            ["8. Main thing", "product", "The bag", "90%"],
        ]
        self.assertEqual(self.read(table(rows))["status"], "other_ad")
        for where in ('Text: "For people who ride to work."', '"bike lane to desk"'):
            rows[0][2] = where
            self.assertEqual(self.read(table(rows))["status"], "ready")

    def test_the_same_answer_reads_the_same_however_it_was_copied(self):
        text = answer("bike-short-2")
        plain = self.read(text)
        lines = text.split("\n")
        cells = [
            [c.strip() for c in line.strip("|").split("|")]
            for line in lines
            if line.startswith("|") and not line.startswith("|---")
        ]
        rest = "\n".join(line for line in lines if not line.startswith("|"))
        split = [re.fullmatch(r"(\d+)\. (.*)", row[0]) for row in cells[1:]]
        copies = {
            "table copied from the chat window": "\n".join("\t".join(r) for r in cells)
            + rest,
            "Windows line endings": text.replace("\n", "\r\n"),
            "bold and code marks": re.sub(r"\| (\d+%) \|", r"| **\1** |", text).replace(
                "| Benefit |", "| `Benefit` |"
            ),
            "line breaks in cells": text.replace('route?"; the', 'route?";<br>the'),
            "no outer bars": "\n".join(" | ".join(r) for r in cells) + "\n" + rest,
            "number in its own column": "| # | Question | Answer | Where | How sure |\n"
            + "\n".join(
                "| " + " | ".join([m[1], m[2], *row[1:]]) + " |"
                for m, row in zip(split, cells[1:], strict=True)
            ),
            "a notes column at the end": re.sub(
                r"(\| \d+% \|)$", r"\1 A remark |", text, flags=re.M
            ),
            "no numbers": re.sub(r"^\| \d+\. ", "| ", text, flags=re.M),
            "every cell on its own line": "\n".join("\n".join(r) for r in cells)
            + "\n"
            + rest,
            "every cell on its own line, spaced": "\n\n".join(
                "\n\n".join(r) for r in cells
            )
            + "\n\n4. Main reason to care, 60%\n\nTwo answers could fit.",
            "a second table of what to check": text
            + "\n\n| Question | Answer | How sure | Why |\n|---|---|---|---|\n"
            + "| 4. Main reason | Benefit | 55% | Two could fit |",
            "in a code block": "```\n" + text + "\n```",
            "pasted twice": text + "\n\n" + text,
            "escaped characters": re.sub(
                r"^\| (\d+)\.", r"| \1\\.", text, flags=re.M
            ).replace("% |", "\\% |"),
            "invisible marks": text.replace("| ", "|\u200b ").replace(
                "route", "ro\u00adute"
            ),
        }
        for name, copied in copies.items():
            with self.subTest(name):
                self.assertEqual(self.read(copied), plain)
        # An empty cell leaves no line behind.
        text = answer("detail-form-1")
        lines = [line for line in text.split("\n") if line.startswith(("| Ad", "| 1"))]
        lines += [line for line in text.split("\n") if re.match(r"\| [2-9]\.", line)]
        lines.sort(key=lambda line: int((re.match(r"\| (\d+)", line) or "00")[1]))
        cells = [c.strip() for line in lines for c in line.strip("|").split("|")]
        self.assertEqual(
            self.read("\n".join(c for c in cells if c), "detail"),
            self.read(text, "detail"),
        )

    def test_invisible_marks_in_the_ads_words_do_not_matter(self):
        text = answer("bike-form-1")
        self.assertEqual(
            self.read(text, headline="From bike\u200b lane to de\u00adsk.\ufeff"),
            self.read(text),
        )

    def test_problems_are_named(self):
        both = answer("bike-short-1") + "\n\n" + answer("detail-short-2")
        for text, status in (
            ("", "empty"),
            (" \n ", "empty"),
            ("Sure! Which ad do you mean?", "no_table"),
            ("| Ad | Spend |\n|---|---|\n| A | 20 |", "no_table"),
            (both, "twice"),
        ):
            with self.subTest(status=status, text=text[:20]):
                self.assertEqual(self.read(text)["status"], status)
        self.assertEqual(self.read(both)["twice"], list(range(1, 14)))

    def test_missing_rows_are_reported_and_never_filled_in(self):
        kept = [
            line
            for line in answer("detail-short-2").split("\n")
            if not line.startswith(("| 6.", "| 9."))
        ]
        result = self.read("\n".join(kept), "detail")
        self.assertEqual(len(result["rows"]), 13)
        self.assertEqual(by_state(result)["missing"], [6, 9])
        self.assertTrue(
            all(r["value"] is None for r in result["rows"] if r["state"] == "missing")
        )

    def test_only_an_exact_choice_counts(self):
        cases = {
            "Benefit": "benefit",
            "benefit.": "benefit",
            '"Benefit"': "benefit",
            "How it works": "how_it_works",
            "how-it-works": "how_it_works",
            "how_it_works": "how_it_works",
            "Benefit (one bag for both)": "benefit",
            "Benefit or identity": None,
            "Benefit / identity": None,
            "A clear benefit": None,
            "benefits": None,
        }
        rows = self.rows([["4. Why", said, "Headline", "90%"] for said in cases])
        for (said, value), row in zip(cases.items(), rows, strict=True):
            with self.subTest(said):
                self.assertEqual(row["value"], value)
                self.assertEqual(row["state"], "ready" if value else "unlisted")
                self.assertEqual(row["said"], said)
        needs = [
            "repair",
            "Repair (Which part can I replace?)",
            "Which part can I replace?",
            "which part can i replace",
        ]
        for row in self.rows([["2. Need", s, "Text", "90%"] for s in needs]):
            self.assertEqual(row["value"], "repair")
        for said in ("unclear", "Unclear", "unclear (no words say so)"):
            self.assertEqual(
                self.rows([["1. Who", said, "", ""]])[0]["state"], "unclear"
            )

    def test_only_a_plain_percentage_counts(self):
        cases = {
            "85%": 85,
            "85 %": 85,
            "~85%": 85,
            "about 85%": 85,
            "85": 85,
            "85/100": 85,
            "85% sure": 85,
            "85.5%": 85.5,
            "85,5%": 85.5,
            "0.85": 85,
            r"85\%": 85,
            r"\~85%": 85,
            r"$85\%$": 85,
            "100%": 100,
            "0%": 0,
            "80%": 80,
            "79.9%": 79.9,
            "": None,
            "high": None,
            "80-90%": None,
            "under 90%": None,
            "<90%": None,
            "120%": None,
            "$85": None,
            "1": None,
        }
        rows = self.rows([["10. Text", "zero", "Whole photo", s] for s in cases])
        for (sure, number), row in zip(cases.items(), rows, strict=True):
            with self.subTest(sure):
                self.assertEqual(row["sure"], number)
                self.assertEqual(
                    row["state"],
                    "unrated"
                    if number is None
                    else "ready"
                    if number >= 80
                    else "unsure",
                )

    def test_evidence_follows_the_words_the_chat_points_to(self):
        cases = [
            (1, 'Text: "For people who ride to work."', ["primary"]),
            (1, "Text: “for people who ride to work”", ["primary"]),
            (1, 'Text: "For people who… morning route?"', ["primary"]),
            (
                3,
                'Button: "Explore the bag"; the bag on the back',
                "platform_cta pixels",
            ),
            (5, 'Text opens with "For people who ride to work."', ["primary"]),
            (
                4,
                'Headline "From bike lane to desk." and text "ride to work"',
                "headline primary",
            ),
            (6, '"From bike lane to desk."', ["headline"]),
            (6, "Headline: 'From bike lane to desk.'", ["headline"]),
            (6, "‘From bike lane to desk.’", ["headline"]),
            (8, "The rider's back and the owner's hand", ["pixels"]),
            (6, "The headline", ["headline"]),
            (
                7,
                "No price in the text, headline, button or picture",
                "headline primary platform_cta pixels",
            ),
            (
                7,
                'Nothing in the picture. The button "Explore the bag" is outside it',
                "platform_cta pixels",
            ),
            (
                7,
                'Button: "Explore the bag" makes no offer. The copy has no price',
                "primary platform_cta",
            ),
            (4, '"Headline: From bike lane to desk."', ["headline"]),
            (4, "Rider seen from behind", ["pixels"]),
            (4, 'Text in the picture: "SALE"', "ocr pixels"),
            (4, 'Picture: "SALE"', "ocr pixels"),
            (4, '"SALE" on a sticker in the picture', "ocr pixels"),
            # One "Picture" can lead a list, and its button is not the typed one.
            (4, 'Picture, two lines: "SALE", "Ends Sunday" and "Today"', "ocr pixels"),
            (4, 'Picture: "SALE" and the "Shop" button', "ocr pixels"),
            (4, "Picture: no price near the button", ["pixels"]),
            (
                4,
                'Headline "From bike lane to desk." and "SALE" in the picture',
                "headline ocr pixels",
            ),
            (4, 'Text: "ride to work" (typed copy, outside the picture)', ["primary"]),
            (8, "Rider seen from behind, wearing the backpack", ["pixels"]),
            (11, '"DRIFTLOOM" on the bag', "ocr pixels"),
            (11, '"DRIFTLOOM"', ["ocr"]),
            (
                12,
                'Only the typed button "Explore the bag", outside the picture',
                ["pixels"],
            ),
        ]
        choice = {1: "commuters", 3: "daily carry", 5: "question", 6: "benefit"}
        choice |= {4: "benefit", 7: "none", 8: "product", 11: "clear", 12: "absent"}
        rows = self.rows(
            [[f"{n}. Q", choice[n], where, "90%"] for n, where, _ in cases]
        )
        for (n, where, sources), row in zip(cases, rows, strict=True):
            with self.subTest(question=n, where=where):
                wanted = sources.split() if isinstance(sources, str) else sources
                self.assertEqual(row["from"], wanted)
                self.assertEqual(row["wrong"], [])

    def test_weak_evidence_is_left_out_unless_a_person_picks(self):
        cases = [
            ["4. Why", "benefit", 'Button: "Explore the bag"', "95%"],
            ["6. Headline", "benefit", 'Text: "For people who ride to work."', "95%"],
            ["8. Main thing", "product", "", "95%"],
            ["11. Logo", "clear", '"DRIFTLOOM"', "95%"],
        ]
        rows = self.rows(cases)
        self.assertEqual([r["state"] for r in rows], ["unsourced"] * 4)
        self.assertEqual(ask(["labels", rows, {}])[0]["labels"], {})
        # Even if the page called it ready, nothing may be added to the evidence.
        forced = [{**r, "state": "ready"} for r in rows]
        kept = ask(["labels", forced, {}])[0]["labels"]
        self.assertEqual(kept["angle"]["from"], ["platform_cta"])
        self.assertEqual(kept["brand_mark"]["from"], ["ocr"])

    def test_a_quote_that_is_not_in_the_ad_is_caught(self):
        cases = [
            (1, "commuters", 'Text: "Built for cyclists."'),
            (4, "benefit", 'Headline: "Change the pull."'),
            (6, "command", '"Change the pull."'),
            (6, "command", "Headline: ‘Change the pull.’"),
            (3, "daily carry", 'The button says "See the part"'),
            # It may be in the picture, but the chat doesn't say so.
            (4, "benefit", '"SALE"'),
            (1, "commuters", '"Change the pull." is a task for an owner'),
            (4, "benefit", 'Headline: "Change the pull." (the picture shows one)'),
            (4, "benefit", 'Picture: "SALE"; Headline: "Change the pull."'),
            (4, "benefit", 'Picture: "SALE" in red. The text says "Ends Sunday."'),
        ]
        for row in self.rows([[f"{n}. Q", v, w, "95%"] for n, v, w in cases]):
            self.assertEqual(row["state"], "misquoted", row)
            self.assertEqual(len(row["wrong"]), 1)

    def test_another_ads_answer_is_stopped(self):
        """All the real answers, in their own ad and in the three others."""
        cases = [
            (name, style, place)
            for name in ANSWERS
            for style in (str, bare)
            for place in ADS
        ]
        results = ask(
            *(
                ["read", style(answer(name)), config(place)]
                for name, style, place in cases
            )
        )
        self.assertEqual(len(cases), len(ANSWERS) * 8)
        for (name, style, place), result in zip(cases, results, strict=True):
            with self.subTest(name, style=style.__name__, place=place):
                if not name.startswith(place):
                    self.assertEqual(result["status"], "other_ad")
                elif name == "repot-draft-2":
                    # It only quotes the picture, so nothing shows it is the right ad.
                    self.assertEqual(result["status"], "other_ad")
                elif style is str or place in ("bike", "detail"):
                    # Bare quotes from a picture can't be told from another ad's.
                    self.assertEqual(result["status"], "ready")
                    self.assertEqual([r["wrong"] for r in result["rows"]], [[]] * 13)

    def test_ads_with_the_same_headline_are_told_apart_by_their_text(self):
        # Without the ad's name in the table, only the quotes can tell.
        text = answer("bike-form-1").replace("| Ad A |", "| # |")
        self.assertEqual(self.read(text)["status"], "ready")
        other = self.read(text, primary="Rain on the way home? This one stays dry.")
        self.assertTrue(any(row["own"] for row in other["rows"]))
        self.assertEqual((other["status"], other["ad"]), ("other_ad", None))

    def test_the_table_says_which_ad_it_is_for(self):
        # Two ads can share every word and differ only in the picture.
        for text in (answer("bike-form-1"), "**Ad A**\n\n" + answer("bike-short-1")):
            here = self.read(text)
            there = self.read(text, ad="Ad B")
            self.assertEqual((here["status"], here["ad"]), ("ready", None))
            self.assertEqual((there["status"], there["ad"]), ("other_ad", "Ad A"))
            self.assertEqual(there["rows"], here["rows"])
        text = answer("bike-form-1")
        for line in (
            "| Ad A: Question |",
            "| **Ad A** (bike) |",
            "| ad a |",
            "| Ad\u00a0A |",
            "|\u200b Ad A |",
        ):
            copied = text.replace("| Ad A |", line)
            self.assertNotEqual(copied, text)
            self.assertEqual(self.read(copied, ad="Ad B")["ad"], "Ad A")
        for line in ("Ad A looks strong.", "Compare Ad A | Ad B", "Ad account | Spend"):
            text = line + "\n\n" + answer("bike-short-1")
            self.assertEqual(self.read(text, ad="Ad B")["status"], "ready")

    def test_one_wrong_quote_leaves_out_one_answer(self):
        text = answer("bike-form-1").replace(
            '| benefit | Headline: "From bike lane to desk." | 55% |',
            '| benefit | Headline: "Built to last." | 90% |',
        )
        result = self.read(text)
        self.assertEqual(result["status"], "ready")
        self.assertEqual(by_state(result)["misquoted"], [4])

    def test_ready_means_the_audit_will_use_it(self):
        """Every question, choice and single source, against the kit's own evidence rules."""
        where = {
            "headline": 'Headline: "From bike lane to desk."',
            "primary": 'Text: "For people who ride to work."',
            "platform_cta": 'Button: "Explore the bag"',
            "ocr": '"SALE"',
            "pixels": "Middle of the photo",
        }
        for name in ("focus", "strategy"):
            tax = read(ROOT / f"config/{name}.json")
            config = {**setup(tax), **words("bike")}
            cases = [
                (q, value, shown, source)
                for q in config["questions"]
                for value, shown in q["options"]
                for source in where
                if q["group"] == "axes" or source in ("ocr", "pixels")
            ]
            results = ask(
                *(
                    ["read", table([[f"{q['n']}. Q", shown, where[source], "80%"]])]
                    for q, _, shown, source in cases
                ),
                setup=config,
            )
            saved = ask(*(["labels", r["rows"], {}] for r in results))
            for (q, value, _, source), result, part in zip(
                cases, results, saved, strict=True
            ):
                row = next(r for r in result["rows"] if r["n"] == q["n"])
                self.assertEqual(row["value"], value)
                chat = {"model": "chat-other", **part}
                seen = audit(tax, chat)
                with self.subTest(name, field=q["field"], value=value, source=source):
                    self.assertEqual(
                        row["state"] == "ready", seen.get(q["field"]) == value
                    )

    def test_an_offer_is_never_ready_however_sure_the_chat_is(self):
        """The table has no place for its terms, so a pick is a note and never counts."""
        where = 'Text: "What do you carry on your morning route?"'
        sure = ("100%", "80%", "40%")
        rows = self.rows([["7. Offer", "trial", where, level] for level in sure])
        self.assertEqual([row["state"] for row in rows], ["offer"] * 3)
        self.assertEqual([row["value"] for row in rows], ["trial"] * 3)
        left, picked, other, out = ask(
            ["labels", rows, {}],
            *(["labels", rows, {"offer_type": pick}] for pick in ("trial", "gift", "")),
        )
        used = lambda made: audit(FOCUS, {"model": "chat-other", **made})
        self.assertEqual(used(left), {})
        self.assertEqual(picked["labels"]["offer_type"]["value"], "trial")
        self.assertEqual(other["labels"]["offer_type"]["value"], "gift")
        self.assertEqual(used(picked), {})
        self.assertEqual(used(other), {})
        self.assertEqual(out["labels"], {})
        (none,) = self.rows([["7. Offer", "none", where, "90%"]])
        self.assertEqual(none["state"], "offer")
        self.assertEqual(used(ask(["labels", [none], {}])[0]), {})

    def test_a_word_around_a_quote_holds_no_answer(self):
        """The rest of the sentence is for a person, and only an offer waits for one."""
        said = "No free trial on Friday."
        rows = [["4. Why", "benefit", 'Text: "free trial"', "95%"]]
        self.assertEqual(self.rows(rows, primary=said)[0]["state"], "ready")
        self.assertNotRegex(SCRIPT.read_text(encoding="utf8"), r"\bturned\b")
        page = (ROOT / "src/creative_signal/campaign.html").read_text(encoding="utf8")
        self.assertNotRegex(page, r"\bturned\b")
        self.assertRegex(page, r"\boffer\s*:")  # The page has words for this state.

    def test_picks_replace_the_chats_answer_and_the_rest_is_kept(self):
        rows = self.read(answer("bike-short-1"))["rows"]
        untouched, picked = ask(
            ["labels", rows, {}],
            [
                "labels",
                rows,
                {"intended_audience": "commuters", "angle": "benefit", "layout": ""},
            ],
        )
        self.assertFalse(untouched["checked"])
        # Unlisted answers stay out. Unsure ones keep the chat's own number.
        self.assertNotIn("intended_audience", untouched["labels"])
        self.assertEqual(untouched["labels"]["angle"]["sure"], 60)
        # Without the offer. It can't count here, so nobody picked it for them.
        self.assertEqual(len(untouched["labels"]), 9)
        self.assertTrue(picked["checked"])
        self.assertEqual(
            picked["labels"]["intended_audience"],
            {
                "value": "commuters",
                "said": "People who ride to work",
                "sure": 98,
                "where": 'Text: "For people who ride to work."',
                "from": ["primary"],
                "picked": True,
            },
        )
        self.assertTrue(picked["labels"]["angle"]["picked"])
        self.assertFalse(picked["labels"]["subject"]["picked"])
        self.assertNotIn("layout", picked["labels"])

    def test_a_pick_never_leans_on_a_wrong_or_missing_quote(self):
        rows = self.rows(
            [
                ["6. Headline", "command", 'Headline: "Change the pull."', "95%"],
                ["8. Main thing", "product", '"SALE"', "95%"],
                ["4. Why", "it is orange", "", ""],
            ]
        )
        picks = {"headline_tactic": "benefit", "subject": "product", "angle": "value"}
        labels = ask(["labels", rows, picks])[0]["labels"]
        self.assertEqual(labels["headline_tactic"]["from"], ["headline"])
        self.assertEqual(labels["headline_tactic"]["where"], "")
        self.assertEqual(labels["subject"]["from"], ["ocr", "pixels"])
        self.assertEqual(labels["angle"]["from"], ["pixels"])
        self.assertIsNone(labels["angle"]["sure"])
        seen = audit(FOCUS, {"model": "chat-other", "checked": True, "labels": labels})
        self.assertEqual(seen, picks)


def record(tax, chat, ad="bike"):
    """Bind the labels to a real unit and hold them to the kit's own contract."""
    validate(chat, chat_labels.contract(brand(ad), tax))
    vision = chat_labels.observation(tax, chat, STAMP, "en")
    validate(vision, schemas(brand(ad), tax)["vision"])
    unit = {**UNITS.get(ad, UNITS["bike"]), "vision": vision}
    verify_unit(unit, ts(STAMP))
    return unit


def audit(tax, chat, ad="bike"):
    seen = audit_unit(record(tax, chat, ad), FLOOR)
    return seen["eligible_axes"] | seen["segments"][0]["eligible_tags"]


class Record(TestCase):
    def setUp(self):
        self.chat = {
            "model": "chat-claude",
            "checked": False,
            "labels": {
                "intended_audience": {
                    "value": "commuters",
                    "said": "Commuters",
                    "sure": 95,
                    "where": 'Text: "For people who ride to work."',
                    "from": ["primary"],
                    "picked": False,
                },
                "angle": {
                    "value": "benefit",
                    "said": "Benefit",
                    "sure": 60,
                    "where": 'Headline: "From bike lane to desk."',
                    "from": ["headline"],
                    "picked": False,
                },
                "subject": {
                    "value": "person_using_product",
                    "said": "Person using product",
                    "sure": 92.5,
                    "where": "Rider seen from behind",
                    "from": ["pixels"],
                    "picked": False,
                },
            },
        }

    def test_it_is_a_models_answer_with_the_chats_own_numbers(self):
        unit = record(FOCUS, self.chat)
        vision = unit["vision"]
        self.assertEqual(
            [vision[k] for k in ("source", "model_ref", "prompt_version", "locale")],
            ["model", "chat-claude", "chat-v1", "en"],
        )
        self.assertEqual(vision["observed_at"], STAMP)
        self.assertEqual(vision["taxonomy_version"], "focus-v1")
        self.assertEqual(vision["axes"]["angle"]["confidence"], 0.6)
        self.assertEqual(vision["segments"][0]["tags"]["subject"]["confidence"], 0.925)
        self.assertEqual(vision["axes"]["need"]["value"], "unclear")
        notes = {e["id"]: e for e in vision["evidence"]}
        cited = vision["axes"]["intended_audience"]["evidence_ids"]
        self.assertEqual(
            [notes[i]["note"] for i in cited], ['Text: "For people who ride to work."']
        )
        # Under the brand's 80%, so it is stored but not used.
        self.assertEqual(
            audit(FOCUS, self.chat),
            {"intended_audience": "commuters", "subject": "person_using_product"},
        )
        self.assertEqual(
            audit_unit(unit, FLOOR)["axis_issues"]["angle"], "low_confidence"
        )

    def test_a_persons_pick_is_used_and_says_what_the_chat_said(self):
        self.chat["checked"] = True
        self.chat["labels"]["angle"].update(value="identity", picked=True)
        self.chat["labels"]["need"] = {
            "value": "routine",
            "said": "",
            "sure": None,
            "where": "",
            "from": ["pixels"],
            "picked": True,
        }
        vision = record(FOCUS, self.chat)["vision"]
        self.assertEqual(vision["source"], "model")
        self.assertEqual(vision["prompt_version"], "chat-v1-checked")
        notes = {e["id"]: e["note"] for e in vision["evidence"]}

        def note(name):
            return notes[vision["axes"][name]["evidence_ids"][0]]

        self.assertEqual(
            note("angle"),
            'A person picked this. The chat said "Benefit", 60% sure.'
            ' Headline: "From bike lane to desk."',
        )
        self.assertEqual(note("need"), "A person picked this. The chat gave no answer.")
        self.assertEqual(vision["axes"]["angle"]["confidence"], 1)
        used = audit(FOCUS, self.chat)
        self.assertEqual((used["angle"], used["need"]), ("identity", "routine"))

    def offer(self, **changes):
        """An offer in a saved form, next to the other labels."""
        self.chat["labels"]["offer_type"] = {
            "value": "trial",
            "said": "Trial",
            "sure": 100,
            "where": 'Text: "For people who ride to work."',
            "from": ["primary"],
            "picked": False,
            **changes,
        }
        return audit_unit(record(FOCUS, self.chat), FLOOR)

    def test_an_offer_that_a_person_picked_is_a_note(self):
        """A yes can't stand in for a condition that nobody wrote down."""
        self.chat["checked"] = True
        for change in (
            {},
            {"sure": 40},
            {"value": "gift"},
            {"said": "", "sure": None, "where": "", "from": ["pixels"]},
        ):
            with self.subTest(change):
                found = self.offer(picked=True, **change)
                self.assertNotIn("offer_type", found["eligible_axes"])
                self.assertIn("intended_audience", found["eligible_axes"])

    def test_an_offer_that_nobody_picked_waits(self):
        for name, checked, change in (
            ("nobody picked anything", False, {}),
            ("only another label was picked", True, {}),
            # A chat can write anything here.
            ("the chat says so", True, {"where": "A person picked this. The post"}),
        ):
            with self.subTest(name):
                self.chat["checked"] = checked
                self.chat["labels"]["angle"]["picked"] = checked
                found = self.offer(**change)
                self.assertEqual(
                    found["axis_issues"].get("offer_type"), "offer_needs_check"
                )
                self.assertEqual("angle" in found["eligible_axes"], checked)
        found = self.offer(value="none")
        self.assertNotIn("offer_type", found["eligible_axes"])

    def test_long_text_fits_the_note(self):
        label = self.chat["labels"]["angle"]
        label.update(said="x" * 400, where="y" * 400, picked=True)
        unit = record(FOCUS, self.chat)
        self.assertLessEqual(
            max(len(e["note"]) for e in unit["vision"]["evidence"]), 220
        )

    def test_a_changed_file_is_refused(self):
        for change in (
            {"model": "chat-unknown"},
            {"labels": {"made_up": self.chat["labels"]["angle"]}},
            {"labels": {"angle": {**self.chat["labels"]["angle"], "value": "best"}}},
            {"labels": {"angle": {**self.chat["labels"]["angle"], "sure": 101}}},
        ):
            with self.subTest(change), self.assertRaises(ValueError):
                validate(
                    {**self.chat, **change}, chat_labels.contract(brand("bike"), FOCUS)
                )
        with self.assertRaises(ValueError):
            # A picture label can't rest on the words around the picture.
            self.chat["labels"]["subject"]["from"] = ["headline"]
            record(FOCUS, self.chat)
        with self.assertRaises(ValueError):
            # No percentage and nobody checked it.
            self.chat["labels"]["subject"].update({"from": ["pixels"], "sure": None})
            record(FOCUS, self.chat)
