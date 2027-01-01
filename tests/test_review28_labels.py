"""The question about unsure labels: what a person can't tell, and what comes next.

Findings of an independent review. All of it is made up.
"""

import json
import unittest

from pottery import EXAMPLE
from test_first_labels import Careful

from src.creative_signal.first_step import start


class Asked(Careful):
    def refused(self, *words):
        with self.assertRaises(ValueError) as caught:
            self.run_kit(*words)
        return str(caught.exception)


class DontKnow(Asked):
    def setUp(self):
        super().setUp()
        self.unsure(only=("need", "messaging_theme"))

    def rows(self):
        return {row["answer"]: row for row in self.run_kit("save-labels")["ask"]}

    def asks_first(self):
        return "labels that aren’t clear" in json.dumps(
            start(self.workspace), ensure_ascii=False
        )

    def test_i_dont_know_is_kept_and_nobody_asks_again(self):
        self.assertTrue(self.asks_first())
        for row in [*self.rows().values()]:
            found = self.again(row["if_unknown"])
            self.assertEqual(found["left_open"], {row["answer"]: row["ads"]})
        # One other label of the example was unsure already, and nobody answered that.
        self.assertEqual({*self.rows()}, {"hook_tactic=result_first"})
        self.assertFalse(self.asks_first())
        page = self.data()
        self.assertEqual(len(page["check"]), 1)
        self.assertNotIn("isn’t clear yet", " ".join(page["next"]["said"]))
        self.assertIn("You couldn’t tell for 10", self.run_kit("save-labels")["say"])
        # It is no yes: the label still counts for nothing.
        self.assertEqual(self.clear(), 0)

    def test_a_later_yes_still_counts(self):
        row = self.rows()["need=first_visit"]
        self.again(row["if_unknown"])
        (left,) = self.data()["left_open"]
        self.assertCountEqual(left["ads"], row["ads"])
        self.again("save-labels --agree " + left["yes"])
        self.assertNotIn("left_open", self.data())
        self.assertGreater(self.clear(), 0)

    def test_one_ad_of_a_group_can_stay_open(self):
        row = self.rows()["need=first_visit"]
        self.run_kit("save-labels", "--correct", "ad-003:need=unclear")
        self.assertEqual(
            self.rows()["need=first_visit"]["ads"], [a for a in row["ads"] if a != "ad-003"]
        )
        self.run_kit("save-labels", "--correct", "ad-003:need=original")
        self.assertEqual(self.rows()["need=first_visit"], row)

    def test_one_ad_can_stay_open_after_the_yes_to_its_group(self):
        """The guide says to run the yes first."""
        self.again(self.rows()["need=first_visit"]["if_yes"])
        self.run_kit("save-labels", "--correct", "ad-003:need=unclear")
        ads = {ad["ad"]: {x["key"]: x for x in ad["labels"]} for ad in self.data()["ads"]}
        self.assertEqual(ads["ad-003"]["need"]["state"], "check")
        self.assertEqual(ads["ad-002"]["need"]["state"], "sure")
        self.assertNotIn("need=first_visit", self.rows())

    def test_a_clear_label_cannot_be_put_aside_like_this(self):
        said = self.refused("save-labels", "--correct", "ad-003:hook_tactic=unclear")
        self.assertIn("waits for a yes", said)

    def test_an_old_i_dont_know_is_not_about_other_ads(self):
        row = self.rows()["need=first_visit"]
        self.run_kit("save-labels", "--correct", "ad-003:need=unclear")
        words = row["if_unknown"].partition("save-labels ")[2].split()
        self.assertIn("changed after you asked", self.refused("save-labels", *words))


class ManyRows(Careful):
    """Eleven themes, four questions and three audiences. Nobody answers them in one go."""

    def setUp(self):
        super().setUp()
        topics = json.loads((EXAMPLE / "topics.json").read_text("utf8"))
        topics["themes"] = [*topics["themes"]] + [f"theme_{n}" for n in range(11)]
        path = self.home / "topics.json"
        path.write_text(json.dumps(topics), encoding="utf8")
        self.run_kit("save-topics", path)
        labels = json.loads((EXAMPLE / "labels.json").read_text("utf8"))
        for n, one in enumerate(labels.values()):
            one["axes"]["messaging_theme"]["value"] = f"theme_{n}"
            for key in ("need", "intended_audience", "messaging_theme", "hook_tactic"):
                one["axes"][key]["confidence"] = 0.6
        path = self.home / "labels.json"
        path.write_text(json.dumps(labels), encoding="utf8")
        self.done = self.run_kit(
            "save-labels", "--labels", path, "--assistant", "claude"
        )

    def test_what_is_left_has_its_name(self):
        self.assertEqual(len(self.done["ask"]), 12)
        left = len([r for r in self.data()["check"] if r["key"] != "hook_tactic"]) - 12
        said = self.done["unsure_too"]
        self.assertGreater(left, 1)
        self.assertIn(f"{left} for Themes come next", said)
        self.assertRegex(said, r"\d+ for Hooks can wait")

    def test_the_rest_comes_after_the_yes_as_it_said(self):
        after = self.again(self.done["yes_to_all"])
        self.assertEqual({row["label"] for row in after["ask"]} & {"Themes"}, {"Themes"})
        self.assertNotIn("come next", after.get("unsure_too", ""))


if __name__ == "__main__":
    unittest.main()
