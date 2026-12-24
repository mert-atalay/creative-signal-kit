"""Who labels the ads: asked once, saved, and easy to change. All fictional."""

import json
from unittest import TestCase

import ads_folder as made
import codes
import test_many_ads as many
from src.creative_signal.load_ads import topics_first


class Ways(TestCase):
    setUp = many.Command.setUp
    run_kit, confirm, data, label = (
        getattr(many.Command, name) for name in ("run_kit", "confirm", "data", "label")
    )

    @property
    def ads_folder(self):
        return self.home / "my-ads"

    def saved(self):
        path = self.workspace / "ads/settings.json"
        return json.loads(path.read_text("utf8")).get("labeller")

    def forget(self):
        """As in a workspace from an earlier version."""
        path = self.workspace / "ads/settings.json"
        settings = json.loads(path.read_text("utf8"))
        del settings["labeller"]
        path.write_text(json.dumps(settings), encoding="utf8")


class Asking(Ways):
    def test_the_first_time_it_asks_and_shows_both_ways(self):
        self.load()
        asked = self.run_kit("save-labels")
        self.assertEqual((asked["step"], asked["saved"]), ("choose", False))
        easy, own = asked["options"]
        self.assertIn("No extra key", easy["needs"])
        self.assertIn("Gemini API key", own["needs"])
        self.assertIn("Google Cloud", own["needs"])
        self.assertIn("only tested with simulated replies", own["limits"])
        self.assertIn("save-labels --with assistant", asked["then"])
        self.assertNotIn("to_label", asked)
        self.assertIsNone(self.saved())

    def load(self):
        made.write(self.ads_folder, [made.ad(1), made.ad(2)], made.days(1))
        self.confirm()

    def test_the_answer_is_asked_for_once(self):
        self.load()
        self.run_kit("save-labels", "--with", "assistant")
        self.assertEqual(self.saved(), "assistant")
        self.assertEqual(len(self.run_kit("save-labels")["to_label"]), 2)
        self.assertEqual(self.data()["labeller"], "assistant")

    def test_the_whole_list_is_in_a_file_too(self):
        """An app can cut off a long reply, and an agent someone hosts needs a file."""
        self.load()
        job = self.run_kit("save-labels", "--with", "hosted")
        self.assertEqual(next(iter(job)), "whole_list")
        path = self.workspace / "ads/to-label.json"
        self.assertIn("to-label.json", job["whole_list"])
        self.assertEqual(
            json.loads(path.read_text("utf8"))["to_label"], job["to_label"]
        )

    def test_the_list_names_the_ads_that_are_not_ready(self):
        rows = [made.ad(1), made.ad(2, Button="")]
        made.write(self.ads_folder, rows, made.days(1))
        self.confirm()
        job = self.run_kit("save-labels", "--with", "assistant")
        self.assertEqual([row["ad"] for row in job["to_label"]], ["ad-001"])
        (row,) = job["not_ready"]
        self.assertEqual(row["ad"], "ad-002")
        self.assertIn("button", row["needs"].casefold())
        self.assertIn("to-fix.csv", job["next"])

    def test_the_example_answer_only_uses_labels_that_are_on_the_list(self):
        self.load()
        job = self.run_kit("save-labels", "--with", "assistant")
        shape = job["write"]["name of the ad"]
        parts = [{*part["tags"]} for part in shape.get("segments", [])]
        frames = {*job["choices"]["frames"]}
        self.assertEqual(bool(parts), bool(frames))
        self.assertLessEqual(set().union(*parts), frames)
        self.assertLessEqual({*shape["axes"]}, {*job["choices"]["axes"]})

    def test_after_saving_it_names_the_ads_without_a_clear_question(self):
        """Nothing compares what those ads say, so nobody should find out later."""
        self.load()
        job = self.run_kit("save-labels", "--with", "assistant")
        done = self.label(job)
        self.assertEqual(done["no_question"], [])
        path = self.home / "labels.json"
        labels = json.loads(path.read_text("utf8"))
        labels["ad-002"]["axes"] = {}
        path.write_text(json.dumps(labels), encoding="utf8")
        words = (
            "--labels",
            codes.add(self.workspace, path),
            "--assistant",
            "claude",
            "--replace",
        )
        done = self.run_kit("save-labels", *words)
        self.assertEqual(done["no_question"], ["ad-002"])
        self.assertIn("under no_question", done["next"])

    def test_it_asks_about_the_customer_question_first(self):
        """Nobody answers thirty rows. The first few have to be the ones that count."""
        self.load()
        self.run_kit("save-labels", "--with", "assistant")
        sure = lambda value, level: dict(
            value=value, confidence=level, evidence_ids=["words"]
        )
        box = [0, 0, 1, 1]
        seen = [dict(id="words", source="ocr", part=1, box=box, note="Two clays")]
        hook = {"hook_tactic": sure("question", 0.5)}
        both = hook | {"need": sure("choose_clay", 0.5)}
        labels = {
            "ad-001": dict(evidence=seen, axes=hook),
            "ad-002": dict(evidence=seen, axes=both),
        }
        path = self.home / "labels.json"
        path.write_text(json.dumps(labels), encoding="utf8")
        words = ("--labels", codes.add(self.workspace, path), "--assistant", "claude")
        done = self.run_kit("save-labels", *words)
        self.assertEqual(
            [row["label"] for row in done["ask"]], ["Customer questions", "Hooks"]
        )
        self.assertIn("the first few", done["next"])

    def test_once_all_have_labels_it_says_what_still_waits(self):
        self.load()
        job = self.run_kit("save-labels", "--with", "assistant")
        self.label(job)
        again = self.run_kit("save-labels")
        self.assertNotIn("choices", again)
        self.assertEqual({"ask", "look_alikes"} - {*again}, set())
        self.assertIn("All ads that are ready have labels", again["next"])

    def test_gemini_leads_to_its_own_command_and_the_key_stays_out_of_the_chat(self):
        self.load()
        told = self.run_kit("save-labels", "--with", "gemini")
        self.assertIn("tag-batch --model MODEL_ID", told["then"])
        self.assertIn("Never ask for it", told["then"])
        self.assertNotIn("to_label", told)
        self.assertEqual(self.data()["labeller"], "gemini")
        # It can be changed at any time.
        self.assertIn("to_label", self.run_kit("save-labels", "--with", "assistant"))
        self.assertEqual(self.saved(), "assistant")

    def test_an_agent_someone_hosts_gets_the_same_list_and_shape(self):
        self.load()
        job = self.run_kit("save-labels", "--with", "hosted")
        self.assertEqual(len(job["to_label"]), 2)
        self.assertIn("the person’s own agent", job["next"])
        self.assertIn("--labels FILE --assistant NAME", job["next"])

    def test_labels_that_are_there_already_need_no_question(self):
        self.load()
        self.label(self.run_kit("save-labels", "--with", "assistant"))
        self.forget()
        made.write(self.ads_folder, [made.ad(n) for n in (1, 2, 3)], made.days(1))
        self.confirm()
        self.assertEqual(len(self.run_kit("save-labels")["to_label"]), 1)

    def test_labels_from_gemini_say_that_they_use_their_own_agent(self):
        self.load()
        self.label(self.run_kit("save-labels", "--with", "assistant"))
        for path in (self.workspace / "ads/records").iterdir():
            text = path.read_text("utf8").replace("assistant-claude", "gemini-test.0")
            path.write_text(text, encoding="utf8")
        self.forget()
        self.assertIn("tag-batch", self.run_kit("save-labels")["then"])

    def test_adding_ads_again_keeps_the_answer(self):
        self.load()
        self.run_kit("save-labels", "--with", "hosted")
        made.write(self.ads_folder, [made.ad(n) for n in (1, 2, 3)], made.days(1))
        self.confirm()
        self.assertEqual(self.saved(), "hosted")

    def test_it_is_asked_together_with_the_topics(self):
        said = topics_first(self.workspace)
        self.assertIn("In the same message, ask how they want to label", said)
        self.assertEqual(said.count("When the person agrees"), 1)


del Ways
