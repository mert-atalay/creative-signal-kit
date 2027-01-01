"""Independent checks of what a result teaches the next brief. All fictional.

They were written from the specification by somebody who didn't write the code.
"""

import json
import shutil

import ads_folder as made
import test_frozen_briefs as frozen
from src.creative_signal import brief_results

WORKED = {3: 5}  # 40 results for 84.00 in the days of the plan.
MISSED = {3: 0}


class Lessons(frozen.Account):
    def measure(self, *ideas, counts=None, on=frozen.SETTLED):
        """Briefs, one new ad for each, and its saved result."""
        self.begin(*(ideas or (self.idea(1), self.idea(2))))
        counts = counts or {3: 5, 4: 0}
        self.ran(counts, on)
        for n, ad in enumerate(counts, 1):
            self.save(f"brief-{n:03d}", f"ad-{ad:03d}-v1")

    def next(self, *uses, n=7, **changes):
        """A later brief that says what it learned from."""
        given = [dict(brief=brief, why=why) for brief, why in uses]
        return self.idea(n, **dict(angle="proof", learned_from=given) | changes)

    def add(self, *uses, **changes):
        return self.case.save(self.next(*uses, **changes))["added"][0]

    def refused(self, *uses, **changes):
        before = self.saved()
        with self.assertRaises(ValueError) as caught:
            self.add(*uses, **changes)
        self.assertEqual(self.saved(), before)
        return str(caught.exception)

    def states(self):
        return {
            name: brief["tested"]["state"]
            for name, brief in self.shown().items()
            if "tested" in brief
        }

    def uses(self, name):
        return {row["brief"]: row for row in self.shown()[name]["uses"]}


class States(Lessons):
    def test_only_clear_results_can_be_used(self):
        ideas = [self.idea(n, angle=frozen.REASONS[n - 1]) for n in range(1, 6)]
        self.begin(*ideas)
        self.ran({3: 5, 4: 0, 5: 1, 6: 5})
        self.save("brief-001", "ad-003-v1")
        self.save("brief-002", "ad-004-v1")
        self.save("brief-003", "ad-005-v1")
        self.save("brief-004", "ad-006-v1")
        self.withdraw("brief-004")
        self.assertEqual(
            self.states(),
            {
                "brief-001": "worked",
                "brief-002": "missed",
                "brief-003": "unclear",
                "brief-004": "withdrawn",
                "brief-005": "waiting",
            },
        )
        self.assertEqual(
            {name: row["can_use"] for name, row in self.learned().items()},
            {
                "brief-001": True,
                "brief-002": True,
                "brief-003": False,
                "brief-004": False,
            },
        )

    def test_changed_numbers_have_to_be_checked_again(self):
        self.measure()
        self.ran({3: 6}, on=frozen.LAST_IMPORT)
        self.assertEqual(self.states()["brief-001"], "check")
        self.assertFalse(self.learned()["brief-001"]["can_use"])
        self.assertIsNone(self.shown()["brief-001"]["tested"]["observed"])
        self.save(correct=True)
        self.assertEqual(self.states()["brief-001"], "worked")

    def test_a_dropped_brief_teaches_nothing(self):
        self.measure()
        self.kit("next-briefs", "--drop", "brief-001")
        self.assertNotIn("brief-001", self.learned())
        self.assertNotIn("tested", self.shown()["brief-001"])
        self.assertIn("brief-001", self.refused(("brief-001", "It worked")))
        self.assertEqual(self.learned()["brief-002"]["against"], [])

    def test_the_card_has_what_a_person_needs_to_check_it(self):
        self.measure()
        card = self.shown()["brief-001"]["tested"]
        self.assertEqual(card["ad"], "ad-003-v1")
        self.assertEqual(card["period"], ["2026-10-17", "2026-10-24"])
        self.assertEqual(card["observed"]["results"], 40)
        self.assertEqual(card["checked"], frozen.SETTLED)
        self.ran({3: 5}, on=frozen.LAST_IMPORT)  # Read again, and nothing changed.
        card = self.shown()["brief-001"]["tested"]
        self.assertEqual((card["state"], card["checked"]), ("worked", frozen.LAST_IMPORT))


class Against(Lessons):
    def against(self, *ideas, **options):
        self.measure(*ideas, **options)
        return {name: row["against"] for name, row in self.learned().items()}

    def test_two_ends_for_one_reason_name_each_other(self):
        self.assertEqual(
            self.against(), {"brief-001": ["brief-002"], "brief-002": ["brief-001"]}
        )
        for name, other in (("brief-001", "brief-002"), ("brief-002", "brief-001")):
            self.assertEqual(self.shown()[name]["tested"]["against"], [other])

    def test_another_look_is_still_the_same_reason(self):
        other = self.idea(2, hook="question", picture_type="photo", theme="material_choices")
        self.assertEqual(self.against(self.idea(1), other)["brief-001"], ["brief-002"])

    def test_another_question_audience_or_reason_is_no_conflict(self):
        """One worked and three missed, and each of these asks or says something else."""
        found = self.against(
            self.idea(1),
            self.idea(2, question="choose_clay"),
            self.idea(3, audience=self.case.other),
            self.idea(4, angle="objection"),
            counts={3: 5, 4: 0, 5: 0, 6: 0},
        )
        self.assertEqual(self.states()["brief-004"], "missed")
        self.assertEqual(found, {f"brief-{n:03d}": [] for n in range(1, 5)})

    def test_luck_is_no_conflict(self):
        """Eight for 84.00 look dear, and by hand it can still be luck."""
        counts = {3: 5, 4: [*[1] * 8, 0, 0]}
        found = frozen.by_hand("84", 8, dict(spend="497", results=70))
        self.assertEqual(found, "inconclusive")
        self.assertEqual(
            self.against(counts=counts), {"brief-001": [], "brief-002": []}
        )

    def test_two_that_end_the_same_way_agree(self):
        self.assertEqual(
            self.against(counts={3: 5, 4: 6}), {"brief-001": [], "brief-002": []}
        )

    def test_a_withdrawn_or_changed_result_is_no_conflict(self):
        self.measure()
        self.withdraw("brief-002", "The tracking was broken")
        self.assertEqual(self.learned()["brief-001"]["against"], [])
        self.save("brief-002", "ad-004-v1", correct=True)
        self.assertEqual(self.learned()["brief-001"]["against"], ["brief-002"])
        self.ran({4: 1}, on=frozen.LAST_IMPORT)
        self.assertEqual(self.learned()["brief-001"]["against"], [])

    def test_an_old_result_counts_if_it_is_clear(self):
        """A plan from before the update can disagree with a new one."""
        self.begin(self.idea(1), self.idea(2))
        self.rewrite("brief-002", frozen.old_plan)
        self.ran({3: 5, 4: 0})
        self.save()
        self.save("brief-002", "ad-004-v1", "2026-10-17", "2026-10-26")
        self.assertEqual(self.learned()["brief-001"]["against"], ["brief-002"])


class NewBrief(Lessons):
    def test_it_keeps_which_test_it_used_and_why(self):
        self.measure(self.idea(1), counts=WORKED)
        name = self.add(("brief-001", "Showing the way in worked."))
        (use,) = self.uses(name).values()
        self.assertEqual(use["why"], "Showing the way in worked.")
        self.assertEqual((use["said"], use["still"]), ("Worked", True))
        self.assertEqual(use["ad"], "ad-003-v1")
        self.assertEqual(self.shown()["brief-001"]["tested"]["used_by"], [name])

    def test_a_missed_test_teaches_something_too(self):
        self.measure(self.idea(1), counts=MISSED)
        name = self.add(("brief-001", "This opening cost too much."))
        self.assertEqual(self.uses(name)["brief-001"]["said"], "Missed")

    def test_it_can_leave_them_out(self):
        self.measure(self.idea(1), counts=WORKED)
        name = self.case.save(self.idea(7, angle="proof"))["added"][0]
        self.assertFalse(self.shown()[name].get("uses"))

    def test_what_is_no_lesson_is_refused(self):
        ideas = [self.idea(n, angle=frozen.REASONS[n - 1]) for n in range(1, 5)]
        self.begin(*ideas)
        self.ran({3: 1, 4: 5, 5: 5})
        self.save("brief-001", "ad-003-v1")  # Not clear.
        self.save("brief-002", "ad-004-v1")
        self.withdraw("brief-002")
        self.save("brief-003", "ad-005-v1")
        self.ran({5: 6}, on=frozen.LAST_IMPORT)  # Its numbers changed.
        for name in ("brief-001", "brief-002", "brief-003", "brief-004", "brief-077"):
            with self.subTest(name=name):
                said = self.refused((name, "I like it"), angle="comparison", n=8)
                self.assertIn(name, said)

    def test_one_read_too_early_is_no_lesson_yet(self):
        self.measure(self.idea(1), counts=WORKED, on="2026-10-30")
        self.assertIn("2026-10-31", self.refused(("brief-001", "It worked")))
        self.ran(WORKED, on="2026-10-31")
        self.assertTrue(self.add(("brief-001", "It worked")))

    def test_the_same_one_twice_is_refused(self):
        self.measure(self.idea(1), counts=WORKED)
        self.assertIn("once", self.refused(("brief-001", "One"), ("brief-001", "Two")))

    def test_the_other_side_has_to_be_named(self):
        self.measure()
        self.assertIn("brief-002", self.refused(("brief-001", "It worked")))
        self.assertIn("brief-001", self.refused(("brief-002", "It missed")))
        name = self.add(("brief-001", "It worked, but brief-002 missed with a photo."))
        self.assertEqual(self.uses(name).keys(), {"brief-001"})

    def test_every_test_that_disagrees_has_to_be_named(self):
        """Naming one of two hides the other."""
        self.measure(*map(self.idea, (1, 2, 3)), counts={3: 5, 4: 0, 5: 0})
        self.assertEqual(
            self.learned()["brief-001"]["against"], ["brief-002", "brief-003"]
        )
        said = self.refused(("brief-001", "It worked, but brief-002 missed."))
        self.assertIn("brief-003", said)
        both = "It worked, but brief-002 and brief-003 missed."
        self.assertTrue(self.add(("brief-001", both)))

    def test_a_form_that_is_wrong_is_refused_with_a_sentence(self):
        self.measure(self.idea(1), counts=WORKED)
        good = dict(brief="brief-001", why="It worked")
        before = self.saved()
        for given in (
            [],
            "brief-001",
            {"brief-001": "It worked"},
            ["brief-001"],
            [dict(brief="brief-001")],
            [dict(good, why="")],
            [dict(good, why="  ")],
            [dict(good, why="One line\nand another")],
            [dict(good, why="x" * 301)],
            [dict(good, why=7)],
            [dict(good, brief=["brief-001"])],
            [dict(good, said="worked")],  # Only the kit says how it ended.
            [dict(good, brief=f"brief-{n:03d}") for n in range(1, 8)],
        ):
            with self.subTest(given=str(given)[:60]):
                with self.assertRaisesRegex(ValueError, "learned_from"):
                    self.case.save(self.idea(7, angle="proof", learned_from=given))
                self.assertEqual(self.saved(), before)

    def test_an_empty_answer_is_left_out_or_refused(self):
        """A form can come back with null for a part that nobody filled in."""
        self.measure(self.idea(1), counts=WORKED)
        try:
            name = self.case.save(self.idea(7, angle="proof", learned_from=None))
        except ValueError as refused:
            self.assertIn("learned_from", str(refused))
        else:
            self.assertFalse(self.shown()[name["added"][0]].get("uses"))


class Places(Lessons):
    """ad-001 and ad-002 ran in one place. ad-003 is for the other one."""

    two_places = True

    def setUp(self):
        super().setUp()
        self.begin(self.idea(1), self.idea(2, based_on=["ad-003"]))
        rows = [
            [*row, some]
            for n, some in ((4, 5), (5, 0))
            for row in made.days(n, 10, start=frozen.FIRST)
        ]
        ads = [self.ad(1), self.ad(2), self.ad(3, frozen.OTHER_PLACE), self.ad(4)]
        ads += [self.ad(5, frozen.OTHER_PLACE), self.ad(6) | dict(Goal="conversion")]
        self.bring(ads, rows)
        self.save("brief-001", "ad-004-v1")
        self.save("brief-002", "ad-005-v1")

    def test_a_test_from_another_market_is_refused(self):
        rows = self.learned()
        self.assertEqual(
            [rows[name]["target"]["market"] for name in sorted(rows)],
            ["harbour", frozen.OTHER_PLACE],
        )
        for name, wrong, right in (
            ("brief-001", "ad-003", "ad-001"),
            ("brief-002", "ad-001", "ad-003"),
        ):
            with self.subTest(name=name):
                said = self.refused((name, "I read it"), based_on=[wrong])
                self.assertIn(name, said)
                idea = dict(n=int(name[-1]) + 10, question="choose_clay")
                idea["angle"] = "benefit" if right == "ad-001" else "proof"
                self.assertTrue(self.add((name, "I read it"), based_on=[right], **idea))

    def test_another_goal_is_refused(self):
        said = self.refused(("brief-001", "It worked"), based_on=["ad-006"])
        self.assertIn("brief-001", said)

    def test_two_places_are_no_conflict(self):
        rows = self.learned()
        self.assertEqual(
            {name: (row["outcome"], row["against"]) for name, row in rows.items()},
            {"brief-001": ("worked", []), "brief-002": ("missed", [])},
        )


class Later(Lessons):
    """What happens to a brief once one of its reasons falls away."""

    def setUp(self):
        super().setUp()
        self.measure(self.idea(1), counts=WORKED)
        self.name = self.add(("brief-001", "It worked"))

    def use(self):
        return self.uses(self.name)["brief-001"]

    def falls_away(self, now):
        use = self.use()
        self.assertEqual((use["said"], use["still"]), ("Worked", False))
        self.assertEqual(use["now"], now)
        self.assertTrue(use["because"].strip(), "A person has to see why.")
        return use["because"]

    def test_a_withdrawn_source_says_so_with_its_reason(self):
        self.withdraw(reason="The tracking was broken")
        self.assertIn("The tracking was broken", self.falls_away("Withdrawn"))

    def test_choosing_the_brief_says_that_its_lesson_is_gone(self):
        """The assistant may only see this one reply before the person decides."""
        self.assertNotIn("lessons_changed", self.kit("next-briefs", "--choose", self.name))
        self.withdraw(reason="The tracking was broken")
        found = self.kit("next-briefs", "--choose", self.name)
        (use,) = found["lessons_changed"][self.name]
        self.assertEqual((use["now"], use["still"]), ("Withdrawn", False))
        self.assertIn("The tracking was broken", use["because"])
        self.assertIn("Ask if they still want", found["say_first"])

    def test_changed_numbers_say_so(self):
        self.ran({3: 6}, on=frozen.LAST_IMPORT)
        self.falls_away("Check again")

    def test_a_correction_from_worked_to_missed_says_so(self):
        self.ran({3: 0}, on=frozen.LAST_IMPORT)
        self.assertEqual(self.save(correct=True)["outcome"], "missed")
        self.falls_away("Missed")

    def test_a_correction_to_luck_says_so(self):
        self.ran({3: 1}, on=frozen.LAST_IMPORT)
        self.save(correct=True)
        self.falls_away("Not clear")

    def test_a_correction_with_the_same_end_still_holds(self):
        self.ran({3: 6}, on=frozen.LAST_IMPORT)
        self.save(correct=True)
        use = self.use()
        self.assertTrue(use["still"])
        self.assertIn("corrected", use["because"])

    def test_another_ad_with_the_same_end_is_not_the_same_lesson_silently(self):
        """The reason was ad-003. Now it's ad-004, so a person has to hear of it."""
        self.withdraw()
        self.ran({4: 5}, on=frozen.LAST_IMPORT)
        self.save("brief-001", "ad-004-v1", correct=True)
        self.assertTrue(self.use().get("because"))

    def test_a_dropped_source_no_longer_holds(self):
        self.kit("next-briefs", "--drop", "brief-001")
        self.assertFalse(self.use()["still"])
        self.assertTrue(self.use()["because"].strip(), "A person has to see why.")

    def test_the_saved_brief_itself_is_not_rewritten(self):
        before = self.saved()[self.name]
        self.withdraw()
        self.assertEqual(self.saved()[self.name], before)

    def test_the_assistant_does_not_read_the_old_end_as_if_it_held(self):
        """The list for the next brief names earlier briefs, and what they used."""
        self.withdraw()
        job = self.kit("next-briefs")
        (brief,) = [one for one in job["briefs"] if one["id"] == self.name]
        for use in brief.get("learned_from", ()):
            self.assertFalse(
                use.get("said", "").casefold() == "worked" and use.get("still", True),
                "It says that a withdrawn test worked.",
            )

    def test_a_history_nobody_can_read_was_not_withdrawn(self):
        """A file that was cut off says nothing about what a person decided."""
        text = self.history.read_text("utf8")
        self.history.write_text(text[: len(text) // 2], encoding="utf8")
        self.ran({5: 1}, on=frozen.LAST_IMPORT)
        self.assertEqual(self.states()["brief-001"], "unreadable")
        self.assertNotEqual(self.use().get("now"), "Withdrawn")

    def test_a_new_brief_cannot_use_it_any_more(self):
        self.withdraw()
        said = self.refused(("brief-001", "It worked"), n=8, angle="comparison")
        self.assertIn("brief-001", said)


class Page(Lessons):
    BAD = "</script><img src=x onerror=alert(1)><b>"

    def test_words_with_html_stay_words(self):
        self.measure(self.idea(1, title=self.BAD), counts=WORKED)
        name = self.add(("brief-001", "It worked " + self.BAD))
        self.withdraw(reason="Wrong ad " + self.BAD)
        raw = (self.workspace / "ads/index.html").read_text("utf8")
        self.assertNotIn("<img src=x", raw)
        self.assertNotIn("</script><", raw.split('id="data">')[1].split("</script>")[0])
        shown = self.shown()
        self.assertEqual(shown["brief-001"]["title"], self.BAD)
        self.assertIn(self.BAD, shown["brief-001"]["tested"]["why"])
        self.assertIn(self.BAD, self.uses(name)["brief-001"]["why"])


class Workspaces(Lessons):
    """Two brands on one computer. Both have a brief-001."""

    def setUp(self):
        super().setUp()
        self.measure(self.idea(1), counts=WORKED)
        self.other = Lessons()
        self.other.setUp()
        self.addCleanup(self.other.doCleanups)

    def test_a_result_teaches_only_its_own_brand(self):
        self.other.begin(self.other.idea(1))
        self.assertEqual(self.other.learned(), {})
        said = self.other.refused(("brief-001", "It worked"))
        self.assertIn("brief-001", said)
        self.assertTrue(self.learned()["brief-001"]["can_use"])

    def test_a_copied_history_is_refused(self):
        self.other.begin(self.other.idea(1))
        shutil.copyfile(self.history, self.other.history)
        for call in (
            lambda: self.other.see(),
            lambda: self.other.kit("next-briefs"),
            lambda: self.other.add(("brief-001", "It worked")),
            lambda: brief_results.withdraw(self.other.workspace, "brief-001", "Wrong"),
        ):
            with self.assertRaises(ValueError):
                call()

    def test_a_copied_plan_is_refused_in_another_brand(self):
        """Even with the plan next to it, the brand on it isn't this one."""
        self.other.begin(self.other.idea(1))
        path = self.other.workspace / "workspace.json"
        names = [path, *(self.other.workspace / n for n in ("brand.json", "brief.json"))]
        for name in ("briefs.json", "brief-results.jsonl"):
            shutil.copyfile(self.workspace / "ads" / name, self.other.workspace / "ads" / name)
        for file in names:
            data = json.loads(file.read_text("utf8"))
            if "workspace_id" in data:
                data["workspace_id"] = "another-studio"
                file.write_text(json.dumps(data), encoding="utf8")
        with self.assertRaises(ValueError):
            self.other.see()
        with self.assertRaises(ValueError):
            brief_results.withdraw(self.other.workspace, "brief-001", "Wrong")
