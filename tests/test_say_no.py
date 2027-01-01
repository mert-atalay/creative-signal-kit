"""“No, that label is wrong” for a label that only waits for a yes. All fictional.

Before, a person had to say yes first and then correct it. A “no” that needs a “yes” is no
answer, and until somebody noticed the wrong label counted.
"""

import json
import unittest

from pottery import EXAMPLE
from test_first_labels import Careful


class SayNo(Careful):
    def setUp(self):
        super().setUp()
        self.unsure(only=("need", "messaging_theme"))

    def rows(self):
        return {row["answer"]: row for row in self.run_kit("save-labels")["ask"]}

    def tag(self, name, key="need"):
        ad = next(ad for ad in self.data()["ads"] if ad["ad"] == name)
        return next(row for row in ad["labels"] if row["key"] == key)

    def test_the_reply_says_how_and_with_which_values(self):
        reply = self.run_kit("save-labels")
        no = reply["if_no"]
        self.assertIn("save-labels --correct AD:LABEL=VALUE", no["run"])
        self.assertEqual({*no["values"]}, {r["answer"].split("=")[0] for r in reply["ask"]})
        for values in no["values"].values():
            self.assertFalse({"unclear", "inapplicable", "not_sorted"} & {*values})

    def test_one_ad_gets_another_value_without_a_yes(self):
        row = self.rows()["need=first_visit"]
        before = self.record(3)["versions"][-1]["vision"]
        reply = self.run_kit("save-labels", "--correct", "ad-003:need=teacher_time")
        self.assertEqual(reply["original"], "first_visit")
        label = self.tag("ad-003")
        self.assertEqual((label["state"], label["value"]), ("sure", "teacher_time"))
        self.assertTrue(label["chosen"])
        self.assertEqual(self.record(3)["versions"][-1]["vision"], before)
        left = self.rows()["need=first_visit"]
        self.assertEqual(left["ads"], [name for name in row["ads"] if name != "ad-003"])

    def test_it_can_be_taken_back(self):
        before = self.rows()
        self.run_kit("save-labels", "--correct", "ad-003:need=teacher_time")
        self.run_kit("save-labels", "--correct", "ad-003:need=original")
        self.assertEqual(self.tag("ad-003")["state"], "check")
        self.assertEqual(self.rows(), before)

    def test_it_ends_when_another_look_says_something_else(self):
        self.run_kit("save-labels", "--correct", "ad-003:need=teacher_time")
        labels = json.loads((EXAMPLE / "labels.json").read_text("utf8"))
        labels["ad-003"]["axes"]["need"]["value"] = "good_present"
        path = self.home / "again.json"
        path.write_text(json.dumps({"ad-003": labels["ad-003"]}), "utf8")
        self.run_kit(
            "save-labels", "--replace", "--labels", path, "--assistant", "example"
        )
        label = self.tag("ad-003")
        self.assertEqual((label["value"], label.get("chosen")), ("good_present", None))


if __name__ == "__main__":
    unittest.main()
