"""Fictional regressions for re-reading an ad and comparing its evidence."""

import json
import os

import ads_folder as made
import new_case
import test_import_order as imports
import test_offers_now as offers


class SameDay(imports.Alone):
    def observe(self, status, on):
        self.write("ads.csv", [self.first[0] | {"Status": status}])
        # Each export has a distinct modification time, even on coarse clocks.
        self.stamp = getattr(self, "stamp", 1700000000) + 2
        os.utime(self.ads / "ads.csv", (self.stamp, self.stamp))
        self.load(on)

    def test_unchanged_file_cannot_break_a_tie_between_two_exports(self):
        self.observe("Active", "2026-11-01")
        self.observe("Paused", "2026-11-02")
        self.observe("Active", "2026-11-02")
        self.assertIsNone(self.record(1)["running"])
        args = ("add-ads", self.ads)
        preview = self.run_kit(*args)
        self.run_kit(*args, "--confirm", preview["confirmation"])
        self.assertIsNone(self.record(1)["running"])
        self.observe("Active", "2026-11-03")
        self.assertIs(self.record(1)["running"], True)


class OfferEvidence(offers.Loaded):
    posts = (offers.POST,)

    def old_decision(self):
        """A saved decision from the earlier assistant prompt."""
        self.save({"ad-001": offers.offer(confidence=0.7)})
        path = self.workspace / "ads/records/ad-001.json"
        record = json.loads(path.read_text("utf8"))
        version = record["versions"][0]
        version["vision"]["prompt_version"] = "assistant-v3"
        # Earlier saved key for the full sentence “Your first class is free.”
        version["agreed"] = {"offer_type": "trial:7853af78"}
        path.write_text(json.dumps(record), encoding="utf8")

    def test_an_older_correction_is_asked_about_again(self):
        """Its question didn't name the other lines. Changed in 1.7.0."""
        self.old_decision()
        self.run_kit("minimum-spend", "10")  # It builds the pages again.
        self.assertEqual(self.state("ad-001"), "check")
        self.agree(self.ticket())
        self.assertEqual(self.state("ad-001"), "sure")

    def test_older_correction_cannot_authorize_a_new_condition(self):
        self.old_decision()
        changed = offers.offer(confidence=0.7, condition="Bring a friend")
        self.save({"ad-001": changed}, f"“{offers.FREE}”")
        self.assertEqual(self.state("ad-001"), "check")
        self.refused("ad-001:offer_type=trial:7853af78")

    def test_image_quote_must_support_the_claim(self):
        tag = offers.offer(source_kind="image", evidence_ids=["look"])
        self.save({"ad-001": tag}, look=dict(source="ocr", note=f"“{offers.FREE}”"))
        self.assertEqual(self.state("ad-001"), "sure")
        self.save({"ad-001": tag}, look=dict(source="ocr", note="“Book by Sunday.”"))
        self.assertEqual(self.state("ad-001"), "check")

    def test_agreement_follows_the_words_of_the_picture(self):
        """An ocr note holds only words of the ad, so other words in it are other ones."""
        tag = offers.offer(source_kind="image", evidence_ids=["look"], confidence=0.7)

        def observe(note):
            self.save({"ad-001": tag}, look=dict(source="ocr", note=note))

        observe(f"“{offers.FREE}”")
        ticket = self.ticket()
        self.agree(ticket)
        observe(f"“{offers.FREE}”")
        self.assertEqual(self.state("ad-001"), "sure")
        observe(f"Not today. “{offers.FREE}”")
        self.assertEqual(self.state("ad-001"), "check")
        self.refused(ticket)
        observe("The sign reads “Book by Sunday.”")
        self.assertEqual(self.state("ad-001"), "check")
        self.refused(ticket)


class SameWords(new_case.Base):
    def compare(self, **reference):
        headline = "Stoneware or porcelain?"
        ad = made.ad(1, Headline=headline, **{"Post text": new_case.LONG})
        made.write(self.ads, [ad], made.days(1))
        new_case.scene(self.ads / "media/ad-1.png", "door")
        self.confirm()
        self.write_labels({"ad-001": self.axes(**reference)})
        new_case.Case.new(self, "rings", headline=headline, text=new_case.LONG)
        return new_case.Case.answer(self, benefit="functional")

    def test_missing_message_does_not_count_as_a_match(self):
        result = self.compare(need=None, intended_audience=None, angle=None)
        self.assertEqual(result["compared"]["checked"], 0)
        self.assertNotIn("same idea", result["answer"].lower())
        self.assertNotIn("same message", result["answer"].lower())

    def test_a_different_benefit_keeps_the_promise_open(self):
        result = self.compare(benefit="social")
        self.assertNotIn("same idea", result["answer"].lower())
        self.assertNotIn("same message", result["answer"].lower())

    def test_supported_match_is_still_found(self):
        result = self.compare(benefit="functional")
        self.assertEqual(result["compared"]["checked"], 1)
        self.assertEqual(result["comparisons"][0]["message"], "same")
