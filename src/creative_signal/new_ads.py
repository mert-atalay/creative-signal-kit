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
    labels,
    naming,
    near,
    same_words,
    sums,
    tokens,
    total,
    variety,
)
from .ad_status import of as status
from .ad_status import quick_look, rule
from .ad_store import Store, _dump, _format, _inspect, _unit
from .contracts import NOT_SORTED, read
from .intake import now
from .learning import write_current
from .problems import listed
from .review import check
from .shapes import one_shape, opened, other_size, same_design

SCHEMA = "creative-signal/new-ad-v1"
WHY = "A new ad that someone checked before it went live."
# The labels an answer needs. A reason to care, then how the ad looks.
QUESTION = MESSAGE[0]
REASON = (*MESSAGE, "angle")
LOOK = ("asset_type", "visual_format")
FIELDS = {*REASON, *LOOK, "messaging_theme", "hook_tactic"}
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
    "message": (
        "New message, same look",
        "",
        "That’s a good next step if this look already works for you. A new look would"
        " stand out more.",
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
    "open": ("One step left", "off", ""),
    "unclear": ("Not clear yet", "off", ""),
}
UNDECIDED = ("open", "unclear")
NOTE = (
    "This compares your own ads. It isn’t a score from Meta, and nobody can promise how"
    " Meta will show an ad."
)
LOOKS = {
    "same": "Nearly the same picture",
    "size": "The picture looks alike, in another size",
    "alike": "The design looks alike",
    "kind": "The same kind of picture",
    "other": "Another picture",
}
ALIKE_LOOKS = ("same", "size", "alike")
SAYS = {"same": "The same message", "new": "Another message"}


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
    """The new picture next to the ones that ran. Each file is opened once at most."""

    def __init__(self, drafts, store, new):
        self.store, self.part = store, new["parts"][0]
        self.new = None
        self.path = drafts.media / self.part["file"]
        self.seen = {}

    def _against(self, part):
        if part["sha256"] == self.part["sha256"]:
            return "same"
        if "video" in (part["media"], self.part["media"]):
            return None  # Of a video, the kit only knows the file.
        if part["sha256"] not in self.seen:
            self.new = self.new or opened(self.path)
            other = opened(self.store.media / part["file"])
            if one_shape(_shape(self.part), _shape(part)):
                close = near(self.part["dhash64"], part["dhash64"])
                kind = same_design(self.new, other, close)
            else:
                kind = {True: "size", None: "perhaps", False: "other"}[
                    other_size(self.new, other)
                ]
            self.seen[part["sha256"]] = kind
        return self.seen[part["sha256"]]

    def look(self, version):
        """same, size (alike in another shape), alike (one design), perhaps or other."""
        others = [o["part"] for o in version.get("others", []) if o["part"]]
        cards = [part for part in version["parts"] if part]
        mine = _shape(self.part)
        code = lambda part: part.get("dhash64") or part["sha256"]
        # Of a carousel, people see the first card. A copy can be any of them.
        shown = cards[:1] + others
        shown += [p for p in cards[1:] if near(code(self.part), code(p))]
        # A picture in the same shape gives the clearer answer.
        alike = [p for p in shown if one_shape(mine, _shape(p))]
        found = {self._against(part) for part in alike or shown[:1]}
        kinds = ("same", "alike", "size", "perhaps", "other")
        return next((kind for kind in kinds if kind in found), None)


def _values(found):
    """The labels that count."""
    return {k: v["value"] for k, v in (found or {}).items() if v["state"] == "sure"}


def _says(mine, theirs, same_words):
    """If two ads say the same: their words, or who gets which answer and why."""
    if same_words:
        return "same"
    if any(QUESTION not in side for side in (mine, theirs)):
        return None  # Many ads don't show who they're for, so that isn't needed.
    # A label nobody is sure of can't make a message new.
    same = lambda axis: mine.get(axis) in (None, theirs.get(axis)) or axis not in theirs
    return "same" if all(map(same, REASON)) else "new"


def _kind(new, mine, version, theirs):
    """If they are made the same way. Unsure labels can't make a look new."""
    if new["format"] != version["format"]:
        return False
    return all(mine.get(a, theirs.get(a)) == theirs.get(a, mine.get(a)) for a in LOOK)


def compare(drafts, store, new, ads, found):
    """The answer, what it is based on, and the ads that come closest."""
    mine, said, rows = _values(found), tokens(new["headline"], new["text"]), {}
    pictures = _Pictures(drafts, store, new)
    clear = 0
    for ad in ads:
        for version in ad["versions"]:
            theirs = _values(version["labels"])
            alike = same_words(said, tokens(version["headline"], version["text"]))
            row = dict(
                ad=version["name"],
                looks=pictures.look(version),
                says=_says(mine, theirs, alike and not version["mixed"]),
                words=alike,
                kind=bool(found) and _kind(new, mine, version, theirs),
                same=[a for a in REASON if a in mine and mine[a] == theirs.get(a)],
                spend=str(version["sums"]["spend"]),
            )
            rank = {"same": 4, "size": 2, "alike": 2}.get(row["looks"], 0)
            rank += 3 * (row["says"] == "same")
            row["rank"] = [rank, row["kind"], len(row["same"]), float(row["spend"])]
            if ad["ad"] not in rows or row["rank"] > rows[ad["ad"]]["rank"]:
                rows[ad["ad"]] = row
        clear += QUESTION in _values(ad["versions"][-1]["labels"])
    ranked = sorted(rows.values(), key=lambda row: row["rank"], reverse=True)
    says = [row for row in ranked if row["says"] == "same"]
    looks = [r for r in ranked if r["looks"] in ALIKE_LOOKS]
    copies = [r for r in says if r["looks"] == "same"]
    copies += [r for r in says if r["looks"] == "size" and r["words"]]
    # Only with half of the ads clear can the kit say that no ad says this.
    ready = QUESTION in mine and clear * 2 >= len(ads)
    if copies:
        key, close = "copy", copies
    elif not found or not (says or ready):
        # A label that waits for a person is one more step. No label at all isn't.
        waits = not found or found.get(QUESTION, {}).get("state") == "check"
        key, close = "open" if waits else "unclear", looks or says
    elif says:
        again = [r for r in says if r["looks"] in ALIKE_LOOKS or r["kind"]]
        key, close = ("another", again) if again else ("look", says)
        if looks and not again:
            key, close = "mix", [looks[0], says[0]]
    else:
        key, close = ("message", looks) if looks else ("new", [])
    if key != "mix":
        close = [*close, *(r for r in says + looks if r not in close)]
    kept, names = [], set()
    for row in close:
        if row["ad"] not in names:
            names.add(row["ad"])
            kept.append({k: v for k, v in row.items() if k not in ("rank", "spend")})
    return dict(
        key=key,
        on=now()[:10],
        ads=len(ads),
        clear=clear,
        closest=kept[:CLOSEST],
        perhaps=next((r["ad"] for r in ranked if r["looks"] == "perhaps"), None),
        more=max(0, len(kept) - CLOSEST),
        used=[a for a in REASON if a in mine],
        open_=[a for a in MESSAGE if a not in mine] if found else None,
        video=new["parts"][0]["media"] == "video",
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
        self.rule = rule(self.ads, self.settings, quick_look(days))

    def look(self, new):
        """Compare it with the ads that are here now, and keep the answer."""
        found = _labels(new, self.brand, self.tax)
        new["result"] = compare(self.drafts, self.store, new, self.ads, found)
        others = [
            self._as_ad(one) for one in self.drafts.saved() if one["id"] != new["id"]
        ]
        twin = compare(self.drafts, self.drafts, new, others, found)
        if twin["key"] in ("copy", "another"):
            new["result"]["twin"] = [twin["key"], twin["closest"][0]["ad"]]
        self.drafts.write(new)
        return new

    def _as_ad(self, new):
        """Another new ad, in the form of one that ran."""
        found = _labels(new, self.brand, self.tax)
        version = dict(new, name=new["id"], mixed=False, labels=found, sums=sums([]))
        return dict(ad=new["id"], versions=[version])

    def titles(self):
        from .ads_data import plain_name

        return {
            version["name"]: plain_name(ad["name"]) or version["headline"] or ad["ad"]
            for ad in self.ads
            for version in ad["versions"]
        }

    def named(self, axis, value):
        return naming(axis, value, self.brand, self.guide)[0]


def because(result, titles):
    """What the answer is based on, in one or two sentences."""
    called = lambda row: f"“{titles.get(row['ad'], row['ad'])}”"
    close, key = result["closest"], result["key"]
    look = next((r for r in close if r["looks"] in ALIKE_LOOKS), None)
    says = next((r for r in close if r["says"] == "same"), None)
    if not look:
        picture = "No ad has nearly the same picture."
        if result["video"]:
            picture = "No ad uses this video file."
    elif look["looks"] == "same":
        picture = f"The picture is nearly the same as in {called(look)}."
    elif look["looks"] == "size":
        picture = f"The picture looks like {called(look)} in another size."
    else:
        picture = f"The design looks like {called(look)}, with another picture."
    message = ""
    if says:
        same = says is look
        message = (
            "It also says the same." if same else f"It says the same as {called(says)}."
        )
        if says["words"]:
            where = "there too" if same else f"as in {called(says)}"
            message = f"The words are nearly the same {where}."
    elif key in ("message", "new"):
        whom = " for these people" if MESSAGE[1] in result["used"] else ""
        why = " for this reason" if "angle" in result["used"] else ""
        message = f"No ad answers this question{whom}{why}."
        if result["clear"] < result["ads"]:  # Nobody can say it for the others.
            message = f"No ad with a clear question answers this one{whom}{why}."
    if key == "another" and not look:
        picture = "The picture is another one, but it’s the same kind of ad."
    if key == "look":
        picture = "No ad with this message looks like it."
    if key == "open" and result["open_"]:
        message = "It isn’t sure yet which question the ad answers."
    if key == "unclear":
        message = "The ad doesn’t clearly show which question it answers."
        if QUESTION in result["used"]:
            message = (
                f"Only {result['clear']} of {result['ads']} loaded ads clearly show which"
                " question they answer. So the kit can’t tell if this message is new."
            )
    return " ".join(filter(None, (picture, message)))


def notes(new, result, brand, titles):
    rows = []
    if perhaps := result["perhaps"]:
        rows.append(
            f"“{titles.get(perhaps, perhaps)}” may have the same picture in another size."
            " Look at both."
        )
    unclear = result["ads"] - result["clear"]
    if unclear and result["clear"] and result["key"] != "copy":
        which = "ads don’t clearly show which question they answer"
        if unclear == 1:
            which = "ad doesn’t clearly show which question it answers"
        rows.append(
            f"{unclear} {which}, so the kit compared only the words and the picture"
            " there."
        )
    if result["open_"] == [MESSAGE[1]] and result["key"] not in ("copy", "unclear"):
        rows.append(
            "The ad doesn’t clearly show who it speaks to, so the kit compared without"
            " that."
        )
    if twin := result.get("twin"):
        how = "almost the same as" if twin[0] == "copy" else "the same idea as"
        rows.append(f"This one is {how} {twin[1]}, another new ad of yours.")
    if result["video"]:
        rows.append(
            "The kit only knows the same video file. If two videos look alike, the"
            " labels have to show it."
        )
    text = " ".join((new["headline"], new["text"])).casefold()
    rows += [
        f"The brand doesn’t use “{term}”."
        for term in brand["forbidden_terms"]
        if term.casefold() in text
    ]
    return rows


def _close(desk, result, titles):
    """The closest ads with what they share and how they did."""
    versions = {v["name"]: v for ad in desk.ads for v in ad["versions"]}
    rows = []
    for row in result["closest"]:
        if not (version := versions.get(row["ad"])):
            continue
        looks = row["looks"] if row["looks"] in LOOKS else "other"
        if looks == "other" and row["kind"]:
            looks = "kind"
        numbers = total([version["sums"]])
        stands = status(numbers, desk.rule)
        rows.append(
            dict(
                ad=row["ad"],
                title=titles[row["ad"]],
                looks=LOOKS[looks],
                says=SAYS.get(row["says"], "Not compared"),
                spend=numbers["spend"],
                results=numbers["results"],
                each=numbers["each"],
                status=stands,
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


def _how_sure(brand):
    from .assistant_labels import how_sure

    return how_sure(brand)


def _job(desk, new):
    from .assistant_labels import job

    media = [desk.drafts.media / part["file"] for part in new["parts"]]
    batch = _batch(new, desk.brand)
    options = dict(replace=True, imported=True, fields=FIELDS)
    made = job(desk.brand, desk.tax, batch, media, **options)
    kept = ("to_label", "choices", "names", "sources", "proof", "guide", "write")
    return {key: made[key] for key in kept}


def _then(desk, new, result):
    """The one next step, and what the assistant needs for it."""
    ident, more = new["id"], {}
    lacking = [
        name
        for key, name in (("headline", "headline"), ("text", "post text"))
        if not new[key]
    ]
    if result["key"] not in UNDECIDED:
        text = (
            "Show the person the page Check a new ad in My ads, and tell them the answer"
            " in one or two sentences. When they change the ad, run "
            + desk.command(f"check-ad {ident} FILE")
            + "."
        )
    elif lacking:
        text = (
            f"Ask for the {listed(lacking)}. If there isn’t one, write the word none."
            " Then run "
            + desk.command(f'check-ad {ident} --headline "…" --text "…"')
            + "."
        )
    elif not result["clear"]:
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
            f" file in the shape under write. {_how_sure(desk.brand)} Then run "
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


def report(desk, new):
    result, titles = new["result"], desk.titles()
    from .pages import shown as place

    name, _, means = ANSWERS[result["key"]]
    then, close = _then(desk, new, result), _close(desk, result, titles)
    if "to_label" in then:  # How an ad did could sway whoever labels this one.
        only = ("ad", "title", "looks", "says")
        close = [{key: row[key] for key in only} for row in close]
    if result["key"] not in (*UNDECIDED, "new"):
        gaps = variety(desk.ads, desk.brand, desk.guide)["open"]
        then["no_ad_covers"] = {
            title: gaps[key] for key, title, _ in PAGES if gaps.get(key)
        }
    return dict(
        network=False,
        saved=True,
        ad=new["id"],
        answer=name,
        because=because(result, titles),
        means=means,
        closest=close,
        more_like_these=result["more"],
        compared_with=result["ads"],
        notes=[*notes(new, result, desk.brand, titles), NOTE],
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
        rows = [report(desk, new) for new in drafts.saved()]
        keep = ("ad", "answer", "because")
        return dict(
            network=False,
            new_ads=[{k: row[k] for k in keep} for row in rows],
            then="To check a new ad, run "
            + desk.command('check-ad PICTURE --headline "…" --text "…"')
            + ". Several pictures are the cards of one carousel.",
        )
    new = drafts.one(ident) if ident else None
    check(desk.ads, "Load your ads first. Then the kit has something to compare with.")
    check(
        bool(labels_file) == bool(assistant),
        "To save labels, give --labels and --assistant together.",
    )
    if labels_file or agree:
        check(ident and not files, "Give the name of the new ad, such as new-001.")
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
        if name is not None:
            new["name"] = name.strip()
        if permission is not None:
            new["permission"] = "documented" if permission == "yes" else "restricted"
        drafts.media.mkdir(mode=0o700, parents=True, exist_ok=True)
        for path, part in zip(files, parts):
            drafts._keep(path, part)
    desk.look(new)
    drafts.tidy()
    _refresh(desk, advice)
    return report(desk, new)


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
    drafts = Drafts(workspace)
    found = {u["revision_id"]: u["vision"] for u in batch["units"] if u["vision"]}
    ours = [new for new in drafts.saved() if new["id"] in found]
    changed = [new for new in ours if found[new["id"]] != new["vision"]]
    if not changed:
        return []
    desk = _Desk(workspace)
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
    titles, look = desk.titles(), variety(desk.ads, desk.brand, desk.guide)
    found = []
    for new in reversed(rows):
        result = new["result"]
        name, kind, means = ANSWERS[result["key"]]
        found.append(
            dict(
                id=new["id"],
                name=new["name"],
                headline=new["headline"],
                parts=new["parts"],
                permission=new["permission"],
                title=name,
                kind=kind,
                because=because(result, titles),
                means=means,
                closest=_close(desk, result, titles),
                more=result["more"],
                facts=_facts(desk, new, result),
                notes=notes(new, result, desk.brand, titles),
                on=result["on"],
                ads=result["ads"],
                waits=_waits(new, result),
                open={} if result["key"] in (*UNDECIDED, "new") else look["open"],
            )
        )
    return found


ASKS = (("need", "Question"), ("intended_audience", "For"), ("angle", "Reason"))


def _facts(desk, new, result):
    """Each part of the message, and if the closest ad has the same."""
    found = _labels(new, desk.brand, desk.tax)
    if not found:
        return []
    close = next((r for r in result["closest"]), None)
    rows = []
    for axis, title in ASKS:
        label = found.get(axis)
        if not label or label["state"] != "sure":
            rows.append((title, "Not clear", ""))
            continue
        same = close and axis in close["same"]
        state = "same" if same else "new" if close else ""
        rows.append((title, desk.named(axis, label["value"]), state))
    for axis, title in (("hook_tactic", "Hook"), ("visual_format", "Set up as")):
        label = found.get(axis)
        if label and label["state"] == "sure":
            rows.append((title, desk.named(axis, label["value"]), ""))
    return rows


def _waits(new, result):
    """What is still open, in words for the page."""
    if result["key"] not in UNDECIDED:
        return ""
    if not new["headline"] or not new["text"]:
        return "Add its headline and post text."
    if not result["clear"]:
        return "Label your loaded ads first."
    if new["permission"] != "documented":
        return "Say if you may use this picture."
    if not new["vision"]:
        return "It needs labels to compare what it says."
    if QUESTION in result["used"]:
        return "Your loaded ads need clearer labels first. See Labels in the menu."
    return "Look at the label that isn’t clear, or make the ad clearer."
