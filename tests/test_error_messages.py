"""An error should say where the problem is and what it is, without repeating the input."""

import copy
import io
import json
from contextlib import redirect_stderr
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import kit
from src.creative_signal.contracts import ROOT, VERSION, brand_schema, read, schemas
from src.creative_signal.onboard import onboard
from src.creative_signal.review import review, validate

SECRET = "Bearer sensitive-input"


class WhereAndWhat(TestCase):
    def setUp(self):
        self.brand = read(ROOT / "config/brand.example.json")
        self.tax = read(ROOT / "config/taxonomy.json")
        self.batch = read(ROOT / "examples/driftloom.json")
        self.schema = schemas(self.brand, self.tax)["batch"]
        self.tagged = next(
            i for i, unit in enumerate(self.batch["units"]) if unit["vision"]
        )
        self.unit = self.batch["units"][self.tagged]
        self.at = f"units {self.tagged + 1}"

    def problem(self, data=None, schema=None):
        with self.assertRaises(ValueError) as caught:
            validate(self.batch if data is None else data, schema or self.schema)
        text = str(caught.exception)
        self.assertNotIn("sensitive", text)
        return text

    def test_a_missing_field_inside_an_optional_group_is_named(self):
        del self.unit["vision"]["locale"]
        self.assertEqual(self.problem(), f"{self.at}, vision: locale is missing.")

    def test_every_missing_field_is_named_at_once(self):
        for key in ("source", "locale", "evidence"):
            del self.unit["vision"][key]
        self.assertEqual(
            self.problem(),
            f"{self.at}, vision: source, locale and evidence are missing.",
        )

    def test_a_problem_deep_inside_a_label_gives_its_place(self):
        del self.unit["vision"]["axes"]["angle"]["confidence"]
        self.assertEqual(
            self.problem(), f"{self.at}, vision, axes, angle: confidence is missing."
        )

    def test_a_wrong_choice_lists_the_right_ones(self):
        self.unit["vision"]["axes"]["angle"]["value"] = SECRET
        text = self.problem()
        self.assertTrue(
            text.startswith(
                f"{self.at}, vision, axes, angle, value isn't one of the choices: "
            ),
            text,
        )
        for choice in [*self.tax["axes"]["angle"], "unclear", "inapplicable"]:
            self.assertIn(choice, text)

    def test_a_long_list_of_choices_gives_the_number(self):
        text = self.problem(
            SECRET, {"type": "string", "enum": [f"c{i}" for i in range(70)]}
        )
        self.assertEqual(text, "This isn't one of the 70 choices in the schema.")

    def test_an_unknown_field_gives_the_allowed_ones_and_never_its_own_name(self):
        self.unit["copy"][SECRET] = "x"
        self.assertEqual(
            self.problem(),
            f"{self.at}, copy has 1 field that doesn't belong. "
            "It can have primary, headline, cta, host, claim_refs and cards.",
        )

    def test_bad_card_title_names_the_position_without_echoing_input(self):
        self.unit["copy"]["cards"] = ["First card", {SECRET: "private"}]
        self.assertEqual(self.problem(), f"{self.at}, copy, cards 2 should be text.")

    def test_kinds_of_value_have_plain_names(self):
        for value, schema, text in (
            (3, {"type": "string"}, "This should be text."),
            ("3", {"type": "integer"}, "This should be a whole number."),
            ("3", {"type": "number"}, "This should be a number."),
            ("x", {"type": "array"}, "This should be a list."),
            ([], {"type": "object"}, "This should be a group of named fields."),
            ("yes", {"type": "boolean"}, "This should be true or false."),
            (
                "x",
                {"anyOf": [{"type": "number"}, {"type": "null"}]},
                "This should be a number or null.",
            ),
        ):
            with self.subTest(text):
                self.assertEqual(self.problem(value, schema), text)

    def test_null_is_offered_only_where_it_is_allowed(self):
        """All labels can be null. A field inside them often can't."""
        self.unit["vision"]["locale"] = None
        self.assertEqual(self.problem(), f"{self.at}, vision, locale should be text.")
        self.unit["vision"] = "x"
        self.assertEqual(
            self.problem(),
            f"{self.at}, vision should be a group of named fields or null.",
        )

    def test_a_group_without_fields_says_so(self):
        """Your own label file can have an empty group."""
        empty = {"type": "object", "properties": {}, "additionalProperties": False}
        self.assertEqual(
            self.problem({SECRET: 1}, empty),
            "This has 1 field that doesn't belong. It can't have any.",
        )

    def test_formats_show_what_to_write(self):
        fields = self.schema["properties"]["units"]["items"]["properties"]
        brand = brand_schema()["properties"]
        for value, schema, text in (
            (
                SECRET,
                fields["concept_id"],
                "This should start with a letter and use only a to z, 0 to 9, _ or -.",
            ),
            ([SECRET], brand["palette"], "Entry 1 should look like #763F2D."),
            (" ", brand["brand_name"], "This is empty."),
            ("", brand["brand_name"], "This is empty."),
            (
                "x" * 2001,
                brand["brand_name"],
                "This is too long. The limit is 2000 characters.",
            ),
            ([], brand["voice"], "This is empty."),
            (["a", "a"], brand["themes"], "This has the same entry twice."),
            (
                "1.2.2026",
                fields["last_delivery"],
                "This should be a date like 2026-12-31.",
            ),
            (
                "today",
                self.schema["properties"]["as_of"],
                "This should be a UTC time like 2026-12-31T09:00:00Z.",
            ),
            (2, {"type": "number", "maximum": 1}, "This should be 1 or less."),
            (-1, {"type": "number", "minimum": 0}, "This should be 0 or more."),
        ):
            with self.subTest(text):
                self.assertEqual(self.problem(value, schema), text)

    def test_a_name_the_user_chose_is_given_by_its_place(self):
        for needs, text in (
            ({"first": "Why?", "private_name": " "}, "needs, entry 2 is empty."),
            (
                {SECRET: "Why?"},
                "A name in needs should start with a letter and use only a to z, 0 to 9, _ or -.",
            ),
        ):
            self.brand["needs"] = needs
            with self.subTest(text):
                shown = self.problem(self.brand, brand_schema())
                self.assertEqual(shown, text)
                self.assertNotIn("private_name", shown)

    def test_another_workspaces_file_says_so(self):
        self.batch["workspace_id"] = "sensitive-id"
        self.assertEqual(
            self.problem(),
            "workspace_id doesn't match this workspace. Name the right folder with"
            " --workspace.",
        )

    def test_older_settings_and_another_kind_of_file_say_so(self):
        self.batch["brand_version"] = "sensitive-id"
        self.assertEqual(self.problem(), "brand_version doesn't match this workspace.")
        self.batch["brand_version"] = self.brand["version"]
        self.batch["schema_version"] = "sensitive-id"
        self.assertEqual(self.problem(), f"schema_version should be {VERSION}.")

    def test_setup_names_the_answer_and_the_entry(self):
        answers = read(ROOT / "examples/onboarding.json")
        with TemporaryDirectory() as folder:
            for bad, text in (
                (
                    {"palette": ["#763F2D", "blue"]},
                    "Check palette. Entry 2 should look like #763F2D.",
                ),
                ({"brand_name": ""}, "Check brand_name. This is empty."),
                ({"brand_name": None}, "Check brand_name. This should be text."),
            ):
                with self.subTest(text), self.assertRaises(ValueError) as caught:
                    onboard(Path(folder) / "new", {**answers, **bad})
                self.assertEqual(str(caught.exception), text)

    def test_a_label_that_cannot_be_right_is_named(self):
        """Each of these passes the schema, so a second check has to find it."""
        still = next(
            u for u in self.batch["units"] if u["vision"] and u["format"] == "static"
        )
        at = f"units {self.batch['units'].index(still) + 1}: "
        seen = still["vision"]
        tag, name = next(
            (t, k) for k, t in seen["axes"].items() if t["value"] != "unclear"
        )
        look, look_name = next(
            (t, k)
            for k, t in seen["segments"][0]["tags"].items()
            if t["value"] != "unclear"
        )
        rows = seen["evidence"]
        rows += [
            dict(rows[0], id="post", source="primary", part=None, box=None),
            dict(rows[0], id="look", source="pixels", part=1, box=None),
        ]
        post, seen_part = len(rows) - 1, len(rows)
        cases = (
            (
                tag,
                "evidence_ids",
                [],
                f"axes, {name}: give evidence_ids and confidence, or use unclear.",
            ),
            (
                tag,
                "confidence",
                None,
                f"axes, {name}: give evidence_ids and confidence, or use unclear.",
            ),
            (
                tag,
                "value",
                "unclear",
                f"axes, {name}: use null for the confidence"
                " of unclear or inapplicable.",
            ),
            (
                tag,
                "evidence_ids",
                ["sensitive"],
                f"axes, {name}: evidence_ids has an id that isn't in evidence.",
            ),
            (
                look,
                "evidence_ids",
                ["post"],
                f"segments 1, tags, {look_name}: point"
                " to pixels or ocr in the same part.",
            ),
            (rows[-1], "id", "post", "evidence: two entries have the same id."),
            (rows[-1], "part", 2, f"evidence {seen_part}: this ad has no part 2."),
            (
                rows[-1],
                "part",
                None,
                f"evidence {seen_part}: pixels needs a part number.",
            ),
            (
                rows[-2],
                "part",
                1,
                f"evidence {post}: primary belongs to the whole"
                " ad. Use null for its part.",
            ),
            (
                rows[-2],
                "box",
                [0, 0, 1, 1],
                f"evidence {post}: only pixels and ocr"
                " have a box, as left, top, right, bottom.",
            ),
            (
                rows[-1],
                "box",
                [1, 0, 0, 1],
                f"evidence {seen_part}: only pixels and"
                " ocr have a box, as left, top, right, bottom.",
            ),
            (
                rows[-1],
                "source",
                "speech",
                f"evidence {seen_part}: speech needs a video.",
            ),
            (
                rows[-1],
                "start_ms",
                5,
                f"evidence {seen_part}: start_ms and end_ms"
                " should be inside a video. A picture has neither.",
            ),
            (seen["segments"][0], "part", 2, "segments 1: this ad has no part 2."),
            (
                seen,
                "segments",
                seen["segments"] * 2,
                "segments 2: a picture has one"
                " entry, and those of a video can't overlap.",
            ),
            (
                still,
                "completeness",
                "partial",
                "axes: only part of this ad is here,"
                " so labels for the whole ad should be unclear.",
            ),
        )
        for place, key, value, text in cases:
            with self.subTest(text=text):
                was, place[key] = place[key], value
                try:
                    with self.assertRaises(ValueError) as caught:
                        review(self.brand, self.tax, self.batch)
                finally:
                    place[key] = was
                self.assertEqual(str(caught.exception), at + text)
        review(self.brand, self.tax, self.batch)

    def test_reviewing_ads_that_already_ran_says_where_to_look(self):
        batch = copy.deepcopy(self.batch)
        for unit in batch["units"]:
            unit["status"] = "archived"
        with self.assertRaises(ValueError) as caught:
            review(self.brand, self.tax, batch)
        text = str(caught.exception)
        self.assertIn("no drafts", text)
        for word in ("status", "draft", "board", "portfolio"):
            self.assertIn(word, text)


class CommandLine(TestCase):
    def run_kit(self, *words):
        shown = io.StringIO()
        with (
            patch("sys.argv", ["kit.py", *map(str, words)]),
            redirect_stderr(shown),
            self.assertRaises(SystemExit) as end,
        ):
            kit.main()
        self.assertEqual(end.exception.code, 2)
        return shown.getvalue()

    def test_a_broken_file_gives_the_line_and_a_missing_one_says_so(self):
        with TemporaryDirectory() as folder:
            broken = Path(folder) / "sensitive.json"
            broken.write_text('{\n "a": 1,\n "sensitive" 2\n}\n', encoding="utf8")
            text = self.run_kit("review", broken)
            self.assertIn("isn't valid JSON", text)
            self.assertIn("line 3", text)
            self.assertNotIn("sensitive", text)
            broken.write_bytes('{"a": "sensitive é"}'.encode("utf-16"))
            text = self.run_kit("review", broken)
            self.assertIn("isn't UTF-8 text", text)
            self.assertNotIn("sensitive", text)
            text = self.run_kit("review", Path(folder) / "sensitive-gone.json")
            self.assertIn("Can't find a file", text)
            self.assertNotIn("sensitive", text)

    def test_a_folder_in_place_of_a_file_says_so(self):
        batch = ROOT / "examples/board/batch.json"
        with TemporaryDirectory() as folder:
            place = Path(folder) / "sensitive"
            place.mkdir()
            for command, text in (
                (
                    ["save-labels", batch, "--media", place],
                    "Picture 1 is a folder. Give the picture itself.",
                ),
                (["review", place], "Check that it isn't a folder"),
            ):
                with self.subTest(command[0]):
                    said = self.run_kit(*command)
                    self.assertIn(text, said)
                    self.assertNotIn("sensitive", said)

    def test_an_unexpected_error_never_shows_its_details(self):
        for error in (
            OSError(28, "No space left", "private/sensitive.json"),
            KeyError("sensitive"),
            TypeError("sensitive"),
        ):
            with patch.object(kit, "execute", side_effect=error):
                self.assertEqual(
                    self.run_kit("demo"), f"Input rejected. {type(error).__name__}\n"
                )

    def test_a_missing_picture_is_not_called_too_big(self):
        art = ROOT / "examples/board/art/frame-0.webp"
        batch = ROOT / "examples/board/batch.json"
        with TemporaryDirectory() as folder:
            gone = Path(folder) / "sensitive-gone.png"
            out = Path(folder) / "out"
            for command, text in (
                (["save-labels", batch, "--media", art, gone], "Can't find picture 2."),
                (
                    ["report", batch, "--previews", gone, "--output", out],
                    "Can't find picture 1.",
                ),
                (["first-ad", gone, "--output", out], "Can't find picture 1."),
            ):
                with self.subTest(command[0]):
                    said = self.run_kit(*command)
                    self.assertIn(text + " Check the file names in your command.", said)
                    self.assertNotIn("sensitive", said)

    def test_the_reviewed_mistake_is_named_on_the_command_line(self):
        batch = json.loads((ROOT / "examples/driftloom.json").read_text("utf8"))
        unit = next(u for u in batch["units"] if u["vision"])
        del unit["vision"]["locale"]
        with TemporaryDirectory() as folder:
            file = Path(folder) / "batch.json"
            file.write_text(json.dumps(batch), encoding="utf8")
            for command in (["review", file], ["validate", "batch", file]):
                with self.subTest(command[0]):
                    self.assertIn("vision: locale is missing.", self.run_kit(*command))
