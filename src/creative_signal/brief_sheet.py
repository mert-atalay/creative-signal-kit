"""What may leave this computer from a chosen brief, and which pictures may go along.

Sharing a brief is on hold. No command, page or button builds a file from a chosen brief now.
`render` is the part that is ready: it only takes words and pictures that somebody
permitted one by one, for one revision. It never sees a brief, a topic, a result, an
earlier approval or a name from the account.
"""

import json
import re
from hashlib import sha256
from html import escape

ON_HOLD = (
    "Sharing a brief with a designer is on hold. Nothing was saved. A brief can still hold"
    " words about your account, and no check finds all of them. You can read, choose and"
    " renew your briefs in My ads. Tell your designer in your own words what to make."
    " Treat a file that you saved earlier as private."
)
MISSING = "Missing. Ask before you make this part."
REFERENCES = 3
# What a person can approve for one brief, and how long it can get. Only a person gives
# these: an assistant's idea isn't an approval. They stay private with the brief.
WORDS = {
    "headline": 300,
    "text": 3000,
    "button": 60,
    "offer": 300,
    "proof": 600,
    "change": 600,
    "keep": 600,
    "next": 300,
}
# Other words for what the assistant wrote.
INSTEAD = {"title": 80, "message": 300, "show": 600}
# Lines from the topics. A person can approve other words for them.
TOPIC = {"question": 300, "audience": 120}
# The only words that a file for somebody else can have, each under its own title.
PUBLIC = {
    "headline": "Headline",
    "text": "Post text",
    "button": "Button",
    "offer": "Offer",
    "price": "Price",
    "proof": "Proof you can show",
}
TITLE = "Brief for a new ad"
PICTURES = "Pictures to look at"
FILE = "brief.html"
_PICTURE = re.compile(r"data:image/jpeg;base64,[A-Za-z0-9+/]+=*")


def faults(given):
    """What is wrong with the approved fields, each in a sentence."""
    if not isinstance(given, dict):
        return ["Give what was approved as named fields."]
    known, said = WORDS | INSTEAD | TOPIC, []
    for key, value in given.items():
        if value is None and key in {*known, "check", "pictures"}:
            continue  # Take it back.
        if key in known:
            text = value if isinstance(value, str) else ""
            signs = re.search(r"[\x00-\x09\x0b-\x1f\x7f]", text)
            if not text.strip() or len(text) > known[key] or signs:
                said.append(f"Give {key} as words of up to {known[key]} characters.")
        elif key in ("check", "pictures"):
            most = REFERENCES if key == "pictures" else 10
            fine = isinstance(value, list) and 0 < len(value) <= most
            if not fine or not all(
                isinstance(row, str) and 0 < len(row.strip()) <= 300 for row in value
            ):
                said.append(f"Give {key} as a list of up to {most} short lines.")
        else:
            every = ", ".join([*known, "check", "pictures"])
            said.append(f"Leave out {key}. These can be approved: {every}.")
    return said


def approved(brief):
    """What counts now. Each approval stays on record, and a later one goes first."""
    found = {}
    for row in brief.get("approved", ()):
        found |= {key: value for key, value in row.items() if key != "on"}
    return {key: value for key, value in found.items() if value is not None}


# The file for somebody else


def _seal(*parts):
    return sha256(json.dumps(parts).encode()).hexdigest()


def permit(field, revision, text):
    """Words somebody may see, for one field of one revision."""
    if field not in PUBLIC:
        raise ValueError(f"{field!r} is no field for a designer: {', '.join(PUBLIC)}.")
    return dict(
        field=field, revision=revision, text=text, seal=_seal(field, revision, text)
    )


def permit_picture(revision, sha256, data):
    """The copy of one verified picture that may go along with one revision."""
    seal = _seal("picture", revision, sha256, data)
    return dict(revision=revision, sha256=sha256, data=data, seal=seal)


def _holds(one, keys, revision):
    """If an entry is exactly what was permitted, and for this revision."""
    if not isinstance(one, dict) or set(one) != {*keys, "revision", "seal"}:
        return False
    if not all(isinstance(value, str) for value in one.values()):
        return False
    kind = one["field"] if "field" in one else "picture"
    said = [one[key] for key in keys if key != "field"]
    return one["revision"] == revision and one["seal"] == _seal(kind, revision, *said)


def render(revision, texts=(), pictures=()):
    """The file for somebody else, from permitted entries alone. Nothing calls this yet.

    A field without its own valid entry is missing. Nothing fills in for it.
    """
    said = {}
    for one in texts:
        good = _holds(one, ("field", "text"), revision) and one["field"] in PUBLIC
        if good and one["text"].strip():
            said[one["field"]] = one["text"]
    seen = [
        one["data"]
        for one in pictures
        if _holds(one, ("sha256", "data"), revision) and _PICTURE.fullmatch(one["data"])
    ][:REFERENCES]
    left = (len(texts) - len(said)) + (len(pictures) - len(seen))
    rows = [(title, said.get(field)) for field, title in PUBLIC.items()]
    return dict(
        text=_text(rows, seen),
        page=_page(rows, seen),
        name=FILE,
        missing=[title for title, words in rows if not words]
        + ([] if seen else [PICTURES]),
        left=[f"Left out: {left}. It wasn’t permitted for this revision."] * bool(left),
    )


def _text(rows, pictures):
    lines = [f"{title}: {said or MISSING}" for title, said in rows]
    shown = "The file has them. This text doesn’t." if pictures else MISSING
    return "\n".join([TITLE, "", *lines, f"{PICTURES}: {shown}", ""])


_STYLE = (
    "body{font:17px/1.55 system-ui,sans-serif;max-width:44rem;margin:2rem auto;"
    "padding:0 1rem;color:#1d1d1f;background:#fff}h1{font-size:1.6rem;line-height:1.25}"
    "h2{font-size:1rem;margin:1.4rem 0 .2rem}p,ul{margin:0}.gap{color:#8a3b00}"
    "p,li,h1{overflow-wrap:anywhere;white-space:pre-wrap}"
    "img{max-width:100%;height:auto;margin:.5rem 0;display:block}"
    "@media print{body{margin:0}}"
)


def _page(rows, pictures):
    """One file without scripts, links or anything from outside."""
    gap = f'<p class="gap">{MISSING}</p>'
    parts = [
        f"<h2>{escape(title)}</h2>{f'<p>{escape(said)}</p>' if said else gap}"
        for title, said in rows
    ]
    shown = "".join(
        f'<img src="{picture}" alt="Picture {n} to look at">'
        for n, picture in enumerate(pictures, 1)
    )
    parts.append(f"<h2>{PICTURES}</h2>{shown or gap}")
    return (
        '<!doctype html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<meta http-equiv="Content-Security-Policy" content="default-src \'none\';'
        " img-src data:; style-src 'unsafe-inline'\">"
        f"<title>{TITLE}</title><style>{_STYLE}</style></head><body><main>"
        f"<h1>{TITLE}</h1>{''.join(parts)}</main></body></html>\n"
    )


# Which pictures may go along


def _stills(version):
    """The pictures of one version, each with its place."""
    rows = enumerate(version["parts"], 1)
    return [(n, part) for n, part in rows if part and part["media"] == "image"]


def _everywhere(version):
    """Every file of one version: the picture, its cards and all other placements.

    Only for a no, which is about the file. What can be approved is still one place.
    """
    others = [other["part"] for other in version.get("others", ())]
    return [part for part in (*version["parts"], *others) if part]


def _denied(digest, ads, refused):
    """The first ad where somebody said no to this file, or None. It needs no date."""
    for ad in ads:
        for version in ad["versions"]:
            if version["permission"] == "restricted" and any(
                part["sha256"] == digest for part in _everywhere(version)
            ):
                return ad["ad"]
    return refused.get(digest)


def bound(name, ads):
    """Exactly the picture that this ad shows now, or None. A later one isn't approved."""
    version = next(ad["versions"][-1] for ad in ads if ad["ad"] == name)
    for n, part in _stills(version)[:1]:
        return dict(ad=name, version=version["n"], part=n, sha256=part["sha256"])


def _reference(one, ads, small, refused):
    """The copy of one approved picture, or why it stays out."""
    if not isinstance(one, dict):  # An earlier kit only kept the name of the ad.
        return None, f"{one} stays out. Approve it again, so it’s clear which picture."
    name = one["ad"]
    versions = next((ad["versions"] for ad in ads if ad["ad"] == name), ())
    same = [
        (version, n, part)
        for version in versions
        for n, part in _stills(version)
        if part["sha256"] == one["sha256"]
    ]
    part = next(
        (p for v, n, p in same if (v["n"], n) == (one["version"], one["part"])), None
    )
    if not part:
        return None, (
            f"{name} stays out, because the picture you approved isn’t there any more."
            " Approve it again."
        )
    said = {version["n"]: version["permission"] for version, *_ in same}
    # A no is about the picture, also if somebody said it for another ad with that file.
    if no := _denied(one["sha256"], ads, refused):
        where = "this ad" if no == name else f"{no}, which has the same file"
        return None, (
            f"{name} stays out, because the permission says no for {where}. Approve"
            " another picture, or correct that answer if it’s wrong."
        )
    if said[one["version"]] != "documented":
        return None, f"{name} stays out, because nobody said that you may use it."
    try:
        return dict(one, data=small(part)), None
    except (OSError, ValueError):
        return None, (
            f"{name} stays out, because its saved file is missing or was changed."
        )


def references(rows, ads, small, refused):
    """The pictures that may go along, and why another one doesn't."""
    found = [_reference(one, ads, small, refused) for one in (rows or ())[:REFERENCES]]
    return [copy for copy, _ in found if copy], [why for _, why in found if why]
