"""What ask-ads says about labels: leads to test, and never a verdict. All fictional.

These tests look for what an answer has to mean. They don’t fix its sentences.
"""

import json
import re
from unittest import TestCase

from src.creative_signal import ad_questions as questions
from test_ad_groups import BRAND, GUIDE, ad, day

SETTINGS = dict(currency="USD", result=dict(name="Leads"))
LABELS = {"Orientation", "Materials", "Wheel", "Still scene", "Step sequence"}
LABELS |= {"Text card"}
VERDICT = r"(?i)\bworks? well\b|(?<!often )\bcosts? more\b"
SCENE, STEPS, CARD = "still_scene", "step_sequence", "text_card"


def made(n, spend, results, theme=None, look=None, **more):
    """An ad that ran for 14 days and got everything on the first one."""
    days = [day(spend, leads=results)] + [day("0.00", leads=0)] * 13
    pairs = dict(messaging_theme=theme, visual_format=look)
    labels = {axis: value for axis, value in pairs.items() if value} or None
    return ad(n, days, labels=labels, name=f"Ad number {n}", **more)


def several(start, results, *labels, spend="200.00", **more):
    return [
        made(n, spend, count, *labels, **more) for n, count in enumerate(results, start)
    ]


# Five ads are a bit cheaper than seven others. None of them is clear by itself.
LEADS = several(1, [13] * 5, "orientation", SCENE)
LEADS += several(6, [10, 10, 9, 9, 8, 8, 8], "materials", STEPS)
# One ad works well by itself and one costs more. That makes no pattern.
ALONE = [
    made(1, "1000.00", 100, "orientation", SCENE),
    made(2, "1000.00", 40, "materials", STEPS),
]
# Two ads that cost the same.
EQUAL = [
    made(1, "1000.00", 50, "orientation", SCENE),
    made(2, "1000.00", 50, "materials", STEPS),
]
# The first five days, with all the results.
SHORT = dict(first="2026-10-01", last="2026-10-05")


def nodes(value, path=()):
    """Each part of an answer that has names of its own, and where it stands."""
    if isinstance(value, dict):
        yield path, value
        for key, more in value.items():
            yield from nodes(more, (*path, key))
    elif isinstance(value, list):
        for more in value:
            yield from nodes(more, path)


def sentences(text):
    return re.split(r"(?<=[.!?])\s+", text)


class Ask(TestCase):
    def ask(self, question, ads, settings=SETTINGS, **choice):
        found = questions.answer(question, ads, settings, BRAND, GUIDE, **choice)
        json.dumps(found)  # An assistant gets it as JSON.
        self.no_verdict(found)
        return found

    def no_verdict(self, found):
        """No group stands under a verdict, and none has one as its own answer."""
        for path, node in nodes(found):
            self.assertNotIn("only_one_ad", node)
            mine = LABELS & {v for v in node.values() if isinstance(v, str)}
            if not mine or "ad" in node:
                continue
            self.assertFalse({"works_well", "costs_more"} & set(path), (path, node))
            for key in ("status", "verdict", "answer", "key"):
                self.assertNotIn(
                    node.get(key),
                    ("Works well", "Costs more", "About average", "good", "costly"),
                    node,
                )
        for path, node in nodes(found):
            for key in ("works_well", "costs_more"):  # A bare list of names.
                listed = node.get(key)
                if isinstance(listed, list):
                    names = {name for name in listed if isinstance(name, str)}
                    self.assertFalse(LABELS & names, (path, node))

    def about(self, found, *words):
        """The sentences of the answer with one of these words in them."""
        said = sentences(found["say"])
        return [text for text in said if any(word in text for word in words)]

    def evidence(self, found):
        """Everything but the rules, which explain all the words there are."""
        rest = {k: v for k, v in found.items() if k not in ("rules", "status_rule")}
        return json.dumps(rest, ensure_ascii=False)


class Works(Ask):
    def test_patterns_are_named_as_leads(self):
        found = self.ask("works", LEADS)
        good, dear = self.about(found, "Orientation"), self.about(found, "Materials")
        self.assertTrue(good and dear, found["say"])
        self.assertRegex(" ".join(good), r"(?i)\btest|\blead")
        self.assertRegex(" ".join(dear), r"(?i)\boften\b")
        # No ad of this account has a clear answer, so nothing at all has a verdict.
        for text in good + dear:
            self.assertNotRegex(text, VERDICT)
        for path, node in nodes(found["lists"]):
            for text in filter(lambda value: isinstance(value, str), node.values()):
                self.assertNotRegex(text, VERDICT, path)

    def test_a_pattern_has_its_numbers_next_to_it(self):
        """How many ads it has, what they cost, and how many are on which side."""
        found = self.ask("works", LEADS)
        rows = [
            node for _, node in nodes(found["lists"]) if "Orientation" in node.values()
        ]
        self.assertTrue(rows, found["lists"])
        said = json.dumps(rows[0], ensure_ascii=False)
        self.assertIn("USD 15.38", said)  # 1000.00 for 65 results.
        self.assertRegex(said, r"\b5\b")

    def test_a_label_without_a_pattern_is_no_lead(self):
        ads = [*LEADS[:5], made(20, "200.00", 13, "wheel", CARD), *LEADS[5:]]
        found = self.ask("works", ads)
        self.assertTrue(self.about(found, "Orientation"))
        self.assertEqual(self.about(found, "Wheel", "Text card"), [])

    def test_without_a_pattern_it_names_the_ads_that_work_well(self):
        found = self.ask("works", ALONE)
        self.assertRegex(found["say"], r"(?i)\bno\b|\bnone\b|n’t\b|\bnot\b")
        said = self.evidence(found)
        self.assertIn("Ad number 1", said)
        # The same place that names the ad also says its labels.
        places = [json.dumps(node, ensure_ascii=False) for _, node in nodes(found)]
        places = [found["say"], *places[1:]]
        labels = ("Orientation", "Still scene")
        self.assertTrue(
            any(
                "Ad number 1" in text and all(l in text for l in labels)
                for text in places
            ),
            said,
        )
        for text in self.about(found, "Ad number 2"):
            self.assertNotRegex(text, r"(?i)\bworks? well\b")
        self.assertNotRegex(found["say"], r"(?i)worth a test")

    def test_an_ad_that_is_not_clear_yet_is_not_named_as_one_that_works(self):
        """It looks cheaper. That is a lean and no answer."""
        ads = several(1, [13, 10, 10, 10], "orientation", SCENE)
        found = self.ask("works", ads)
        self.assertEqual(self.about(found, "Ad number"), [])
        self.assertNotIn('"ad-001"', self.evidence(found))

    def test_without_a_pattern_and_without_a_good_ad(self):
        found = self.ask("works", EQUAL)
        self.assertRegex(found["say"], r"(?i)\bno\b|\bnone\b|n’t\b|\bnot\b")
        self.assertNotIn("Ad number", self.evidence(found))

    def test_one_ad_alone_is_never_a_lead(self):
        """Also if it has nearly all the results of the account."""
        found = self.ask("works", [*ALONE, made(3, "500.00", 20, "wheel", CARD)])
        self.assertNotRegex(found["say"], r"(?i)worth a test|\boften\b")

    def test_a_goal_changes_the_ads_and_not_the_leads(self):
        found = self.ask("works", LEADS, SETTINGS | dict(goal="60"))
        for name, word in (("Orientation", r"\btest|\blead"), ("Materials", "often")):
            said = " ".join(self.about(found, name))
            self.assertRegex(said, rf"(?i){word}")

    def test_what_it_says_when_nothing_can_be_judged_stays(self):
        self.assertIn("5 days are too short", self.ask("works", LEADS, **SHORT)["say"])
        bare = [made(n, "200.00", 10) for n in (1, 2)]
        self.assertIn("Label your ads first", self.ask("works", bare)["say"])

    def test_ads_without_labels_are_still_named_as_left_out(self):
        said = self.ask("works", [*LEADS, made(13, "200.00", 9)])["say"]
        self.assertIn("1 ad with 8% of the spend has no labels", said)


class Make(Ask):
    NONE = "No ad clearly works well yet"
    FULL = "already have an ad for every mix"

    def reason(self, ads, **choice):
        found = self.ask("make", ads, **choice)
        self.assertEqual(found["ideas"], [])
        self.assertIn("Customer questions", found["no_ad_yet"])
        return found["say"]

    def test_an_idea_names_the_ad_it_starts_from_and_its_cost(self):
        found = self.ask("make", ALONE)
        pairs = {(idea["theme"], idea["look"]) for idea in found["ideas"]}
        mixes = {("Orientation", "Step sequence"), ("Materials", "Still scene")}
        self.assertEqual(pairs, mixes)
        for idea in found["ideas"]:
            first = idea["why"][0]
            self.assertRegex(first, r"Ad number 1|ad-001")
            self.assertIn("USD 10.00", first)
            against = " ".join(idea["why"][1:])
            self.assertRegex(against, r"Ad number 2|ad-002")
            self.assertIn("USD 25.00", against)

    def test_an_idea_has_the_cost_of_the_ad_and_not_of_its_box(self):
        """The box costs USD 25.00 for a result, because of its second ad."""
        ads = [ALONE[0], made(3, "3000.00", 60, "orientation", SCENE)]
        ads.append(made(4, "1000.00", 50, "materials", STEPS))
        (idea,) = [
            idea
            for idea in self.ask("make", ads)["ideas"]
            if (idea["theme"], idea["look"]) == ("Orientation", "Step sequence")
        ]
        self.assertRegex(idea["why"][0], r"Ad number 1|ad-001")
        self.assertIn("USD 10.00", idea["why"][0])
        self.assertNotIn("USD 25.00", idea["why"][0])

    def test_no_ad_works_well(self):
        for name, ads in (("equal", EQUAL), ("only leads", LEADS)):
            with self.subTest(name):
                said = self.reason(ads)
                self.assertIn(self.NONE, said)
                self.assertNotIn(self.FULL, said)

    def test_every_mix_is_there(self):
        """An ad works well, and no box next to it is empty."""
        ads = [ALONE[0], made(2, "1000.00", 40, "materials", SCENE)]
        said = self.reason(ads)
        self.assertIn(self.FULL, said)
        self.assertNotIn(self.NONE, said)

    def test_a_good_ad_in_a_box_that_costs_the_same_as_the_others(self):
        """Its box is ordinary. The ad still works well, so that can’t be the reason."""
        ads = [ALONE[0], made(3, "3000.00", 60, "orientation", SCENE)]
        ads.append(made(4, "1000.00", 50, "materials", SCENE))
        said = self.reason(ads)
        self.assertIn(self.FULL, said)
        self.assertNotIn(self.NONE, said)

    def test_a_good_ad_without_clear_labels_still_works_well(self):
        """It starts no idea. But nobody may say that no ad works well."""
        ads = [
            made(1, "1000.00", 100),
            *several(2, [45, 44], "materials", STEPS, spend="1000.00"),
        ]
        self.assertNotIn(self.NONE, self.reason(ads))

    def test_a_good_ad_outside_of_the_view_is_no_reason(self):
        ads = [dict(one, campaign="Spring") for one in ALONE]
        ads += [
            dict(made(n, "1000.00", 50, "materials", STEPS), campaign="Autumn")
            for n in (3, 4)
        ]
        self.assertIn(self.NONE, self.reason(ads, campaign="Autumn"))

    def test_too_few_days_and_no_labels_keep_their_reason(self):
        self.assertIn("5 days are too short", self.reason(ALONE, **SHORT))
        bare = self.ask("make", [made(n, "200.00", 10) for n in (1, 2)])
        self.assertIn("Label your ads first", bare["say"])


class Everywhere(Ask):
    def test_no_answer_gives_a_label_a_verdict(self):
        """Every ready question, for each kind of account. `ask` looks at each answer."""
        mixed = [*LEADS, made(13, "2000.00", 300, "wheel", CARD)]
        mixed.append(made(14, "2000.00", 40, "wheel", SCENE))
        for ads in (LEADS, ALONE, EQUAL, mixed):
            for question in questions.ANSWERS:
                for more in ({}, dict(goal="20"), dict(minimum="150")):
                    with self.subTest(question, more=more):
                        name = "ad-001" if question == "ad" else None
                        self.ask(question, ads, SETTINGS | more, ad=name)
