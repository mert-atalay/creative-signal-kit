"""The sentence about luck has to fit its own numbers. All ads are fictional."""

import unittest

import test_ask_ads as asked


class Numbers(asked.Ask):
    """Long lists of ads, of which luck alone could have put a known share there."""

    def list_of(self, judged, listed, question="stop"):
        spend, results = (308, 5) if question == "stop" else (308, 20)
        odd = asked.Among().odd
        some = [odd(600 + n, f"Odd {n}", spend, results) for n in range(listed)]
        usual = [asked.running(n, "27.00", 1) for n in range(1, judged - listed + 1)]
        found = self.ask(question, [*usual, *some])
        self.assertEqual(len(found["ads"]), listed)
        return found

    def test_it_never_says_most_if_luck_gives_half_of_the_list_or_more(self):
        for judged, listed, chance in ((80, 16, 8), (100, 19, 10), (200, 31, 20), (500, 67, 50)):
            with self.subTest(judged=judged, listed=listed):
                found = self.list_of(judged, listed)
                told = found["say"] + " ".join(found["notes"])
                self.assertNotIn("explain most of them", told)
                self.assertIn(f"about {chance} of {judged} ads", told)
                self.assertIn("half of it or more", told)
                self.assertIn("so watch them", told)
                # Somebody in a hurry reads one sentence.
                self.assertIn("luck alone", found["say"].split(". ")[0])

    def test_it_still_says_most_if_luck_gives_less_than_half(self):
        for question in ("stop", "more"):
            with self.subTest(question):
                found = self.list_of(80, 17, question)
                self.assertIn("doesn’t explain most of them", found["say"])
                self.assertIn("about 8 of 80 ads", found["say"])

    def test_the_only_running_ad_gets_one_sentence_and_not_two_that_disagree(self):
        usual = [dict(ad, running=None) for ad in asked.Among.usual]
        bad = asked.Among().odd(30, "Bad luck", 200, 2)
        said = self.ask("stop", [*usual, bad])["say"]
        self.assertNotIn("No running ad", said)
        self.assertEqual(said.count("Your only running ad"), 1)


if __name__ == "__main__":
    unittest.main()
