"""Reading two ads next to each other: the form, the way to save it and its answer.

Real assistants guessed the command that saves a form, and one of them was refused for it.
All of it is made up.
"""

import json
import shlex
from pathlib import Path
import unittest

import draft_case as made
from draft_case import MUG, VASE

NEW = "new-001"


class TheForm(made.Draft):
    def command(self, form, path):
        """Run the line that the form gives, with the name of the filled file."""
        said = form["then"] if "then" in form else form["evidence"]
        line = said[said.index("compare-ads") :].replace("FILE", Path(path).as_posix())
        words = shlex.split(line)
        return self.run_kit(*words)

    def test_the_line_under_then_saves_the_openings(self):
        for sound in ((), ("--sound", "on")):
            with self.subTest(sound):
                self.first(NEW, MUG, "similar", "different", sound=sound, remember=False)
                form = self.run_kit("compare-ads", NEW, MUG, "--opening-only", *sound)
                done = self.command(form, self.opened)
                self.assertTrue(done["saved"])
                self.assertEqual(done["reading"]["title"], "Message variation")

    def test_the_line_at_the_end_of_evidence_saves_the_whole_ads(self):
        self.whole(NEW, MUG, "same", "different", remember=False)
        done = self.command(self.run_kit("compare-ads", NEW, MUG), self.reply)
        self.assertTrue(done["saved"])
        self.assertEqual(done["reading"]["title"], "Visual refresh")

    def test_a_filled_form_counts_also_with_opening_only(self):
        self.first(NEW, MUG, "similar", "similar", remember=False)
        words = ("compare-ads", NEW, MUG, "--opening-only", "--openings", self.opened)
        self.assertTrue(self.run_kit(*words, "--remember")["saved"])
        self.assertEqual(self.answered(NEW)["kind"], "close_variation")

    def test_opening_only_with_a_whole_reading_is_still_refused(self):
        self.whole(NEW, MUG, "same", "same", remember=False)
        words = ("compare-ads", NEW, MUG, "--opening-only", "--review", self.reply)
        with self.assertRaisesRegex(ValueError, "on its own first"):
            self.run_kit(*words)


class TheAnswer(made.Draft):
    def test_whole_ads_alone_answer_in_the_words_of_their_class(self):
        for promise, template, title in (
            ("same", "same", "Close variation"),
            ("same", "different", "Visual refresh"),
            ("different", "different", "Insufficient evidence"),
        ):
            with self.subTest(promise=promise, template=template):
                done = self.whole(NEW, VASE, promise, template)
                self.assertEqual(done["reading"]["title"], title)
                self.assertTrue(done["answer"].startswith(f"{title}. "), done["answer"])
                self.assertIn(done["reading"]["basis"], done["answer"])
                self.assertNotIn("Opening not established", done["answer"])

    def test_the_openings_still_answer_for_themselves(self):
        self.whole(NEW, VASE, "different", "different")
        done = self.first(NEW, VASE, "similar", "different")
        self.assertTrue(done["answer"].startswith("Message variation. "), done["answer"])

    def test_labels_that_say_something_else_are_named_in_words(self):
        said = self.whole(NEW, MUG, "same", "different")
        self.assertTrue(said["conflict"])
        self.assertIn("goes by the reading", said["conflict_says"])
        said = self.whole(NEW, MUG, "different", "different")
        self.assertFalse(said["conflict"])
        self.assertNotIn("conflict_says", said)


class LeftOpen(made.Draft):
    def blockers(self, visual, promise):
        self.first(NEW, MUG, visual, promise)
        return " ".join(
            self.run_kit("compare-ads", NEW, MUG, "--openings", self.opened)["diversity"][
                "blockers"
            ]
        )

    def test_a_reader_who_could_not_tell_is_named_as_that(self):
        said = self.blockers("unclear", "different")
        self.assertIn("A reader couldn’t tell if the two openings look alike.", said)
        self.assertNotIn("needs evidence", said)
        said = self.blockers("similar", "unclear")
        self.assertIn("A reader couldn’t tell if the two openings promise the same.", said)

    def test_a_look_without_what_was_seen_still_asks_for_evidence(self):
        self.first(NEW, MUG, "similar", "different")
        form = json.loads(self.opened.read_text("utf8"))
        form["right"]["detail"] = ""
        path = self.home / "half.json"
        path.write_text(json.dumps(form), encoding="utf8")
        done = self.run_kit("compare-ads", NEW, MUG, "--openings", path)
        self.assertIn("needs evidence on both sides", " ".join(done["diversity"]["blockers"]))


if __name__ == "__main__":
    unittest.main()
