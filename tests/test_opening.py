"""Fictional regressions for separating first impression, full story and comparability."""

import json
from copy import deepcopy
from itertools import product
import unittest

from src.creative_signal import opening, creative_pair as cp
from src.creative_signal.contracts import ROOT
from src.creative_signal.portfolio import portfolio


class FirstImpression(unittest.TestCase):
    def setUp(self):
        self.folder = ROOT / "examples/pair"
        self.job, self.ads = cp.source(self.folder, "warm.png", "dry.png", True)
        self.reading = dict(
            code=opening.plan(self.job)["code"],
            visual="different",
            promise="different",
            left=dict(
                part=1, detail="Steam rising above the flask", gain="Tea stays warm"
            ),
            right=dict(
                part=1, detail="Flask above a dry map", gain="Stops spills in a bag"
            ),
        )

    def test_matrix_and_unresolved(self):
        expected = {
            ("similar", "similar"): "close_variation",
            ("similar", "different"): "message_variation",
            ("different", "similar"): "visual_refresh",
            ("different", "different"): "distinct_concept",
        }
        for v, p in product(("similar", "different", "unclear"), repeat=2):
            for full in ("same", "different", "unclear"):
                with self.subTest(v=v, p=p, full=full):
                    result = opening.resolve(
                        self.job,
                        dict(self.reading, visual=v, promise=p),
                        full_message=full,
                    )
                    self.assertEqual(result["overall_diversity"], expected.get((v, p)))
                    self.assertEqual(
                        result["status"],
                        "needs_evidence" if (v, p) not in expected else "assessed",
                    )
                    self.assertEqual(result["semantic_diversity"]["full_message"], full)

    def test_invalid_and_issued_by_wrong_side(self):
        for bad in (
            dict(code="wrong"),
            dict(visual="novel"),
            dict(overall_diversity="close_variation"),
            dict(left=dict(self.reading["left"], part=2)),
        ):
            with self.assertRaises(ValueError):
                opening.resolve(self.job, dict(self.reading, **bad))
        reverse, _ = cp.source(self.folder, "dry.png", "warm.png", True)
        with self.assertRaises(ValueError):
            opening.resolve(reverse, self.reading)
        legacy = opening.resolve(self.job)
        self.assertIsNone(legacy["overall_diversity"])

    def test_same_asset_cannot_be_two_openings(self):
        job = deepcopy(self.job)
        job["left"]["parts"] = deepcopy(job["right"]["parts"])
        r = dict(self.reading, code=opening.plan(job)["code"])
        self.assertEqual(opening.resolve(job, r)["status"], "needs_evidence")
        close = dict(r, promise="similar", visual="similar")
        self.assertEqual(
            opening.resolve(job, close, full_message="different")["overall_diversity"],
            "close_variation",
        )

    def test_blind_and_stale(self):
        packet = opening.plan(self.job)
        body = opening.request(self.folder, self.job, self.ads)
        self.assertEqual(
            2, len([p for p in body["contents"][0]["parts"] if "inlineData" in p])
        )
        for ad in self.ads:
            for field in ("text", "headline", "button"):
                self.assertNotIn(ad[field], json.dumps([packet, body]))
        for name in ("parts", "text", "headline"):
            job = deepcopy(self.job)
            if name == "parts":
                job["left"][name][0]["sha256"] = "0" * 64
            else:
                job["left"][name] = "new revision"
            with self.assertRaises(ValueError):
                opening.resolve(job, self.reading)
        with self.assertRaises(ValueError):
            opening.resolve(self.job, self.reading, sound="on")

    def test_missing_cue_no_invented_claim(self):
        r = dict(self.reading, right=dict(self.reading["right"], gain=None))
        self.assertIsNone(opening.resolve(self.job, r)["overall_diversity"])
        self.assertIsNone(
            opening.resolve(self.job, dict(r, visual="unclear"))["overall_diversity"]
        )

    def test_second_reader_and_flags(self):
        before = deepcopy(self.reading)
        disagree = dict(self.reading, promise="similar")
        r = opening.resolve(self.job, self.reading, second=disagree)
        self.assertEqual(r["status"], "needs_evidence")
        self.assertIsNone(r["overall_diversity"])
        self.assertEqual(self.reading, before)
        self.assertEqual(r["visual_diversity"], "different")
        for scope in ("overlap", "disjoint", "unknown"):
            r = opening.resolve(
                self.job,
                dict(self.reading, visual="similar", promise="similar"),
                scope=scope,
                warnings=["Check two published deadlines"],
                testing="headline",
            )
            self.assertEqual(r["overall_diversity"], "close_variation")
            self.assertEqual(r["test_status"], "not_isolated")
            self.assertTrue(r["quality_checks"])
            # Scope alone is insufficient when the full comparison is absent.
            self.assertIsNone(r["duplicate_alert"])

    def test_video_and_order(self):
        job = deepcopy(self.job)
        job["left"]["format"] = "video"
        job["left"]["parts"][0].update(media="video", duration_ms=1800)
        rec = dict(self.reading, code=opening.plan(job)["code"])
        with self.assertRaises(ValueError):
            opening.resolve(job, rec)
        rec["left"] = dict(rec["left"], start_ms=0, end_ms=800)
        self.assertEqual(opening.resolve(job, rec)["status"], "assessed")
        rec["left"]["start_ms"] = 400
        with self.assertRaises(ValueError):
            opening.resolve(job, rec)
        job = deepcopy(self.job)
        job["left"]["format"] = "carousel"
        job["left"]["parts"].append(job["right"]["parts"][0])
        rec = dict(self.reading, code=opening.plan(job)["code"])
        self.assertEqual(opening.resolve(job, rec)["status"], "assessed")
        with self.assertRaises(ValueError):
            opening.resolve(job, dict(rec, left=dict(rec["left"], part=2)))
        job["left"]["parts"].reverse()
        with self.assertRaises(ValueError):
            opening.resolve(job, rec)

    def test_provider_cannot_supply_classification(self):
        answer = {k: v for k, v in self.reading.items() if k != "code"}
        self.assertEqual(opening.from_provider(self.job, answer), self.reading)
        with self.assertRaises(ValueError):
            opening.from_provider(
                self.job, dict(answer, overall_diversity="message_variation")
            )

    def test_batch_no_transitive_inference(self):
        jobs = {}
        for a, b in [("a", "b"), ("a", "c"), ("b", "c")]:
            j = deepcopy(self.job)
            j["code"] += a + b
            jobs[a, b] = j
        partial = [
            dict(
                self.reading,
                code=opening.plan(jobs[p])["code"],
                promise="similar",
                visual="similar",
            )
            for p in [("a", "b"), ("b", "c")]
        ]
        v = opening.resolve_set(jobs, partial)
        self.assertEqual(v["unassessed"], 1)
        self.assertEqual(v["classes"], {"close_variation": 2})
        self.assertIsNone(v["pairs"][1]["diversity"]["overall_diversity"])
        self.assertTrue(v["unresolved_connections"])
        with self.assertRaises(ValueError):
            opening.resolve_set(jobs, partial + [partial[0]])

    def test_eligible_portfolio_bindings(self):
        read = lambda p: json.loads((ROOT / p).read_text())
        brand = read("config/brand.example.json")
        tax = read("config/taxonomy.json")
        batch = read("examples/board/batch.json")
        plan = portfolio(brand, tax, batch, opening_only=True)
        self.assertNotIn("observation", plan)
        self.assertTrue(plan["pairs"])
        select = plan["pairs"][0]
        reply = dict(
            self.reading,
            code=select["write"]["code"],
            visual="similar",
            promise="similar",
        )
        snap = portfolio(brand, tax, batch, openings=[reply])
        self.assertIn("opening_coverage", snap)
        self.assertEqual(snap["opening_coverage"]["assessed"], 1)
        self.assertEqual(snap["opening_coverage"]["classes"], {"close_variation": 1})


class OpeningCli(unittest.TestCase):
    setUp = FirstImpression.setUp

    # Exercise all core controls through the application natively.
    def test_local_reader_requires_no_network(self):
        from tools.creative_pair import review

        args = (self.folder, "warm.png", "dry.png")
        self.assertNotIn("text", review(*args, permission=True, opening_only=True))
        r = review(*args, permission=True, opening=self.reading, testing="picture")
        self.assertEqual(r["diversity"]["overall_diversity"], "distinct_concept")
        self.assertEqual(r["diversity"]["test_status"], "not_isolated")
        self.assertFalse(r["network"])
        with self.assertRaises(ValueError):
            review(*args, permission=True, opening=self.reading, allow_upload=True)
        with self.assertRaises(ValueError):
            review(*args, permission=True, opening_only=True, opening=self.reading)


class BoundReads(unittest.TestCase):
    def test_folder_blind_and_summary(self):
        from test_folder_compare import Folder

        f = Folder()
        f.setUp()
        self.addCleanup(f.doCleanups)
        f.put()
        form = f.packet("--opening-only")
        self.assertEqual(len(form["pairs"]), 3)
        self.assertNotIn("ads", form)
        rows = [first(row["write"]["code"]) for row in form["pairs"]]
        where = f.home / "views.json"
        where.write_text(json.dumps(rows))
        result = f.packet("--openings", where)
        self.assertEqual(result["opening_coverage"]["assessed"], 3)
        self.assertIn("Visual refresh", result["answer"])

    def test_workspace_rejects_replaced_bytes(self):
        from test_folder_compare import OldForm
        from src.creative_signal.pair_review import opening_history

        f = OldForm()
        f.setUp()
        self.addCleanup(f.doCleanups)
        args = ["compare-ads", "ad-001", "ad-002"]
        form = f.run_kit(*args, "--opening-only")
        where = f.home / "views.json"
        where.write_text(json.dumps(first(form["code"])))
        x = f.run_kit(*args, "--openings", where, "--remember-opening")
        self.assertTrue(x["saved"])
        self.assertFalse(x["network"])
        self.assertEqual(len(opening_history(f.workspace)), 1)
        with self.assertRaises(ValueError):
            f.run_kit("compare-ads", "ad-002", "ad-001", "--openings", where)
        self.assertEqual(opening_history(f.workspace, market="elsewhere"), [])
        self.assertEqual(opening_history(f.workspace, refs=["ad-001"]), [])
        for file in (f.workspace / "ads" / "media").glob("*"):
            if file.is_file():
                file.write_bytes(b"replaced")
        self.assertFalse(opening_history(f.workspace))


def first(code):
    return dict(
        code=code,
        promise="similar",
        visual="different",
        left=dict(part=1, detail="A cup above luggage", gain="Bring hot tea"),
        right=dict(part=1, detail="An overhead flask", gain="Take warm tea"),
    )


class HistoryConsistency(unittest.TestCase):
    def test_new_ad_replacement_and_first_impressions(self):
        import new_case
        from src.creative_signal.pair_review import opening_history

        f = new_case.Case()
        f.setUp()
        self.addCleanup(f.doCleanups)
        f.new()
        f.answer()
        args = ("compare-ads", "new-001", "ad-002")
        form = f.run_kit(*args, "--opening-only")
        v = f.home / "faces.json"
        r = first(form["code"])

        def remember(payload):
            v.write_text(json.dumps(payload))
            return f.run_kit(*args, "--openings", v, "--remember-opening")

        keep = remember(r)["diversity"]
        self.assertEqual(keep["overall_diversity"], "visual_refresh")
        self.assertEqual(remember(r)["diversity"], keep)
        self.assertEqual(len(opening_history(f.workspace)), 1)
        self.assertEqual(f.run_kit("check-ad", "new-001")["answer"], keep["title"])
        self.assertEqual(f.fresh()[0]["title"], keep["title"])
        self.assertEqual(
            f.run_kit("next-briefs")["opening_comparisons"][0]["diversity"]["summary"],
            keep["summary"],
        )
        revised = dict(r, promise="different")
        conflict = remember([dict(first=r, second=revised)])["diversity"]
        self.assertIsNone(conflict["overall_diversity"])
        self.assertEqual(f.fresh()[0]["title"], conflict["title"])
        with self.assertRaises(ValueError):
            remember(r)
        changed = new_case.scene(f.home / "another.png", "stairs")
        f.run_kit("check-ad", "new-001", changed)
        self.assertFalse(opening_history(f.workspace))
        with self.assertRaises(ValueError):
            remember(revised)


class ResolutionDetails(unittest.TestCase):
    setUp = FirstImpression.setUp

    def test_identical_video_files_and_different_intervals(self):
        j = deepcopy(self.job)
        for s in ["left", "right"]:
            j[s]["format"] = "video"
            j[s]["parts"][0].update(media="video", duration_ms=3000, sha256="2" * 64)
        read = dict(self.reading, code=opening.plan(j)["code"])
        for s, t in [("left", 1200), ("right", 2100)]:
            read[s].update(start_ms=0, end_ms=t)
        self.assertIsNone(opening.resolve(j, read)["overall_diversity"])

    def test_positive_control_without_granting_an_experiment_for_identical_or_missing_terms(
        self,
    ):
        job = deepcopy(self.job)
        job["left"]["parts"] = deepcopy(job["right"]["parts"])
        job["left"]["text"] = job["right"]["text"]
        r = dict(
            self.reading,
            code=opening.plan(job)["code"],
            visual="similar",
            promise="similar",
        )
        facts = dict.fromkeys(
            ("active", "terms", "surfaces", "audience", "placement"), True
        )
        passed = opening.resolve(
            job, r, control=facts, scope="overlap", testing="headline"
        )
        self.assertEqual(passed["overall_diversity"], "close_variation")
        self.assertEqual(passed["test_status"], "eligible")
        for missing in facts:
            c = opening.resolve(
                job,
                r,
                control=dict(facts, **{missing: None}),
                scope="overlap",
                testing="headline",
            )
            self.assertEqual(c["test_status"], "unknown")

    def test_blank_form_is_not_evidence(self):
        r = opening.plan(self.job)["write"]
        r.update(visual="different", promise="different")
        self.assertIsNone(opening.resolve(self.job, r)["overall_diversity"])


class OpeningAdvisoryGuard(unittest.TestCase):
    def setUp(self):
        import new_case

        self.case = new_case.Case()
        self.case.setUp()
        self.addCleanup(self.case.doCleanups)

    def test_exact_file_warning_and_pair_summary_survive_remembering(self):
        f = self.case
        f.new("stripes")
        f.answer()
        before = f.run_kit("check-ad", "new-001")
        old = f.fresh()[0]
        args = ("compare-ads", "new-001", "ad-002")
        j = f.run_kit(*args, "--opening-only")
        path = f.home / "open.json"
        path.write_text(json.dumps(dict(first(j["code"]), visual="similar")))
        f.run_kit(*args, "--openings", path, "--remember-opening")
        result = f.run_kit("check-ad", "new-001")
        self.assertEqual(
            result["opening_comparisons"][0]["diversity"]["overall_diversity"],
            "close_variation",
        )
        self.assertEqual(result["answer"], before["answer"])
        self.assertEqual(result["because"], before["because"])
        self.assertEqual(result["means"], before["means"])
        self.assertEqual(f.fresh()[0]["kind"], old["kind"])
        self.assertEqual(
            [p["summary"] for p in result["comparisons"]],
            [p["summary"] for p in before["comparisons"]],
        )

    def test_missing_media_near_repeat_and_test_priority_with_cached_opening(self):
        from src.creative_signal import new_ads

        f = self.case
        f.new("stripes")
        f.answer()
        desk = new_ads._Desk(f.workspace)
        result = desk.today(desk.drafts.one("new-001"))

        def decisions(r):
            return (
                new_ads.headline(r, desk),
                new_ads.means(r),
                new_ads.because(desk, r),
                new_ads._kind_of(r),
            )

        for issue in ("draft_missing", "near", "control"):
            with self.subTest(issue=issue):
                r = deepcopy(result)
                if issue == "draft_missing":
                    r["draft_missing"] = True
                    self.assertIn("Restore", new_ads.means(r))
                elif issue == "near":
                    r["main"]["looks"] = "same"
                    r["change"]["states"]["picture"] = "near"
                    self.assertEqual(new_ads._kind_of(r), "gap")
                else:
                    r.update(testing="headline", test="clean")
                    self.assertIn(
                        "test of the headline", new_ads.headline(r, desk).lower()
                    )
                baseline = decisions(r)
                r["opening_comparisons"] = [
                    dict(
                        left="new-001",
                        right="ad-002",
                        sound="muted",
                        diversity=dict(
                            title="Close variation",
                            summary="Similar",
                            next="Try another look",
                        ),
                    )
                ]
                self.assertEqual(decisions(r), baseline)


class OpeningFilesPositive(unittest.TestCase):
    def test_ordered_equal_size_files_without_full_assessment(self):
        from test_folder_compare import Folder, A, B, C
        from PIL import Image

        f = Folder()
        f.setUp()
        self.addCleanup(f.doCleanups)
        f.put(C, A, B)
        for index, name in enumerate((C, A, B)):
            Image.new("RGB", (200, 200), (index * 70, 100, 45)).save(f.folder / name)
        raw = f.packet("--opening-only")
        self.assertEqual(
            [(x["left"], x["right"]) for x in raw["pairs"]], [(C, A), (C, B), (A, B)]
        )
        answers = [
            dict(first(row["code"]), visual=look, promise=gain)
            for row, (look, gain) in zip(
                raw["pairs"],
                [
                    ("similar", "similar"),
                    ("different", "similar"),
                    ("similar", "different"),
                ],
                strict=True,
            )
        ]
        where = f.home / "faces.json"
        where.write_text(json.dumps(answers[::-1]))
        result = f.packet("--openings", where)
        self.assertEqual(
            [
                (p["left"], p["right"], p["diversity"]["overall_diversity"])
                for p in result["pairs"]
            ],
            [
                (C, A, "close_variation"),
                (C, B, "visual_refresh"),
                (A, B, "message_variation"),
            ],
        )
        self.assertIn("Full advertising copy and files", result["answer"])
        self.assertEqual(result["opening_coverage"]["assessed"], 3)
        self.assertFalse(result["saved"])
        self.assertFalse(result["network"])

    def test_public_opening_without_verified_control_cannot_be_eligible(self):
        from tools.creative_pair import review

        args = (ROOT / "examples/pair", "warm.png", "dry.png")
        v = review(*args, permission=True, opening_only=True)
        got = review(
            *args,
            permission=True,
            opening=first(v["code"]),
            testing="headline",
            scope="overlap",
        )
        self.assertIn(got["diversity"]["test_status"], ("not_isolated", "unknown"))
        with self.assertRaises(ValueError):
            review(
                *args,
                permission=True,
                opening=dict(first(v["code"]), control=True),
                testing="headline",
                scope="overlap",
            )

    def test_only_headline_changed_in_folder_still_needs_external_control_checks(self):
        from test_folder_compare import Folder, A, C
        from tools.creative_pair import review

        f = Folder()
        f.setUp()
        self.addCleanup(f.doCleanups)
        f.put(A, C)
        (f.folder / C).write_bytes((f.folder / A).read_bytes())
        args = (f.folder, A, C)
        job = review(*args, permission=True, opening_only=True)
        result = review(
            *args,
            permission=True,
            opening=dict(first(job["code"]), visual="similar"),
            testing="headline",
            scope="overlap",
        )["diversity"]
        self.assertEqual(result["changed"], ["headline"])
        self.assertEqual(result["test_status"], "unknown")
        self.assertEqual(result["overall_diversity"], "close_variation")


class ReuseBetweenSnapshots(unittest.TestCase):
    def setUp(self):
        read = lambda p: json.loads((ROOT / p).read_text())
        self.brand = read("config/brand.example.json")
        self.tax = read("config/taxonomy.json")
        self.batch = read("examples/board/batch.json")
        self.original = self.forms()
        self.readings = [first(x["code"]) for x in self.original]

    def forms(self, **kw):
        return portfolio(self.brand, self.tax, self.batch, opening_only=True, **kw)[
            "pairs"
        ]

    def apply(self, observations, **kw):
        return portfolio(self.brand, self.tax, self.batch, openings=observations, **kw)[
            "opening_coverage"
        ]

    def test_refresh_calendar_keeps_the_same_decisions(self):
        self.batch["as_of"] = "2026-05-03T12:00:00Z"
        self.batch["inventory"]["captured_at"] = "2026-05-03T11:30:00Z"
        self.assertEqual(self.forms(), self.original)
        group = self.apply(self.readings)
        self.assertEqual(group["assessed"], len(self.readings))
        self.assertEqual(group["unmatched"], 0)
        with self.assertRaises(ValueError):
            self.apply(self.readings, sound="on")

    def test_policy_and_media_order_are_material(self):
        self.brand["policy"]["recent_days"] += 1
        with self.assertRaises(ValueError):
            self.apply(self.readings)
        self.brand["policy"]["recent_days"] -= 1
        carousel = self.batch["units"][2]
        carousel["parts"].reverse()
        for n, p in enumerate(carousel["parts"], 1):
            p["part"] = n
        carousel["vision"] = None
        changed = self.apply(self.readings)
        self.assertGreater(changed["unmatched"], 0)
        self.assertTrue(
            all(
                r["diversity"]["status"] == "needs_evidence"
                for r in changed["pairs"]
                if carousel["revision_id"] in (r["left"], r["right"])
            )
        )

    def test_partial_copy_change_never_reuses_the_changed_pair(self):
        one = self.batch["units"][0]
        one["copy"]["headline"] = "A completely new line."
        one["vision"] = None
        group = self.apply(self.readings)
        stale = sum(
            one["revision_id"] in (r["left"], r["right"]) for r in self.original
        )
        self.assertEqual(group["unmatched"], stale)
        self.assertEqual(group["unassessed"], stale)
        self.assertEqual(group["read"], len(self.readings) - stale)
        self.assertIn(str(stale), group["coverage_note"])
        self.assertNotIn(self.readings[0]["code"], json.dumps(group))
        for change in (
            dict(code="made-up"),
            dict(visual="invented"),
            dict(overall_diversity="different"),
            dict(left={"part": 23}),
        ):
            with self.assertRaises(ValueError):
                self.apply([dict(self.readings[0], **change), *self.readings[1:]])

    def test_expired_inventory_remains_ineligible(self):
        self.batch["as_of"] = "2026-10-01T12:00:00Z"
        self.assertEqual(self.forms(), [])
        with self.assertRaises(ValueError):
            self.apply(self.readings)

    def test_retired_peer_is_removed_even_on_same_calendar_day(self):
        self.batch["units"][0]["status"] = "archived"
        report = self.apply(self.readings)
        self.assertEqual(report["unmatched"], 2)
        self.assertEqual(report["eligible_pairs"], len(self.readings) - 2)
        self.assertEqual(report["assessed"], report["eligible_pairs"])

    def test_same_name_changed_bytes_and_restricted_media(self):
        target = self.batch["units"][0]
        target["parts"][0]["sha256"] = "8" * 64
        target["vision"] = None
        # This example also uses the original asset in a carousel. A replacement
        # cannot take over the shared original's identifier.
        with self.assertRaisesRegex(ValueError, "File identity conflict"):
            self.apply(self.readings)
        target["parts"][0]["asset_id"] = "replaced"
        group = self.apply(self.readings)
        self.assertEqual((group["unmatched"], group["read"]), (2, 4))
        self.assertEqual(group["unassessed"], 2)
        target["checks"]["rights"] = "restricted"
        visible = self.apply(self.readings)
        self.assertEqual((visible["eligible_pairs"], visible["unmatched"]), (4, 2))
        self.assertFalse(
            any(
                target["revision_id"] in (r["left"], r["right"])
                for r in visible["pairs"]
            )
        )

    def test_swapping_left_and_right_keeps_order_bound(self):
        self.batch["units"].reverse()
        with self.assertRaises(ValueError):
            self.apply(self.readings)

    def test_partial_mode_never_reuses_malformed_second_opinion(self):
        one = self.readings[0]
        replies = [
            {"first": one, "second": dict(one, right={"part": 2})},
            *self.readings[1:],
        ]
        self.batch["units"][0]["status"] = "archived"
        with self.assertRaises(ValueError):
            self.apply(replies)
        with self.assertRaises(ValueError):
            self.apply([{"first": one, "second": None}, *self.readings[1:]])
        with self.assertRaises(ValueError):
            self.apply([*self.readings, one])
