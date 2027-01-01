"""“What did my tests show so far?” gets one answer, and only from what is saved."""

from unittest import main

import test_frozen_briefs as frozen


class Learned(frozen.Account):
    def ask(self):
        return self.kit("ask-ads", "learned")

    def test_without_a_chosen_brief_it_is_an_answer_and_no_error(self):
        found = self.ask()
        self.assertEqual((found["cards"], found["saved"]), ([], False))
        self.assertIn("No brief with a cost goal is chosen", found["say"])

    def test_a_chosen_brief_without_a_result_is_named(self):
        self.begin()
        found = self.ask()
        self.assertEqual(found["say"], "1 without a saved result.")
        self.assertEqual([row["id"] for row in found["waiting"]], ["brief-001"])

    def test_it_counts_each_state_and_follows_a_withdrawal(self):
        self.begin(self.idea(1), self.idea(2))
        self.ran({3: 5})
        self.save()
        before = self.history.read_bytes()
        found = self.ask()
        states = {card["id"]: card["state"] for card in found["cards"]}
        self.assertEqual(states, {"brief-001": "worked"})
        self.assertEqual([row["id"] for row in found["waiting"]], ["brief-002"])
        self.assertEqual(found["say"], "1 worked, 1 without a saved result.")
        self.assertIn("own memory", " ".join(found["rules"]))
        self.assertEqual(self.history.read_bytes(), before, "Asking saves nothing.")
        self.withdraw()
        states = {card["id"]: card["state"] for card in self.ask()["cards"]}
        self.assertEqual(states["brief-001"], "withdrawn")
        self.assertNotIn("worked", self.ask()["say"])

    def test_days_or_an_ad_make_no_sense_here(self):
        for more in (("--days", "7"), ("--ad", "ad-001")):
            with self.subTest(more), self.assertRaises(ValueError):
                self.kit("ask-ads", "learned", *more)


if __name__ == "__main__":
    main()
