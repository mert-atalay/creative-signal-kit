"""Keep many ads, their versions and daily results in a workspace. No network access.

`plan` works out the new state without writing. `Store.commit` saves one ad at a time,
each whole or not at all, so an import that stopped continues when it is run again.
Meta's IDs stay in ids.json. Everything else uses names such as ad-001.
"""

import csv
import hashlib
import io
import json
import os
import re
import shutil
import tempfile
import unicodedata
from copy import deepcopy
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from itertools import zip_longest
from pathlib import Path

from PIL import Image, ImageChops, ImageOps

from .ad_days import back, began
from .ad_folder import PICTURES, stop
from .ad_groups import labels, sums
from .contracts import NOT_SORTED, read
from .evidence_basis import card_digest
from .intake import mp4, now
from .learning import write_current
from .result_writer import result_writer
from .shapes import eight_bits, same_picture
from .sheet_cells import MARKED
from .metrics import COLUMNS, GROUP_FIELDS
from .problems import listed
from .quotes import EMPTY, from_catalog
from .review import check, clean, fingerprint

LIMIT = 500  # The most ads a batch holds.
SAVED_AGAIN = 20  # Out of 255. How much one spot changes when a JPEG is saved again.
SETTLED = 28  # Meta says a day's results stop changing after this many days.
WORDS = {
    "headline": "Headline",
    "text": "Post text",
    "button": "Button",
    "host": "Link",
}
ANSWERS = {"question": "Question", "market": "Market", "goal": "Goal"}
ABOUT = ("permission", "question", "market", "goal", "layout", "format", "changed")
SOFT = {"Permission", "Version start date"}  # These don't hold an ad back.
GOALS = ("awareness", "consideration", "conversion", "retention")
NUMBERS = ("spend", "impressions", "clicks")
ORIGIN = "Imported from an ad that already ran. Nobody recorded what it was testing."


@dataclass
class State:
    ids: dict
    settings: dict
    records: dict


@dataclass
class Plan(State):
    files: dict = field(default_factory=dict)
    new: list = field(default_factory=list)
    edited: list = field(default_factory=list)
    totals: dict = field(default_factory=dict)
    here: set = field(default_factory=set)  # The ads this folder is about.
    alike: set = field(default_factory=set)  # Pictures saved again, by their look.
    replaced: int = 0
    older: int = 0
    older_than: str = ""  # The day on which the numbers that stay were read.
    moved: dict = field(default_factory=dict)  # Files with a wrong day, and both days.
    stays: dict = field(
        default_factory=dict
    )  # Files whose later day stays, and that day.
    read_on: str = ""
    counted: str = ""  # What the results were before, if they count another thing now.
    goal: str = ""  # The good cost of what was counted before.
    unsure: dict = field(default_factory=dict)  # Ads with days nobody has a number for.
    earlier: str = ""  # The first of such days before this file starts.
    apart: list = field(default_factory=list)  # Ads to ask about: is it one idea?
    words_from: str = ""  # When an ads.csv that was here before was read first.
    status_from: str = ""  # The same for who runs, if --read-on says something else.
    asked: dict = field(default_factory=dict)  # Ads nobody can say it for, with why.
    corrected_timezone: bool = False
    code: str = ""

    def key(self, name):
        """Ties a row of the sheet to one ad, without showing Meta's ID."""
        ident = next((i for i, n in self.ids["ads"].items() if n == name), "")
        return MARKED + hashlib.sha256(ident.encode()).hexdigest()[:10]


@dataclass
class Built:
    ads: list
    batch: dict | None
    delivery: str | None
    left_out: dict  # Spend of ads that need something first, and its empty days.


def _dump(value):
    return json.dumps(value, ensure_ascii=False, indent=1, allow_nan=False) + "\n"


class FileGone(ValueError):
    """A saved picture isn't there any more, or it isn't the recorded one."""


BIGGEST = 100_000_000  # Bytes of one picture. The import takes far smaller ones.


def verified(folder, part):
    """The bytes of a saved picture, only if they are exactly the recorded ones.

    Whoever shows or compares a picture uses these bytes. Opening the file a second time
    could give another one.
    """
    path = Path(folder) / part["file"]
    try:
        if path.is_symlink() or not path.is_file():
            raise FileGone("The file isn’t there any more.")
        with path.open("rb") as file:
            raw = file.read(BIGGEST + 1)
    except OSError:
        raise FileGone("The file can’t be read.") from None
    if len(raw) > BIGGEST or hashlib.sha256(raw).hexdigest() != part["sha256"]:
        raise FileGone("The file isn’t the one that was loaded.")
    return raw


def _is(path, digest):
    """If a file has this fingerprint."""
    if path.is_symlink() or not path.is_file():
        return False
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest() == digest


class Store:
    def __init__(self, workspace):
        self.root = Path(workspace).resolve() / "ads"
        self.media = self.root / "media"

    def load(self):
        for folder in (self.root, self.media, self.root / "records"):
            check(
                not folder.is_symlink(),
                "The ads folder in your workspace has to be an ordinary folder.",
            )
        ids, settings = self.root / "ids.json", self.root / "settings.json"
        return State(
            read(ids) if ids.exists() else {"ads": {}, "campaigns": {}, "adsets": {}},
            read(settings) if settings.exists() else {},
            {
                path.stem: read(path)
                for path in sorted((self.root / "records").glob("ad-*.json"))
            },
        )

    def sheet(self):
        """What the kit last wrote in to-fix.csv."""
        path = self.root / "sheet.json"
        return read(path) if path.exists() else {}

    def _keep(self, source, part):
        """Copy a picture under its fingerprint, whole or not at all."""
        target = self.media / part["file"]
        if target.exists() and _is(target, part["sha256"]):
            return
        with tempfile.TemporaryDirectory(dir=self.root, prefix=".copy-") as folder:
            copy = Path(folder) / "file"
            shutil.copyfile(source, copy)
            check(
                _is(copy, part["sha256"]),
                "A picture changed while it was being saved. Run it again.",
            )
            os.replace(copy, target)

    def preserve_readings(self, before, after):
        """Private audit evidence only. Never import these files as fresh labels."""
        active = {v["n"]: v.get("vision") for v in after["versions"]}
        for v in before["versions"]:
            if not v.get("vision") or active.get(v["n"]) == v["vision"]:
                continue
            source = {
                k: v.get(k)
                for k in ("headline", "text", "button", "cards", "parts", "host")
            }
            original = dict(
                revision=f"{before['ad']}-v{v['n']}",
                source_sha256=hashlib.sha256(_dump(source).encode()).hexdigest(),
                vision=v["vision"],
            )
            folder = self.root / "reading-history"
            check(not folder.is_symlink(), "Keep reading history in this workspace.")
            folder.mkdir(mode=0o700, exist_ok=True)
            raw = _dump(original)
            target = folder / (hashlib.sha256(raw.encode()).hexdigest() + ".json")
            check(
                not target.is_symlink()
                and (
                    not target.exists()
                    or (target.is_file() and target.read_bytes() == raw.encode())
                ),
                "The archived reading changed. Check the private copy before replacing it.",
            )
            if not target.exists():
                write_current(target, raw)

    def commit(self, planned):
        for folder in (self.root, self.media, self.root / "records"):
            folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        with result_writer(self.root):
            self._commit(planned)

    def _commit(self, planned):
        # Preserve a replaced reading even if the change came from a manual export fix.
        prior = self.load()
        for name, record in planned.records.items():
            if name in prior.records:
                self.preserve_readings(prior.records[name], record)
        # The names come first. A stopped import then gives every ad the same name.
        write_current(self.root / "ids.json", _dump(planned.ids))
        write_current(self.root / "settings.json", _dump(planned.settings))
        for name, record in planned.records.items():
            for version in record["versions"]:
                others = [other["part"] for other in version.get("others", [])]
                for part in filter(None, version["parts"] + others):
                    if source := planned.files.get(part["sha256"]):
                        self._keep(source, part)
            write_current(self.root / "records" / f"{name}.json", _dump(record))


# Reading pictures


def _inspect(path):
    """A picture's fingerprint, or None with the reason it can't be used."""
    if path.suffix.lower() not in PICTURES:
        return None, "can’t be read. Use PNG, JPEG, WebP or MP4."
    video = path.suffix.lower() == ".mp4"
    try:
        values = mp4(path) if video else dict(**fingerprint(path), duration_ms=None)
    except (ValueError, OSError, Image.DecompressionBombError) as exc:
        reason = "can’t be read. Save it again as PNG or JPEG."
        if video:
            reason = "can’t be read. Check the MP4, and that ffprobe is installed."
        elif "single image" in str(exc):
            reason = "is animated or has over 40 million pixels."
        return None, reason
    return dict(
        values,
        media="video" if video else "image",
        file=values["sha256"] + path.suffix.lower(),
    ), None


def _plain(text):
    return " ".join(unicodedata.normalize("NFC", text).split())


def looks_same(a, b):
    """The same picture saved again differs a little everywhere, an edit a lot somewhere."""
    with Image.open(a) as one, Image.open(b) as two:
        one, two = (eight_bits(ImageOps.exif_transpose(i)).convert("RGB") for i in (one, two))
    # A quarter of the size smooths out what saving does, and keeps small print.
    size = [max(1, min(sides) // 4) for sides in zip(one.size, two.size)]
    small = [i.resize(size, Image.Resampling.BOX) for i in (one, two)]
    difference = ImageChops.difference(*small)
    exact = {path.suffix.lower() for path in (a, b)} == {".png"}
    limit = 4 if exact else SAVED_AGAIN
    return max(high for _, high in difference.getextrema()) <= limit


# Planning


def _new_version(n, today):
    return dict(
        n=n,
        **dict.fromkeys(WORDS, ""),
        parts=[],
        problems=[],
        cards=[],
        **dict.fromkeys((*ANSWERS, "permission", "layout", "format"), ""),
        changed=None,
        fixed=[],
        source=dict(**dict.fromkeys(WORDS, ""), parts=[], cards=[]),
        first_seen=today,
        last_seen=None,
        vision=None,
    )


def _looks(version):
    """The days on which a file showed this version. Older workspaces have two at most."""
    ends = {version["first_seen"], version["last_seen"]} if version["last_seen"] else ()
    return version.get("looks") or sorted(ends)


def _began(versions):
    """The latest day on which each version can have started."""
    days, after = [], "9999"
    for version in reversed(versions):
        after = min(version["changed"] or version["first_seen"], after)
        days.insert(0, after)
    return days


def _same_words(a, b):
    return _plain(a) == _plain(b)


# The labels that say what an ad is about.
IDEAS = {"need", "intended_audience", "messaging_theme"}
# Names the kit gives to files from Meta. Another name there is another picture.
META_NAME = re.compile(r"[a-f0-9]{32}|video-[0-9]+|creative-[0-9]+-[0-9]+")


def _from_meta(*names):
    """The plain names, if all of these are Meta's own."""
    plain = [name.rpartition(".")[0] for name in names]
    return plain if all(map(META_NAME.fullmatch, plain)) else None


def _same_file(new, old):
    """Meta gives one name to one picture, however it's saved."""
    known = _from_meta(new, old)
    return bool(known) and known[0] == known[1]


def _other_file(new, old, part, before):
    """Another picture by its name, when there's no picture to compare."""
    if part and before or not new or not old or new == old:
        return False
    if known := _from_meta(new, old):
        return known[0] != known[1]
    return bool(before and not part)


def _still_shown(version, row, parts):
    """If the file proves these pictures. One that is gone now proves nothing."""
    names = version["source"].get("names", [])
    pairs = zip_longest(version["parts"], parts, names, row["names"], fillvalue="")
    return all(new or not old or _same_file(b, a) for old, new, a, b in pairs)


class _Planner:
    def __init__(self, store, brand, today):
        self.store, self.brand, self.today = store, brand, today
        state = store.load()
        self.plan = Plan(state.ids, deepcopy(state.settings), deepcopy(state.records))
        self.sheet = store.sheet()
        self.seen, self.wrong, self.open, self.now = {}, [], [], None
        self.uncounted = []  # Days where Meta gave no number of results.
        self.read = []  # Each row of the results, as the kit understands it.
        self.again = False  # If this ads.csv was read before.
        self.status_on, self.day_only = today, False  # When it says who runs.
        self.corrected_on = today  # When a person filled in to-fix.csv.
        self.relinked = set()  # The versions whose link that sheet corrects now.

    def parts(self, row):
        """The row's pictures. A missing or unreadable one keeps its place."""
        parts, problems = [], []
        for path in row["files"]:
            if path and path not in self.seen:
                self.seen[path] = _inspect(path)
            part, problem = self.seen[path] if path else (None, None)
            if part:
                self.plan.files.setdefault(part["sha256"], path)
            parts.append(part)
            problems.append(problem)
        return parts, problems

    def _path(self, part):
        """A file with exactly this picture, or None."""
        kept = self.store.media / part["file"]
        if _is(kept, part["sha256"]):
            return kept
        return self.plan.files.get(part["sha256"])

    def _same_part(self, new, old, source):
        if not new or not old or new["sha256"] in (old["sha256"], source):
            return True
        if new["media"] != "image" or old["media"] != "image":
            return False
        shape = new["width"] * old["height"] / (new["height"] * old["width"])
        both = self._path(new), self._path(old)
        if None in both:  # Without the old picture nobody can say that they are one.
            return False
        if abs(shape - 1) > 0.02 or not looks_same(*both):
            return False
        self.plan.alike.add(self.now)
        return True

    def same(self, version, row, parts):
        """Whether a row still describes this version. An empty cell says nothing."""
        source = version["source"]
        was, kind = source.get("format") or version["format"], row["format"]
        if was and kind and was != kind and UNSURE & {was, kind}:
            if "format" not in version["fixed"]:
                return False
        names = [*zip(row["names"], source.get("names", []))]
        if any(
            _other_file(*pair, new, old)
            for pair, new, old in zip(names, parts, version["parts"])
        ):
            return False
        both = row["names"], source.get("names") or []
        before = [other["name"] for other in version.get("others", [])]
        others = [name for name, _ in row["others"]]
        if all(both) and _from_meta(*both[0], *both[1], *before, *others):
            if sorted(_from_meta(*before)) != sorted(_from_meta(*others)):
                return False
        for key in WORDS:
            known = [text for text in (version[key], source[key]) if text]
            if row[key] and known and not any(_same_words(row[key], t) for t in known):
                return False
        cards = [[*map(_plain, c)] for c in (version["cards"], source["cards"]) if c]
        if row["cards"] and cards and [*map(_plain, row["cards"])] not in cards:
            return False
        if not parts or not version["parts"]:
            return True
        if len(parts) != len(version["parts"]):
            return len(parts) == len(source["parts"]) and all(
                not p or p["sha256"] == s for p, s in zip(parts, source["parts"])
            )
        known = source["parts"] + [None] * len(parts)
        names += [("", "")] * len(parts)
        return all(
            _same_file(*pair) or self._same_part(new, old, was)
            for pair, new, old, was in zip(names, parts, version["parts"], known)
        )

    def record(self, ident):
        names = self.plan.ids["ads"]
        if ident not in names:
            names[ident] = f"ad-{len(names) + 1:03d}"
        name = names[ident]
        if name not in self.plan.records:
            self.plan.new.append(name)
            self.plan.records[name] = dict(
                schema="creative-signal/ad-v1",
                ad=name,
                name="",
                running=None,
                campaign="",
                adset="",
                created="",
                since="",
                versions=[],
                days={},
            )
        self.plan.here.add(name)
        self.now = name
        return self.plan.records[name]

    def short(self, kind, name, key):
        """A campaign's own name, as the board's short names allow. Drop long IDs."""
        known = self.plan.ids[kind]
        if key not in known:
            text = unicodedata.normalize("NFKD", re.sub(r"[0-9]{8,}", "", name))
            text = text.encode("ascii", "ignore").decode().lower()
            text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")[:50].strip("-")
            base = text if re.match("[a-z]", text) else f"{kind[:-1]}-{text}".strip("-")
            taken, short, n = set(known.values()), base, 1
            while short in taken:
                n += 1
                short = f"{base}-{n}"
            known[key] = short
        return known[key]

    def newer(self, record, owner, key, day, have):
        """If a file may say this. One from before the last file that did undoes nothing.

        `owner` is the ad or one of its versions, and `have` is what it says now. An older
        file fills what is empty, with its own day. So a file from after that one can
        still replace it. Older workspaces have no such days. There the last file that
        had the ad counts.
        """
        said = owner.setdefault("said_on", {})
        if have and day < said.get(key, _last_look(record)):
            return False
        said[key] = day
        return True

    def about(self, record, row, day, person=False):
        for key in ("name", "campaign", "adset", "created"):
            have = record.get(key)
            if not row[key]:
                continue
            if person:
                # The files until that day are from before the person said it.
                said = record.setdefault("said_on", {})
                said[key] = max(back(day, -1), said.get(key, _last_look(record)))
            elif not self.newer(record, record, key, day, have):
                continue
            record[key] = row[key]
        record.setdefault("created", "")

    def status(self, record, rows, day, person=False):
        """Who runs now, as of one day. An older file never replaces a newer one."""
        said = {row["running"]: row["status"] for row in rows if row["status"]}
        was = status_day(record)
        if not said or was and day < was:
            return
        same = day == was and not person
        if same and record.get("status_by") == "person":
            return
        why, (found, *others) = "", said
        if others:
            why = f"its rows say {listed([f'“{word}”' for word in said.values()])}"
        elif found is None:
            why = f"“{said[None]}” is no status the kit knows"
        elif same and (self.day_only or record.get("unsure")):
            # Two files of one day. Without a time, nobody knows which came last.
            if record.get("unsure") or record["running"] not in (None, found):
                why = f"two files from {day} don’t agree"
        if why:
            self.plan.asked[record["ad"]] = why
        record.update(running=None if why else found, status_on=day)
        record["unsure"] = bool(why) and found is not None
        record["status_by"] = "person" if person else ""

    def answer(self, row, file):
        """Take a question, market or layout the way a person writes it."""
        lists = {
            "question": _questions(self.brand),
            "market": self.brand["locations"],
            "layout": self.brand["placements"],
        }
        found = {}
        for key, choices in lists.items():
            said = clean(row[key])
            match = next(
                (
                    name
                    for name in choices
                    if said == clean(name)
                    or (key == "question" and said == clean(choices[name]))
                ),
                "",
            )
            if said and not match:
                title = "Layout" if key == "layout" else ANSWERS[key]
                self.wrong.append(
                    f"{file}, row {row['line']}: {title} should be"
                    f" {listed(choices, 'or')}."
                    if choices
                    else f"{file}, row {row['line']}: Leave {title} empty for now."
                )
            found[key] = match
        found["goal"] = row["goal"] if row["goal"] in GOALS else ""
        return {**row, **found}

    def describe(self, record, version, row, day, *, fix=False):
        """Take the answers a row gives. What a person fixed by hand stays."""
        for key in ABOUT:
            if not row[key] or (fix and row[key] == version[key]):
                continue
            no = key == "permission" and row[key] == "restricted"
            may = self.newer(record, version, key, day, version[key])
            if fix or no or may and key not in version["fixed"]:
                version[key] = row[key]
            if fix and key not in version["fixed"]:
                version["fixed"].append(key)

    def _add(self, record, place, seen):
        versions = record["versions"]
        version = _new_version(max((v["n"] for v in versions), default=0) + 1, seen)
        if versions:
            near = versions[max(place - 1, 0)]
            for key in ANSWERS:
                version[key] = near[key]
            # New words or pictures need a new look at the permission.
            version["format"] = near["format"] if near["format"] in UNSURE else ""
            if record["ad"] not in self.plan.edited:
                self.plan.edited.append(record["ad"])
        versions.insert(place, version)
        return version

    def _match(self, versions, row, parts):
        return next((v for v in versions if self.same(v, row, parts)), None)

    def _leads(self, version, page, seen_on, beside=False):
        """Take the page of the ads file. The newest one counts.

        Another page of the same site is no new version. A page that a person corrected
        holds against every page that files show until that day, whenever they come in,
        and against the file `beside` the correction. One that shows up later counts,
        unless a newer file has already been here without it.
        """
        version.setdefault("page", "")
        if not page:
            return
        source, on = version["source"], version.get("page_on") or ""
        # Workspaces from before have no day for the last look at the page itself.
        looked = source.get("page_on") or max(on, version["last_seen"] or "")
        if not version["page"]:
            looked = ""  # No file had one. A look without a link is none.
        pages, linked = source.setdefault("pages", []), version.get("linked")
        newest = seen_on >= max(looked, on) and not beside
        if linked and (seen_on <= on or page in pages):
            newest = False
        if not version["page"] or newest:
            version.update(page=page, page_on=seen_on)
            version.pop("linked", None)
            linked = False
        source["page_on"] = max(looked, seen_on)
        if page not in pages and (beside or not linked or seen_on <= on):
            pages.append(page)

    def _find(self, versions, row, parts, seen):
        """The version that a file from that day shows, and the place of a new one.

        A file fits between the looks right before and right after it. If it shows
        something else, that ran in between, also if the same words ran at another time.
        """
        began = _began(versions)
        place = sum(day <= seen for day in began)
        last = versions[-1]
        if place == len(versions) and seen >= (last["last_seen"] or ""):
            return self._match([last], row, parts), place
        now = versions[place - 1] if place else None
        near = [v for v in versions if seen in _looks(v)] + [now] * bool(now)
        if not now or max(_looks(now), default="") < seen:
            near += versions[place : place + 1]
        found = self._match(near, row, parts)
        if not found and now and now["changed"] and min(_looks(now), default="") > seen:
            # Someone typed the day this one started. It says more than an older file.
            found = self._match(versions[::-1], row, parts)
        return found, place

    def _look(self, record, version, seen):
        """Remember that a file showed this version, and what was there after it."""
        versions = record["versions"]
        place = versions.index(version)
        before = next(
            (v for v in versions[:place] if max(_looks(v), default="") > seen), None
        )
        if before:
            # It ran, then this one did, and then it came back.
            looks = _looks(before)
            again = deepcopy(before)
            again["n"] = max(v["n"] for v in versions) + 1
            self._seen_on(again, [day for day in looks if day > seen])
            self._seen_on(before, [day for day in looks if day <= seen])
            # What a person said or approved was about the first time.
            again.update(changed=None, vision=None)
            again["fixed"] = [k for k in again["fixed"] if k in ("page", *ABOUT[1:-1])]
            if again["permission"] != "restricted":
                again["permission"] = ""
                again.get("said_on", {}).pop("permission", None)
            for said in ("agreed", "settled", "unknown"):
                again.pop(said, None)
            for other in again.get("others", []):
                other.pop("told", None)
            versions.insert(place + 1, again)
        later = versions[place + 1 :]
        if not later or seen <= min(_began(later)):
            self._seen_on(version, sorted({*_looks(version), seen}))

    def _seen_on(self, version, looks):
        version.update(looks=looks, last_seen=looks[-1] if looks else None)
        version["first_seen"] = looks[0] if looks else version["first_seen"]

    def _correct(self, version, page, day):
        """A person says where the ad leads."""
        pages = version["source"].setdefault("pages", [])
        if not pages and version.get("page"):  # From before the kit kept them.
            pages.append(version["page"])
        version.update(page=page, linked=True, page_on=day)

    def _take(self, record, version, row, parts, problems, seen):
        for key in WORDS:
            version[key] = version[key] or row[key]
            version["source"][key] = row[key] or version["source"][key]
        beside = (record["ad"], version["n"]) in self.relinked
        self._leads(version, row["page"], seen, beside)
        for key in ("names", "format"):
            version["source"][key] = row[key] or version["source"].get(key, row[key])
        version["cards"] = version["cards"] or row["cards"]
        version["source"]["cards"] = row["cards"] or version["source"]["cards"]
        if parts:
            old = version["parts"] or [None] * len(parts)
            if len(old) == len(parts):
                version["parts"] = [o or p for o, p in zip(old, parts)]
                version["problems"] = [
                    None if have else problem
                    for have, problem in zip(version["parts"], problems)
                ]
            version["source"]["parts"] = [p and p["sha256"] for p in parts]
        placed = row["single"] or row["others"]
        told = "others" in version or "others" in version.get("said_on", {})
        if placed and self.newer(record, version, "others", seen, told):
            if row["single"]:
                version.pop("others", None)
            self._place(version, row["others"])
        self.describe(record, version, row, seen)

    def _place(self, version, others):
        """The pictures of other placements, and if each is the same one reshaped."""
        first = next((p for p in version["parts"] if p), None)
        known = {other["name"]: other for other in version.get("others", [])}
        found = []
        for name, path in others:
            part = self.parts(dict(files=[path]))[0][0]
            old = known.get(name) or dict(part=None, beside=None, same=None)
            part, same = part or old["part"], None
            film = Path(name).suffix.lower() in (".mp4", ".mov")
            if first and (first["media"] == "video") != film:
                same = False
            elif part and first and first["media"] == "image":
                pair = [part["sha256"], first["sha256"]]
                same = old["same"]
                if old["beside"] != pair:
                    same = same_picture(self._path(first), self._path(part))
            beside = part and first and [part["sha256"], first["sha256"]]
            other = dict(name=name, part=part, beside=beside, same=same)
            if "told" in old and old["beside"] == beside:
                other["told"] = old["told"]  # What a person said about these two.
            found.append(other)
        self._link(found)
        if found:
            version["others"] = found

    def _link(self, others):
        """A shape that looks like a shape of the ad's picture is that picture too."""
        linked = [other for other in others if other["same"]]
        for near in linked:  # It grows while it runs.
            for other in others:
                pair = other["part"], near["part"]
                if other["same"] or not all(p and p["media"] == "image" for p in pair):
                    continue
                if same_picture(*map(self._path, pair)):
                    other["same"] = True
                    linked.append(other)

    def ad(self, rows, seen):
        """One row is the ad as it is now. Several rows are its history, in order."""
        record = self.record(rows[0]["id"])
        versions, last, before, sure = record["versions"], None, None, True
        if len(rows) > 1 and rows[0]["changed"] and not all(r["changed"] for r in rows):
            self.wrong.append(
                f"ads.csv, row {rows[0]['line']}: Put the versions of an ad oldest"
                " first, and give each newer one its Version start date."
            )
            return
        place = 0
        self.status(record, rows, self.status_on)
        for row in rows:
            self.about(record, row, seen)
            parts, problems = self.parts(row)
            if last and row["names"] == before and self.same(last, row, parts):
                row = {**row, "changed": ""}  # The same row twice.
                version = last
            elif len(rows) == 1:
                version = None
                if versions:
                    version, place = self._find(versions, row, parts, seen)
                if self.again and versions and not version:
                    # The file is the same, so the picture beside it is what's new.
                    seen, place = self.today, len(versions)
            else:
                version = self._match(versions[place:], row, parts)
                if not version and row is rows[-1]:
                    place = max(place, sum(day <= seen for day in _began(versions)))
            version = version or self._add(record, place, seen)
            place = versions.index(version) + 1
            sure = _still_shown(version, row, parts)
            self._take(record, version, row, parts, problems, seen)
            last, before = version, row["names"]
        if sure:
            self._look(record, last, seen)

    def fix(self, row):
        """A row of to-fix.csv corrects the version it names."""
        where = f"to-fix.csv, row {row['line']}: "
        record = self.plan.records.get(row["ad"])
        version = record and next(
            (v for v in record["versions"] if v["n"] == row["version"]), None
        )
        key = row["raw"].get("key")
        # Older sheets have another start, because their cells have no marks.
        if key and key[1:] != self.plan.key(row["ad"])[1:]:
            self.wrong.append(
                where + "This sheet belongs to another workspace. Delete it, or use its"
                " own workspace."
            )
            return
        if not version:
            self.wrong.append(where + "There is no such ad and version here.")
            return
        # The kit wrote answers it already had into the sheet. Only what a person
        # changed since then is a correction.
        wrote = self.sheet.get(f"{row['ad']}|{row['version']}", {})
        same = {k for k, cell in row["raw"].items() if wrote.get(k) == cell}
        empty = {"files": [], "cards": [], "changed": ""}
        for name in same & (row.keys() - {"ad", "version"}):
            row[name] = empty.get(name, "")
        if "link" in same:
            row["host"] = row["page"] = ""

        if "status" in same:
            row["status"] = ""
        row = self.answer(row, "to-fix.csv")
        self.plan.here.add(row["ad"])
        self.about(record, row, self.corrected_on, person=True)
        self.status(record, [row], self.today, person=True)
        before = [version[key] for key in WORDS] + [version["parts"]]
        if row["page"]:
            self._correct(version, row["page"], self.corrected_on)
            self.relinked.add((record["ad"], version["n"]))
        for name in WORDS:
            version[name] = row[name] or version[name]
        parts, problems = self.parts(row)
        have = {p["sha256"] for p in version["parts"] if p}
        holes = [i for i, part in enumerate(version["parts"]) if not part]
        if parts and len(parts) == len(holes) < len(version["parts"]):
            kept, wrong = list(version["parts"]), list(version["problems"])
            for place, part, problem in zip(holes, parts, problems):
                kept[place], wrong[place] = part, problem
            version["parts"], version["problems"] = kept, wrong
        elif len(parts) >= len(version["parts"]):
            if parts:
                version["parts"], version["problems"] = parts, problems
        elif parts and not all(p and p["sha256"] in have for p in parts):
            self.wrong.append(
                where + f"Give all {len(version['parts'])} files in card order, or only"
                " the missing ones."
            )
        if before != [version[key] for key in WORDS] + [version["parts"]]:
            version["vision"] = None  # The labels were for other words or pictures.
            for said in ("agreed", "settled", "unknown"):  # So was what a person said of them.
                version.pop(said, None)
        self.describe(record, version, row, self.corrected_on, fix=True)

    def recount(self, result, read_on, none=False):
        """Another result or another counting rule replaces the first. Never mix them."""
        settings = self.plan.settings
        before = settings.get("result")
        if result == before or not (result or none):
            return
        check(
            none
            or all(
                day["read_on"] <= read_on
                for record in self.plan.records.values()
                for day in record["days"].values()
            ),
            f"These results count {counted_as(result)}, but the file is older than what"
            f" is saved, which counts {counted_as(before)}. Export it again.",
        )
        settings["result"] = result
        if before:  # A goal belongs to the result it was set for.
            self.plan.goal = settings.pop("goal", "")
        if not result:
            settings.pop("result")
            settings.pop("attribution", None)
        for record in self.plan.records.values():
            for day in record["days"].values():
                if day["leads"] is not None or before:
                    self.plan.counted = counted_as(before)
                day.update(leads=None, qualified=None)
                for mark in ("unknown", "said", "looks"):
                    day.pop(mark, None)

    def move(self, rows, was, now):
        """The day of a file was wrong, and somebody says the right one.

        `_wrong_days` made sure that no other file has that day or one in between.
        """
        said = {}
        for row in rows:
            told = said.setdefault(row["id"], set())
            told |= {k for k, value in row.items() if value}
            told |= {"others"} if row["single"] or row["others"] else set()
        right = lambda day: now if day == was else day
        for ident, told in said.items():
            record = self.plan.records.get(self.plan.ids["ads"].get(ident))
            if not record:
                continue
            for owner in (record, *record["versions"]):
                days = owner.get("said_on", {})
                days.update({k: right(day) for k, day in days.items() if k in told})
            if "status_on" in record and record.get("status_by") != "person":
                record["status_on"] = right(record["status_on"])
            for version in record["versions"]:
                if days := _looks(version):
                    self._seen_on(version, sorted({*map(right, days)}))
                for owner in (version, version["source"]):
                    if owner.get("page_on") and not version.get("linked"):
                        owner["page_on"] = right(owner["page_on"])

    def results(self, rows, read_on, was=""):
        """`was` is the wrong day on which this same file counted as read."""
        check(
            all(r["day"] <= read_on for r in rows),
            "Some results are for days after the day they were read. Check the dates"
            " and --read-on.",
        )
        start = min((r["day"] for r in rows), default="")
        earliest = first_loaded(self.plan.records)
        for record in self.plan.records.values():
            if record["days"] and not record.get("since"):
                record["since"] = earliest
        for row in rows:
            record = self.record(row["id"])
            # The days before a file say nothing about the ads in it.
            record["since"] = min(record.get("since") or start, start)
            if not record["versions"]:
                record["versions"].append(_new_version(1, read_on))
            old = record["days"].get(row["day"], {})
            for version in record["versions"] if was else ():
                # Only the results have this ad, so its one version starts with them.
                if not version["last_seen"] and version["first_seen"] == was:
                    version["first_seen"] = read_on
            if was and old:
                old = record["days"][row["day"]] = _moved(old, row, was, read_on)
            # Each number has the day of the last file with its column. An older file
            # still counts for a column that the newer ones don't have.
            newer = {
                k for k in COUNTED if k in row and (not old or _said(old, k) <= read_on)
            }
            day = {k: row.get(k, old.get(k)) for k in (*NUMBERS, "leads", "qualified")}
            if day["clicks"] is None and day["impressions"] is not None:
                if old.get("clicks") == 0:  # A zero that was proven before stays.
                    day.update(clicks=0, zero=True)
            if day["leads"] is None and old.get("said"):
                day.update(leads=0, said=True)  # A person looked it up.
            asked = "leads" in row
            if day["leads"] is None and (asked or old.get("unknown")):
                day["unknown"] = (
                    True  # Someone asked, now or before, and got no number.
                )
            self.read.append(day)
            differs = {
                k
                for k in old and day
                if k not in ("zero", "unknown", "said") and day[k] != old[k]
            }
            if differs - newer:
                self.plan.older += 1
                than = max(_said(old, k) for k in differs - newer)
                self.plan.older_than = max(self.plan.older_than, than)
            if not newer:
                continue
            self.plan.replaced += bool(differs & newer)
            whole = not old or old["read_on"] <= read_on
            saved = dict(day) if whole else _only(newer, day, old)
            asked = asked and "leads" in newer
            video = old.get("video")
            if "video" in newer:
                video = watched(row["video"], video)
            if video:
                saved["video"] = video
            looks = {k: read_on if k in newer else _said(old, k) for k in COUNTED}
            saved["read_on"] = max(looks.values())
            if looks := {k: on for k, on in looks.items() if on != _said(saved, k)}:
                saved["looks"] = looks
            record["days"][row["day"]] = saved
            if whole:
                self.read[-1] = saved
            if saved.get("unknown") and asked:
                self.uncounted.append(saved)
            if saved["clicks"] is None and saved["impressions"] is not None:
                self.open.append(saved)
            total, open_ = self.plan.unsure.get(record["ad"], (0, False))
            self.plan.unsure[record["ad"]] = (
                total + (saved["leads"] or 0),
                open_ or bool(saved.get("unknown") and asked),
            )
        for record in self.plan.records.values():
            record["days"] = dict(sorted(record["days"].items()))
            before = [d for d, v in record["days"].items() if v.get("unknown")]
            first = min((d for d in before if d < start), default="")
            self.plan.earlier = min(
                filter(None, (self.plan.earlier, first)), default=""
            )
        self.plan.unsure = {
            ad: n for ad, (n, open_) in self.plan.unsure.items() if open_
        }

    def order(self):
        """A later version can't start before an earlier one."""
        for record in self.plan.records.values():
            dates = [v["changed"] for v in record["versions"] if v["changed"]]
            if dates != sorted(set(dates)):
                self.wrong.append(
                    f"{record['ad']}: Put its versions oldest first, and give each a"
                    " later start date than the one before it."
                )


COUNTED = (*NUMBERS, "leads", "qualified", "video")


def _said(day, key):
    """From which day a number is. Empty if no file had it yet."""
    if key in day.get("looks", {}):
        return day["looks"][key]
    none = key not in NUMBERS and day.get(key) is None
    return (
        "" if none and not (key == "leads" and day.get("unknown")) else day["read_on"]
    )


def _moved(day, row, was, now):
    """A saved day whose numbers this file gave, with the right day of that file."""
    same = lambda k: row[k] is None or row[k] == day.get(k)
    looks = {k: _said(day, k) for k in COUNTED}
    for key in COUNTED:
        if key in row and looks[key] == was and (key == "video" or same(key)):
            looks[key] = now
    day = {k: v for k, v in day.items() if k != "looks"}
    day["read_on"] = max(looks.values()) or now
    if others := {k: on for k, on in looks.items() if on != _said(day, k)}:
        day["looks"] = others
    return day


def _only(newer, day, old):
    """An older file for a day. Only what no newer file had is from it."""
    saved = {k: v for k, v in old.items() if k not in ("looks", "video")}
    if "leads" in newer:
        for mark in ("unknown", "said"):
            saved.pop(mark, None)
            if mark in day:
                saved[mark] = day[mark]
    return saved | {k: day[k] for k in newer if k != "video"}


def watched(new, old):
    """How far people watched on a day. A file that doesn't say it takes nothing away."""
    new, old = new or [None] * 5, old or [None] * 5
    found = [b if a is None else a for a, b in zip(new, old)]
    return found if set(found) != {None} else None


def first_loaded(records):
    return min((day for r in records.values() for day in r["days"]), default="")


def counted_as(result):
    return f"{result['name']} ({result['rule']})" if result else "leads"


def _questions(brand):
    return {k: v for k, v in brand["needs"].items() if k != NOT_SORTED}


def filled(records, brand):
    """Records with the answers an ad shares with its campaign, worked out each time.

    One answer in a campaign counts for its other ads. Two answers don't.
    """
    records = deepcopy(records)
    only = {
        "question": set(_questions(brand)),
        "market": set(brand["locations"]),
        "goal": set(),
    }
    for key in ANSWERS:
        given = {}
        for record in records.values():
            own = {v[key] for v in record["versions"] if v[key]}
            if record["campaign"]:
                given.setdefault(record["campaign"], set()).update(own)
        for record in records.values():
            own = {v[key] for v in record["versions"] if v[key]}
            for options in (own, given.get(record["campaign"], set()), only[key]):
                if len(options) == 1:
                    for version in record["versions"]:
                        version[key] = version[key] or next(iter(options))
                    break
    for record in records.values():
        for version in record["versions"]:
            _without_fields(version)
    return records


def _without_fields(version):
    """A field of a product catalog is no word of the ad. The saved record keeps it.

    Otherwise two ads with “{{product.name}}” would share their headline.
    """
    found = [key for key in ("headline", "text") if from_catalog(version[key])]
    for key in found:
        version[key] = EMPTY[key]
    if any(map(from_catalog, version.get("cards") or ())):
        was = card_digest(version["cards"])
        version["cards"] = ["" if from_catalog(c) else c for c in version["cards"]]
        reading = version.get("vision") or {}
        if was and reading.get("card_digest") == was:  # It saw the same headlines.
            now = card_digest(version["cards"])
            reading.pop("card_digest")
            reading.update({"card_digest": now} if now else {})
        found.append("cards")
    version["from_catalog"] = found


ANY = "?"  # Days on which an older kit read some file, without saying which one.


def _file_kind(digest, lists):
    """A list of ads and an export of results have separate observation dates."""
    return "ads" if digest in lists or digest == "?ads" else "results"


def _recover_reads(settings, records):
    """Recover dated observations even when the file that supplied them is unknown.

    An older workspace kept the last date per file. A date for a result cannot
    account for seeing the ad on that date, or vice versa. Also check workspaces
    that have already been brought forward with only part of their history.
    """
    history = settings.setdefault("read_history", {})
    lists = settings.get("listed", {})
    for digest, day in settings["read"].items():
        history.setdefault(digest, [day])
    seen = {"ads": set(), "results": set()}
    for record in records.values():
        for version in record["versions"]:
            seen["ads"].update(_looks(version))
        for day in record["days"].values():
            seen["results"].add(day["read_on"])
            seen["results"].update(filter(None, day.get("looks", {}).values()))
    for digest, dates in history.items():
        if digest == ANY:
            continue
        seen[_file_kind(digest, lists)].difference_update(dates)
    for kind, dates in seen.items():
        if dates:
            key = "?" + kind
            history[key] = sorted(dates.union(history.get(key, ())))
    return history


def _wrong_days(folder, settings, marks, said):
    """The files in the folder that came in with another day than somebody says now.

    That day only replaces the last one if no other file, and no other time that this
    file came in, has that day or one in between.
    Otherwise nobody can tell which file said what, so then nothing changes. A list of
    ads alone can be a new look with the same words. The same results next to it make it
    the same export, also after somebody copied it.
    """
    known, lists = settings["read"], settings.get("listed", {})
    history = settings["read_history"]
    ours = {name: folder.digests[name] for name in said if folder.digests.get(name)}
    untouched = all(
        marks.get(digest) == folder.marks.get(name, "") for name, digest in ours.items()
    )
    if not untouched and not folder.results:
        return {}
    wrong, latest = {}, max((known[digest] for digest in ours.values()), default="")
    for name, digest in ours.items():
        if known[digest] < min(latest, said[name]):
            continue  # It came in before the other one, so the day isn't about it.
        first, last = sorted((known[digest], said[name]))
        others = (
            day
            for other, days in history.items()
            if other == ANY or _file_kind(other, lists) == name
            for day in days
            # Its own day that is wrong, or that is right already, hides nothing.
            if other != digest or day not in (known[digest], said[name])
        )
        check(
            first == last or not any(first <= day <= last for day in others),
            f"{name}.csv counts as read on {known[digest]}. You loaded other files for"
            f" the days from {first} to {last} too, so the kit can’t tell which file said"
            " what. Nothing was changed. If a day is wrong, export these days again"
            " today, and load that without --read-on.",
        )
        if first != last:
            wrong[name] = known[digest]
    return wrong


def _timezone(planned, folder, requested):
    """Keep day boundaries fixed. Only an implicit UTC default may be corrected."""
    from .run_calendar import reporting_zone

    settings = planned.settings
    previous = reporting_zone(settings.get("timezone", "UTC"))
    zone = previous if requested is None else reporting_zone(requested)
    if previous != zone and first_loaded(planned.records):
        # Require the original, complete results export. A new or partial file may
        # contain days from a different account timezone and must not redate history.
        rows = {(planned.ids["ads"].get(r["id"]), r["day"]) for r in folder.results}
        dates = {
            (name, key)
            for name, record in planned.records.items()
            for key in record["days"]
        }
        check(
            previous == "UTC"
            and settings.get("timezone_inferred") is True
            and folder.digests.get("results") in settings.get("read", {})
            and dates == rows,
            "The reporting timezone differs from saved results. Use the original timezone or a separate workspace.",
        )
        planned.corrected_timezone = True
    if requested is not None:
        settings.pop("timezone_inferred", None)
    elif "timezone" not in settings:
        settings["timezone_inferred"] = True
    settings["timezone"] = zone


def plan(
    store,
    folder,
    brand,
    *,
    today,
    read_on=None,
    permission=False,
    zeros=False,
    currency=None,
    timezone=None,
    attribution=None,
    none=False,
    same=None,
    said=False,
):
    """`none` means that the person wants no leads or purchases counted.

    `said` means that they named the day of these files, so it isn't only when they came.

    `same` is what they said of pictures that look different: yes, no or some names.
    """
    work = _Planner(store, brand, today)
    planned, settings = work.plan, work.plan.settings
    _timezone(planned, folder, timezone)
    each = read_on if isinstance(read_on, dict) else {}
    read_on = None if each else read_on
    try:
        good = not read_on or date.fromisoformat(read_on).isoformat() == read_on
    except ValueError:
        good = False
    check(good, "The day in --read-on should look like 2026-10-31.")
    check(not read_on or read_on <= today, "The day in --read-on is later than today.")
    work.corrected_on = read_on or today
    # A file that was here before is as old as it was then, however often it's used.
    known, seen = settings.setdefault("read", {}), {}
    history = _recover_reads(settings, planned.records)
    marks = settings.pop("marks", {})
    fresh = said and any(digest not in known for digest in folder.digests.values())
    wrong = _wrong_days(folder, settings, marks, each) if said and not fresh else {}
    for name in ("ads", "results"):
        digest = folder.digests.get(name)
        seen[name] = read_on or each.get(name) or known.get(digest, today)
        untouched = marks.get(digest) == folder.marks.get(name, "")
        if name in each and name not in wrong and untouched:
            # Nobody touched it since it came in, so load-ads knows no other day. A day
            # that somebody says is about the new file next to it.
            if said and seen[name] < known[digest]:
                planned.stays[f"{name}.csv"] = known[digest]
            seen[name] = known[digest]
        if name == "ads" and digest in known and not read_on and not each:
            work.again = True
        if name == "ads" and digest:
            # A dated, newly supplied ad list is a fresh status observation,
            # even when its bytes match an earlier export. Updating results
            # beside an untouched list cannot refresh that status.
            listed_on = settings.setdefault("listed", {})
            previous = listed_on.get(digest, known.get(digest, seen[name]))
            observed = bool(each or read_on) and not untouched
            if name in wrong:
                listed_on[digest] = seen[name]
            elif observed:
                listed_on[digest] = max(previous, seen[name])
            else:
                listed_on[digest] = previous
            work.status_on = min(listed_on[digest], seen[name])
            work.day_only = bool(read_on)
            if work.status_on < seen[name]:
                planned.status_from = work.status_on
        if digest:  # An earlier day that somebody adds doesn't hide the later one.
            days = {*history.get(digest, ())} - {wrong.get(name)}
            history[digest] = sorted(days | {seen[name]})
            known[digest] = history[digest][-1]
    planned.read_on = seen["results"]
    if work.again and seen["ads"] < seen["results"]:
        planned.words_from = seen["ads"]
    code = folder.currency or currency or settings.get("currency")
    if folder.results:
        check(
            code and re.fullmatch("[A-Z]{3}", code),
            "Which currency is the spend in? Add it, such as --currency USD.",
        )
        check(
            code == settings.get("currency", code) and code == (currency or code),
            f"These results are in {code}, but"
            f" {settings.get('currency') or currency} was used before. Keep each"
            " currency in its own workspace.",
        )
        settings["currency"] = code
    named = settings.get("result")
    check(
        folder.result or not folder.leads or not named,
        "results.csv has leads, but not which ones. The saved results are"
        f" {counted_as(named)}. If these are the same, call the column Results"
        f" ({named and named['name']}, {named and named['rule']}).",
    )
    work.recount(folder.result, seen["results"], none and not folder.leads)
    if folder.result and not attribution:
        rule = re.sub(r"[^a-z0-9]+", "-", folder.result["rule"].lower()).strip("-")
        attribution = f"counted-{rule}".strip("-")
    settings["attribution"] = attribution or settings.get(
        "attribution", "ads-manager-setting"
    )
    # Corrections first. A corrected ads.csv then matches the corrected version.
    for row in folder.fixes:
        work.fix(row)
    history = {}
    for row in folder.ads:
        history.setdefault(row["id"], []).append(work.answer(row, "ads.csv"))
    if "ads" in wrong:
        work.move(folder.ads, wrong["ads"], seen["ads"])
    for rows in history.values():
        work.ad(rows, seen["ads"])
    work.results(folder.results, seen["results"], wrong.get("results", ""))
    planned.moved = {f"{name}.csv": (was, seen[name]) for name, was in wrong.items()}
    work.order()
    stop(work.wrong)
    for record in planned.records.values():
        if record["campaign"]:
            campaign = work.short("campaigns", record["campaign"], record["campaign"])
            if record["adset"]:
                work.short("adsets", record["adset"], f"{campaign}|{record['adset']}")
    check(
        sum(len(r["versions"]) for r in planned.records.values()) <= LIMIT,
        f"A workspace holds up to {LIMIT} ad versions. Split these ads over more"
        " workspaces.",
    )
    text = _dump([planned.ids, planned.settings, planned.records])
    # The code stands for what the person looked at. Their two answers come after it.
    planned.code = hashlib.sha256(text.encode()).hexdigest()[:16]
    # Only the last input of each kind can still be untouched. Copies of a
    # previous export can preserve its original timestamp as well as its bytes.
    lists = settings.get("listed", {})
    settings["marks"] = {
        digest: mark
        for digest, mark in marks.items()
        if _file_kind(digest, lists) not in folder.digests
    } | {digest: folder.marks[name] for name, digest in folder.digests.items()}
    for name in planned.here if permission else ():
        for version in planned.records[name]["versions"]:
            version["permission"] = version["permission"] or "documented"
    for day in work.open if zeros else ():
        day.update(clicks=0, zero=True)
    for day in work.uncounted if zeros else ():
        day.update(leads=0, said=True)
        day.pop("unknown")
        planned.unsure = {}
    days = [row["day"] for row in folder.results]
    planned.totals = _file_totals(days, work.read, folder.leads)
    planned.apart = _same_idea(planned.records, same)
    return planned


SUMMED = dict(clicks="outbound_clicks", leads="results")


def _file_totals(days, rows, leads=False):
    """What the file adds up to, with the zeros a person confirmed.

    A sum of nothing but empty cells is unknown, not 0. So is one of zeros next to empty
    cells, because those can hide some. That holds for every column.
    """
    if not rows:
        return {}
    keys, found, empty = (*NUMBERS, *(["leads"] if leads else [])), {}, {}
    for key in keys:
        there = [Decimal(row[key]) for row in rows if row[key] is not None]
        whole, name = sum(there), SUMMED.get(key, key)
        empty[name] = len(rows) - len(there)
        if empty[name] and not whole:
            found[name] = None
        else:
            found[name] = format(whole, "f") if key == "spend" else int(whole)
    return dict(
        first_day=min(days),
        last_day=max(days),
        rows=len(rows),
        **found,
        empty_cells=sum(empty.values()),
        **{f"unknown_{name}": count for name, count in empty.items() if count},
    )


# Building what the kit's other pages read


def could_run(versions, day):
    """The versions that may have run that day: one if it's sure, more around a change.

    None of them stands for a day before the first one the kit knows.
    """
    if versions[0]["changed"] and day <= versions[0]["changed"]:
        return []
    found = [versions[0]]
    for before, after in zip(versions, versions[1:]):
        # Without a date, it changed on one of the days between two looks at it.
        first, last = after["changed"], after["changed"]
        if not last:
            first = before["last_seen"] or before["changed"] or ""
            last = after["first_seen"]
            if first > last:
                # Before 1.6.1, an older file could end up behind a newer one. Then
                # nobody knows which one ran, until a file shows this one again.
                now = after["last_seen"] or ""
                first, last = last, now if now > first else "9999"
        if day < first:
            break
        sure = day > last and (len(found) == 1 or not after["changed"])
        found = [after] if sure else [*found, after]
    return found


def owner(versions, day):
    """Which version ran that day. None for the day of a change, or if nobody knows."""
    found = could_run(versions, day)
    return found[0] if len(found) == 1 else None


# Meta gives one total for these, and nobody can tell what people saw.
UNSURE = {"mixed", "placed"}


def unsure(version):
    """Why this ad can't be compared, or None: a mix, or two different pictures."""
    if version["format"] in UNSURE:
        return version["format"]
    apart = any(not _told(version, other) for other in _different(version))
    return "apart" if apart else None


def _different(version):
    return [other for other in version.get("others", []) if other["same"] is False]


def other_places(version):
    """The saved pictures of other placements that are, or may be, another picture."""
    return [
        other["part"]
        for other in version.get("others", [])
        if other["same"] is not True and other["part"] and version["permission"] == "documented"
    ]


def _told(version, other):
    """What a person said about these two pictures. Nothing if one has changed."""
    first = next((p for p in version["parts"] if p), None)
    pair = other["part"] and first and [other["part"]["sha256"], first["sha256"]]
    return other.get("told") if pair and other["beside"] == pair else None


def confirmed(version):
    """If a person said that pictures that look different are one ad idea."""
    found = _different(version)
    return bool(found) and not unsure(version)


def _open(version):
    """The pictures a person can answer for. Not other words, a mix or a video."""
    found = _different(version)
    pictures = [*version["parts"], *(other["part"] for other in found)]
    if version["format"] in UNSURE or not all(
        part and part["media"] == "image" for part in pictures
    ):
        return []
    return found


def _same_idea(records, answer):
    """Keep one answer for all ads, or a yes for the ads someone names."""
    ads = {
        name: [(v, _open(v)) for v in record["versions"] if _open(v)]
        for name, record in records.items()
    }
    waiting = lambda name: any(
        _told(version, other) is None for version, found in ads[name] for other in found
    )
    ask = [name for name in ads if waiting(name)]
    titles = [record["name"].casefold() for record in records.values()]
    called = {
        name: title
        if (title := record["name"]) and titles.count(title.casefold()) == 1
        else " ".join(filter(None, [title, f"({name})" if title else name]))
        for name, record in records.items()
    }
    if not answer:
        return [called[name] for name in ask]
    first = answer[0].casefold() if len(answer) == 1 else ""
    yes, no = [], ask
    if first == "yes":
        yes, no = ask or [name for name in ads if ads[name]], []
    elif first != "no":
        for said in answer:
            key = " ".join(said.split()).casefold()
            match = (
                [key]
                if key in records
                else [
                    name
                    for name, record in records.items()
                    if key in (record["name"].casefold(), called[name].casefold())
                ]
            )
            check(match, f"There is no ad called {said}.")
            check(
                len(match) == 1,
                f"More than one ad is called {said}. Use its short name:"
                f" {', '.join(match[:10])}.",
            )
            check(
                ads[match[0]],
                f"{said} isn’t left out for a picture that looks different, so there"
                " is nothing to confirm.",
            )
            yes += match
    for name in {*yes, *no}:
        for version, found in ads[name]:
            for other in found:
                first = version["parts"][0]["sha256"]
                other.update(told=name in yes, beside=[other["part"]["sha256"], first])
    return []


def _format(version):
    if version["format"]:
        return version["format"]
    parts = version["parts"]
    if len(parts) > 1:
        return "carousel"
    names = version.get("source", {}).get("names") or []
    if parts == [None] and names and names[0].lower().endswith((".mp4", ".mov")):
        return "video"  # Its file is there, but nothing here can read it.
    return "video" if parts and parts[0] and parts[0]["media"] == "video" else "static"


def _picture_gap(version, kind):
    parts, problems = version["parts"], version["problems"]
    thing = "video" if kind == "video" else "picture"
    if not parts:
        return f"Add the {thing}."
    for place, (part, problem) in enumerate(zip(parts, problems), 1):
        which = f"for card {place}" if len(parts) > 1 else ""
        if problem:
            return f"The {thing} {which} {problem}".replace("  ", " ")
        if not part:
            return f"Add the {thing} {which}".strip() + "."
    if kind == "carousel" and len(parts) < 2:
        return "Add the other cards."
    fits = {
        "static": len(parts) == 1 and parts[0]["media"] == "image",
        "video": len(parts) == 1 and parts[0]["media"] == "video",
    }
    if not fits.get(kind, True):
        return "The format doesn’t fit the files. Correct one of them."
    return None


def gaps(version, brand, *, first=True):
    """What is missing, as the column to fill and a sentence for a person."""
    kind, found = _format(version), []
    if unsure(version):  # Only what its spend needs to count.
        if version["goal"] not in GOALS:
            found.append(("Goal", f"Pick the goal: {listed(GOALS, 'or')}."))
        return found
    picture = _picture_gap(version, kind)
    if picture:
        found.append(("Files", picture))
    for key, title in WORDS.items():
        if not version[key]:
            none = "" if key in ("headline", "text") else ", or write none"
            found.append((title, f"Add the {title.lower()}{none}."))
    choices = {
        "question": _questions(brand),
        "market": brand["locations"],
        "goal": GOALS,
    }
    if not choices["question"]:
        choices.pop("question")  # Nobody wrote the questions yet. That can wait.
    elif NOT_SORTED in brand["needs"] and not version["question"]:
        choices.pop("question")
    names = {"question": "customer question", "market": "market", "goal": "goal"}
    for key, title in ANSWERS.items():
        if key in choices and version[key] not in choices[key]:
            found.append(
                (title, f"Pick the {names[key]}: {listed(choices[key], 'or')}.")
            )
    if not version["permission"]:
        found.append(("Permission", "Say if you may use the picture: yes or no."))
    if not first and not version["changed"]:
        found.append(
            ("Version start date", "Add the day this version started, if you know it.")
        )
    return found


def _layout(version, brand):
    """The chosen layout, or the one closest to the first picture's shape."""
    if version["layout"] in brand["placements"]:
        return version["layout"]
    part = version["parts"][0]
    shape = part["width"] / part["height"]
    return min(
        brand["placements"],
        key=lambda name: abs(
            brand["placements"][name]["width"] / brand["placements"][name]["height"]
            - shape
        ),
    )


def revision(record, version):
    return record["ad"] + (f"-v{version['n']}" if version["n"] > 1 else "")


def _ms(version):
    """How long the video is. Nothing for a picture, or a video that isn't here."""
    film = version["parts"] and _format(version) == "video" and version["parts"][0]
    return film["duration_ms"] if film else None


def _unit(record, version, brand, status, last):
    market = version["market"]
    return dict(
        concept_id=record["ad"],
        execution_id=record["ad"],
        revision_id=revision(record, version),
        location_id=market,
        parent_revision_id=None,
        experiment="none",
        status=status,
        last_delivery=last,
        intent=dict(
            need=version["question"] or NOT_SORTED,
            objective=version["goal"],
            hypothesis=ORIGIN,
        ),
        placement=_layout(version, brand),
        format=_format(version),
        completeness="full",
        copy=dict(
            primary=version["text"],
            headline=version["headline"],
            **({"cards": version["cards"]} if any(version.get("cards", ())) else {}),
            cta=version["button"],
            host=brand["locations"][market]["host"]
            if version["host"] == "none"
            else version["host"],
            claim_refs=[],
        ),
        checks=dict(
            rights=version["permission"] or "unknown",
            mark=None,
            claim_review="needs_review",
        ),
        parts=[
            dict(
                part=n,
                asset_id="file-" + p["sha256"],
                regions=[],
                **{k: p[k] for k in ("media", "sha256", "dhash64")},
                **{k: p[k] for k in ("width", "height", "duration_ms")},
            )
            for n, p in enumerate(version["parts"], 1)
        ],
        vision=version["vision"],
        vectors=dict(visual=None, message=None, joint=None),
    )


def _last_look(record):
    """The last day of a file with this ad's words, or nothing if there was none."""
    return max(
        (version["last_seen"] or "" for version in record["versions"]), default=""
    )


def status_day(record):
    """The day the kit learned if an ad runs. 1.6.0 didn't save it."""
    if "status_on" in record:
        return record["status_on"]
    return _last_look(record) if record["running"] is not None else ""


def _status(record, version, days, today, brand):
    if not days:
        return "draft"
    if record["running"] and version is record["versions"][-1]:
        return "active"
    age = (date.fromisoformat(today) - date.fromisoformat(days[-1])).days
    return "recent" if age < brand["policy"]["recent_days"] else "archived"


def _spend(days):
    return sum((Decimal(d["spend"] or 0) for d in days), Decimal(0))


def _outcome(days):
    """How many results, on how many days, and what those days cost."""
    known = [d for d in days if d["leads"] is not None]
    unknown = sum(bool(d.get("unknown")) for d in days)
    many = sum(d["leads"] for d in known)
    # A day without a number can hide a zero. The other days would look too cheap.
    fair = many and not unknown and all(d["spend"] is not None for d in known)
    each = format(_spend(known) / many, "f") if fair else None
    return dict(count=many, known=len(known), unknown=unknown, each=each)


def built(state, brand, today, *, taxonomy=None):
    """Everything the gallery, the labels and the board need, from the saved ads."""
    ads, units, rows, left_out = [], [], [], dict(spend=Decimal(0), blank=0)
    records = filled(state.records, brand)
    earliest = first_loaded(records)
    cutoff = max(
        (d["read_on"] for r in state.records.values() for d in r["days"].values()),
        default=None,
    )
    for record in records.values():
        for version in record["versions"]:
            reading = version.get("vision")
            if reading and reading.get("card_digest") != card_digest(version.get("cards")):
                # A legacy reading never received these headlines. Preserve it on disk.
                version["vision"] = None
            if (
                taxonomy
                and (version["vision"] or {}).get("taxonomy_version", taxonomy)
                != taxonomy
            ):
                version["vision"] = None  # Labels from an earlier list of choices.
        days = record["days"]
        empty = [d for d, v in days.items() if any(v[k] is None for k in NUMBERS)]
        gone = {k: [d for d, v in days.items() if v[k] is None] for k in NUMBERS}
        could = {day: could_run(record["versions"], day) for day in days}
        owned = {
            day: some[0] if len(some) == 1 else None for day, some in could.items()
        }
        versions = []
        for version in record["versions"]:
            mine = [day for day, who in owned.items() if who is version]
            unit = None
            found = gaps(version, brand, first=version is record["versions"][0])
            mixed = unsure(version)
            ready = not mixed and all(title in SOFT for title, _ in found)
            if ready:
                status = _status(record, version, mine, today, brand)
                last = mine[-1] if mine else None
                unit = _unit(record, version, brand, status, last)
                units.append(unit)
            versions.append(
                dict(
                    version,
                    name=revision(record, version),
                    format=_format(version),
                    gaps=found,
                    mixed=mixed,
                    ready=ready,
                    on=mine,
                    # The days when this one or another one ran.
                    maybe=[
                        day
                        for day, some in could.items()
                        if some[1:] and any(one is version for one in some)
                    ],
                    ms=_ms(version),
                    days=len(mine),
                    sums=sums(days[day] for day in mine),
                    labels=unit
                    and labels(
                        unit,
                        brand["policy"]["minimum_confidence"],
                        version.get("agreed"),
                        version.get("settled"),
                        version.get("unknown"),
                    ),
                )
            )
        ready = {v["n"] for v in versions if v["ready"]}
        latest = versions[-1]
        group = {}
        if record["campaign"]:
            group["campaign_id"] = state.ids["campaigns"][record["campaign"]]
            if record["adset"]:
                key = f"{group['campaign_id']}|{record['adset']}"
                group["adset_id"] = state.ids["adsets"][key]
        for day, value in days.items():
            who = owned[day]
            counted = who and who["n"] in ready
            goal = who["goal"] if counted else latest["goal"]
            if empty or goal not in GOALS:
                continue
            rows.append(
                dict(
                    workspace_id=brand["workspace_id"],
                    platform="meta",
                    account_ref="meta-account",
                    usage_id=revision(record, who)
                    if counted
                    else record["ad"] + "-other",
                    day=day,
                    revision_id=revision(record, who) if counted else "",
                    currency=state.settings["currency"],
                    objective=goal,
                    attribution=state.settings["attribution"],
                    data_through=cutoff,
                    spend=value["spend"],
                    impressions=value["impressions"],
                    outbound_clicks=value["clicks"],
                    inquiries=value["leads"],
                    qualified_inquiries=value["qualified"],
                    timezone=state.settings["timezone"],
                    **group,
                )
            )
        lacking = bool(empty) or not (
            latest["goal"] in GOALS if latest["mixed"] else latest["ready"]
        )
        if lacking:
            left_out["spend"] += _spend(days.values())
            left_out["blank"] += sum(day["spend"] is None for day in days.values())
        ads.append(
            dict(
                ad=record["ad"],
                name=record["name"],
                campaign=record["campaign"],
                running=record["running"],
                status_on=status_day(record),
                kind=latest["format"],
                goal=latest["goal"] if latest["goal"] in GOALS else "",
                ms=latest["ms"],
                daily=days,
                began=began(
                    days, record.get("since") or earliest, record.get("created", "")
                ),
                versions=versions,
                ready=latest["ready"],
                mixed=latest["mixed"],
                labelled=bool(latest["vision"]),
                sorted=bool(IDEAS & (latest["vision"] or {}).get("axes", {}).keys()),
                lacking=lacking,
                compare=latest["ready"] and not empty,
                counted=not empty and latest["goal"] in GOALS,
                results=dict(
                    days=len(days),
                    spend=format(_spend(days.values()), "f"),
                    empty=empty,
                    gone={k: some for k, some in gone.items() if some},
                    outcome=_outcome(days.values()),
                    unassigned=sum(who is None for who in owned.values()),
                    changing=sum(
                        (date.fromisoformat(v["read_on"]) - date.fromisoformat(d)).days
                        < SETTLED
                        for d, v in days.items()
                    ),
                    first=next(iter(days), None),
                    last=next(reversed(days), None),
                ),
            )
        )
    batch = units and dict(
        schema_version="1.0",
        workspace_id=brand["workspace_id"],
        brand_version=brand["version"],
        as_of=now(),
        inventory=dict(captured_at=None, complete=False, scope_verified=False),
        overlaps=[],
        units=units,
    )
    return Built(ads, batch or None, _delivery(rows), left_out)


def _delivery(rows):
    if not rows:
        return None
    out = io.StringIO(newline="")
    names = [*sorted(COLUMNS), *GROUP_FIELDS, "timezone"]
    writer = csv.DictWriter(out, names, restval="", lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return out.getvalue()
