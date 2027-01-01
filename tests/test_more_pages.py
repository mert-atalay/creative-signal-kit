"""The longer tag list and the pages under More, from loading to My ads. Fictional."""

import json
from unittest import TestCase

import ads_folder as made
import test_load_ads as loading
import test_many_ads as many
import test_next_briefs as briefs
from page_numbers import data_of, view_of
from src.creative_signal.ad_groups import PAGES
from src.creative_signal.contracts import longer_list, read

TOPICS = dict(
    needs={"first_visit": "What happens in my first class?"},
    audiences=["beginners"],
    themes=["the_first_hour"],
)


class Loaded(loading.Case):
    """Made-up ads in a workspace that load-ads made, with topics."""

    def setUp(self):
        super().setUp()
        self.signed_in()
        self.load("--route", "api")
        look = self.load()
        self.load("--confirm", look["confirmation"])
        path = self.home / "topics.json"
        path.write_text(json.dumps(TOPICS), encoding="utf8")
        self.kit("save-topics", path)

    def label(self, **changes):
        """The first ad with labels for what the new pages show."""
        sure = lambda value, *seen: dict(
            value=value, confidence=0.9, evidence_ids=list(seen)
        )
        job = self.kit("save-labels", "--with", "assistant")
        ad = next(a for a in job["to_label"] if a["format"] == "static")
        name = ad["ad"]
        words = dict(id="words", source="headline", note="It speaks to beginners")
        box = [0.1, 0.1, 0.9, 0.9]
        look = dict(id="look", source="pixels", part=1, box=box, note="An arrow")
        text = dict(id="print", source="ocr", part=1, box=box, note="Start here")
        axes = dict(
            awareness_cue=sure("problem", "words"),
            story_structure=sure("problem_solution", "words"),
            speaker_role=sure("creator", "words"),
        )
        device = changes.pop("device", sure("annotation", "look"))
        labels = dict(
            code=ad["code"],
            evidence=[words, look, text],
            axes=axes | changes,
            segments=[dict(part=1, tags=dict(visual_device=device))],
        )
        path = self.home / "labels.json"
        path.write_text(json.dumps({name: labels}), encoding="utf8")
        self.kit("save-labels", "--labels", path, "--assistant", "claude")
        return name

    def pages(self):
        return {page["key"]: page for page in self.data()["pages"]}

    def data(self):
        text = (self.work / "ads/index.html").read_text(encoding="utf8")
        return json.loads(text.split('id="data">', 1)[1].split("</script>", 1)[0])


class LongerList(Loaded):
    def test_a_new_workspace_gets_every_tag(self):
        self.assertEqual(read(self.work / "taxonomy.json"), longer_list()[0])

    def test_the_labeller_gets_only_what_my_ads_shows(self):
        job = self.kit("save-labels", "--with", "assistant")
        shown = {key for key, *_ in PAGES} - {"format", "page"} | {
            "call_to_action",
            "benefit",
        }
        fields = job["choices"]["axes"].keys() | job["choices"]["frames"].keys()
        self.assertEqual(fields, shown)
        brand = {"need", "intended_audience", "messaging_theme"}
        guide = job["guide"]["axes"] | job["guide"]["frames"]
        self.assertEqual(guide.keys(), shown)
        for field in shown - brand:
            said = {*guide[field]["values"], "unclear", "inapplicable"}
            choices = (job["choices"]["axes"] | job["choices"]["frames"])[field]
            self.assertEqual(said, set(choices), field)
        told = {field for fields in job["proof"].values() for field in fields}
        self.assertLessEqual(shown, told)
        self.assertLess(len(json.dumps(job, ensure_ascii=False, indent=2)), 48_000)

    def test_the_new_pages_fill_from_the_labels(self):
        name = self.label()
        pages = self.pages()
        for key, value in (
            ("awareness_cue", "problem"),
            ("story_structure", "problem_solution"),
            ("speaker_role", "creator"),
            ("visual_device", "annotation"),
        ):
            group = next(g for g in pages[key]["groups"] if g["value"] == value)
            self.assertEqual(group["ads"], [name], key)
            self.assertTrue(group["about"], key)
            self.assertTrue(pages[key]["left"], key)

    def test_what_is_on_the_screen_needs_proof_from_the_picture(self):
        words = dict(value="annotation", confidence=0.9, evidence_ids=["print"])
        self.label(device=words)
        found = {g["value"] for g in self.pages()["visual_device"]["groups"]}
        self.assertNotIn("annotation", found)
        (row,) = [r for r in self.data()["check"] if r["key"] == "visual_device"]
        self.assertIn("picture", row["why"])
        self.kit("save-labels", "--agree", "visual_device=annotation")
        found = {g["value"] for g in self.pages()["visual_device"]["groups"]}
        self.assertIn("annotation", found)


class LandingPages(loading.Case):
    """Where an ad leads. The part of a link that follows people is never kept."""

    def saved(self):
        return [read(p) for p in sorted((self.work / "ads/records").glob("ad-*.json"))]

    def bring(self, *links):
        rows = [made.ad(n, Link=u, Question="") for n, u in enumerate(links, 1)]
        days = [day for n in range(1, len(rows) + 1) for day in made.days(n)]
        made.write(self.ads, rows, days)
        look = self.load("--route", "files")
        self.load("--confirm", look["confirmation"])
        text = (self.work / "ads/index.html").read_text(encoding="utf8")
        page = next(p for p in data_of(text)["pages"] if p["key"] == "page")
        return {g["name"]: len(g["ads"]) for g in page["groups"]}, text

    def test_two_pages_of_one_site_are_two_groups(self):
        found, text = self.bring(
            "https://www.kiln.example/classes/?utm_source=meta&fbclid=SECRET",
            "https://kiln.example/classes#book-SECRET",
            "kiln.example/gifts",
            "https://user:SECRET@kiln.example/",
            "none",
        )
        self.assertEqual(
            found,
            {
                "/classes": 2,
                "/gifts": 1,
                "Home page": 1,
                "No link": 1,
            },
        )
        self.assertNotIn("SECRET", text + json.dumps(self.saved()))

    def test_two_sites_keep_their_names(self):
        found, _ = self.bring("https://kiln.example/a", "https://clay.example/a")
        self.assertEqual(set(found), {"kiln.example/a", "clay.example/a"})

    def test_another_page_of_the_site_is_no_new_version(self):
        self.bring("https://kiln.example/classes")
        found, _ = self.bring("https://kiln.example/gifts")
        self.assertEqual(found, {"/gifts": 1})
        self.assertEqual(len(self.saved()[0]["versions"]), 1)

    def test_an_older_workspace_gets_its_pages_at_the_next_load(self):
        self.bring("https://kiln.example/classes")
        (path,) = (self.work / "ads/records").glob("ad-*.json")
        record = read(path)
        for version in record["versions"]:
            del version["page"]
        path.write_text(json.dumps(record), encoding="utf8")
        look = self.load("--use-folder")
        self.assertEqual(look["step"], "check")
        self.load("--use-folder", "--confirm", look["confirmation"])
        self.assertEqual(self.saved()[0]["versions"][0]["page"], "kiln.example/classes")


class Status(TestCase):
    """How a group is doing, in My ads, for briefs, and with a person's own minimum."""

    run_kit, confirm, data = (
        getattr(many.Command, name) for name in ("run_kit", "confirm", "data")
    )

    def setUp(self):
        many.Command.setUp(self)
        # Five images at 5.25 a result, and five carousels at 10.50. The first six ads
        # spend twice as much as the others.
        ads = range(1, 11)
        rows = [made.ad(n, Format="" if n < 6 else "carousel") for n in ads]
        head = (*made.RESULTS, "Results (Website leads, 7-day click)")
        days = [
            [*row, 4 if n < 6 else 2 if n == 6 else 1]
            for n in ads
            for row in made.days(n, 15, spend="21.00" if n < 7 else "10.50")
        ]
        made.write(self.ads, rows)
        made.table(self.ads / "results.csv", head, days)
        self.confirm()

    def formats(self):
        rows = view_of(self.data())["pages"]["format"]
        return {g["name"]: g["status"] and g["status"]["name"] for g in rows}

    def test_each_group_has_a_status_and_the_page_has_the_rule(self):
        self.assertEqual(
            self.formats(), {"Image": "Worth a test", "Carousel": "Often costs more"}
        )
        rule = view_of(self.data())["rule"]
        # 6 ads with 315.00 and 4 with 157.50, and 390 leads.
        self.assertEqual((rule["average"], rule["minimum"]), ("6.46", "32"))
        self.assertFalse(rule["own"])

    def test_the_person_says_how_much_is_enough(self):
        done = self.run_kit("minimum-spend", "200")
        self.assertEqual((done["minimum"], done["currency"]), ("200", "USD"))
        # Only one carousel has that much. So nothing can be said about carousels, and
        # the images stand next to one other ad.
        found = {"Image": "No pattern", "Carousel": "Too few ads"}
        own = lambda: [
            view_of(self.data())["own"][ad]["name"] for ad in ("ad-006", "ad-007")
        ]
        self.assertEqual(self.formats(), found)
        self.assertEqual(own(), ["Costs more", "Too early to say"])
        self.confirm()  # It stays when results come in again.
        self.assertEqual(self.formats(), found)
        self.run_kit("minimum-spend", "auto")
        self.assertEqual(self.formats()["Carousel"], "Often costs more")
        self.assertNotEqual(own()[1], "Too early to say")
        for wrong in ("0", "-5", "many", "nan", "1e30"):
            with self.assertRaisesRegex(ValueError, "amount"):
                self.run_kit("minimum-spend", wrong)

    def test_it_says_what_to_do_before_there_are_ads(self):
        many.Command.setUp(self)
        with self.assertRaisesRegex(ValueError, "Load your ads first"):
            self.run_kit("minimum-spend", "50")

    def test_a_week_gets_no_verdict(self):
        many.Command.setUp(self)
        head = (*made.RESULTS, "Results (Website leads, 7-day click)")
        made.write(self.ads, [made.ad(1)])
        made.table(
            self.ads / "results.csv", head, [[*row, 9] for row in made.days(1, 7)]
        )
        self.confirm()
        self.assertEqual(self.formats(), {"Image": "Too early to say"})

    def test_briefs_start_from_the_status_and_from_what_nobody_tried(self):
        self.audience = read(self.workspace / "brand.json")["audiences"][0]
        briefs.Briefs.tag(self)
        job = self.run_kit("next-briefs")
        found = {g["name"]: g["status"] for g in job["groups"]["Image or video"]}
        want = {"Image": "Worth a test", "Carousel": "Often costs more"}
        self.assertEqual(found, want)
        self.assertIn("other ads", job["status_rule"])
        self.assertIn("5 of its ads", job["status_rule"])
        self.assertIn("Objection", job["no_ad_yet"]["Reasons to care"])
        self.assertEqual(job["no_ad_yet"]["Image or video"], ["Video"])


class Stage(Loaded):
    """With the longer list, a brief also says how much people know already."""

    def test_a_brief_names_what_people_know(self):
        self.label()
        job = self.kit("next-briefs")
        self.assertIn("decision", job["choices"]["knows"])
        self.assertIn("knows", job["write"]["briefs"][0])
        brief = dict(
            briefs.BRIEF,
            audience="beginners",
            theme="the_first_hour",
            knows="decision",
            based_on=["ad-001"],
        )
        path = self.home / "briefs.json"
        path.write_text(json.dumps({"briefs": [brief]}), encoding="utf8")
        self.kit("next-briefs", "--briefs", path, "--assistant", "claude")
        (shown,) = self.data()["briefs"]
        self.assertEqual(shown["names"]["knows"], "Most aware")
        del brief["knows"]
        brief["title"] = "Another"
        path.write_text(json.dumps({"briefs": [brief]}), encoding="utf8")
        with self.assertRaisesRegex(ValueError, "Add knows"):
            self.kit("next-briefs", "--briefs", path, "--assistant", "claude")
