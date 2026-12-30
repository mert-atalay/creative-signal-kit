"""Different reasons to buy can still reuse a draft's picture."""

import json

from PIL import ImageDraw

from test_new_ad_comparison import BOWL, MUG, TURNED, Pair


FIRST_VISIT = dict(
    headline="First time here?", text="An instructor shows you how to centre your clay."
)
GIFT = dict(
    headline="An afternoon to give",
    text="Give a friend a pottery workshop for their birthday.",
)


class DraftPictures(Pair):
    def prepare(self, second, *, separate_markets=False):
        path = self.workspace / "brand.json"
        brand = json.loads(path.read_text(encoding="utf8"))
        brand["needs"]["gift"] = "What can I give a friend?"
        (here,) = brand["locations"]
        if separate_markets:
            brand["locations"]["ridge"] = brand["locations"][here]
        path.write_text(json.dumps(brand), encoding="utf8")

        old = dict(
            headline="Choose your clay", text="Compare stoneware with porcelain."
        )
        self.ran(self.row(**old, Market=here), **{"ad-1_png": TURNED})
        self.label("ad-001", **old)
        for image, place, words, need, angle in (
            (BOWL, here, FIRST_VISIT, "first_visit", "how_it_works"),
            (second, "ridge" if separate_markets else here, GIFT, "gift", "benefit"),
        ):
            new = self.draft(image, **words, more=("--market", place))
            self.label(new["ad"], **words, need=need, angle=angle)

    def mutual_warning(self, artwork, phrase):
        listed = {row["ad"]: row for row in self.run_kit("check-ad")["new_ads"]}
        for ident, other in (("new-001", "new-002"), ("new-002", "new-001")):
            with self.subTest(draft=ident):
                result = self.checked(ident)
                peer = self.pair(result, other)
                self.assertEqual(peer["scope"], "Draft")
                self.assertEqual(peer["rows"][0]["artwork"], artwork)
                self.assertIsNone(result["twin"])
                reuse = result.get("picture_reuse")
                self.assertIsNotNone(reuse)
                self.assertEqual(reuse["ads"], [other])
                self.assertIn(other, reuse["says"])
                self.assertTrue(reuse["says"].startswith(phrase))
                self.assertTrue(reuse["why"])
                self.assertNotIn("same idea", reuse["says"].lower())
                self.assertTrue(result["answer"].startswith(phrase), result["answer"])
                self.assertIn(other, result["answer"])
                self.assertNotIn("No ad has nearly the same picture", result["because"])
                self.assertIsNone(listed[ident]["twin"])
                self.assertEqual(listed[ident]["picture_reuse"], reuse["says"])
                self.assertEqual(listed[ident]["answer"], result["answer"])
                page = next(row for row in self.fresh_data() if row["id"] == ident)
                self.assertIsNone(page["twin"])
                self.assertEqual(page["picture_reuse"], reuse)
                self.assertNotEqual(page["kind"], "good")

    def test_same_file_different_messages_and_removal(self):
        self.prepare(BOWL)
        self.mutual_warning("same", "Same picture")
        self.run_kit("check-ad", "--remove", "new-002")
        remaining = self.checked("new-001")
        self.assertIsNone(remaining["twin"])
        self.assertIsNone(remaining.get("picture_reuse"))
        self.assertEqual(remaining["answer"], "New idea")

    def test_duplicate_and_picture_only_match_keep_separate_reasons(self):
        self.prepare(BOWL)
        added = self.draft(BOWL, **FIRST_VISIT)
        self.label(added["ad"], **FIRST_VISIT, need="first_visit", angle="how_it_works")
        by_id = {row["id"]: row for row in self.fresh_data()}
        for draft, duplicate in (("new-001", "new-003"), ("new-003", "new-001")):
            row = by_id[draft]
            twin = row["twin"]
            self.assertEqual(twin["ads"], [duplicate])
            self.assertIn("Almost the same as " + duplicate, twin["says"])
            reuse = row.get("picture_reuse")
            self.assertIsNotNone(reuse)
            self.assertEqual(reuse["ads"], ["new-002"])
            self.assertIn("Same picture as new-002", reuse["says"])
            detail = self.checked(draft)
            self.assertEqual(detail["twin"], twin)
            self.assertEqual(detail["picture_reuse"], reuse)
        gift = by_id["new-002"]
        self.assertIsNone(gift["twin"])
        self.assertCountEqual(gift["picture_reuse"]["ads"], ["new-001", "new-003"])
        self.assertNotIn("Almost the same", gift["picture_reuse"]["says"])

    def test_small_sign_on_the_same_picture(self):
        changed = BOWL.copy()
        ImageDraw.Draw(changed).rectangle((40, 200, 130, 240), fill="#2F6BFF")
        self.prepare(changed)
        self.mutual_warning("near", "Nearly the same picture")

    def test_another_photo_in_the_same_design_is_not_a_repeat(self):
        self.prepare(MUG)
        look = self.pair(self.checked("new-001"), "new-002")["rows"][0]
        self.assertEqual((look["artwork"], look["resemblance"]), ("new", "alike"))
        for row in self.fresh_data():
            self.assertIsNone(row["twin"])
            self.assertIsNone(row.get("picture_reuse"))
            self.assertEqual(row["title"], "New idea")

    def test_no_comparison_across_markets(self):
        self.prepare(BOWL, separate_markets=True)
        for row in self.fresh_data():
            self.assertIsNone(row["twin"])
            self.assertIsNone(row.get("picture_reuse"))
            self.assertFalse(any(p["scope"] == "Draft" for p in row["comparisons"]))
