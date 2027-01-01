"""A new ad that is loaded already, with the same file and the same words. All fictional.

Nobody has to read or label anything for it. Whatever else was read next to it, it stays
the same ad once more.
"""

import json
import unittest
from unittest.mock import patch

import draft_case
import test_new_ad_answer as answers
from draft_case import BOWL, MUG, MUG_WORDS, VASE, build


class ExactCopy(draft_case.Draft):
    def setUp(self):
        super().setUp()
        self.name = self.add(self.loaded("mug.png"), *MUG_WORDS)

    def test_the_answer_names_it_and_asks_for_nothing(self):
        reply = self.check(self.name)
        found = reply["different"]
        self.assertEqual(found["kind"], "close_variation")
        self.assertIn("“Mug” once more", found["says"])
        self.assertNotIn("run_next", reply)
        self.assertTrue(reply["then"].startswith("That’s the answer"), reply["then"])
        self.assertNotIn("to_compare_message", reply["then"])
        self.assertNotIn("direct_review", reply["then"])

    def test_readings_of_other_ads_never_push_it_down(self):
        self.whole(self.name, "ad-001", promise="same", template="same")
        self.whole(self.name, VASE, promise="same", template="same")
        reply = self.check(self.name)
        self.assertEqual(reply["different"]["like"][0]["ad"], MUG)
        self.assertEqual(
            reply["different"]["basis"], "The picture file and the words are the same."
        )
        self.assertNotIn("run_next", reply)

    def test_a_reading_of_the_same_file_says_nothing_else(self):
        self.whole(self.name, MUG, promise="same", template="different")
        found = self.different(self.name)
        self.assertEqual(found["kind"], "close_variation")
        self.assertIn("once more", found["says"])


class AfterReading(draft_case.Draft):
    def test_nobody_is_told_that_the_promise_was_not_compared(self):
        self.whole("new-001", MUG, promise="same", template="different")
        reply = self.check()
        self.assertEqual(reply["different"]["kind"], "visual_refresh")
        self.assertNotIn("The answer doesn’t cover", reply["then"])


class Waiting(draft_case.Draft):
    """Ads with labels can’t be checked if one of those waits for a yes."""

    def unsure(self, *names):
        for name in names:
            path = self.workspace / f"ads/records/{name}.json"
            record = json.loads(path.read_text("utf8"))
            for version in record["versions"]:
                for key, tag in version["vision"]["axes"].items():
                    if key != "offer_type" and tag["confidence"]:
                        tag["confidence"] = 0.6
            path.write_text(json.dumps(record), "utf8")

    def test_it_asks_for_the_yes_and_not_for_labels_that_are_there(self):
        self.unsure(MUG, BOWL)
        reply = self.check()
        self.assertTrue({"Mug", "Bowl"} & {*reply["compared"]["not_checked"]})
        self.assertNotIn("Offer to label the ads", reply["then"])
        rows = reply["ask_loaded"]
        self.assertTrue({MUG, BOWL} & {ad for row in rows for ad in row["ads"]})
        self.assertIn("ask_loaded", reply["then"])
        words = rows[0]["if_yes"].split(" --agree ")[1].split()
        with patch("src.creative_signal.ad_import.refresh", build):
            self.run_kit("save-labels", "--agree", *words)
        left = self.check()["compared"]["not_checked"]
        self.assertLess(len(left), len(reply["compared"]["not_checked"]))


class OfferOfTheDraft(draft_case.Draft):
    """Its offer can’t be compared, because the label misses something. Then say so."""

    def test_the_reply_names_what_is_missing(self):
        name = self.add(answers.pottery.EXAMPLE / "new-ads/gift.png", text="Free mug for two.")
        listed = self.check(name, "--to-label")["to_label"][0]
        labels = json.loads(json.dumps(answers.OF_GIFT))
        labels.update(segments=[dict(part=1, tags={})], code=listed["code"])
        labels["evidence"].append(
            dict(id="post", source="primary", part=None, box=None, start_ms=None, end_ms=None,
                 note="“Free mug for two.”")
        )
        labels["axes"]["offer_type"] = dict(
            value="gift", confidence=0.9, evidence_ids=["post"], offers_now="yes",
            full_sentence="Free mug", condition=None, source_kind="text", ending="complete",
            amounts=[], not_terms=[],
        )
        path = self._save("labels.json", {name: labels})
        reply = self.check(name, "--labels", path, "--assistant", "example")
        told = reply["offer_to_fix"]
        self.assertIn("whole sentence", told["why"])
        self.assertIn(f"check-ad {name} --labels FILE", told["then"])
        self.assertIn("offer_to_fix", reply["then"])


if __name__ == "__main__":
    unittest.main()
