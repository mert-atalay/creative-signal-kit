"""A checked replacement cannot undo a later reading of the same still."""

import json
import unittest
from unittest.mock import patch

import ads_folder
import codes
import test_many_ads
import test_offer_scope
from src.creative_signal.ad_import import load
from test_followup_offers import GIFT, sample, term
from test_offer_reread import CTA, SAVE, TITLE, reading, still
from test_repair_offers import Shop, ad, none
from tools.recheck_offer import recheck


class RereadConflict(unittest.TestCase):
    def test_older_draft_cannot_replace_a_newer_sibling_or_its_evidence(self):
        case = test_many_ads.Command()
        case.setUp()
        self.addCleanup(case.doCleanups)
        row = ads_folder.ad(1, Headline=TITLE, Button=CTA, **{"Post text": SAVE})
        ads_folder.write(case.ads, [row], ads_folder.days(1))
        case.confirm()
        source = case.run_kit("save-labels", "--with", "assistant")["to_label"][0]
        name = source["ad"]
        path = case.home / "reading.json"

        def save(payload, *options):
            path.write_text(json.dumps(payload), encoding="utf8")
            return case.run_kit(
                "save-labels", "--labels", path, "--assistant", "offline", *options
            )

        def current():
            return load(case.workspace)[2][0]["versions"][0]["vision"]

        original = still()["vision"]
        original["axes"]["offer_type"] = dict(
            value="none", confidence=0.92, evidence_ids=["scene"]
        )
        original["segments"] = [dict(part=1, tags={})]
        keys = ("axes", "evidence", "segments", "inspection")
        labels = {k: original[k] for k in keys}
        payload = {name: dict(labels, code=source["code"])}
        save(payload)
        preview = recheck(case.workspace, name)
        reply = reading(still(), code=preview["inventory"]["code"])
        path.write_text(json.dumps(reply), encoding="utf8")
        checked = recheck(case.workspace, name, path)
        self.assertFalse(checked["approval"])
        self.assertTrue(checked["after"]["commercially_supported"])

        labels["axes"]["asset_type"]["confidence"] = 0.99
        labels["evidence"][0]["note"] = "A blue set on a table."
        save(payload, "--replace")
        newer = current()
        self.assertEqual(newer["axes"]["asset_type"]["confidence"], 0.99)
        self.assertEqual(newer["evidence"][0]["note"], "A blue set on a table.")
        with self.assertRaises(ValueError):
            save(checked["draft"], "--replace", "--locale", checked["locale"])
        self.assertEqual(current(), newer)


class OfferTemplate(Shop):
    strict = True
    replay = test_offer_scope.OfferScope.replay

    def setUp(self):
        super().setUp()
        self.enterContext(patch.object(codes, "fill", lambda *_: None))

    def test_unfilled_gift_stays_unverified(self):
        condition = "with every purchase"
        claim = "Get a free [BONUS ITEM] with every purchase."
        self.replay(
            {
                "unfinished gift": (sample(claim, amounts=[]), GIFT, "unverified"),
                "unfinished gift with scope": (
                    sample(claim, condition, amounts=[term("restriction", condition)]),
                    GIFT,
                    "unverified",
                ),
            }
        )

    def test_real_gift_and_parenthetical_description(self):
        self.replay(
            {
                "specified gift": (
                    sample("Get a free mug (blue) with every purchase.", amounts=[]),
                    GIFT,
                    "available",
                ),
                "ordinary description": (
                    ad(none(), text="Our studio (upstairs) opens on Monday."),
                    None,
                    "not_offered",
                ),
            }
        )


if __name__ == "__main__":
    unittest.main()
