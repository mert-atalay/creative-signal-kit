"""What to stop and what to give more money goes by the ad as it runs now."""

import json

from pottery import BOOKINGS, DOOR, EXAMPLE, MUG, SPEND, Studio, of
from src.creative_signal.ad_store import _same_idea

CHANGED = "2026-10-19"


def names(rows):
    return [row["ad"][:6] for row in rows]


class Edited(Studio):
    """Door changed on October 19. The days before belong to another ad."""

    def door(self, before, after, spend=None):
        """Bookings a day for each version, and a spend for the second one."""

        def change(row):
            row[BOOKINGS] = before if row["Day"] < CHANGED else after
            if spend and row["Day"] > CHANGED:
                row[SPEND] = spend

        self.results(change, lambda row: of(row, DOOR))
        self.load()

    def test_uncertain_history_does_not_stop_a_young_version(self):
        self.door("0", "1", "1.00")
        line = self.ask("ad", "--ad", "ad-001")["ad"]
        self.assertEqual(line["status"], "Not clear yet")
        self.assertEqual(line["in_100"], 86)
        self.assertIn("USD 16.70", line["why"])
        found = self.ask("stop")
        self.assertNotIn("Door cost more before", found["say"])
        self.assertNotIn("ad-001", names(found["ads"] + found["leaning"]))

    def test_a_young_version_is_not_stopped_for_the_one_before(self):
        self.door("0", "0", "1.00")
        self.assertEqual(
            self.ask("ad", "--ad", "ad-001-v2")["ad"]["status"], "Too early to say"
        )
        found = self.ask("stop")
        self.assertNotIn("ad-001", names(found["ads"]))
        self.assertIn("Door cost more before", found["say"])
        self.assertIn("too early to judge", found["say"])
        # What the whole ad did is still there for whoever asks for it.
        self.assertEqual(self.ask("ad", "--ad", "ad-001")["ad"]["status"], "Costs more")

    def test_a_young_version_gets_no_money_for_the_one_before(self):
        self.door("4", "0", "1.00")
        found = self.ask("more")
        self.assertNotIn("ad-001", names(found["ads"] + found["early_signs"]))
        self.assertEqual(names(found["left_out"]), ["ad-001"])
        self.assertIn("Door did well before", found["say"])
        self.assertIn("too early to judge", found["say"])

    def test_days_before_the_version_say_nothing_about_it(self):
        self.door("0", "3")
        self.assertIn("ad-001-v2", [row["ad"] for row in self.ask("more")["ads"]])
        found = self.ask("stop", "--to", "2026-10-18")
        self.assertNotIn("ad-001", names(found["ads"]))
        self.assertNotIn("Look at Door", found["say"])
        self.assertIn("has no numbers for these days", found["say"])

    def test_good_days_before_the_version_say_nothing_about_it_either(self):
        self.door("4", "0")
        found = self.ask("more", "--to", "2026-10-18")
        self.assertNotIn("ad-001", names(found["ads"]))
        self.assertIn("has no numbers for these days", found["say"])

    def test_the_numbers_come_from_the_version_that_runs(self):
        """Also if both versions cost too much. Else the old one decides the order."""
        self.door("0", "0")
        row = next(r for r in self.ask("stop")["ads"] if r["ad"].startswith("ad-001"))
        self.assertEqual((row["ad"], row["spend"]), ("ad-001-v2", "USD 266.85"))
        self.assertEqual(row["whole_ad"]["spend"], "USD 578.64")

    def test_an_ad_that_never_changed_is_judged_by_all_its_days(self):
        self.load()
        row = next(r for r in self.ask("stop")["ads"] if r["ad"] == "ad-007")
        self.assertEqual(row["spend"], "USD 577.13")


class Unknown(Studio):
    """Nobody can say what to stop if nobody knows what runs."""

    def status(self, word, *ads):
        def change(rows):
            for row in rows:
                if not ads or any(of(row, n) for n in ads):
                    row["Status"] = word

        self.edit("ads.csv", change)
        self.load()

    def test_no_ad_is_named_if_no_status_is_known(self):
        self.status("Actif")
        for question in ("stop", "more"):
            found = self.ask(question)
            self.assertEqual(found["ads"], [], question)
            self.assertEqual(found.get("early_signs", []), [], question)
            self.assertNotIn("Look at", found["say"])
            self.assertIn("don’t say which ads are running", found["say"])
        # The costs so far stay visible, under a name that says what is missing.
        listed = self.ask("stop")["ask_if_running"]
        self.assertEqual(listed[0]["ad"], "ad-004")
        self.assertEqual(listed[0]["spend"], "USD 528.77")

    def test_an_ad_with_an_unknown_status_waits_and_the_others_do_not(self):
        self.status("Actif", MUG)
        found = self.ask("stop")
        self.assertNotIn("ad-007", names(found["ads"]))
        self.assertIn("ad-004", names(found["ads"]))
        self.assertEqual(names(found["ask_if_running"]), ["ad-007"])
        self.assertIn("say if Mug runs", found["say"])
        self.assertIn("Look at Wheel video first", found["say"])

    def test_a_known_status_brings_the_answer_back(self):
        self.status("Active")
        found = self.ask("stop")
        self.assertIn("Look at Wheel video first", found["say"])
        self.assertNotIn("ask_if_running", found)


class Proof(Studio):
    """A brief that says “this works” needs an ad that works as it is now."""

    def door(self, before, after):
        def change(row):
            row[BOOKINGS] = before if row["Day"] < CHANGED else after

        self.results(change, lambda row: of(row, DOOR))
        self.load()
        self.label()

    def give(self, *names):
        brief = json.loads((EXAMPLE / "briefs.json").read_text("utf8"))["briefs"][0]
        brief |= dict(based_on=list(names), evidence="own_result")
        path = self.home / "ideas.json"
        path.write_text(json.dumps({"briefs": [brief]}), encoding="utf8")
        self.run_kit("next-briefs", "--briefs", path, "--assistant", "example")
        saved = json.loads((self.workspace / "ads/briefs.json").read_text("utf8"))
        return saved["briefs"][-1]["finish"]["works"]

    def test_the_whole_ad_is_no_way_around_the_version_that_runs(self):
        self.door("4", "0")
        with self.assertRaisesRegex(ValueError, r"ad-001-v2 \(no cost per result\)"):
            self.give("ad-001")

    def test_the_refusal_says_how_to_name_the_version_that_worked(self):
        self.door("4", "0")
        with self.assertRaisesRegex(ValueError, "ad-001-v1"):
            self.give("ad-001")

    def test_an_earlier_version_can_be_the_proof_with_its_days(self):
        self.door("4", "0")
        said = self.give("ad-001-v1")
        self.assertIn("Door, version 1", said)
        self.assertIn("2026-10-05 to 2026-10-18", said)

    def test_the_whole_ad_is_fine_if_the_version_that_runs_works(self):
        self.door("0", "4")
        said = self.give("ad-001")
        self.assertIn("Door, version 2", said)
        self.assertIn("2026-10-20 to 2026-11-01", said)

    def test_a_group_does_not_bring_the_old_version_back(self):
        """Version 2 is too young. Version 1 is in the group that would speak for it."""
        self.results(
            lambda row: row.update({SPEND: "1.00"}),
            lambda row: of(row, DOOR) and row["Day"] > CHANGED,
        )
        self.door("9", "0")
        with self.assertRaisesRegex(ValueError, "ad-001-v2"):
            self.give("ad-001")

    def test_an_ad_that_never_changed_is_named_as_before(self):
        self.load()
        self.label()
        self.assertRegex(self.give("ad-003"), r"^First hour: USD [\d.]+ per result\.$")


class Names(Studio):
    """The kit's own names for ads and versions always mean what the kit says."""

    def call(self, name, n=MUG):
        def change(rows):
            for row in rows:
                if of(row, n):
                    row["Ad name"] = name

        self.edit("ads.csv", change)
        self.load()

    def test_a_version_wins_over_an_ad_with_that_name(self):
        self.call("ad-001-v2")
        found = self.ask("ad", "--ad", "ad-001-v2")
        self.assertEqual(found["ad"]["ad"], "ad-001-v2")
        self.assertEqual(found["ad"]["spend"], "USD 266.85")
        self.assertIn("ad-007", " ".join(found["notes"]))
        self.assertEqual(self.ask("ad", "--ad", "ad-007")["ad"]["ad"], "ad-007")

    def test_an_ad_wins_over_another_one_with_its_name(self):
        self.call("AD-003")
        self.assertEqual(self.ask("ad", "--ad", "ad-003")["ad"]["name"], "First hour")

    def test_such_a_name_is_shown_with_the_name_of_the_kit(self):
        self.call("ad-001-v2")
        rows = {r["ad"]: r["name"] for r in self.ask("stop")["ads"]}
        self.assertEqual(rows["ad-007"], "ad-001-v2 (ad-007)")

    def test_a_name_that_only_looks_like_one_still_works(self):
        self.call("ad-099")
        self.assertEqual(self.ask("ad", "--ad", "ad-099")["ad"]["ad"], "ad-007")

    def test_the_answer_about_pictures_takes_the_name_of_the_kit_too(self):
        records = {
            "ad-001": dict(name="Door", versions=[]),
            "ad-002": dict(name="AD-001", versions=[]),
        }
        with self.assertRaisesRegex(ValueError, "nothing to confirm"):
            _same_idea(records, ["ad-001"])

    def test_an_ordinary_name_can_end_like_a_version(self):
        self.call("Mug-v2")
        self.assertEqual(self.ask("ad", "--ad", "mug-v2")["ad"]["name"], "Mug-v2")
