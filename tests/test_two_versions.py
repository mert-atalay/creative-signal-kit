"""An edited ad: its versions add up to one ad, and each name goes with its own numbers."""

from unittest import TestCase, main

from page_numbers import looks
from src.creative_signal import ad_ideas, ad_patterns
from src.creative_signal import ad_status as status
from src.creative_signal.ad_groups import sums, total
from test_ad_groups import BRAND, GUIDE, ad, day
from test_clear_results import page

ONE = dict(messaging_theme="orientation", visual_format="still_scene")
OTHER = dict(messaging_theme="material", visual_format="step_sequence")


def edited(n, first, second, labels):
    """One ad with two versions that never share a day."""
    one = ad(n, first + second, labels=labels)
    days, version = list(one["daily"]), one["versions"][0]
    parts = (1, days[: len(first)]), (2, days[len(first) :])
    one["versions"] = [
        dict(
            version,
            name=f"ad-{n:03d}-v{k}",
            n=k,
            on=on,
            days=len(on),
            sums=sums(one["daily"][at] for at in on),
        )
        for k, on in parts
    ]
    return one


class Ideas(TestCase):
    def ideas(self, first, second):
        ads = [
            edited(1, first, second, ONE),
            ad(2, [day("200.00", leads=10)] * 14, labels=OTHER),
        ]
        settings = dict(minimum="50", currency="USD")
        rule = status.rule(ads, settings)
        here = ad_ideas.by_look(ads, rule, BRAND, GUIDE)["ideas"]
        there = looks([(page(ads, dict(minimum="50")), {})])[0]["looks"]["ideas"]
        best = lambda found: [one["message"] or one["seen"] for one in found]
        named = lambda found: {(one["ad"], one["each"]) for one in best(found)}
        self.assertEqual(named(here), named(there), "Python and the page agree.")
        return named(here)

    def test_a_worse_new_version_gives_no_idea(self):
        """Version 1 was cheap. What runs now costs more, so nothing should copy it."""
        cheap, dear = [day("50.00", leads=10)] * 10, [day("50.00", leads=1)] * 10
        self.assertEqual(self.ideas(cheap, dear), set())

    def test_a_good_new_version_speaks_with_its_own_cost(self):
        dear, cheap = [day("50.00", leads=1)] * 10, [day("50.00", leads=10)] * 10
        self.assertEqual(self.ideas(dear, cheap), {("ad-001-v2", "5.00")})

    def test_a_version_that_is_too_new_leaves_the_word_to_the_one_before(self):
        cheap = [day("50.00", leads=10)] * 10
        self.assertEqual(self.ideas(cheap, [day("4.00", leads=0)]), {("ad-001-v1", "5.00")})


class Days(TestCase):
    def test_the_days_of_both_versions_count_in_a_group(self):
        """Seven measured days each are fourteen for the ad, in its card and in its group."""
        good = [day("100.00", leads=20)] * 7
        ads = [
            edited(1, [day("100.00")] * 3 + good, good, ONE),
            *[ad(n, [day("100.00", leads=5)] * 14, labels=OTHER) for n in range(2, 8)],
        ]
        rule = status.rule(ads, dict(currency="USD"))
        card = status.of(total([sums(ads[0]["daily"].values())]), rule, "ad-001")
        self.assertEqual(card["key"], "good")
        group = ad_patterns.judge(ads, rule)(
            [("ad-001", version["sums"]) for version in ads[0]["versions"]]
        )
        self.assertEqual((group["tally"]["good"], group["judged"]), (1, 1))
        rows = looks([(page(ads), {})])[0]["pages"]["messaging_theme"]
        (there,) = [row["status"] for row in rows if row["value"] == "orientation"]
        self.assertEqual(there["says"], group["says"])

    def test_two_ads_with_a_week_each_are_still_too_short(self):
        """Only the days of one ad add up. Two ads never become one long one."""
        week = [day("100.00")] * 3 + [day("100.00", leads=20)] * 7
        ads = [ad(n, week, labels=ONE) for n in (1, 2)]
        ads += [ad(n, [day("100.00", leads=5)] * 14, labels=OTHER) for n in range(3, 9)]
        rule = status.rule(ads, dict(currency="USD"))
        group = ad_patterns.judge(ads, rule)(
            [(one["ad"], one["versions"][0]["sums"]) for one in ads[:2]]
        )
        self.assertEqual(group["judged"], 0)


if __name__ == "__main__":
    main()
