"""Advice about an ad that changed is for the version someone can still change.

Every rate here is written by hand. Each day has 10,000 impressions, and the other ads get
1,000 clicks from them, which is 10%.
"""

from shutil import which
from unittest import skipUnless

from page_numbers import view_of
from pottery import BOOKINGS, DOOR, SPEND, Studio, of

EDIT = "2026-10-19"


class Edited(Studio):
    first, since = 100, 1000  # Clicks of Door a day: 1% first, and 10% since its edit.
    unsure = None  # What Door got on the day of the edit, if that day is loaded.

    def setUp(self):
        super().setUp()
        self.edit("results.csv", self.change)
        self.load()
        self.label()

    def change(self, rows):
        found = []
        for row in rows:
            clicks = 1000
            if of(row, DOOR):
                clicks = self.first if row["Day"] < EDIT else self.since
                if row["Day"] == EDIT:
                    if self.unsure is None:
                        continue
                    clicks = self.unsure
            row["Impressions"] = "10000"
            row["Outbound clicks"] = str(clicks)
            row[BOOKINGS] = str(clicks // 10)
            row[SPEND] = "100.00"
            found.append(row)
        return found

    def weak(self, *more):
        return self.ask("lose", *more)

    def steps(self, **choice):
        return view_of(self.data(), **choice)["advice"]["ad-001"]


class Mended(Edited):
    """1% before the edit and 10% since. All of its days together make about 5.5%."""

    def test_a3_a_step_that_is_mended_is_no_advice(self):
        found = self.weak()
        self.assertEqual(found["ads"], [])
        self.assertIn("Door had a weak step before it changed", found["say"])
        self.assertIn("The version that runs now doesn’t have it", found["say"])
        self.assertEqual(self.run_kit("next-briefs")["weak_steps"], [])
        one = self.ask("ad", "--ad", "ad-001")
        self.assertIsNone(one["change_first"])
        self.assertEqual(one["steps_of"], "ad-001-v2")
        self.assertEqual(one["steps"][0]["rate"], "10.00%")
        # The numbers of the whole ad stay, and say what they are.
        self.assertIn("Door, all versions together", one["say"])
        self.assertNotIn("weakest step", one["say"])

    def test_a3_an_earlier_version_can_say_what_was_weak_then(self):
        one = self.ask("ad", "--ad", "ad-001-v1")
        self.assertEqual(one["change_first"]["rate"], "1.00%")
        self.assertIn("The ad has changed since", one["say"])
        # The same for days that end before the edit.
        (row,) = self.weak("--to", "2026-10-18")["ads"]
        self.assertEqual((row["ad"], row["rate"]), ("ad-001-v1", "1.00%"))
        self.assertIn("changed since", row["earlier_version"])

    def test_a3_a_brief_is_told_which_version_a_name_means(self):
        (rule,) = [r for r in self.run_kit("next-briefs")["rules"] if "based_on" in r]
        self.assertNotIn("all of its days", rule)
        self.assertIn("ad-001 alone means the newest version", rule)

    def test_a3_the_totals_still_count_every_day(self):
        whole = self.ask("ad", "--ad", "ad-001")
        self.assertEqual(whole["ad"]["spend"], "USD 2,700.00")
        spent = [row["spend"] for row in whole["versions"]]
        self.assertEqual(spent, ["USD 1,400.00", "USD 1,300.00"])

    @skipUnless(which("node"), "Node runs the page's own numbers")
    def test_a3_the_page_says_the_same(self):
        found = self.steps()
        self.assertEqual((found["version"], found["first"]), (2, None))
        self.assertFalse(found["past"])
        past = self.steps(first="2026-10-05", last="2026-10-18")
        self.assertEqual((past["version"], past["first"]), (1, "click"))
        self.assertTrue(past["past"])


class Broken(Edited):
    """The other way round: 10% before, and 1% since the edit."""

    first, since = 1000, 100

    def test_a3_a_weakness_of_the_version_that_runs_is_named(self):
        (row,) = self.weak()["ads"]
        self.assertEqual((row["ad"], row["step"]), ("ad-001-v2", "Click"))
        self.assertEqual((row["rate"], row["usual"]), ("1.00%", "10.00%"))
        self.assertIn("version 2", row["name"])
        self.assertNotIn("earlier_version", row)
        listed = self.run_kit("next-briefs")["weak_steps"]
        self.assertEqual(listed, [dict(ad="ad-001-v2", step="click")])
        one = self.ask("ad", "--ad", "ad-001")
        self.assertEqual(one["change_first"]["rate"], "1.00%")
        self.assertIn("The weakest step of version 2 is Click", one["say"])


class LookBack(Edited):
    """1% before, 10% since. The chosen days hold only one day of the new version."""

    unsure = 100

    def test_a3_other_days_can_still_say_it(self):
        found = self.weak("--from", "2026-10-05", "--to", EDIT)["say"]
        self.assertIn("has too few numbers in these days", found)


class Same(Edited):
    """The control: the same 1% on all days, from both versions."""

    first = since = 100

    def test_a3_a_weakness_that_stays_is_still_named(self):
        (row,) = self.weak()["ads"]
        self.assertEqual((row["ad"], row["rate"]), ("ad-001-v2", "1.00%"))


class Unsure(Edited):
    """The day of the edit is loaded. Nobody knows which version got its numbers."""

    first, since, unsure = 1000, 1000, 10

    def test_a3_the_day_of_the_edit_belongs_to_neither(self):
        whole = self.ask("ad", "--ad", "ad-001")
        self.assertEqual(whole["steps"][0]["rate"], "10.00%")
        self.assertEqual(self.weak()["ads"], [])
        spent = [row["spend"] for row in whole["versions"]]
        self.assertEqual(spent, ["USD 1,400.00", "USD 1,300.00"])
        self.assertEqual(whole["ad"]["spend"], "USD 2,800.00")

    def test_a3_a_version_without_a_sure_day_gets_no_advice(self):
        found = self.weak("--to", EDIT)
        self.assertEqual(found["ads"], [])
        # There are enough other ads. It's this version that has no numbers yet.
        one = self.ask("ad", "--ad", "ad-001", "--to", EDIT)["say"]
        self.assertNotIn("enough other ads", one)
        self.assertIn("Version 2 has too few numbers of its own", one)

    def test_a3_a_look_back_does_not_say_that_the_numbers_are_missing(self):
        found = self.weak("--from", "2026-10-05", "--to", "2026-10-20")["say"]
        self.assertNotIn("too few numbers to say", found)


class TooEarly(Edited):
    """1% before the edit, and too few impressions since to say anything."""

    def change(self, rows):
        found = super().change(rows)
        for row in found:
            if of(row, DOOR) and row["Day"] > EDIT:
                row.update({"Impressions": "2", "Outbound clicks": "0", BOOKINGS: "0"})
        return found

    def test_a3_too_few_numbers_mean_no_advice(self):
        found = self.weak()
        self.assertEqual(found["ads"], [])
        self.assertIn("too few numbers to say", found["say"])
        self.assertEqual(self.run_kit("next-briefs")["weak_steps"], [])


class Untouched(Studio):
    """The control: an ad that never changed keeps its name and its advice."""

    def test_a3_an_ad_without_an_edit_is_named_as_before(self):
        def rows(rows):
            for row in rows:
                clicks = 100 if of(row, 7) else 1000
                row.update({"Impressions": "10000", "Outbound clicks": str(clicks)})
                row.update({BOOKINGS: str(clicks // 10), SPEND: "100.00"})

        self.edit("results.csv", rows)
        self.load()
        (row,) = self.ask("lose")["ads"]
        self.assertEqual((row["ad"], row["name"]), ("ad-007", "Mug"))
        one = self.ask("ad", "--ad", "Mug")
        self.assertIn("The weakest step is Click", one["say"])
        self.assertNotIn("steps_of", one)
        self.assertNotIn("all versions", one["say"])


del Edited
