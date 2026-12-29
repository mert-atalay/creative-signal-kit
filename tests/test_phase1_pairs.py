"""Compare specific ad pairs without combining two different reference ads."""

import json

import ads_folder as made
import new_case
from full_reading import amount


def rows(case, response, reference):
    case.assertIn("comparisons", response.keys())
    matches = [x for x in response["comparisons"] if x["ad"] == reference]
    case.assertEqual(len(matches), 1)
    pair = matches[0]
    case.assertTrue(pair["summary"])
    case.assertEqual(
        [v["about"] for v in pair["rows"]], ["Look", "Offer", "Proof", "Audience"]
    )
    fields = {v["about"]: v for v in pair["rows"]}
    for row in fields.values():
        case.assertTrue(row["says"])
    return pair["message"], fields


class SeparateReferences(new_case.Case):
    def test_visual_reference_cannot_borrow_the_other_ads_message(self):
        self.new("door", headline="Stoneware or porcelain?", text=new_case.LONG)
        response = self.answer()
        self.assertEqual(
            {row["ad"] for row in response["closest"]}, {"ad-001", "ad-002"}
        )
        first_message, first = rows(self, response, "ad-001")
        second_message, second = rows(self, response, "ad-002")
        self.assertEqual(first["Look"]["state"], "same")
        self.assertNotEqual(first_message, "same")
        self.assertEqual(second_message, "same")
        self.assertNotEqual(second["Look"]["state"], "same")
        self.assertEqual(second["Proof"]["state"], "unknown")

    def test_change_of_angle_alone_is_insufficient_for_a_new_promise(self):
        self.new(
            "stripes",
            headline="What makes stoneware different?",
            text="See how to pick the clay that suits your project.",
        )
        response = self.answer(angle="how_it_works")
        message, fields = rows(self, response, "ad-002")
        self.assertIn(message, ("same", "question", "unknown"))
        self.assertEqual(fields["Audience"]["state"], "same")
        self.assertNotIn("new message", response["answer"].lower())


class Terms(new_case.Base):
    def setUp(self):
        super().setUp()
        self.headline = "Want to try the wheel?"
        self.text = "Save 20% for your first visit. Try a pottery class at the harbour."
        made.write(
            self.ads,
            [made.ad(1, Headline=self.headline, **{"Post text": self.text})],
            made.days(1),
        )
        self.confirm()
        self.run_kit("save-labels", "--with", "assistant")
        file = self.labels("ad-001", 20)
        self.run_kit("save-labels", "--labels", file, "--assistant", "example")

    def labels(self, name, percent):
        axes = self.axes(need="first_visit", angle="cost", offer_type="price_reduction")
        axes["offer_type"].update(
            offers_now="yes",
            amounts=[
                amount("saving", f"{percent}%", "words"),
                amount("restriction", "for your first visit", "words"),
            ],
            full_sentence=f"Save {percent}% for your first visit.",
            condition="for your first visit",
            source_kind="text",
            evidence_ids=["words"],
        )
        file = self.file({name: axes})
        data = json.loads(file.read_text("utf8"))
        data[name]["evidence"][0].update(source="primary", note=f"“Save {percent}%”")
        file.write_text(json.dumps(data), encoding="utf8")
        return file

    def check(self, percent):
        picture = new_case.scene(self.home / "rings.png", "rings")
        task = self.run_kit(
            "check-ad",
            picture,
            "--headline",
            self.headline,
            "--text",
            self.text.replace("20%", f"{percent}%"),
            "--permission",
            "yes",
        )
        path = self.labels(task["ad"], percent)
        done = self.run_kit(
            "check-ad", task["ad"], "--labels", path, "--assistant", "example"
        )
        return rows(self, done, "ad-001")[1]["Offer"]

    def test_same_offer_label_with_a_different_discount(self):
        self.assertEqual(self.check(35)["state"], "new")

    def test_changing_the_picture_preserves_identical_terms(self):
        self.assertEqual(self.check(20)["state"], "same")
