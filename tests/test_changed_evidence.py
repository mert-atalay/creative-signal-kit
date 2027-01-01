"""A brief says so when the numbers of what it builds on change later. All fictional."""

import json
import re
from decimal import Decimal

from pottery import EXAMPLE, SPEND, Studio, of

HOUR = 3


class Built(Studio):
    """A chosen brief that builds on the ad First hour, at USD 9.57 per result."""

    def setUp(self):
        super().setUp()
        self.prepare()
        self.load()
        self.label()
        path = self.home / "briefs.json"
        briefs = json.loads((EXAMPLE / "briefs.json").read_text("utf8"))["briefs"]
        self.write_briefs(path, briefs[2])
        self.run_kit("next-briefs", "--briefs", path, "--assistant", "example")
        self.run_kit("next-briefs", "--choose", "brief-001")
        self.kept = self.workspace / "ads/briefs.json"
        self.first = self.finish()

    def prepare(self):
        """What is different in the folder before it comes in."""

    def write_briefs(self, path, brief):
        path.write_text(json.dumps({"briefs": [brief]}), encoding="utf8")

    def brief(self):
        return self.data()["briefs"][0]

    def finish(self):
        return self.brief()["finish"]

    def since(self):
        return " ".join(self.finish().get("since", []))

    def move(self, **by):
        """Every day of these ads costs so much more or less. `ad3=-5` is First hour."""

        def change(rows):
            for row in rows:
                for ad, more in by.items():
                    if of(row, int(ad[2:])) and row[SPEND]:
                        row[SPEND] = str(Decimal(row[SPEND]) + Decimal(str(more)))

        self.edit("results.csv", change)

    def quiet(self):
        self.assertEqual(self.since(), "")
        self.assertNotIn("renew", self.finish())


class Corrected(Built):
    def test_it_starts_with_what_the_ad_did_then(self):
        self.assertIn("First hour: USD 9.57 per result", self.first["works"])
        self.quiet()

    def test_a_corrected_cost_shows_what_it_was_and_what_it_is(self):
        """USD 5 a day belonged to another ad. The total and the target stay."""
        before = self.kept.read_bytes()
        self.move(ad1=5, ad3=-5)
        self.load("2026-11-04")
        now = self.finish()
        for key in ("after", "good", "weak", "works"):
            self.assertEqual(now[key], self.first[key])
        said = self.since()
        self.assertIn("9.57", said)
        self.assertIn("7.31", said)
        self.assertLess(said.index("9.57"), said.index("7.31"))
        self.assertIs(now.get("renew"), True)
        self.assertEqual(self.kept.read_bytes(), before)

    def test_no_file_has_the_old_or_the_new_cost(self):
        self.move(ad1=5, ad3=-5)
        self.load("2026-11-04")
        out = self.home / "for-the-designer.html"
        words = ("next-briefs", "--sheet", "brief-001", "--output", out)
        with self.assertRaises(ValueError) as refused:
            self.run_kit(*words)
        self.assertFalse(out.exists())
        self.assertNotRegex(str(refused.exception), r"7\.31|9\.57")
        self.assertIn("7.31", self.since())

    def test_a_target_that_changed_too_does_not_hide_it(self):
        self.move(ad3=-5)
        self.load("2026-11-04")
        said = self.since()
        self.assertIn("numbers of these days are different now", said)
        self.assertIn("9.57", said)
        self.assertIn("7.31", said)
        self.assertIs(self.finish().get("renew"), True)

    def test_after_a_new_line_there_is_nothing_more_to_say(self):
        self.move(ad1=5, ad3=-5)
        self.load("2026-11-04")
        self.run_kit("next-briefs", "--renew", "brief-001")
        self.assertIn("USD 7.31", self.finish()["works"])
        (earlier,) = self.brief()["earlier"]
        self.assertIn("USD 9.57", earlier["works"])
        self.quiet()


class Together(Built):
    """The one ad is too early to judge, so a group worth a test speaks for it.

    With these costs, its five other ads for first-time visitors are the cheapest ones.
    """

    def prepare(self):
        def cheaper(rows):
            for row in rows:
                for n, part in ((1, 2), (2, 8), (4, 8), (7, 8)):
                    if of(row, n) and row[SPEND]:
                        row[SPEND] = str(round(Decimal(row[SPEND]) / part, 2))

        self.edit("results.csv", cheaper)

    def write_briefs(self, path, brief):
        super().write_briefs(path, brief | dict(based_on=["ad-005"]))

    def test_the_cost_of_a_group_can_change_too(self):
        self.assertRegex(self.first["works"], r"^\d+ ads with ")
        self.quiet()
        was = self.first["works"].rpartition("USD ")[2].split()[0]
        self.move(ad3=-5, ad11=5)
        self.load("2026-11-04")
        said = self.since()
        before, after = re.findall("“(.+?)”", said)
        self.assertNotEqual(before, after, "It says that something changed, but not what")
        self.assertIn(was, said)
        self.assertIs(self.finish().get("renew"), True)
        self.run_kit("next-briefs", "--renew", "brief-001")
        now = self.finish()["works"].rpartition("USD ")[2].split()[0]
        self.assertNotEqual(now, was)
        self.assertIn(now, said)


class Unchanged(Built):
    def test_the_same_numbers_again_are_no_news(self):
        self.load("2026-11-04")
        self.quiet()

    def test_a_correction_between_two_other_ads_is_no_news(self):
        self.move(ad7=5, ad11=-5)
        self.load("2026-11-04")
        self.quiet()

    def test_another_name_for_the_ad_is_no_other_number(self):
        def named(rows):
            for row in rows:
                if of(row, HOUR):
                    row["Ad name"] = "Sixty minutes"

        self.edit("ads.csv", named)
        self.load("2026-11-04")
        self.quiet()

    def test_new_words_in_the_ad_leave_its_first_days_alone(self):
        """The brief rests on the version from then, and that one cost the same."""

        def edited(rows):
            row = next(row for row in rows if of(row, HOUR))
            new = {"Headline": "Other words here", "Version start date": "2026-11-02"}
            return [*rows, row | new]

        self.edit("ads.csv", edited)
        day = [row for row in self.rows("results.csv") if of(row, HOUR)][-1]
        self.edit("results.csv", lambda rows: [*rows, day | {"Day": "2026-11-02"}])
        self.load("2026-11-05")
        self.assertEqual(len(self.record(HOUR)["versions"]), 2)
        self.assertNotIn("9.57", self.since())

    def test_evidence_that_does_not_work_any_more_says_that(self):
        self.move(ad1=-9, ad3=9)
        self.load("2026-11-04")
        self.assertIn("doesn’t work clearly better than usual", self.since())
        self.assertNotIn("renew", self.finish())
        self.assertEqual(self.finish()["works"], self.first["works"])
