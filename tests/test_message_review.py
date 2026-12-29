"""Use fictional ads and a local workspace only."""

import unittest
from copy import deepcopy
import ads_folder as made
from test_ad_store import Case
from src.creative_signal import message_review as m
from src.creative_signal.ad_import import refresh, load


def reply():
    return dict(
        audience=["general", "text", "Words above ad 1."],
        theme=["access", "headline", "Headline 1"],
        invitation=["inquiry", "button", "Learn more"],
        incentive=["not_seen", "", ""],
        timing=["not_seen", "", ""],
        programs=[],
        reviewed="full",
    )


class Workflow(Case):
    def setUp(self):
        super().setUp()
        made.write(self.ads, [made.ad(1)], made.days(1))
        self.run_import()
        self.plan = m.workspace_plan(self.workspace)
        self.one = {
            "binding": self.plan["binding"],
            "reader": "alpha",
            "answers": {"ad-001": reply()},
        }
        self.two = dict(deepcopy(self.one), reader="beta")

    def test_source_mismatch_rejects_only_one_field(self):
        self.two["answers"]["ad-001"]["theme"][2] = "Unrelated sentence"
        fields = m.compare(self.plan, [self.one, self.two])["ad-001"]["fields"]
        self.assertEqual(fields["theme"]["status"], "review")
        self.assertEqual(fields["audience"]["status"], "agreement")
        self.assertEqual(fields["timing"]["status"], "not_seen")
        self.assertNotIn("Unrelated sentence", str(fields))

    def test_no_reuse_after_source_changes(self):
        m.save(self.workspace, self.plan, [self.one, self.two])
        refresh(self.workspace)
        page = self.store.root / "index.html"
        self.assertIn('"message_reviews"', page.read_text())
        after = m.workspace_plan(self.workspace)
        self.assertEqual(after["binding"], self.plan["binding"])
        saved = self.store.root / "records" / "ad-001.json"
        old = saved.read_text()
        self.assertIn("Words above ad 1.", old)
        saved.write_text(old.replace("Words above ad 1.", "A different reason."))
        refresh(self.workspace)
        self.assertNotIn('"message_reviews"', page.read_text())
        with self.assertRaises(ValueError):
            m.save(self.workspace, self.plan, [self.one])

    def test_program_and_persona_are_separate(self):
        self.two["answers"]["ad-001"]["programs"] = ["not-a-product"]
        with self.assertRaises(ValueError):
            m.compare(self.plan, [self.one, self.two])

    def test_cli_and_no_inferred_promotion(self):
        import kit

        def call(*args):
            return kit.execute(
                kit.parser().parse_args(["--workspace", str(self.workspace), *args])
            )

        pack = call("review-messages")
        self.assertFalse(pack["network"])
        self.assertEqual(pack["form"]["binding"], self.plan["binding"])
        self.assertEqual(call("delivery-calendar")["scope"], "all loaded ads")
        self.assertFalse(call("delivery-calendar", "--ad", "ad-001")["network"])
        quoted = "Learn more"
        for axis, code in [("incentive", "funding"), ("invitation", "applications")]:
            for reader in (self.one, self.two):
                reader["answers"]["ad-001"][axis] = [code, "art:1", quoted]
            row = m.compare(self.plan, [self.one, self.two])["ad-001"]
            self.assertEqual(row["fields"][axis]["status"], "review")

    def test_new_ads_do_not_inherit_or_erase_another_review(self):
        m.save(self.workspace, self.plan, [self.one, self.two])
        brand, tax, ads, _, _ = load(self.workspace)
        new = deepcopy(ads[0])
        new["versions"][-1]["name"] = "ad-992"
        restored = m.saved(self.store, brand, tax, ads + [new])
        self.assertEqual(set(restored), {"ad-001"})

    def test_single_never_makes_an_absence_claim(self):
        card = m.compare(self.plan, [self.one])["ad-001"]
        self.assertEqual(card["fields"]["incentive"]["status"], "unknown")
        self.assertEqual(card["fields"]["theme"]["status"], "single")
        self.assertFalse(card["commercial_approval"])
        self.assertFalse(card["actual_targeting"])

    def test_previous_report_does_not_bind_to_another_vocabulary(self):
        config = deepcopy(self.plan["vocabulary"])
        config["audience"]["general"] = "Something else"
        with self.assertRaises(ValueError):
            m.compare(m.workspace_plan(self.workspace, config), [self.one])
        with self.assertRaises(ValueError):
            m.compare(self.plan, [self.one, self.one])


if __name__ == "__main__":
    unittest.main()
