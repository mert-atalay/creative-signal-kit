import json
import tempfile
from pathlib import Path
from unittest import TestCase

from examples.benchmark.build import build
from src.creative_signal.benchmark import (
    _geometry,
    _prediction,
    _references,
    benchmark,
    digest,
    validate_plan,
)
from src.creative_signal.contracts import ROOT, read


class BenchmarkTests(TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "bench"
        build(self.folder)
        self.path = self.folder / "manifest.json"
        self.plan = read(self.path)

    def save(self, name, data):
        (self.folder / name).write_text(json.dumps(data), encoding="utf8")

    def score(self):
        self.save("manifest.json", self.plan)
        return benchmark(self.path)

    def test_demo_distinguishes_stability_accuracy_and_coverage(self):
        result = self.score()
        self.assertEqual(json.loads(json.dumps(result, allow_nan=False)), result)
        self.assertEqual(result["measured"]["geometry.text_area"]["measured"], 3)
        self.assertIsNone(result["methods"]["toy-a"]["cost"])
        a = result["methods"]["toy-a"]["fields"]
        self.assertNotIn("frames.style", a)
        cta = a["frames.visible_cta"]["static"]
        self.assertEqual(cta["disagreement"], 1 / 3)
        self.assertEqual(cta["gates"]["stability"], "below")
        self.assertEqual(cta["gates"]["min_families"], "pending")
        second = cta["runs"][1]
        self.assertEqual(second["accuracy"], 2 / 3)
        self.assertEqual(second["confusion"]["text"]["absent"], 1)
        self.assertIsNone(second["supported_accuracy"])
        b = result["methods"]["toy-b"]["fields"]["axes.angle"]["static"]
        self.assertEqual(b["stability"], 1)
        self.assertEqual(b["runs"][0]["coverage"], 0.5)
        self.assertEqual(b["runs"][0]["abstention"], 1)
        self.assertIsNone(b["runs"][0]["justified_abstention"])

    def test_answers_the_kit_would_not_use_do_not_meet_coverage(self):
        """Raw labels can be there and still be too unsure for every page of the kit."""
        gates = "criteria.json"
        criteria = read(self.folder / gates)
        criteria["gates"]["coverage"] = 0.5
        self.save(gates, criteria)
        for n in (1, 2, 3):
            data = read(self.folder / f"toy-a-{n}.json")
            for unit in data["units"][:2]:
                unit["vision"]["axes"]["angle"]["confidence"] = 0.1
            self.save(f"toy-a-{n}.json", data)
        report = self.score()["methods"]["toy-a"]["fields"]["axes.angle"]["static"]
        for run in report["runs"]:
            self.assertEqual((run["coverage"], run["usable_coverage"]), (1, 0))
            self.assertEqual((run["answerable"], run["usable"]), (2, 0))
            self.assertIsNone(run["usable_accuracy"])
            self.assertIsNone(run["supported_accuracy"])
        self.assertEqual(report["gates"]["coverage"], "below")

    def test_the_same_answer_can_be_usable_only_sometimes(self):
        data = read(self.folder / "toy-a-2.json")
        for unit in data["units"][:2]:
            unit["vision"]["axes"]["angle"]["confidence"] = 0.1
        before = self.score()["methods"]["toy-a"]["fields"]["axes.angle"]["static"]
        self.save("toy-a-2.json", data)
        report = self.score()["methods"]["toy-a"]["fields"]["axes.angle"]["static"]
        self.assertEqual(report["stability"], before["stability"])
        self.assertEqual(before["usable_stability"], before["stability"])
        self.assertLess(report["usable_stability"], report["stability"])
        self.assertEqual([r["usable"] for r in report["runs"]], [2, 0, 2])

    def test_missing_malformed_and_failed_trials(self):
        (self.folder / "toy-a-1.json").unlink()
        (self.folder / "toy-a-2.json").write_text("{broken")
        data = read(self.folder / "toy-a-3.json")
        data["units"][0]["vision"] = None
        data["units"][1]["vision"]["axes"]["angle"]["evidence_ids"] = ["invented"]
        self.save("toy-a-3.json", data)
        report = self.score()["methods"]["toy-a"]["fields"]["axes.angle"]["static"]
        first, second, third = report["runs"]
        self.assertEqual(first["missing"], 3)
        self.assertEqual(first["abstention"], 0)
        self.assertEqual(second["malformed"], 3)
        self.assertEqual((third["missing"], third["malformed"]), (1, 1))
        self.assertIsNone(third["accuracy"])
        self.assertEqual(third["coverage"], 0)
        self.assertEqual(report["incomplete"], 3)
        self.assertEqual(report["stability"], 0)

    def test_bound_evidence_review_and_mismatched_receipt(self):
        method = self.plan["methods"]["toy-a"]
        method["reviews"] = "decisions.json"
        rows = []
        for trial, path in enumerate(method["runs"], 1):
            for i, unit in enumerate(read(self.folder / path)["units"]):
                rows.append(
                    dict(
                        trial=trial,
                        revision_id=unit["revision_id"],
                        field="axes.angle",
                        vision_digest=digest(unit["vision"]),
                        supported=i != 0,
                    )
                )
        self.save("decisions.json", rows)
        field = self.score()["methods"]["toy-a"]["fields"]["axes.angle"]["static"]
        self.assertEqual(field["runs"][0]["supported_accuracy"], 0.5)
        self.assertEqual(field["gates"]["justified_abstention"], "met")
        self.assertEqual(field["gates"]["supported_accuracy"], "below")
        rows[0]["vision_digest"] = "0" * 64
        self.save("decisions.json", rows)
        with self.assertRaisesRegex(ValueError, "Evidence review"):
            self.score()

    def test_inapplicable_requires_deliberate_skip(self):
        labels = read(self.folder / "labels.json")
        labels[0]["state"] = "inapplicable"
        del labels[0]["value"]
        self.save("labels.json", labels)
        data = read(self.folder / "toy-a-1.json")
        data["units"][0]["vision"]["axes"]["angle"] = dict(
            value="inapplicable", confidence=None, evidence_ids=[]
        )
        self.save("toy-a-1.json", data)
        field = self.score()["methods"]["toy-a"]["fields"]["axes.angle"]["static"]
        self.assertEqual([r["correct_skip"] for r in field["runs"]], [1, 0, 0])
        self.assertEqual(field["gates"]["correct_skip"], "below")

    def test_reject_replay_changed_inputs_and_recipe(self):
        data = read(self.folder / "toy-a-2.json")
        unit = data["units"][0]
        unit["vision"]["observed_at"] = "2026-04-02T10:00:01.000Z"
        self.save("toy-a-2.json", data)
        with self.assertRaisesRegex(ValueError, "Repeated observation"):
            self.score()
        unit["vision"]["model_ref"] = "another"
        self.save("toy-a-2.json", data)
        with self.assertRaisesRegex(ValueError, "recipe changed"):
            self.score()
        unit["copy"]["headline"] = "New headline"
        self.save("toy-a-2.json", data)
        with self.assertRaisesRegex(ValueError, "input changed"):
            self.score()

    def test_comparison_controls_cost_and_run_count(self):
        b = self.plan["methods"]["toy-b"]
        b["recipe"]["prompt_digest"] = "f" * 64
        with self.assertRaisesRegex(ValueError, "controls"):
            self.score()
        self.plan["comparison"] = "prompt"
        with self.assertRaisesRegex(ValueError, "controls"):
            self.score()
        self.plan["methods"].pop("toy-a")
        b["cost"] = {"currency": "EUR", "total": 0.01}
        self.assertEqual(self.score()["methods"]["toy-b"]["cost"], b["cost"])
        b["runs"].pop()
        with self.assertRaisesRegex(ValueError, "three"):
            self.score()

    def test_prompt_comparison_uses_one_model_and_distinct_prompts(self):
        self.plan["comparison"] = "prompt"
        b = self.plan["methods"]["toy-b"]
        b["recipe"].update(model_ref="toy-a", prompt_version="toy-v2")
        with self.assertRaisesRegex(ValueError, "Repeated benchmark candidate"):
            self.score()
        b["recipe"]["prompt_digest"] = "b" * 64
        for path in b["runs"]:
            run = read(self.folder / path)
            for unit in run["units"]:
                unit["vision"].update(model_ref="toy-a", prompt_version="toy-v2")
            self.save(path, run)
        result = self.score()
        self.assertEqual(result["comparison"], "prompt")
        a, b = result["methods"].values()
        self.assertNotEqual(a["recipe_digest"], b["recipe_digest"])

    def test_family_leakage_and_incomplete_labels(self):
        batch = read(self.folder / "batch.json")
        self.plan["cases"][1]["split"] = "test"
        self.plan["cases"][1]["family"] = "another-family"
        batch["units"][1]["parts"][0]["sha256"] = batch["units"][0]["parts"][0][
            "sha256"
        ]
        with self.assertRaisesRegex(ValueError, "Family leakage"):
            validate_plan(
                self.plan,
                batch,
                read(self.folder / "brand.json"),
                read(self.folder / "taxonomy.json"),
            )
        self.plan["cases"][1]["split"] = "development"
        self.save("labels.json", read(self.folder / "labels.json")[:-1])
        with self.assertRaisesRegex(ValueError, "Supply labels"):
            self.score()

    def test_video_and_card_references_require_exact_alignment(self):
        demo = read(ROOT / "examples/driftloom.json")
        units = {u["revision_id"]: u for u in demo["units"] if u["format"] != "static"}
        rows = [dict(revision_id="sequence", part=n) for n in (1, 2)]
        rows.append(dict(revision_id="local-video", part=1, start_ms=0, end_ms=2000))
        labels = _references(
            [
                dict(**r, field="frames.brand_mark", state="answerable", value="clear")
                for r in rows
            ],
            units,
            {"frames.brand_mark": ["clear"]},
        )
        runs = {k: u["vision"] for k, u in units.items()}
        self.assertEqual([_prediction(runs, key) for key in labels], ["clear"] * 3)
        runs["local-video"]["segments"][0]["end_ms"] -= 1
        self.assertEqual(_prediction(runs, list(labels)[-1]), "<missing>")

    def test_overlap_area_and_unverified_boxes(self):
        def box(x, source="layer"):
            return dict(kind="copy", source=source, box=[x, 0, x + 0.5, 1])

        parts = [
            dict(media="image", regions=r)
            for r in [[box(0), box(0.25)], [box(0, "model")], []]
        ]
        geometry = _geometry({"test": dict(parts=parts)})
        self.assertEqual(geometry["mean_area_fraction"], 0.75)
        self.assertEqual(geometry["missing"], 2)
