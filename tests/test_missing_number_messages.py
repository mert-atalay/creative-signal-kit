"""What the messages say about numbers nobody has, and about labels that don't fit.

All fictional.
"""

import io
import json
import os
import re
import shutil
from contextlib import redirect_stderr
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import ads_folder as made
import kit
import new_case
from pottery import APRON, BOOKINGS, DOOR, MUG, SPEND, Studio, of
from src.creative_signal.contracts import ROOT

CLICKS, SEEN = "Outbound clicks", "Impressions"
TWO, ONE = ("2026-10-12", "2026-10-13"), ("2026-10-20",)
# Nobody can know this from a file that a person exported.
BLAMES_META = (
    r"(?i)\bmeta\b[^.?]*\b(left|leaves|gave|gives|give|didn|did|omit\w*|sent|has no)\b"
)


def clauses(said):
    """The single facts of an answer. One sentence can hold two of them."""
    ends = r"(?<=[.;:?!])\s+(?=[A-Z“])|[;,]\s+(?:and|but|while)\s+|\s+and\s+(?=no )"
    return re.split(ends, said)


# How a gap is called. A fact about one of them never names the other one.
WORD = dict(spend=r"(?i)\bspend\b|\bspent\b", results=r"(?i)\bresults?\b")
GONE = r"\b(missing|blank|empty|unknown|not known)\b"
GAP = dict(
    spend=rf"(?i)number for spend|no spend|spend [^.]*{GONE}",
    results=rf"(?i)number of results|results? (is|are) {GONE}",
)


class Loaded(Studio):
    """One studio for the class. Each test starts from its untouched files."""

    @classmethod
    def setUpClass(cls):
        cls.studio = Studio()
        cls.studio.setUp()
        cls.addClassCleanup(cls.studio.doCleanups)
        # The example has one blank of its own. Here every blank is on purpose.
        cls.studio.results(
            lambda row: row.update({CLICKS: "9"}), lambda row: not row[CLICKS]
        )
        cls.kept = cls.studio.home / "kept"
        for name in ("pottery", "pottery-ads"):
            shutil.copytree(cls.studio.home / name, cls.kept / name)

    def setUp(self):
        self.home = self.studio.home
        self.workspace, self.ads = self.studio.workspace, self.studio.ads
        for name in ("pottery", "pottery-ads"):
            shutil.rmtree(self.home / name)
            shutil.copytree(self.kept / name, self.home / name)

    def put(self, n, days, **cells):
        """Write these cells on some days of one ad, or of all of them."""
        names = dict(spend=SPEND, results=BOOKINGS, clicks=CLICKS, seen=SEEN)
        cells = {names[key]: value for key, value in cells.items()}
        here = lambda row: (n is None or of(row, n)) and row["Day"] in days
        self.results(lambda row: row.update(cells), here)

    def one(self, name="Mug", *words):
        return self.ask("ad", "--ad", name, *words)

    # What an answer says about a gap

    def fact(self, said, about, *days):
        """One fact of its own names this number and all of its days."""
        ours = [c for c in clauses(said) if re.search(WORD[about], c)]
        ours = [c for c in ours if all(self.names(c, day) for day in days)]
        self.assertTrue(ours, f"No fact about {about} on {days}: {said}")
        other = GAP["results" if about == "spend" else "spend"]
        apart = [c for c in ours if not re.search(other, c)]
        self.assertTrue(apart, f"Two facts in one: {ours}")
        return apart[0]

    def names(self, text, day):
        month, number = "Oct" if day[5:7] == "10" else "Nov", int(day[8:])
        if re.search(rf"\b{month} {number}\b|{day}", text):
            return True
        return bool(re.search(rf"\b{month} \d+(, | and | to )+{number}\b", text))

    def silent(self, said, *days):
        for day in days:
            self.assertFalse(self.names(said, day), said)

    def no_cost(self, found):
        self.assertIsNone(found["ad"]["cost_per_result"])
        self.assertNotIn("A result cost", found["say"])  # Of the ad as a whole.


class Gaps(Loaded):
    """Days without a number for spend, and days without a number of results."""

    def test_only_the_spend_is_missing(self):
        self.put(MUG, TWO, spend="")
        self.load()
        found = self.one()
        self.fact(found["say"], "spend", *TWO)
        self.assertNotRegex(found["say"], GAP["results"])
        self.no_cost(found)
        # What is known stays.
        self.assertRegex(found["ad"]["spend"], r"^at least USD \d")
        self.assertEqual(found["ad"]["days_without_spend"], 2)
        self.assertEqual(found["ad"]["results"], 23)
        self.assertNotIn("days_without_results", found["ad"])

    def test_only_the_results_are_missing(self):
        self.put(MUG, ONE, results="")
        self.load()
        found = self.one()
        self.fact(found["say"], "results", *ONE)
        self.assertNotRegex(found["say"], GAP["spend"])
        self.no_cost(found)
        self.assertEqual(found["ad"]["spend"], "USD 577.13")
        self.assertEqual(found["ad"]["results"], "at least 21")
        self.assertNotIn("days_without_spend", found["ad"])

    def test_both_on_different_days(self):
        """Two gaps, and each with its own days."""
        self.put(MUG, TWO, spend="")
        self.put(MUG, ONE, results="")
        self.load()
        found = self.one()
        self.silent(self.fact(found["say"], "spend", *TWO), *ONE)
        self.silent(self.fact(found["say"], "results", *ONE), *TWO)
        self.no_cost(found)
        self.assertRegex(found["ad"]["spend"], r"^at least USD \d")
        self.assertEqual(found["ad"]["results"], "at least 21")
        gone = found["ad"]["days_without_spend"], found["ad"]["days_without_results"]
        self.assertEqual(gone, (2, 1))

    def test_both_on_the_same_day(self):
        self.put(MUG, ONE, spend="", results="")
        self.load()
        found = self.one()
        self.fact(found["say"], "spend", *ONE)
        self.fact(found["say"], "results", *ONE)
        self.no_cost(found)

    def test_every_ad_has_both_gaps(self):
        """Then no ad gets a verdict, and this ad's own two facts still stand."""
        self.put(None, TWO, spend="")
        self.put(None, ONE, results="")
        self.load()
        found = self.one()
        self.fact(found["say"], "spend", *TWO)
        self.fact(found["say"], "results", *ONE)
        self.no_cost(found)

    def test_no_day_has_a_number_for_spend(self):
        every = {row["Day"] for row in self.rows("results.csv")}
        self.put(MUG, every, spend="")
        self.load()
        found = self.one()
        self.assertRegex(found["say"], r"(?i)\bspend\b")
        self.assertIsNone(found["ad"]["spend"])
        self.assertEqual(found["ad"]["results"], 23)
        self.no_cost(found)

    def test_a_gap_of_another_ad_is_not_named_here(self):
        self.put(APRON, TWO, spend="")
        self.put(APRON, ONE, results="")
        self.load()
        found = self.one()
        self.silent(found["say"], *TWO, *ONE)
        self.assertEqual(found["ad"]["cost_per_result"], "USD 25.09")


class Zeros(Loaded):
    """Controls: a real 0 is a number, and a complete ad keeps its cost."""

    def test_without_any_gap_nothing_changes(self):
        self.load()
        found = self.one()
        self.assertEqual(found["ad"]["cost_per_result"], "USD 25.09")
        self.assertIn("A result cost USD 25.09", found["say"])
        self.assertNotRegex(found["say"], r"(?i)no number|missing")

    def test_zero_spend_and_zero_results_are_no_gap(self):
        self.put(MUG, TWO, spend="0")
        self.put(MUG, ONE, results="0")
        self.load()
        found = self.one()
        self.silent(found["say"], *TWO, *ONE)
        self.assertNotRegex(found["say"], r"(?i)no number|missing")
        self.assertEqual(found["ad"]["spend"], "USD 535.99")
        self.assertEqual(found["ad"]["results"], 21)
        self.assertEqual(found["ad"]["cost_per_result"], "USD 25.52")

    def test_a_zero_next_to_a_blank(self):
        self.put(MUG, TWO[:1], spend="0")
        self.put(MUG, TWO[1:], spend="")
        self.load()
        found = self.one()
        self.fact(found["say"], "spend", TWO[1])
        self.silent(found["say"], TWO[0])
        self.assertEqual(found["ad"]["days_without_spend"], 1)
        self.no_cost(found)


class Filtered(Loaded):
    """The answer is only about the days that somebody chose."""

    def setUp(self):
        super().setUp()
        self.put(MUG, TWO, spend="")
        self.put(MUG, ONE, results="")
        self.load()

    def test_only_the_gap_inside_the_range_is_named(self):
        found = self.one("Mug", "--from", "2026-10-15", "--to", "2026-10-25")
        self.fact(found["say"], "results", *ONE)
        self.silent(found["say"], *TWO)
        self.assertEqual(found["ad"]["spend"], "USD 211.93")
        self.no_cost(found)
        found = self.one("Mug", "--from", "2026-10-08", "--to", "2026-10-13")
        self.fact(found["say"], "spend", *TWO)
        self.silent(found["say"], *ONE)
        self.assertNotIn("days_without_results", found["ad"])
        self.no_cost(found)

    def test_a_range_that_cuts_a_gap_in_two(self):
        found = self.one("Mug", "--from", "2026-10-13", "--to", "2026-10-19")
        self.fact(found["say"], "spend", TWO[1])
        self.silent(found["say"], TWO[0], *ONE)
        self.assertEqual(found["ad"]["days_without_spend"], 1)

    def test_control_a_range_without_a_gap_has_its_cost(self):
        found = self.one("Mug", "--from", "2026-10-21", "--to", "2026-11-01")
        self.assertEqual(found["ad"]["cost_per_result"], "USD 23.65")
        self.assertIn("A result cost USD 23.65", found["say"])
        self.silent(found["say"], *TWO, *ONE)

    def test_the_page_counts_the_same_days(self):
        total = self.view()["total"]
        self.assertEqual((total["blank"], total["unknown"]), (2, 1))
        total = self.view(first="2026-10-15", last="2026-10-25")["total"]
        self.assertEqual((total["blank"], total["unknown"]), (0, 1))


class Versions(Loaded):
    """Door got another picture on 19 October. Each version has its own days."""

    def setUp(self):
        super().setUp()
        self.put(DOOR, TWO, spend="")
        self.put(DOOR, ONE, results="")
        self.load()

    def test_the_whole_ad_has_both_gaps(self):
        found = self.one("Door")
        self.silent(self.fact(found["say"], "spend", *TWO), *ONE)
        self.silent(self.fact(found["say"], "results", *ONE), *TWO)
        self.no_cost(found)
        first, second = found["versions"]
        self.assertRegex(first["spend"], "^at least ")
        self.assertEqual(first["results"], 24)
        self.assertEqual(second["spend"], "USD 266.85")
        self.assertEqual(second["results"], "at least 22")

    def test_each_version_names_only_its_own_gap(self):
        first, second = self.one("ad-001-v1"), self.one("ad-001-v2")
        self.fact(first["say"], "spend", *TWO)
        self.silent(first["say"], *ONE)
        self.fact(second["say"], "results", *ONE)
        self.silent(second["say"], *TWO)
        for found in (first, second):
            self.no_cost(found)


class Supplied(Loaded):
    """A blank in a file that a person supplied is a blank in that file."""

    NAMES = dict(
        results="Class bookings",
        spend="spend",
        clicks="outbound clicks",
        seen="impressions",
    )

    def look(self):
        """What a person reads before anything is saved."""
        return self.run_kit("add-ads", self.ads, "--read-on", "2026-11-02")

    def about(self, preview, field):
        """What the preview says about a blank in this field."""
        name = rf"(?i)\b{re.escape(self.NAMES[field])}\b"
        gap = r"(?i)\b(blank|blanks|empty|no number)\b"
        found = [
            c for c in preview["check"] if re.search(name, c) and re.search(gap, c)
        ]
        self.assertTrue(found, preview["check"])
        return "\n".join(found)

    def test_each_field_is_named_as_a_blank_in_the_file(self):
        for field in self.NAMES:
            with self.subTest(field):
                self.setUp()
                self.put(MUG, TWO, **{field: ""})
                said = self.about(self.look(), field)
                self.assertNotRegex(said, BLAMES_META)
                self.assertRegex(said, r"(?i)\b(blanks?|empty)\b")
                self.assertRegex(said, r"(?i)\b(files?|csv)\b")
                self.assertIn("Mug", said)
                for other in self.NAMES.keys() - {field}:
                    # Clicks and results can count together in one question.
                    self.assertNotRegex(said, rf"(?i)no number for {self.NAMES[other]}")

    def test_no_message_blames_meta_for_all_four(self):
        self.put(MUG, TWO, **dict.fromkeys(self.NAMES, ""))
        preview = self.look()
        for field in self.NAMES:
            with self.subTest(field):
                self.assertNotRegex(self.about(preview, field), BLAMES_META)

    def test_control_a_file_without_blanks_says_nothing_about_them(self):
        said = " ".join(self.look()["check"])
        self.assertNotRegex(said, r"(?i)\b(blanks?|empty|no number)\b")
        self.assertNotIn("--zeros-checked", said)

    def test_control_a_zero_is_no_blank(self):
        self.put(MUG, TWO, **dict.fromkeys(self.NAMES, "0"))
        said = " ".join(self.look()["check"])
        self.assertNotRegex(said, r"(?i)\b(blanks?|empty|no number)\b")

    def test_a_blank_only_turns_into_zero_after_someone_checked(self):
        self.put(MUG, TWO, results="", clicks="")
        self.assertIn("--zeros-checked", " ".join(self.look()["check"]))
        self.load()
        before = [self.record(MUG)["days"][day] for day in TWO]
        for day in before:
            self.assertIsNone(day["clicks"])
            self.assertTrue(day["unknown"])
        self.assertIsNone(self.one()["ad"]["cost_per_result"])
        self.load("2026-11-03", "--zeros-checked")
        for day in TWO:
            now = self.record(MUG)["days"][day]
            self.assertEqual((now["clicks"], now["leads"]), (0, 0))
            self.assertNotIn("unknown", now)
        self.assertTrue(self.one()["ad"]["cost_per_result"])

    def test_no_check_of_zeros_makes_up_a_spend(self):
        """Nobody can say 0 for money or for views with that word."""
        self.put(MUG, TWO, spend="", seen="")
        self.load("2026-11-02", "--zeros-checked")
        for day in TWO:
            now = self.record(MUG)["days"][day]
            self.assertIsNone(now["spend"])
            self.assertIsNone(now["impressions"])
        self.assertIsNone(self.one()["ad"]["cost_per_result"])


class LoadedFromFiles(TestCase):
    """load-ads with a person's own files asks in the same words."""

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        keys = {"CREATIVE_SIGNAL_HOME": str(self.home / "keys")}
        self.enterContext(patch.dict(os.environ, keys))
        for name in ("META_ACCESS_TOKEN", "META_API_VERSION"):
            os.environ.pop(name, None)
        no_line = patch("http.client.HTTPSConnection", side_effect=AssertionError)
        self.enterContext(no_line)

    def look(self, **blank):
        rows = [[*row, 2] for row in made.days(1)]
        places = dict(spend=2, seen=3, clicks=4, results=5)
        for key in blank:
            rows[3][places[key]] = ""
        ads = self.home / "studio-ads"
        made.write(ads, [made.ad(1, Question="")], [])
        made.table(ads / "results.csv", (*made.RESULTS, BOOKINGS), rows)
        words = ["--workspace", self.home / "studio", "load-ads", "--route", "files"]
        with redirect_stderr(io.StringIO()):
            found = kit.execute(kit.parser().parse_args([*map(str, words)]))
        return found, " ".join(
            [found["say"], *found.get("ask", ()), *found.get("check", ())]
        )

    def test_no_question_says_that_meta_gave_nothing(self):
        names = dict(Supplied.NAMES)
        for field in names:
            with self.subTest(field):
                self.setUp()
                found, said = self.look(**{field: ""})
                self.assertRegex(said, rf"(?i){names[field]}")
                self.assertIn(
                    "2026-10-04" if field != "results" else "Made-up ad 1", said
                )
                self.assertNotRegex(said, BLAMES_META)
                self.assertRegex(said, r"(?i)\b(blanks?|empty)\b")
                self.assertEqual(
                    "--zeros-checked" in found["then"], field in ("clicks", "results")
                )

    def test_control_without_a_blank_it_asks_nothing_about_it(self):
        found, said = self.look()
        self.assertNotRegex(said, r"(?i)\b(blanks?|empty|no number)\b")
        self.assertNotIn("--zeros-checked", found["then"])


STRATEGY = json.loads((ROOT / "config/strategy.json").read_text("utf8"))
EVERY = {*STRATEGY["axes"], *STRATEGY["frames"]}


class WrongLabel(new_case.Case):
    """One wrong field in the labels. The message only offers what the list offered."""

    TAG = dict(value="whatever", confidence=0.9, evidence_ids=["words"])

    def listed(self):
        """The list of a new ad, and the fields and values that it really offers."""
        self.job = self.new()
        self.choices = self.job["choices"]
        (one,) = self.job["to_label"]
        return one

    def reply(self, code, axes=None, tags=None, **more):
        seen = [
            dict(id="words", source="headline", note="The headline"),
            dict(id="look", source="pixels", part=1, box=[0, 0, 1, 1], note="Rings"),
        ]
        segments = [dict(part=1, tags=tags or {})]
        axes = self.axes() | (axes or {})
        return dict(code=code, evidence=seen, axes=axes, segments=segments) | more

    def send(self, reply, name="new-001"):
        path = self.home / "labels.json"
        path.write_text(json.dumps({name: reply}), encoding="utf8")
        given = ("--labels", path, "--assistant", "me")
        if name.startswith("new-"):
            return self.run_kit("check-ad", name, *given)
        return self.run_kit("save-labels", "--replace", *given)

    def refused(self, reply, name="new-001"):
        with self.assertRaises(ValueError) as caught:
            self.send(reply, name)
        said = str(caught.exception)
        self.assertIn("Nothing was saved", said)
        self.assertIn(name, said)
        return said

    def only_listed(self, said, *given):
        """No field of the wider vocabulary, unless the reply itself used it."""
        offered = {*self.choices["axes"], *self.choices["frames"], *given}
        named = {field for field in EVERY if re.search(rf"\b{field}\b", said)}
        self.assertEqual(named - offered, set(), said)

    def test_an_unknown_field_of_a_new_ad(self):
        reply = self.reply(self.listed()["code"], {"private_mood_note": self.TAG})
        said = self.refused(reply)
        self.only_listed(said)
        for field in self.choices["axes"]:  # That is what helps.
            self.assertRegex(said, rf"\b{field}\b")
        # A name nobody knows can be private.
        self.assertNotIn("private_mood_note", said)

    def test_an_unknown_field_of_a_loaded_ad(self):
        self.run_kit("save-labels", "--with", "assistant")
        job = self.run_kit("save-labels", "--replace")
        self.choices = job["choices"]
        code = next(one["code"] for one in job["to_label"] if one["ad"] == "ad-001")
        reply = self.reply(code, {"private_mood_note": self.TAG})
        said = self.refused(reply, "ad-001")
        self.only_listed(said)
        for field in self.choices["axes"]:
            self.assertRegex(said, rf"\b{field}\b")
        self.assertNotIn("private_mood_note", said)

    def test_an_unknown_tag_of_a_picture(self):
        """The list of a new ad has no fields for single pictures at all."""
        reply = self.reply(self.listed()["code"], tags={"sparkle": self.TAG})
        self.only_listed(self.refused(reply))

    def test_a_wrong_value_names_the_choices_of_that_field(self):
        code = self.listed()["code"]
        said = self.refused(self.reply(code, {"need": self.TAG}))
        self.only_listed(said)
        self.assertRegex(said, r"\bneed\b")
        for value in self.choices["axes"]["need"]:
            self.assertRegex(said, rf"\b{value}\b")
        self.assertNotIn("whatever", said)

    def test_several_mistakes_at_once(self):
        wrong = {"private_mood_note": self.TAG, "another_note": self.TAG}
        reply = self.reply(self.listed()["code"], wrong, {"sparkle": self.TAG})
        self.only_listed(self.refused(reply))

    def test_control_every_other_check_stays(self):
        code = self.listed()["code"]
        fine = self.reply(code)
        for name, reply in dict(
            no_evidence=fine | dict(evidence=[]),
            unknown_part=fine | dict(notes="More"),
            unknown_detail=self.reply(
                code, {"need": fine["axes"]["need"] | {"tone": 1}}
            ),
            another_code=fine | dict(code="0"),
            no_code={key: fine[key] for key in fine if key != "code"},
        ).items():
            with self.subTest(name):
                self.refused(reply)
        saved = json.loads((self.workspace / "ads/new/new-001.json").read_text("utf8"))
        self.assertIsNone(saved["vision"])

    def test_control_right_labels_are_saved(self):
        code = self.listed()["code"]
        result = self.send(self.reply(code))
        self.assertNotIn("to_label", result)
        saved = json.loads((self.workspace / "ads/new/new-001.json").read_text("utf8"))
        self.assertEqual(saved["vision"]["axes"]["need"]["value"], "choose_clay")

    def test_control_a_known_field_outside_the_list_is_no_mistake(self):
        """The list is what is asked for. An answer with more was fine before."""
        code = self.listed()["code"]
        self.assertNotIn("call_to_action", self.choices["axes"])
        tag = dict(value="unclear", confidence=None, evidence_ids=[])
        self.assertTrue(self.send(self.reply(code, {"call_to_action": tag}))["saved"])
