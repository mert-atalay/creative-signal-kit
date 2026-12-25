"""Look-alike ads with different labels: shown once, settled once. All fictional."""

import json
from unittest import TestCase

import ads_folder as made
import test_new_ads as fresh

WORDS = "Come in, hang up your coat and pick an apron before the class in {} begins."


class Case(TestCase):
    """Three ads with one picture. Two have the same words for another town."""

    run_kit, confirm, data, axes, file, write_labels = (
        getattr(fresh.briefs.many.Command, name, None) or getattr(fresh.Base, name)
        for name in ("run_kit", "confirm", "data", "axes", "file", "write_labels")
    )
    heads = ("Your first class starts here in Alder",)
    heads += ("Your first class starts here in Birch", "Stoneware or porcelain?")

    def setUp(self):
        fresh.Base.setUp(self)
        self.write()
        self.tag()

    def write(self, more=0):
        texts = [WORDS.format("Alder"), WORDS.format("Birch"), fresh.LONG]
        rows = [
            made.ad(n, Headline=head, **{"Post text": text})
            for n, (head, text) in enumerate(zip(self.heads, texts), 1)
        ]
        if more:
            words = WORDS.format("Cedar")
            head = "Your first class starts here in Cedar"
            rows.append(made.ad(4, Headline=head, **{"Post text": words}))
        days = [day for n in range(1, len(rows) + 1) for day in made.days(n)]
        made.write(self.ads, rows, days)
        for n, color in enumerate(("#FF0000", "#00FF00", "#0000FF", "#FFFF00"), 1):
            if n <= len(rows):
                fresh.scene(self.ads / f"media/ad-{n}.png", "door", sign=color)
        self.confirm()

    def tag(self):
        self.write_labels(
            {
                "ad-001": self.axes(hook_tactic="question"),
                "ad-002": self.axes(hook_tactic="result_first"),
                "ad-003": self.axes(hook_tactic="demonstration", asset_type="graphic"),
            }
        )

    def rows(self):
        return {row["key"]: row for row in self.data()["unlike"]}

    def label(self, n, axis):
        ad = next(ad for ad in self.data()["ads"] if ad["ad"] == f"ad-00{n}")
        return next(row for row in ad["labels"] if row["key"] == axis)


class Unlike(Case):
    def test_only_what_should_be_the_same_is_shown(self):
        rows = self.rows()
        self.assertEqual(set(rows), {"hook_tactic", "asset_type"})
        # Another text can have another hook, so the third ad isn't part of it.
        hooks = {o["value"]: o["ads"] for o in rows["hook_tactic"]["options"]}
        self.assertEqual(hooks, {"question": ["ad-001"], "result_first": ["ad-002"]})
        kinds = {o["value"]: o["ads"] for o in rows["asset_type"]["options"]}
        self.assertEqual(kinds, {"photo": ["ad-001", "ad-002"], "graphic": ["ad-003"]})

    def test_the_words_that_differ_are_named_before_someone_chooses(self):
        """Labels about words can differ because the words do. Here it is the town."""
        rows = self.rows()
        self.assertEqual(
            rows["hook_tactic"]["differ"][0], "“Alder” in ad-001 and “Birch” in ad-002"
        )
        self.assertEqual(rows["asset_type"]["differ"], [])
        path = self.file({"ad-002": self.axes(hook_tactic="demonstration")})
        done = self.run_kit(
            "save-labels", "--replace", "--labels", path, "--assistant", "claude"
        )
        row = next(r for r in done["look_alikes"] if r["label"] == "Hooks")
        self.assertIn("“Birch” in ad-002", row["words_that_differ"][0])

    def test_one_answer_settles_it_for_all_of_them(self):
        done = self.run_kit("save-labels", "--same", "ad-001:hook_tactic=question")
        self.assertEqual(done["changed"], ["ad-002"])
        self.assertNotIn("hook_tactic", self.rows())
        label = self.label(2, "hook_tactic")
        self.assertEqual((label["state"], label["chosen"]), ("sure", True))
        # The board shows the same groups, and what the AI wrote stays as it was.
        text = (self.workspace / "ads/board.html").read_text("utf8")
        board = json.loads(text.split('id="snapshot">')[1].split("</script>")[0])
        self.assertEqual(board["names"]["ad-002"]["tags"]["hook_tactic"], "question")
        batch = json.loads((self.workspace / "ads/batch.json").read_text("utf8"))
        tags = {u["revision_id"]: u["vision"]["axes"] for u in batch["units"]}
        self.assertEqual(tags["ad-002"]["hook_tactic"]["value"], "result_first")

    def test_a_person_can_say_that_they_differ_for_a_reason(self):
        self.run_kit("save-labels", "--same", "ad-001:hook_tactic=keep")
        self.assertNotIn("hook_tactic", self.rows())
        self.assertNotIn("chosen", self.label(2, "hook_tactic"))

    def test_a_new_look_alike_with_another_label_asks_again(self):
        self.run_kit("save-labels", "--same", "ad-001:hook_tactic=question")
        self.write(more=1)
        self.write_labels({"ad-004": self.axes(hook_tactic="story")})
        options = {o["value"]: o["ads"] for o in self.rows()["hook_tactic"]["options"]}
        self.assertEqual(
            options, {"question": ["ad-001", "ad-002"], "story": ["ad-004"]}
        )

    def test_new_labels_end_an_earlier_choice(self):
        self.run_kit("save-labels", "--same", "ad-001:hook_tactic=question")
        path = self.file({"ad-002": self.axes(hook_tactic="demonstration")})
        self.run_kit(
            "save-labels", "--replace", "--labels", path, "--assistant", "claude"
        )
        self.assertIn("hook_tactic", self.rows())

    def test_only_an_open_row_and_one_of_its_labels_can_be_chosen(self):
        for wrong in (
            "ad-001:hook_tactic=story",
            "ad-009:hook_tactic=question",
            "ad-001:need=choose_clay",
            "question",
        ):
            with self.subTest(wrong), self.assertRaisesRegex(ValueError, "These do"):
                self.run_kit("save-labels", "--same", wrong)

    def test_the_assistant_gets_the_rows_with_a_command_for_each_answer(self):
        path = self.file({"ad-002": self.axes(hook_tactic="demonstration")})
        done = self.run_kit(
            "save-labels", "--replace", "--labels", path, "--assistant", "claude"
        )
        row = next(r for r in done["look_alikes"] if r["label"] == "Hooks")
        self.assertIn("--same ad-001:hook_tactic=demonstration", str(row["answers"]))
        self.assertIn("--same ad-001:hook_tactic=keep", row["if_they_differ"])

    def test_a_label_the_person_confirmed_can_be_settled_too(self):
        axes = self.axes(hook_tactic="demonstration", unsure=["hook_tactic"])
        words = ("--replace", "--assistant", "claude", "--labels")
        self.run_kit("save-labels", *words, self.file({"ad-002": axes}))
        self.run_kit("save-labels", "--agree", "hook_tactic=demonstration")
        self.assertIn("hook_tactic", self.rows())
        self.run_kit("save-labels", "--same", "ad-001:hook_tactic=question")
        self.assertNotIn("hook_tactic", self.rows())
        self.assertTrue(self.label(2, "hook_tactic")["chosen"])

    def test_an_unsure_label_waits_for_its_own_answer(self):
        path = self.file(
            {"ad-002": self.axes(hook_tactic="demonstration", unsure=["hook_tactic"])}
        )
        self.run_kit(
            "save-labels", "--replace", "--labels", path, "--assistant", "claude"
        )
        self.assertNotIn("hook_tactic", self.rows())


del Case
