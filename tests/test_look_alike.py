"""When two pictures count as one: the same answer everywhere, in any order."""

import json
import random
from itertools import combinations, permutations
from pathlib import Path
from shutil import which
from subprocess import run
from tempfile import TemporaryDirectory
from unittest import TestCase

from PIL import Image, ImageDraw

from page_numbers import SCRIPT, view_of
from src.creative_signal import ad_groups as groups
from src.creative_signal import ad_ideas as ideas
from src.creative_signal import look_alike as alike
from src.creative_signal.ad_store import _inspect
from src.creative_signal.ads_data import figures
from src.creative_signal.contracts import ROOT, longer_list, read
from test_ad_groups import BRAND, GUIDE, ad, day

CASES = read(ROOT / "tests/cases/look_alike.json")
LISTS = groups.choices(BRAND, longer_list()[0])
BASE = 0x324D4D8E4C4D4C30


def sets(first):
    found = {}
    for mark, start in first.items():
        found.setdefault(start, set()).add(mark)
    return {frozenset(some) for some in found.values()}


class Families(TestCase):
    def test_each_case(self):
        for case in CASES:
            marks = case["marks"]
            wanted = {frozenset(marks[n] for n in some) for some in case["families"]}
            edges = [tuple(sorted((marks[a], marks[b]))) for a, b in case["edges"]]
            for order in permutations(marks):
                with self.subTest(case["name"], order=order):
                    first = alike.families(order)
                    self.assertEqual(sets(first), wanted)
                    self.assertEqual(alike.edges(order, first), sorted(edges))

    def test_every_two_members_are_near_and_no_order_changes_them(self):
        luck = random.Random(17)
        for _ in range(60):
            looks = [luck.getrandbits(64) for _ in range(3)]
            marks = []
            for _ in range(12):
                look = luck.choice(looks)
                for _ in range(luck.randint(0, 7)):
                    look ^= 1 << luck.randrange(64)
                marks.append(f"{look:016x}")
            wanted = sets(alike.families(marks))
            for some in wanted:
                self.assertTrue(all(alike.near(a, b) for a in some for b in some))
            for _ in range(5):
                luck.shuffle(marks)
                self.assertEqual(sets(alike.families(marks)), wanted)

    def test_the_page_answers_each_case_in_the_same_way(self):
        if not which("node"):
            self.skipTest("Node runs the page's own numbers")
        halves = lambda m: f"{m[:8]}-{m[8:]}" if len(m) == 16 else m
        cases = [[halves(m) for m in case["marks"]] for case in CASES]
        program = f"""{SCRIPT.read_text(encoding="utf8")}
        console.log(JSON.stringify({json.dumps(cases)}.map(marks => {{
          const first = numbers.families(marks, {alike.NEAR});
          return [[...first], numbers.edges(marks, first, {alike.NEAR})];
        }})));"""
        done = run(
            ["node", "-"], input=program, check=True, capture_output=True, text=True
        )
        whole = lambda pairs: [
            tuple(m.replace("-", "") for m in pair) for pair in pairs
        ]
        for case, (first, edges) in zip(CASES, json.loads(done.stdout)):
            with self.subTest(case["name"]):
                wanted = alike.families(case["marks"])
                self.assertEqual(dict(whole(first)), wanted)
                self.assertEqual(whole(edges), alike.edges(case["marks"], wanted))


def picture(path, back, box=None):
    image = Image.new("RGB", (540, 540), back)
    if box:
        ImageDraw.Draw(image).rectangle(box, fill="#777777")
    image.save(path)
    return _inspect(Path(path))[0]


class Plain(TestCase):
    """One flat color has no steps from dark to light, so all of them look the same."""

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)

    def count(self, *parts):
        ads = [ad(n, [day()], labels={}, look=0) for n in range(1, len(parts) + 1)]
        for one, part in zip(ads, parts):
            one["versions"][0]["parts"] = [part]
        found = groups.variety(ads, BRAND, GUIDE)
        page = view_of(figures(ads, BRAND, GUIDE, LISTS, dict(currency="USD")))
        self.assertEqual(page["variety"]["pictures"], found["pictures"])
        return found["pictures"]

    def test_white_and_black_are_two_pictures(self):
        white = picture(self.home / "a.png", "white")
        black = picture(self.home / "b.png", "black")
        self.assertEqual(white["dhash64"], black["dhash64"])
        self.assertEqual(self.count(white, black), 2)

    def test_the_same_plain_file_is_one_picture(self):
        white = picture(self.home / "a.png", "white")
        self.assertEqual(self.count(white, picture(self.home / "b.png", "white")), 1)

    def test_a_thin_line_doesn_t_make_a_plain_picture_known(self):
        lines = [(0, 500, 60, 520), (480, 20, 540, 40)]
        parts = [
            picture(self.home / f"{n}.png", "white", b) for n, b in enumerate(lines)
        ]
        self.assertTrue(all(alike.plain(part["dhash64"]) for part in parts))
        self.assertEqual(self.count(*parts), 2)


class Views(TestCase):
    """The visible answer, with the ads in any order and with other spend."""

    looks = [BASE, BASE ^ 0xFF, BASE ^ 0xFFFF, BASE ^ 0xFFFFFF]

    def ads(self, spend, markets=()):
        ads = [
            ad(n, [day(f"{much}.00")], labels={}, look=look)
            for n, (look, much) in enumerate(zip(self.looks, spend), 1)
        ]
        for one, market in zip(ads, markets):
            one["versions"][0]["market"] = market
        return ads

    def test_the_spend_never_decides_who_belongs_together(self):
        found = []
        for spend in permutations([10, 20, 30, 40]):
            ads = self.ads(spend)
            for some in (ads, ads[::-1]):
                look = groups.variety(some, BRAND, GUIDE)
                page = view_of(figures(some, BRAND, GUIDE, LISTS, dict(currency="USD")))
                self.assertEqual(page["variety"]["edges"], look["edges"])
                families = sorted(sorted(row["ads"]) for row in look["alike"])
                shown = sorted(sorted(row["ads"]) for row in page["variety"]["alike"])
                self.assertEqual(families, shown)
                found.append((families, look["edges"]))
        self.assertEqual(
            found[0][0], [["ad-001", "ad-002"], ["ad-003", "ad-004"]], found[0]
        )
        self.assertEqual(found[0][1], [["ad-002", "ad-003"]])
        self.assertTrue(all(one == found[0] for one in found))

    def test_a_card_that_is_close_to_another_ad_is_named(self):
        """The card is near both. The second ad doesn't hide the first one."""
        near, far = BASE ^ 0xFF, BASE ^ 0x1FFF
        for looks in ([BASE, far], [BASE]):
            ads = [
                ad(n, [day("10.00")], labels={}, look=look)
                for n, look in enumerate((*looks, 0x0F1E2D3C4B5A6978), 1)
            ]
            first = ads[-1]["versions"][0]
            card = dict(ads[0]["versions"][0]["parts"][0], dhash64=f"{near:016x}")
            first["parts"] = [first["parts"][0], card]
            look = groups.variety(ads, BRAND, GUIDE)
            page = view_of(figures(ads, BRAND, GUIDE, LISTS, dict(currency="USD")))
            with self.subTest(looks=len(looks)):
                self.assertEqual(page["variety"]["edges"], look["edges"])
                self.assertEqual(page["variety"]["reused"], look["reused"])
                pairs = [*look["edges"], *(row["ads"] for row in look["reused"])]
                pairs += [row["ads"] for row in look["alike"]]
                name = ads[-1]["versions"][0]["name"]
                for n in range(len(looks)):  # The card is near each of them.
                    other = ads[n]["versions"][0]["name"]
                    self.assertTrue(
                        any({name, other} <= set(pair) for pair in pairs),
                        (other, look["edges"], look["reused"], look["alike"]),
                    )

    def test_no_close_pictures_go_without_a_word(self):
        luck, cases = random.Random(9), []
        for _ in range(120):
            looks = [luck.getrandbits(64) for _ in range(2)]
            ads = [
                ad(n, [day("10.00")], labels={}, look=0)
                for n in range(1, luck.randint(3, 8))
            ]
            for one in ads:
                version = one["versions"][0]
                part, cards = version["parts"][0], []
                for _ in range(luck.choice((1, 1, 2, 3))):
                    look = luck.choice(looks)
                    for _ in range(luck.randint(0, 7)):
                        look ^= 1 << luck.randrange(64)
                    cards.append(
                        dict(part, dhash64=f"{look:016x}", sha256=f"{look:064x}")
                    )
                version["parts"] = cards
            cases.append(ads)
        for ads in cases:
            look = groups.variety(ads, BRAND, GUIDE)
            named = [row["ads"] for row in (*look["alike"], *look["reused"])]
            named = [{*names} for names in (*named, *look["edges"])]
            marks = {
                one["versions"][0]["name"]: groups.cards(one["versions"][0])
                for one in ads
            }
            for a, b in combinations(marks, 2):
                for one in marks[a]:
                    for two in marks[b]:
                        if not alike.near(one, two):
                            continue
                        # One ad can stand for the others that have the same picture.
                        some = [
                            {c, d}
                            for c in marks
                            for d in marks
                            if c != d and one in marks[c] and two in marks[d]
                        ]
                        self.assertTrue(
                            any(pair <= names for pair in some for names in named)
                        )

    def test_a_picture_in_two_places_says_so(self):
        ads = self.ads([10, 20], ["harbour", "hillside"])
        row = groups.variety(ads, BRAND, GUIDE)["alike"][0]
        self.assertEqual(row["places"], ["Harbour", "Hillside"])
        page = view_of(figures(ads, BRAND, GUIDE, LISTS, dict(currency="USD")))
        self.assertEqual(page["variety"]["alike"][0]["places"], row["places"])
        same = groups.variety(self.ads([10, 20], ["harbour"] * 2), BRAND, GUIDE)
        self.assertEqual(same["alike"][0]["places"], [])


class Counted(TestCase):
    def test_ads_and_versions_are_counted_apart(self):
        clear = dict(need="first_visit", intended_audience="regulars")
        ads = [
            ad(1, [day()], labels=clear),
            ad(2, [day()], labels=clear | dict(need=("unclear", "first_visit"))),
            ad(3, [day()]),
            ad(4, [day()], labels=clear),
        ]
        edited, waiting = ads[3], ads[2]
        edited["versions"].insert(0, dict(edited["versions"][0], labels=None))
        waiting["versions"][0]["ready"] = False
        self.assertEqual(
            groups.coverage(ads),
            dict(
                ads=4,
                ready=3,
                labelled=3,
                clear=2,
                versions=5,
                versions_labelled=3,
            ),
        )
        # My ads shows the newest version. The labels of the one before say nothing there.
        new, old = edited["versions"][::-1]
        new["labels"], old["labels"] = None, new["labels"]
        self.assertEqual(groups.coverage(ads)["labelled"], 2)
        new["ready"] = False
        self.assertEqual(groups.coverage(ads)["ready"], 2)


class Words(TestCase):
    def test_the_spend_never_decides_who_shares_words(self):
        """The second text is near both others, and those two are not near each other."""
        words = "come in hang up your coat pick an apron and sit down now".split()
        one, two = words[:], words[:]
        one[0:2], two[-2:] = ["walk", "past"], ["stand", "up"]
        texts = [" ".join(text) for text in (one, words, two)]
        self.assertFalse(
            groups.same_words(*(groups.tokens(t) for t in (texts[0], texts[2])))
        )
        found = set()
        for spend in permutations([10, 20, 30]):
            ads = [ad(n, [day(f"{much}.00")]) for n, much in enumerate(spend, 1)]
            for one, text in zip(ads, texts):
                one["versions"][0].update(headline="", text=text)
            for some in (ads, ads[::-1]):
                (row,) = ideas.wordings(some)["text"]
                found.add(tuple(sorted(row[1])))
        self.assertEqual(len(found), 1, found)


class Cards(TestCase):
    """A carousel can reuse pictures that its first card doesn't show."""

    def one(self, n, *looks):
        found = ad(n, [day()], labels={}, look=looks[0])
        found["versions"][0].update(
            parts=[
                dict(media="image", dhash64=f"{look:016x}", sha256=f"{look:064x}")
                for look in looks
            ],
            format="carousel" if len(looks) > 1 else "static",
        )
        return found

    def look(self, *ads):
        look = groups.variety(ads, BRAND, GUIDE)
        page = view_of(figures(ads, BRAND, GUIDE, LISTS, dict(currency="USD")))
        self.assertEqual(page["variety"]["reused"], look["reused"])
        return look

    other = BASE ^ 0xFFFFFFFF
    third = BASE ^ 0xFFFF0000FFFF

    def test_a_card_in_another_ad_is_named(self):
        for ads in (
            (self.one(1, BASE, self.other), self.one(2, self.other)),
            (self.one(1, self.other), self.one(2, BASE, self.other)),
        ):
            look = self.look(*ads)
            self.assertEqual(look["pictures"], 2)  # That counts the first pictures.
            self.assertEqual(
                look["reused"], [dict(ads=["ad-001", "ad-002"], pictures=1)]
            )

    def test_the_same_cards_in_another_order_are_all_named(self):
        look = self.look(
            self.one(1, BASE, self.other, self.third),
            self.one(2, self.third, BASE, self.other),
        )
        self.assertEqual(look["alike"], [])
        self.assertEqual(look["reused"], [dict(ads=["ad-001", "ad-002"], pictures=3)])

    def test_ads_that_already_share_the_first_picture_are_not_named_again(self):
        look = self.look(self.one(1, BASE), self.one(2, BASE, self.other))
        self.assertEqual(len(look["alike"]), 1)
        self.assertEqual(look["reused"], [])
