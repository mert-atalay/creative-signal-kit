"""Onboarding should yield a usable local draft with no implied approvals."""

import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from PIL import Image

from src.creative_signal.contracts import ROOT, read, vocab
from src.creative_signal.intake import bound_media, prepare
from src.creative_signal.onboard import onboard
from src.creative_signal.review import review
from src.creative_signal.workspace import drafting_context, load_workspace, summary


class Onboarding(TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.out = Path(temp.name) / "brand"
        self.answers = read(ROOT / "examples/onboarding.json")

    def test_roundtrip(self):
        summary = onboard(self.out, self.answers)
        self.assertFalse(summary["network"])
        self.assertNotIn(self.answers["brand_name"], json.dumps(summary))
        self.assertCountEqual(summary["created"], [p.name for p in self.out.iterdir()])
        brand = read(self.out / "brand.json")
        tax = read(self.out / "taxonomy.json")
        brief = read(self.out / "brief.json")
        self.assertEqual(brand["claims"], {})
        self.assertEqual(brief["copy"]["claim_refs"], [])
        self.assertEqual(
            brief["checks"],
            {
                "rights": "unknown",
                "mark": None,
                "claim_review": "needs_review",
            },
        )
        labels = vocab(brand, tax)["axes"]
        for axis, key in [
            ("intended_audience", "audiences"),
            ("need", "needs"),
            ("messaging_theme", "themes"),
        ]:
            self.assertEqual(labels[axis][:-2], list(self.answers[key]))
        text = (self.out / "assignment.txt").read_text()
        self.assertIn(brand["needs"][brief["intent"]["need"]], text)
        self.assertIn(
            self.answers["manual_checks"][0], (self.out / "checklist.txt").read_text()
        )
        image = self.out / "art.png"
        Image.new("RGB", (1080, 1350)).save(image)
        batch = prepare(brand, tax, brief, [image])
        self.assertEqual(review(brand, tax, batch)["results"][0]["grade"], "Refine")
        with self.assertRaises(ValueError):
            bound_media(batch["units"][0], [image])

    def test_bad_answers_leave_no_files_or_secrets(self):
        for bad in [
            {"review_level": "always_on"},
            {"review_level": ""},
            {"review_level": ["easy"]},
            {"need": "other"},
            {"themes": ["unclear"]},
            {"audiences": ["x", "x"]},
            {"audience_labels": {"unknown": "初回"}},
            {"theme_labels": {"studio_orientation": "a\nb"}},
            {"theme_labels": {"studio_orientation": "Bearer sensitive-input"}},
            {
                "audience_labels": {
                    "first_time_visitors": "初回",
                    "returning_makers": "初回",
                }
            },
            {"allowed_ctas": ["Master in a day!"]},
            {"host": "https://shop.example"},
            {"palette": ["blue"]},
            {"report_by": ["made_up"]},
            {"integrations": ["write_ads"]},
            {"claims": {}},
            {"processing_authorized": True},
            {"voice": ["Bearer sensitive-input"]},
            {"access_token": "sensitive-input"},
        ]:
            with (
                self.subTest(key=next(iter(bad))),
                self.assertRaises(ValueError) as error,
            ):
                onboard(self.out, {**self.answers, **bad})
            self.assertNotIn("sensitive-input", str(error.exception))
            self.assertFalse(self.out.exists())

    def test_review_level_sets_a_preference_only(self):
        for level in ("easy", "advanced", "agentic", None):
            with self.subTest(level=level):
                target = self.out.with_name(level or "legacy")
                answers = {**self.answers, "review_level": level}
                result = onboard(target, answers)
                self.assertFalse(result["network"])
                self.assertEqual(result["review_level"], level or "easy")
                self.assertFalse((target / ".signal").exists())
                brand, tax, cfg, brief, criteria = load_workspace(target)
                info = summary(brand, tax, cfg, brief, criteria)
                self.assertEqual(info["review_level"], level or "easy")
                self.assertFalse(info["approval"])
                self.assertEqual(cfg["integrations"], self.answers["integrations"])
                self.assertNotIn("review_level", drafting_context(cfg, brand, brief))
                self.assertEqual(brief["checks"]["rights"], "unknown")
                if level:
                    self.assertEqual(cfg["review_level"], level)
                    for path in ("index.html", "checklist.txt"):
                        saved = (target / path).read_text("utf8")
                        self.assertIn(level.title(), saved)
                        self.assertIn("docs/levels.md", saved)
                else:
                    self.assertNotIn("review_level", cfg)

    def test_older_answers_and_profiles_open_with_easy(self):
        result = onboard(self.out, self.answers)
        self.assertEqual(result["review_level"], "easy")
        settings = load_workspace(self.out)
        self.assertNotIn("review_level", settings[2])
        self.assertEqual(summary(*settings)["review_level"], "easy")
        edited = {**settings[2], "review_level": "approve"}
        (self.out / "workspace.json").write_text(json.dumps(edited), encoding="utf8")
        with self.assertRaises(ValueError):
            load_workspace(self.out)

    def test_display_names_follow_keys_without_changing_report_ids(self):
        audiences = {"visit": "初めての方", "again": "常連のお客様"}
        themes = {"tour": "داخل الاستوديو", "tools": "Matériel <A&B>"}
        onboard(
            self.out,
            dict(
                self.answers,
                audiences=list(audiences),
                audience_labels=audiences,
                themes=list(themes),
                theme_labels=themes,
                audience="visit",
                theme="tour",
            ),
        )
        brand, tax, cfg, brief, criteria = load_workspace(self.out)
        axes = vocab(brand, tax)["axes"]
        self.assertEqual(axes["intended_audience"][:-2], list(audiences))
        self.assertEqual(axes["messaging_theme"][:-2], list(themes))
        focus = summary(brand, tax, cfg, brief, criteria)["focus"]
        packet = drafting_context(cfg, brand, brief)
        for record in (focus, packet):
            self.assertEqual(record["audience"], "visit")
            self.assertEqual(record["audience_label"], audiences["visit"])
            self.assertEqual(record["theme_label"], themes["tour"])
            self.assertNotIn(audiences["again"], str(record))
        assignment = (self.out / "assignment.txt").read_text(encoding="utf-8")
        self.assertIn(audiences["visit"], assignment)
        self.assertIn(themes["tour"], assignment)
        self.assertNotIn(audiences["again"], assignment)
        page = (self.out / "index.html").read_text(encoding="utf-8")
        self.assertIn(audiences["visit"], page)
        self.assertIn(audiences["again"], page)
        self.assertIn(themes["tour"], page)
        self.assertIn("Matériel &lt;A&amp;B&gt;", page)

    def test_unselected_labels_stay_local(self):
        onboard(
            self.out,
            dict(
                self.answers,
                audiences=["vis_a", "vis_b"],
                audience_labels={"vis_a": "新規の方", "vis_b": "常連のお客様"},
            ),
        )
        task = (self.out / "assignment.txt").read_text(encoding="utf-8")
        self.assertIn("Ask which audience", task)
        self.assertNotIn("新規の方", task)
        self.assertNotIn("vis_a", task)

    def test_compact_selects_compatible_splits(self):
        answers = {**self.answers, "tag_mode": "compact"}
        with self.assertRaises(ValueError):
            onboard(self.out, {**answers, "report_by": ["seasonality"]})
        onboard(self.out, answers)
        self.assertEqual(
            read(self.out / "taxonomy.json"), read(ROOT / "config/focus.json")
        )

    def test_colours_can_wait(self):
        waiting = "Add your brand colours. Drafts are black and white until then."
        without = {k: v for k, v in self.answers.items() if k != "palette"}
        for name, answers in (
            ("left out", without),
            ("empty", {**without, "palette": []}),
        ):
            with self.subTest(name):
                home = self.out.with_name(name)
                onboard(home, answers)
                self.assertEqual(read(home / "brand.json")["palette"], [])
                self.assertIn(waiting, (home / "index.html").read_text("utf8"))
                load_workspace(home)
        onboard(self.out, self.answers)
        self.assertNotIn(waiting, (self.out / "index.html").read_text("utf8"))

    def test_null_is_the_same_as_no_answer(self):
        """An assistant can write null for a question that was skipped."""
        answers = read(ROOT / "examples/onboarding.json")
        optional = ("start_with", "palette", "manual_checks", "tag_mode", "report_by")
        homes = []
        for name, given in (("left-out", {}), ("null", dict.fromkeys(optional))):
            kept = {k: v for k, v in answers.items() if k not in optional}
            homes.append(self.out.with_name(name))
            onboard(homes[-1], {**kept, **given})
        for file in ("brand.json", "workspace.json", "taxonomy.json", "brief.json"):
            with self.subTest(file):
                self.assertEqual(*(read(home / file) for home in homes))

    def test_existing_directory(self):
        self.out.mkdir()
        with self.assertRaises(ValueError):
            onboard(self.out, self.answers)
        self.assertEqual(list(self.out.iterdir()), [])

    def test_first_prompt_keeps_the_optional_extension_out_of_the_main_choice(self):
        from src.creative_signal.onboard import _collect, _questions

        question = _questions({}, {})["review_level"]
        for typed in ("easy", "advanced", "agentic"):
            with (
                self.subTest(typed=typed),
                patch("builtins.input", return_value=typed),
                patch("sys.stderr", io.StringIO()) as screen,
            ):
                result = _collect({"review_level": question}, None)
                self.assertEqual(result["review_level"], typed)
                message = screen.getvalue().lower()
                self.assertIn("easy", message)
                self.assertIn("advanced", message)
                self.assertNotIn("agentic", message)
                self.assertNotIn("hermes", message)

    def test_prompt_retries_and_optional_defaults(self):
        replies = [
            "a new one",
            "new_ad",
            "Bad ID",
            "artist",
            "Pâte",
            "port",
            "art.example",
            "wordmark",
            "Be clear | Use verbs",
            "#AA3300",
            "Browse",
            "",
            "one=When? | one=Why?",
            "one=When? | two=Why?",
            "visitors=新規の方",
            "",
            "timing=جدول الورشة",
            "timing=جدول الورشة | tools=Tools",
            "missing",
            "one",
            "awareness",
            "vertical",
            "Viewers can recall the date.",
            "",
            "",
            "",
            "",
            "unknown",
            "advanced",
            "",
        ]
        with (
            patch("builtins.input", side_effect=replies),
            patch("sys.stderr", io.StringIO()) as screen,
        ):
            onboard(self.out)
        # A list with one idea is allowed, after saying what that means.
        self.assertEqual(screen.getvalue().count("Only one so far."), 2)
        self.assertIn("press Enter to keep it", screen.getvalue())
        self.assertIn("Check review_level", screen.getvalue())
        self.assertEqual(read(self.out / "workspace.json")["review_level"], "advanced")
        self.assertEqual(read(self.out / "workspace.json")["adviser"], "hermes")
        brand = read(self.out / "brand.json")
        self.assertEqual(brand["brand_name"], "Pâte")
        self.assertEqual(read(self.out / "workspace.json")["start_with"], "new_ad")
        self.assertEqual(
            read(self.out / "taxonomy.json"), read(ROOT / "config/taxonomy.json")
        )
        self.assertEqual(brand["needs"], {"one": "When?", "two": "Why?"})
        self.assertEqual(brand["audience_labels"], {"visitors": "新規の方"})
        self.assertEqual(brand["themes"], ["timing", "tools"])
        self.assertEqual(
            brand["theme_labels"], {"timing": "جدول الورشة", "tools": "Tools"}
        )
        self.assertEqual(brand["forbidden_terms"], [])
        self.assertIn("revision_id", (self.out / "checklist.txt").read_text())

    def test_a_second_single_idea_is_taken_without_asking_again(self):
        replies = [
            *("", "studio", "Studio", "port", "art.example", "wordmark"),
            *("Be clear", "", "Browse", ""),
            *("one=When?", "two=Why?"),
            *("first | second", "timing | tools", "two", "awareness", "vertical"),
            *("Viewers can recall the date.", "", "", "", "", ""),
        ]
        with (
            patch("builtins.input", side_effect=replies),
            patch("sys.stderr", io.StringIO()) as screen,
        ):
            onboard(self.out)
        self.assertEqual(screen.getvalue().count("Only one so far."), 1)
        self.assertEqual(read(self.out / "brand.json")["needs"], {"two": "Why?"})

    def test_interrupted(self):
        with (
            patch("builtins.input", side_effect=EOFError),
            patch("sys.stderr", io.StringIO()),
        ):
            with self.assertRaises(ValueError):
                onboard(self.out)
        self.assertFalse(self.out.exists())
