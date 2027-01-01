"""Ads grouped by what they say and how they look, with honest totals. All fictional."""

from decimal import Decimal
from unittest import TestCase

from src.creative_signal import ad_days as time
from src.creative_signal import ad_groups as groups
from src.creative_signal.contracts import ROOT, longer_list, read

GUIDE = groups.plain_guide()
BRAND = dict(
    needs={
        "first_visit": "What happens in my first class?",
        "choose_clay": "Which clay suits me?",
        "not_sorted": "Not sorted yet",
    },
    audiences=["first_timers", "regulars"],
    themes=["orientation", "materials"],
    locations={"harbour": {}, "hillside": {}},
    audience_labels={"first_timers": "People who never touched clay"},
    theme_labels={"orientation": "Orientation"},
)


def day(spend="10.00", impressions=1000, clicks=20, leads=None, **more):
    return dict(
        spend=spend, impressions=impressions, clicks=clicks, leads=leads, **more
    )


PHOTO = 0x324D4D8E4C4D4C30


def ad(n, days, *, labels=None, look=None, running=True, **more):
    """An ad with one version. `labels` is value by axis, or (state, value)."""
    found = {}
    for axis, value in (labels or {}).items():
        state, value = value if isinstance(value, tuple) else ("sure", value)
        found[axis] = dict(value=value, state=state, seen=[])
    part = look is not None and dict(
        media="image", dhash64=f"{look:016x}", sha256=f"{n:064x}"
    )
    version = dict(
        name=f"ad-{n:03d}",
        n=1,
        format=more.get("kind", "static"),
        parts=[part] if part else [],
        labels=found if labels is not None else None,
        sums=groups.sums(days),
        mixed=None,
        ready=True,
    )
    daily = {f"2026-10-{k:02d}": d for k, d in enumerate(days, 1)}
    daily = more.pop("daily", daily)
    since, created = more.pop("since", "2026-10-01"), more.pop("created", "")
    version.update(on=list(daily), days=len(daily), sums=groups.sums(daily.values()))
    return dict(
        ad=f"ad-{n:03d}",
        campaign=more.pop("campaign", ""),
        running=running,
        versions=[version],
        daily=daily,
        mixed=None,
        began=time.began(daily, since, created),
        kind=more.pop("kind", "static"),
        goal=more.pop("goal", "consideration"),
        ms=more.pop("ms", None),
        **more,
    )


class Guide(TestCase):
    def test_every_label_a_person_sees_has_a_sentence(self):
        tax, _ = longer_list()
        choices = {**tax["axes"], **tax["frames"]}
        for axis, *_ in groups.PAGES:
            if isinstance(choices.get(axis), list):
                with self.subTest(axis):
                    self.assertEqual(set(GUIDE[axis]), set(choices[axis]))
                    self.assertEqual(len(set(GUIDE[axis].values())), len(choices[axis]))
                    for text in GUIDE[axis].values():
                        self.assertRegex(text, r"^[A-Z].{5,70}\.$")

    def test_the_shorter_lists_need_no_other_sentence(self):
        for name in ("focus", "taxonomy", "strategy"):
            tax = read(ROOT / f"config/{name}.json")
            for axis, values in {**tax["axes"], **tax["frames"]}.items():
                if axis in GUIDE:
                    self.assertLessEqual(set(values), set(GUIDE[axis]), (name, axis))


class Pages(TestCase):
    """The pages besides the first two parts of the menu, and what nobody tried yet."""

    def page(self, key, ads, choices=None):
        found = groups.axes(ads, BRAND, GUIDE, choices)
        return next((page for page in found if page["key"] == key), None)

    def test_five_pages_stand_apart_under_more(self):
        found = groups.axes([ad(1, [day()])], BRAND, GUIDE)
        more = [page["key"] for page in found if page["side"] == "more"]
        self.assertEqual(
            more,
            [
                "awareness_cue",
                "story_structure",
                "speaker_role",
                "visual_device",
                "page",
            ],
        )
        self.assertEqual({page["side"] for page in found}, {"say", "look", "more"})

    def test_a_shorter_list_has_no_page_for_what_it_cannot_say(self):
        choices = groups.choices(BRAND, read(ROOT / "config/taxonomy.json"))
        self.assertIsNone(self.page("awareness_cue", [ad(1, [day()])], choices))
        self.assertIsNotNone(self.page("hook_tactic", [ad(1, [day()])], choices))
        self.assertIsNotNone(self.page("page", [ad(1, [day()])], choices))

    def test_a_page_says_what_no_ad_has_tried(self):
        choices = groups.choices(BRAND, longer_list()[0])
        ads = [
            ad(1, [day()], labels={"awareness_cue": "problem", "offer_type": "none"}),
            ad(2, [day()], labels={"awareness_cue": ("check", "decision")}),
        ]
        left = self.page("awareness_cue", ads, choices)["left"]
        names = [row["name"] for row in left]
        self.assertEqual(names, ["Unaware", "Solution aware", "Product aware"])
        self.assertTrue(all(row["about"] for row in left))
        offers = [r["value"] for r in self.page("offer_type", ads, choices)["left"]]
        self.assertIn("giveaway", offers)
        self.assertFalse({"none", "other", "unclear"} & set(offers))
        questions = [ad(1, [day()], labels={"need": "first_visit"})]
        left = self.page("need", questions, choices)["left"]
        self.assertEqual([row["value"] for row in left], ["choose_clay"])
        formats = self.page("format", ads, choices)["left"]
        self.assertEqual([row["value"] for row in formats], ["carousel", "video"])

    def test_nothing_counts_as_untried_before_there_are_labels(self):
        choices = groups.choices(BRAND, longer_list()[0])
        self.assertEqual(
            self.page("hook_tactic", [ad(1, [day()])], choices)["left"], []
        )

    def test_ads_are_grouped_by_the_page_they_lead_to(self):
        ads = [ad(n, [day()]) for n in range(1, 6)]
        for one, more in zip(
            ads,
            (
                dict(host="kiln.example", page="kiln.example/classes"),
                dict(host="kiln.example", page="kiln.example/classes"),
                dict(host="kiln.example"),  # Loaded before the kit kept the page.
                dict(host="none", page="none"),
                dict(host=""),
            ),
        ):
            one["versions"][0].update(more)
        found = {g["value"]: g["count"] for g in self.page("page", ads)["groups"]}
        self.assertEqual(
            found, {"kiln.example/classes": 2, "kiln.example": 1, "@nolink": 2}
        )

    def test_a_choice_of_days_changes_no_name_and_no_idea(self):
        """The page keeps them too, whatever days someone looks at."""
        ads = [ad(1, [day()], labels={"need": "first_visit"}), ad(2, [day()])]
        ads[0]["versions"][0].update(page="kiln.example/a")
        ads[1]["versions"][0].update(page="clay.example/b")
        choices = groups.choices(BRAND, longer_list()[0])
        found = groups.axes(ads[:1], BRAND, GUIDE, choices, every=ads)
        name = next(p for p in found if p["key"] == "page")["groups"][0]["name"]
        self.assertEqual(name, "kiln.example/a")
        found = groups.axes(ads[1:], BRAND, GUIDE, choices, every=ads)
        left = next(p for p in found if p["key"] == "need")["left"]
        self.assertEqual([row["value"] for row in left], ["choose_clay"])


class Totals(TestCase):
    def test_a_total_adds_the_days_and_divides_once(self):
        a = groups.sums([day("10.00", 1000, 10, 1), day("20.00", 1000, 30, 2)])
        b = groups.sums([day("30.00", 2000, 40, 3)])
        found = groups.total([a, b])
        self.assertEqual(found["spend"], "60.00")
        self.assertEqual(found["results"], 6)
        self.assertEqual(found["each"], "10.00")
        self.assertEqual(found["ctr"], 80 / 4000)

    def test_a_day_nobody_has_a_number_for_leaves_the_cost_open(self):
        found = groups.total([groups.sums([day(leads=2), day(unknown=True)])])
        self.assertEqual((found["results"], found["each"]), (2, None))
        self.assertEqual(found["unknown"], 1)

    def test_no_results_at_all_is_not_a_zero(self):
        found = groups.total([groups.sums([day(), day()])])
        self.assertIsNone(found["results"])
        self.assertIsNone(found["each"])

    def test_none_counted_has_no_cost(self):
        found = groups.total([groups.sums([day(leads=0)])])
        self.assertEqual((found["results"], found["each"]), (0, None))

    def test_the_cost_leaves_out_spend_on_days_without_a_count(self):
        found = groups.total([groups.sums([day("10.00", leads=2), day("90.00")])])
        self.assertEqual((found["spend"], found["each"]), ("100.00", "5.00"))

    def test_click_rate_uses_only_days_with_both_numbers(self):
        found = groups.total([groups.sums([day(clicks=None), day(clicks=30)])])
        self.assertEqual(found["ctr"], 0.03)
        none = groups.total([groups.sums([day(clicks=None)])])
        self.assertIsNone(none["ctr"])


class Groups(TestCase):
    def setUp(self):
        self.ads = [
            ad(1, [day("10.00", leads=1)], labels={"messaging_theme": "orientation"}),
            ad(2, [day("60.00", leads=2)], labels={"messaging_theme": "materials"}),
            ad(3, [day("20.00", leads=1)], labels={"messaging_theme": "orientation"}),
            ad(4, [day("5.00")], labels={"messaging_theme": ("unclear", "unclear")}),
            ad(5, [day("4.00")], labels={"messaging_theme": ("check", "materials")}),
            ad(6, [day("1.00")]),
        ]

    def of(self, axis, ads=None, brand=BRAND):
        ads = self.ads if ads is None else ads
        return {
            g["value"]: g
            for g in next(
                a for a in groups.axes(ads, brand, GUIDE) if a["key"] == axis
            )["groups"]
        }

    def test_every_ad_is_in_exactly_one_group(self):
        found = self.of("messaging_theme")
        names = [name for g in found.values() for name in g["ads"]]
        self.assertEqual(sorted(names), [f"ad-{n:03d}" for n in range(1, 7)])
        self.assertEqual(sum(Decimal(g["spend"]) for g in found.values()), 100)
        self.assertAlmostEqual(sum(g["share"] for g in found.values()), 1)

    def test_groups_come_by_spend_and_loose_ends_come_last(self):
        found = list(self.of("messaging_theme"))
        self.assertEqual(
            found, ["materials", "orientation", "@unclear", "@check", "@none"]
        )

    def test_a_label_nobody_checked_does_not_count_for_its_group(self):
        found = self.of("messaging_theme")
        self.assertEqual(found["materials"]["ads"], ["ad-002"])
        self.assertEqual(found["@check"]["ads"], ["ad-005"])

    def test_a_question_shows_its_whole_sentence(self):
        ads = [ad(1, [day()], labels={"need": "first_visit"})]
        self.assertEqual(
            self.of("need", ads)["first_visit"]["name"],
            "What happens in my first class?",
        )

    def test_a_name_and_its_description(self):
        ads = [
            ad(1, [day()], labels={"intended_audience": "first_timers"}),
            ad(2, [day()], labels={"messaging_theme": "orientation"}),
            ad(3, [day()], labels={"hook_tactic": "question"}),
        ]
        who = self.of("intended_audience", ads)["first_timers"]
        self.assertEqual(
            (who["name"], who["about"]),
            ("First timers", "People who never touched clay"),
        )
        # A label that only repeats the name says nothing more.
        self.assertEqual(self.of("messaging_theme", ads)["orientation"]["about"], "")
        self.assertIn("question", self.of("hook_tactic", ads)["question"]["about"])

    def test_what_goes_with_a_group(self):
        both = dict(messaging_theme="orientation")
        ads = [
            ad(1, [day("5.00")], labels=dict(both, hook_tactic="question")),
            ad(2, [day("6.00")], labels=dict(both, hook_tactic="question")),
            ad(3, [day("9.00", leads=3)], labels=dict(both, hook_tactic="number")),
            ad(4, [day()], labels=dict(both, hook_tactic=("check", "number"))),
            ad(5, [day()], labels=dict(hook_tactic="number")),
        ]
        found = groups.together(ads, "messaging_theme", "orientation", BRAND, GUIDE)
        self.assertEqual(list(found), ["hook_tactic"])
        self.assertEqual(
            [(r["name"], r["ads"], r["spend"]) for r in found["hook_tactic"]],
            [
                ("Number", ["ad-003"], "9.00"),
                ("Question", ["ad-002", "ad-001"], "11.00"),
            ],
        )
        self.assertEqual(found["hook_tactic"][0]["each"], "3.00")

    def test_an_edited_ad_counts_its_days_under_each_version(self):
        one = ad(1, [day("10.00")], labels={"messaging_theme": "orientation"})
        newer = ad(1, [day("7.00")], labels={"messaging_theme": "materials"})
        newer["versions"][0].update(name="ad-001-v2", n=2)
        one["versions"] += newer["versions"]
        found = self.of("messaging_theme", [one])
        self.assertEqual(found["orientation"]["spend"], "10.00")
        self.assertEqual(found["materials"]["spend"], "7.00")

    def test_the_format_needs_no_label(self):
        self.assertEqual(self.of("format")["static"]["count"], 6)
        self.assertEqual(self.of("format")["static"]["name"], "Image")

    def test_an_ad_meta_mixes_is_in_no_group(self):
        self.ads[0]["versions"][0].update(mixed="mixed", ready=False, labels=None)
        found = self.of("messaging_theme")
        self.assertNotIn("ad-001", [n for g in found.values() for n in g["ads"]])
        self.assertIn(
            "ad-001", [n for g in self.of("format").values() for n in g["ads"]]
        )


class Variety(TestCase):
    def test_nearly_the_same_picture_counts_once(self):
        ads = [
            ad(1, [day("50.00")], labels={}, look=PHOTO),
            ad(2, [day("30.00")], labels={}, look=PHOTO ^ 0x3F),  # Another place name.
            ad(3, [day("20.00")], labels={}, look=PHOTO ^ 0x7FF00000),  # Another photo.
        ]
        found = groups.variety(ads, BRAND, GUIDE)
        self.assertEqual(found["pictures"], 2)
        self.assertEqual(found["alike"][0]["ads"], ["ad-001", "ad-002"])
        self.assertEqual(found["alike"][0]["share"], 0.8)

    def test_a_row_of_small_steps_does_not_tie_two_pictures_together(self):
        # Each 8 from the one before it.
        looks = [PHOTO, PHOTO ^ 0xFF, PHOTO ^ 0xFFFF]
        ads = [ad(n, [day()], labels={}, look=k) for n, k in enumerate(looks, 1)]
        self.assertEqual(groups.variety(ads, BRAND, GUIDE)["pictures"], 2)

    def test_ads_that_say_the_same_thing_count_once(self):
        same = dict(need="first_visit", intended_audience="first_timers")
        ads = [
            # An unsure reason to care doesn't hide that these two say the same.
            ad(1, [day()], labels=dict(same, angle=("check", "proof"))),
            ad(2, [day()], labels=same),
            ad(3, [day()], labels=dict(same, need="choose_clay")),
            ad(4, [day()], labels={"hook_tactic": "question"}),  # Nothing to compare.
        ]
        found = groups.variety(ads, BRAND, GUIDE)
        self.assertEqual(found["messages"], 2)
        self.assertEqual(found["same_message"][0]["ads"], ["ad-001", "ad-002"])
        self.assertEqual(
            found["same_message"][0]["says"],
            ["What happens in my first class?", "First timers"],
        )
        self.assertEqual(found["message_unknown"], 1)

    def test_an_unsure_label_is_one_row_for_all_its_ads(self):
        unsure = {"angle": ("check", "proof")}
        ads = [ad(n, [day()], labels=dict(unsure)) for n in (1, 2, 3)]
        for one in ads:
            one["versions"][0]["labels"]["angle"]["why"] = "Not sure."
        ads.append(ad(4, [day()], labels={"angle": "proof"}))
        rows = groups.to_check(ads, BRAND, GUIDE)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["ads"], ["ad-001", "ad-002", "ad-003"])
        self.assertEqual(
            (rows[0]["title"], rows[0]["name"]), ("Reasons to care", "Proof")
        )

    def test_what_has_no_ad_yet(self):
        ads = [ad(1, [day()], labels=dict(need="first_visit"))]
        found = groups.variety(ads, BRAND, GUIDE)["open"]
        self.assertEqual(found["need"], ["Which clay suits me?"])
        self.assertEqual(found["intended_audience"], ["First timers", "Regulars"])
        self.assertEqual(found["format"], ["Carousel", "Video"])

    def test_the_table_shows_who_gets_which_answer_and_what_they_know(self):
        one = dict(need="first_visit", intended_audience="first_timers")
        ads = [
            ad(1, [day("40.00")], labels=dict(one, awareness_cue="problem")),
            ad(2, [day("20.00")], labels=dict(one, awareness_cue="situation")),
            ad(3, [day("20.00")], labels=dict(one, awareness_cue=("check", "problem"))),
            ad(4, [day("10.00")], labels=dict(one, need="choose_clay")),
            ad(5, [day("10.00")], labels=dict(need="choose_clay")),
        ]
        found = groups.variety(ads, BRAND, GUIDE)["grid"]
        self.assertEqual(found["columns"], ["First timers", "Regulars"])
        first, clay = found["rows"]
        self.assertEqual(first["name"], "What happens in my first class?")
        cell, empty = first["cells"]
        self.assertIsNone(empty)
        self.assertEqual((cell["count"], round(cell["share"], 4)), (3, 0.8))
        self.assertEqual(
            [(name, round(part, 4)) for name, part in cell["knows"]],
            [("Unaware", 0.2), ("Problem aware", 0.4), ("Not clear", 0.2)],
        )
        self.assertEqual(clay["cells"][0]["knows"], [["Not clear", 0.1]])
        self.assertEqual((found["missing"], round(found["apart"], 4)), (1, 0.1))
        # The last ad answers this question too. Only who it speaks to isn't clear.
        self.assertEqual([row["open"] for row in found["rows"]], [[], ["ad-005"]])

    def test_the_table_waits_for_labels(self):
        self.assertIsNone(groups.variety([ad(1, [day()])], BRAND, GUIDE)["grid"])
        one = dict(need="first_visit", intended_audience="first_timers")
        # A workspace whose list has no such label leaves that line out.
        plain = groups.variety([ad(1, [day()], labels=one)], BRAND, GUIDE)["grid"]
        self.assertEqual(plain["rows"][0]["cells"][0]["knows"], [])

    def test_nothing_is_called_open_before_there_are_labels(self):
        found = groups.variety([ad(1, [day()])], BRAND, GUIDE)["open"]
        self.assertEqual(list(found), ["format"])


class Time(TestCase):
    def days(self, first, count, **values):
        return {f"2026-10-{first + k:02d}": day(**values) for k in range(count)}

    def test_a_short_load_shows_days(self):
        ads = [ad(1, [day("5.00")] * 7), ad(2, [day("5.00")] * 7)]
        found = time.over_time(ads)
        self.assertEqual((found["by"], len(found["rows"])), ("day", 7))
        self.assertEqual(found["rows"][0]["spend"], "10.00")

    def test_a_long_load_shows_full_weeks_back_from_the_last_day(self):
        found = time.over_time([ad(1, [], daily=self.days(1, 17, spend="1.00"))])
        self.assertEqual(found["by"], "week")
        rows = [(r["first"], r["last"], r["days"], r["spend"]) for r in found["rows"]]
        self.assertEqual(
            rows,
            [
                ("2026-10-01", "2026-10-03", 3, "3.00"),
                ("2026-10-04", "2026-10-10", 7, "7.00"),
                ("2026-10-11", "2026-10-17", 7, "7.00"),
            ],
        )

    def test_changes_need_two_full_weeks(self):
        rising = {**self.days(1, 7, spend="10.00"), **self.days(8, 7, spend="15.00")}
        steady = self.days(1, 14, spend="10.00")
        fresh = self.days(9, 6, spend="10.00")
        ads = [
            ad(1, [], daily=rising),
            ad(2, [], daily=steady),
            ad(3, [], daily=fresh),
            ad(4, [], daily=steady, running=False),
        ]
        found = time.changes(ads, time.periods(time.loaded(ads)))
        self.assertEqual(found["ad-001"], dict(kind="up", spend=0.5))
        self.assertEqual(found["ad-002"], dict(kind="steady", spend=0.0))
        self.assertEqual(found["ad-003"]["kind"], "new")
        self.assertEqual(found["ad-004"]["kind"], "off")
        short = [ad(1, [], daily=self.days(1, 13))]
        self.assertEqual(time.changes(short, time.periods(time.loaded(short))), {})
