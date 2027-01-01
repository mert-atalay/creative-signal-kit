"""The pilot: its material works, and made-up forms are counted for what they are."""

import json
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from src.creative_signal import new_ads
from src.creative_signal.contracts import ROOT, read
from tools import pilot

KEY = read(pilot.HERE / "key.json")["tasks"]
RIGHT = {name: task["right"] for name, task in KEY.items()}


def made_up(person, turn="first", *, day=None, minutes=8, seconds=60, **answers):
    """A form nobody filled in. It says so itself."""
    first = turn == "first"
    return dict(
        schema=pilot.FORM,
        made_up=True,
        person=person,
        round=turn,
        day=day or ("2026-11-02" if first else "2026-11-09"),
        setup_minutes=minutes if first else None,
        setup_help=False if first else None,
        used_between=None if first else False,
        private_seen=False,
        tasks={
            name: dict(answer=answers.get(name, right), seconds=seconds)
            for name, right in RIGHT.items()
        },
    )


class Forms(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)

    def count(self, *forms):
        paths = []
        for n, form in enumerate(forms):
            paths.append(self.home / f"form-{n}.json")
            paths[-1].write_text(json.dumps(form), encoding="utf8")
        return pilot.count(paths)

    def people(self, n, **changes):
        both = ("first", "later")
        return [made_up(p, turn, **changes) for p in range(1, n + 1) for turn in both]

    def test_three_people_are_too_few_even_if_all_goes_well(self):
        done = self.count(*self.people(3))
        self.assertEqual(done["decision"], "too few people")
        self.assertIn("3 of at least 5 people", done["say"])
        self.assertEqual(done["first"]["repeat"]["right"], "3 of 3")
        self.assertNotIn("%", json.dumps(done))

    def test_five_people_can_lead_to_the_next_step(self):
        done = self.count(*self.people(5))
        self.assertEqual(done["decision"], "go on")
        self.assertIn("no proof for a claim in public", done["say"])
        self.assertTrue(done["say"].startswith("MADE-UP FORMS"))
        self.assertEqual(done["came_back_after_seven_days"], "5 of 5")

    def test_each_part_counts(self):
        late = [made_up(p, "later", day="2026-11-20") for p in (1, 2)]
        for changed, field, says in (
            ([made_up(p, minutes=25) for p in (1, 2)], "setup", "3 of 5"),
            ([made_up(p, change="button") for p in (1, 2)], "all_right", "3 of 5"),
            (late, "came_back_after_seven_days", "3 of 5"),
        ):
            with self.subTest(field):
                forms = {(f["person"], f["round"]): f for f in self.people(5)}
                forms |= {(f["person"], f["round"]): f for f in changed}
                done = self.count(*forms.values())
                self.assertEqual(done["decision"], "fix first")
                found = done[field]
                if field == "setup":
                    found = found["alone_under_ten_minutes"]
                self.assertEqual(found, says)

    def test_a_repeat_taken_for_new_twice_or_private_things_stop_it(self):
        fooled = [made_up(1, repeat="gift"), made_up(2, repeat="neither")]
        self.assertEqual(self.count(*fooled)["decision"], "stop")
        self.assertEqual(self.count(fooled[0])["decision"], "too few people")
        seen = made_up(1) | dict(private_seen=True)
        self.assertEqual(self.count(seen)["decision"], "stop")

    def test_forms_that_do_not_fit_are_refused(self):
        one, real = made_up(1), made_up(2) | dict(made_up=False)
        for forms, says in (
            ([one, one], "two forms"),
            ([one, real], "apart"),
            ([made_up(1, "later")], "no first form from person 1"),
            ([one | dict(note="Call me")], "isn’t a form"),
            ([one | dict(person="Anna")], "isn’t a form"),
            ([one | dict(tasks={})], "isn’t a form"),
            ([made_up(1, repeat="<b>")], "isn’t a form"),
            ([made_up(1, seconds=-5)], "isn’t a form"),
        ):
            with self.subTest(says), self.assertRaisesRegex(ValueError, says):
                self.count(*forms)

    def test_the_form_holds_no_right_answer_and_no_field_for_a_name(self):
        page = pilot.form()
        self.assertNotIn('"right"', page)
        self.assertNotIn(KEY["repeat"]["why"], page)
        self.assertNotIn("@policy@", page)
        self.assertNotIn('type="text"', page)
        self.assertNotIn("<textarea", page)
        self.assertNotIn("http:/", page)
        self.assertNotIn("https:/", page)

    def test_the_kit_can_lead_to_the_right_answers(self):
        """The key comes from how the ads were drawn. The kit has to find the same."""
        with redirect_stderr(StringIO()):
            made = pilot.setup(self.home / "pilot")
            drafts, studio = Path(made["drafts"]), self.home / "pilot/studio"
            self.assertEqual(new_ads.Drafts(studio).saved(), [])
            words = dict(permission="yes")
            words |= dict(headline="Tall vases need grog.", text="none")
            vase = new_ads.check_ad(studio, [drafts / "vase-draft.png"], **words)
            words |= dict(headline="Give them an afternoon with clay.")
            gift = new_ads.check_ad(studio, [drafts / "gift-draft.png"], **words)
        self.assertEqual(vase["closest"][0]["title"], "Vase")
        self.assertEqual(vase["closest"][0]["looks"], "Nearly the same picture")
        looks = {row["looks"] for row in gift["closest"]}
        self.assertNotIn("Nearly the same picture", looks)
        names = {row["Ad name"] for row in self.ads()}
        self.assertLessEqual({*KEY["evidence"]["answers"].values()}, names)
        self.assertTrue(made["made_up"])

    def ads(self):
        import csv

        path = ROOT / "examples/many-ads/my-ads/ads.csv"
        with path.open(encoding="utf8", newline="") as file:
            return list(csv.DictReader(file))
