"""Two people measure the labels. Acceptance tests from the docs, with counts by hand."""

import json
import random
import re
import unittest
from html import unescape
from unittest.mock import patch

import ads_folder
import draft_case as made
import pottery
from draft_case import BOWL, MUG, VASE
from src.creative_signal.quality_check import SCHEMA, likely

HOOK, OPEN = "hook_tactic", "cant_tell"
KINDS = {
    ("similar", "similar"): "close_variation",
    ("similar", "different"): "message_variation",
    ("different", "similar"): "visual_refresh",
    ("different", "different"): "distinct_concept",
}
LOOK, PROMISE = ("files", "layout"), ("labels", "words")


class Measure(made.Draft):
    def make(self, *more):
        self.made = self.run_kit("check-labels", *more)
        folder = self.workspace / "ads/quality"
        self.plan = json.loads((folder / "plan.json").read_text("utf8"))
        self.html = (folder / "rate.html").read_text("utf8")
        return self.made

    def person(self, name, labels=(), pairs=(), **changes):
        """The file that one person saves at the end of the page."""
        reply = dict(
            schema=SCHEMA,
            code=self.plan["code"],
            rater=name,
            labels=dict(labels),
            pairs={str(n): row for n, row in dict(pairs).items()},
        )
        return self._save(f"{name.strip() or 'nobody'}.json", reply | changes)

    def count(self, one, two):
        """Both people's labels and pairs. Each is labels, pairs or only labels."""
        files = [self.person(n, *given) for n, given in (("Ada", one), ("Ben", two))]
        return self.run_kit("check-labels", "--raters", *files)

    def hooks(self, rows):
        """One label for some ads, as each of the two people gave it."""
        sides = [
            {ad: {HOOK: two[n]} for ad, two in rows.items() if two[n]} for n in (0, 1)
        ]
        return self.count((sides[0],), (sides[1],))

    def share(self, found):
        return found["right"], found["of"]


class Page(Measure):
    def test_it_gives_no_label_result_or_name_away(self):
        self.make()
        for row in self.rows("ads.csv"):
            for key in ("Ad name", "Campaign"):
                self.assertNotRegex(self.html, rf">[^<]*\b{re.escape(row[key])}\b: ")
            self.assertNotIn(row["Campaign"] + "<", self.html)
        for said in (" selected", " checked", "USD", "spend", "confidence", "Cost per"):
            self.assertNotIn(said, self.html)
        for way in ("found", '"files"', "same_photo", "result_first&quot;"):
            self.assertNotIn(way, self.html)

    def test_other_results_make_the_very_same_page(self):
        self.make()
        before = self.html
        change = lambda row: row.update({pottery.SPEND: "123.45", pottery.BOOKINGS: "9"})
        self.results(change, lambda row: pottery.of(row, pottery.MUG))
        self.reload(change=lambda rows: rows)
        self.make()
        self.assertEqual(self.html, before)

    def test_every_ad_and_every_pair_is_asked_in_the_same_way(self):
        """If one looked another way, a person could guess what the kit thinks."""
        self.make()
        parts = re.findall(r"<article>.*?</article>", self.html, re.S)
        asks = {"Ad": set(), "Pair": set()}
        for part in parts:
            kind = re.search(r"<h2>(Ad|Pair) \d+ of \d+</h2>", part)[1]
            start = '<div class="field">' if kind == "Ad" else "<fieldset"
            ask = part[part.index(start) :]
            ask = re.sub(r'(id|for|data-ad|data-pair|name)="[^"]*"', "", ask)
            asks[kind].add(ask)
        self.assertEqual([len(asks["Ad"]), len(asks["Pair"])], [1, 1])
        self.assertEqual(len(parts), self.made["ads"] + self.made["pairs"])

    def test_words_of_an_ad_are_only_text(self):
        bad = "<script>alert(1)</script> A mug wants “stoneware” & love."
        self.one_ad(pottery.MUG, Headline=bad)
        self.make()
        self.assertNotIn("<script>alert", self.html)
        self.assertIn(bad, unescape(self.html))

    def test_copies_of_an_ad_count_once(self):
        """One more Mug with other words, and one more Bowl in another picture."""
        before = self.make()["ads"]
        self.plain("plate.png", "#8FA98F").rename(self.loaded("plate.png"))
        mug, bowl = (
            next(r for r in self.rows("ads.csv") if pottery.of(r, n)) for n in (7, 9)
        )
        new = [
            mug
            | {
                "Ad ID": "99000000000013",
                "Ad name": "Mug again",
                "Headline": "Come for a whole Saturday with your friends.",
                "Post text": "We have tea and a big table for everybody who comes.",
            },
            bowl
            | {
                "Ad ID": "99000000000014",
                "Ad name": "Bowl again",
                "Files": "plate.png",
            },
        ]
        self.edit(
            "results.csv",
            lambda rows: rows + [rows[-1] | {"Ad ID": row["Ad ID"]} for row in new],
        )
        self.reload(change=lambda rows: rows + new)
        found = self.make()
        self.assertEqual(found["ads"], before)
        for two in ({MUG, "ad-013"}, {BOWL, "ad-014"}):
            self.assertEqual(len(two & {*self.plan["labels"]}), 1)
        self.assertEqual(found["left_out"], 14 - before)

    def test_it_takes_up_to_as_many_ads_as_asked(self):
        self.assertEqual(self.make("--ads", "4")["ads"], 4)
        with self.assertRaises(ValueError):
            self.make("--ads", "0")


class Labels(Measure):
    def setUp(self):
        super().setUp()
        self.make()

    def test_counts_by_hand(self):
        """Right, wrong, open and too much are four things. Each is counted apart."""
        found = self.hooks(
            {
                "ad-001-v2": ("pattern_break",) * 2,  # The kit says so too.
                "ad-006": ("comparison",) * 2,  # And here.
                "ad-003": ("question",) * 2,  # The kit says how_to. Wrong.
                "ad-004": (OPEN,) * 2,  # The kit is sure. It claims too much.
                "ad-005": ("number", "list"),  # No truth, whatever the kit says.
                MUG: ("result_first",) * 2,  # The kit's label waits. Open.
                "ad-011": ("list",) * 2,  # The kit has none. Open.
                "ad-010": ("demonstration", None),  # Only one person. Not counted.
            }
        )["labels"][HOOK]
        self.assertEqual(self.share(found["people_agree"]), (6, 7))
        self.assertEqual(self.share(found["right"]), (2, 3))
        self.assertEqual(self.share(found["answered"]), (3, 5))
        self.assertEqual(
            found["wrong"], [dict(ad="ad-003", kit="how_to", people="question")]
        )
        self.assertEqual(found["claims_too_much"], ["ad-004"])
        self.assertEqual(found["left_open"], [MUG, "ad-011"])
        self.assertEqual(found["people_differ"], ["ad-005"])
        sure = found["by_confidence"]
        self.assertEqual(self.share(sure["90% or more"]), (2, 3))
        self.assertEqual(self.share(sure["under 70%"]), (1, 1))
        self.assertEqual(self.share(sure["70 to 89%"]), (0, 0))
        self.assertIsNone(sure["70 to 89%"]["share"])

    def test_each_label_has_its_own_count(self):
        one = {"ad-006": {HOOK: "question", "angle": "comparison"}}
        found = self.count((one,), (one,))["labels"]
        self.assertEqual(self.share(found[HOOK]["right"]), (0, 1))
        self.assertEqual(self.share(found["angle"]["right"]), (1, 1))
        self.assertEqual(self.share(found["need"]["right"]), (0, 0))
        self.assertIsNone(found["need"]["right"]["likely"])

    def test_a_made_up_study_with_known_counts(self):
        """Every label of every ad falls into one of six cases, drawn with a seed."""
        from src.creative_signal import new_ads

        draw, tally = random.Random(20261231), {}
        desk = new_ads._Desk(self.workspace)
        values, used = self.choices(), self.used(desk)
        # Two other tests are about labels that the page doesn't offer, or nobody gave.
        values = {a: one for a, one in values.items() if used[a] and used[a] <= {*one}}
        self.assertGreater(len(values), 3)
        one, two = {}, {}
        for ad in self.plan["labels"]:
            for axis, listed in values.items():
                label = (desk.versions[ad][1]["labels"] or {}).get(axis)
                kit = label["value"] if label and label["state"] == "sure" else None
                case = draw.choice("right wrong tell differ alone none".split())
                other = draw.choice([v for v in listed if v != kit])
                said = {
                    "right": (kit or other,) * 2,
                    "wrong": (other,) * 2,
                    "tell": (OPEN,) * 2,
                    "differ": (other, OPEN),
                    "alone": (other, None),
                    "none": (None, None),
                }[case]
                for person, value in zip((one, two), said):
                    if value:
                        person.setdefault(ad, {})[axis] = value
                row = tally.setdefault(axis, dict.fromkeys(
                    "agree both right used clear much wrong".split(), 0
                ))
                row["both"] += case in ("right", "wrong", "tell", "differ")
                row["agree"] += case in ("right", "wrong", "tell")
                row["clear"] += case in ("right", "wrong")
                row["used"] += case in ("right", "wrong") and bool(kit)
                row["right"] += case == "right" and bool(kit)
                row["wrong"] += case == "wrong" and bool(kit)
                row["much"] += case == "tell" and bool(kit)
        found = self.count((one,), (two,))["labels"]
        self.assertGreater(sum(row["wrong"] for row in tally.values()), 5)
        self.assertGreater(sum(row["much"] for row in tally.values()), 5)
        for axis, row in tally.items():
            with self.subTest(axis):
                got = found[axis]
                self.assertEqual(
                    self.share(got["people_agree"]), (row["agree"], row["both"])
                )
                self.assertEqual(self.share(got["right"]), (row["right"], row["used"]))
                self.assertEqual(
                    self.share(got["answered"]), (row["used"], row["clear"])
                )
                self.assertEqual(len(got["wrong"]), row["wrong"])
                self.assertEqual(len(got["claims_too_much"]), row["much"])
                self.assertEqual(
                    len(got["people_differ"]), row["both"] - row["agree"]
                )

    def test_people_can_choose_every_label_that_the_kit_uses(self):
        """Without it, two people can't even say that the kit is right."""
        from src.creative_signal import new_ads

        found = self.choices()
        for axis, used in self.used(new_ads._Desk(self.workspace)).items():
            with self.subTest(axis):
                self.assertLessEqual(used, {*found[axis]})

    def test_a_label_that_the_kit_never_gave_is_only_open(self):
        """The labels of the example have no benefit. People can still name one."""
        one = {"ad-006": {"benefit": "functional", HOOK: "comparison"}}
        found = self.count((one,), (one,))["labels"]
        self.assertEqual(found["benefit"]["left_open"], ["ad-006"])
        self.assertEqual(self.share(found["benefit"]["right"]), (0, 0))
        self.assertEqual(self.share(found["benefit"]["answered"]), (0, 1))
        self.assertEqual(self.share(found[HOOK]["right"]), (1, 1))

    def test_a_correction_by_a_person_is_no_credit_for_the_model(self):
        """The model was sure of how_to. A person made it a question, and was right."""
        with patch("src.creative_signal.ad_import.refresh", made.build):
            self.run_kit("save-labels", "--correct", f"ad-003:{HOOK}=question")
        found = self.hooks({"ad-003": ("question",) * 2})["labels"][HOOK]
        self.assertEqual(self.share(found["right"]), (1, 1))  # The kit uses it.
        self.assertEqual(self.share(found["by_confidence"]["90% or more"]), (0, 1))

    def used(self, desk):
        """The sure labels of the ads on the page."""
        found = {axis: set() for axis in self.choices()}
        for ad in self.plan["labels"]:
            for axis, label in (desk.versions[ad][1]["labels"] or {}).items():
                if axis in found and label["state"] == "sure":
                    found[axis].add(label["value"])
        return found

    def choices(self):
        """What the page lets a person choose for each label."""
        found = {}
        for axis, options in re.findall(
            r'<select[^>]* data-axis="(\w+)">(.*?)</select>', self.html, re.S
        ):
            listed = re.findall(r'<option value="([^"]*)"', options)
            found[axis] = [v for v in listed if v not in ("", OPEN)]
        return found

    def test_an_ad_that_changed_since_is_left_out(self):
        rows = {ad: ("question",) * 2 for ad in (MUG, "ad-003")}
        before = self.hooks(rows)
        self.assertEqual(before["changed_since"], 0)
        pairs = {n: dict(look="similar", promise="similar") for n in self.numbers(MUG)}
        self.correct("A mug loves porcelain.")
        found = self.hooks(rows)
        self.assertEqual(found["changed_since"], 1)
        self.assertEqual(found["ads"], before["ads"] - 1)
        hook = found["labels"][HOOK]
        self.assertEqual(self.share(hook["people_agree"]), (1, 1))
        self.assertEqual(hook["left_open"], [])
        self.assertTrue(pairs)
        found = self.count(({}, pairs), ({}, pairs))["pairs"]["finding"]
        self.assertEqual(found["look"]["similar_found"]["of"], 0)
        self.assertEqual(found["promise"]["people_agree"]["of"], 0)

    def correct(self, headline):
        """Mug gets other words for the same version, through to-fix.csv."""
        head = ["Ad", "Version", "Headline"]
        ads_folder.table(self.ads / "to-fix.csv", head, [[MUG, 1, headline]])
        self.reload(change=lambda rows: rows)

    def numbers(self, ad):
        return [n for n, p in enumerate(self.plan["pairs"]) if ad in p["ads"]]

    def test_counting_changes_nothing_in_the_workspace(self):
        read = lambda: {
            p: p.read_bytes() for p in self.workspace.rglob("*") if p.is_file()
        }
        before = read()
        self.assertFalse(self.hooks({"ad-006": ("question",) * 2})["saved"])
        self.assertEqual(read(), before)


class Range(unittest.TestCase):
    def test_the_likely_range_matches_known_values(self):
        """Wilson's 95% interval for shares, as in the usual tables."""
        for right, number, low, high in (
            (8, 10, 0.490, 0.943),
            (0, 10, 0.000, 0.278),
            (10, 10, 0.722, 1.000),
            (1, 1, 0.207, 1.000),
            (50, 100, 0.404, 0.596),
            (95, 100, 0.888, 0.978),
        ):
            with self.subTest(right=right, number=number):
                found = likely(right, number)
                self.assertAlmostEqual(found[0], low, delta=0.0011)
                self.assertAlmostEqual(found[1], high, delta=0.0011)
        self.assertIsNone(likely(0, 0))

    def test_more_ads_give_a_narrower_range(self):
        wide, small = likely(16, 20), likely(80, 100)
        self.assertGreater(wide[1] - wide[0], small[1] - small[0])


class Pairs(Measure):
    def setUp(self):
        super().setUp()
        self.make()
        self.assertGreater(len(self.plan["pairs"]), 8)

    def both(self, rows, other=None):
        one = {n: dict(zip(("look", "promise"), row)) for n, row in rows.items()}
        two = {
            n: dict(zip(("look", "promise"), row)) for n, row in (other or rows).items()
        }
        return self.count(({}, one), ({}, two))["pairs"]

    def read(self, n, *first):
        self.first(*self.plan["pairs"][n]["ads"], *first)

    def test_two_ads_with_the_same_labels_are_found_by_them(self):
        """Vase and Bowl answer one question, for one audience and one reason."""
        (pair,) = [p for p in self.plan["pairs"] if {*p["ads"]} == {VASE, BOWL}]
        self.assertIn("labels", pair["found"])

    def test_judging_by_hand(self):
        similar, different = ("similar",) * 2, ("different",) * 2
        self.read(0, *similar)
        self.read(1, *different)  # People say that it repeats. This costs most.
        self.read(2, "unclear", "similar")
        self.read(4, *similar)
        self.read(5, *similar)
        said = {
            0: similar,
            1: similar,
            2: ("different", "similar"),
            3: different,  # Nobody saved a reading of it.
            4: similar,
            5: ("similar", OPEN),
        }
        found = self.both(said, said | {4: ("different", "similar")})["judging"]
        self.assertEqual(self.share(found["right"]), (1, 2))
        self.assertEqual(found["left_open"], 1)
        self.assertEqual(
            found["called_new_but_repeats"], [self.plan["pairs"][1]["ads"]]
        )
        self.assertEqual(
            sorted((r["people"], r["reading"], r["pairs"]) for r in found["table"]),
            [
                ("close_variation", "close_variation", 1),
                ("close_variation", "distinct_concept", 1),
                ("visual_refresh", "open", 1),
            ],
        )

    def test_finding_by_hand_with_the_look_and_the_promise_apart(self):
        draw = random.Random(7)
        words = ("similar", "different", OPEN)
        said = {
            n: (draw.choice(words), draw.choice(words))
            for n in range(len(self.plan["pairs"]))
        }
        found = self.both(said)["finding"]
        for part, ways, place in (("look", LOOK, 0), ("promise", PROMISE, 1)):
            with self.subTest(part):
                hit = {"similar": [], "different": []}
                for n, row in said.items():
                    if row[place] != OPEN:
                        ways_of = self.plan["pairs"][n]["found"]
                        hit[row[place]].append(any(w in ways_of for w in ways))
                for key, name in (
                    ("similar_found", "similar"),
                    ("different_but_found", "different"),
                ):
                    self.assertTrue(hit[name])
                    self.assertEqual(
                        self.share(found[part][key]), (sum(hit[name]), len(hit[name]))
                    )

    def test_a_reading_changes_judging_and_never_finding(self):
        said = {n: ("similar", "similar") for n in range(6)}
        before = self.both(said)
        self.read(0, "different", "different")
        after = self.both(said)
        self.assertEqual(after["finding"], before["finding"])
        self.assertEqual(self.share(before["judging"]["right"]), (0, 0))
        self.assertEqual(self.share(after["judging"]["right"]), (0, 1))

    def test_all_four_classes_follow_from_the_two_answers(self):
        for n, (two, kind) in enumerate(KINDS.items()):
            self.read(n, *two)
        found = self.both({n: two for n, two in enumerate(KINDS)})["judging"]
        self.assertEqual(self.share(found["right"]), (4, 4))
        self.assertEqual({r["people"] for r in found["table"]}, {*KINDS.values()})

    def test_two_people_who_both_cannot_tell_agree(self):
        """It counts that way for the labels, under the same name."""
        found = self.both({0: (OPEN, OPEN), 1: ("similar", "similar")})["finding"]
        self.assertEqual(self.share(found["look"]["people_agree"]), (2, 2))
        self.assertEqual(self.share(found["look"]["similar_found"])[1], 1)


class Files(Measure):
    def setUp(self):
        super().setUp()
        self.make()

    def refused(self, says, *files):
        with self.assertRaisesRegex(ValueError, says):
            self.run_kit("check-labels", "--raters", *files)

    def test_one_person_cannot_be_two(self):
        ada = self.person("Ada")
        self.refused("Two different people", ada, ada)
        self.refused("Two different people", ada, self.person(" ADA "))
        self.refused("name or initials", ada, self.person("  "))

    def test_equal_answers_from_two_people_are_mentioned(self):
        one = {"ad-006": {HOOK: "question"}}
        self.assertTrue(self.count((one,), (one,))["notes"])
        other = {"ad-006": {HOOK: "number"}}
        self.assertFalse(self.count((one,), (other,))["notes"])

    def test_files_from_another_selection_are_refused(self):
        ada, ben = self.person("Ada"), self.person("Ben")
        self.run_kit("check-labels", "--raters", ada, ben)
        self.refused("another selection", ada, self.person("Cleo", code="0" * 16))
        self.make("--ads", "5")
        self.refused("another selection", ada, ben)

    def test_answers_that_are_not_on_the_page_are_refused(self):
        ada = self.person("Ada")
        ad = self.plan["labels"][0]
        for name, bad in dict(
            value=dict(labels={ad: {HOOK: "made_up"}}),
            listed=dict(labels={ad: {HOOK: ["question"]}}),
            axis=dict(labels={ad: {"spend": "question"}}),
            ad=dict(labels={"ad-999": {HOOK: "question"}}),
            pair=dict(pairs={str(len(self.plan["pairs"])): dict(look="similar")}),
            part=dict(pairs={"0": dict(cost="similar")}),
            said=dict(pairs={"0": dict(look="close_variation")}),
            more=dict(result="good"),
        ).items():
            with self.subTest(name):
                self.refused("isn’t", ada, self.person("Ben", **bad))


if __name__ == "__main__":
    unittest.main()
