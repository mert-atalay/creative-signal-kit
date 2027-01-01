"""Briefs for new ads: suggested from the groups, chosen by a person. All fictional."""

import json
from unittest import TestCase

import ads_folder as made
import codes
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
    evidence="own_gap",
    judge_by="click",
    if_it_fails="Keep the four cards and start with the wheel.",
)
OTHER = dict(
    angle="objection",
    title="Mess is fine",
    message="Clay washes out of what you wear.",
    show="An apron with clay on it.",
)
OLD = dict(
    need="choose_clay",
    intended_audience="first_timers",
    angle="comparison",
    visual_format="still_scene",
    asset_type="photo",
)


class Briefs(TestCase):
    run_kit, confirm, page, data = (
        getattr(many.Command, name) for name in ("run_kit", "confirm", "page", "data")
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
        self.run_kit("save-labels", "--labels", codes.add(self.workspace, path), "--assistant", "claude")

    def brief(self, **changes):
        return {**BRIEF, "audience": self.audience, "theme": self.theme, **changes}

    def save(self, *briefs):
        path = self.home / "briefs.json"
        path.write_text(json.dumps({"briefs": briefs}), encoding="utf8")
        return self.run_kit("next-briefs", "--briefs", path, "--assistant", "claude")

    def test_an_unsure_reason_does_not_make_an_idea_new(self):
        """It names the ads next to it, and nobody reads that it's a new reason."""
        self.tag(sure=0.3)
        look = dict(picture_type="photo", visual_format="still_scene", format="static")
        self.save(self.brief(question="choose_clay", angle="benefit", **look))
        (brief,) = self.data()["briefs"]
        self.assertEqual(brief["kind"], "variation")
        self.assertIn("Made-up ad 1", brief["beside"])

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

    def test_the_rules_come_first_and_all_of_it_is_in_a_file(self):
        """An assistant may only see the start of a long reply."""
        self.tag()
        job = self.run_kit("next-briefs")
        self.assertEqual(list(job)[:4], ["whole_list", "next", "write", "rules"])
        self.assertEqual(list(job)[-1], "groups")
        path = self.workspace / "ads/to-brief.json"
        self.assertIn("to-brief.json", job["whole_list"])
        saved = json.loads(path.read_text("utf8"))
        self.assertEqual(saved["groups"], job["groups"])
        self.assertFalse((self.workspace / "ads/briefs.json").exists())

    def test_all_that_is_wrong_is_said_at_once(self):
        self.tag()
        half = self.brief(judge_by="stop", evidence="own_result")
        del half["if_it_fails"]
        said = self.refused(half)
        for words in ("Add if_it_fails", "Only a video", "no ad can work well"):
            self.assertIn(words, said)

    def test_it_names_the_briefs_that_were_just_added(self):
        self.tag()
        self.save(self.brief())
        done = self.save(self.brief(**OTHER))
        self.assertIn("--choose brief-002", done["then"])

    def test_a_name_from_ads_manager_is_no_id(self):
        self.tag()
        self.assertIn(
            "such as ad-001", self.refused(self.brief(based_on=["The mug ad"]))
        )

    def test_ads_without_labels_are_named(self):
        """The kit can't see that a brief copies one of them."""
        self.tag()
        self.assertNotIn("notes", self.run_kit("next-briefs"))
        path = self.home / "my-ads"
        made.write(
            path,
            [made.ad(1), made.ad(2), made.ad(3)],
            made.days(1) + made.days(2) + made.days(3),
        )
        self.confirm()
        (note,) = self.run_kit("next-briefs")["notes"]
        self.assertIn("ad-003", note)
        self.assertIn("ad-003", self.save(self.brief())["notes"][0])

    def test_a_brief_keeps_how_many_ads_it_was_held_against(self):
        """An ad without labels may do it already. So nobody may say that no ad does."""
        self.tag()
        rows = [made.ad(1), made.ad(2), made.ad(3)]
        made.write(self.ads, rows, made.days(1) + made.days(2) + made.days(3))
        self.confirm()
        job = self.run_kit("next-briefs")
        self.assertEqual(job["looked_at"], dict(ads=3, clear=2))
        self.assertIn("Never say that no ad does something", " ".join(job["rules"]))
        self.save(self.brief())
        (brief,) = self.data()["briefs"]
        self.assertEqual(brief["looked_at"], dict(ads=3, clear=2))
        self.assertEqual(brief["names"]["evidence"], "Not seen in your ads yet")
        self.tag()  # Later labels don't change what was known then.
        (brief,) = self.data()["briefs"]
        self.assertEqual(brief["looked_at"], dict(ads=3, clear=2))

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

    def test_the_finish_line_is_set_before_the_ad_runs(self):
        self.tag()
        self.save(self.brief())
        path = self.workspace / "ads/briefs.json"
        (brief,) = json.loads(path.read_text("utf8"))["briefs"]
        self.assertEqual(brief["finish"]["measure"], "Click rate")
        self.assertIn("At least 8 days", brief["finish"]["after"])
        # Newer results change the averages, but never this line.
        made.write(
            self.ads, [made.ad(1), made.ad(2)], made.days(1, spend="99") + made.days(2)
        )
        self.confirm()
        (after,) = json.loads(path.read_text("utf8"))["briefs"]
        self.assertEqual(after["finish"], brief["finish"])
        self.assertIn(brief["finish"]["good"], self.page())

    def test_the_kit_checks_what_speaks_for_an_idea(self):
        self.tag()
        said = self.refused(self.brief(evidence="own_result", judge_by="watch"))
        self.assertIn("Choose judge_by from: stop, click, result.", said)
        self.assertIn("no ad can work well", said)
        self.assertIn("own_gap, research, competitor", said)
        self.assertIn("evidence", self.refused(self.brief(evidence="a feeling")))

    def with_results(self, *skip, multiplier=1):
        """Two ads, 14 days each. The first one costs far less per result."""
        rows = [[*row, 4] for row in made.days(1, 14)]
        rows += [[*row, 1] for row in made.days(2, 14, spend="20.00")]
        for row in rows[-7:]:
            row[2] = "30.00"  # The second one spends more in the last week.
        for row in rows:
            row[-1] *= multiplier
        rows = [row for row in rows if row[1] not in skip]
        head = (*made.RESULTS, "Results (Website leads, 7-day click)")
        made.table(self.ads / "results.csv", head, rows)
        self.confirm()

    def test_the_brief_keeps_what_works(self):
        self.with_results()
        self.tag()
        self.save(self.brief(evidence="own_result", judge_by="result"))
        path = self.workspace / "ads/briefs.json"
        (brief,) = json.loads(path.read_text("utf8"))["briefs"]
        self.assertRegex(brief["finish"]["works"], r"ad 1: USD \d\.\d\d per result\.$")
        self.assertIn(brief["finish"]["works"], self.page())

    def test_what_moved_needs_all_days(self):
        titles = lambda: [row["title"] for row in self.run_kit("next-briefs")["moved"]]
        self.with_results("2026-10-08", "2026-10-09", "2026-10-10", multiplier=10)
        self.tag()
        self.assertNotIn("The cost changed", titles())
        self.with_results(multiplier=10)
        self.assertIn("The cost changed", titles())

    def test_a_brief_from_an_older_version_stays(self):
        self.tag()
        self.save(self.brief())
        path = self.workspace / "ads/briefs.json"
        saved = json.loads(path.read_text("utf8"))
        for key in ("evidence", "judge_by", "if_it_fails", "finish"):
            del saved["briefs"][0][key]
        path.write_text(json.dumps(saved), encoding="utf8")
        done = self.run_kit("next-briefs", "--choose", "brief-001")
        self.assertEqual(done["chosen"], ["brief-001"])
        self.assertIn("The first five minutes", self.page())
        self.assertEqual(self.run_kit("next-briefs")["briefs"][0]["id"], "brief-001")

    def test_the_list_helps_to_find_good_reasons(self):
        self.tag()
        job = self.run_kit("next-briefs")
        self.assertEqual(
            list(job["choices"]["evidence"]),
            ["own_result", "own_gap", "research", "competitor"],
        )
        self.assertEqual(
            job["choices"]["judge_by"], ["stop", "click", "result"]
        )
        self.assertEqual(job["ideas"], [])
        self.assertEqual(job["weak_steps"], [])
        self.assertIn("if_it_fails", job["write"]["briefs"][0])

    def test_the_person_chooses_and_drops(self):
        self.tag()
        self.save(self.brief(), self.brief(**OTHER))
        done = self.run_kit("next-briefs", "--choose", "brief-002")
        self.assertEqual(done["chosen"], ["brief-002"])
        self.assertIn("in development", done["then"])
        done = self.run_kit("next-briefs", "--drop", "brief-001")
        self.assertEqual(
            (done["chosen"], done["dropped"]), (["brief-002"], ["brief-001"])
        )
        with self.assertRaisesRegex(ValueError, "brief-009"):
            self.run_kit("next-briefs", "--choose", "brief-009")

    def test_the_same_labels_are_named_and_block_nothing(self):
        """Two promises, or two openings to test, can have the same labels."""
        self.tag()
        same = self.brief(
            question="choose_clay",
            angle="comparison",
            visual_format="still_scene",
            picture_type="photo",
            format="static",
            hook="number",
        )
        self.save(same)
        saved = json.loads((self.workspace / "ads/briefs.json").read_text("utf8"))
        self.assertEqual(saved["briefs"][0]["kind"], "variation")
        self.assertIn("ad-001", saved["briefs"][0]["beside"])
        (self.workspace / "ads/briefs.json").unlink()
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
