"""A topic of the brand can hold a note about the account, and it stays here. Fictional.

A person types the topics once, for themselves. Until 1.7.0 the kit looked for such notes
with rules and let the rest go out. Now no brief goes out, and the person keeps the words.
"""

import json

from test_brief_sheet import CAMPAIGN, EXAMPLE, GIVEN, PLACE, SECRET, Chosen

PRESENT = "Is a class a good present?"


class Topic(Chosen):
    """A brief about a question and an audience that somebody just added."""

    def about(self, question=PRESENT, audience="gift_givers", **changes):
        """Save and choose a brief for these. Both have a name that anybody may read."""
        brand = json.loads((self.workspace / "brand.json").read_text("utf8"))
        topics = {key: brand[key] for key in ("needs", "audiences", "themes")}
        name = f"another_{len(topics['needs'])}"
        topics["needs"][name] = question
        if audience not in topics["audiences"]:
            topics["audiences"].append(audience)
        path = self.home / "topics.json"
        path.write_text(json.dumps(topics), encoding="utf8")
        self.run_kit("save-topics", path)
        own = json.loads((EXAMPLE / "briefs.json").read_text("utf8"))["briefs"][0]
        (self.workspace / "ads/briefs.json").unlink()
        self.save(own | dict(question=name, audience=audience) | changes)
        self.run_kit("next-briefs", "--choose", "brief-001")

    def stopped(self, words):
        """Nothing goes out, and the person still reads the brief as it is."""
        self.private()
        self.assertIn(words, json.dumps(self.brief(), ensure_ascii=False))


class Leaks(Topic):
    def test_a_question_with_something_of_the_account_stays_private(self):
        for note, said in (
            (f"({SECRET})", SECRET),
            (f"(from {CAMPAIGN})", CAMPAIGN),
            ("(as in ad-007)", "ad-007"),
            ("(it cost USD 4321.98)", "USD 4321.98"),
            ("(ad-007 cost per booking USD 9.57)", "USD 9.57"),
            (f"({PLACE}/door.png)", PLACE),
        ):
            with self.subTest(note):
                self.about(f"{PRESENT} {note}")
                self.stopped(said)

    def test_a_question_with_the_number_of_an_ad_is_not_even_saved(self):
        with self.assertRaisesRegex(ValueError, "IDs"):
            self.about(f"{PRESENT} (99000000000007)")

    def test_an_audience_with_the_name_of_a_campaign_in_it_stays_private(self):
        self.about(audience="quokka_retargeting_buyers")
        self.assertEqual(self.brief()["names"]["audience"], "Quokka retargeting buyers")
        self.stopped(CAMPAIGN)

    def test_other_words_for_one_line_do_not_open_the_rest(self):
        self.about(f"{PRESENT} (as in ad-007)")
        self.approve(change="The question.", keep="The wheel.", show="Two people.")
        self.stopped("ad-007")

    def test_a_topic_with_a_result_and_a_number_stays_private(self):
        for note, said in (
            ("(conversion rate 4%)", "conversion rate"),
            ("Is a CTR of 1.5% good?", "CTR"),
            ("(cost per lead: 12)", "cost per lead"),
        ):
            with self.subTest(note):
                self.about(f"{PRESENT} {note}")
                self.stopped(said)
        self.about(audience="roas_4_buyers")
        self.stopped("Roas")

    def test_an_amount_next_to_a_result_stays_private(self):
        for note, said in (
            ("($9.57 per booking)", "9.57"),
            ("(cost/booking $9.57)", "9.57"),
            ("$9.57 a lead", "9.57"),
            ("(USD 35)", "USD 35"),
        ):
            with self.subTest(note):
                self.about(f"{PRESENT} {note}")
                self.stopped(said)

    def test_a_result_of_the_assistant_stays_private(self):
        for show, said in (
            ("A sign with the conversion rate.", "conversion rate"),
            ("A sign with the cost per lead.", "cost per lead"),
            ("A sign with USD 35.", "USD 35"),
            ("A sign with $9.57 per booking.", "9.57"),
        ):
            with self.subTest(show):
                self.about(show=show)
                self.stopped(said)

    def test_a_number_that_is_from_the_account_stays_private(self):
        for question in (
            "How do I get a lower CPA? Ours is 9.57",
            f"{PRESENT} ($9.57 per class booking)",
            f"{PRESENT} (a booking cost us $9.57)",
            f"{PRESENT} (9.57 per booking)",
        ):
            with self.subTest(question):
                self.about(question)
                self.stopped(question)

    def test_what_the_assistant_wrote_is_no_approval(self):
        said = "A sign with $9.57 per booking."
        for key in ("message", "show"):
            with self.subTest(key):
                self.about(**{key: said})
                self.assertEqual(self.private()["given"], {})
                self.stopped("9.57")


class Fine(Topic):
    """The person keeps all of their own words, whatever these are about."""

    def test_the_briefs_of_the_example_stay_readable(self):
        self.run_kit("next-briefs", "--choose", "brief-002", "brief-003")
        for name in ("brief-001", "brief-002", "brief-003"):
            with self.subTest(name):
                self.private(name)
                self.assertTrue(self.brief(name)["names"]["question"])

    def test_ordinary_questions_are_kept(self):
        for question in (
            "Is a class for $45 a good present?",
            "What do I do in the first hour?",
            "What is a good conversion rate for 2027?",
            "Who can lower our CPA?",
            "Is $45 per person a fair price?",
        ):
            with self.subTest(question):
                self.about(question)
                self.private()
                self.assertEqual(self.brief()["names"]["question"], question)

    def test_an_audience_is_kept(self):
        self.about(audience="cost_per_lead_beginners")
        self.private()
        self.assertEqual(self.brief()["names"]["audience"], "Cost per lead beginners")

    def test_an_approved_amount_is_kept(self):
        self.about()
        for said in (
            "Pay $35 per booking, with all the clay.",
            "You save $5 an order.",
        ):
            for key in ("message", "show", "proof"):
                with self.subTest(said, key=key):
                    self.approve(**dict.fromkeys(("message", "show", "proof")))
                    self.approve(**{key: said})
                    self.assertEqual(self.private()["given"], {key: said})

    def test_approved_words_for_the_ad_are_kept(self):
        self.about()
        words = GIVEN | dict(offer="$45 gift card", headline="Now USD 45")
        self.approve(**words)
        self.assertEqual(self.private()["given"], words)

    def test_a_topic_can_have_the_name_of_the_brand(self):
        brand = json.loads((self.workspace / "brand.json").read_text("utf8"))
        name = brand["brand_name"]
        self.about(f"Does {name} sell presents?", name.lower().replace(" ", "_"))
        self.private()
        names = self.brief()["names"]
        self.assertEqual(names["question"], f"Does {name} sell presents?")
        self.assertEqual(names["audience"], name.capitalize())
