"""From the first labels to groups somebody can use. A made-up pottery studio.

A careful assistant is often only 60% sure. Then its labels wait for a person, so the kit
has to ask that person in a way that one short answer settles. All fictional.
"""

import json
import shlex

import test_load_ads as loading
from pottery import EXAMPLE, Studio

from src.creative_signal.contracts import NOT_SORTED
from src.creative_signal.first_step import start

FIRST = ("need", "intended_audience", "messaging_theme")


class Careful(Studio):
    """Eleven labelled versions of ten ads, from an assistant that says how sure it is."""

    def setUp(self):
        super().setUp()
        self.load()

    def unsure(self, *ads, level=0.6, only=None, **more):
        """Save the example's labels. These ads, or all of them, are only `level` sure."""
        labels = json.loads((EXAMPLE / "labels.json").read_text("utf8"))
        for name, one in labels.items():
            for key, tag in one["axes"].items():
                if (not ads or name in ads) and (not only or key in only):
                    if key != "offer_type":
                        tag["confidence"] = level
        path = self.home / "labels.json"
        path.write_text(json.dumps(labels), encoding="utf8")
        self.done = self.label(path)
        return self.done

    def again(self, command):
        """Run a line that the kit printed."""
        words = shlex.split(command)
        return self.run_kit(*words[words.index("save-labels") :])

    def clear(self):
        return self.run_kit("save-labels", "--with", "assistant")["counts"]["clear"]


class OneQuestion(Careful):
    def test_a_video_in_the_topics_list_says_how_to_see_it(self):
        """Its own words are often the theme, and the post text doesn't have them."""
        found = self.run_kit("save-topics")
        films = [ad for ad in found["ads"] if "see_it" in ad or "stills" in ad]
        self.assertEqual(len(films), 1)
        self.assertIn("isn’t in this list", found["next"])

    def test_one_yes_fills_the_groups(self):
        done = self.unsure()
        self.assertEqual(done["counts"]["clear"], 0)
        self.assertIn("It isn’t clear yet", done["say"])
        keys = [row["answer"].partition("=")[0] for row in done["ask"]]
        self.assertEqual(sorted(set(keys), key=keys.index), [*FIRST])
        self.assertLessEqual(len(keys), 12)
        after = self.again(done["yes_to_all"])
        self.assertEqual(after["counts"]["clear"], after["counts"]["labelled"])
        self.assertNotIn("isn’t clear", after["say"])
        # The next ones are only offered. Nobody has to answer thirty rows.
        self.assertNotIn("before anything else", after["next"])
        page = self.data()
        groups = next(p for p in page["pages"] if p["key"] == "need")["groups"]
        self.assertGreater(sum(len(g["ads"]) for g in groups if g["value"][0] != "@"), 9)

    def test_the_other_kinds_are_one_sentence(self):
        done = self.unsure()
        self.assertRegex(done["unsure_too"], r"^\d+ more labels")
        self.assertIn("Labels", done["unsure_too"])
        listed = {row["answer"] for row in self.data()["check"]}
        self.assertLess({row["answer"] for row in done["ask"]}, listed)

    def test_the_next_step_comes_first_and_says_how(self):
        done = self.unsure()
        said = done["next"]
        self.assertLess(said.index("yes_to_all"), 700)
        for words in ("one short message", "before anything else", "--correct", "stay open"):
            self.assertIn(words, said)

    def test_one_ad_that_does_not_fit_gets_its_own_label(self):
        done = self.unsure()
        self.again(done["yes_to_all"])
        self.run_kit("save-labels", "--correct", "ad-003:need=teacher_time")
        rows = {ad["ad"]: ad for ad in self.data()["ads"]}
        label = next(x for x in rows["ad-003"]["labels"] if x["key"] == "need")
        self.assertEqual((label["value"], label["state"]), ("teacher_time", "sure"))

    def test_a_few_unsure_labels_are_all_asked(self):
        done = self.unsure("ad-003", only=("need", "hook_tactic"))
        keys = [row["answer"].partition("=")[0] for row in done["ask"]]
        self.assertEqual(keys[0], "need")
        self.assertEqual({*keys}, {"need", "hook_tactic"})
        self.assertNotIn("unsure_too", done)

    def test_sure_labels_need_no_question(self):
        done = self.unsure(level=0.9)
        self.assertEqual(done["ask"], [])
        for key in ("yes_to_all", "unsure_too"):
            self.assertNotIn(key, done)
        self.assertNotIn("clear", done["say"])
        self.assertIn("next-briefs", done["next"])

    def test_the_list_without_new_labels_says_the_same(self):
        done = self.unsure()
        listed = self.run_kit("save-labels")
        for key in ("say", "ask", "yes_to_all", "unsure_too"):
            self.assertEqual(listed[key], done[key], key)
        self.assertIn("before anything else", listed["next"])

    def test_no_offer_is_in_the_yes_to_all(self):
        """A yes to an offer is about one sentence and its terms."""
        done = self.unsure()
        self.assertNotIn("offer_type", done["yes_to_all"])


class AnOldYes(Careful):
    """Somebody says yes to a list. An ad that came into it later was never asked about."""

    LATE = "ad-010"

    def setUp(self):
        super().setUp()
        labels = json.loads((EXAMPLE / "labels.json").read_text("utf8"))
        for one in labels.values():
            for key in FIRST:
                if key in one["axes"]:
                    one["axes"][key]["confidence"] = 0.6
        self.later = labels.pop(self.LATE)
        path = self.home / "labels.json"
        path.write_text(json.dumps(labels), encoding="utf8")
        self.asked = self.label(path)

    def one_more(self):
        """The ad that was left out gets its labels now."""
        form = self.run_kit("save-labels", "--with", "assistant")
        self.later["code"] = next(
            row["code"] for row in form["to_label"] if row["ad"] == self.LATE
        )
        path = self.home / "late.json"
        path.write_text(json.dumps({self.LATE: self.later}), encoding="utf8")
        return self.run_kit("save-labels", "--labels", path, "--assistant", "example")

    def waits(self, ad):
        row = next(row for row in self.data()["ads"] if row["ad"] == ad)
        return {x["key"] for x in row["labels"] if x["state"] == "check"} & {*FIRST}

    def test_it_counts_for_the_ads_it_was_about_and_asks_again_about_the_rest(self):
        now = self.one_more()
        changed = {row["answer"] for row in now["ask"] if self.LATE in row["ads"]}
        before = {row["answer"] for row in self.asked["ask"]}
        done = self.again(self.asked["yes_to_all"])
        self.assertTrue(changed & before)
        self.assertEqual({*done["ask_again"]}, changed & before)
        self.assertIn("changed after you asked", done["why_again"])
        self.assertEqual({*done["agreed"]}, before - changed)
        self.assertEqual(self.waits(self.LATE), {*FIRST})
        # The new list has the new ad, and a yes to that one settles it.
        self.assertLessEqual(changed, {row["answer"] for row in done["ask"]})
        after = self.again(done["yes_to_all"])
        self.assertEqual(self.waits(self.LATE), set())
        self.assertNotIn("ask_again", after)

    def test_a_yes_to_one_row_that_changed_saves_nothing(self):
        now = self.one_more()
        name = next(row["answer"] for row in now["ask"] if self.LATE in row["ads"])
        old = next(row for row in self.asked["ask"] if row["answer"] == name)
        files = sorted((self.workspace / "ads/records").glob("*.json"))
        before = [path.read_bytes() for path in files]
        with self.assertRaisesRegex(ValueError, "changed after you asked. Run save-labels"):
            self.again(old["if_yes"])
        self.assertEqual([path.read_bytes() for path in files], before)

    def test_a_second_yes_is_one_short_sentence(self):
        self.again(self.asked["yes_to_all"])
        with self.assertRaises(ValueError) as error:
            self.again(self.asked["yes_to_all"])
        self.assertEqual(
            str(error.exception),
            "Nothing to save. None of these labels waits for a yes any more.",
        )

    def test_one_row_first_and_then_all_of_them(self):
        """The rows that are settled already don’t stop the others."""
        self.again(self.asked["ask"][0]["if_yes"])
        done = self.again(self.asked["yes_to_all"])
        self.assertEqual(done["counts"]["clear"], done["counts"]["labelled"])

    def test_a_typed_yes_works_and_a_typing_error_gets_a_short_list(self):
        answer = self.asked["ask"][0]["answer"]
        self.assertNotIn("@", answer)
        done = self.run_kit("save-labels", "--agree", answer)
        self.assertEqual([*done["agreed"]], [answer])
        with self.assertRaisesRegex(ValueError, "No label waits for need=nobody") as error:
            self.run_kit("save-labels", "--agree", "need=nobody")
        self.assertLess(len(str(error.exception)), 320)

    def test_the_page_gives_the_same_command(self):
        rows = {row["answer"]: row["yes"] for row in self.data()["check"]}
        for row in self.asked["ask"]:
            self.assertTrue(row["if_yes"].endswith(f" {rows[row['answer']]}"), row["answer"])


class WhereItShows(Careful):
    def test_my_ads_asks_this_before_new_briefs(self):
        self.unsure()
        step = self.data()["next"]
        self.assertIn("10 ads", step["said"][0])
        self.assertIn("Ask me about the labels that aren’t clear", step["said"][0])
        self.assertIn("save-labels", step["command"])
        self.assertEqual(step["to"], "labels")
        self.assertIn("Suggest my next briefs", " ".join(step["said"]))

    def test_one_open_ad_does_not_hold_up_the_briefs(self):
        self.unsure("ad-003", only=("need",))
        step = self.data()["next"]
        self.assertIn("next-briefs", step["command"])
        self.assertNotIn("aren’t clear", " ".join(step["said"]))

    def test_start_names_it_before_rules_and_briefs(self):
        self.unsure()
        reply = start(self.workspace)
        said = [reply["next"]["say"], *(row["say"] for row in reply["also"])]
        mine = said.index("Ask me about the labels that aren’t clear")
        for later in ("Add my brand rules", "Suggest my next briefs", "Check my new ad"):
            if later in said:
                self.assertLess(mine, said.index(later))

    def test_a_count_of_messages_is_only_about_clear_ads(self):
        names = ["ad-001", "ad-001-v2", "ad-002", "ad-006"]
        rest = [n for n in json.loads((EXAMPLE / "labels.json").read_text("utf8")) if n not in names]
        self.unsure(*rest, only=FIRST)
        said = self.ask("alike")["say"]
        self.assertIn("3 of them have clear labels and say 2 different things", said)
        self.assertIn("isn’t clear", said)


class TheForm(Careful):
    def test_it_says_what_the_words_under_inspection_mean(self):
        self.run_kit("save-topics", EXAMPLE / "topics.json")
        job = self.run_kit("save-labels", "--with", "assistant")
        self.assertEqual({*job["inspection"]["surface"]}, {"picture", "sound"})
        self.assertEqual(
            {*job["inspection"]["state"]},
            {"inspected", "partial", "unavailable", "unknown"},
        )

    def test_a_video_says_how_to_see_it(self):
        self.run_kit("save-topics", EXAMPLE / "topics.json")
        job = self.run_kit("save-labels", "--with", "assistant")
        films = [ad for ad in job["to_label"] if ad["format"] == "video"]
        self.assertTrue(films)
        for ad in job["to_label"]:
            self.assertEqual("see_it" in ad or "stills" in ad, ad["format"] == "video")
        self.assertIn(f"check-ad {films[0]['ad']} --in-order", films[0]["see_it"])
        self.assertIn("partial", job["next"])


class NoTopicsYet(loading.Case):
    """Ads are in, and nobody gave the customer questions yet. That is the normal start."""

    def setUp(self):
        super().setUp()
        self.signed_in()
        look = self.load("--route", "api")
        self.load("--confirm", look["confirmation"], "--permission", "yes")

    def test_save_topics_without_a_file_lists_what_the_ads_say(self):
        before = (self.work / "brand.json").read_bytes()
        found = self.kit("save-topics")
        self.assertFalse(found["saved"])
        self.assertEqual(len(found["ads"]), 12)
        for ad in found["ads"]:
            self.assertLessEqual({"ad", "headline", "primary", "cta", "files"}, {*ad})
        text = json.dumps(found)
        self.assertNotIn("spend", text.casefold())
        self.assertEqual({*found["write"]}, {"needs", "audiences", "themes", "audience_labels", "theme_labels"})
        self.assertIn("save-topics FILE", found["next"])
        self.assertEqual((self.work / "brand.json").read_bytes(), before)

    def test_start_leads_there(self):
        reply = start(self.work)
        steps = [reply["next"], *reply["also"]]
        step = next(row for row in steps if row["say"] == "Label my ads")
        self.assertIn("save-topics", step["run"])

    def test_with_topics_it_shows_the_ones_in_use(self):
        path = self.home / "topics.json"
        topics = {
            "needs": {"first_visit": "What happens in my first class?"},
            "audiences": ["first_timers"],
            "themes": ["orientation"],
        }
        path.write_text(json.dumps(topics), encoding="utf8")
        self.kit("save-topics", path)
        found = self.kit("save-topics")
        self.assertEqual(found["in_use"]["needs"], topics["needs"])
        self.assertNotIn(NOT_SORTED, json.dumps(found))


if __name__ == "__main__":
    import unittest

    unittest.main()
