"""Once somebody read two ads, nothing says any more that nobody compared them. All fictional."""

import unittest

import draft_case
from draft_case import MUG, VASE


class List(draft_case.Draft):
    def test_the_list_of_new_ads_starts_with_the_final_answer(self):
        (row,) = self.run_kit("check-ad")["new_ads"]
        self.assertEqual(row["different"], "Insufficient evidence")
        self.assertNotIn("answer_is", row)
        self.whole("new-001", MUG, promise="same", template="different")
        (row,) = self.run_kit("check-ad")["new_ads"]
        self.assertEqual(row["different"], "Visual refresh")
        self.assertEqual(row["says"], self.different()["says"])
        self.assertIn("first look", row["answer_is"])


class Badges(draft_case.Draft):
    def near(self, name):
        return next(row for row in self.card()["closest"] if row["ad"] == name)

    def test_a_pair_that_stays_open_was_read(self):
        self.whole("new-001", MUG, promise="unclear", template="unclear")
        self.whole("new-001", VASE, promise="same", template="different")
        rows = {row["ad"]: row.get("read") for row in self.card()["closest"]}
        self.assertEqual(rows[VASE], "Visual refresh")
        if MUG in rows:
            self.assertEqual(rows[MUG], "Read, still open")

    def test_each_reading_on_the_page_says_if_the_openings_were_compared(self):
        self.whole("new-001", MUG, promise="same", template="different")
        (entry,) = self.page_data()["opening_comparisons"]
        self.assertIs(entry["opened"], False)
        self.assertEqual(entry["full"]["promise"], "same")


class NextTest(draft_case.Draft):
    """The advice names the ad that works well, and everything that differs."""

    def told(self, **status):
        from src.creative_signal import draft_answer

        keep = draft_answer._did
        draft_answer._did = lambda desk, row: status.get(row["title"])
        self.addCleanup(setattr, draft_answer, "_did", keep)
        return self.answered("new-001")

    def test_the_words_that_differ_are_named(self):
        self.whole("new-001", MUG, promise="same", template="different")
        said = self.different()["test"]
        self.assertIn("“Mug”", said)
        self.assertIn("the headline", said)
        self.assertNotIn("Only the look should differ", said)

    def test_the_ad_that_works_well_is_the_one_to_run_it_next_to(self):
        for name in (MUG, VASE):
            self.whole("new-001", name, promise="same", template="different")
        said = self.told(Mug="costly", Vase="good")
        self.assertIn("next to “Vase”", said["test"])
        self.assertIn("“Vase” works well by itself", said["keep"])
        self.assertIn("“Mug” costs more", said["keep"])
        said = self.told(Mug="costly")
        self.assertIn("But “Mug” costs more", said["keep"])


if __name__ == "__main__":
    unittest.main()
