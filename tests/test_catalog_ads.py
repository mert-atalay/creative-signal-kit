"""Ads that fill in a product from a catalog, as `{{product.name}}`. All fictional.

Meta’s files give the name of the field and not the words that people saw. So two ads with
the same field don't share their words, and nobody can quote it or read an offer in it.
"""

import json
import unittest

import draft_case
import pottery
from pottery import EXAMPLE, Studio
from src.creative_signal.quotes import from_catalog

FILLED = ("Apron", "Mug", "Vase")
NAME, BRAND = "{{product.name}}", "{{product.brand}}"


class TheField(unittest.TestCase):
    def test_only_fields_say_nothing(self):
        for text in (NAME, BRAND, "{{product.name}} | {{product.price}}", " {{ product.name }} "):
            self.assertTrue(from_catalog(text), text)

    def test_words_of_the_ad_stay(self):
        for text in ("", None, "Mugs", "Save on {{product.name}}", "{product}", "(no headline)"):
            self.assertFalse(from_catalog(text), text)


class CatalogAds(Studio):
    def setUp(self):
        super().setUp()

        def change(rows):
            named = {row["Ad name"]: row for row in rows}
            for name in FILLED:
                named[name].update({"Headline": NAME, "Post text": BRAND})
            named["Bowl"]["Headline"] = f"Save on {NAME}"

        self.edit("ads.csv", change)

    def test_it_says_so_before_the_person_agrees(self):
        words = ("load-ads", "--route", "files", "--read-on", "2026-11-02")
        said = [row for row in self.run_kit(*words)["check"] if "catalog" in row]
        self.assertEqual(len(said), 1)
        self.assertIn("3 ads", said[0])

    def test_the_page_shows_no_field_and_no_shared_words(self):
        self.load()
        data = self.data()
        ads = {ad["title"]: ad for ad in data["ads"]}
        for name in FILLED:
            self.assertEqual(ads[name]["headline"], "(no headline)")
            self.assertEqual(ads[name]["text"], "(no post text)")
            self.assertIn("catalog", " ".join(ads[name]["notes"]))
            self.assertEqual(ads[name]["state"], "Ready")
        self.assertEqual(ads["Bowl"]["headline"], f"Save on {NAME}")
        self.assertFalse(ads["Bowl"]["notes"])
        self.assertNotIn(NAME, json.dumps(self.view()["words"]["headline"]))
        self.assertNotIn(BRAND, json.dumps(self.view()["words"]["text"]))

    def test_the_labels_start_from_the_picture(self):
        self.load()
        self.run_kit("save-topics", EXAMPLE / "topics.json")
        self.run_kit("save-labels", "--with", "assistant")
        listed = self.run_kit("save-labels", "--with", "assistant")
        self.assertIn("don’t guess the product", listed["next"])
        names = {ad["ad"]: ad["title"] for ad in self.data()["ads"]}
        rows = {names.get(row["ad"]): row for row in listed["to_label"]}
        for name in FILLED:
            self.assertEqual(rows[name]["headline"], "(no headline)")
            self.assertEqual(rows[name]["from_catalog"], ["headline", "primary"])
        self.assertNotIn("from_catalog", rows["Bowl"])

    def test_the_same_file_again_is_no_new_version(self):
        self.load()
        again = self.run_kit("add-ads", self.ads, "--read-on", "2026-11-02")
        self.assertEqual((again["new"], again["edited"]), (0, []))

    def test_a_new_ad_shares_no_words_with_them(self):
        self.load()
        picture = next((self.ads / "media").glob("*.png"))
        said = self.run_kit(
            "check-ad", picture, "--headline", NAME, "--text", BRAND, "--permission", "yes"
        )
        self.assertIn("catalog", " ".join(said["notes"]))
        self.assertEqual(said["ad"], "new-001")
        # The words count as unknown, and the page says so on top.
        self.assertIn("nobody checked them", said["claims"]["say"])
        self.assertIn("catalog", self.data()["fresh"][0]["catalog"])
        said = self.run_kit("check-ad", said["ad"], "--headline", "Mugs", "--text", "none")
        self.assertNotIn("catalog", " ".join(said["notes"]))
        self.assertEqual(self.data()["fresh"][0]["catalog"], "")


class LabelsOfADraft(draft_case.Draft):
    def test_whoever_labels_it_knows_about_the_fields(self):
        name = self.add(pottery.EXAMPLE / "new-ads/gift.png", NAME, BRAND)
        said = self.check(name, "--to-label")
        self.assertEqual(said["to_label"][0]["from_catalog"], ["headline", "primary"])
        self.assertIn("from_catalog", said["then"])
        self.assertNotIn("from_catalog", self.check("new-001", "--to-label")["to_label"][0])


if __name__ == "__main__":
    unittest.main()
