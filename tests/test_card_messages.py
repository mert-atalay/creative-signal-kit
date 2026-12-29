"""A carousel headline is a separate source from the image on the same card."""

from copy import deepcopy

import ads_folder as made
from test_ad_store import Case
from test_message_review import reply
from src.creative_signal import message_review as mr
from src.creative_signal.ad_import import load


class CardMessages(Case):
    def setUp(self):
        super().setUp()
        self.offer = "Save 25% by October 23"
        row = made.ad(1, Files="a.png|b.png", **{"Card headlines": "|" + self.offer})
        made.write(self.ads, [row, made.ad(2)], made.days(1) + made.days(2))
        self.run_import()
        self.plan = mr.workspace_plan(self.workspace)
        self.vote = dict(reply(), inspection=dict(parts=[1, 2], audio=[]))

    def readers(self):
        return [
            dict(
                reader=name,
                binding=self.plan["binding"],
                answers={"ad-001": deepcopy(self.vote), "ad-002": reply()},
            )
            for name in ("one", "two")
        ]

    def test_missing_card_read_cannot_support_absence(self):
        self.assertEqual(self.plan["ads"]["ad-001"]["cards"], ["", self.offer])
        self.assertNotIn("cards", self.plan["ads"]["ad-002"])
        readers = self.readers()
        readers[0]["answers"]["ad-001"]["inspection"]["cards"] = [2]
        result = mr.compare(self.plan, readers)
        self.assertTrue(result["ad-002"]["complete"])
        self.assertFalse(result["ad-001"]["complete"])
        self.assertIn("headline", " ".join(result["ad-001"]["coverage_gaps"]))
        for axis in ("timing", "incentive"):
            self.assertEqual(result["ad-001"]["fields"][axis]["status"], "unknown")

    def test_card_quote_is_bound_to_its_position_and_current_words(self):
        self.vote["inspection"]["cards"] = [2]
        self.vote["incentive"] = ["discount", "card:2", self.offer]
        self.vote["timing"] = ["deadline", "card:2", "by October 23"]
        result = mr.save(self.workspace, self.plan, self.readers())
        self.assertTrue(result["ad-001"]["complete"])
        for field in ("incentive", "timing"):
            row = result["ad-001"]["fields"][field]
            self.assertEqual(row["status"], "agreement")
            evidence = row["evidence"][0]
            self.assertEqual(evidence["source"], "card:2")
            self.assertEqual(evidence["basis"], "literal")
            self.assertEqual(evidence["offset"], self.offer.index(evidence["quote"]))
        for src in ("card:1", "card:3", "headline"):
            self.vote["incentive"][1] = src
            item = mr.compare(self.plan, self.readers())["ad-001"]
            self.assertEqual(item["fields"]["incentive"]["status"], "review")
        path = self.store.root / "records" / "ad-001.json"
        path.write_text(
            path.read_text(encoding="utf8").replace("25%", "15%"), encoding="utf8"
        )
        self.assertEqual(
            set(mr.saved(self.store, *load(self.workspace)[:3])), {"ad-002"}
        )
        with self.assertRaises(ValueError):
            mr.save(self.workspace, self.plan, self.readers())

    def test_inspection_must_reference_supplied_numbered_headlines(self):
        for malformed in ([1], [3], [2, 2], [True], ["2"]):
            self.vote["inspection"]["cards"] = malformed
            with self.subTest(cards=malformed), self.assertRaises(ValueError):
                mr.compare(self.plan, self.readers())

    def test_extra_card_text_cannot_be_silently_dropped(self):
        for invalid in ("wrong", [None], ["one", "two", "three"]):
            ad = dict(self.plan["ads"]["ad-001"], cards=invalid)
            with self.subTest(cards=invalid), self.assertRaises(ValueError):
                mr.prepare({"test": ad})
