"""Fictional product comparisons where no automatic suppression is warranted."""

from copy import deepcopy
import unittest

from src.creative_signal import creative_pair, opening, vision_audit
from src.creative_signal.contracts import ROOT
from test_offer_evidence import EVERY, tag, tagged


class Comparable(unittest.TestCase):
    def setUp(self):
        self.folder = ROOT / "examples/pair"
        self.job, self.rows = creative_pair.source(
            self.folder, "warm.png", "dry.png", True
        )
        self.first = dict(
            code=opening.plan(self.job)["code"],
            visual="similar",
            promise="similar",
            left=dict(part=1, detail="An upright bottle", gain="Less waste"),
            right=dict(part=1, detail="A reusable bottle", gain="Cut waste"),
        )

    def test_overlap_is_necessary_but_not_sufficient(self):
        for scope in ("unknown", "disjoint", "overlap"):
            for claim in ("same", "different", "unclear", "different_emphasis"):
                with self.subTest(scope=scope, claim=claim):
                    answer = opening.resolve(
                        self.job, self.first, full_message=claim, scope=scope
                    )
                    self.assertEqual(answer["overall_diversity"], "close_variation")
                    self.assertIs(
                        answer["duplicate_alert"],
                        True if scope == "overlap" and claim == "same" else None,
                    )

    def test_deliberate_test_or_unresolved_warning_gets_no_flag(self):
        for extra in (
            dict(warnings=["Confirm later terms."]),
            dict(testing="headline"),
        ):
            self.assertIsNone(
                opening.resolve(
                    self.job, self.first, full_message="same", scope="overlap", **extra
                )["duplicate_alert"]
            )

    def test_both_readers_must_have_evidence(self):
        for cue, axis, key, other in (
            ("gain", "promise", "semantic_diversity", "visual_diversity"),
            ("detail", "visual", "visual_diversity", "semantic_diversity"),
        ):
            for mutation in ("unclear", "missing", "placeholder"):
                two = deepcopy(self.first)
                if mutation == "unclear":
                    two[axis] = "unclear"
                else:
                    two["right"][cue] = (
                        None
                        if mutation == "missing"
                        else opening.plan(self.job)["write"]["right"][cue]
                    )
                for a, b in ((self.first, two), (two, self.first)):
                    with self.subTest(axis=axis, mutation=mutation):
                        answer = opening.resolve(
                            self.job, a, second=b, full_message="same", scope="overlap"
                        )
                        self.assertIsNone(answer["overall_diversity"])
                        self.assertIsNone(answer["duplicate_alert"])
                        self.assertEqual(
                            answer["semantic_diversity"]["opening_promise"],
                            "unclear" if cue == "gain" else "similar",
                        )
                        self.assertEqual(
                            answer["visual_diversity"],
                            "unclear" if cue == "detail" else "similar",
                        )

    def test_cannot_call_a_still_a_whole_sequence(self):
        for mismatch in ("job", "rows", "both"):
            j = deepcopy(self.job)
            r = deepcopy(self.rows)
            if mismatch != "rows":
                j["right"]["parts"].append(deepcopy(j["left"]["parts"][0]))
                j["right"]["format"] = "carousel"
            if mismatch != "job":
                r[1]["parts"].append(deepcopy(r[0]["parts"][0]))
            with self.subTest(corrupt=mismatch), self.assertRaises(ValueError):
                creative_pair.request(self.folder, j, r, "gemini", None)

    def test_only_the_first_frame_may_drive_opening_but_never_duplicate(self):
        multi = deepcopy(self.job)
        multi["left"]["parts"].append(deepcopy(multi["right"]["parts"][0]))
        multi["left"]["format"] = "carousel"
        view = dict(self.first, code=opening.plan(multi)["code"])
        d = opening.resolve(multi, view, scope="overlap", full_message="same")
        self.assertIsNone(d["duplicate_alert"])
        self.assertEqual(d["overall_diversity"], "close_variation")
        self.assertTrue(d["quality_checks"])


class Evidence(unittest.TestCase):
    def test_evergreen_needs_a_whole_read_on_any_route(self):
        for route in ("assistant", "gemini"):
            unit = tagged(
                route, tag(), others={"seasonality": tag("evergreen", 0.95, *EVERY)}
            )
            before = deepcopy(unit)
            self.assertEqual(
                vision_audit.audit_unit(unit, 0.8)["eligible_axes"]["seasonality"],
                "evergreen",
            )
            for source in ("human", "legacy"):
                item = deepcopy(unit)
                if source == "legacy":
                    item["vision"]["prompt_version"] = "evidence-v8"
                else:
                    item["vision"]["source"] = "human"
                item["vision"].pop("inspection", None)
                with self.subTest(source=source, route=route):
                    result = vision_audit.audit_unit(item, 0.8)
                    self.assertNotIn("seasonality", result["eligible_axes"])
                    self.assertEqual(
                        result["axis_issues"]["seasonality"], "incomplete_review"
                    )
                    self.assertIn(
                        "the picture", result["unchecked_sources"]["seasonality"]
                    )
            self.assertEqual(unit, before)

    def test_a_skipped_occasion_cannot_establish_evergreen(self):
        unit = tagged(
            "assistant", tag(), others={"seasonality": tag("evergreen", 0.95, *EVERY)}
        )
        unit["copy"]["primary"] = (
            "Buy a reusable flask this Christmas for your next trip."
        )
        note = next(x for x in unit["vision"]["evidence"] if x["id"] == "body")
        note["note"] = "“Buy a reusable flask … for your next trip.”"
        for prompt in ("assistant-v8", "evidence-v8"):
            unit["vision"]["prompt_version"] = prompt
            with self.subTest(prompt=prompt):
                result = vision_audit.audit_unit(unit, 0.8)
                self.assertNotIn("seasonality", result["eligible_axes"])
                self.assertIn(
                    "the post text", result["unchecked_sources"]["seasonality"]
                )
