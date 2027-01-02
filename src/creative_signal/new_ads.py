"""Check a new ad against the ads you ran, before it goes live. No network access.

The picture and the words are compared at once. What the ad says is compared by labels,
which are made the same way as for the ads that ran. The answer names what is alike and
why. It never says how Meta will see the ad.

New ads have a folder of their own, so they never count with the ads that ran.
"""

import re
import unicodedata
from contextlib import suppress
from io import BytesIO
from itertools import islice
from pathlib import Path

from PIL import Image

from . import claims, draft_answer, in_order, lineup, near_words, photos, templates
from .ad_folder import PICTURES
from .ad_groups import (
    MESSAGE,
    PAGES,
    answer_for,
    known,
    labels,
    naming,
    same_words,
    sums,
    to_check,
    tokens,
    total,
    variety,
    words,
)
from .ad_status import of as status
from .ad_status import cents, quick_look, rule
from .ad_store import Store, _dump, _format, _inspect, _unit, verified
from .contracts import NOT_SORTED, read
from .intake import now
from .learning import write_current
from .look_alike import VERSION as LOOK_ALIKE
from .look_alike import mark, near, plain
from .problems import catalog, listed
from .quotes import differences, from_catalog, given, spelled
from .review import check
from .shapes import one_shape, opened, other_size, same_design, unchanged

SCHEMA = "creative-signal/new-ad-v1"
WHY = "A new ad that someone checked before it went live."
# The labels an answer needs. A reason to care, then how the ad looks.
QUESTION = MESSAGE[0]
REASON = (*MESSAGE, "angle")
LOOK = ("asset_type", "visual_format")
PROOF = "proof_type"  # It never makes a message new. The answer says it apart.
FIELDS = {
    *REASON,
    *LOOK,
    "messaging_theme",
    "hook_tactic",
    PROOF,
    "benefit",
    "offer_type",
    "headline_tactic",
    "seasonality",
}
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
    "This compares your own ads by their files and labels, so it’s a first look and no"
    " proof that a promise is new or the same. It isn’t a score from Meta, and nobody can promise how"
    " Meta will show an ad."
)
LOOKS = {
    "file": "The same file",
    "same": "Nearly the same picture",
    "order": "The same cards in another order",
    "size": "The picture looks alike, in another size",
    "alike": "The design looks alike",
    "kind": "The same kind of picture",
    "photo": "Maybe the same photo",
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
# A pair can be compared on file and copy evidence before it has message labels.
FILE_PAIRS = ("clean", "artwork")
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

    def refused(self):
        """A refusal follows the file within this workspace, even after an edit."""
        return {digest: ad["id"] for ad in self.saved() for digest in _refused(ad)}

    def tidy(self):
        """Delete the copies of pictures that no new ad uses any more."""
        used = {part["file"] for ad in self.saved() for part in ad["parts"]}
        if self.media.is_dir():
            for path in self.media.iterdir():
                if path.name not in used:
                    path.unlink()


def _refused(ad):
    """Only fingerprints are needed for replaced pictures. Keep older drafts readable."""
    denied = set(ad.get("refused_files", ()))
    if ad["permission"] == "restricted":
        denied.update(part["sha256"] for part in ad["parts"])
    return denied


def restore_picture(ident):
    return (
        f"A saved picture of {ident} is missing or was changed. Restore the original"
        f" with check-ad {ident} FILE. For a carousel, give all cards in order."
    )


def _available(store, version):
    """A command to inspect an ad needs each of the actual saved files."""
    try:
        for part in version["parts"]:
            verified(store.media, part)
    except ValueError:
        return False
    return True


# What the two ads have in common


def _shape(part):
    return part["width"] / part["height"]


class _Pictures:
    """The new pictures next to the ones that ran. Each pair is compared once."""

    def __init__(self, drafts, store, new, known, kept=None):
        self.drafts, self.store, self.mine = drafts, store, new["parts"]
        self.known, self.open, self.raw = known, {}, {}
        self.kept, self.photos = kept, {}

    def _raw(self, folder, part):
        """The recorded picture, or None if its file is missing or was changed."""
        key = str(folder.media), part["file"], part["sha256"]
        if key not in self.raw:
            try:
                self.raw[key] = verified(folder.media, part)
            except ValueError:
                self.raw[key] = None
        return self.raw[key]

    def lost(self, version, mine=False):
        """If a saved picture of this ad is missing or isn't the recorded one."""
        folder = self.drafts if mine else self.store
        others = [other["part"] for other in version.get("others", ())]
        return any(
            part and part["media"] == "image" and not self._raw(folder, part)
            for part in (*version["parts"], *others)
        )

    def _here(self, mine, part):
        return self._raw(self.drafts, mine) and self._raw(self.store, part)

    def _opened(self, folder, part):
        if part["sha256"] not in self.open:
            self.open[part["sha256"]] = opened(BytesIO(self._raw(folder, part)))
        return self.open[part["sha256"]]

    def _against(self, mine, part):
        if mine["media"] == part["media"] == "image" and not self._here(mine, part):
            return "unseen"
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

    def _layout(self, folder, part):
        key = part["sha256"] + " layout-v2"
        if key not in self.known:
            self.known[key] = templates.layout_signature(self._opened(folder, part)[0])
        return self.known[key]

    def layout(self, version):
        """If two ads repeat a layout, or why nobody checked. It says nothing about photos.

        A check that didn't run is no “no”. So it always gives its reason.
        """
        cards = version["parts"]
        skipped = lambda reason: dict(state="not_checked", reason=reason)
        if not cards or not all(cards):
            return skipped("A picture is missing.")
        if any(p["media"] == "video" for p in (*self.mine, *cards)):
            return skipped("The kit can’t compare the layout of a video.")
        if not all(self._raw(self.drafts, part) for part in self.mine) or not all(
            self._raw(self.store, part) for part in cards
        ):
            return skipped("A saved picture is missing or was changed.")
        if len(cards) != len(self.mine):
            return skipped("They have another number of cards.")
        pairs = [*zip(self.mine, cards)]
        if not all(templates.one_canvas(_shape(a), _shape(b)) for a, b in pairs):
            return skipped("The pictures have another shape.")
        found = [
            (self._layout(self.drafts, a), self._layout(self.store, b))
            for a, b in pairs
        ]
        if not any(templates.readable(one) for pair in found for one in pair):
            return skipped("The kit found no line of text and no panel in either picture.")
        # A shared end card by itself cannot identify a carousel template.
        matches = sum(templates.matches(*pair) for pair in found)
        return dict(state="match" if matches > len(cards) / 2 else "no_match")

    def photo(self, version):
        """If one photo seems to be in both, cut or in another design. A hint, no proof.

        People know an ad by how it starts, so one of the two is always a first picture.
        """
        cards = [part for part in version["parts"] if part]
        pairs = [(self.mine[0], part) for part in cards]
        pairs += [(mine, cards[0]) for mine in self.mine[1:] if cards]
        return any(self._one_photo(*pair) for pair in pairs)

    def _one_photo(self, mine, part):
        two = (self.drafts, mine), (self.store, part)
        stills = [self._stills(p) for _, p in two if p["media"] == "video"]
        if not all(stills) or not all(
            p["media"] == "video" or self._raw(folder, p) for folder, p in two
        ):
            return False  # Nobody made stills of a video yet, or a file is missing.
        marks = [rows[0]["sha256"] for rows in stills]
        pair = " ".join([mine["sha256"], part["sha256"], photos.VERSION, *marks])
        if pair not in self.known:
            one, other = (self._photo(*row) for row in two)
            self.known[pair] = bool(one and other and photos.same_photo(one, other))
        return self.known[pair]

    def _stills(self, part):
        return self.kept and self.kept.load([part]).get("opening")

    def _photo(self, folder, part):
        """What the search needs of a picture, or of the first still that shows something."""
        if part["sha256"] in self.photos:
            return self.photos[part["sha256"]]
        found = None
        if part["media"] == "image":
            found = photos.Photo(self._opened(folder, part)[0])
        for row in self._stills(part) or () if part["media"] == "video" else ():
            with suppress(ValueError, OSError):
                with Image.open(BytesIO(verified(self.kept.folder(part), row))) as still:
                    found = photos.Photo(still)
                if found.parts:
                    break
        self.photos[part["sha256"]] = found
        return found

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

    def starts(self, version):
        """If a carousel starts with the picture that people see first in the other ad."""
        cards = version["parts"]
        if max(len(cards), len(self.mine)) < 2 or not cards or not cards[0]:
            return False
        return CLOSE.get(self._against(self.mine[0], cards[0]), 0) >= CLOSE["same"]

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
        if "video" in (mine["media"], part["media"]):
            return False
        if not one_shape(_shape(mine), _shape(part)) or not self._here(mine, part):
            return False
        if mine["sha256"] == part["sha256"]:
            return True
        both = self._raw(self.drafts, mine), self._raw(self.store, part)
        return unchanged(*map(BytesIO, both))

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


def _says(parts, words, *, payoff=False, topic=False):
    """Compare supported customer promises independently of visual resemblance.

    A new persuasion tactic alone is weak evidence. Near-identical wording can
    mask a change in what is promised. Keep contradictory evidence unresolved.
    """
    changed = [axis for axis in MESSAGE if parts[axis] == "new"]
    # A second interpretation of very similar words can change both tags
    # without changing the promise. Ask for a side-by-side read in that case.
    if payoff and words and not changed and not topic:
        return "question" if parts[QUESTION] == "same" else None
    if payoff and (topic or parts["angle"] == "new" or changed):
        return "new"
    if changed:
        if words and len(changed) < 2 and not topic:
            return None
        return "new"
    if parts[QUESTION] != "same":
        return None
    if payoff or topic or "unknown" in parts.values() or parts["angle"] == "new":
        return "question"
    return "same"


def _different(mine, theirs, key):
    return (
        key in mine
        and key in theirs
        and mine[key] != theirs[key]
        and "none" not in (mine[key], theirs[key])
    )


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


def compare(drafts, store, new, ads, found, known, kept=None):
    """The answer, what it is based on, and the ads that come closest."""
    mine, said, rows, every = _values(found), _tokens(new), [], []
    pictures = _Pictures(drafts, store, new, known, kept)
    draft_missing = pictures.lost(new, mine=True)
    unchecked, films, lost, maybe, asks = [], [], [], [], []
    open_message, open_offer = [], []
    for ad in ads:
        ours = []
        for version in ad["versions"]:
            theirs = _values(version["labels"])
            alike = same_words(said, _tokens(version))
            # Meta can show these words next to another picture, or not at all.
            swapped = alike and version["mixed"]
            alike = alike and not swapped
            looks, shared = ("unseen", 0) if draft_missing else pictures.look(version)
            # The files differ, but one photo seems to be in both. Only a reader can tell.
            photo = looks in ("other", "perhaps", "unseen") and not draft_missing
            photo = photo and pictures.photo(version)
            resized = looks == "perhaps"
            looks = "perhaps" if photo and looks == "other" else looks
            layout = pictures.layout(version)
            steady = looks == "file" or looks == "same" and pictures.steady(version)
            parts = _parts(mine, theirs)
            message = _says(
                parts,
                alike,
                payoff=_different(mine, theirs, "benefit"),
                topic=_different(mine, theirs, "messaging_theme"),
            )
            # An unlabelled copy can still be retrieved by its words. Keep this
            # lexical match separate from the actual message comparison.
            if alike and steady and not _differ(new, version) and message == "new":
                message = None  # The same input received conflicting tags.
            # Matching words can reveal a repeated execution even before tagging.
            # Across unrelated pictures they are a lead, not a confirmed message.
            repeated = alike and looks in CLOSE and message != "new"
            match = "same" if repeated else message
            ours.append(
                dict(
                    ad=version["name"],
                    now=version["name"] == ad.get("newest", ad["versions"][-1]["name"]),
                    exact=(steady, _same_text("button", new, version) != "new"),
                    swapped=swapped,
                    looks=looks,
                    photo=photo,
                    resized=resized,
                    layout=layout,
                    # Only for pictures that don't look alike anyway.
                    template=looks in ("other", "perhaps", "cards")
                    and layout["state"] == "match",
                    shared_theme=bool(
                        mine.get("messaging_theme")
                        and mine["messaging_theme"] == theirs.get("messaging_theme")
                    ),
                    format_changed=new["format"] != version["format"],
                    shared=shared,
                    starts=not draft_missing and pictures.starts(version),
                    says=match,
                    message=message or "unknown",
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
        # A repeated file or text says nothing about these two. Only labels do.
        if all(row["message"] != "same" for row in ours) and any(
            row["message"] != "new" for row in ours
        ):
            open_message.append(ad["ad"])
        offered = [_values(version["labels"]) for version in ad["versions"]]
        if any("offer_type" not in values for values in (mine, *offered)):
            open_offer.append(ad["ad"])
        if all(row["says"] != "same" for row in ours) and any(
            row["says"] != "new" for row in ours
        ):
            unchecked.append(ad["ad"])
            asks += [row for row in ours if row["says"] == "question"]
        if any(row["looks"] == "unseen" for row in ours):
            films.append(ad["ad"])
        if any(pictures.lost(version) for version in ad["versions"]):
            lost.append(ad["ad"])
        maybe += [row for row in ours if row["looks"] == "perhaps" or row["photo"]]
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
    elif (video and films) or draft_missing:
        key, close = "unseen", []
    else:
        key, close = "nomatch" if unchecked or lost else "new", []
    # The ad that the answer is about, if it says the same.
    main = next((r for r in (*close, *says) if r["says"] == "same"), None)
    # The same picture stands first. The best look and the best message both stay.
    exact = [r for r in looks[:1] if CLOSE[r["looks"]] >= CLOSE["same"]]
    kept = []
    # A changed promise can share almost every word with a reference. Keep
    # that reference visible without using the word overlap as a semantic vote.
    contrast = [r for r in every if r["words"] and r["says"] != "same"]
    contrast.sort(key=lambda row: (look(row), last(row)), reverse=True)
    # Layout is a retrieval cue only. It cannot make an asset a duplicate,
    # certify a controlled test or make two messages equal.
    layouts = [r for r in every if r["template"]]
    layouts.sort(key=lambda r: (r["words"], r["now"]), reverse=True)
    maybe.sort(key=lambda r: (r["photo"], last(r)), reverse=True)
    one_photo = [r for r in maybe if r["photo"]]
    order = [
        *exact,
        *close[:1],
        *looks[:1],
        *says[:1],
        *contrast[:1],
        *one_photo[:1],
        *layouts[:1],
        *close,
        *says,
        *looks,
    ]
    for row in order:
        if row not in kept and (key != "mix" or row in close):
            kept.append(row)
    return dict(
        key=key,
        ads=len(ads),
        checked=checked,
        unchecked=unchecked,
        open_message=open_message,
        open_offer=open_offer,
        main=main,
        rows=every,
        closest=kept[:CLOSEST],
        kept=[row["ad"] for row in kept],
        # A wording change can hide different terms even on a reference
        # whose audience or benefit has not yet been labelled.
        offers=[r for r in (*says, *contrast) if r["words"] and r["differ"]][:FIRST],
        swapped=max((r for r in every if r["swapped"]), key=look, default=None),
        perhaps=next((r["ad"] for r in maybe if r["looks"] == "perhaps"), None),
        one_photo=[r["ad"] for r in one_photo],
        resized=[r["ad"] for r in maybe if r["resized"]],
        used=[a for a in REASON if a in mine],
        open_=[a for a in REASON if a not in mine] if found else None,
        # Labels name the ads with the same message. Without enough of them, they can't.
        blind=not all(a in mine for a in REASON) or 2 * len(open_message) > len(ads),
        video=video,
        films=films if video else [],
        lost=lost,
        draft_missing=draft_missing,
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

    def __init__(self, workspace, only_read=False):
        from .ad_import import load
        from .load_ads import _kit

        self.workspace, self.only_read = Path(workspace), only_read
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
        kept = in_order.Kept(self.workspace)
        with_ = lambda ads: compare(
            self.drafts, self.store, new, ads, found, self.known, kept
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
        result["every"] = result["rows"]
        pictures, one_photo = {"file": [], "same": []}, []
        peers, rows = [], list(result["rows"])
        by_name = {row["ad"]: row for row in rows}
        mine = self.place(new)
        for other in self.drafts.saved():
            if other["id"] == new["id"]:
                continue
            if mine and (theirs := self.place(other)) and theirs != mine:
                continue  # Nobody sees both of them in one place.
            # Each pair on its own. What two of them share says nothing about a third.
            one = self._pair(new, other)
            rows += [dict(one["rows"][0], ad=other["id"])]
            one_photo += [other["id"]] if one["rows"][0]["photo"] else []
            if found and other["vision"]:
                # _pair orders its inputs for symmetry. Orient the evidence to
                # this draft without treating the other draft as a live control.
                peer = dict(one["rows"][0], ad=other["id"])
                peers.append((peer, self._as_ad(other)["versions"][0]))
            if one["key"] in ("copy", "another"):
                first = one["closest"][0]
                twin = dict(ad=other["id"], key=one["key"], words=first["words"])
                twin["differ"] = _differ(new, other) if first["words"] else []
                theirs = _values(_labels(other, self.brand, self.tax))
                clash = _clash(_values(found), theirs) if first["words"] else []
                twin["clash"] = self.clash(clash, other["id"])
                twin["file"] = first["looks"] == "file"
                result["twins"].append(dict(twin, close=first["looks"] in CLOSE))
            else:
                # Preserve visual reuse even if the drafts cannot be called twins.
                # Layout, a possible resize and a single shared card are weaker signals.
                match = one["rows"][0]["looks"]
                if match in pictures:
                    pictures[match].append(other["id"])
                if any(row["words"] for row in one["closest"]):
                    result["same_words"].append((other["id"], _differ(new, other)))
        result["picture_reuse"] = _picture_reuse(result, pictures)
        result["draft_pictures"] = [*pictures["file"], *pictures["same"]]
        result["one_photo"] = [*one_photo, *result["one_photo"]]
        shared = [row for row in rows if row["looks"] in ("cards", "order")]
        shared.sort(key=lambda row: (row["looks"] == "order", row["shared"]), reverse=True)
        result["same_card"] = [row["ad"] for row in shared]
        self.remember()
        result.update(self._start(new, rows))
        # Keep a concrete reference even when no close match was found.
        ranked = sorted(result["rows"], key=_relevance, reverse=True)
        fallback = ranked[0] if ranked else None
        # Labels can be open or wrong. Rare words still find the same product or offer.
        loaded = [row["ad"] for row in ranked]
        named = near_words.order(new, {ad: self.versions[ad][1] for ad in loaded})
        # Of many ads with one card or one background, the closest words come first.
        place = {name: n for n, name in enumerate(named)}
        for way in draft_answer.DESIGN:
            key = "one_photo" if way == "maybe_photo" else way
            names = [*dict.fromkeys(map(self.current, result[key]))]
            if len(names) > draft_answer.ENOUGH:
                result[key] = sorted(names, key=lambda ad: place.get(ad, len(place)))
        result["references"] = direct_candidates(result, named)
        ranked = [*dict.fromkeys([*named, *loaded])]
        linked = self._read_with(new)
        _seen_looks(rows, linked)
        _judge(self, new, result)
        result["comparisons"] = _comparisons(self, new, found, result, fallback, peers)
        result["read"] = linked
        linked = [_plain(s) for s in linked]
        if linked:
            result["opening_comparisons"] = linked
            for pair in result["comparisons"]:
                exact = [s for s in linked if pair["ad"] in (s["left"], s["right"])]
                if exact:
                    pair["opening_comparisons"] = exact
        result["lineup"] = lineup.found(self, new)
        # Each way to find a close ad keeps its own list. Reading it is another step.
        result["leads"] = draft_answer.leads(self, result, result["lineup"])
        known_ = {*self.versions, *(other["id"] for other in self.drafts.saved())}
        seen = result["lineup"] or {}
        photo = [row["ad"] for row in seen.get("same_photo", ())]
        # Many ads with one background are one design, and a few of them are enough.
        few = lambda names: names[: draft_answer.ENOUGH]
        alike = few(result["one_photo"])
        nearest = [row["ad"] for row in seen.get("comes_close", ())]
        files = [*result["leads"]["same_file"], *few(result["same_card"])]
        layouts = [row["ad"] for row in seen.get("same_layout", ())]
        starts = [row["ad"] for row in result["same_start"] or ()]
        # What somebody named who saw all the pictures comes first.
        result["references"] = [
            name
            for name in dict.fromkeys(
                map(
                    self.current,
                    [
                        *(*photo[:1], *nearest, *photo, *files[:2], *starts[:2]),
                        *(*alike[:2], *layouts[:1], *result["references"]),
                        *(*files, *starts, *alike, *layouts),
                    ],
                )
            )
            if name in known_
        ]
        found_ = draft_answer.pairs(self, new, result, result["lineup"])
        result["settled"] = {r["ad"] for r in found_ if r["kind"] and r["read"]}
        result["judged"] = {r["ad"]: r["says"] for r in found_ if r["kind"]}
        result["nearest"] = _nearest(result, by_name)
        found_ = {row["kind"] for row in found_}
        if result["blind"] and found_ <= {None, "distinct_concept"}:
            start = (ad for ad in ranked if self.readable(ad))
            result["references"] = [
                *(ad for ad in result["references"] if self.readable(ad)),
                *islice(start, draft_answer.ENOUGH),
            ]
            result["references"] = [*dict.fromkeys(result["references"])]
        result["unseen"] = self.unseen(new, result["read"])
        result["answer"] = draft_answer.answer(self, new, result, result["lineup"])
        # The command for that next step. A page has no use for it.
        result["run_next"] = (result["answer"] or {}).pop("run", "")
        return result

    def _read_with(self, new):
        """What somebody read about this ad and another one."""
        from .pair_review import opening_history

        if not hasattr(self, "_openings"):
            self._openings = opening_history(
                self.workspace, desk=self, include_evidence=True
            )
        return [s for s in self._openings if new["id"] in (s["left"], s["right"])]

    def current(self, name):
        """The version of an ad that somebody can read. A reading of an older one is over.

        An older version stays only if the newest one no longer has its picture.
        """
        from .pair_review import _only_look

        if name not in self.versions:
            return name
        newest = self.versions[name][0]["versions"][-1]["name"]
        return name if newest == name or _only_look(self, name) else newest

    def _start(self, new, rows):
        """Which ads people see start in the same way, and what somebody read in order."""
        kept = in_order.Kept(self.workspace)
        says = "The first picture is the same, so people see the same thing first."
        same, seen = [
            dict(ad=row["ad"], says=says)
            for row in rows
            if row["starts"] and row["looks"] not in ("file", "same")
        ], 0
        if in_order.kind_of(new) == "video":
            same, seen = in_order.same_start(self, kept, new)
        return dict(same_start=same, starts_seen=seen, in_order=in_order.panel(kept, new))

    def readable(self, ref):
        """If somebody may open this ad and its files are still here."""
        if ref in self.versions:
            version, store = self.versions[ref][1], self.store
        else:
            version, store = self.drafts.one(ref), self.drafts
        return bool(
            version.get("permission") == "documented"
            and not version.get("mixed")
            and version.get("parts")
            and all(version["parts"])
            and _available(store, version)
        )

    def unseen(self, ad, read=()):
        """The parts of an ad that nobody saw or heard."""
        return in_order.unseen(in_order.Kept(self.workspace), ad, read)

    def _pair(self, *two):
        """What two new ads share. It's one answer for both, whichever came first."""
        content = lambda new: (
            [part["sha256"] for part in new["parts"]],
            *(new[key] for key in ("headline", "text", "button", "id")),
        )
        one, other = sorted(two, key=content)
        found = _labels(one, self.brand, self.tax)
        both = one, [self._as_ad(other)]
        kept = in_order.Kept(self.workspace)
        return compare(self.drafts, self.drafts, *both, found, self.known, kept)

    def remember(self):
        """Two pictures stay as alike as they were, so nobody opens them again."""
        if self.only_read or self.known == self.seen:
            return
        used = {p["sha256"] for new in self.drafts.saved() for p in new["parts"]}
        # A layout belongs to one image. Keep reference signatures while their
        # source exists so rebuilding the page does not reopen the full library.
        reference_layouts = {
            part["sha256"] + " layout-v2"
            for _, version in self.versions.values()
            for part in version["parts"]
            if part
        }
        self.known = {
            k: v
            for k, v in self.known.items()
            if k.split()[0] in used or k in reference_layouts
        }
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
        _decided(new, result["answer"])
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


def _plain(entry):
    """A saved reading without the reader's own sentences, for the next assistant."""
    full = entry.get("full")
    return (
        {key: value for key, value in entry.items() if key != "second"}
        | dict(diversity={k: v for k, v in entry["diversity"].items() if k != "evidence"})
        | (dict(full={k: full[k] for k in ("promise", "template")}) if full else {})
    )


def _decided(new, answer):
    """Keep each new answer with its reason and the next test. The old ones stay."""
    if not answer or not answer["kind"]:
        return
    row = {key: answer[key] for key in ("kind", "basis", "why", "change", "test")}
    row["like"] = [one["ad"] for one in answer["like"]]
    before = new.setdefault("decisions", [])
    if not before or {k: before[-1].get(k) for k in row} != row:
        before.append(dict(on=now()[:10], **row))
        del before[:-20]


def _here(result):
    """The place, if ads of another place were left out of the answer."""
    apart = result["apart"] or result["elsewhere"]
    return f" in {words(result['place'])}" if apart else ""


def _draft_match(result):
    return result["twins"] or result["picture_reuse"]


def _no_loaded_match(result):
    """A negative about imported ads must not contradict a draft match."""
    return ("No loaded ad" if _draft_match(result) else "No ad") + _here(result)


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


def _opening_lead(result):
    """A current read may refine a tag-only guess about that exact pair.

    File warnings, other peers and controls are independent evidence. Their own
    display takes precedence. All opening decisions remain in the separate panel.
    """
    readings = result.get("opening_comparisons")
    if not readings or any(
        result.get(key)
        for key in (
            "draft_missing",
            "lost",
            "testing",
            "test",
            "twins",
            "picture_reuse",
            "offers",
            "same_words",
            "swapped",
            "elsewhere",
            "first",
            "unsure",
            "perhaps",
        )
    ):
        return None
    main = result.get("main")
    if not main or result["key"] in (*UNDECIDED, "copy", *HALF):
        return None
    if any(
        row["looks"] in CLOSE or row["clash"] or row["differ"] or row["words"]
        for row in (main, *result["closest"])
    ):
        return None
    if (result.get("change") or {}).get("states", {}).get("picture") == "near":
        return None
    return [item for item in readings if main["ad"] in (item["left"], item["right"])]


def _loaded_headline(result, desk):
    """The answer in a few words. It never claims more than what was compared."""
    if reviewed := _opening_lead(result):
        return (
            reviewed[0]["diversity"]["title"]
            if len(reviewed) == 1
            else "Compare each reviewed opening"
        )
    said, there = _headline(result, desk), result["elsewhere"]
    if result["key"] in NO_MATCH and there and result["test"] != "clean":
        said += f". Also look at {_named_there(desk, there[0])}"
    return said


def _headline(result, desk):
    key, here = result["key"], _here(result)
    some = f"{result['checked']} of {result['ads']} ads{here}"
    main = result["main"]
    if result.get("test") == "artwork":
        called = desk.titles[result["change"]["row"]["ad"]]
        return f"The picture file differs from “{called}”. Check the artwork"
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
    if key in NO_MATCH:
        for row in result["closest"]:
            if row["words"] and row["message"] == "new" and row["differ"]:
                how = CHANGED["kind"] if row["kind"] else "Nearly the same words"
                delta = _first(row["differ"], f"“{desk.titles[row['ad']]}”")
                return f"{how}. The message tags differ. Check {delta}"
    if not main and key in HALF:
        for row in result["closest"]:
            if row["words"] and row["clash"] and row["differ"]:
                delta = _first(row["differ"], f"“{desk.titles[row['ad']]}”")
                return f"Similar copy. Check {delta}. Their labels disagree too"
    if key == "new" and _draft_match(result):
        return f"No message match among loaded ads{here}"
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
    if result["key"] == "new" and (
        _draft_match(result) or result["elsewhere"] or result["unsure"] or result["perhaps"]
    ):
        return ""
    if main and result["key"] not in UNDECIDED and (main["differ"] or main["clash"]):
        return "gap"
    return ANSWERS[result["key"]][1]


def means(result):
    """What to do with the answer."""
    if result["draft_missing"]:
        return (
            "Restore the original picture before judging the look or planning a test."
        )
    if reviewed := _opening_lead(result):
        return (
            reviewed[0]["diversity"]["next"]
            if len(reviewed) == 1
            else "Keep the opening decisions separate. Check the other changes before choosing a test."
        )
    main, key = result["main"], result["key"]
    if result.get("test") == "artwork":
        return "A new file can change the subject, the words and the price together."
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
    if key in ("new", "nomatch") and _draft_match(result):
        return "Compare the drafts before counting a new idea."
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


def _picture_reuse(result, pictures):
    """Picture-only matches are independent of the message and offer checks."""
    exact, near = pictures["file"], pictures["same"]
    if not (exact or near):
        return None
    subject = "video file" if result["video"] else "picture"
    if result["cards"] > 1:
        subject = "cards"
    lines = []
    if exact:
        lines.append(f"Same {subject} as {_some(exact)}")
    if near:
        lines.append(f"Nearly the same {subject} as {_some(near)}")
    return dict(
        ads=exact + near,
        says=". ".join(lines),
        why="A shared visual can support different messages. Check what each draft promises.",
    )


def headline(result, desk):
    """The CLI has one answer line. The page shows the draft notice above the title."""
    title = _loaded_headline(result, desk)
    reuse = result["picture_reuse"]
    if reuse and result["key"] in ("new", "nomatch"):
        return f"{reuse['says']}. {title}"
    return title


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
    from .ads_data import many

    said = _seen_of(result, called)
    if lost := len(result["lost"]):
        said += f" The look of {many(lost, 'ad')} wasn’t compared in full, because a"
        said += " saved picture is missing or was changed."
    return said


def _photo_of(result, called):
    """Which ad shows the same photo, as far as a reader or the files can tell."""
    if seen := (result.get("lineup") or {}).get("same_photo"):
        return f"A reader saw the same photo in {called(seen[0])}."
    if result["one_photo"]:
        name = called(dict(ad=result["one_photo"][0]))
        return f"{name} may show the same photo, cut or in another design."
    return ""


def _seen_of(result, called):
    if result["draft_missing"]:
        return "The new ad’s saved picture is missing or was changed."
    close = [row for row in result["closest"] if row["looks"] in CLOSE]
    no_ad = _no_loaded_match(result)
    if not close:
        if result["lost"]:
            return "The picture comparison is incomplete."
        if result["starts_seen"]:
            from .ads_data import many

            return (
                f"{no_ad} uses this video file. Stills of the first seconds were compared"
                f" with {many(result['starts_seen'], 'other video')}. That can show a"
                " start you have already, but not that a look is new."
            )
        if result["films"]:
            return (
                f"{no_ad} uses this video file. The look wasn’t compared, because the kit"
                " can’t see if two video files look alike."
            )
        if result["video"]:
            return f"{no_ad} uses this video file."
        if result["key"] == "same_unseen":
            return "The look wasn’t compared, because that ad has no picture here."
        if photo := _photo_of(result, called):
            return photo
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
    if reviewed := _opening_lead(result):
        return " ".join(
            f"{x['left']} and {x['right']} ({x['sound']}). {x['diversity']['summary']}"
            for x in reviewed
        )
    titles, key = desk.titles, result["key"]
    called = lambda row: f"“{titles.get(row['ad'], row['ad'])}”"
    close = result["closest"]
    look = next((r for r in close if r["looks"] in CLOSE), None)
    says = next((r for r in close if r["says"] == "same"), None)
    # The ad in the title comes first, unless another one has a picture that is closer.
    front = (
        result["change"]["row"] if result.get("test") in FILE_PAIRS else result["main"]
    )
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
        no_ad = _no_loaded_match(result)
        message = f"{no_ad} answers this question{whom}{why}."
        if left := _left(desk, result):
            message = f"{no_ad} that could be checked says this. {left}"
    elif key in HALF:
        message = _shared(result["closest"], called)
    if key == "another" and not look and result["films"]:
        message += " The labels say that both are made the same way."
    if not look and not (result["films"] or result["lost"] or result["draft_missing"]):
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
    # Similar words are useful even when the underlying promise is unresolved.
    if not says:
        lexical = next((r for r in close if r["words"] and r["says"] != "new"), None)
        if lexical:
            message = f"The words are nearly the same as in {called(lexical)}. {message}".strip()
    return " ".join(filter(None, (picture, message)))


def _shared(close, called):
    """What an ad has in common if its labels don't say enough for a whole message."""
    row = next(row for row in close if row["says"] == "question")
    names = {MESSAGE[1]: "who it’s for", "angle": "the reason to care"}
    open_ = [names[axis] for axis, state in row["parts"].items() if state == "unknown"]
    said = f"{called(row)} answers the same question"
    said += " for the same people" * (row["parts"][MESSAGE[1]] == "same")
    said += ", for the same reason" * (row["parts"]["angle"] == "same")
    if not open_:
        return f"{said}. Those labels alone can’t tell us if the promise changed."
    verb = "isn’t" if len(open_) == 1 else "aren’t"
    return (
        f"{said}. But {listed(open_)} {verb} clear in both ads, so the kit can’t tell if"
        " it’s the same idea."
    )


def _visible_copy(text):
    """Ignore invisible controls when checking whether a field visibly changed."""
    visible = "".join(
        char
        for char in text
        if unicodedata.category(char) not in ("Cf", "Cc") or char.isspace()
    )
    visible = re.sub("[\ufe00-\ufe0f\U000e0100-\U000e01ef]", "", visible)
    return (
        spelled(visible)
        if any(unicodedata.category(char)[0] in "LNPS" for char in visible)
        else ""
    )


def _same_text(field, mine, theirs):
    """If a new ad has the words of another one: same, new, or unknown."""
    one, two = (_visible_copy(ad.get(field) or "") for ad in (mine, theirs))
    if not one or not two:
        return "unknown"
    return "same" if one == two else "new"


def _seen_looks(rows, read):
    """Where the files can't tell if two pictures differ, a reader of both can."""
    for row in rows:
        row["seen"] = None
        if row["looks"] != "perhaps" and not row["photo"]:
            continue
        said = set()
        for entry in read:
            if row["ad"] in (entry["left"], entry["right"]):
                said.add(entry["diversity"]["visual_diversity"] if entry["opened"] else "")
                said.add((entry.get("full") or {}).get("template", ""))
        alike, other = bool(said & {"similar", "same"}), "different" in said
        if alike != other:
            row["seen"] = "near" if alike else "new"


def _picture(row):
    """If the picture is the same, nearly the same, another one, or if nobody can tell."""
    if row.get("seen"):
        return row["seen"]
    if row["looks"] in ("file", "same"):
        return "same" if row["exact"][0] else "near"
    return "unknown" if row["looks"] in ("size", "perhaps", "unseen") else "new"


UNKNOWN = ("Your files don’t say", "Nobody said")  # Someone can still fill these in.


def _resemblance(row):
    """How much the designs look alike. A new picture can stand in the same design."""
    if row["looks"] in ("file", "same"):
        return "same"
    if row["looks"] in ("order", "size", "alike", "cards"):
        return "alike"
    if row["template"]:
        return "layout"
    return "unknown" if row["looks"] in ("perhaps", "unseen") else "other"


def _visual(desk, found, row, version, cards):
    """What two pictures share, in one sentence for every place that says it."""
    mine, theirs = _values(found), _values(version.get("labels"))
    said = _looks(row, cards)
    if row["looks"] == "perhaps":
        said = "The resemblance is uncertain"
    if row["photo"]:
        said = "It may show the same photo, cut or with other words"
    if row.get("seen"):
        said = "A reader saw the same look in both"
        if row["seen"] == "new":
            said = "A reader saw two different looks"
    if row["looks"] == "alike":
        said = "The design looks alike, with another picture"
    if row["looks"] == "cards":
        said = "Reuses " + said[:1].lower() + said[1:]
    if row["looks"] == "other":
        if row["kind"]:
            said = "Different image, same visual format"
        for key in ("visual_format", "asset_type"):
            if _different(mine, theirs, key):
                before, after = (desk.named(key, v[key]) for v in (theirs, mine))
                said = f"{before} → {after}"
                break
    if row["template"]:
        start = {"other": "Another picture", "cards": said}.get(row["looks"])
        said = "Shared template signals. Nobody can tell if the picture is the same"
        said = f"{start}, with shared template signals" if start else said
    # The same cards in another order, or one card again, isn't new artwork.
    artwork = "near" if row["looks"] in ("order", "cards") else _picture(row)
    return dict(says=said + ".", artwork=artwork, resemblance=_resemblance(row))


def _stops(desk, result, row):
    """Why this ad can't be the other half of a test, whatever differs."""
    ad, version = desk.versions[row["ad"]]
    called, place = f"“{desk.titles[row['ad']]}”", result["place"]
    where, found = version.get("market"), []
    if not row["now"]:
        found.append(f"{called} shows something else now. This was an earlier version.")
    if version["mixed"]:
        found.append(
            f"Meta swaps the words or pictures of {called}, so people don’t all see the"
            " same ad."
        )
    if ad["running"] is None:
        found.append(f"Your files don’t say if {called} runs now.")
    elif not ad["running"]:
        found.append(f"{called} isn’t running now.")
    if len(desk.places) > 1 and (not place or where != place):
        if not place:
            found.append("Nobody said where this ad runs. Say the place with --market.")
        elif not where:
            found.append(f"Your files don’t say where {called} ran.")
        else:
            found.append(f"{called} ran in {words(where)}, not in {words(place)}.")
    return found


def _judge(desk, new, result):
    """What differs from the closest ad, and if that is the test someone wants.

    A single changed picture file can contain several creative changes.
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
        if any(_fit(desk, meant, change)[:2]):
            result["test"] = "mixed"
        else:
            result["test"] = "artwork" if meant == "picture" else "clean"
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
    stops = _stops(desk, result, row)
    if states["button"] == "unknown":
        stops.append("The button isn’t known for both.")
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
        earlier=not row["now"],
        stops=stops,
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
    fits = bool(change["stops"]), bool(others) or not tested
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
    seen = _visual(
        desk,
        _labels(new, desk.brand, desk.tax),
        row,
        desk.versions[row["ad"]][1],
        result["cards"],
    )
    rows = [
        ("Picture", seen.pop("says"), states["picture"]),
        ("Words", said, "new" if other else "unknown" if blank else "same"),
        ("Proof", *_proof(desk, new, row)),
        ("As a test", _as_test(result, states, changed), ""),
    ]
    return dict(
        beside=called,
        checks=[
            dict(about=a, says=s, state=state) | (seen if a == "Picture" else {})
            for a, s, state in rows
        ],
        next=_next(result, row, other, called),
    )


def _relevance(row):
    """Rank the evidence for one reference. Spend is never proof of a match."""
    return (
        row["looks"] in CLOSE,
        row["message"] == "same",
        CLOSE.get(row["looks"], 0),
        row["words"],
        sum(value == "same" for value in row["parts"].values()),
        row["now"],
        row["ad"],
    )


def _comparisons(desk, new, found, result, fallback, peers):
    """Keep each reference separate, including a closer picture on an older version."""
    if not found and result["key"] in UNDECIDED and result["test"] not in FILE_PAIRS:
        return []
    references = list(result["closest"])
    if not references and fallback and found and result["key"] not in UNDECIDED:
        references = [fallback]
    output = []
    for row in references:
        ad, version = desk.versions[row["ad"]]
        scope = (
            "Other market"
            if result["first"]
            else "Earlier version"
            if not row["now"]
            else "Paused"
            if ad["running"] is False
            else "Status unknown"
            if ad["running"] is None
            else "Running"
        )
        output.append(
            _comparison(desk, new, found, row, version, desk.titles[row["ad"]], scope)
        )
    for row, version in sorted(
        peers, key=lambda pair: _relevance(pair[0]), reverse=True
    )[:CLOSEST]:
        output.append(
            _comparison(
                desk,
                new,
                found,
                row,
                version,
                version.get("name") or row["ad"],
                "Draft",
            )
        )
    return output


def _evidence(version, labels_, axes):
    """Keep the source alongside a field, even for a carousel or a video segment."""
    vision = version.get("vision") or {}
    evidence = {item["id"]: item for item in vision.get("evidence", ())}
    seen = []
    for axis in axes:
        label = (labels_ or {}).get(axis, {})
        if label.get("state") != "sure":
            continue
        if label.get("chosen"):
            seen.append("Corrected in this workspace.")
            continue
        tag = vision.get("axes", {}).get(axis, {})
        for key in tag.get("evidence_ids", ()):
            if key not in evidence:
                continue
            source = evidence[key]
            where = words(source["source"])
            if source.get("part") is not None:
                where += f" · part {source['part']}"
            if source.get("start_ms") is not None and source.get("end_ms") is not None:
                where += (
                    f" · {source['start_ms'] / 1000:g}–{source['end_ms'] / 1000:g}s"
                )
            seen.append(f"{where} · {source['note']}")
    return list(dict.fromkeys(seen))


_INVITES = re.compile(
    r"^(?:(?:sign up|join(?: us)?|claim|get|grab|enjoy|and|to)\b|[\s&,:!.])+", re.I
)


def _bare(text):
    """An offer without what comes before it, as in “Join us & get 3 free mugs*”.

    The star only leads to the condition, and that is compared on its own.
    """
    lines = (_INVITES.sub("", line.strip("*†‡ ")) for line in text.splitlines())
    return re.sub(r"(?<=\w)[*†‡]+", "", "\n".join(filter(None, lines))) or text


def _offer_row(desk, labels_, mine, theirs):
    """Compare supported terms, keeping unknown distinct from an explicit absence."""
    key = "offer_type"
    if key not in mine or key not in theirs:
        mentions = [
            f"{side} mentions {desk.named(key, label['descriptive_value']).lower()}"
            for side, labels in zip(("Draft", "Reference"), labels_)
            if (label := labels.get(key, {})).get("offer_status") == "unverified"
        ]
        if mentions:
            return "unknown", ". ".join(mentions) + ". Availability is unverified."
        return "unknown", "Terms are unclear on one or both ads."
    if mine[key] != theirs[key]:
        return "new", f"{desk.named(key, theirs[key])} → {desk.named(key, mine[key])}."
    if mine[key] == "none":
        return "same", draft_answer.NO_OFFER
    offers = [(found[key].get("offer") or {}) for found in labels_]
    current, reference = offers
    if not all(item.get("full_sentence") for item in offers):
        return "unknown", "Same offer type. Full terms unavailable."
    for field, change in (
        ("condition", "Conditions"),
        ("full_sentence", "Offer wording"),
    ):
        left, right = (_bare(item.get(field) or "") for item in (reference, current))
        if changed := differences(left, right):
            before, after = changed[0]
            if before and after:
                return "new", f"{change} changed from “{before}” to “{after}”."
            if after:
                return "new", f"{change} now includes “{after}”."
            return "new", f"{change} previously included “{before}”."
    return "same", "Same stated offer and terms."


def _comparison(desk, new, found, row, version, title, scope):
    """One draft next to exactly one reference. A label never establishes lift."""
    labels_ = (found or {}, version.get("labels") or {})
    mine, theirs = map(_values, labels_)
    details = []

    def display(key, value):
        # A workspace may use opaque IDs. Show its wording in the comparison.
        names = {
            "intended_audience": "audience_labels",
            "messaging_theme": "theme_labels",
        }
        if key in names and (label := desk.brand.get(names[key], {}).get(value)):
            return label
        return desk.named(key, value)

    def add(about, axes, state, says):
        details.append(
            dict(
                about=about,
                state=state,
                says=says,
                draft=_evidence(new, labels_[0], axes),
                reference=_evidence(version, labels_[1], axes),
            )
        )

    def contrast(key):
        if key not in mine or key not in theirs:
            return "unknown", "Unclear on one or both ads."
        before, after = (display(key, values[key]) for values in (theirs, mine))
        if mine[key] == theirs[key]:
            return (
                "same",
                f"Both use {after.lower()}."
                if key == PROOF
                else f"Shared audience · {after}.",
            )
        return "new", f"{before} → {after}."

    seen = _visual(desk, found, row, version, len(new["parts"]))
    look = seen["artwork"]
    if seen["resemblance"] in ("alike", "layout"):
        look = "near"
    add("Look", LOOK, look, seen.pop("says"))
    details[0].update(seen)
    add("Offer", ("offer_type",), *_offer_row(desk, labels_, mine, theirs))
    proof, support = contrast(PROOF)
    if proof == "same":
        support = (
            draft_answer.NO_PROOF
            if mine[PROOF] == "none"
            else "Same proof type · " + display(PROOF, mine[PROOF]) + "."
        )
    add("Proof", (PROOF,), proof, support)
    add("Audience", ("intended_audience",), *contrast("intended_audience"))
    states = {k: _same_text(k, new, version) for k in ("headline", "text", "button")}
    changes = [TESTS[k] for k, v in states.items() if v == "new"]
    if look in ("new", "near"):
        changes.append("picture")
    name = row["message"]
    if name == "new":
        changed = next(
            (
                key
                for key in ("need", "benefit", "intended_audience")
                if _different(mine, theirs, key)
            ),
            None,
        )
        summary = "Different message."
        if changed:
            summary = " → ".join(display(changed, v[changed]) for v in (theirs, mine))
    elif details[1]["state"] == "new":
        summary = "Offer variation. Compare the terms."
    elif name == "question":
        summary = "Shared customer question. A different promise is unconfirmed."
    elif name != "same":
        summary = (
            "Similar words. The message is uncertain."
            if row["words"]
            else "Message unclear."
        )
    elif proof == "new":
        summary = "The message tags match. The proof type changed."
    elif new["format"] != version["format"]:
        summary = "Same message, different format. Check which material was reused."
    elif look == "new" and row["kind"]:
        summary = "The picture changed. The message and visual format match."
    elif look == "new":
        summary = "The message tags match. The execution changed."
    elif changes == ["headline"]:
        summary = "Headline variation on the same message."
    elif _different(mine, theirs, "hook_tactic"):
        summary = "Different opening on the same message."
    elif look == "unknown":
        summary = "Same message. The visual comparison is incomplete."
    else:
        summary = "The message tags match and the ads look similar."
    return dict(
        ad=row["ad"],
        title=title,
        scope=scope,
        message=name,
        summary=summary,
        **({"template": True} if row.get("template") else {}),
        layout=row["layout"],
        rows=details,
        changes=changes,
        context={
            key: dict(
                draft=display(key, mine[key]) if key in mine else None,
                reference=display(key, theirs[key]) if key in theirs else None,
            )
            for key in (
                *REASON,
                "benefit",
                "messaging_theme",
                "hook_tactic",
                "headline_tactic",
            )
        },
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
    if changed == ["picture"] and meant in ("", "picture"):
        said = (
            "The picture file differs. The subject, words or price in it may also"
            " have changed. A single change isn’t verified."
        )
        if unknown:
            said += f" Still unknown: {_named(unknown)}."
        return " ".join([said, *stops])
    if result["test"] == "clean":
        said = f"You test the {TESTS[meant]}, and only that differs."
        if result["change"]["refiled"]:
            said += " The picture is another file, and the kit sees no change in it."
        return said
    if meant == "picture" and _look_first(result):
        return (
            "You said you test the picture. The two may show the same photo, so somebody"
            " has to look at both."
        )
    if meant == "picture" and states["picture"] == "near" and result["change"]["row"]["seen"]:
        return "You said you test the picture, but a reader saw the same look in both."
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


def _look_first(result):
    """If nobody can say from the files that the picture of a test is another one."""
    change = result["change"]
    unclear = change["row"]["looks"] == "perhaps" or change["row"]["photo"]
    return bool(unclear and change["states"]["picture"] == "unknown")


def _next(result, row, other, called):
    """One step. An answer about a repeat needs it most."""
    meant, main = result["testing"], result["main"]
    if meant == "picture" and _look_first(result):
        return (
            f"Look at both pictures, and read the two next to each other: this one and"
            f" {called}. The reading then says if the picture is another one."
        )
    if result["test"] == "artwork":
        return "Check both pictures and their wording before choosing what to test."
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
        if not others and change["states"]["button"] == "unknown":
            return "Say which button each ad has. Then check it again."
        if not others and meant in change["changed"] and change["stops"]:
            if all(one.startswith(UNKNOWN) for one in change["stops"]):
                runs = [one for one in change["stops"] if one.endswith("runs now.")]
                open_ = [f"if {called} runs now"] * bool(runs)
                open_ += ["where both ads run"] * (len(change["stops"]) > len(runs))
                return f"Fill in {' and '.join(open_)}. Then check it again."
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
    if said := catalog(new.get("from_catalog")):
        rows.append(said)
    seen = (result["lineup"] or {}).get("same_photo", ())
    known = {*result["judged"], *(row["ad"] for row in seen)}
    if (perhaps := result["perhaps"]) and perhaps not in known:
        how = "the same picture in another size"
        if perhaps in result["one_photo"] and perhaps not in result["resized"]:
            how = "the same photo, cut or with other words"
        rows.append(f"“{titles.get(perhaps, perhaps)}” may have {how}. Look at both.")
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
    if result["video"] and result["same_start"] is None:
        rows.append(
            "The kit only knows the same video file. If two videos look alike, the"
            " labels have to show it."
        )
    rows += _same_headline(desk, new, result)
    text = " ".join((new["headline"], new["text"]))
    rows += [
        f"The brand doesn’t use “{term}”."
        for term in claims.forbidden(desk.brand["forbidden_terms"], text)
    ]
    return rows


def _in_words(text):
    """Words to compare, with the signs of an amount. “$20” and “20%” aren't the same."""
    return " ".join(re.findall(r"\w+|[%٪％$€£¥₺₹]", text.casefold()))


def _same_headline(desk, new, result):
    """The ads with this headline under other post text. Nothing else would name them."""
    said = lambda ad, key: _in_words(given(key, ad[key]))
    headline, text = (said(new, key) for key in ("headline", "text"))
    words_too = {row["ad"] for row in result["every"] if row["words"]}
    same = []
    for ad in desk.ads if headline else ():
        # An ad that had these very words once is no ad with other post text.
        texts = {said(v, "text") for v in ad["versions"] if said(v, "headline") == headline}
        if texts and text not in texts and ad["ad"] not in words_too:
            same.append(desk.titles[ad["ad"]])
    if not same:
        return
    more = len(same) - CLOSEST
    names = [*(f"“{title}”" for title in same[:CLOSEST]), *([f"{more} more"] if more > 0 else [])]
    yield f"The headline is the same as in {listed(names)}, with other post text."


def _claims(desk, new, result):
    """What the words of this ad promise, next to the brand file and the closest ad."""
    from .ad_import import _today

    pair = next((p for p in result["comparisons"] if p["scope"] != "Draft"), None)
    name = pair["ad"] if pair else next((r["ad"] for r in result["closest"]), None)
    near = desk.versions[name][1] if name in desk.versions else None
    rows = pair["rows"] if pair else ()
    offer = next((r for r in rows if r["about"] == "Offer" and r["state"] == "new"), None)
    return claims.review(
        new,
        desk.brand,
        _today(desk.settings.get("timezone", "UTC")),
        place=desk.place(new),
        near=near,
        title=desk.titles.get(name, ""),
        offer=offer["says"] if offer else "",
    )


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
    if again and not main["now"]:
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
        **{
            name: dict(
                checked=result["ads"] - len(gaps),
                not_checked=[desk.called[ad] for ad in gaps],
            )
            for name, gaps in (
                ("message", result["open_message"]),
                ("offer", result["open_offer"]),
            )
        },
        running=runs["running"],
        running_unknown=runs["unknown"],
        status_from=runs["status_from"],
        newest_day=desk.newest,
    )


def _missing(desk, result):
    """What the kit couldn't compare."""
    names = dict(PARTS)
    return dict(
        message_of=[desk.called[ad] for ad in result["open_message"]],
        look_of=[
            desk.called[ad] for ad in dict.fromkeys([*result["films"], *result["lost"]])
        ],
        not_clear_in_the_new_ad=[names[a] for a in result["open_"] or ()],
    )


def _looks(row, cards):
    looks = row["looks"] if row["looks"] in LOOKS else "other"
    if row["looks"] == "cards":
        return f"{row['shared']} of {cards} cards" if cards > 1 else "One of its cards"
    if row["photo"]:
        return LOOKS["photo"]
    return LOOKS["kind" if looks == "other" and row["kind"] else looks]


def _nearest(result, rows):
    """The closest ads for a person. What somebody saw in them goes before the labels."""
    seen, judged = result["lineup"] or {}, result["judged"]
    new_to = draft_answer.CLASSES["distinct_concept"][0]
    named = (*seen.get("same_photo", ()), *seen.get("comes_close", ()))
    names = [
        *(name for name, says in judged.items() if says != new_to),
        *(row["ad"] for row in named),
        *result["one_photo"],
        *(row["ad"] for row in result["closest"]),
        *result["kept"],
    ]
    return [rows[name] for name in dict.fromkeys(names) if name in rows]


def _close(desk, result):
    """The closest ads with what they share and how they did."""
    names, rows = dict(PARTS), []
    seen = result["lineup"] or {}
    photos, close = (
        {row["ad"] for row in seen.get(find, ())} for find in ("same_photo", "comes_close")
    )
    # Somebody read both and couldn’t tell. That isn’t “not compared”.
    both = {
        desk.versions[name][0]["ad"]
        for row in result["read"]
        for name in (row["left"], row["right"])
        if name in desk.versions
    }
    whole = seen and not seen["open_sheets"]
    state = {"same": "same", "new": "different", "unknown": "not known"}
    runs = {True: "Running", False: "Not running", None: "Not known"}
    for row in result["nearest"][:CLOSEST]:
        ad, version = desk.versions[row["ad"]]
        numbers = total([version["sums"]])
        read = result["judged"].get(row["ad"])
        looks = _looks(row, result["cards"])
        if row["ad"] in photos and row["looks"] in ("other", "perhaps", "unseen"):
            looks = "The same photo"
        elif whole and looks == LOOKS["photo"]:
            looks = "Another photo"  # A reader saw all pictures and named others.
        if not read and ad["ad"] in both:
            read = "Read, still open"
        rows.append(
            dict(
                ad=row["ad"],
                title=desk.titles[row["ad"]],
                # What somebody found who read both, or who looked at all the pictures.
                **(
                    dict(read=read or "Comes close")
                    if read or row["ad"] in close
                    else {}
                ),
                looks=looks,
                says=(NEAR if row["differ"] else "The same words")
                if row["words"]
                else SAYS.get(row["says"], "Not compared"),
                parts={names[a]: state[found] for a, found in row["parts"].items()},
                running=runs[ad["running"]],
                **{key: numbers[key] for key in ("spend", "blank")},
                **{key: numbers[key] for key in ("results", "unknown", "each")},
                status=status(numbers, desk.rule, row["ad"]),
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
            **({k: found[axis][k] for k in ("sentence",) if k in found[axis]}),
            if_yes=desk.command(
                f"check-ad {new['id']} --agree {answer_for(new['id'], axis, found[axis])}"
            ),
        )
        for axis in (*REASON, "offer_type")
        if axis in found
        and found[axis]["state"] == "check"
        and not found[axis].get("needs_evidence")
    ]


def _asks(brand, fields):
    from .assistant_labels import instructions_for

    return instructions_for(fields, brand)


def _job(desk, new):
    from .assistant_labels import job

    media = [desk.drafts.media / part["file"] for part in new["parts"]]
    batch = _batch(new, desk.brand)
    options = dict(replace=True, imported=True, fields=FIELDS)
    made = job(desk.brand, desk.tax, batch, media, **options)
    kept = ("to_label", "choices", "names", "sources", "proof", "guide", "inspection")
    made = {key: made[key] for key in (*kept, "write") if key in made}
    if fields := new.get("from_catalog"):
        called_ = dict(headline="headline", text="primary")
        for row in made["to_label"]:
            row["from_catalog"] = [called_[key] for key in fields]
    return made


def _write_labels(desk, new, choices):
    """What to do with the list of one new ad."""
    from .ad_import import FIELDS_ONLY

    hosted = "Give this to the person’s own agent, or save it for them. It does this: "
    unknown = f" {FIELDS_ONLY}" if new.get("from_catalog") else ""
    return (
        (hosted if desk.settings.get("labeller") == "hosted" else "")
        + "Look at the picture and the words, and label this ad for what it shows."
        " Don’t copy the labels of the ads it looks like. Write the labels to a JSON"
        f" file in the shape under write. {_asks(desk.brand, choices['axes'])}{unknown} Then run "
        + desk.command(f"check-ad {new['id']} --labels FILE --assistant NAME")
        + "."
    )


def _own_agent(desk, new):
    return (
        "Your vision agent labels it. Run "
        + desk.command(f"tag-batch --model MODEL_ID --revision {new['id']}")
        + " with the options you used for your other ads. It first shows what it"
        " would send."
    )


def to_label(desk, new):
    """The list for one new ad, also if the kit already has an answer from its words."""
    check(
        new["permission"] == "documented",
        "Ask if they may use this picture, because labelling it sends it to the company"
        " behind the assistant. After a yes, run "
        + desk.command(f"check-ad {new['id']} --permission yes")
        + ".",
    )
    check(_available(desk.drafts, new), restore_picture(new["id"]))
    if desk.settings.get("labeller") == "gemini":
        return dict(
            network=False, saved=False, ad=new["id"], then=_own_agent(desk, new)
        )
    made = _job(desk, new)
    then = _write_labels(desk, new, made["choices"])
    return dict(network=False, saved=False, ad=new["id"], **made, then=then)


def _open_message(desk, new, result):
    """What is still open if files or words gave the answer, and how to close it."""
    if result["draft_missing"]:
        return None
    rows = [
        *result["closest"],
        *([result["change"]["row"]] if result["change"] else []),
    ]
    if result["key"] in UNDECIDED and result["test"] not in FILE_PAIRS:
        return None
    rows = [row for row in rows if row["message"] == "unknown"]
    if not rows:
        return None
    ident, commands, sides = new["id"], [], []
    refused = new["permission"] == "restricted"
    mine = _values(_labels(new, desk.brand, desk.tax))
    whole = lambda values: all(axis in values for axis in REASON)
    if not whole(mine):
        sides.append("the new ad")
        if not new["permission"]:
            commands.append(desk.command(f"check-ad {ident} --permission yes"))
        if not refused:
            commands.append(desk.command(f"check-ad {ident} --to-label"))
    theirs = [desk.versions[row["ad"]][1] for row in rows]
    if gaps := [v for v in theirs if not whole(_values(v["labels"]))]:
        sides.append("the ad next to it")
        again = "" if any(not v["labels"] for v in gaps) else " --replace"
        commands.append(desk.command("save-labels" + again))
    if not sides:  # Both have labels, and they disagree about the same material.
        sides = ["both ads"]
        commands = [desk.command(f"check-ad {ident} --to-label")]
    why = (
        "The answer comes from the files and the words. Nobody compared what the ads"
        f" promise, because the labels of {listed(sides)} are missing or not clear."
    )
    if refused and "the new ad" in sides:
        why += " They said that this picture may not be used, so nobody labels it."
    elif new["permission"] != "documented" and "the new ad" in sides:
        why += (
            " Ask first if they may use the picture, because labelling it sends it to"
            " the company behind the assistant."
        )
    return dict(why=why, commands=commands)


def copied(desk, new, result):
    """What comes next if the same file with the same words is here already, or nothing.

    Nothing can be closer, so nobody has to read or label anything for it.
    """
    answer = result["answer"] or {}
    if answer.get("basis") != draft_answer.COPY:
        return ""
    tell = " Nobody has to read or label anything for it. Tell the person what different says."
    first = answer["like"][0]
    if first["draft"]:
        remove = desk.command(f"check-ad --remove {first['ad']}")
        again = desk.command(f"check-ad {new['id']}")
        return (
            f"That’s the answer for now: {new['id']} and {first['ad']} are the same new ad."
            f"{tell} If they want to keep {new['id']}, run {remove} and then"
            f" {again}."
        )
    if answer["test"] == draft_answer.AGAIN:
        return f"That’s the answer: this ad is loaded already.{tell}"
    return f"That’s the answer: only the button differs from an ad that is loaded.{tell}"


def _opens_more(desk, new, result, more):
    """What brings the ads into the comparison that couldn't be checked, if anything does."""
    left, again = {*result["unchecked"]}, desk.command(f"check-ad {new['id']}")
    ads = [ad for ad in desk.ads if ad["ad"] in left]
    if any(not ad["versions"][-1]["labels"] and ad["ready"] for ad in ads):
        return (
            f" Offer to label the ads that couldn’t be checked. {desk.command('save-labels')}"
            f" lists them. After that, run {again} for an answer about all ads."
        )
    rows = [row for row in to_check(ads, desk.brand, desk.guide) if row["key"] in REASON]
    if not rows:
        return ""
    # The code of a yes is about every ad with that label, and not only about these.
    every = {row["answer"]: row for row in to_check(desk.ads, desk.brand, desk.guide)}
    rows = [every[row["answer"]] for row in rows[:CLOSEST]]
    more["ask_loaded"] = [
        dict(
            label=row["title"],
            says=row["name"],
            ads=row["ads"],
            if_yes=desk.command(f"save-labels --agree {row['yes']}"),
        )
        for row in rows
    ]
    return (
        " Some loaded ads couldn’t be checked, because a label of theirs waits for a yes."
        f" Ask about the rows under ask_loaded. After that, run {again} again."
    )


def _then(desk, new, result, twin):
    """The one next step, and what the assistant needs for it."""
    ident, more = new["id"], {}
    if result["draft_missing"]:
        return dict(then=restore_picture(ident))
    lacking = [
        name
        for key, name in (("headline", "headline"), ("text", "post text"))
        if not new[key]
    ]
    # Labels and words come before the answer. Otherwise the answer could sway them.
    settled = new["vision"] and not lacking and (result["answer"] or {}).get("kind")
    if settled or result["key"] not in UNDECIDED or result["test"] in FILE_PAIRS:
        what = "what different says" if settled else "the answer"
        text = (
            f"Show the person the page Check a new ad in My ads, and tell them {what}"
            " in one or two sentences. When they change the ad, run "
            + desk.command(f"check-ad {ident} FILE")
            + "."
        )
        if twin:
            text += " Start with twin, because it is about another new ad."
        if result["picture_reuse"]:
            text += " Name the draft in picture_reuse. Compare its promise separately."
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
            text += _opens_more(desk, new, result, more)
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
        text = _own_agent(desk, new)
    elif not new["vision"]:
        more = _job(desk, new)
        text = _write_labels(desk, new, more["choices"])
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
    if new["vision"] and "ask" not in more:
        # Optional corrections remain discoverable even when the comparison is ready.
        if ask := _asked(desk, new):
            more["ask"] = ask
    if "to_label" not in more and new["permission"] == "documented":
        if {gap["what"] for gap in result["unseen"]} & {"cards", "stills"}:
            more["read_in_order"] = desk.command(f"check-ad {ident} --in-order")
            what = "stills of its first seconds" if result["video"] else "its cards"
            text += f" Also run read_in_order and read {what} one by one."
    offer = (_labels(new, desk.brand, desk.tax) or {}).get("offer_type") or {}
    if offer.get("needs_evidence") and "to_label" not in more:
        more["offer_to_fix"] = dict(
            says=desk.named("offer_type", offer["value"]),
            sentence=offer.get("sentence", ""),
            why=offer["why"],
            then="The offer of this ad isn’t compared yet. Correct the offer_type of its"
            " labels as why says, and save the whole file again with "
            + desk.command(f"check-ad {ident} --labels FILE --assistant NAME")
            + ". Nobody can settle it with a yes.",
        )
        text += " Look at offer_to_fix too."
    # Once somebody read the two ads, or the files are the same, labels add nothing.
    if gap := _open_message(desk, new, result):
        more["to_compare_message"] = gap
        if not (result["answer"] or {}).get("kind"):
            text += (
                " The answer doesn’t cover what the ads promise. If the person wants that"
                " compared, follow to_compare_message."
            )
    return dict(more, then=text)


def direct_candidates(result, named=()):
    """Choose references for a reader, separately from the automatic verdict.

    Keep an exact visual match. Also surface a text match across formats and
    a layout match even when their angle or benefit tags disagree. A shared
    theme alone is a reason to inspect, never a vote on meaning. `named` has the
    ads that share rare words with this one, such as the name of a product.
    """
    rows = result["rows"]
    close = result["closest"]
    few = result["one_photo"][: draft_answer.ENOUGH]
    same_copy = [r for r in rows if r["words"]]
    same_copy.sort(
        key=lambda r: (_equal(r), r["format_changed"], r["now"]), reverse=True
    )
    topic = [r for r in rows if r["shared_theme"]]
    topic.sort(key=lambda r: (r["format_changed"], r["words"], r["now"]), reverse=True)
    layouts = [r for r in rows if r["template"]]
    ordered = [
        *(r for r in close[:1] if r["looks"] in ("file", "same")),
        *same_copy[:1],
        *(r for r in rows if r["photo"] and r["ad"] in few),
    ]
    later = [*layouts[:1], *close[:1], *topic[:1], *close, *same_copy, *layouts, *topic]
    names = lambda some: [row["ad"] for row in some]
    return [*dict.fromkeys([*names(ordered), *named[:1], *names(later), *named[1:CLOSEST]])]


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
    waiting, read = "to_label" in then, []
    if (
        not result["draft_missing"]
        and not waiting
        and new["permission"] == "documented"
    ):
        references = list(result["references"])
        peers = [
            pair["ad"] for pair in result["comparisons"] if pair["scope"] == "Draft"
        ]
        if peers:
            references.insert(1, peers[0])
        refs = filter(desk.readable, dict.fromkeys([*references, *peers]))
        read = [*islice(refs, CLOSEST)]
    direct, openings = _to_read(desk, new, result, read)
    told = {} if waiting else result["answer"] or {}
    settled, rest = told.get("kind"), then["then"]
    if same := copied(desk, new, result):
        then["then"] = same
    elif direct:
        look = "" if result["lineup"] or not lineup.possible(desk, new) else (
            "run look_at_all and save what you saw. The next reply then starts with the"
            " ads that you named. After that, "
        )
        text = f"Before calling the promise new or repeated, {look}run direct_review in order."
        if settled:
            text = "different has an answer already. Another ad can still come closer or"
            text += f" just as close, so {look}run direct_review in order too."
        text += (
            " Compare each actual pair independently without results or tags."
            " Follow its instructions and save each reading with --review FILE --remember."
            + " Then different has the answer." * (not settled)
            + " Report disagreements separately. Leave uncertain cases open."
        )
        loaded = lambda names: {desk.versions[n][0]["ad"] for n in names if n in desk.versions}
        done = loaded(name for row in result["read"] for name in (row["left"], row["right"]))
        covers = loaded(read) | done
        total = compared(desk, result)["loaded"]
        if len(covers) < total:
            with_ = f"With the {len(done)} that somebody read already, it" if done else "It"
            text += (
                f" The list is only a place to start. {with_} covers {len(covers)} of the"
                f" {total} loaded ads, so say that nobody read the others next to this"
                " one."
            )
        # To read comes before to tell, and the reply says so in that order.
        then["then"] = f"{text} When that’s done: {rest}"
    elif settled and result["run_next"]:
        then["then"] = (
            "different has an answer already. One step can still bring a closer ad, and"
            f" run_next is the command for it. When that’s done: {rest}"
        )
    elif result["run_next"] and not waiting:
        then["then"] = (
            "different is still open. run_next is the command for the step that it names."
            f" When that’s done: {rest}"
        )
    elif settled:
        then["then"] = f"That’s the answer. Nothing is left to read. {rest}"
    if (result["lineup"] or {}).get("unnamed") and not waiting:
        then["then"] = f"{draft_answer.NO_CLOSEST} {then['then']}"
    # A long reply can get cut off, so the answer and what comes next are at the top.
    return dict(
        network=False,
        saved=True,
        ad=new["id"],
        different=None if waiting else result["answer"],
        **(
            dict(different_waits="The answer comes after the labels, so it can’t sway them.")
            if waiting and result["answer"]
            else {}
        ),
        then=then.pop("then"),
        **(dict(run_next=result["run_next"]) if result["run_next"] and not waiting else {}),
        **(
            dict(look_at_all=desk.command(f"check-ad {new['id']} --look-at-all"))
            if lineup.possible(desk, new)
            else {}
        ),
        direct_review=direct,
        opening_review=openings,
        twin=twin,
        picture_reuse=result["picture_reuse"],
        in_order=in_order.told(result["in_order"]),
        unseen=[gap["says"] for gap in result["unseen"]],
        same_start=result["same_start"],
        found_by=result["leads"],
        # The files and the labels spoke first. Once somebody read the ads, that is history.
        **(
            dict(
                answer_is="Only the first look, by files and labels, and so are because,"
                " means and decision. different has the answer since, so go by different."
            )
            if settled
            else {}
        ),
        answer=headline(result, desk),
        because=because(desk, result),
        means=means(result),
        decision=judged,
        last_check=last,
        compared=compared(desk, result),
        closest=close,
        more_like_these=max(0, len(result["nearest"]) - CLOSEST),
        missing=_missing(desk, result),
        notes=[*notes(desk, new, result), NOTE],
        claims=_claims(desk, new, result),
        page=place(desk.workspace / "ads/index.html") + "#new",
        **then,
        **(
            {"opening_comparisons": result["opening_comparisons"]}
            if "opening_comparisons" in result
            else {}
        ),
        comparisons=[]
        if waiting
        else [
            {key: value for key, value in pair.items() if key != "opening_comparisons"}
            for pair in result["comparisons"]
        ],
    )


def _to_read(desk, new, result, refs):
    """The pairs that nobody read yet, as whole ads and by what people see first."""
    whole, first = [], []
    other = lambda row: row["left"] if row["right"] == new["id"] else row["right"]
    again = [other(row) for row in result["read"] if row["diversity"].get("read_again")]
    for ref in dict.fromkeys([*filter(desk.readable, again), *refs]):
        if ref in result["settled"]:
            continue
        read = [row for row in result["read"] if ref in (row["left"], row["right"])]
        # Both readings of a pair belong in one order, so the second follows the first.
        pair = (read[0]["left"], read[0]["right"]) if read else (new["id"], ref)
        command = desk.command("compare-ads " + " ".join(pair))
        if not any(row.get("full") for row in read):
            whole.append(command)
        if not any(row["opened"] and not row["diversity"].get("read_again") for row in read):
            first.append(f"{command} --opening-only")
    return whole, first


def _refresh(desk, advice, board=True):
    from .ad_import import refresh

    refresh(desk.workspace, advice=advice, board=board)


def _said(value, name):
    """What a person gave. none means that there isn't one, and that's fine."""
    value = value.strip()
    visible = _visible_copy(value)
    if not visible:
        return ""
    none = visible.casefold() == "none" or from_catalog(value)
    return f"(no {name})" if none else value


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
    label=False,
    market=None,
    testing=None,
    advice=None,
    look_at_all=False,
    looked=None,
    order=False,
    seen=None,
    transcript=None,
    board=True,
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
        _tidy(desk)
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
    denied = _refused(new) if new else set()
    check(desk.ads, "Load your ads first. Then the kit has something to compare with.")
    if order or seen or transcript:
        check(
            len(what) == 1 and (ident or what[0] in desk.versions),
            "Give the name of one ad that the kit has, such as new-001 or ad-002.",
        )
        check(
            bool(order) + bool(seen) + bool(transcript) == 1
            and headline is text is button is labels_file is None,
            "Use --in-order, --seen and --transcript each in a command of its own.",
        )
        return _read_in_order(desk, what[0], advice, seen=seen, words=transcript)
    check(
        bool(labels_file) == bool(assistant),
        "To save labels, give --labels and --assistant together.",
    )
    check(
        market is None or market in desk.places,
        f"Use a place of this workspace: {listed(desk.places, 'or')}.",
    )
    if label:
        check(ident and not files, "Give the name of the new ad, such as new-001.")
        return to_label(desk, new)
    if look_at_all:
        check(ident and not files, "Give the name of the new ad, such as new-001.")
        return lineup.make(desk, new)
    if looked:
        check(ident and not files, "Give the name of the new ad, such as new-001.")
        lineup.keep(desk, new, looked)
    elif labels_file or agree:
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
        fields = {"headline": headline, "text": text}
        kept = [k for k in new.get("from_catalog", ()) if fields[k] is None]
        kept += [k for k, value in fields.items() if from_catalog(value)]
        if kept:
            new["from_catalog"] = kept
        else:
            new.pop("from_catalog", None)
        if files and ident and permission is None:
            previous = {part["sha256"] for part in new["parts"]}
            if any(part["sha256"] not in previous for part in parts):
                new["permission"] = ""
        new.update(given, parts=parts, format=_format(dict(format="", parts=parts)))
        if before != {k: new[k] for k in before}:
            new.update(vision=None, agreed={})  # They were about another ad.
            new.pop("decisions", None)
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
        # An empty answer says that nobody knows yet.
        said = {"yes": "documented", "": ""}
        new["permission"] = said.get(permission, "restricted")
        if permission == "yes":
            # A correction is for the current files of this draft only.
            denied.difference_update(part["sha256"] for part in new["parts"])
    if denied:
        new["refused_files"] = sorted(denied)
    else:
        new.pop("refused_files", None)
    before = None if files or given else dict(new)
    if files and new["parts"][0]["media"] == "video":
        film = new["parts"][0]
        kept = in_order.Kept(workspace)
        in_order.probe(kept, drafts.media / film["file"], film)
    result = desk.look(new)
    last = before and last_check(before, result, desk)
    _tidy(desk)
    _refresh(desk, advice, board)
    return report(desk, new, result, last)


def _read_in_order(desk, name, advice, *, seen=None, words=None):
    """The list of cards or stills, or what somebody saw or heard, for any ad here."""
    if not seen and not words:
        made = in_order.make(desk, name)
        if "stills" in made:  # They can show that another video starts the same way.
            if name not in desk.versions:
                new = desk.drafts.one(name)
                made["same_start"] = desk.look(new)["same_start"]
            _refresh(desk, advice)
        return made
    (in_order.keep if seen else in_order.give)(desk, name, seen or words)
    if name in desk.versions:
        kept, ad = in_order.Kept(desk.workspace), desk.versions[name][1]
        _refresh(desk, advice)
        return dict(
            network=False,
            saved=True,
            ad=name,
            in_order=in_order.told(in_order.panel(kept, ad)),
            unseen=[gap["says"] for gap in in_order.unseen(kept, ad)],
        )
    new = desk.drafts.one(name)
    result = desk.look(new)
    _refresh(desk, advice)
    return report(desk, new, result)


def _tidy(desk):
    """Delete the copies, stills and transcripts that no ad uses any more."""
    desk.drafts.tidy()
    used = [new["parts"] for new in desk.drafts.saved()]
    used += [version["parts"] for _, version in desk.versions.values()]
    in_order.Kept(desk.workspace).tidy(used)
    lineup.tidy(desk)


def _line(desk, new):
    """One new ad in the list, with the answer of today."""
    result = desk.today(new)
    twin = twin_of(result)
    told = result["answer"] or {}
    return dict(
        ad=new["id"],
        different=told.get("title"),
        says=told.get("says"),
        # The files and the labels spoke first. Once somebody read the ads, that is history.
        **(dict(answer_is="Only the first look. Go by different.") if told.get("kind") else {}),
        twin=twin and twin["says"],
        picture_reuse=(result["picture_reuse"] or {}).get("says"),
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
        fields=FIELDS,
    )
    return _relabel(new, batch["units"][0]["vision"], desk.brand)


def _relabel(new, vision, brand):
    """A fresh observation can retain a correction for the same offer evidence."""
    from .offers import key

    agreed = {}
    answer = new.get("agreed", {}).get("offer_type")
    if answer and (tag := vision["axes"].get("offer_type")):
        if answer == f"{tag['value']}:{key(unit(dict(new, vision=vision), brand))}":
            agreed["offer_type"] = answer
    return dict(new, vision=vision, agreed=agreed)


def _agree(desk, new, answers):
    waiting = {
        answer_for(new["id"], axis, label): axis
        for axis, label in (_labels(new, desk.brand, desk.tax) or {}).items()
        if label["state"] == "check" and not label.get("needs_evidence")
    }
    unknown = [text for text in answers if text not in waiting]
    now = f" These wait now: {', '.join(waiting)}." if waiting else ""
    check(not unknown, f"No label of {new['id']} waits for {', '.join(unknown)}.{now}")
    for text in answers:
        new["agreed"][waiting[text]] = text.rpartition("=")[2]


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
    from .desk import changing

    with changing(workspace):  # Somebody can save new words in the same moment.
        return _keep(workspace, batch)


def _keep(workspace, batch):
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
        desk.look(_relabel(new, found[new["id"]], desk.brand))
    return [
        dict(ad=new["id"], then=desk.command(f"check-ad {new['id']}"))
        for new in changed
    ]


# My ads


ANSWER = (
    "ad",
    "different",
    "answer_is",
    "answer",
    "because",
    "means",
    "twin",
    "picture_reuse",
    "decision",
    "comparisons",
    "compared",
    "closest",
    "missing",
    "last_check",
    "claims",
    "notes",
)


def checked(workspace, ident=None):
    """The saved new ads, or today's answer about one of them. It writes nothing."""
    drafts = Drafts(workspace)
    if ident is None:
        return dict(
            drafts=[
                dict(ad=new["id"], headline=new["headline"], name=new["name"])
                for new in drafts.saved()
            ]
        )
    new = drafts.one(ident)
    desk = _Desk(workspace, only_read=True)
    desk.command = lambda words: words
    result = desk.today(new)
    found = report(desk, new, result, last_check(new, result, desk))
    return {key: found[key] for key in ANSWER if key in found}


def shown(workspace):
    """The new ads for the page, the last one first."""
    drafts = Drafts(workspace)
    if not (rows := drafts.saved()):
        return []
    desk = _Desk(workspace)
    lineup.tidy(desk)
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
                draft_missing=result["draft_missing"],
                twin=twin_of(result),
                **(
                    dict(
                        picture_reuse=result["picture_reuse"],
                        loaded_title=_loaded_headline(result, desk),
                    )
                    if result["picture_reuse"]
                    else {}
                ),
                title=headline(result, desk),
                kind=_kind_of(result),
                because=because(desk, result),
                means=means(result),
                decision=judged,
                different=result["answer"],
                catalog=catalog(new.get("from_catalog")),
                **({"in_order": result["in_order"]} if result["in_order"] else {}),
                same_as=draft_answer.same_file(result["twins"]),
                **_photos_in_drafts(desk, new, result),
                comparisons=result["comparisons"],
                **(
                    {"opening_comparisons": result["opening_comparisons"]}
                    if "opening_comparisons" in result
                    else {}
                ),
                last=last_check(new, result, desk),
                compared=compared(desk, result),
                closest=_close(desk, result),
                more=max(0, len(result["nearest"]) - CLOSEST),
                facts=_facts(desk, new, result),
                beside=next((desk.titles[r["ad"]] for r in _beside(result)), ""),
                notes=notes(desk, new, result),
                claims={
                    key: value
                    for key, value in _claims(desk, new, result).items()
                    if key not in ("ask", "sentences")  # They’re for an assistant.
                },
                on=now()[:10],
                waits=_waits(desk, new, result),
                message=(_open_message(desk, new, result) or {}).get("why", ""),
                open={} if key in (*UNDECIDED, "new", "nomatch") else look["open"],
            )
        )
    return found


def _photos_in_drafts(desk, new, result):
    """The other new ads in which a reader of the sheets saw this photo."""
    rows = (result["lineup"] or {}).get("same_photo", ())
    names = [row["ad"] for row in rows if row["ad"] not in desk.versions]
    return dict(one_photo=[[new["id"], name] for name in names]) if names else {}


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
    if result["draft_missing"]:
        return restore_picture(new["id"])
    if result["key"] not in UNDECIDED or result["test"] in FILE_PAIRS:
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
