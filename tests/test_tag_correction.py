"""A correction changes a report, never the original model observation."""

from decimal import Decimal

import new_case
from pottery import Studio


class OneRevision(Studio):
    def hooks(self):
        return self.run_kit("next-briefs")["groups"]["Hooks"]

    def test_correct_one_revision_then_restore_it(self):
        self.load()
        self.label()
        original = self.record(1)["versions"]
        before = self.hooks()
        prior = next(row for row in self.data()["ads"] if row["ad"] == "ad-001")
        observed = next(t for t in prior["labels"] if t["key"] == "hook_tactic")
        self.assertTrue(observed["seen"])
        done = self.run_kit(
            "save-labels", "--correct", "ad-001-v2:hook_tactic=question"
        )
        self.assertFalse(done["network"])
        after = self.hooks()

        def owner(groups, name):
            return [g["id"] for g in groups if name in g["which"]]

        def total(groups):
            return sum(Decimal(g["spend"]) for g in groups)

        self.assertEqual(owner(before, "ad-001-v2"), ["pattern_break"])
        self.assertEqual(owner(after, "ad-001-v2"), ["question"])
        self.assertEqual(owner(after, "ad-001-v1"), ["direct_address"])
        self.assertEqual(total(before), total(after))
        revised = self.record(1)["versions"]
        self.assertEqual(original[0], revised[0])
        self.assertEqual(original[1]["vision"], revised[1]["vision"])
        saved = next(row for row in self.data()["ads"] if row["ad"] == "ad-001")
        hook = next(t for t in saved["labels"] if t["key"] == "hook_tactic")
        self.assertEqual(hook["value"], "question")
        self.assertEqual(hook["original"], observed["value"])
        self.assertEqual(hook["original_seen"], observed["seen"])
        self.assertFalse(hook["seen"])
        self.run_kit("save-labels", "--correct", "ad-001-v2:hook_tactic=original")
        self.assertEqual(self.hooks(), before)


class Unsupported(new_case.Case):
    def test_unavailable_evidence_offer_and_foreign_values_do_not_write(self):
        path = self.workspace / "ads/records/ad-001.json"
        before = path.read_bytes()
        for change in (
            "ad-001:proof_type=demonstration",
            "ad-001:offer_type=trial",
            "ad-001:hook_tactic=alien_hook",
            "ad-001:hook_tactic=unclear",
            "ad-008:hook_tactic=question",
        ):
            with self.subTest(change):
                with self.assertRaises(ValueError):
                    self.run_kit("save-labels", "--correct", change)
                self.assertEqual(path.read_bytes(), before)
