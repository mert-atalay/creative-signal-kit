"""Labels for loaded ads: one answer per unsure label, and a person's own vision agent.

Every provider call is faked. All names are fictional.
"""

import json
import os
from unittest import TestCase
from unittest.mock import patch

import ads_folder as made
import codes
import test_next_briefs as briefs
from src.creative_signal import gemini
from src.creative_signal.assistant_labels import _complete
from src.creative_signal.contracts import ROOT, read
from test_tag_batch import reply


class Loaded(TestCase):
    setUp = briefs.Briefs.setUp
    run_kit, confirm, page, tag = (
        getattr(briefs.Briefs, name) for name in ("run_kit", "confirm", "page", "tag")
    )

    def data(self):
        return briefs.many.Command.data(self)

    def group(self, title, name):
        page = next(p for p in self.data()["pages"] if p["title"] == title)
        return next((g["ads"] for g in page["groups"] if g["name"] == name), None)


class Unsure(Loaded):
    def test_one_answer_counts_for_every_ad_with_that_label(self):
        self.tag(sure=0.3)
        self.assertIsNone(self.group("Reasons to care", "Comparison"))
        (row,) = self.data()["check"]
        self.assertEqual(row["ads"], ["ad-001", "ad-002"])
        done = self.run_kit("save-labels", "--agree", "angle=comparison")
        self.assertEqual(done["agreed"], {"angle=comparison": ["ad-001", "ad-002"]})
        self.assertEqual(done["ask"], [])
        self.assertEqual(len(self.group("Reasons to care", "Comparison")), 2)
        self.assertEqual(self.data()["check"], [])
        # It stays when the same ads come in again.
        self.confirm()
        self.assertEqual(len(self.group("Reasons to care", "Comparison")), 2)

    def test_the_assistant_gets_one_question_per_label(self):
        job = self.run_kit("save-labels", "--with", "assistant")
        self.assertNotIn("ask", job)
        path = self.home / "labels.json"
        self.tag(sure=0.3)
        done = self.run_kit(
            "save-labels",
            "--labels",
            codes.add(self.workspace, path),
            "--assistant",
            "claude",
            "--replace",
        )
        (row,) = done["ask"]
        self.assertEqual((row["label"], row["says"]), ("Reasons to care", "Comparison"))
        self.assertIn("save-labels --agree angle=comparison", row["if_yes"])
        self.assertIn("not per ad", done["next"])

    def test_only_a_label_that_waits_can_be_confirmed(self):
        self.tag()
        with self.assertRaisesRegex(ValueError, "Nothing waits"):
            self.run_kit("save-labels", "--agree", "angle=comparison")

    def test_a_new_label_needs_a_new_answer(self):
        self.tag(sure=0.3)
        self.run_kit("save-labels", "--agree", "angle=comparison")
        labels = json.loads((self.home / "labels.json").read_text("utf8"))
        for one in labels.values():
            one["axes"]["angle"]["value"] = "benefit"
        path = self.home / "labels.json"
        path.write_text(json.dumps(labels), encoding="utf8")
        self.run_kit(
            "save-labels",
            "--labels",
            codes.add(self.workspace, path),
            "--assistant",
            "claude",
            "--replace",
        )
        self.assertIsNone(self.group("Reasons to care", "Benefit"))


class Agent(Loaded):
    """tag-batch without a batch file works on the loaded ads."""

    def setUp(self):
        briefs.Briefs.setUp(self)
        self.post = self.enterContext(patch.object(gemini, "_post"))
        self.enterContext(patch.dict(os.environ, {"GEMINI_API_KEY": "fake-token"}))

    look = dict(
        id="words", source="pixels", part=1, box=[0, 0, 1, 1], note="Two bags of clay"
    )

    def answer(self, *_, **__):
        tax = read(ROOT / "config/taxonomy.json")
        vision = _complete(
            dict(
                evidence=[self.look],
                axes=dict(
                    need=dict(
                        value="choose_clay", confidence=0.9, evidence_ids=["words"]
                    )
                ),
                segments=[dict(part=1, tags={})],
            ),
            dict(parts=[{}]),
            tax,
        )
        return reply(vision)

    def run_agent(self, *more):
        return self.run_kit("tag-batch", "--model", "gemini-test.0", *more)

    def test_the_list_comes_first_and_the_labels_land_in_my_ads(self):
        made.write(
            self.ads,
            [made.ad(1), made.ad(2), made.ad(3)],
            made.days(1) + made.days(2) + made.days(3),
        )
        self.confirm()
        self.post.side_effect = self.answer
        first = self.run_agent("--share-glossary")
        self.assertTrue(first["dry_run"])
        self.assertEqual((first["planned_calls"], first["later"]), (3, 0))
        self.post.assert_not_called()
        code = first["confirmation"]
        done = self.run_agent("--share-glossary", "--allow-upload", "--confirm", code)
        self.assertEqual(done["status"], "complete")
        self.assertEqual(self.post.call_count, 3)
        group = self.group(
            "Customer questions", "How do I choose the clay for my project?"
        )
        self.assertEqual(len(group or []), 3)
        with self.assertRaisesRegex(ValueError, "No ad can go to the agent"):
            self.run_agent()

    def test_a_paid_reply_without_the_exact_words_waits_for_a_person(self):
        """Google may charge for it, so it is saved and not refused."""
        self.look = dict(id="words", source="headline", note="This is an offer")
        self.post.side_effect = self.answer
        code = self.run_agent()["confirmation"]
        done = self.run_agent("--allow-upload", "--confirm", code)
        self.assertEqual(done["status"], "complete")
        self.assertIsNone(
            self.group("Customer questions", "How do I choose the clay for my project?")
        )
        (row,) = done["ask"]
        self.assertIn("exact words", row["why"])
        self.run_kit("save-labels", "--agree", "need=choose_clay")
        self.assertEqual(self.data()["check"], [])

    def test_changed_ads_need_a_new_list(self):
        code = self.run_agent()["confirmation"]
        made.write(self.ads, [made.ad(1, Headline="Other words"), made.ad(2)])
        self.confirm()
        with self.assertRaisesRegex(ValueError, "changed after you saw the list"):
            self.run_agent("--allow-upload", "--confirm", code)
        self.post.assert_not_called()

    def test_a_picture_without_permission_never_leaves(self):
        made.write(
            self.ads, [made.ad(1, **{"May I use the pictures": "no"}), made.ad(2)]
        )
        for name in (self.workspace / "ads/records").glob("ad-001.json"):
            record = read(name)
            record["versions"][0]["permission"] = "restricted"
            name.write_text(json.dumps(record), encoding="utf8")
        report = self.run_agent()
        self.assertEqual([r["revision_id"] for r in report["revisions"]], ["ad-002"])


del Loaded
