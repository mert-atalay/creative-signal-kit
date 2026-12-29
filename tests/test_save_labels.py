"""An assistant labels several ads and the kit saves them. The ads are fictional."""

import io
import json
import shlex
from contextlib import redirect_stderr, redirect_stdout
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import kit
from full_reading import looked_at
from src.creative_signal.assistant_labels import code_of, job, save_labels
from src.creative_signal.board import snapshot
from src.creative_signal.contracts import ROOT, read, schemas, vocab
from src.creative_signal.provider import instructions
from src.creative_signal.review import validate_inventory

ART = sorted((ROOT / "examples/board/art").glob("*.webp"))
FILES = {sha256(path.read_bytes()).hexdigest(): path for path in ART}
SECRET = "Bearer sensitive-input"


def said(tags):
    """An assistant leaves out what it can't tell."""
    return {k: t for k, t in tags.items() if t["value"] != "unclear"}


def written(unit):
    """The short form of one ad's labels, as the kit asks for them."""
    vision = unit["vision"]
    return dict(
        code=code_of(unit),
        evidence=[
            {k: v for k, v in e.items() if v is not None} for e in vision["evidence"]
        ],
        axes=said(vision["axes"]),
        inspection=vision["inspection"],
        segments=[
            dict(part=s["part"], tags=said(s["tags"])) for s in vision["segments"]
        ],
    )


class SaveLabels(TestCase):
    def setUp(self):
        self.brand = read(ROOT / "config/brand.example.json")
        self.tax = read(ROOT / "config/taxonomy.json")
        self.batch = read(ROOT / "examples/board/batch.json")
        self.units = {u["revision_id"]: u for u in self.batch["units"]}
        self.seen = {name: u["vision"] for name, u in self.units.items()}
        self.labels = {name: written(u) for name, u in self.units.items()}
        for unit in self.units.values():
            unit["vision"] = None

    def save(self, labels=None, **options):
        files = [self.labels if labels is None else labels]
        media = options.pop("media", ART)
        who = options.pop("assistant", "claude")
        return save_labels(
            self.brand, self.tax, self.batch, media, files, who, **options
        )

    def problem(self, labels=None, **options):
        before = deepcopy(self.batch)
        with self.assertRaises(ValueError) as caught:
            self.save(labels, **options)
        self.assertEqual(self.batch, before)
        text = str(caught.exception)
        self.assertNotIn("sensitive", text)
        first, *rest = text.splitlines()
        self.assertEqual(first, "Nothing was saved. Fix this and run it again:")
        return rest

    def test_the_job_gives_the_files_the_words_and_the_choices(self):
        result = job(self.brand, self.tax, self.batch, ART)
        self.assertEqual((result["ads"], result["labelled"]), (6, 0))
        self.assertEqual([ad["ad"] for ad in result["to_label"]], list(self.units))
        for ad in result["to_label"]:
            unit = self.units[ad["ad"]]
            self.assertEqual(
                ad["files"], [str(FILES[p["sha256"]]) for p in unit["parts"]]
            )
            for field in ("headline", "primary", "cta"):
                self.assertEqual(ad[field], unit["copy"][field])
        self.assertEqual(result["choices"], vocab(self.brand, self.tax))
        self.assertEqual(result["names"]["need"], self.brand["needs"])
        self.assertEqual(
            set(result["guide"]["axes"]["angle"]["values"]),
            set(self.tax["axes"]["angle"]),
        )
        self.assertFalse(result["saved"] or result["network"])

    def test_the_job_explains_every_place_a_label_can_point_to(self):
        result = job(self.brand, self.tax, self.batch, ART)
        item = schemas(self.brand, self.tax)["vision"]["properties"]["evidence"][
            "items"
        ]
        # The job leaves out the address an ad leads to, so no label can rest on it.
        allowed = set(item["properties"]["source"]["enum"]) - {"destination"}
        self.assertEqual(set(result["sources"]), allowed)
        self.assertIn("cta", result["sources"]["platform_cta"])
        shown = {e["source"] for e in result["write"]["name of the ad"]["evidence"]}
        self.assertLessEqual(shown, allowed)

    def test_the_job_says_what_to_do_with_what_you_cannot_tell(self):
        steps = job(self.brand, self.tax, self.batch, ART)["next"]
        self.assertIn(
            "Leave out what nothing in the ad points to, and what doesn't apply. It is"
            " saved as unclear.",
            steps,
        )
        # A guess with an honest number reaches a person. An empty label doesn't.
        self.assertIn("give your best answer with an honest confidence", steps)
        self.assertIn("Under 80% it stays out of that group", steps)
        self.assertIn("never by how someone looks", steps)

    def test_the_job_never_shows_what_could_sway_a_label(self):
        text = json.dumps(job(self.brand, self.tax, self.batch, ART)["to_label"])
        for unit in self.units.values():
            self.assertNotIn(unit["intent"]["hypothesis"], text)
        for word in ("intent", "hypothesis", "last_delivery", "status", "concept"):
            self.assertNotIn(word, text)

    def test_the_job_says_why_an_ad_is_left_out(self):
        self.units["bike"]["vision"] = self.seen["bike"]
        self.units["pack"]["checks"]["rights"] = "restricted"
        self.units["detail"]["checks"]["rights"] = "unknown"
        gone = self.units["field"]["parts"][0]["sha256"]
        media = [path for path in ART if path != FILES[gone]]
        result = job(self.brand, self.tax, self.batch, media)
        self.assertEqual(
            {ad["ad"]: ad["rights"] for ad in result["to_label"]},
            {"pull": "documented", "detail": "unknown"},
        )
        self.assertEqual(
            result["left_out"],
            {
                "field": "The file for part 1 isn't in --media. It has to be the exact"
                " file in this batch.",
                "bike": "It has labels already. Add --replace to write new ones.",
                "pack": "Its rights are restricted. Don't open its files.",
                "studio": "The file for part 2 isn't in --media. It has to be the exact"
                " file in this batch.",
            },
        )
        self.assertEqual(result["labelled"], 1)
        self.assertIn("rights are unknown", result["next"])
        again = job(self.brand, self.tax, self.batch, media, replace=True)
        self.assertIn("bike", [ad["ad"] for ad in again["to_label"]])

    def test_every_ad_is_saved_with_the_assistant_as_the_source(self):
        before = deepcopy(self.batch)
        batch, report = self.save()
        self.assertEqual(self.batch, before)
        validate_inventory(self.brand, self.tax, batch)
        self.assertEqual((report["ads"], report["labelled"]), (6, 6))
        self.assertEqual(report["added"], list(self.units))
        self.assertTrue(report["saved"])
        for unit in batch["units"]:
            vision, seen = unit["vision"], self.seen[unit["revision_id"]]
            self.assertEqual(vision["source"], "model")
            self.assertEqual(vision["model_ref"], "assistant-claude")
            self.assertEqual(vision["prompt_version"], "assistant-v8")
            self.assertEqual(vision["taxonomy_version"], self.tax["version"])
            for part in ("evidence", "axes", "segments"):
                self.assertEqual(vision[part], seen[part])

    def test_a_field_left_out_counts_as_unclear(self):
        self.labels = {"field": self.labels["field"]}
        self.labels["field"]["axes"] = {"angle": self.labels["field"]["axes"]["angle"]}
        self.labels["field"]["segments"] = [{"tags": {}}]
        batch, report = self.save()
        vision = batch["units"][0]["vision"]
        blank = dict(value="unclear", confidence=None, evidence_ids=[])
        for name, tag in vision["axes"].items():
            if name != "angle":
                self.assertEqual(tag, blank)
        self.assertEqual(set(vision["axes"]), set(self.tax["axes"]))
        self.assertEqual(
            vision["segments"],
            [
                dict(
                    part=1,
                    start_ms=None,
                    end_ms=None,
                    tags=dict.fromkeys(self.tax["frames"], blank),
                )
            ],
        )
        self.assertEqual((report["ads"], report["labelled"]), (6, 1))
        self.assertEqual(report["without_labels"], list(self.units)[1:])

    def test_one_picture_needs_no_part_number(self):
        for row in self.labels["field"]["evidence"]:
            row.pop("part", None)
        self.labels["field"]["segments"][0].pop("part")
        batch, _ = self.save()
        self.assertEqual(
            batch["units"][0]["vision"]["evidence"], self.seen["field"]["evidence"]
        )

    def test_labels_the_kit_will_not_use_are_reported_with_the_reason(self):
        self.labels["field"]["axes"]["angle"]["confidence"] = 0.4
        subject = self.labels["bike"]["segments"][0]["tags"]["subject"]
        subject["confidence"] = 0.4
        _, report = self.save()
        self.assertEqual(report["held_back"]["field"]["angle"], "low confidence")
        self.assertEqual(
            report["held_back"]["bike"]["part 1, subject"], "low confidence"
        )

    def test_every_problem_is_listed_at_once_with_its_place(self):
        self.labels["field"]["axes"]["angel"] = SECRET
        self.labels["field"]["axes"]["angle"]["value"] = SECRET
        self.labels["bike"]["axes"]["angle"]["evidence_ids"] = []
        del self.labels["pull"]["segments"][1]
        self.labels["pack"]["evidence"][0] = dict(
            self.labels["pack"]["evidence"][0], source="pixels"
        )
        self.labels["pack"]["evidence"][0].pop("part", None)
        self.labels[SECRET] = self.labels["detail"]
        lines = self.problem()
        self.assertEqual(len(lines), 6)
        self.assertRegex(
            lines[0], r"^- field: axes, angle, value isn't one of the choices: "
        )
        self.assertRegex(lines[1], r"^- field: axes has 1 field that doesn't belong\.")
        self.assertEqual(
            lines[2:],
            [
                "- bike: axes, angle: give evidence_ids and confidence, or use unclear.",
                "- pull: segments: every picture or clip needs an entry.",
                "- pack: evidence 1: pixels needs a part number.",
                "- Entry 7: no ad in this batch has that name.",
            ],
        )

    def test_a_problem_is_told_once(self):
        """A missing field fails the schema once for each name. Copies hid the rest."""
        said = [{"source": "headline"}, {"source": "pixels"}, {"id": "x"}]
        code = code_of(self.units["field"])
        labels = dict(code=code, evidence=said, axes={}, segments=[{}])
        self.assertEqual(
            self.problem({"field": labels}),
            [
                "- field: evidence 1: id and note are missing.",
                "- field: evidence 2: id and note are missing.",
                "- field: evidence 3: source and note are missing.",
                "- field: segments 1: tags is missing.",
            ],
        )

    def test_the_level_of_the_brand_decides_what_is_held_back(self):
        for tag in self.labels["field"]["axes"].values():
            tag["confidence"] = 0.7
        # Isolate the brand confidence floor. Both absence claims need full coverage.
        copy = self.units["field"]["copy"]
        rows = [
            dict(id=f"all-{source}", source=source, note=f"“{copy[key]}”")
            for source, key in (
                ("headline", "headline"),
                ("primary", "primary"),
                ("platform_cta", "cta"),
            )
        ]
        rows.append(dict(id="all-pixels", source="pixels", note="The whole picture"))
        self.labels["field"]["evidence"] += rows
        for axis in ("offer_type", "seasonality"):
            self.labels["field"]["axes"][axis]["evidence_ids"] = [
                row["id"] for row in rows
            ]
        self.labels["field"]["inspection"] = looked_at(self.units["field"]["parts"])
        labels = {"field": self.labels["field"]}
        for level, held in ((0.6, False), (0.8, True)):
            self.brand["policy"]["minimum_confidence"] = level
            with self.subTest(level=level):
                self.assertEqual("field" in self.save(labels)[1]["held_back"], held)

    def test_labels_can_follow_right_after_another_command(self):
        """verify-inventory writes parts of a second, the clock here whole ones."""
        moment = datetime.now(timezone.utc) - timedelta(seconds=2)
        moment = moment.replace(microsecond=700_000)
        whole = moment.isoformat(timespec="seconds").replace("+00:00", "Z")
        self.batch["as_of"] = moment.isoformat().replace("+00:00", "Z")
        with patch("src.creative_signal.assistant_labels.now", return_value=whole):
            batch, _ = self.save()
        self.assertEqual(batch["as_of"], self.batch["as_of"])
        self.batch["as_of"] = "2999-01-01T00:00:00Z"
        with self.assertRaisesRegex(ValueError, "This batch is dated in the future."):
            self.save()

    def test_ads_that_cannot_take_labels_are_named(self):
        self.units["bike"]["vision"] = self.seen["bike"]
        self.units["pack"]["checks"]["rights"] = "restricted"
        gone = self.units["detail"]["parts"][0]["sha256"]
        media = [path for path in ART if path != FILES[gone]]
        self.assertEqual(
            self.problem(media=media),
            [
                "- bike: It has labels already. Add --replace to write new ones.",
                "- pull: The file for part 2 isn't in --media. It has to be the exact"
                " file in this batch.",
                "- pack: Its rights are restricted. Don't open its files.",
                "- detail: The file for part 1 isn't in --media. It has to be the exact"
                " file in this batch.",
            ],
        )

    def test_a_changed_picture_does_not_get_the_old_ones_labels(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "frame.webp"
            digest = self.units["field"]["parts"][0]["sha256"]
            path.write_bytes(FILES[digest].read_bytes() + b" ")
            labels = {"field": self.labels["field"]}
            self.assertEqual(len(self.problem(labels, media=[path])), 1)

    def test_new_labels_replace_old_ones_only_when_asked(self):
        self.units["field"]["vision"] = self.seen["field"]
        labels = {"field": self.labels["field"]}
        self.assertEqual(len(self.problem(labels)), 1)
        batch, report = self.save(labels, replace=True)
        self.assertEqual(batch["units"][0]["vision"]["model_ref"], "assistant-claude")
        self.assertEqual(report["labelled"], 1)

    def test_several_files_can_share_the_work(self):
        parts = [{name: labels} for name, labels in self.labels.items()]
        both = (self.brand, self.tax, self.batch, ART)
        _, report = save_labels(*both, parts, "claude")
        self.assertEqual(report["labelled"], 6)
        with self.assertRaises(ValueError) as caught:
            save_labels(*both, [*parts, parts[0]], "claude")
        self.assertIn("- field: It is in more than one file.", str(caught.exception))

    def test_the_name_of_the_assistant_is_kept_in_a_plain_form(self):
        batch, _ = self.save(assistant="Claude Code")
        self.assertEqual(
            batch["units"][0]["vision"]["model_ref"], "assistant-claude-code"
        )
        with self.assertRaisesRegex(ValueError, "Give the assistant's name"):
            self.save(assistant="…")

    def test_a_file_that_is_not_a_group_of_ads_says_so(self):
        for wrong in ([], {}, {"field": SECRET}, SECRET):
            with self.subTest(wrong=type(wrong)), self.assertRaises(ValueError) as e:
                self.save(wrong)
            self.assertNotIn("sensitive", str(e.exception))

    def clip(self, name, folder):
        """Put a made-up clip in the first place of this ad."""
        path = Path(folder) / "clip.mp4"
        path.write_bytes(b"made-up clip")
        self.units[name]["parts"][0].update(
            media="video",
            duration_ms=4000,
            dhash64=None,
            regions=[],
            sha256=sha256(path.read_bytes()).hexdigest(),
            asset_id="clip",
        )
        return path

    def test_a_card_needs_its_number_and_a_clip_shows_its_length(self):
        with TemporaryDirectory() as folder:
            path = self.clip("pull", folder)
            ads = job(self.brand, self.tax, self.batch, [*ART, path])["to_label"]
            pull = next(ad for ad in ads if ad["ad"] == "pull")
            self.assertEqual(
                pull["parts"][:2],
                [
                    {"part": 1, "media": "video", "duration_ms": 4000},
                    {"part": 2, "media": "image"},
                ],
            )
            self.assertEqual(len(pull["parts"]), len(pull["files"]))
            nothing = dict(evidence=[], axes={}, segments=[{"tags": {}}])
            labels = {"pull": dict(nothing, code=code_of(self.units["pull"]))}
            for part, text in (
                ({}, "segments 1 needs a part number."),
                ({"part": 9}, "segments 1: this ad has no part 9."),
            ):
                labels["pull"]["segments"][0].update(part)
                self.assertEqual(
                    self.problem(labels, media=[*ART, path]), [f"- pull: {text}"]
                )

    def test_a_video_needs_times(self):
        self.units["field"]["format"] = "video"
        with TemporaryDirectory() as folder:
            path = self.clip("field", folder)
            listed = job(self.brand, self.tax, self.batch, [path])
            ads = listed["to_label"]
            self.assertEqual([ad["duration_ms"] for ad in ads], [4000])
            self.assertIn("in segments needs start_ms and end_ms", listed["next"])
            nothing = dict(evidence=[], axes={}, segments=[{"tags": {}}])
            labels = {"field": dict(nothing, code=code_of(self.units["field"]))}
            self.assertEqual(
                self.problem(labels, media=[path]),
                ["- field: segments 1: a video needs start_ms and end_ms."],
            )
            labels["field"]["segments"][0].update(start_ms=0, end_ms=4000)
            batch, _ = self.save(labels, media=[path])
            self.assertEqual(batch["units"][0]["vision"]["segments"][0]["end_ms"], 4000)

    def test_the_gemini_request_leaves_out_the_part_for_assistants(self):
        skill = (ROOT / "skills/evidence-tagging/SKILL.md").read_text(encoding="utf8")
        text = instructions({**self.tax, "version": "own-v1"})
        self.assertIn("save-labels", skill)
        self.assertNotIn("save-labels", text)
        self.assertTrue(skill.startswith(text))
        # The labels in examples/vision came from exactly these words. A change to them
        # needs a new PROMPT_VERSION.
        self.assertEqual(
            sha256(text.encode()).hexdigest(),
            "005462d397364cde7bc9b78c9bda24851c0a66e76098f002e7be3675a8514c9f",
        )


class CommandLine(TestCase):
    """From untagged ads to a board, with the command line alone."""

    def setUp(self):
        self.folder = Path(self.enterContext(TemporaryDirectory()))
        batch = read(ROOT / "examples/board/batch.json")
        self.labels = {}
        for unit in batch["units"]:
            self.labels[unit["revision_id"]] = written(unit)
            unit["vision"] = None
        self.batch = self.write("batch.json", batch)
        self.media = ["--media", *map(str, ART)]

    def write(self, name, value):
        path = self.folder / name
        path.write_text(json.dumps(value), encoding="utf8")
        return str(path)

    def run_kit(self, *args):
        out, err = io.StringIO(), io.StringIO()
        code = 0
        with patch("sys.argv", ["kit.py", *args]), redirect_stdout(out):
            with redirect_stderr(err):
                try:
                    kit.main()
                except SystemExit as exc:
                    code = exc.code
        return code, out.getvalue(), err.getvalue()

    def test_ads_go_from_no_labels_to_the_board(self):
        code, text, _ = self.run_kit("save-labels", self.batch, *self.media)
        self.assertEqual(code, 0)
        self.assertEqual(len(json.loads(text)["to_label"]), 6)
        labels = self.write("labels.json", self.labels)
        done = str(self.folder / "labelled.json")
        save = ["--labels", labels, "--assistant", "claude", "--output", done]
        code, text, _ = self.run_kit("save-labels", self.batch, *self.media, *save)
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(text)["labelled"], 6)
        for command, name in zip(
            json.loads(text)["see_them"].values(), ("portfolio", "board")
        ):
            words = shlex.split(command)
            self.assertEqual(words[:3], ["python", "kit.py", name])
            self.assertEqual(Path(words[3]), Path(done).resolve())
            kit.parser().parse_args(words[2:])
        results = str(ROOT / "examples/board/delivery.csv")
        for command, name in (
            (["board", done, results], "board.html"),
            (["portfolio", done], "portfolio.html"),
        ):
            page = self.folder / name
            code, _, err = self.run_kit(
                *command, "--previews", *map(str, ART), "--output", str(page)
            )
            self.assertEqual((code, err), (0, ""))
            self.assertIn("assistant-claude", page.read_text(encoding="utf8"))
        # The board has the same labels and notes as the example it was taken from.
        setup = [
            read(ROOT / "config/brand.example.json"),
            read(ROOT / "config/taxonomy.json"),
        ]
        first = snapshot(*setup, read(ROOT / "examples/board/batch.json"), results, [])
        again = snapshot(*setup, read(done), results, [])
        for ad, shown in first["names"].items():
            for key in ("tags", "notes"):
                self.assertEqual(again["names"][ad][key], shown[key])
            self.assertEqual(
                again["names"][ad]["labelled_by"], "Labelled by AI · assistant-claude"
            )

    def test_the_next_commands_keep_the_settings_files(self):
        """Without them the kit checks the ads against its example brand."""
        brand = read(ROOT / "config/brand.example.json")
        brand["workspace_id"] = "own-shop"
        batch = read(self.batch)
        batch["workspace_id"] = "own-shop"
        files = [
            *("--brand", self.write("my brand.json", brand)),
            *("--taxonomy", str(ROOT / "config/taxonomy.json")),
        ]
        results = self.folder / "results.csv"
        results.write_text(
            (ROOT / "examples/board/delivery.csv")
            .read_text(encoding="utf8")
            .replace("demo,", "own-shop,"),
            encoding="utf8",
        )
        labels = self.write("labels.json", self.labels)
        done = str(self.folder / "labelled.json")
        save = ["--labels", labels, "--assistant", "claude", "--output", done]
        file = self.write("own.json", batch)
        code, text, err = self.run_kit(*files, "save-labels", file, *self.media, *save)
        self.assertEqual((code, err), (0, ""))
        for n, command in enumerate(json.loads(text)["see_them"].values()):
            words = shlex.split(command)[2:]
            words = [str(results) if word == "RESULTS.csv" else word for word in words]
            at = words.index("PICTURES")
            words[at:] = [*map(str, ART), "--output", str(self.folder / f"{n}.html")]
            code, _, err = self.run_kit(*words)
            self.assertEqual((code, err), (0, ""))

    def test_half_a_character_leaves_no_file_behind(self):
        """A cut emoji can't be saved. An empty file would block the next try."""
        self.labels["field"]["evidence"][0]["note"] = "sensitive \ud83d"
        labels = self.write("labels.json", self.labels)
        done = self.folder / "labelled.json"
        save = ["--labels", labels, "--assistant", "claude", "--output", str(done)]
        code, _, err = self.run_kit("save-labels", self.batch, *self.media, *save)
        self.assertEqual(code, 2)
        self.assertIn("half a character, such as a cut emoji", err)
        self.assertNotIn("sensitive", err)
        self.assertFalse(done.exists())

    def test_saving_needs_all_three_answers(self):
        labels = self.write("labels.json", self.labels)
        code, _, err = self.run_kit(
            "save-labels", self.batch, *self.media, "--labels", labels
        )
        self.assertEqual(code, 2)
        self.assertIn("--labels, --assistant and --output together", err)

    def test_nothing_is_written_when_a_label_is_wrong(self):
        del self.labels["field"]["evidence"]
        labels = self.write("labels.json", self.labels)
        done = self.folder / "labelled.json"
        save = ["--labels", labels, "--assistant", "claude", "--output", str(done)]
        code, _, err = self.run_kit("save-labels", self.batch, *self.media, *save)
        self.assertEqual(code, 2)
        self.assertIn("- field: evidence is missing.", err)
        self.assertFalse(done.exists())
