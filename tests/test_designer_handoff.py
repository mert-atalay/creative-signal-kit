"""What a designer may get: only permitted pictures, and no numbers of the account.

Everything is fictional. They
use the commands and the data of the page, never a function of the kit.
"""

import base64
import csv
import io
import json
import re
import shutil
from types import SimpleNamespace

from PIL import Image, ImageChops, ImageDraw, ImageStat
from pottery import EXAMPLE, MUG, SHELF, Studio, of

VASE = 8
NNBSP, NBSP, THIN = "\u202f", "\u00a0", "\u2009"
BRIEF = json.loads((EXAMPLE / "briefs.json").read_text("utf8"))["briefs"][0]


class Shared(Studio):
    """One loaded and labelled studio for each class. Each test gets a fresh copy."""

    @classmethod
    def setUpClass(cls):
        cls.studio = Studio()
        cls.studio.setUp()
        cls.addClassCleanup(cls.studio.doCleanups)
        cls.studio.load()
        cls.studio.label()
        cls.prepare(cls.studio)
        cls.kept = cls.studio.home / "kept"
        for name in ("pottery", "pottery-ads"):
            shutil.copytree(cls.studio.home / name, cls.kept / name)

    @classmethod
    def prepare(cls, studio):
        """What a class needs before its tests."""

    def setUp(self):
        self.home = self.studio.home
        self.workspace, self.ads = self.studio.workspace, self.studio.ads
        for name in ("pottery", "pottery-ads"):
            shutil.rmtree(self.home / name)
            shutil.copytree(self.kept / name, self.home / name)

    def give(self, name, value):
        path = self.home / name
        path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf8")
        return path

    def approve(self, brief="brief-001", **given):
        path = self.give("approved.json", {brief: given})
        return self.run_kit("next-briefs", "--approve", path)

    def handed(self, name="brief-001"):
        """What the person sees of their approvals. No route gives any of it away."""
        out, message = self.home / "designer.html", ""
        try:
            self.run_kit("next-briefs", "--sheet", name, "--output", out)
        except ValueError as refusal:
            message = str(refusal)
        self.assertIn("on hold", message)
        self.assertFalse(out.exists())
        brief = next(b for b in self.data()["briefs"] if b["id"] == name)
        self.assertNotIn("sheet", brief)
        private = brief["private"]
        shown = [
            base64.b64decode(p["pic"].partition("base64,")[2])
            for p in private["pictures"]
        ]
        return SimpleNamespace(
            message=message, brief=brief, pictures=shown, left=private["left"]
        )


def small(source):
    with Image.open(source) as image:
        return image.convert("RGB").resize((24, 24), Image.Resampling.BOX)


def far(one, two):
    """How much two pictures differ on average, from 0 to 255."""
    return max(ImageStat.Stat(ImageChops.difference(small(one), small(two))).mean)


class Rights(Shared):
    """A person approved the picture of Mug for a brief. Then something changes."""

    @classmethod
    def prepare(cls, studio):
        run, home = studio.run_kit, studio.home
        run("next-briefs", "--briefs", EXAMPLE / "briefs.json", "--assistant", "me")
        run("next-briefs", "--choose", "brief-001")
        path = home / "first.json"
        path.write_text(json.dumps({"brief-001": {"pictures": ["ad-007"]}}))
        run("next-briefs", "--approve", path)

    def setUp(self):
        super().setUp()
        self.before = self.handed().pictures
        self.assertEqual(len(self.before), 1)
        self.mug = self.record(MUG)["versions"][0]["parts"][0]["sha256"]

    def export(self, n=SHELF, on="2026-11-05", **cells):
        """Another export in which the row of one ad is different."""

        def change(rows):
            for row in rows:
                row.setdefault("Other placements", "")
                if of(row, n):
                    row.update(cells)

        self.edit("ads.csv", change)
        self.load(on)
        return self.record(n)["versions"]

    def write(self, name, rows):
        # The first row of the example has no column for other placements.
        fields = list(dict.fromkeys(key for row in rows for key in row))
        with (self.ads / name).open("w", encoding="utf8", newline="") as file:
            out = csv.DictWriter(file, fields, restval="", lineterminator="\n")
            out.writeheader()
            out.writerows(rows)

    def elsewhere(self, version):
        """The files of a version in other placements, None for one that is missing."""
        return [o["part"] and o["part"]["sha256"] for o in version.get("others", ())]

    def files(self, version):
        return [part and part["sha256"] for part in version["parts"]]

    def withheld(self, ad="ad-007"):
        """The brief shows no picture, and says why."""
        found = self.handed()
        self.assertEqual(found.pictures, [])
        self.assertEqual(len(found.left), 1)
        self.assertIn(ad, found.left[0])
        return found

    def kept_in(self):
        """The control: exactly the bytes from before, without a warning."""
        found = self.handed()
        self.assertEqual(found.pictures, self.before)
        self.assertEqual(found.left, [])
        return found


class LaterNo(Rights):
    def test_control_the_sheet_holds_the_approved_picture(self):
        (one,) = self.before
        media = self.ads / "media"
        self.assertLess(far(io.BytesIO(one), media / "mug.png"), 6)
        self.assertGreater(far(io.BytesIO(one), media / "vase.png"), 6)
        self.kept_in()

    def test_no_in_another_placement_of_another_ad(self):
        now = self.export(**{"Other placements": "mug.png", "Permission": "no"})[-1]
        self.assertEqual(self.elsewhere(now), [self.mug])
        self.assertEqual(now["permission"], "restricted")
        self.withheld()

    def test_no_in_the_second_of_two_other_placements(self):
        cells = {"Other placements": "vase.png | mug.png", "Permission": "no"}
        now = self.export(**cells)[-1]
        self.assertIn(self.mug, self.elsewhere(now)[1:])
        self.withheld()

    def test_no_next_to_a_placement_without_its_file(self):
        """A gap in the list of files doesn't hide the one behind it."""
        cells = {"Other placements": "never-saved.png | mug.png", "Permission": "no"}
        now = self.export(**cells)[-1]
        self.assertEqual(self.elsewhere(now), [None, self.mug])
        self.withheld()

    def test_no_in_another_placement_of_an_earlier_version(self):
        cells = {"Other placements": "mug.png", "Permission": "no"}
        self.export(Headline="Which clay is on this shelf?", **cells)
        cells = {"Other placements": "bowl.png", "Permission": "yes"}
        versions = self.export(on="2026-11-07", Headline="Ask for a sample.", **cells)
        before, now = versions[-2:]
        self.assertEqual(self.elsewhere(before), [self.mug])
        self.assertEqual(before["permission"], "restricted")
        self.assertNotIn(self.mug, self.elsewhere(now) + self.files(now))
        self.assertEqual(now["permission"], "documented")
        self.withheld()

    def test_no_in_another_placement_of_a_later_version_of_the_same_ad(self):
        cells = {"Other placements": "mug.png", "Permission": "no"}
        first, now = self.export(
            MUG, Files="vase.png", Headline="A tall one this time.", **cells
        )
        self.assertEqual(first["permission"], "documented")
        self.assertEqual(self.files(first), [self.mug])
        self.assertNotIn(self.mug, self.files(now))
        self.assertEqual(self.elsewhere(now), [self.mug])
        self.withheld()

    def test_no_for_the_approved_version_itself(self):
        (now,) = self.export(MUG, Permission="no")
        self.assertEqual(now["permission"], "restricted")
        self.withheld()

    def test_no_for_the_first_picture_of_another_ad(self):
        now = self.export(Files="mug.png", Headline="Pick one.", Permission="no")[-1]
        self.assertEqual(self.files(now), [self.mug])
        self.withheld()

    def test_no_for_a_card_of_another_ad(self):
        cards = "shelf.png | bowl.png | mug.png"
        now = self.export(Files=cards, Headline="Pick one.", Permission="no")[-1]
        self.assertEqual(self.files(now)[2], self.mug)
        self.withheld()

    def test_same_bytes_under_another_name_in_another_placement(self):
        media = self.ads / "media"
        shutil.copyfile(media / "mug.png", media / "studio-wall.png")
        cells = {"Other placements": "studio-wall.png", "Permission": "no"}
        self.assertEqual(self.elsewhere(self.export(**cells)[-1]), [self.mug])
        self.withheld()

    def test_same_bytes_under_another_name_as_the_first_picture(self):
        media = self.ads / "media"
        shutil.copyfile(media / "mug.png", media / "studio-wall.png")
        cells = dict(Files="studio-wall.png", Headline="Pick one.", Permission="no")
        self.assertEqual(self.files(self.export(**cells)[-1]), [self.mug])
        self.withheld()

    def test_a_no_from_before_the_approval_counts_as_well(self):
        self.export(**{"Other placements": "mug.png", "Permission": "no"})
        try:
            self.approve(pictures=["ad-007"])
        except ValueError:  # Not taking the approval at all is fine too.
            pass
        self.withheld()

    def test_only_the_denied_one_of_two_approved_pictures_goes(self):
        self.approve(pictures=["ad-007", "ad-009"])
        both = self.handed().pictures
        self.assertEqual(len(both), 2)
        self.export(**{"Other placements": "mug.png", "Permission": "no"})
        found = self.handed()
        self.assertEqual(found.pictures, both[1:])
        self.assertEqual(len(found.left), 1)
        self.assertIn("ad-007", found.left[0])
        self.assertNotIn("ad-009", found.left[0])


class NoSource(Rights):
    """Without a yes for the approved picture, or without its file, there is none."""

    def test_an_unknown_permission_of_the_approved_source(self):
        """Another ad has the same picture and a yes. That doesn't lend one."""
        now = self.export(
            MUG, Files="vase.png", Headline="A tall one this time.", Permission=""
        )[-1]
        self.assertNotIn(now["permission"], ("documented", "restricted"))
        lender = self.record(VASE)["versions"][-1]
        self.assertEqual(self.files(lender), self.files(now))
        self.assertEqual(lender["permission"], "documented")
        try:
            self.approve(pictures=["ad-007"])
        except ValueError:
            return  # It never became an approved picture.
        self.withheld()

    def test_a_yes_in_another_placement_is_no_replacement(self):
        """The approved version was corrected to another picture."""
        self.export(**{"Other placements": "mug.png", "Permission": "yes"})
        rows = [dict(Ad="ad-007", Version=1, Files="bowl.png")]
        self.write("to-fix.csv", rows)
        self.load("2026-11-08")
        self.assertNotIn(self.mug, self.files(self.record(MUG)["versions"][0]))
        self.withheld()

    def test_the_file_of_the_approved_picture_is_gone(self):
        """The page is built again without it, and names it."""
        part = self.record(MUG)["versions"][0]["parts"][0]
        (self.workspace / "ads/media" / part["file"]).unlink()
        for thumb in (self.workspace / "ads/small").glob(f"{part['sha256']}*.jpg"):
            thumb.unlink()
        self.run_kit("next-briefs", "--choose", "brief-001")
        self.withheld()


class StillFine(Rights):
    """Controls: a no about something else never takes an allowed picture away."""

    def test_no_for_another_picture(self):
        now = self.export(Permission="no")[-1]
        self.assertEqual(now["permission"], "restricted")
        self.kept_in()

    def test_no_for_another_picture_in_another_placement(self):
        now = self.export(**{"Other placements": "bowl.png", "Permission": "no"})[-1]
        self.assertTrue(all(self.elsewhere(now)))
        self.kept_in()

    def test_yes_for_the_same_picture_in_another_placement(self):
        now = self.export(**{"Other placements": "mug.png", "Permission": "yes"})[-1]
        self.assertEqual(self.elsewhere(now), [self.mug])
        self.kept_in()

    def test_nobody_said_anything_about_the_other_ad(self):
        """An open question isn't a no. The approved source has its yes."""
        cells = {"Other placements": "mug.png", "Permission": ""}
        now = self.export(Headline="Pick one.", **cells)[-1]
        self.assertEqual(self.elsewhere(now), [self.mug])
        self.assertNotEqual(now["permission"], "restricted")
        self.kept_in()

    def test_no_for_other_bytes_with_the_same_name(self):
        """Another folder of ads has a mug.png too, and it shows something else."""
        for where in ("Files", "Other placements"):
            with self.subTest(where):
                self.setUp()
                path = self.ads / "media/mug.png"
                other = Image.new("RGB", (400, 500), "#3C5A78")
                ImageDraw.Draw(other).ellipse((90, 90, 300, 400), fill="#F0D9A8")
                other.save(path)
                rows = [r for r in self.rows("ads.csv") if of(r, SHELF)]
                rows[0] |= {
                    "Permission": "no",
                    "Headline": "Pick one.",
                    where: path.name,
                }
                self.write("ads.csv", rows)
                self.edit("results.csv", lambda r: [x for x in r if of(x, SHELF)])
                self.load("2026-11-05")
                now = self.record(SHELF)["versions"][-1]
                files = self.files(now) if where == "Files" else self.elsewhere(now)
                self.assertTrue(files[0])
                self.assertNotEqual(files[0], self.mug)
                self.assertEqual(now["permission"], "restricted")
                self.kept_in()

    def test_no_for_an_ad_whose_files_are_missing(self):
        for cells in (
            {"Other placements": "never-saved.png"},
            {"Files": "shelf.png | never-saved.png", "Headline": "Pick one."},
        ):
            with self.subTest(cells):
                self.setUp()
                self.export(Permission="no", **cells)
                self.kept_in()


class Topics(Shared):
    """Many briefs at once, each about its own question and audience."""

    def make(self, rows):
        """Save and choose a brief for each. Gives the name of each brief."""
        topics = json.loads((EXAMPLE / "topics.json").read_text("utf8"))
        briefs, by_hand = [], {}
        for n, row in enumerate(rows, 1):
            row = dict(row) if isinstance(row, dict) else dict(question=row)
            if question := row.pop("question", None):
                row["question"] = f"asked_{n}"
                if question.isprintable():
                    topics["needs"][f"asked_{n}"] = question
                else:  # A command refuses such a space, a person who edits doesn't.
                    topics["needs"][f"asked_{n}"] = f"Question {n}?"
                    by_hand[f"asked_{n}"] = question
            if (who := row.get("audience")) and who not in topics["audiences"]:
                topics["audiences"].append(who)
            own = dict(message=f"Message {n}.", show=f"Picture {n}.")
            briefs.append(BRIEF | own | row)
        self.run_kit("save-topics", self.give("topics.json", topics))
        if by_hand:
            path = self.workspace / "brand.json"
            brand = json.loads(path.read_text("utf8"))
            brand["needs"] |= by_hand
            path.write_text(json.dumps(brand), encoding="utf8")
        for n in range(0, len(briefs), 10):
            path = self.give("briefs.json", dict(briefs=briefs[n : n + 10]))
            self.run_kit("next-briefs", "--briefs", path, "--assistant", "me")
        names = [f"brief-{n:03d}" for n in range(1, len(briefs) + 1)]
        self.run_kit("next-briefs", "--choose", *names)
        return names

    def held(self, name, *secrets):
        """Nothing goes out, and the refusal repeats nothing of it."""
        found = self.handed(name)
        for secret in secrets:
            self.assertNotIn(secret, found.message)

    def every_held(self, questions):
        for name, question in zip(self.make(questions), questions):
            with self.subTest(question):
                numbers = re.findall(r"\d[\d.,]*\d", question)
                self.held(name, question, *numbers)

    def every_kept(self, questions):
        for name, question in zip(self.make(questions), questions):
            with self.subTest(question):
                found = self.handed(name)
                self.assertEqual(found.brief["names"]["question"], question)


class AccountNumbers(Topics):
    def test_an_amount_that_looks_like_a_year(self):
        self.every_held(
            [
                "Is a CPA of $2031 too high for a class?",
                "Why did ad spend reach $2099 in one week?",
                "Is a CPL of €2044 normal?",
                "Is a CPL of 2044€ normal?",
                "Is a CPL of 2044 € normal?",
                "Is ad spend of GBP 2050 a lot?",
                "Is ad spend of 2050 GBP a lot?",
                "Is £2001 ad spend enough?",
                "Did the amount spent (EUR 2068) help anybody?",
                "Is our cpa $2000?",
                "Is a cost per lead of ¥2090 fine?",
            ]
        )

    def test_punctuation_between_the_metric_and_the_amount(self):
        self.every_held(
            [
                "Is this good? CPA: 2000",
                "Is this good? CPA: 2027",
                "Is this good? CPA = 2027",
                "Is this good (CPA 2045)?",
                "Is this good? Ad spend - 2045.",
                "Is this good? CPL, 2045, every week",
                "Is this good? Cost per booking: 2045",
                "Is this good? 2045 CPA",
                "Is this good? CPM/2045",
            ]
        )

    def test_a_real_year_next_to_it_hides_nothing(self):
        self.every_held(
            [
                "Will a CPA of $2045 drop in 2027?",
                "In 2026 the CPA was 2045. Is that good?",
                "Will ROAS stay at 3.2 in 2028?",
            ]
        )

    def test_grouped_amounts_decimals_and_percent(self):
        self.every_held(
            [
                "Is a CPA of $2,031 too high?",
                "Is a CPA of 2.031 € too high?",
                "Is a CPA of $2031.50 too high?",
                "Is a CPA of $2 031 too high?",
                "Is a CPA of $ 2031 too high?",
                "Is a CPA of $20.31 too high?",
                "Is a CTR of 2.1% good?",
                "Is a CTR of 2,1 % good?",
                "Is a click rate of 2 percent good?",
                "Is ROAS 2.027 good?",
                "Is the conversion rate of 20 % good?",
            ]
        )

    def test_no_break_spaces_inside_an_amount(self):
        """Many programs write them between thousands and before a sign."""
        self.every_held(
            [
                f"Is a CPA of $2{NNBSP}031 too high?",
                f"Is a CPA of 2{NNBSP}031{NNBSP}€ too high?",
                f"Is a CPA of 2031{NNBSP}€ too high?",
                f"Is a CPA of €{NBSP}2031 too high?",
                f"Is ad spend of EUR{NBSP}2031 a lot?",
                f"Is a CTR of 2,1{NNBSP}% good?",
                f"Is ad{NBSP}spend of $2{THIN}031 a lot?",
                f"Is this good? CPA:{NBSP}2027",
            ]
        )

    def test_what_a_result_cost_the_account(self):
        """No metric word is needed. Who paid makes it a number of the account."""
        self.every_held(
            [
                "Is it normal that a booking cost us $2050?",
                "Is it normal that one sign-up cost us €14.20?",
                "Is $14.20 per sign-up normal?",
                "We paid $14.20 for each lead. Is that a lot?",
                "Is it fair that every order cost us 14.20?",
                "Is $2050 per booking normal?",
            ]
        )

    def test_the_same_in_an_audience(self):
        rows = [
            (dict(audience="cpa_2045_buyers"), "2045"),
            (dict(audience="ad_spend_2031_group"), "2031"),
            (dict(audience="cpl_eur_2044_group"), "2044"),
        ]
        for name, (row, number) in zip(self.make([row for row, _ in rows]), rows):
            with self.subTest(row):
                self.held(name, number)

    def test_an_amount_split_over_the_question_and_the_audience(self):
        """The sheet joins both in one sentence. Neither half says enough alone."""
        rows = [
            dict(question="Is a class worth a CPA of", audience="eur_2045_and_up"),
            dict(question="Who pays this much ad spend:", audience="gbp_2031_a_week"),
        ]
        for name, row in zip(self.make(rows), rows):
            with self.subTest(row):
                self.held(name, "2045", "2031")

    def test_an_amount_split_over_the_audience_and_the_question(self):
        """In the list, the question comes right below the audience."""
        row = dict(audience="people_with_a_cpa_of", question="$2045 is too much?")
        (name,) = self.make([row])
        self.held(name, "2045")

    def test_what_the_assistant_wrote_with_other_spaces(self):
        """These lines are no topic, so a person can give other words for them."""
        rows = [
            (dict(show="A sign: $2 031 per booking."), "031", "What people see"),
            (dict(show=f"A sign: $2{NNBSP}031 per lead."), "031", "What people see"),
            (
                dict(message=f"Only 9,57{NNBSP}€ per booking."),
                "9,57",
                "What the ad has to say",
            ),
            (dict(title="CPA under $2031"), "2031", "What was decided"),
        ]
        # Two briefs can't have the same question and look.
        made = [
            r[0] | {"question": f"Can {n} people come?"} for n, r in enumerate(rows, 2)
        ]
        for name, (row, number, line) in zip(self.make(made), rows):
            with self.subTest(row):
                self.held(name, number)


class CustomerQuestions(Topics):
    """Controls: what customers really ask is kept word for word."""

    def test_a_year_is_only_a_year(self):
        self.every_kept(
            [
                "Which glazes come back in 2028?",
                "Is a good ROAS different in 2029?",
                "Did a typical CTR change between 2024 and 2025?",
                "What will a normal click rate be from 2027 on?",
                "Do conversion rates of 2026 still count?",
                "How will studio prices change in 2031?",
            ]
        )

    def test_a_metric_without_any_number(self):
        self.every_kept(
            [
                "Who can explain ROAS to me?",
                "What is a fair cost per lead for a studio?",
            ]
        )

    def test_a_price_is_what_customers_ask_about(self):
        self.every_kept(
            [
                "Is $2050 a fair price for a wheel of my own?",
                "Is €38.50 too much for one evening?",
                "Do I pay $27.90 before or after the class?",
            ]
        )

    def test_a_price_next_to_the_word_booking_or_order(self):
        self.every_kept(
            [
                "Can I move my booking after I paid $38.50?",
                "Do I get $12.50 back if I cancel my booking?",
                "Is my order still $27.90 with a gift card?",
                "I paid €45.50 for my booking. Can I bring a friend?",
                "Is delivery free if my order is over $60.00?",
                "Can I change my purchase if I paid $19.95 yesterday?",
            ]
        )

    def test_a_number_of_people_or_an_age(self):
        rows = [
            dict(question="What is a good click rate?", audience="families_of_5"),
            dict(question="Can 12 people come at once?"),
        ]
        for name, row in zip(self.make(rows), rows):
            with self.subTest(row):
                found = self.handed(name)
                self.assertEqual(found.brief["names"]["question"], row["question"])

    def test_approved_copy_keeps_its_prices(self):
        """A person said yes to exactly these words, so the page shows them."""
        given = dict(
            headline="Your own wheel for $2050",
            text="Ten evenings for USD 2045.50.\nEach booking costs $38.50.",
            button="Book for $38.50",
            offer="$12.50 off your first order in 2027",
            message="One evening costs $38.50 per booking.",
            proof="Over 2050 bowls since 2019",
        )
        (name,) = self.make(["Which glazes come back in 2028?"])
        self.approve(name, **given)
        found = self.handed(name)
        self.assertEqual(found.brief["private"]["given"], given)
