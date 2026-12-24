"""Where an ad loses people, next to a person's other ads. Every number is made up."""

from unittest import TestCase

from src.creative_signal import ad_steps as steps
from test_ad_groups import ad, day


def image(n, seen=10_000, clicks=200, results=20, **more):
    return ad(n, [day("50.00", seen, clicks, results)], **more)


def film(n, plays=3000, half=1500, *, ms=12_000, seen=10_000, clicks=200, **more):
    numbers = [plays, 2500, half, 900, 500]
    days = [day("50.00", seen, clicks, 20, video=numbers)]
    return ad(n, days, kind="video", ms=ms, **more)


class Steps(TestCase):
    def read(self, *ads, name="ad-001"):
        """The state of each step, and the one to look at first."""
        found = steps.steps(ads, name)
        return {row["key"]: row["state"] for row in found["steps"]}, found["first"]

    def test_the_weakest_step_is_named(self):
        others = [image(n) for n in (2, 3, 4)]
        found = steps.steps([image(1, clicks=100, results=10), *others], "ad-001")
        click, result = found["steps"]
        self.assertEqual((click["got"], click["base"]), (100, 10_000))
        self.assertEqual(
            (click["rate"], click["usual"], click["others"]), (0.01, 0.02, 3)
        )
        self.assertEqual((click["state"], found["first"]), ("weak", "click"))
        self.assertEqual(result["state"], "early")  # Only 10 results to expect.

    def test_an_image_has_two_steps_and_a_video_four(self):
        ads = [film(n) for n in range(1, 5)]
        self.assertEqual(list(self.read(*ads)[0]), ["stop", "watch", "click", "result"])
        ads = [image(n) for n in range(1, 5)]
        self.assertEqual(list(self.read(*ads)[0]), ["click", "result"])

    def test_the_farthest_from_usual_comes_first(self):
        others = [film(n) for n in (2, 3, 4)]
        found = self.read(film(1, plays=2100, half=300), *others)
        self.assertEqual(found[0]["stop"], "weak")  # 30% less, and watch 71% less.
        self.assertEqual(found, (dict(found[0], watch="weak"), "watch"))

    def test_usual_is_the_middle_so_one_big_ad_does_not_decide(self):
        others = [image(2, 900_000, 90_000), image(3), image(4)]
        found = steps.steps([image(1), *others], "ad-001")
        self.assertEqual(found["steps"][0]["usual"], 0.02)
        two = [image(2, clicks=100), image(3, clicks=300)]
        four = [*two, image(4, clicks=200), image(5, clicks=250)]
        found = steps.steps([image(1), *four], "ad-001")
        self.assertEqual(found["steps"][0]["usual"], 0.0225)

    def test_it_needs_three_others_of_the_same_kind_and_goal(self):
        others = [image(2), image(3), image(4, goal="conversion"), film(5)]
        found = steps.steps([image(1, clicks=10), *others], "ad-001")
        click = found["steps"][0]
        self.assertEqual((click["state"], click["others"]), ("few", 2))
        self.assertIsNone(click["usual"])
        self.assertIsNone(found["first"])
        nobody = [image(n, goal="") for n in range(1, 6)]
        self.assertEqual(self.read(*nobody)[0]["click"], "few")

    def test_an_ad_few_people_saw_is_no_measure(self):
        others = [image(2, 999, 0), image(3), image(4)]
        self.assertEqual(self.read(image(1), *others)[0]["click"], "few")
        others = [image(2, 1000, 20), image(3), image(4)]
        self.assertEqual(self.read(image(1), *others)[0]["click"], "usual")
        for plays, watch in ((100, "usual"), (99, "few")):
            others = [
                film(2, plays, 50, seen=1000),
                film(3, 300, 150, seen=1000),
                film(4),
            ]
            found = self.read(film(1, 1000, 500), *others)[0]
            self.assertNotEqual(found["stop"], "few")
            self.assertEqual(found["watch"], watch)
        others = [film(2, 300, 150, seen=999), film(3), film(4)]
        self.assertEqual(self.read(film(1), *others)[0]["stop"], "few")

    def test_too_little_data_is_said(self):
        others = [image(n) for n in (2, 3, 4)]
        click = lambda *numbers: self.read(image(1, *numbers), *others)[0]["click"]
        self.assertEqual(click(1000, 15, 1), "early")  # 20 to expect, 5 fewer.
        self.assertEqual(click(1000, 12, 1), "early")
        self.assertEqual(click(1000, 11, 1), "weak")  # Chance hardly makes that.
        self.assertEqual(click(1250, 24, 1), "usual")  # 25 to expect are enough.
        self.assertEqual(click(1200, 23, 1), "early")
        self.assertEqual(click(100_000, 1600, 1), "weak")  # Exactly a fifth less.
        self.assertEqual(click(100_000, 1601, 1), "usual")
        self.assertEqual(click(100_000, 2400, 1), "strong")

    def test_only_videos_of_a_similar_length_are_compared_for_watching(self):
        long = [film(n, ms=20_000) for n in (2, 3, 4)]
        found = steps.steps([film(1), *long], "ad-001")["steps"]
        self.assertEqual([row["state"] for row in found][:2], ["usual", "few"])
        self.assertEqual([row["others"] for row in found][:2], [3, 0])
        # Half of a very short video comes before its third second.
        short = [film(n, ms=5_999) for n in range(1, 5)]
        self.assertNotIn("watch", self.read(*short)[0])
        unknown = [film(n, ms=None) for n in range(1, 5)]
        self.assertNotIn("watch", self.read(*unknown)[0])

    def test_a_page_that_works_for_other_ads_is_not_to_blame(self):
        """People go on from the same page after other ads. So look at the promise."""
        weak = image(1, clicks=1000, results=40)
        others = [image(n, clicks=1000, results=100) for n in (2, 3, 4)]
        for one in (weak, *others):
            one["versions"][0]["page"] = "kiln.example/a"
        found = lambda: steps.steps([weak, *others], "ad-001")
        self.assertEqual((found()["first"], found()["page_works"]), ("result", True))
        # One other ad on this page is too few to say that.
        for one in others[:2]:
            one["versions"][0]["page"] = "kiln.example/b"
        self.assertFalse(found()["page_works"])
        others[0]["versions"][0]["page"] = "kiln.example/a"
        self.assertTrue(found()["page_works"])
        for one in (weak, *others):
            one["versions"][0]["page"] = "none"
        self.assertFalse(found()["page_works"])

    def test_a_page_where_nobody_goes_on_may_be_to_blame(self):
        weak = image(1, clicks=1000, results=40)
        same = [image(n, clicks=1000, results=50) for n in (2, 3)]
        others = [image(n, clicks=1000, results=100) for n in (4, 5, 6)]
        for one in (weak, *same):
            one["versions"][0]["page"] = "kiln.example/a"
        found = steps.steps([weak, *same, *others], "ad-001")
        self.assertEqual((found["first"], found["page_works"]), ("result", False))

    def test_the_first_step_does_not_sound_like_stopping_an_ad(self):
        self.assertEqual(steps.SAID["stop"]["title"], "First 3 seconds")

    def test_lengths(self):
        found = [steps.length_group(ms) for ms in (None, 5999, 6000, 15000, 15001)]
        self.assertEqual(found, [None, None, 0, 0, 1])
        found = [steps.length_group(ms) for ms in (30000, 30001, 60000, 60001)]
        self.assertEqual(found, [1, 2, 2, 3])

    def test_a_missing_number_is_left_out_on_both_sides(self):
        one = film(1)
        one["daily"]["2026-10-02"] = day("50.00", 10_000, None, 20)
        one["daily"]["2026-10-03"] = day(
            "50.00", 10_000, 200, None, video=[None, None, 5, None, None]
        )
        one["versions"][0]["on"] = list(one["daily"])
        found = steps.steps([one], "ad-001")["steps"]
        self.assertEqual(
            {row["key"]: (row["got"], row["base"]) for row in found},
            dict(stop=(3000, 10_000), watch=(1500, 3000))
            | dict(click=(400, 20_000), result=(20, 200)),
        )

    def test_a_day_that_may_hide_a_result_keeps_that_step_open(self):
        one = image(1)
        one["daily"]["2026-10-02"] = day("50.00", 10_000, 200, None, unknown=True)
        one["versions"][0]["on"] = list(one["daily"])
        others = [image(n) for n in (2, 3, 4)]
        found = steps.steps([one, *others], "ad-001")["steps"][1]
        self.assertEqual((found["state"], found["rate"]), ("open", None))
        # It is no measure for the others either.
        self.assertEqual(self.read(*others, one, name="ad-002")[0]["result"], "few")

    def test_steps_without_numbers_are_not_there(self):
        plain = [ad(n, [day()], kind="video") for n in range(1, 5)]
        self.assertEqual(list(self.read(*plain)[0]), ["click"])
        self.assertEqual(self.read(ad(1, [])), ({}, None))
        self.assertIsNone(steps.steps([image(1)], "ad-009"))

    def test_nothing_to_measure_against(self):
        others = [image(n, clicks=200, results=0) for n in (2, 3, 4)]
        found = steps.steps([image(1), *others], "ad-001")["steps"][1]
        self.assertEqual((found["state"], found["others"]), ("none", 3))

    def test_how_far_people_watched(self):
        found = steps.steps([film(1)], "ad-001")["watched"]
        self.assertEqual(found, [10_000, 3000, 2500, 1500, 900, 500])
        self.assertIsNone(steps.steps([image(1)], "ad-001")["watched"])

    def test_a_point_nobody_reached_does_not_hide_the_others(self):
        one = film(1)
        one["daily"]["2026-10-02"] = day(video=[None, 90, 80, 70, 60])
        one["daily"]["2026-10-03"] = day(impressions=None, video=[300, 90, 80, 70, 60])
        for row in one["daily"].values():
            row["video"][4] = None  # Meta leaves it out, and nothing proves a zero.
        found = steps.steps([one], "ad-001")["watched"]
        self.assertEqual(found, [10_000, 3000, 2500, 1500, 900, None])

        for row in one["daily"].values():
            row["impressions"] = None
        self.assertIsNone(steps.steps([one], "ad-001")["watched"])

    def test_every_step_has_words(self):
        for key in steps.STEPS:
            self.assertRegex(steps.SAID[key]["title"], "^[A-Z]")
            for kind in ("video", "image"):
                self.assertTrue(steps.change(key, kind).endswith("."))
        for state in ("weak", "strong", "usual", "early", "few", "none", "open"):
            self.assertIn(state, steps.STATES)
