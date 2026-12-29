"""A finish line says what it counts, and stays true when the account changes."""

import json

from pottery import BOOKINGS, EXAMPLE, Studio
from src.creative_signal.ad_briefs import shown
from src.creative_signal.workspace import load_workspace

VISITS = "Results (Website visits, 1-day click)"


class Case(Studio):
    def give(self, **changes):
        brief = json.loads((EXAMPLE / "briefs.json").read_text("utf8"))["briefs"][0]
        path = self.home / "ideas.json"
        path.write_text(json.dumps({"briefs": [brief | changes]}), encoding="utf8")
        self.run_kit("next-briefs", "--briefs", path, "--assistant", "example")

    def shown(self):
        return self.data()["briefs"][-1]


class Counted(Case):
    def setUp(self):
        super().setUp()
        self.load()
        self.label()
        self.run_kit("good-cost", "12")

    def count_visits(self):
        rows = self.rows("results.csv")
        self.write(
            "results.csv",
            [
                {VISITS if k == BOOKINGS else k: 1 if k == BOOKINGS else v
                 for k, v in row.items()}
                for row in rows
            ],
        )
        self.load("2026-11-03")

    def test_the_line_names_its_result_rule_currency_and_amount(self):
        self.give(judge_by="result", evidence="own_gap")
        finish = self.shown()["finish"]
        self.assertEqual(
            finish["counts"],
            dict(
                name="Class bookings",
                rule="7-day click",
                currency="USD",
                amount="12.00",
            ),
        )
        self.assertIn("Class bookings (7-day click)", finish["result"])
        self.assertNotIn("other", finish)

    def test_another_result_gives_a_warning_and_moves_nothing(self):
        self.give(judge_by="result", evidence="own_gap")
        before = self.shown()["finish"]
        self.count_visits()
        after = self.shown()["finish"]
        said = after.pop("other")
        self.assertEqual(after, before)
        self.assertIn("Website visits (1-day click)", said)
        self.assertIn("Class bookings (7-day click)", said)
        self.assertIn("USD 12.00 or less, your goal.", after["good"])

    def test_the_cost_next_to_a_click_target_is_kept_the_same_way(self):
        self.give(judge_by="click", based_on=["ad-007"], evidence="own_gap")
        self.assertEqual(self.shown()["finish"]["counts"]["amount"], "12.00")
        self.count_visits()
        self.assertIn("Website visits", self.shown()["finish"]["other"])

    def test_a_brief_from_before_says_that_it_does_not_know(self):
        self.give(judge_by="result", evidence="own_gap")
        path = self.workspace / "ads/briefs.json"
        saved = json.loads(path.read_text("utf8"))
        for key in ("counts", "result"):
            saved["briefs"][-1]["finish"].pop(key)
        path.write_text(json.dumps(saved), encoding="utf8")
        self.count_visits()
        self.assertIn("doesn’t say which result", self.shown()["finish"]["other"])


class Goals(Case):
    def setUp(self):
        super().setUp()

        def sell(rows):
            for row in rows:
                if row["Campaign"] != "First class":
                    row["Goal"] = "Sales"

        self.edit("ads.csv", sell)
        self.load()
        self.label()

    def test_a_click_target_from_two_goals_is_refused(self):
        based = dict(based_on=["ad-007", "ad-001"], evidence="own_gap")
        with self.assertRaisesRegex(ValueError, "different goals") as caught:
            self.give(judge_by="click", **based)
        self.assertIn("ad-007 (conversion)", str(caught.exception))
        self.assertIn("ad-001 (", str(caught.exception))
        self.give(judge_by="result", **based)  # A cost means the same in both.

    def test_one_goal_is_fine(self):
        self.give(judge_by="click", based_on=["ad-007"], evidence="own_gap")
        self.assertEqual(self.shown()["judge_by"], "click")


class Middle(Case):
    """Plays at the middle of a video set no goal since 1.7.0."""

    def test_a_new_brief_cannot_be_judged_by_it(self):
        self.load()
        self.label()
        with self.assertRaisesRegex(ValueError, "Choose judge_by from"):
            self.give(judge_by="watch", format="video", evidence="own_gap")
        self.assertEqual(self.data()["briefs"], [])

    def test_one_from_before_shows_no_goal(self):
        self.load()
        self.label()
        self.give(judge_by="stop", format="video", evidence="own_gap")
        path = self.workspace / "ads/briefs.json"
        saved = json.loads(path.read_text("utf8"))
        saved["briefs"][-1]["judge_by"] = "watch"
        saved["briefs"][-1]["finish"]["good"] = "50% or more. Your usual is 40%."
        path.write_text(json.dumps(saved), encoding="utf8")
        brand, *_ = load_workspace(self.workspace)
        finish = shown(self.workspace, brand, {}, {}, [], None)[-1]["finish"]
        self.assertTrue(finish["open"])
        self.assertNotRegex(finish["good"], r"\d%")


class NextResult(Case):
    def test_stop_and_more_do_not_promise_the_next_cost(self):
        self.load()
        for question in ("stop", "more"):
            notes = " ".join(self.ask(question)["notes"])
            self.assertIn("doesn’t say what the next result costs", notes)
