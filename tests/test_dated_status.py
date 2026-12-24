"""Which ads run now. The kit says from which day it knows that."""

import json
import unittest

from pottery import DOOR, MUG, Studio, of


class DatedStatus(Studio):
    def status(self, word, *ads):
        """Write a status in ads.csv, for all ads or for some."""

        def change(rows):
            for row in rows:
                if not ads or any(of(row, n) for n in ads):
                    row["Status"] = word

        self.edit("ads.csv", change)

    def stop(self):
        return self.ask("stop")["say"]

    @staticmethod
    def later(rows):
        """The same results with one more day."""
        more = [r | {"Day": "2026-11-09"} for r in rows if r["Day"] == "2026-10-31"]
        return rows + more

    def said(self, words):
        """What the preview says about something."""
        return " ".join(text for text in self.preview["check"] if words in text)

    def drop(self, column):
        rows = self.rows("ads.csv")
        for row in rows:
            del row[column]
        self.write("ads.csv", rows)

    def test_an_older_file_does_not_bring_ads_back(self):
        self.status("Paused")
        self.load("2026-11-10")
        self.assertIn("No ad is running now", self.stop())
        self.status("Active")
        self.load("2026-11-02")
        self.assertIn("No ad is running now", self.stop())
        self.assertEqual(self.record(DOOR)["status_on"], "2026-11-10")
        self.status("active")  # Another file, so it can know something newer.
        self.load("2026-11-12")
        self.assertIn("running ads", self.stop())

    def test_a_word_nobody_knows_is_asked_about(self):
        self.status("Actif", DOOR)
        self.load()
        self.assertIsNone(self.record(DOOR)["running"])
        said = self.said("Nobody can tell")
        self.assertIn("Door", said)
        self.assertIn("“Actif”", said)
        self.assertNotIn("Mug", said)
        self.assertIn("don’t say if Door runs", self.stop_notes())

    def stop_notes(self):
        return self.ask("stop")["notes"][0]

    def test_an_unknown_word_does_not_keep_the_old_answer(self):
        self.load()
        self.status("Actif", DOOR)
        self.load("2026-11-04")
        self.assertIsNone(self.record(DOOR)["running"])

    def test_words_that_mean_it_does_not_run(self):
        for word in ("not_delivering", "Ad set off", "Archived", "CAMPAIGN_PAUSED"):
            self.status(word, DOOR)
            self.load()
            self.assertIs(self.record(DOOR)["running"], False, word)
            self.assertEqual(self.said("Nobody can tell"), "")
        self.status("Learning limited", DOOR)
        self.load("2026-11-03")
        self.assertIs(self.record(DOOR)["running"], True)

    def test_new_results_do_not_make_the_status_newer(self):
        self.load("2026-11-01")
        self.edit("results.csv", self.later)
        self.load("2026-11-10")
        self.assertEqual(self.record(DOOR)["status_on"], "2026-11-01")
        self.assertIn("2026-11-01", self.said("same ads.csv as on"))
        for question in ("stop", "more"):
            said = self.ask(question)["say"]
            self.assertIn("2026-11-01", said)
            self.assertIn("2026-11-09", said)
        self.assertIn("2026-11-01", " ".join(self.data()["notes"]))

    def test_a_fresh_status_needs_no_date(self):
        self.load()
        self.assertEqual(self.said("which ads ran then"), "")
        self.assertNotIn("2026-11-0", self.stop())
        self.assertNotIn("which ads run", " ".join(self.data()["notes"]).lower())

    def test_a_file_without_a_status_keeps_the_old_one_with_its_day(self):
        self.load()
        self.drop("Status")
        self.edit("results.csv", self.later)
        self.load("2026-11-10")
        record = self.record(DOOR)
        self.assertEqual((record["running"], record["status_on"]), (True, "2026-11-02"))
        self.assertIn("2026-11-02", self.stop())

    def test_two_files_of_one_day_that_disagree(self):
        """Nobody knows which of them came last, so the kit asks."""
        self.load()
        self.status("Paused", DOOR, MUG)
        self.load()
        self.assertIsNone(self.record(DOOR)["running"])
        said = self.said("Nobody can tell")
        self.assertIn("Door", said)
        self.assertIn("2026-11-02", said)
        self.load()  # The same file again is no proof either.
        self.assertIsNone(self.record(DOOR)["running"])
        self.status("PAUSED", DOOR)
        self.load("2026-11-03")
        self.assertIs(self.record(DOOR)["running"], False)

    def test_two_rows_of_one_ad_that_disagree(self):
        def twice(rows):
            found = [row for row in rows if of(row, DOOR)]
            self.assertEqual(len(found), 2)
            found[0]["Status"], found[1]["Status"] = "Paused", "Active"

        self.edit("ads.csv", twice)
        self.load()
        self.assertIsNone(self.record(DOOR)["running"])
        self.assertIn("Door", self.said("Nobody can tell"))

    def test_a_workspace_from_before(self):
        """1.6.0 saved no day. Then it's the day the ad was last in ads.csv."""
        self.load("2026-11-10")
        path = self.workspace / "ads/records/ad-001.json"
        record = json.loads(path.read_text("utf8"))
        del record["status_on"]
        path.write_text(json.dumps(record), encoding="utf8")
        self.status("Paused")
        self.load("2026-11-05")
        self.assertIs(self.record(DOOR)["running"], True)


if __name__ == "__main__":
    unittest.main()
