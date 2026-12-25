"""An ad that changed while it ran: each result belongs to the version that got it."""

import json
from decimal import Decimal
from shutil import which
from unittest import TestCase, skipUnless

from pottery import BOOKINGS, DOOR, EXAMPLE, Studio, of
from src.creative_signal import ad_days as days
from src.creative_signal import ad_groups as groups
from src.creative_signal import ad_steps as steps
from src.creative_signal.ad_store import could_run, owner
from test_ad_groups import BRAND, GUIDE, ad, day

CHANGED = "2026-10-19"


def won(rows):
    """Door gets 4 bookings a day before its edit, and none after it."""
    for row in rows:
        if of(row, DOOR):
            row[BOOKINGS] = "4" if row["Day"] < CHANGED else "0"


class One(Studio):
    """A question about one version."""

    def setUp(self):
        super().setUp()
        self.edit("results.csv", won)
        self.load()

    def test_a_version_only_has_its_own_days(self):
        whole = self.ask("ad", "--ad", "ad-001")
        first = self.ask("ad", "--ad", "ad-001-v1")
        second = self.ask("ad", "--ad", "AD-001-V2")
        spent = [row["ad"]["spend"] for row in (whole, first, second)]
        self.assertEqual(spent, ["USD 578.64", "USD 295.41", "USD 266.85"])
        self.assertEqual(second["ad"]["results"], 0)
        self.assertEqual(second["ad"]["ad"], "ad-001-v2")
        self.assertEqual(second["ad"]["status"], "Costs more")
        self.assertIn("Door, version 2", second["say"])
        self.assertIn("Oct 19 isn’t in it", second["say"])
        # The whole ad says how each version did.
        self.assertEqual(
            [(row["ad"], row["spend"]) for row in whole["versions"]],
            [("ad-001-v1", "USD 295.41"), ("ad-001-v2", "USD 266.85")],
        )

    def test_the_days_before_belong_to_the_same_version(self):
        found = self.ask("ad", "--ad", "ad-001-v2", "--days", "5")["lately"]
        self.assertEqual(found["before"]["results"], 0)
        # The seven days before the last seven begin with the day of the change.
        found = self.ask("ad", "--ad", "ad-001-v2", "--days", "7")["lately"]
        self.assertIsNone(found)

    def test_a_version_that_is_not_there_is_refused(self):
        with self.assertRaisesRegex(ValueError, "ad-001-v1, ad-001-v2"):
            self.ask("ad", "--ad", "ad-001-v999")
        with self.assertRaisesRegex(ValueError, "didn’t run"):
            self.ask("ad", "--ad", "ad-001-v2", "--to", "2026-10-18")

    def test_a_name_can_end_like_a_version(self):
        self.edit(
            "ads.csv",
            lambda rows: [
                r | ({"Ad name": "Mug-v2"} if r["Ad name"] == "Mug" else {})
                for r in rows
            ],
        )
        self.load("2026-11-03")
        self.assertEqual(self.ask("ad", "--ad", "mug-v2")["ad"]["ad"], "ad-007")

    def test_more_money_goes_by_the_version_that_runs(self):
        found = self.ask("more")
        self.assertNotIn("ad-001", [row["ad"][:6] for row in found["ads"]])
        self.assertEqual([row["ad"] for row in found["left_out"]], ["ad-001"])
        self.assertIn("the version that runs now", found["say"])
        found = self.ask("stop")
        row = next(row for row in found["ads"] if row["ad"].startswith("ad-001"))
        self.assertEqual((row["ad"], row["spend"]), ("ad-001-v2", "USD 266.85"))
        self.assertEqual(row["whole_ad"]["cost_per_result"], "USD 10.33")

    def test_the_answer_about_the_ad_names_the_version_that_runs(self):
        said = self.ask("ad", "--ad", "Door")["say"]
        self.assertIn("Door, all versions together: Works well.", said)
        self.assertIn("The version that runs now costs more.", said)
        self.assertIn("No result came of it yet.", said)
        self.assertNotIn(
            "version that runs", self.ask("ad", "--ad", "ad-001-v2")["say"]
        )
        self.assertNotIn("version that runs", self.ask("ad", "--ad", "Mug")["say"])

    def test_a_new_version_with_little_spend_gets_no_more_money_yet(self):
        """The good days were another version's, so they are no reason for this one."""
        found = self.ask("more", "--to", "2026-10-22")
        self.assertNotIn("ad-001", [row["ad"][:6] for row in found["ads"]])
        row = next(row for row in found["left_out"] if row["ad"] == "ad-001")
        self.assertEqual(row["running_version"]["status"], "Too early to say")
        self.assertIn("too early", found["say"])


class Briefs(Studio):
    def setUp(self):
        super().setUp()
        self.edit("results.csv", won)
        self.load()
        self.label()

    def give(self, name):
        brief = json.loads((EXAMPLE / "briefs.json").read_text("utf8"))["briefs"][0]
        brief |= dict(based_on=[name], evidence="own_result")
        path = self.home / "ideas.json"
        path.write_text(json.dumps({"briefs": [brief]}), encoding="utf8")
        self.run_kit("next-briefs", "--briefs", path, "--assistant", "example")
        saved = json.loads((self.workspace / "ads/briefs.json").read_text("utf8"))
        return (saved["briefs"] if isinstance(saved, dict) else saved)[-1]

    def test_a_brief_stands_on_the_version_it_names(self):
        with self.assertRaisesRegex(ValueError, r"ad-001-v2 \(no cost per result\)"):
            self.give("ad-001-v2")
        with self.assertRaisesRegex(ValueError, "There is no ad-001-v3"):
            self.give("ad-001-v3")

    def test_the_first_version_can_be_named(self):
        self.assertIn("version 1", self.give("ad-001-v1")["finish"]["works"])

    def test_the_list_for_the_assistant_tells_the_versions_apart(self):
        listed = self.run_kit("next-briefs")
        names = [
            n for rows in listed["groups"].values() for g in rows for n in g["which"]
        ]
        self.assertIn("ad-001-v1", names)
        self.assertIn("ad-001-v2", names)
        self.assertNotIn("ad-001", names)


class Kinds(Studio):
    """The format, the page and the length are the ones of the version that ran."""

    def test_an_edit_from_one_picture_to_another_keeps_every_day(self):
        self.load()
        found = self.ask("ad", "--ad", "Door", "--kind", "image")["ad"]
        self.assertEqual((found["spend"], found["results"]), ("USD 578.64", 51))
        self.assertNotIn("changed its format", " ".join(self.answer["rules"]))
        page = next(g for g in self.view()["pages"]["format"] if g["value"] == "static")
        whole = self.ask("stop", "--kind", "image")["all"]
        self.assertEqual(f"USD {Decimal(page['spend']):,.2f}", whole["spend"])

    @skipUnless(which("ffprobe"), "ffprobe reads the video")
    def test_an_ad_that_became_a_video(self):
        def film(rows):
            for row in rows:
                if of(row, DOOR) and row["Version start date"]:
                    row["Files"] = "wheel.mp4"

        self.edit("ads.csv", film)
        self.load()
        found = self.ask("stop", "--kind", "video", "--to", "2026-10-18")
        self.assertEqual(found["all"]["spend"], "USD 273.71")
        self.assertEqual(found["all"]["results"], 9)
        found = self.ask("stop", "--kind", "video")
        said = " ".join(found["rules"])
        self.assertIn("USD 16.38", said)
        images = self.ask("ad", "--ad", "Door", "--kind", "image")
        self.assertEqual(images["ad"]["spend"], "USD 295.41")
        # Nobody can stop the picture. It doesn't run any more.
        running = self.ask("more", "--kind", "image")
        self.assertNotIn("ad-001", [row["ad"] for row in running["ads"]])
        self.assertEqual(self.ask("ad", "--ad", "Door")["ad"]["spend"], "USD 578.64")
        # The page says the same.
        view = self.view(kind="Video")
        self.assertEqual(view["unsorted"], dict(days=1, spend="16.38", blank=0))
        self.assertEqual(view["open"]["format"]["days"], 0)
        self.assertEqual(
            self.view()["open"]["format"], dict(days=1, spend="16.38", blank=0)
        )


class Rules(TestCase):
    def two(self, one, other, *, sure=(5, 5), maybe=1, **more):
        """An ad whose version changed, with days in between that nobody can place."""
        daily = {
            f"2026-10-{k:02d}": day("10.00") for k in range(1, sum(sure) + maybe + 1)
        }
        found, keys = ad(1, [], daily=daily, **more), list(daily)
        first = found["versions"][0]
        first |= one | dict(on=keys[: sure[0]], maybe=keys[sure[0] : sure[0] + maybe])
        second = dict(first, name="ad-001-v2", n=2, **other)
        second["on"] = keys[sure[0] + maybe :]
        for version in (first, second):
            version["sums"] = groups.sums(daily[key] for key in version["on"])
            version["days"] = len(version["on"])
        found["versions"] = [first, second]
        found["kind"] = second["format"]
        return found

    def page(self, key, ads):
        return next(p for p in groups.axes(ads, BRAND, GUIDE) if p["key"] == key)

    def test_open_days_count_where_both_versions_agree(self):
        found = self.two({"page": "a.example/x"}, {"page": "a.example/y"}, maybe=3)
        page = self.page("format", [found])
        self.assertEqual([row["spend"] for row in page["groups"]], ["130.00"])
        self.assertEqual(page["groups"][0]["share"], 1)
        self.assertEqual(page["open"], dict(days=0, spend="0.00", blank=0))
        page = self.page("page", [found])
        self.assertEqual([row["spend"] for row in page["groups"]], ["50.00", "50.00"])
        self.assertEqual(page["open"], dict(days=3, spend="30.00", blank=0))

    def test_only_the_open_days_were_chosen(self):
        found = self.two({}, {"format": "video"}, maybe=3)
        shown = days.within([found], "2026-10-06", "2026-10-08")
        self.assertEqual(days.fitting(shown, kind="video")[0]["daily"], {})
        same = self.two({}, {}, maybe=3)
        shown = days.within([same], "2026-10-06", "2026-10-08")
        page = self.page("format", shown)
        self.assertEqual([row["spend"] for row in page["groups"]], ["30.00"])

    def test_steps_use_the_days_of_one_format(self):
        far = lambda clicks: [day("5.00", 1000, clicks)] * 10
        peers = [ad(n, far(20)) for n in (2, 3, 4)]
        mine = self.two({"format": "video"}, {"format": "static"})
        for key in mine["versions"][0]["on"]:
            mine["daily"][key] = day("5.00", 1000, 1)
        for key in mine["versions"][1]["on"]:
            mine["daily"][key] = day("5.00", 1000, 20)
        row = steps.steps([mine, *peers], "ad-001")["steps"][0]
        self.assertEqual((row["got"], row["base"]), (100, 5000))

    def test_videos_of_another_length_are_no_measure(self):
        """Half of a short clip and half of a long one can't be compared."""
        clip = dict(format="video", ms=10_000)
        found = self.two(clip, {"ms": 40_000}, kind="video")
        for key in found["daily"]:
            late = key in found["versions"][1]["on"]
            seen = [100, 80, 10 if late else 90, 5, 1]
            found["daily"][key] = day("5.00", 1000, 20, video=seen)
        row = steps.steps([found], "ad-001")["steps"][1]
        self.assertEqual((row["key"], row["got"], row["base"]), ("watch", 50, 500))

    def test_who_could_have_run(self):
        change = lambda n, **more: dict(
            dict(n=n, changed=None, first_seen="", last_seen=""), **more
        )
        names = lambda versions, when: [v["n"] for v in could_run(versions, when)]
        told = [change(1), change(2, changed="2026-10-05")]
        seen = [
            change(1, last_seen="2026-10-05"),
            change(2, first_seen="2026-10-08", last_seen="2026-10-09"),
        ]
        self.assertEqual(names(told, "2026-10-04"), [1])
        self.assertEqual(names(told, "2026-10-05"), [1, 2])
        self.assertEqual(names(told, "2026-10-06"), [2])
        self.assertEqual(names(seen, "2026-10-04"), [1])
        self.assertEqual(names(seen, "2026-10-07"), [1, 2])
        self.assertEqual(names(seen, "2026-10-09"), [2])
        # Before a first version with a date, something else ran.
        late = [change(1, changed="2026-10-05")]
        self.assertEqual(names(late, "2026-10-05"), [])
        twice = [*told, change(3, changed="2026-10-05")]
        self.assertEqual(names(twice, "2026-10-05"), [1, 2, 3])
        for versions in (told, seen, late, twice):
            for k in range(1, 12):
                when, some = f"2026-10-{k:02d}", could_run(versions, f"2026-10-{k:02d}")
                alone = some[0] if len(some) == 1 else None
                self.assertIs(owner(versions, when), alone)
