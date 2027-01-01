"""The first command says where a person is, and a rule can change without a file edit."""

import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from unittest.mock import patch

import kit
from pottery import Studio
from src.creative_signal import first_step


def files(folder):
    return {
        str(path.relative_to(folder)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(Path(folder).rglob("*"))
        if path.is_file()
    }


class Nothing(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        here = os.getcwd()
        self.addCleanup(os.chdir, here)
        os.chdir(self.home)
        self.enterContext(
            patch.object(first_step, "__file__", str(self.home / "a/b/c.py"))
        )

    def start(self, *more):
        return kit.execute(kit.parser().parse_args([*more, "start"]))

    def test_without_a_workspace_it_offers_ways_and_writes_nothing(self):
        found = self.start()
        self.assertEqual(len(found["routes"]), 4)
        self.assertIn("Compare these ads", [row["say"] for row in found["routes"]])
        self.assertEqual(list(self.home.iterdir()), [])
        self.assertEqual(
            self.start("--workspace", "private/new")["routes"], found["routes"]
        )

    def test_it_finds_the_workspace_by_its_file_and_not_by_its_name(self):
        answers = json.loads((kit.ROOT / "examples/onboarding.json").read_text("utf8"))
        file = self.home / "answers.json"
        file.write_text(json.dumps(answers), encoding="utf8")
        for name in ("summer-ads", "second"):
            (self.home / "private" / f"{name}-ads").mkdir(parents=True)
            kit.execute(
                kit.parser().parse_args(
                    ["onboard", f"private/{name}", "--answers", str(file)]
                )
            )
            found = self.start()
            if name == "summer-ads":
                self.assertTrue(found["workspace"].endswith("summer-ads"))
                self.assertEqual(found["next"]["say"], "Load my ads")
        self.assertEqual(len(found["brands"]), 2)
        self.assertNotIn("next", found)


class Shop(Studio):
    def setUp(self):
        super().setUp()
        self.load()
        self.label()


class Loaded(Shop):
    def test_the_next_step_follows_what_is_saved(self):
        before = files(self.workspace)
        with patch("src.creative_signal.ad_import._today", return_value="2026-11-02"):
            found = self.run_kit("start")
        self.assertEqual(files(self.workspace), before)
        self.assertIn("12 ads", found["say"])
        self.assertTrue(Path(found["page"]).is_file())
        said = [found["next"]["say"], *(row["say"] for row in found["also"])]
        self.assertNotIn("Load the newest days", said)
        with patch("src.creative_signal.ad_import._today", return_value="2026-11-12"):
            later = self.run_kit("start")
        self.assertEqual(later["next"]["say"], "Load the newest days")
        self.assertIn("11 days ago", later["next"]["why"])


class Rules(Shop):
    def give(self, rules, *more):
        file = self.home / "rules.json"
        file.write_text(json.dumps(rules), encoding="utf8")
        return self.run_kit("brand-rules", "--rules", file, *more)

    def brand(self):
        return json.loads((self.workspace / "brand.json").read_text("utf8"))

    def test_a_preview_saves_nothing_and_names_the_ads_that_break_it(self):
        before = files(self.workspace)
        found = self.give({"never_say": ["clay"]})
        self.assertFalse(found["saved"])
        self.assertEqual(files(self.workspace), before)
        self.assertTrue(found["ads_that_break_a_new_rule"])
        self.assertEqual(found["changes"][0]["new"], ["clay"])

    def test_an_old_rule_never_goes_away_unsaid(self):
        """A new list takes the place of the old one, so the answer names what goes."""
        old = self.brand()["forbidden_terms"]
        self.assertTrue(old)
        found = self.give({"never_say": ["miracle"]})
        for term in old:
            self.assertIn(term, found["say"])
        self.assertIn("under gone back", found["then"])
        kept = self.give({"never_say": [*old, "miracle"]})
        self.assertNotIn("no longer", kept["say"])
        self.assertNotIn("under gone", kept["then"])

    def test_a_yes_saves_the_rule_and_only_that(self):
        before = self.brand()
        claim = dict(text="Clay from here", source="clay-paper", until="2027-12-31")
        found = self.give({"claims": [claim], "buttons": ["Book now"]}, "--confirm")
        self.assertTrue(found["saved"])
        after = self.brand()
        self.assertEqual(after["allowed_ctas"], ["Book now"])
        self.assertEqual(
            after["claims"]["claim-01"],
            dict(
                text="Clay from here",
                evidence_ref="clay-paper",
                expires="2027-12-31",
                locations=list(before["locations"]),
            ),
        )
        same = before.keys() - {"claims", "allowed_ctas"}
        self.assertEqual({k: after[k] for k in same}, {k: before[k] for k in same})
        self.run_kit("status")  # The brief's own button had to follow.
        shown = self.run_kit("brand-rules")["rules"]
        self.assertEqual(self.give(shown)["say"], "These are the rules you have already.")

    def test_rules_that_contradict_each_other_are_refused(self):
        before = files(self.workspace)
        claim = dict(text="A miracle glaze", source="paper", until="2027-12-31")
        for wrong in (
            {"never_say": ["miracle"], "claims": [claim]},
            {"never_say": ["book"], "buttons": ["Book now"]},
            {"buttons": []},
            {"claims": [dict(claim, until="soon")]},
            {"claims": [dict(claim, places=["nowhere"])]},
            {"never_say": ["see https://example.com/a?token=b"]},
            {"colors": ["#123456"]},
            {},
            [],
        ):
            with self.subTest(wrong=wrong), self.assertRaises(ValueError):
                self.give(wrong, "--confirm")
        self.assertEqual(
            {k: v for k, v in files(self.workspace).items()}, before, "Nothing saved."
        )


if __name__ == "__main__":
    main()
