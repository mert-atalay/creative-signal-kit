"""Briefs for new ads: suggested from the groups, chosen by a person. All fictional."""

import json
from unittest import TestCase

import ads_folder as made
import test_many_ads as many

BRIEF = dict(
    title="The first five minutes",
    question="first_visit",
    audience="first_timers",
    theme="studio_orientation",
    angle="how_it_works",
    hook="demonstration",
    picture_type="walkthrough",
    visual_format="step_sequence",
    format="carousel",
    message="You know what happens from the door to the wheel.",
    show="Four cards: the door, the coat hook, the apron and the wheel.",
    why="Every ad so far is about choosing clay.",
    based_on=["ad-001"],
    check=["Is there a coat hook at the door?"],
)
OLD = dict(
    need="choose_clay",
    intended_audience="first_timers",
    angle="comparison",
    visual_format="still_scene",
    asset_type="photo",
)


class Briefs(TestCase):
    run_kit, confirm, page = (
        getattr(many.Command, name) for name in ("run_kit", "confirm", "page")
    )

    def setUp(self):
        many.Command.setUp(self)
        brand = json.loads((self.workspace / "brand.json").read_text("utf8"))
        self.audience, self.theme = brand["audiences"][0], brand["themes"][0]
        self.other = brand["audiences"][1]
        made.write(self.ads, [made.ad(1), made.ad(2)], made.days(1) + made.days(2))
        self.confirm()

    def tag(self, sure=0.9, **changes):
        job = self.run_kit("save-labels", "--with", "assistant")
        axes = {**OLD, "intended_audience": self.audience, **changes}
        labels = {
            ad["ad"]: dict(
                evidence=[
                    dict(id="words", source="headline", note="The headline"),
                    dict(
                        id="look",
                        source="pixels",
                        part=1,
                        box=[0, 0, 1, 1],
                        note="The picture",
                    ),
                ],
                axes={
                    k: dict(
                        value=v,
                        confidence=sure if k == "angle" else 0.9,
                        evidence_ids=["words", "look"],
                    )
                    for k, v in axes.items()
                },
                segments=[dict(part=1, tags={})],
            )
            for ad in job["to_label"]
        }
        path = self.home / "labels.json"
        path.write_text(json.dumps(labels), encoding="utf8")
        self.run_kit("save-labels", "--labels", path, "--assistant", "claude")

    def brief(self, **changes):
        return {**BRIEF, "audience": self.audience, "theme": self.theme, **changes}

    def save(self, *briefs):
        path = self.home / "briefs.json"
        path.write_text(json.dumps({"briefs": briefs}), encoding="utf8")
        return self.run_kit("next-briefs", "--briefs", path, "--assistant", "claude")

    def test_an_unsure_reason_does_not_make_an_idea_new(self):
        self.tag(sure=0.3)
        look = dict(picture_type="photo", visual_format="still_scene", format="static")
        said = self.refused(self.brief(question="choose_clay", angle="benefit", **look))
        self.assertIn("same reason", said)

    def refused(self, *briefs):
        with self.assertRaises(ValueError) as caught:
            self.save(*briefs)
        self.assertFalse((self.workspace / "ads/briefs.json").exists())
        return str(caught.exception)

    def test_ads_need_labels_first(self):
        with self.assertRaisesRegex(ValueError, "Label your ads first"):
            self.run_kit("next-briefs")

    def test_the_list_shows_groups_and_what_has_no_ad(self):
        self.tag()
        job = self.run_kit("next-briefs")
        self.assertFalse(job["network"])
        self.assertIn("What happens when I arrive", str(job["no_ad_yet"]))
        clay = job["groups"]["Customer questions"][0]
        self.assertEqual((clay["id"], clay["ads"]), ("choose_clay", 2))
        self.assertIn("how_it_works", job["choices"]["angle"])
        self.assertNotIn("not_sorted", str(job["choices"]))
        self.assertNotIn(made.ad_id(1), json.dumps(job))
        self.assertIn("Don’t make a picture", " ".join(job["rules"]))

    def test_a_saved_brief_waits_for_the_person(self):
        self.tag()
        done = self.save(self.brief())
        self.assertEqual(done["added"], ["brief-001"])
        self.assertIn("which ones they want", done["then"])
        saved = json.loads((self.workspace / "ads/briefs.json").read_text("utf8"))
        self.assertEqual(saved["briefs"][0]["status"], "suggested")
        self.assertEqual(saved["briefs"][0]["kind"], "new_reason")
        page = self.page()
        self.assertIn("The first five minutes", page)

    def test_the_person_chooses_and_drops(self):
        self.tag()
        self.save(self.brief(), self.brief(angle="objection", title="Mess is fine"))
        done = self.run_kit("next-briefs", "--choose", "brief-002")
        self.assertEqual(done["chosen"], ["brief-002"])
        self.assertIn("in development", done["then"])
        done = self.run_kit("next-briefs", "--drop", "brief-001")
        self.assertEqual(
            (done["chosen"], done["dropped"]), (["brief-002"], ["brief-001"])
        )
        with self.assertRaisesRegex(ValueError, "brief-009"):
            self.run_kit("next-briefs", "--choose", "brief-009")

    def test_the_same_reason_in_the_same_look_is_no_new_idea(self):
        self.tag()
        same = self.brief(
            question="choose_clay",
            angle="comparison",
            visual_format="still_scene",
            picture_type="photo",
            format="static",
            hook="number",
        )
        said = self.refused(same)
        self.assertIn("ad-001", said)
        self.assertIn("same reason", said)
        # Shown in another way it's a new look for a reason that ran before.
        self.save({**same, "picture_type": "product_demo", "format": "video"})
        saved = json.loads((self.workspace / "ads/briefs.json").read_text("utf8"))
        self.assertEqual(saved["briefs"][0]["kind"], "new_look")

    def test_two_briefs_with_one_idea_are_refused(self):
        self.tag()
        said = self.refused(self.brief(), self.brief(title="Again", hook="question"))
        self.assertIn("Brief 2", said)
        self.assertIn("Brief 1", said)

    def test_a_dropped_brief_does_not_block_the_idea(self):
        self.tag()
        self.save(self.brief())
        with self.assertRaisesRegex(ValueError, "brief-001"):
            self.save(self.brief(title="Once more"))
        self.run_kit("next-briefs", "--drop", "brief-001")
        self.assertEqual(self.save(self.brief())["added"], ["brief-002"])

    def test_wrong_answers_are_named_and_nothing_is_saved(self):
        self.tag()
        for change, words in (
            (dict(question="nope"), "question"),
            (dict(based_on=["ad-077"]), "ad-077"),
            (dict(message=""), "message"),
            (dict(extra="x"), "extra"),
            (dict(check="yes"), "check"),
            (dict(title="x" * 200), "title"),
        ):
            with self.subTest(change):
                self.assertIn(words, self.refused(self.brief(**change)))

    def test_words_the_brand_forbids_are_refused(self):
        self.tag()
        path = self.workspace / "brand.json"
        brand = json.loads(path.read_text("utf8"))
        brand["forbidden_terms"] = ["guaranteed"]
        path.write_text(json.dumps(brand), encoding="utf8")
        self.assertIn("guaranteed", self.refused(self.brief(message="Guaranteed fun.")))

    def test_an_edit_of_the_ads_keeps_the_briefs(self):
        self.tag()
        self.save(self.brief())
        made.write(self.ads, [made.ad(1), made.ad(2), made.ad(3)])
        self.confirm()
        self.assertIn("The first five minutes", self.page())
