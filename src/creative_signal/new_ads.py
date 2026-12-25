"""Check a new ad against the ads you ran, before it goes live. No network access.

The picture and the words are compared at once. What the ad says is compared by labels,
which are made the same way as for the ads that ran. The answer names what is alike and
why. It never says how Meta will see the ad.

New ads have a folder of their own, so they never count with the ads that ran.
"""

import re
from pathlib import Path

from .ad_folder import PICTURES
from .ad_groups import (
    MESSAGE,
    PAGES,
    known,
    labels,
    naming,
    same_words,
    sums,
    tokens,
    total,
    variety,
    words,
)
from .ad_status import of as status
from .ad_status import cents, quick_look, rule
from .ad_store import Store, _dump, _format, _inspect, _unit
from .contracts import NOT_SORTED, read
from .intake import now
from .learning import write_current
from .look_alike import VERSION as LOOK_ALIKE
from .look_alike import mark, near, plain
from .problems import listed
from .quotes import differences, given, spelled
from .review import check
from .shapes import one_shape, opened, other_size, same_design, unchanged

SCHEMA = "creative-signal/new-ad-v1"
WHY = "A new ad that someone checked before it went live."
# The labels an answer needs. A reason to care, then how the ad looks.
QUESTION = MESSAGE[0]
REASON = (*MESSAGE, "angle")
LOOK = ("asset_type", "visual_format")
PROOF = "proof_type"  # It never makes a message new. The answer says it apart.
FIELDS = {*REASON, *LOOK, "messaging_theme", "hook_tactic", PROOF}
CLOSEST = 3
ANSWERS = {
    "copy": (
        "Almost the same ad",
        "gap",
        "That’s fine if you test one small change, or run the same ad for another place."
        " It gives people nothing new to see.",
    ),
    "another": (
        "The same idea again",
        "gap",
        "People will likely take it for an ad you already have. Change what it says or"
        " who it speaks to, or show it in another way.",
    ),
    "look": (
        "New look, same message",
        "",
        "That’s a good next step if this message already works for you.",
    ),
    "same_unseen": (
        "The same message. The look wasn’t compared",
        "",
        "Watch it next to the ad that says the same, to see if it looks new.",
    ),
    "same_open": (
        "The same message",
        "",
        "Look at both ads to see if the new one really looks different.",
    ),
    "question": (
        "The same question. The rest isn’t clear",
        "",
        "It can be the same idea or a new one. That takes clear labels for who both ads"
        " speak to and why those people should care.",
    ),
    "question_look": (
        "The same look and the same question. The rest isn’t clear",
        "gap",
        "It can be the same idea. That takes clear labels for who both ads speak to and"
        " why those people should care.",
    ),
    "message": (
        "New message, same look",
        "",
        "That’s a good next step if this look already works for you. A new look would"
        " stand out more.",
    ),
    "cards": (
        "New message, some cards reused",
        "",
        "People who saw the other ad know these cards. New cards would stand out more.",
    ),
    "card": (
        "New message, picture reused",
        "",
        "People who saw that carousel know this picture. A new one would stand out more.",
    ),
    "unseen": (
        "New message. The look wasn’t compared",
        "",
        "Watch it next to your other videos to see if it looks new too.",
    ),
    "mix": (
        "New mix",
        "",
        "You know both parts already. It can work, but it isn’t a new idea.",
    ),
    "new": (
        "New idea",
        "good",
        "It adds something your ads don’t have yet. That doesn’t mean it will work"
        " better.",
    ),
    "nomatch": (
        "No match",
        "",
        "It may be a new idea. Label the other ads to be sure.",
    ),
    "open": ("One step left", "off", ""),
    "unclear": ("Not clear yet", "off", ""),
}
UNDECIDED = ("open", "unclear")
HALF = ("question", "question_look")  # Only a part of the message is known.
NO_MATCH = (
    "message",
    "cards",
    "card",
    "unseen",
    "new",
    "nomatch",
)  # No ad says the same.
NOTE = (
    "This compares your own ads. It isn’t a score from Meta, and nobody can promise how"
    " Meta will show an ad."
)
LOOKS = {
    "file": "The same file",
    "same": "Nearly the same picture",
    "order": "The same cards in another order",
    "size": "The picture looks alike, in another size",
    "alike": "The design looks alike",
    "kind": "The same kind of picture",
    "other": "Another picture",
    "unseen": "Not compared",
}
# How much two pictures have in common. The others share nothing that the kit can see.
CLOSE = {"file": 6, "same": 5, "order": 4, "size": 3, "alike": 2, "cards": 1}
SAYS = {
    "same": "The same question, audience and reason",
    "new": "Another message",
    "question": "The same question",
}
# What someone can test on purpose, and what the kit calls it.
TESTS = dict(picture="picture", headline="headline", text="post text", button="button")
PARTS = (("need", "Question"), ("intended_audience", "For"), ("angle", "Reason"))
NEAR = "Nearly the same words"  # Without labels that say the same, that is all.
NAMED = 5  # So many ads by name, and the rest as a number.
SHOWN = 3  # So many words that differ.
FIRST = 2  # So many of them in the first line.
# If an ad has nearly the same words as another one, no label and no picture can say that
# the offer is the same. So the first line names the words, and this comes with it.
OFFER = (
    "It can be one idea with two offers, or a promise that isn’t right. Read the words"
    " that differ before you combine them or drop one. If you test them on purpose, keep"
    " both."
)
LABELS_ONLY = (
    "The kit compared their labels, so it didn’t check if both promise the same."
)
CHANGED = {
    "copy": "Same picture and nearly the same words",
    "another": "Nearly the same words, and it looks alike",
    "kind": "Nearly the same words, and it’s made the same way",
    "same_unseen": "Nearly the same words. The look wasn’t compared",
}


class Drafts(Store):
    """The folder with the new ads. It works like the one with the ads that ran."""

    def __init__(self, workspace):
        super().__init__(workspace)
        self.root = self.root / "new"
        self.media = self.root / "media"

    def saved(self):
        for folder in (self.root.parent, self.root, self.media):
            check(
                not folder.is_symlink(),
                "The ads folder in your workspace has to be an ordinary folder.",
            )
        return [read(path) for path in sorted(self.root.glob("new-*.json"))]

    def one(self, ident):
        path = self.root / f"{ident}.json"
        check(
            re.fullmatch(r"new-\d{3,}", ident) and path.is_file(),
            f"There is no {ident}. Run check-ad without anything to see your new ads.",
        )
        return read(path)

    def name(self):
        """The next name. One that was removed isn't used again."""
        path = self.root / "count.json"
        last = read(path)["last"] if path.exists() else 0
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        write_current(path, _dump(dict(last=last + 1)))
        return f"new-{last + 1:03d}"

    def write(self, ad):
        write_current(self.root / f"{ad['id']}.json", _dump(ad))

    def tidy(self):
        """Delete the copies of pictures that no new ad uses any more."""
        used = {part["file"] for ad in self.saved() for part in ad["parts"]}
        if self.media.is_dir():
            for path in self.media.iterdir():
                if path.name not in used:
                    path.unlink()


# What the two ads have in common


def _shape(part):
    return part["width"] / part["height"]


class _Pictures:
    """The new pictures next to the ones that ran. Each pair is compared once."""

    def __init__(self, drafts, store, new, known):
        self.drafts, self.store, self.mine = drafts, store, new["parts"]
        self.known, self.open = known, {}

    def _opened(self, folder, part):
        if part["sha256"] not in self.open:
            self.open[part["sha256"]] = opened(folder.media / part["file"])
        return self.open[part["sha256"]]

    def _against(self, mine, part):
        if part["sha256"] == mine["sha256"]:
            return "file"
        films = (mine["media"], part["media"]).count("video")
        if films:  # Of a video, the kit only knows the file.
            return "unseen" if films == 2 else "other"
        pair = f"{mine['sha256']} {part['sha256']}"
        if pair not in self.known:
            both = self._opened(self.drafts, mine), self._opened(self.store, part)
            if one_shape(_shape(mine), _shape(part)):
                close = near(mark(mine), mark(part))
                kind = same_design(*both, close)
                if kind == "alike" and self._both_plain(mine, part):
                    kind = "perhaps"  # Nearly empty, so most of any two is equal.
            else:
                kind = {True: "size", None: "perhaps", False: "other"}[
                    other_size(*both)
                ]
            self.known[pair] = kind
        return self.known[pair]

    def _both_plain(self, *parts):
        return all(plain(part["dhash64"]) for part in parts)

    def _reused(self, cards):
        """How many of the new cards are in this carousel, each one counted once."""
        left, found = list(cards), 0
        for mine in self.mine:
            for part in left:
                if (
                    near(mark(mine), mark(part))
                    and CLOSE.get(self._against(mine, part), 0) >= CLOSE["same"]
                ):
                    left.remove(part)
                    found += 1
                    break
        return found

    def look(self, version):
        """What they share, and how many of the new cards are in the other ad.

        file, same, order (of the cards), size (alike in another shape), alike (one
        design), cards (some of them), perhaps, other, or unseen if nobody can tell.
        """
        cards, pair = [part for part in version["parts"] if part], None
        whole = len(cards) == len(version["parts"])
        if len(self.mine) == len(version["parts"]) == 1:
            return self._one(cards, version), 0
        if whole and len(cards) == len(self.mine):
            pairs = [self._against(*pair) for pair in zip(self.mine, cards)]
            if all(kind in CLOSE for kind in pairs):  # As close as the weakest card.
                pair = min(pairs, key=CLOSE.get), len(cards)
        if pair and CLOSE[pair[0]] >= CLOSE["same"]:
            return pair
        if found := self._reused(cards):
            all_ = whole and found == len(self.mine) == len(cards)
            return "order" if all_ else "cards", found
        if pair:
            return pair
        if not cards:
            return "unseen", 0
        if 1 in (len(self.mine), len(cards)) and any(
            self._against(mine, part) == "size" for mine in self.mine for part in cards
        ):
            return "perhaps", 0  # In two sizes, one template can look like one picture.
        first = self._against(self.mine[0], cards[0])
        if first in ("alike", "perhaps", "other"):
            return first if whole or first != "other" else "unseen", 0
        return ("cards", 1) if first in CLOSE else (first, 0)

    def steady(self, version):
        """If the same picture shows no change, also after somebody saved it again.

        Meta saves each picture again, so the file alone would never be enough.
        """
        cards = [part for part in version["parts"] if part]
        pairs = [zip(self.mine, cards)]
        if len(self.mine) == 1:  # The ad can show it in another shape elsewhere.
            others = [o["part"] for o in version.get("others", []) if o["part"]]
            pairs = [[(self.mine[0], part)] for part in cards + others]
        return any(all(self._equal(*pair) for pair in some) for some in pairs)

    def _equal(self, mine, part):
        if mine["sha256"] == part["sha256"]:
            return True
        if "video" in (mine["media"], part["media"]):
            return False
        if not one_shape(_shape(mine), _shape(part)):
            return False
        return unchanged(
            self.drafts.media / mine["file"], self.store.media / part["file"]
        )

    def _one(self, cards, version):
        shown = cards + [o["part"] for o in version.get("others", []) if o["part"]]
        # A picture in the same shape gives the clearer answer.
        alike = [p for p in shown if one_shape(_shape(self.mine[0]), _shape(p))]
        found = {self._against(self.mine[0], part) for part in alike or shown[:1]}
        kinds = ("file", "same", "alike", "size", "perhaps", "other", "unseen")
        return next((kind for kind in kinds if kind in found), "unseen")


def _values(found):
    """The labels that count."""
    return {k: v["value"] for k, v in (found or {}).items() if v["state"] == "sure"}


def _parts(mine, theirs):
    """Each part of the message: same, new, or unknown if one of the two lacks it."""
    return {
        axis: "unknown"
        if axis not in mine or axis not in theirs
        else "same"
        if mine[axis] == theirs[axis]
        else "new"
        for axis in REASON
    }


def _says(parts, words):
    """If two ads say the same. None if nobody can tell, because too much is unknown.

    One clear difference is enough to tell them apart. A label that nobody is sure of
    can't make a message new, and it can't make it the same either. If only the question
    is known to be the same, that is all it says.
    """
    if words:
        return "same"
    if "new" in parts.values():
        return "new"
    if "unknown" not in parts.values():
        return "same"
    return "question" if parts[QUESTION] == "same" else None


def _tokens(ad):
    return tokens(*(given(key, ad[key]) for key in ("headline", "text")))


def _differ(new, other):
    """The words that only one of two ads has. One of them can change the offer."""
    said = lambda ad: " | ".join(
        filter(None, (given(key, ad[key]) for key in ("headline", "text")))
    )
    plain = lambda text: text.strip(" |").replace(" | ", " … ")
    found = differences(said(new), said(other))
    return [(plain(mine), plain(theirs)) for mine, theirs in found]


def _pair_said(mine, theirs, name):
    if mine and theirs:
        return f"“{mine}” here and “{theirs}” in {name}"
    return f"“{mine}” only here" if mine else f"“{theirs}” only in {name}"


def _first(pairs, name):
    """The words that differ, short enough for a first line. Amounts come first."""
    number = lambda pair: not any(sign.isdigit() for text in pair for sign in text)
    short = lambda text: text if len(text) <= 60 else text[:59].rstrip() + "…"
    said = [
        _pair_said(short(one), short(two), name)
        for one, two in sorted(pairs, key=number)
    ]
    more = f", and {len(said) - FIRST} more" if len(said) > FIRST else ""
    return "; ".join(said[:FIRST]) + more


def _differing(rows):
    """The sentence about those words. `rows` holds each other ad with its words."""
    said = [_pair_said(*pair, name) for name, pairs in rows for pair in pairs]
    if not said:
        return ""
    more = f"; and {len(said) - SHOWN} more" if len(said) > SHOWN else ""
    return (
        f"These words differ: {'; '.join(said[:SHOWN])}{more}. One word can change an"
        " offer, so check that each is right."
    )


def _kind(new, mine, version, theirs):
    """If they are made the same way. None if a label for that isn't clear on both."""
    if new["format"] != version["format"]:
        return False
    pairs = [(mine[a], theirs[a]) for a in LOOK if a in mine and a in theirs]
    if any(one != other for one, other in pairs):
        return False
    return True if len(pairs) == len(LOOK) else None


def _equal(row):
    """If the words are the same, with the signs that say something."""
    return row["words"] and not row["differ"]


def _clash(mine, theirs):
    """The parts of the message where two clear labels don't agree."""
    return [
        (axis, mine[axis], theirs[axis])
        for axis in REASON
        if axis in mine and axis in theirs and mine[axis] != theirs[axis]
    ]


def _best(rows):
    """Of the versions of one ad: the closest look and the closest message.

    That is one version if it has both. If two are as close, the one that shows no change
    counts, then the one that people see now.
    """
    how = lambda row: (CLOSE.get(row["looks"], 0), row["shared"])
    last = lambda row: (*row["exact"], row["now"], float(row["spend"]))
    looks = [row for row in rows if row["looks"] in CLOSE]
    says = [row for row in rows if row["says"] == "same"]
    look = max(
        looks,
        key=lambda r: (how(r), r["says"] == "same", r["words"], _equal(r), *last(r)),
        default=None,
    )
    say = max(
        says, key=lambda r: (r["words"], how(r), _equal(r), *last(r)), default=None
    )
    if not look or not say or how(look) == how(say):
        return [row for row in (say or look,) if row]
    if look["says"] == "same" and look["words"] >= say["words"]:
        return [look]
    return [look, say]


def compare(drafts, store, new, ads, found, known):
    """The answer, what it is based on, and the ads that come closest."""
    mine, said, rows, every = _values(found), _tokens(new), [], []
    pictures = _Pictures(drafts, store, new, known)
    unchecked, films, maybe, asks = [], [], [], []
    for ad in ads:
        ours = []
        for version in ad["versions"]:
            theirs = _values(version["labels"])
            alike = same_words(said, _tokens(version))
            # Meta can show these words next to another picture, or not at all.
            swapped = alike and version["mixed"]
            alike = alike and not swapped
            looks, shared = pictures.look(version)
            steady = looks == "file" or looks == "same" and pictures.steady(version)
            parts = _parts(mine, theirs)
            ours.append(
                dict(
                    ad=version["name"],
                    now=version["name"] == ad.get("newest", ad["versions"][-1]["name"]),
                    exact=(steady, _same_text("button", new, version) != "new"),
                    swapped=swapped,
                    looks=looks,
                    shared=shared,
                    says=_says(parts, alike),
                    words=alike,
                    differ=_differ(new, version) if alike else [],
                    clash=_clash(mine, theirs) if alike else [],
                    kind=_kind(new, mine, version, theirs) if found else None,
                    parts=parts,
                    spend=str(version["sums"]["spend"]),
                )
            )
        rows += _best(ours)
        every += ours
        if all(row["says"] != "same" for row in ours) and any(
            row["says"] != "new" for row in ours
        ):
            unchecked.append(ad["ad"])
            asks += [row for row in ours if row["says"] == "question"]
        if any(row["looks"] == "unseen" for row in ours):
            films.append(ad["ad"])
        maybe += [row["ad"] for row in ours if row["looks"] == "perhaps"]
    spend = lambda row: float(row["spend"])
    look = lambda row: (CLOSE.get(row["looks"], 0), row["shared"])
    same = lambda row: list(row["parts"].values()).count("same")
    looks = [row for row in rows if row["looks"] in CLOSE]
    last = lambda r: (r["now"], spend(r))
    looks.sort(
        key=lambda r: (
            *(look(r), r["says"] == "same", r["words"], _equal(r)),
            *(r["exact"], last(r)),
        ),
        reverse=True,
    )
    says = [row for row in rows if row["says"] == "same"]
    says.sort(
        key=lambda r: (
            *(look(r), r["words"], _equal(r), r["exact"]),
            *(r["kind"] is True, same(r), last(r)),
        ),
        reverse=True,
    )
    asks.sort(key=lambda r: (same(r), look(r), spend(r)), reverse=True)
    copies = [r for r in says if r["looks"] in ("file", "same")]
    copies += [r for r in says if r["looks"] == "size" and r["words"]]
    checked = len(ads) - len(unchecked)
    # Only with half of the ads checked is it worth saying that no ad matches.
    ready = QUESTION in mine and checked * 2 >= len(ads)
    video = new["parts"][0]["media"] == "video"
    known_look = [r for r in says if r["words"] and r["looks"] in CLOSE]
    if copies:
        key, close = "copy", copies
    elif known_look and not found:  # The words are enough, so it needs no labels.
        key, close = "another", known_look
    elif not found or not (says or asks or ready):
        # A label that waits for a person is one more step. No label at all isn't.
        waits = not found or found.get(QUESTION, {}).get("state") == "check"
        key, close = "open" if waits else "unclear", looks[:1] + says
    elif says:
        again = [r for r in says if r["looks"] in CLOSE or r["kind"]]
        key, close = ("another", again) if again else ("look", says)
        if looks and not again:
            key, close = "mix", [looks[0], says[0]]
        elif again:
            pass
        elif (video and films) or any(r["looks"] == "unseen" for r in says):
            key = "same_unseen"  # Labels alone can't show that a look is new.
        elif any(r["kind"] is None or r["looks"] == "perhaps" for r in says):
            key = "same_open"
    elif asks:
        near = [row for row in asks if row["looks"] in CLOSE]
        key, close = ("question_look", near) if near else ("question", asks)
    elif looks:
        # A carousel and a single picture of it share the same thing, both ways round.
        some = "cards" if len(new["parts"]) > 1 else "card"
        key, close = some if looks[0]["looks"] == "cards" else "message", looks
    elif video and films:
        key, close = "unseen", []
    else:
        key, close = "nomatch" if unchecked else "new", []
    # The ad that the answer is about, if it says the same.
    main = next((r for r in (*close, *says) if r["says"] == "same"), None)
    # The same picture stands first. The best look and the best message both stay.
    exact = [r for r in looks[:1] if CLOSE[r["looks"]] >= CLOSE["same"]]
    kept = []
    order = [*exact, *close[:1], *looks[:1], *says[:1], *close, *says, *looks]
    for row in order:
        if row not in kept and (key != "mix" or row in close):
            kept.append(row)
    return dict(
        key=key,
        ads=len(ads),
        checked=checked,
        unchecked=unchecked,
        main=main,
        rows=every,
        closest=kept[:CLOSEST],
        offers=[r for r in says if r["words"] and r["differ"]][:FIRST],
        swapped=max((r for r in every if r["swapped"]), key=look, default=None),
        perhaps=next(iter(maybe), None),
        more=max(0, len(kept) - CLOSEST),
        used=[a for a in REASON if a in mine],
        open_=[a for a in REASON if a not in mine] if found else None,
        video=video,
        films=films if video else [],
        cards=len(new["parts"]),
    )


# The new ad itself


def _part(path):
    check(path.suffix.lower() in PICTURES, f"{path.name}: Use PNG, JPEG, WebP or MP4.")
    check(path.is_file(), f"The kit can’t find {path.name}. Check where it is.")
    part, problem = _inspect(path)
    check(part, f"{path.name} {problem}")
    return part


def _read(files):
    parts = [_part(path) for path in files]
    check(len(parts) <= 10, "A carousel has up to 10 cards.")
    shapes = [_shape(part) for part in parts]
    check(
        all(one_shape(shape, shapes[0]) for shape in shapes),
        "These pictures have different shapes, and the cards of a carousel have one."
        " Give one size of the ad. The kit knows the same picture in other sizes.",
    )
    check(
        len(parts) == 1 or all(part["media"] == "image" for part in parts),
        "Check a video on its own.",
    )
    return parts


def unit(new, brand):
    """The new ad in the form that labels need. What it lacks is left open."""
    first = next(iter(brand["needs"]))
    version = dict(
        n=1,
        market=next(iter(brand["locations"])),
        question=NOT_SORTED if NOT_SORTED in brand["needs"] else first,
        goal="conversion",
        layout="",
        host="none",
        format=new["format"],
        headline=new["headline"] or "(no headline)",
        text=new["text"] or "(no post text)",
        button=new["button"] or "(no button)",
        permission=new["permission"],
        parts=new["parts"],
        problems=[None] * len(new["parts"]),
        vision=new["vision"],
    )
    made = _unit({"ad": new["id"]}, version, brand, "draft", None)
    made["intent"]["hypothesis"] = WHY
    return made


def _batch(new, brand):
    return dict(
        schema_version="1.0",
        workspace_id=brand["workspace_id"],
        brand_version=brand["version"],
        as_of=now(),
        inventory=dict(captured_at=None, complete=False, scope_verified=False),
        overlaps=[],
        units=[unit(new, brand)],
    )


def _labels(new, brand, tax):
    vision = new["vision"]
    if not vision or vision["taxonomy_version"] != tax["version"]:
        return None  # None yet, or from an earlier list of choices.
    return labels(
        unit(new, brand), brand["policy"]["minimum_confidence"], new["agreed"]
    )


class _Desk:
    """Everything one check needs, read once."""

    def __init__(self, workspace):
        from .ad_import import load
        from .load_ads import _kit

        self.workspace = Path(workspace)
        self.drafts, self.store = Drafts(workspace), Store(workspace)
        self.brand, self.tax, self.ads, self.guide, self.settings = load(workspace)
        self.command = lambda words: _kit(workspace, words)
        days = [day for ad in self.ads for day in ad["daily"]]
        self.newest = max(days, default=None)
        self.places = list(self.brand["locations"])
        from .ads_data import titles

        self.called = titles(self.ads)
        self.versions = {
            version["name"]: (ad, version)
            for ad in self.ads
            for version in ad["versions"]
        }
        self.titles = {
            name: self.called[ad["ad"]] for name, (ad, _) in self.versions.items()
        }
        self.rule = rule(self.ads, self.settings, quick_look(self.ads))

        self.labelled = any(
            QUESTION in _values(version["labels"])
            for _, version in self.versions.values()
        )
        self.path = self.drafts.root / "alike.json"
        try:
            saved = read(self.path)
        except (OSError, ValueError):
            saved = {}
        # An older kit could call two plain pictures alike. So it looks at them again.
        self.known = saved["pairs"] if saved.get("version") == LOOK_ALIKE else {}
        self.seen = dict(self.known)

    def place(self, new):
        """Where the new ad runs, if someone said it or if there's only one place."""
        return new.get("market") or (self.places[0] if len(self.places) == 1 else "")

    def _against(self, new, found):
        """The answer with the ads of one place. The same ad elsewhere is no repeat."""
        place, here, apart, away = self.place(new), [], [], 0
        for ad in self.ads:  # An edit can move an ad, so each version counts apart.
            ours, theirs = [], []
            for version in ad["versions"]:
                where = version.get("market")
                near_ = not place or not where or where == place
                (ours if near_ else theirs).append(version)
            newest = ad["versions"][-1]["name"]
            here += [dict(ad, versions=ours, newest=newest)] if ours else []
            apart += [dict(ad, versions=theirs, newest=newest)] if theirs else []
            away += not ours
        # With no ad here yet, the others are still worth a look. A note says so.
        first = not here
        if first:
            here, apart, away = apart, [], 0
        with_ = lambda ads: compare(
            self.drafts, self.store, new, ads, found, self.known
        )
        result = with_(here)
        result.update(place=place, first=first, apart=away, elsewhere=[], unsure=False)
        if apart:
            far = with_(apart)
            looks = next((r for r in far["closest"] if r["looks"] in CLOSE), None)
            rows = [row for row in (far["main"], looks) if row]
            result["elsewhere"] = rows[:1] if rows[:1] == rows[1:] else rows
            result["unsure"] = bool(far["unchecked"])
        return result

    def today(self, new):
        """The answer with the ads that are here now, and the new ads that are twins."""
        found = _labels(new, self.brand, self.tax)
        result = self._against(new, found)
        result["twins"], result["same_words"] = [], []
        mine = self.place(new)
        for other in self.drafts.saved():
            if other["id"] == new["id"]:
                continue
            if mine and (theirs := self.place(other)) and theirs != mine:
                continue  # Nobody sees both of them in one place.
            # Each pair on its own. What two of them share says nothing about a third.
            one = self._pair(new, other)
            if one["key"] in ("copy", "another"):
                first = one["closest"][0]
                twin = dict(ad=other["id"], key=one["key"], words=first["words"])
                twin["differ"] = _differ(new, other) if first["words"] else []
                theirs = _values(_labels(other, self.brand, self.tax))
                clash = _clash(_values(found), theirs) if first["words"] else []
                twin["clash"] = self.clash(clash, other["id"])
                result["twins"].append(dict(twin, close=first["looks"] in CLOSE))
            elif any(row["words"] for row in one["closest"]):
                result["same_words"].append((other["id"], _differ(new, other)))
        self.remember()
        _judge(self, new, result)
        return result

    def _pair(self, *two):
        """What two new ads share. It's one answer for both, whichever came first."""
        content = lambda new: (
            [part["sha256"] for part in new["parts"]],
            *(new[key] for key in ("headline", "text", "button", "id")),
        )
        one, other = sorted(two, key=content)
        found = _labels(one, self.brand, self.tax)
        both = one, [self._as_ad(other)]
        return compare(self.drafts, self.drafts, *both, found, self.known)

    def remember(self):
        """Two pictures stay as alike as they were, so nobody opens them again."""
        if self.known == self.seen:
            return
        used = {p["sha256"] for new in self.drafts.saved() for p in new["parts"]}
        self.known = {k: v for k, v in self.known.items() if k.split()[0] in used}
        self.seen = dict(self.known)
        write_current(self.path, _dump(dict(version=LOOK_ALIKE, pairs=self.known)))

    def look(self, new):
        """Compare it because someone asked, and keep that answer with its date."""
        self.drafts.write(new)
        result = self.today(new)
        new["result"] = dict(
            key=result["key"],
            title=headline(result, self),
            on=now()[:10],
            ads=result["ads"],
            checked=result["checked"],
            twin=(twin_of(result) or {}).get("says"),
            twins=[[twin["ad"], twin["key"]] for twin in result["twins"]],
        )
        self.drafts.write(new)
        return result

    def _as_ad(self, new):
        """Another new ad, in the form of one that ran."""
        found = _labels(new, self.brand, self.tax)
        version = dict(new, name=new["id"], mixed=False, labels=found, sums=sums([]))
        return dict(ad=new["id"], versions=[version])

    def named(self, axis, value):
        return naming(axis, value, self.brand, self.guide)[0]

    def clash(self, rows, name):
        """Where the labels of two ads don't agree, in words."""
        titles = dict(PARTS)
        return [
            f"{titles[axis]}: {self.named(axis, one)} here and"
            f" {self.named(axis, two)} in {name}"
            for axis, one, two in rows
        ]


def _here(result):
    """The place, if ads of another place were left out of the answer."""
    apart = result["apart"] or result["elsewhere"]
    return f" in {words(result['place'])}" if apart else ""


def _named_there(desk, row):
    """An ad with the place it ran in."""
    where = desk.versions[row["ad"]][1].get("market")
    return f"“{desk.titles[row['ad']]}”" + (f" in {words(where)}" if where else "")


def _only_elsewhere(result):
    """If this is the first ad in a place, and an ad of another place is the same."""
    main = result["main"]
    same = main and not main["differ"] and not main["clash"]
    return result["first"] and same and result["key"] in ("copy", "another")


def _swapped(result):
    """An ad that has these words among the ones Meta swaps, if no other says it."""
    return result["key"] in NO_MATCH and result["swapped"]


def _look_twice(result):
    """If it's the same ad, but something in the picture seems to have changed."""
    main, change = result["main"], result.get("change")
    same = main and _equal(main) and not main["clash"] and result["key"] == "copy"
    if not same or not change or change["row"] is not main:
        return False
    return change["states"]["picture"] == "near"


def headline(result, desk):
    """The answer in a few words. It never claims more than what was compared."""
    said, there = _headline(result, desk), result["elsewhere"]
    if result["key"] in NO_MATCH and there and result["test"] != "clean":
        said += f". Also look at {_named_there(desk, there[0])}"
    return said


def _headline(result, desk):
    key, here = result["key"], _here(result)
    some = f"{result['checked']} of {result['ads']} ads{here}"
    main = result["main"]
    if result.get("test") == "clean":
        change = result["change"]
        called = f"“{desk.titles[change['row']['ad']]}”"
        said = f"A test of the {TESTS[result['testing']]}, next to {called}"
        differ = _first(change["differ"], called)
        return f"{said}. Check {differ}" if differ else said
    if _only_elsewhere(result):
        return (
            f"Your first ad in {words(result['place'])}. It’s like"
            f" {_named_there(desk, main)}"
        )
    if row := _swapped(result):
        return f"“{desk.titles[row['ad']]}” has these words too. Look at both"
    if _look_twice(result):
        return f"{ANSWERS[key][0]}. Look at both pictures"
    if key == "new" and (result["elsewhere"] or result["unsure"]):
        return f"New{here}"
    if key == "new" and result["perhaps"]:
        return "New message. Look at both pictures"
    if main and main["words"] and key not in UNDECIDED and not _equal(main):
        called = f"“{desk.titles.get(main['ad'], main['ad'])}”"
        # Labels can say how an ad is made. Only the pictures say that two look alike.
        how = "kind" if key == "another" and main["looks"] not in CLOSE else key
        start = CHANGED.get(how, "Nearly the same words as an ad you have")
        said = f"{start}. But check {_first(main['differ'], called)}"
        return said + ". Their labels disagree too" * bool(main["clash"])
    if main and main["clash"] and key not in UNDECIDED:
        return f"{ANSWERS[key][0]}. But the labels disagree"
    if main and key == "copy" and not main["words"]:
        return "Same picture, other words. The labels match"
    if key in NO_MATCH and result["checked"] < result["ads"]:
        return {
            "message": f"Same look. No match for the message in {some}",
            "cards": f"Some cards reused. No match for the message in {some}",
            "card": f"Picture reused. No match for the message in {some}",
            "unseen": f"No match in {some}. The look wasn’t compared",
        }.get(key, f"No match in {some}")
    return ANSWERS[key][0]


def _kind_of(result):
    """The color of the answer. Words to check first are never a good sign."""
    main = result["main"]
    if result.get("test") == "clean":
        return ""  # They want these two to be alike.
    if _only_elsewhere(result) or _swapped(result):
        return ""
    if result["elsewhere"] or result["unsure"] or result["perhaps"]:
        if result["key"] == "new":  # Not in every place, or nobody can tell yet.
            return ""
    if main and result["key"] not in UNDECIDED and (main["differ"] or main["clash"]):
        return "gap"
    return ANSWERS[result["key"]][1]


def means(result):
    """What to do with the answer."""
    main, key = result["main"], result["key"]
    if result.get("test") == "clean":
        return "Only that differs, as you planned. So the result can say something about it."
    if _only_elsewhere(result):
        return "That’s fine, unless the same people see both."
    if _swapped(result):
        return (
            "Meta swaps the words or pictures of that ad, so some people may see the"
            " same thing already."
        )
    if _look_twice(result):
        return (
            "The words are the same, but the kit sees a change in the picture. It can be"
            " as small as a price. If you test that on purpose, keep both."
        )
    if key == "new" and (result["elsewhere"] or result["unsure"]):
        return (
            f"It adds something your ads{_here(result)} don’t have yet. That doesn’t mean"
            " it will work better."
        )
    if key in UNDECIDED or not main:
        return ANSWERS[key][2]
    if main["words"] and (main["differ"] or main["clash"]):
        return OFFER
    if key == "copy" and not main["words"]:
        return "Read both before you combine them or drop one."
    return ANSWERS[key][2]


def last_check(new, result, desk):
    """What the last check said, if today's answer is another one."""
    last = new.get("result")
    if not last or last["key"] not in ANSWERS:
        return None
    title, twin = last.get("title", ANSWERS[last["key"]][0]), last.get("twin")
    today = [[one["ad"], one["key"]] for one in result["twins"]]
    # One more equal ad doesn't make the earlier warning wrong.
    gone = twin and any(pair not in today for pair in last.get("twins", ()))
    if title == headline(result, desk) and not gone:
        return None
    return dict(on=last["on"], title=f"{twin}. {title}" if gone else title)


def _some(names):
    if len(names) > NAMED + 1:
        names = [*names[:NAMED], f"{len(names) - NAMED} more"]
    return listed(names)


def _left(desk, result):
    """The loaded ads that nobody can compare by what they say, in one sentence."""
    names = [desk.called[ad] for ad in result["unchecked"]]
    return names and f"{len(names)} couldn’t be checked: {_some(names)}."


def _shares(twins):
    """What new ads share in what they say, and no more than the kit compared."""
    some = {
        "the same words" if twin["words"] else "the same question, audience and reason"
        for twin in twins
    }
    return ", or ".join(sorted(some))


def _twin_line(twin):
    """The first line about a new ad with nearly the same words."""
    name = twin["ad"]
    start = "Nearly the same words as"
    if twin["key"] == "copy":
        start = "Same picture and nearly the same words as"
        if not twin["differ"]:
            start = "Same picture and the same words as"
    ends = [f"check {_first(twin['differ'], name)}"] if twin["differ"] else []
    ends += ["their labels disagree"] if twin["clash"] else []
    return f"{start} {name}, but {', and '.join(ends)}"


def twin_of(result):
    """The first line, if another new ad is nearly the same.

    Pictures, words and labels are three kinds of evidence. If the words differ or the
    labels disagree, the first line says so, and nothing here calls it one idea.
    """
    if not (twins := result["twins"]):
        return None
    changed = [twin for twin in twins if twin["differ"] or twin["clash"]]
    alike = [twin for twin in twins if twin not in changed]
    copies = [twin for twin in alike if twin["key"] == "copy" and twin["words"]]
    other = [twin for twin in alike if twin["key"] == "copy" and not twin["words"]]
    ideas = [twin for twin in alike if twin["key"] != "copy"]
    names = lambda some: listed([twin["ad"] for twin in some])
    whose = lambda some: "They" if some == twins else f"{names(some)} and this one"
    says, why = [], []
    if copies:
        says.append(f"Almost the same as {names(copies)}")
        why.append(
            f"{whose(copies)} have nearly the same picture and the same words. So these"
            " new ads count as one idea."
        )
    if ideas:
        how = "The same idea as" if not says else "and the same idea as"
        says.append(f"{how} {names(ideas)}")
        close = all(twin["close"] for twin in ideas)
        made = "their pictures look alike" if close else "they’re made the same way"
        why.append(f"{whose(ideas)} have {_shares(ideas)}, and {made}.")
        why.append("So these new ads count as one idea.")
    says = [", ".join(says)] if says else []
    if other:
        says.append(f"Same picture as {names(other)}, in other words")
        why.append(
            f"{whose(other)} have nearly the same picture and the same question,"
            " audience and reason."
        )
    if any(not twin["words"] for twin in alike):
        why = [text for text in why if text != "So these new ads count as one idea."]
        why.append(LABELS_ONLY)
    if changed:
        says += [_twin_line(twin) for twin in changed[:FIRST]]
        if len(changed) > FIRST:
            says.append(f"{len(changed) - FIRST} more with words that differ")
        how = {twin["key"] == "copy" for twin in changed}
        near_ = "nearly the same picture and " if how == {True} else ""
        differs = any(twin["differ"] for twin in changed)
        why.append(f"{whose(changed)} have {near_}{'nearly ' * differs}the same words.")
        why.append(_differing([(twin["ad"], twin["differ"]) for twin in changed]))
        if clash := [text for twin in changed for text in twin["clash"]]:
            why.append(
                f"Their labels disagree. {'; '.join(clash)}. One of the labels can be"
                " wrong."
            )
        why.append(OFFER)
    return dict(
        ads=[twin["ad"] for some in (copies, ideas, other, changed) for twin in some],
        says=". ".join(says),
        why=" ".join(filter(None, why)),
    )


def _look_of(result, called):
    """What the picture has in common with the ads that ran."""
    close = [row for row in result["closest"] if row["looks"] in CLOSE]
    no_ad = f"No ad{_here(result)}"
    if not close:
        if result["films"]:
            return (
                f"{no_ad} uses this video file. The look wasn’t compared, because the kit"
                " can’t see if two video files look alike."
            )
        if result["video"]:
            return f"{no_ad} uses this video file."
        if result["key"] == "same_unseen":
            return "The look wasn’t compared, because that ad has no picture here."
        if result["perhaps"]:
            return f"{no_ad} clearly has the same picture."
        return f"{no_ad} has nearly the same picture."
    first, name = close[0], called(close[0])
    if first["looks"] == "cards":
        if result["cards"] == 1:
            return f"The picture is also a card in {name}."
        rows = [row for row in close if row["looks"] == "cards"]
        start = f"{first['shared']} of {result['cards']} cards"
        verb = "is" if first["shared"] == 1 else "are"
        more = [f"{row['shared']} from {called(row)}" for row in rows[1:]]
        return f"{listed([f'{start} {verb} from {name}', *more])}."
    many = "cards" if result["cards"] > 1 else "picture"
    be = "are" if result["cards"] > 1 else "is"
    return {
        "file": f"The {many} {be} the same as in {name}.",
        "same": f"The {many} {be} nearly the same as in {name}.",
        "order": f"The cards are the same as in {name}, in another order. So only the"
        " start is new.",
        "size": f"The {many} look{'s' * (be == 'is')} like {name} in another size.",
        "alike": f"The design looks like {name}, with another picture.",
    }[first["looks"]]


def because(desk, result):
    """What the answer is based on, in a few sentences."""
    titles, key = desk.titles, result["key"]
    called = lambda row: f"“{titles.get(row['ad'], row['ad'])}”"
    close = result["closest"]
    look = next((r for r in close if r["looks"] in CLOSE), None)
    says = next((r for r in close if r["says"] == "same"), None)
    # The ad in the title comes first, unless another one has a picture that is closer.
    front = result["change"]["row"] if result.get("test") == "clean" else result["main"]
    if front in close:
        says = front if front["says"] == "same" else says
        if CLOSE.get(front["looks"], 0) >= CLOSE.get(look and look["looks"], 1):
            look = front
            close = [front, *(row for row in close if row is not front)]
            result = dict(result, closest=close)
    picture, message = _look_of(result, called), ""
    if says:
        same = says is look
        message = (
            "It has the same question, audience and reason too."
            if same
            else f"It has the same question, audience and reason as {called(says)}."
        )
        message += f" {LABELS_ONLY}"
        if says["words"]:
            where = "there too" if same else f"as in {called(says)}"
            message = f"The words are nearly the same {where}."
            if differ := _differing([(called(says), says["differ"])]):
                message += f" {differ}"
            if clash := desk.clash(says["clash"], called(says)):
                message += f" Their labels disagree. {'; '.join(clash)}."
            if _equal(says):  # An exact match doesn't hide another offer next to it.
                for row in result["offers"]:
                    message += f" {called(row)} has nearly the same words too."
                    message += f" {_differing([(called(row), row['differ'])])}"
    elif key in NO_MATCH:
        whom = " for these people" if MESSAGE[1] in result["used"] else ""
        why = " for this reason" if "angle" in result["used"] else ""
        message = f"No ad{_here(result)} answers this question{whom}{why}."
        if left := _left(desk, result):
            message = f"No ad{_here(result)} that could be checked says this. {left}"
    elif key in HALF:
        message = _shared(result["closest"], called)
    if key == "another" and not look and result["films"]:
        message += " The labels say that both are made the same way."
    if not look and not result["films"]:
        if key == "another":
            picture = "The picture is another one, but it’s the same kind of ad."
        if key == "same_open":
            picture = (
                "The picture is another one, but the labels don’t say if it’s made the"
                " same way."
            )
            if result["perhaps"]:
                picture = "It isn’t clear if the picture is another one."
        if key == "look":
            picture = "No ad with this message looks like it."
    if key == "open" and result["open_"] and QUESTION in result["open_"]:
        message = "It isn’t sure yet which question the ad answers."
    if key == "unclear":
        message = "The ad doesn’t clearly show which question it answers."
        if QUESTION in result["used"]:
            message = (
                f"Only {result['checked']} of {result['ads']} loaded ads have labels that"
                " are clear enough. So the kit can’t tell if this message is new."
            )
    return " ".join(filter(None, (picture, message)))


def _shared(close, called):
    """What an ad has in common if its labels don't say enough for a whole message."""
    row = next(row for row in close if row["says"] == "question")
    names = {MESSAGE[1]: "who it’s for", "angle": "the reason to care"}
    open_ = [names[axis] for axis, state in row["parts"].items() if state == "unknown"]
    said = f"{called(row)} answers the same question"
    said += " for the same people" * (row["parts"][MESSAGE[1]] == "same")
    said += ", for the same reason" * (row["parts"]["angle"] == "same")
    verb = "isn’t" if len(open_) == 1 else "aren’t"
    return (
        f"{said}. But {listed(open_)} {verb} clear in both ads, so the kit can’t tell if"
        " it’s the same idea."
    )


def _same_text(field, mine, theirs):
    """If a new ad has the words of another one: same, new, or unknown."""
    one, two = (given(field, ad.get(field)) for ad in (mine, theirs))
    if not mine.get(field) or not theirs.get(field):
        return "unknown"
    return "same" if spelled(one) == spelled(two) else "new"


def _picture(row):
    """If the picture is the same, nearly the same, another one, or if nobody can tell."""
    if row["looks"] in ("file", "same"):
        return "same" if row["exact"][0] else "near"
    return "unknown" if row["looks"] in ("size", "perhaps", "unseen") else "new"


def _stops(desk, result, row):
    """Why this ad can't be the other half of a test, whatever differs."""
    ad, version = desk.versions[row["ad"]]
    called, place = f"“{desk.titles[row['ad']]}”", result["place"]
    where, found = version.get("market"), []
    if version is not ad["versions"][-1]:
        found.append(f"{called} shows something else now. This was an earlier version.")
    if version["mixed"]:
        found.append(
            f"Meta swaps the words or pictures of {called}, so people don’t all see the"
            " same ad."
        )
    if len(desk.places) > 1 and where != place:
        if not place:
            found.append("Nobody said where this ad runs. Say the place with --market.")
        elif not where:
            found.append(f"Your files don’t say where {called} ran.")
        else:
            found.append(f"{called} ran in {words(where)}, not in {words(place)}.")
    return found


def _judge(desk, new, result):
    """What differs from the closest ad, and if that is the test someone wants.

    The kit never guesses their plan. A test needs no labels: if one thing differs, that
    is easy to see.
    """
    meant, every = new.get("testing") or "", result.pop("rows")
    result.update(testing=meant, test="", change=None)
    near_ = [row for row in result["closest"] if row["looks"] in CLOSE]
    row = result["main"] or next(iter(near_), None)
    if meant:
        some = [r for r in every if r["looks"] in CLOSE or r["words"] or r is row]
        found = [_change(desk, new, result, r) for r in some]
        # The ad that fits the test comes before the one that looks closest.
        change = min(found, key=lambda c: _fit(desk, meant, c), default=None)
    elif row and result["key"] not in UNDECIDED:
        change = _change(desk, new, result, row)
    else:
        return
    if meant and change:
        clean = not any(_fit(desk, meant, change)[:2])
        result["test"] = "clean" if clean else "mixed"
        if change["row"] not in result["closest"]:
            result["closest"] = [change["row"], *result["closest"]][:CLOSEST]
    result["change"] = change


def _change(desk, new, result, row):
    """Which parts of two ads differ, as far as the kit can see."""
    _, version = desk.versions[row["ad"]]
    states = {"picture": _picture(row)}
    for field in ("headline", "text", "button"):
        states[field] = _same_text(field, new, version)
    # The words are the same if only signs, capitals or an emoji differ. People see that.
    signs = [
        field
        for field, state in states.items()
        if field != "picture"
        and state == "new"
        and not differences(*(given(field, ad[field]) for ad in (new, version)))
    ]
    return dict(
        row=row,
        states=states,
        signs=signs,
        refiled=states["picture"] == "same" and row["looks"] != "file",
        changed=[f for f, state in states.items() if state in ("new", "near")],
        differ=_differ(new, version),
        earlier=version is not desk.versions[row["ad"]][0]["versions"][-1],
        stops=_stops(desk, result, row),
    )


def _fit(desk, meant, change):
    """How well an ad fits as the other half of a test. The lowest one fits best."""
    row, states = change["row"], change["states"]
    # A button that nobody gave is only a gap in what the kit knows.
    others = [
        field
        for field, state in states.items()
        if field != meant
        and state != "same"
        and (field, state) != ("button", "unknown")
    ]
    tested = meant in change["changed"]
    running = desk.versions[row["ad"]][0]["running"]
    how = -CLOSE.get(row["looks"], 0), running is not True, -float(row["spend"])
    fits = bool(others) or not tested, bool(change["stops"])
    return (*fits, len(others), not tested, *how, row["ad"])


def _named(fields):
    return listed([f"the {TESTS[field]}" for field in fields])


def decision(desk, new, result):
    """Four things that are easy to mix up, each on its own, and the one next step.

    If the pictures are the same, if the words are, if that is a test, and if anybody
    looked at the proof. A label or a picture alone never answers for the others.
    """
    if not result["change"]:
        return None
    row, states, changed = (result["change"][k] for k in ("row", "states", "changed"))
    called = f"“{desk.titles[row['ad']]}”"
    signs = result["change"]["signs"]
    other = [f for f in ("headline", "text", "button") if states[f] == "new"]
    blank = [f for f in ("headline", "text", "button") if states[f] == "unknown"]
    said = "The same."
    if other:
        said = f"T{_named(other)[1:]} {'differs' if len(other) == 1 else 'differ'}."
        if other == signs:
            said += " Only signs or capitals do."
    if blank:
        said = "" if len(blank) == 3 else said + " "
        said += f"Not known for {_named(blank)}."
    rows = [
        ("Picture", _looks(row, result["cards"]) + ".", states["picture"]),
        ("Words", said, "new" if other else "unknown" if blank else "same"),
        ("Proof", *_proof(desk, new, row)),
        ("As a test", _as_test(result, states, changed), ""),
    ]
    return dict(
        beside=called,
        checks=[dict(about=a, says=s, state=state) for a, s, state in rows],
        next=_next(result, row, other, called),
    )


def _proof(desk, new, row):
    """A new layout isn't a new reason to believe the ad. Only the labels tell."""
    found = (
        _labels(new, desk.brand, desk.tax) or {},
        desk.versions[row["ad"]][1]["labels"] or {},
    )
    both = [_values(labels_).get(PROOF) for labels_ in found]
    if None in both:
        start = "Nobody checked it on both ads."
        if all(PROOF in labels_ for labels_ in found):
            start = "The label isn’t clear on both ads."
        return f"{start} So a new picture may still show the same proof.", "unknown"
    mine, theirs = (desk.named(PROOF, value) for value in both)
    if both[0] == both[1]:
        return f"The same kind: {mine}.", "same"
    return f"{mine} here, {theirs} there.", "new"


def _as_test(result, states, changed):
    meant = result["testing"]
    unknown = [field for field, state in states.items() if state == "unknown"]
    others = [field for field in changed if field != meant]
    stops = result["change"]["stops"]
    if result["test"] == "clean":
        said = f"You test the {TESTS[meant]}, and only that differs."
        if result["change"]["refiled"]:
            said += " The picture is another file, and the kit sees no change in it."
        return said + " The button isn’t known." * ("button" in unknown)
    if meant and meant not in changed:
        how = "isn’t known for both" if meant in unknown else "is the same in both"
        return f"You said you test the {TESTS[meant]}, but it {how}."
    if meant and others == ["picture"] and states["picture"] == "near":
        return (
            f"You said you test the {TESTS[meant]}. The picture isn’t quite the same"
            " either. So the result can’t say which one did it."
        )
    if meant and others:
        return (
            f"You said you test the {TESTS[meant]}, but {_named(others)}"
            f" {'differs' if len(others) == 1 else 'differ'} too. So the result can’t say"
            " which one did it."
        )
    if meant and {*unknown} - {"button"}:
        return f"The kit can’t tell if only the {TESTS[meant]} differs."
    if meant:
        return f"Only the {TESTS[meant]} differs. But it’s no test yet. {stops[0]}"
    if len(changed) == 1 and not {*unknown} - {"button"}:
        if stops:
            return f"Only {_named(changed)} differs. But it’s no test yet. {stops[0]}"
        return (
            f"Only {_named(changed)} differs. It can be a test of that, if you mean it as"
            " one. Nobody said so."
        )
    if not changed:
        return "Nothing that the kit knows differs, so there is nothing to test."
    return "More than one thing differs, or isn’t known. So it can’t test one of them."


def _next(result, row, other, called):
    """One step. An answer about a repeat needs it most."""
    meant, main = result["testing"], result["main"]
    if result["test"] == "clean":
        differ = result["change"]["differ"]
        start = "Check that both are right. Then run" if differ else "Run"
        return f"{start} both to the same people on the same days, and change nothing else."
    if meant:
        change = result["change"]
        others = [f for f in change["changed"] if f != meant]
        near_ = others == ["picture"] and change["states"]["picture"] == "near"
        if near_ and meant in change["changed"]:
            return "Use the same picture in both. Then check it again."
        if not others and meant in change["changed"] and change["stops"]:
            return (
                "Compare it with an ad that runs in the same place and stays as it is."
            )
        return f"Make only the {TESTS[meant]} different from {called}, or check it as a new ad."
    if not main or result["key"] not in ("copy", "another"):
        return ""
    if _only_elsewhere(result):
        return "Check that the same people don’t see both. Then you can run it."
    if main["differ"]:
        return "Read the words that differ in both ads, and say which are right."
    if result["key"] == "copy" and result["change"]["earlier"]:
        return "It ran before. Look at how it did, and say why it should run again."
    if _look_twice(result):
        return (
            "The picture isn’t quite the same. Look at both. If the change doesn’t matter,"
            f" don’t run it next to {called}."
        )
    if result["key"] == "copy" and not other and main["words"]:
        return f"Don’t run it next to {called}. The kit sees nothing new in it."
    if len(result["change"]["changed"]) == 1:
        return "Say if you test one change. If not, change what it says or shows first."
    return (
        "Read both. If they say the same, keep one. For a new idea, change what it says"
        " or shows first."
    )


def _runs(desk):
    """Which of the loaded ads run now, as far as the files say."""
    known = [ad["running"] for ad in desk.ads if ad["running"] is not None]
    days = [ad.get("status_on") for ad in desk.ads if ad["running"] is not None]
    return dict(
        running=sum(known) if known else None,
        unknown=len(desk.ads) - len(known),
        status_from=min(filter(None, days), default=None),
    )


def notes(desk, new, result):
    rows, titles, key = [], desk.titles, result["key"]
    if perhaps := result["perhaps"]:
        rows.append(
            f"“{titles.get(perhaps, perhaps)}” may have the same picture in another size."
            " Look at both."
        )
    if some := result.get("same_words"):
        have = "has" if len(some) == 1 else "have"
        said = f"{listed([name for name, _ in some])} {have} nearly the same words as"
        rows.append(f"{said} this one. {_differing(some)}".strip())
    rows += _where(desk, result)
    keys = ("another", "look", "same_unseen", "same_open", "mix")
    if key in keys and (left := _left(desk, result)):
        rows.append(f"{left} So another ad may be closer.")
    open_ = [a for a in result["open_"] or () if a != QUESTION]
    if open_ and QUESTION in result["used"] and key != "copy":
        lacks = {MESSAGE[1]: "who it speaks to", "angle": "the reason to care"}
        rows.append(
            f"The ad doesn’t clearly show {listed([lacks[a] for a in open_])}, so the kit"
            " compared without that."
        )
    runs = _runs(desk)
    if runs["running"] is None:
        rows.append("Your files don’t say which ads are running now.")
    elif not runs["running"]:
        when = f" Their status is from {runs['status_from']}." * bool(
            runs["status_from"]
        )
        said = "None of your loaded ads is running."
        if runs["unknown"]:
            said = (
                f"No ad is known to run. The files don’t say it for {runs['unknown']}."
            )
        rows.append(said + when)
    if result["video"]:
        rows.append(
            "The kit only knows the same video file. If two videos look alike, the"
            " labels have to show it."
        )
    text = " ".join((new["headline"], new["text"])).casefold()
    rows += [
        f"The brand doesn’t use “{term}”."
        for term in desk.brand["forbidden_terms"]
        if term.casefold() in text
    ]
    return rows


def _where(desk, result):
    """What the place and the dates of the other ad mean for this answer."""
    rows, main, titles = [], result["main"], desk.titles
    if result["test"] == "clean":  # Then the answer is about the other half.
        main = result["change"]["row"]
    again = main and (result["test"] == "clean" or result["key"] in ("copy", "another"))
    if result["first"]:
        rows.append(
            f"You have no ad in {words(result['place'])} yet. So this compares with your"
            " ads in other places."
        )
    if there := result["elsewhere"]:
        said = [f"{_named_there(desk, row)} {_in_common(row)}." for row in there]
        said += [_differing([(_named_there(desk, there[0]), there[0]["differ"])])]
        said += ["That is no repeat, unless the same people see both."]
        rows.append(" ".join(filter(None, said)))
    if result["testing"] and not result["change"] and there:
        rows.append(
            f"No ad in {words(result['place'])} is close enough to be the other half of"
            f" this test. {_named_there(desk, there[0])} is close, but it ran there."
        )
    elif result["testing"] and not result["change"]:
        rows.append(
            "No loaded ad is close enough to be the other half of this test. The kit"
            " doesn’t look for it among your other new ads."
        )
    if again and not result["first"] and not result["place"]:
        where = desk.versions[main["ad"]][1].get("market")
        there = f" “{titles[main['ad']]}” ran in {words(where)}." if where else ""
        rows.append(
            f"Nobody said where this ad runs.{there} In another place it’s no repeat. Say"
            " the place with --market."
        )
    if (
        again
        and desk.versions[main["ad"]][0]["versions"][-1]
        is not (desk.versions[main["ad"]][1])
    ):
        rows.append(
            f"“{titles[main['ad']]}” shows something else now. This was an earlier"
            " version."
        )
    elif again:
        ad = desk.versions[main["ad"]][0]
        last = max(ad["daily"], default=None)
        if ad["running"] is False and last:
            rows.append(
                f"“{titles[main['ad']]}” isn’t running. Its last day in your files is"
                f" {last}."
            )
        elif ad["running"] is None:
            rows.append(f"Your files don’t say if “{titles[main['ad']]}” runs now.")
    return rows


def _in_common(row):
    """What an ad of another place shares with the new one."""
    if row["words"] and not row["differ"] and row["looks"] in ("file", "same"):
        return "is nearly the same ad"
    shares = {
        "file": "the same picture",
        "same": "nearly the same picture",
        "order": "the same cards in another order",
        "size": "a picture that looks alike in another size",
        "alike": "a design that looks alike",
        "cards": "a picture of this ad in its cards",
    }
    has = [shares[row["looks"]]] if row["looks"] in shares else []
    if row["words"]:
        has.append("nearly the same words")
    elif row["says"] == "same":
        has.append("the same question, audience and reason")
    return f"has {listed(has)}"


def compared(desk, result):
    """How far the answer goes: which ads, and what is unknown about them."""
    runs = _runs(desk)
    return dict(
        rule=LOOK_ALIKE,
        place=words(result["place"]) if result["place"] else None,
        elsewhere=result["apart"],
        same_people="Not checked",
        loaded=result["ads"],
        checked=result["checked"],
        not_checked=[desk.called[ad] for ad in result["unchecked"]],
        running=runs["running"],
        running_unknown=runs["unknown"],
        status_from=runs["status_from"],
        newest_day=desk.newest,
    )


def _missing(desk, result):
    """What the kit couldn't compare."""
    names = dict(PARTS)
    return dict(
        message_of=[desk.called[ad] for ad in result["unchecked"]],
        look_of=[desk.called[ad] for ad in result["films"]],
        not_clear_in_the_new_ad=[names[a] for a in result["open_"] or ()],
    )


def _looks(row, cards):
    looks = row["looks"] if row["looks"] in LOOKS else "other"
    if row["looks"] == "cards":
        return f"{row['shared']} of {cards} cards" if cards > 1 else "One of its cards"
    return LOOKS["kind" if looks == "other" and row["kind"] else looks]


def _close(desk, result):
    """The closest ads with what they share and how they did."""
    names, rows = dict(PARTS), []
    state = {"same": "same", "new": "different", "unknown": "not known"}
    runs = {True: "Running", False: "Not running", None: "Not known"}
    for row in result["closest"]:
        ad, version = desk.versions[row["ad"]]
        numbers = total([version["sums"]])
        rows.append(
            dict(
                ad=row["ad"],
                title=desk.titles[row["ad"]],
                looks=_looks(row, result["cards"]),
                says=(NEAR if row["differ"] else "The same words")
                if row["words"]
                else SAYS.get(row["says"], "Not compared"),
                parts={names[a]: state[found] for a, found in row["parts"].items()},
                running=runs[ad["running"]],
                **{key: numbers[key] for key in ("spend", "blank")},
                **{key: numbers[key] for key in ("results", "unknown", "each")},
                status=status(numbers, desk.rule),
            )
        )
    return rows


def _asked(desk, new):
    """The unsure labels that the answer needs, one question each."""
    found = _labels(new, desk.brand, desk.tax) or {}
    titles = {key: title for key, title, _ in PAGES}
    return [
        dict(
            label=titles[axis],
            says=desk.named(axis, found[axis]["value"]),
            why=found[axis]["why"],
            if_yes=desk.command(
                f"check-ad {new['id']} --agree {axis}={found[axis]['value']}"
            ),
        )
        for axis in REASON
        if axis in found and found[axis]["state"] == "check"
    ]


def _asks(brand):
    from .assistant_labels import EXACT, how_sure

    return f"{EXACT} {how_sure(brand)}"


def _job(desk, new):
    from .assistant_labels import job

    media = [desk.drafts.media / part["file"] for part in new["parts"]]
    batch = _batch(new, desk.brand)
    options = dict(replace=True, imported=True, fields=FIELDS)
    made = job(desk.brand, desk.tax, batch, media, **options)
    kept = ("to_label", "choices", "names", "sources", "proof", "guide", "write")
    return {key: made[key] for key in kept}


def _then(desk, new, result, twin):
    """The one next step, and what the assistant needs for it."""
    ident, more = new["id"], {}
    lacking = [
        name
        for key, name in (("headline", "headline"), ("text", "post text"))
        if not new[key]
    ]
    if result["key"] not in UNDECIDED or result["test"] == "clean":
        text = (
            "Show the person the page Check a new ad in My ads, and tell them the answer"
            " in one or two sentences. When they change the ad, run "
            + desk.command(f"check-ad {ident} FILE")
            + "."
        )
        if twin:
            text += " Start with twin, because it is about another new ad."
        main = result["main"]
        change = result["change"] or {}
        if change.get("differ") and result["test"] == "clean":
            text += " Read out the words that differ first, and ask if both are right."
        elif (main and main["differ"]) or any(t["differ"] for t in result["twins"]):
            text += (
                " Name the words that differ first. Don’t say that it is the same ad or"
                " the same offer, and don’t tell anyone to drop one before they read"
                " both."
            )
        if result["unchecked"] and result["key"] in (*NO_MATCH, *HALF):
            text += (
                " Offer to label the ads that couldn’t be checked. "
                + desk.command("save-labels")
                + " lists them. After that, run "
                + desk.command(f"check-ad {ident}")
                + " for an answer about all ads."
            )
    elif lacking:
        text = (
            f"Ask for the {listed(lacking)}. If there isn’t one, write the word none."
            " Then run "
            + desk.command(f'check-ad {ident} --headline "…" --text "…"')
            + "."
        )
    elif not desk.labelled:
        text = (
            "Label your loaded ads first. Then the kit can tell if this one says"
            " something new. Run " + desk.command("save-labels") + "."
        )
    elif not new["vision"] and new["permission"] != "documented":
        text = (
            "Ask if they may use this picture, because labelling it sends it to the"
            " company behind the assistant. After a yes, run "
            + desk.command(f"check-ad {ident} --permission yes")
            + "."
        )
    elif not new["vision"] and desk.settings.get("labeller") == "gemini":
        text = (
            "Your vision agent labels it. Run "
            + desk.command(f"tag-batch --model MODEL_ID --revision {ident}")
            + " with the options you used for your other ads. It first shows what it"
            " would send."
        )
    elif not new["vision"]:
        more = _job(desk, new)
        hosted = (
            "Give this to the person’s own agent, or save it for them. It does this: "
        )
        text = (
            (hosted if desk.settings.get("labeller") == "hosted" else "")
            + "Look at the picture and the words, and label this ad for what it shows."
            " Don’t copy the labels of the ads it looks like. Write the labels to a JSON"
            f" file in the shape under write. {_asks(desk.brand)} Then run "
            + desk.command(f"check-ad {ident} --labels FILE --assistant NAME")
            + "."
        )
    elif QUESTION in result["used"]:
        text = (
            "Tell the person that the loaded ads need clearer labels first. Then run "
            + desk.command("save-labels")
            + ". It lists the ads without labels, and the labels that wait for an answer."
            f" After that, run {desk.command(f'check-ad {ident}')}. If nothing there can"
            " be labelled, tell the person that the kit can’t say if the message is new."
        )
    elif ask := _asked(desk, new):
        more = dict(ask=ask)
        text = (
            "Ask the person about the labels under ask, with the picture. If one is"
            " right, run its if_yes."
        )
    else:
        text = (
            "Tell the person what the ad doesn’t show, because people won’t see it"
            " either. A clearer headline or picture helps. When they change it, run "
            + desk.command(f"check-ad {ident} FILE")
            + "."
        )
    return dict(more, then=text)


def report(desk, new, result, last=None):
    from .pages import shown as place

    twin, judged = twin_of(result), decision(desk, new, result)
    then, close = _then(desk, new, result, twin), _close(desk, result)
    if "to_label" in then:  # How an ad did could sway whoever labels this one.
        only = ("ad", "title", "looks", "says")
        close = [{key: row[key] for key in only} for row in close]
    else:
        page = ("blank", "unknown")  # An answer says these days in words.
        close = [
            {key: row[key] for key in row if key not in page}
            | known(row)
            | dict(each=cents(row["each"]))
            for row in close
        ]
    if result["key"] not in (*UNDECIDED, "new", "nomatch"):
        gaps = variety(desk.ads, desk.brand, desk.guide)["open"]
        then["no_ad_covers"] = {
            title: gaps[key] for key, title, _ in PAGES if gaps.get(key)
        }
    return dict(
        network=False,
        saved=True,
        ad=new["id"],
        twin=twin,
        answer=headline(result, desk),
        because=because(desk, result),
        means=means(result),
        decision=judged,
        last_check=last,
        compared=compared(desk, result),
        closest=close,
        more_like_these=result["more"],
        missing=_missing(desk, result),
        notes=[*notes(desk, new, result), NOTE],
        page=place(desk.workspace / "ads/index.html") + "#new",
        **then,
    )


def _refresh(desk, advice):
    from .ad_import import refresh

    refresh(desk.workspace, advice=advice)


def _said(value, name):
    """What a person gave. none means that there isn't one, and that's fine."""
    value = value.strip()
    return f"(no {name})" if value.casefold() == "none" else value


def check_ad(
    workspace,
    what=(),
    *,
    name=None,
    headline=None,
    text=None,
    button=None,
    permission=None,
    labels_file=None,
    assistant=None,
    agree=(),
    remove=(),
    market=None,
    testing=None,
    advice=None,
):
    """Take a new ad, its new words or picture, its labels or an answer about it."""
    what = [str(item) for item in what]
    ident = what[0] if what and re.fullmatch(r"new-\d+", what[0]) else None
    files = [Path(item) for item in what[1 if ident else 0 :]]
    desk = _Desk(workspace)
    drafts = desk.drafts
    if remove:
        check(not what, "Remove a new ad in a command of its own.")
        gone = [drafts.one(one)["id"] for one in remove]
        for one in gone:
            (drafts.root / f"{one}.json").unlink()
        drafts.tidy()
        _refresh(desk, advice)
        return dict(network=False, saved=True, removed=gone)
    if not what:
        return dict(
            network=False,
            new_ads=[_line(desk, new) for new in drafts.saved()],
            then="To check a new ad, run "
            + desk.command('check-ad PICTURE --headline "…" --text "…"')
            + ". Several pictures are the cards of one carousel.",
        )
    new, given = drafts.one(ident) if ident else None, {}
    check(desk.ads, "Load your ads first. Then the kit has something to compare with.")
    check(
        bool(labels_file) == bool(assistant),
        "To save labels, give --labels and --assistant together.",
    )
    check(
        market is None or market in desk.places,
        f"Use a place of this workspace: {listed(desk.places, 'or')}.",
    )
    if labels_file or agree:
        check(ident and not files, "Give the name of the new ad, such as new-001.")
        check(
            headline is text is button is None,
            "Give the new words in a command of their own. Then it needs new labels.",
        )
        new = _with_labels(desk, new, labels_file, assistant) if labels_file else new
        if agree:
            _agree(desk, new, agree)
    else:
        given = {
            key: _said(value, called)
            for key, value, called in (
                ("headline", headline, "headline"),
                ("text", text, "post text"),
                ("button", button, "button"),
            )
            if value is not None
        }
        parts = _read(files) if files else new["parts"]
        new = new or dict(
            schema=SCHEMA,
            id=drafts.name(),
            added=now()[:10],
            **dict.fromkeys(("name", "headline", "text", "button", "permission"), ""),
        )
        before = {k: new.get(k) for k in ("headline", "text", "button", "parts")}
        new.update(given, parts=parts, format=_format(dict(format="", parts=parts)))
        if before != {k: new[k] for k in before}:
            new.update(vision=None, agreed={})  # They were about another ad.
        drafts.media.mkdir(mode=0o700, parents=True, exist_ok=True)
        for path, part in zip(files, parts):
            drafts._keep(path, part)
    if name is not None:
        new["name"] = name.strip()
    if market is not None:
        new["market"] = market
    if testing is not None:
        new["testing"] = "" if testing == "none" else testing
    if permission is not None:
        new["permission"] = "documented" if permission == "yes" else "restricted"
    before = None if files or given else dict(new)
    result = desk.look(new)
    last = before and last_check(before, result, desk)
    drafts.tidy()
    _refresh(desk, advice)
    return report(desk, new, result, last)


def _line(desk, new):
    """One new ad in the list, with the answer of today."""
    result = desk.today(new)
    twin = twin_of(result)
    return dict(
        ad=new["id"],
        twin=twin and twin["says"],
        answer=headline(result, desk),
        because=because(desk, result),
        last_check=last_check(new, result, desk),
    )


def _with_labels(desk, new, files, assistant):
    from .assistant_labels import save_labels

    media = [desk.drafts.media / part["file"] for part in new["parts"]]
    given = [read(path) for path in files]
    check(
        any(isinstance(one, dict) and new["id"] in one for one in given),
        f"Give the labels under the name {new['id']}.",
    )
    # One file can hold the labels of several new ads.
    ours = [{new["id"]: one[new["id"]]} for one in given if new["id"] in one]
    batch, _ = save_labels(
        desk.brand,
        desk.tax,
        _batch(new, desk.brand),
        media,
        ours,
        assistant,
        replace=True,
    )
    return dict(new, vision=batch["units"][0]["vision"], agreed={})


def _agree(desk, new, answers):
    waiting = {
        f"{axis}={label['value']}": axis
        for axis, label in (_labels(new, desk.brand, desk.tax) or {}).items()
        if label["state"] == "check"
    }
    unknown = [text for text in answers if text not in waiting]
    check(not unknown, f"No label of {new['id']} waits for {', '.join(unknown)}.")
    for text in answers:
        new["agreed"][waiting[text]] = text.split("=", 1)[1]


# For the vision agent, which labels them together with the loaded ads


def waiting(workspace, brand):
    """The new ads as units, and where their pictures are."""
    drafts = Drafts(workspace)
    rows = drafts.saved()
    files = {
        p["sha256"]: drafts.media / p["file"] for new in rows for p in new["parts"]
    }
    return [unit(new, brand) for new in rows], files


def keep(workspace, batch):
    """Save the agent's labels on the new ads, and compare those again."""
    from .assistant_labels import code_of

    done = {u["revision_id"]: u for u in batch["units"] if u["vision"]}
    desk = _Desk(workspace)
    found = {
        new["id"]: done[new["id"]]["vision"]
        for new in desk.drafts.saved()
        if new["id"] in done
        # It can change while the agent works. Then these labels are for another ad.
        and code_of(unit(new, desk.brand)) == code_of(done[new["id"]])
    }
    ours = [new for new in desk.drafts.saved() if new["id"] in found]
    changed = [new for new in ours if found[new["id"]] != new["vision"]]
    for new in changed:
        desk.look(dict(new, vision=found[new["id"]], agreed={}))
    return [
        dict(ad=new["id"], then=desk.command(f"check-ad {new['id']}"))
        for new in changed
    ]


# My ads


def shown(workspace):
    """The new ads for the page, the last one first."""
    drafts = Drafts(workspace)
    if not (rows := drafts.saved()):
        return []
    desk = _Desk(workspace)
    look = variety(desk.ads, desk.brand, desk.guide)
    found = []
    for new in reversed(rows):
        result = desk.today(new)
        key, judged = result["key"], decision(desk, new, result)
        found.append(
            dict(
                id=new["id"],
                name=new["name"],
                headline=new["headline"],
                parts=new["parts"],
                permission=new["permission"],
                twin=twin_of(result),
                title=headline(result, desk),
                kind=_kind_of(result),
                because=because(desk, result),
                means=means(result),
                decision=judged,
                last=last_check(new, result, desk),
                compared=compared(desk, result),
                closest=_close(desk, result),
                more=result["more"],
                facts=_facts(desk, new, result),
                beside=next((desk.titles[r["ad"]] for r in _beside(result)), ""),
                notes=notes(desk, new, result),
                on=now()[:10],
                waits=_waits(desk, new, result),
                open={} if key in (*UNDECIDED, "new", "nomatch") else look["open"],
            )
        )
    return found


def _beside(result):
    """The ad that the parts of the message are shown next to."""
    for found in ("same", "question"):
        if says := [row for row in result["closest"] if row["says"] == found]:
            return says[:1]
    return result["closest"][:1]


def _facts(desk, new, result):
    """Each part of the message, and if the closest ad has the same."""
    found = _labels(new, desk.brand, desk.tax)
    if not found:
        return []
    rows = []
    for axis, title in PARTS:
        label, state = found.get(axis), ""
        for row in _beside(result):
            state = row["parts"][axis]
        clear = label and label["state"] == "sure"
        said = desk.named(axis, label["value"]) if clear else "Not clear"
        rows.append((title, said, state))
    for axis, title in (("hook_tactic", "Hook"), ("visual_format", "Set up as")):
        label = found.get(axis)
        if label and label["state"] == "sure":
            rows.append((title, desk.named(axis, label["value"]), ""))
    return rows


def _waits(desk, new, result):
    """What is still open, in words for the page."""
    if result["key"] not in UNDECIDED or result["test"] == "clean":
        return ""
    if not new["headline"] or not new["text"]:
        return "Add its headline and post text."
    if not desk.labelled:
        return "Label your loaded ads first."
    if new["permission"] != "documented":
        return "Say if you may use this picture."
    if not new["vision"]:
        return "It needs labels to compare what it says."
    if QUESTION in result["used"]:
        return "Your loaded ads need clearer labels first. See Labels in the menu."
    return "Look at the label that isn’t clear, or make the ad clearer."
