"""The weekly note: at most five lines, and each one from an answer that exists. Fictional."""

import json
from datetime import date, timedelta
from shutil import which
from subprocess import run
from unittest import SkipTest, TestCase
from unittest.mock import patch

import test_result_integrity as tested
from page_numbers import SCRIPT, data_of
from test_ad_groups import BRAND, GUIDE, ad, day
from test_ask_ads import ADS, SETTINGS, running, week as days

from src.creative_signal import ad_questions as questions
from src.creative_signal import brief_results as results
from src.creative_signal import week

LABELS = {"need": "choose_clay", "messaging_theme": "materials"}


def ask(ads=ADS, today="2026-10-15", settings=SETTINGS, **more):
    return questions.answer("week", ads, settings, BRAND, GUIDE, today=today, **more)


def lines(found):
    return {line["key"]: line["parts"] for line in found["lines"]}


def said(found, key):
    return " ".join(part["say"] for part in lines(found).get(key, ()))


class Numbers(TestCase):
    def test_it_names_the_ads_that_the_other_answers_name_first(self):
        found = ask()
        stop = questions.answer("stop", ADS, SETTINGS, BRAND, GUIDE)["ads"][0]
        more = questions.answer("more", ADS, SETTINGS, BRAND, GUIDE)["ads"][0]
        look, give, wait = lines(found)["money"]
        self.assertEqual((look["ad"], look["name"]), ("ad-002", "Ad number 2"))
        self.assertEqual(stop["ad"], "ad-002")
        self.assertIn(stop["why"], look["say"])
        self.assertIn(stop["above_others"], look["say"])
        self.assertEqual(give["ad"], more["ad"])
        self.assertIn(more["why"], give["say"])
        # Two of the four running ads aren't clear: one is early and one is open.
        self.assertEqual(wait, {"say": "2 ads aren’t clear yet."})
        self.assertLessEqual(len(found["lines"]), 5)

    def test_it_says_which_days_each_part_is_about(self):
        found = ask()
        self.assertEqual(found["days"], ["2026-10-08", "2026-10-14"])
        self.assertIn("This note is about Oct 8 to Oct 14, next to Oct 1", found["say"])
        self.assertIn("all loaded days, Oct 1 to Oct 14", found["say"])

    def test_nothing_is_clear_enough_and_no_winner_is_made_up(self):
        alike = [running(n, "20.00", 2) for n in range(1, 5)]
        found = ask(alike)
        nothing = "Nothing is clear enough to stop. 4 ads aren’t clear yet."
        self.assertEqual(lines(found)["money"], [{"say": nothing}])
        self.assertIn("No running ad’s cost per result clearly", said(found, "cost"))
        early = ask([running(n, "0.10", 0) for n in range(1, 4)])
        self.assertIn("Nothing is clear enough to stop. 3 ads", said(early, "money"))
        for answer in (found, early):
            self.assertFalse(any("ad" in p for p in lines(answer)["money"]))

    def test_an_ad_that_does_not_run_is_never_named(self):
        off = [running(n, "20.00", r, running=False) for n, r in ((1, 4), (2, 1))]
        found = ask(off)
        self.assertFalse(any("ad" in part for part in lines(found)["money"]))
        unknown = [running(n, "20.00", r, running=None) for n, r in ((1, 9), (2, 1))]
        found = ask(unknown)
        self.assertFalse(any("ad" in part for part in lines(found)["money"]))
        self.assertIn("don’t say if every ad runs", said(found, "money"))

    def shifted(self, *ads):
        """Each ad with its results per day before and now, at 20.00 a day."""
        return [
            ad(
                n,
                [],
                daily=days(1, spend="20.00", leads=before)
                | days(8, spend="20.00", leads=now),
                name=f"Ad number {n}",
                running=state,
            )
            for n, (before, now, state) in enumerate(ads, 1)
        ]

    def test_the_biggest_real_change_comes_first(self):
        ads = self.shifted((8, 2, True), (8, 1, True), (3, 3, True), (9, 1, False))
        (part,) = lines(ask(ads))["cost"]
        self.assertEqual(part["ad"], "ad-002")
        self.assertIn("cost USD 20.00, up from USD 2.50 in the 7 days", part["say"])
        self.assertIn("7 results next to 56", part["say"])
        self.assertIn("1 other ad changed clearly too", part["say"])

    def test_a_smaller_change_is_not_called_clear_next_to_a_big_one(self):
        """Alone it isn't clear with so many ads, so a second ad can't make it clear."""
        alone = self.shifted((4, 2, True), (3, 3, True), (3, 3, True), (3, 3, True))
        self.assertIn("No running ad’s cost per result clearly", said(ask(alone), "cost"))
        both = self.shifted((4, 2, True), (8, 1, True), (3, 3, True), (3, 3, True))
        words = said(ask(both), "cost")
        self.assertNotIn("changed clearly too", words)
        self.assertIn("1 other ad moved, but luck alone", words)

    def test_an_ad_that_got_dearer_does_not_get_more_money(self):
        """Over all days it's the best one, and lately it got worse."""
        ads = self.shifted((20, 6, True), (3, 3, True), (3, 3, True))
        row = lines(ask(ads))["money"][-1]
        self.assertEqual(row["ad"], "ad-001")
        self.assertIn("its cost went up lately", row["say"])
        self.assertNotIn("could get more money", said(ask(ads), "money"))
        steady = self.shifted((13, 13, True), (3, 3, True), (3, 3, True))
        self.assertIn("could get more money", said(ask(steady), "money"))


class Missing(TestCase):
    def test_old_numbers_are_called_old_after_a_week(self):
        fresh, old = ask(today="2026-10-21"), ask(today="2026-10-22")
        self.assertFalse(fresh["old_numbers"])
        self.assertTrue(fresh["say"].startswith("This note is about"))
        self.assertTrue(old["old_numbers"])
        self.assertTrue(old["say"].startswith("The newest numbers are from Oct 14, more"))

    def test_few_days_say_what_is_missing_and_still_help(self):
        short = [ad(n, [], daily=days(1, 4, leads=2), name=f"Ad {n}") for n in (1, 2)]
        found = ask(short, today="2026-10-05")
        self.assertNotIn("cost", lines(found))
        self.assertIn("Nothing is clear enough to stop", said(found, "money"))
        self.assertIn("days", said(found, "data"))

    def test_holes_and_missing_labels_are_counted(self):
        whole = [running(n, "20.00", 2, labels=LABELS) for n in (1, 2)]
        self.assertNotIn("data", lines(ask(whole)))
        bare = running(3, "20.00", 2)
        bare["daily"]["2026-10-09"] = day(spend=None, leads=None)
        found = said(ask([*whole, bare]), "data")
        self.assertIn("1 ad day has no number for spend in these 14 days.", found)
        self.assertIn("1 ad has no labels, so no group counts it.", found)

    def test_no_chosen_result_is_said_once(self):
        """A count of every day would only repeat that nobody chose one."""
        bare = [ad(n, [], daily=days(1, 14), name=f"Ad {n}") for n in (1, 2)]
        found = ask(bare, settings=dict(currency="USD"))
        self.assertIn("Nothing is clear enough", said(found, "money"))
        self.assertNotIn("no number for results", said(found, "data"))

    def test_no_results_still_gives_a_note(self):
        found = ask([ad(1, [], name="Ad 1")])
        self.assertEqual(found["say"], "No results are loaded yet, so this note has no numbers.")
        self.assertIn("No results are loaded", said(found, "data"))
        self.assertNotIn("money", lines(found))

    def test_a_history_that_cannot_be_read_is_said(self):
        found = ask(tests=dict(briefs=[], tests=None))
        self.assertIn("can’t be read", said(found, "test"))

    def test_the_page_calls_the_same_days_old(self):
        if not which("node"):
            raise SkipTest("Node runs the page's own numbers")
        pairs = [
            [newest, str(date.fromisoformat(newest) + timedelta(n))]
            for newest in ("2026-10-28", "2026-12-30", "2028-02-25")
            for n in (-1, 0, 1, 6, 7, 8, 30)
        ]
        program = f"""{SCRIPT.read_text(encoding="utf8")}
console.log(JSON.stringify({json.dumps(pairs)}.map(p => numbers.old(...p, {week.OLD}))));"""
        done = run(["node", "-"], input=program, capture_output=True, encoding="utf8")
        self.assertEqual(json.loads(done.stdout), [week.is_old(*pair) for pair in pairs])


class Lessons(TestCase):
    """What earlier tests showed, and when that needs a look. The cards are made up."""

    def about(self, *cards, used="brief-003"):
        briefs = [
            dict(
                id=f"brief-{n:03d}",
                title=f"Idea {n}",
                status="chosen",
                decided="2026-09-20",
                message="A bowl to take home.",
                result_plan=dict(target=dict(wait=7)),
            )
            for n in (1, 2, 3)
        ]
        usual = dict(ad="ad-001-v1", why="", on="2026-09-01", against=[], checked="")
        usual.update(used_by=[used] if used else [], period=["2026-09-01", "2026-09-08"])
        rows = [{**usual, "id": f"brief-{n:03d}", **c} for n, c in enumerate(cards, 1)]
        for brief in briefs[len(cards) :]:
            brief["result_plan"] = None  # It has no test, so it can't be due.
        tests = dict(briefs=briefs, tests=rows)
        with patch("src.creative_signal.ad_briefs.made", return_value=None):
            return lines(ask(tests=tests)).get("test", [])

    def test_lessons_that_disagree_are_named_together(self):
        both = (
            dict(state="worked", against=["brief-002"]),
            dict(state="missed", against=["brief-001"]),
        )
        (part,) = self.about(*both)
        self.assertEqual((part["brief"], part["name"]), ("brief-001", "Idea 1"))
        self.assertIn("It worked, and brief-002 ended the other way", part["say"])
        self.assertEqual(self.about(*both, used=None), [], "Old news nobody uses")

    def test_a_withdrawn_lesson_that_a_brief_still_uses_stays(self):
        gone = dict(state="withdrawn", why="The wrong ad was linked")
        self.assertIn("brief-003 still uses it", self.about(gone)[0]["say"])
        self.assertEqual(self.about(gone, used=None), [])

    def test_a_result_that_no_longer_counts_comes_first(self):
        gone = dict(state="withdrawn", why="The wrong ad was linked")
        (part,) = self.about(gone, dict(state="check", why="The numbers changed."))
        self.assertEqual(part["brief"], "brief-002")
        self.assertIn("no longer counts. The numbers changed.", part["say"])

    def test_a_lesson_that_holds_is_no_news(self):
        self.assertEqual(self.about(dict(state="worked"), dict(state="worked")), [])

    def test_an_unclear_result_says_when_to_read_it_again(self):
        early = dict(state="unclear", why="Check again on 2026-09-15 or later.")
        found = self.about(dict(early, checked="2026-09-10"))
        self.assertIn("2026-09-15 or later", found[0]["say"])
        self.assertEqual(self.about(dict(early, checked="2026-09-16")), [])


class Tests(TestCase):
    """A chosen brief, its ad and its saved result, in a real folder."""

    setUp = tested.ResultIntegrity.setUp
    load, call, save = (
        getattr(tested.ResultIntegrity, name) for name in ("load", "call", "save")
    )

    def note(self, *words, **more):
        return self.case.run_kit("ask-ads", "week", *words, **more)

    def test_a_chosen_brief_is_the_next_thing_to_make(self):
        (part,) = lines(self.note())["make"]
        self.assertEqual(part["brief"], "brief-001")
        self.assertIn("You chose this brief on Oct 16", part["say"])
        self.assertNotIn("test", lines(self.note()))

    def test_a_test_whose_days_are_over_is_named_until_it_has_a_result(self):
        self.load()
        (part,) = lines(self.note())["test"]
        self.assertEqual((part["brief"], part["ad"]), ("brief-001", "ad-003-v1"))
        self.assertIn("has the days and the spend", part["say"])
        self.assertNotIn("can still come in", part["say"])
        self.assertNotIn("brief-001", json.dumps(lines(self.note()).get("make", [])))
        self.save(self.call())
        self.assertNotIn("test", lines(self.note()))

    def test_late_results_make_it_wait(self):
        self.load(read_on="2026-10-28")
        self.assertIn("Some results can still come in", said(self.note(), "test"))

    def test_an_ad_from_before_the_choice_is_no_test_of_it(self):
        self.load(details={"Goal": "awareness"})
        self.assertNotIn("test", lines(self.note()))

    def test_a_result_somebody_took_back_is_news_for_a_week(self):
        self.load()
        self.save(self.call())
        why = (self.case.workspace, "brief-001", "The wrong ad was linked")
        code = results.withdraw(*why)["preview_code"]
        results.withdraw(*why, confirm=True, preview_code=code)
        found = said(self.note(), "test")
        self.assertIn("You took its result back: The wrong ad was linked.", found)
        later = str(date.today() + timedelta(9))
        with patch("src.creative_signal.ad_import._today", return_value=later):
            self.assertNotIn("took its result back", said(self.note(), "test"))

    def test_my_ads_shows_the_same_lines(self):
        self.load()
        found, page = self.note(), data_of(self.case.page())["week"]
        self.assertEqual(page["lines"], found["lines"])
        self.assertIn(page["say"], found["say"])
        self.assertEqual(page["newest"], found["looked_at"]["newest_day"])

    def test_it_takes_no_other_choice_and_changes_no_file(self):
        folder = self.case.workspace
        files = lambda: {p: p.read_bytes() for p in folder.rglob("*") if p.is_file()}
        before = files()
        self.assertFalse(self.note()["saved"])
        self.assertEqual(files(), before)
        for words in (("--days", "7"), ("--campaign", "Autumn"), ("--running", "yes")):
            with self.subTest(words), self.assertRaisesRegex(ValueError, "weekly note"):
                self.note(*words)
