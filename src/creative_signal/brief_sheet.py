"""One chosen brief as a sheet for whoever makes the ad. It works without the workspace.

The sheet is built from a short list of allowed fields and never from a page, so nothing
else about the account can come along. The page only copies or saves this text.
"""

import re
from html import escape

from .problems import listed
from .quotes import spelled

MISSING = "Missing. Ask before you make this part."
REFERENCES = 3
# What a person can approve for one brief, and how long it can get. Only a person gives
# these: an assistant's idea isn't an approval.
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
# Other words for what the assistant wrote, only for the sheet.
INSTEAD = {"title": 80, "message": 300, "show": 600}
NEXT = "Make one first draft. Then show it to the person who gave you this brief."
COPY = ("headline", "text", "button", "offer")  # What stands in the ad itself.
PICTURES = "Pictures to look at"
_OURS = re.compile(r"(?<![\w-])(?:ad|new|brief)-\d{3,}(?:-v\d+)?\b", re.I)
_LONG = re.compile(r"\b\d{14,}\b")  # A phone number is shorter.
_SPACED = re.compile(r"\b\d(?:[ .-]?\d){8,}\b")
_LINK = re.compile(r"https?://\S+")
_PATH = re.compile(
    r"(?:file://|~/|\b[A-Za-z]:\\|(?<!\w)/(?:Users|home|private|tmp|var|Volumes|mnt)/)\S*"
)
# A file in a folder. A name alone can be how someone wants the new one saved.
_FILE = re.compile(
    r"(?:[\w.-]+/)+[\w.-]+\.(?:png|jpe?g|webp|gif|heic|mp4|mov|csv|json)\b", re.I
)
# Words about results. They belong to the operator, not to whoever makes the picture.
_RESULT = re.compile(
    r"\b(?:(?:CPA|CPL|CPM|CPC|CTR|ROAS)s?"
    r"|cost per (?:\w+ ){0,2}?(?:result|lead|click|purchase|booking|sale|order|install"
    r"|sign-?up|conversion|acquisition)s?"
    r"|(?:click(?:-through)?|conversion) rates?|ad spend|amount spent)\b",
    re.I,
)


def _names(text, names):
    """The names of ads, campaigns and folders in a text, however somebody types them.

    A name such as “Door” or “First hour” is also a word. In quotation marks it is the
    ad. A longer one, or one with a sign such as _ in it, is a name anyway. A name such
    as “2” says too little for that.
    """
    one_space = lambda words: " ".join(spelled(words).split())
    plain, found = one_space(text), []
    for name in names:
        if not (title := one_space(name)):
            continue
        said, mark = re.escape(title), r"[\"'*_`]"
        long = len(title.split()) > 2 or re.search(r"[\d_.-]", title)
        long = long and len(title) > 3
        if (
            re.search(rf"{mark}{said}[.,;:!?]?{mark}", plain, re.I)
            or long
            and re.search(rf"(?<!\w){said}(?!\w)", plain, re.I)
            or " " in title
            and re.search(rf"(?<!\w){said}(?!\w)", plain)
        ):
            found.append(name)
    return found


def leaks(text, names=(), ids=(), currency=""):
    """What in this text belongs to the account and not to the brief."""
    bare = _LINK.sub(" ", text)
    signs = ((_OURS, text), (_LONG, text), (_PATH, bare), (_FILE, bare))
    found = [m.group() for sign, said in signs for m in sign.finditer(said)]
    # A file name inside of a path is already in the path.
    found = [one for one in found if not any(one != o and one in o for o in found)]
    found += _known_ids(text, ids)
    found += [match.group() for match in _RESULT.finditer(text)]
    if currency:
        code = re.escape(currency)
        some = r"\d(?:[\d.,]*\d)?"
        before = rf"\b(?:{code}\s?[$€£]?|{re.escape(currency[:2])}[$€£])"
        amount = rf"{before}{some}|[$€£]?{some}\s?(?i:{code})\b"
        # “try 3” is no amount in lira, but “try 9.57” is.
        amount += rf"|\b(?i:{code})\s?\d[\d,]*\.\d\d\b"
        found += [match.group() for match in re.finditer(amount, text)]
    return list(dict.fromkeys([*found, *_names(text, names)]))


def _known_ids(text, ids):
    """Numbers of this account’s ads, also with spaces in them."""
    whole = {re.sub(r"\D", "", one) for one in ids} - {""}
    spaced = [match.group() for match in _SPACED.finditer(text)]
    return [said for said in spaced if re.sub(r"\D", "", said) in whole]


def leaks_in_copy(text, ids=()):
    """The same for words a person approved to be in the ad.

    They can hold a price, a phone number, a link or the name of an ad. Only what never
    belongs in an ad stops them.
    """
    bare = _LINK.sub(" ", text)
    found = [m.group() for m in (*_OURS.finditer(text), *_PATH.finditer(bare))]
    return list(dict.fromkeys(found + _known_ids(text, ids)))


def faults(given):
    """What is wrong with the approved fields, each in a sentence."""
    if not isinstance(given, dict):
        return ["Give what was approved as named fields."]
    known, said = WORDS | INSTEAD, []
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


def _rows(brief, names):
    """The sheet as titles and texts. None means that nobody has given it yet.

    The third one says which approved words replace a text. The kit's and the brand's own
    names for a group have none, because anybody may read those.
    """
    given = approved(brief)
    said = {key: given.get(key) or brief[key] for key in (*INSTEAD, "check")}
    look = brief["kind"] == "new_look"
    reason = f"{names['question']} For: {names['audience']}. Reason: {names['angle']}."
    made = ", ".join(
        [
            names["picture_type"],
            names["visual_format"].lower(),
            names["format"].lower(),
        ]
    )
    return [
        ("What was decided", f"Make this ad: {said['title']}", "title"),
        ("Who it’s for", names["audience"]),
        ("Their question", names["question"]),
        ("Reason to care", names["angle"]),
        ("Hook", names["hook"]),
        ("What the ad has to say", said["message"], "message"),
        ("What people see", said["show"], "show"),
        ("Approved headline", given.get("headline"), "headline"),
        ("Approved post text", given.get("text"), "text"),
        ("Approved button", given.get("button"), "button"),
        ("Approved offer", given.get("offer"), "offer"),
        ("Proof you can show", given.get("proof"), "proof"),
        (
            "What to change",
            given.get("change")
            or (f"The look: {made}." if look else f"The reason to care. {reason}"),
            "change" if given.get("change") else "",
        ),
        (
            "What to keep",
            given.get("keep") or (f"The reason to care. {reason}" if look else None),
            "keep" if given.get("keep") else "",
        ),
        ("Format", made),
        ("Check first", list(said["check"]) or None, "check"),
        ("Next step", given.get("next") or NEXT, "next"),
    ]


def _text(found, pictures):
    """The sheet as plain text, for the clipboard."""
    lines = [found[0][1], ""]
    for title, said in found[1:]:
        if isinstance(said, list):
            lines += [f"{title}:", *(f"- {row}" for row in said)]
        else:
            lines.append(f"{title}: {said or MISSING}")
    shown = "The file has them. This text doesn’t." if pictures else MISSING
    return "\n".join([*lines, f"{PICTURES}: {shown}", ""])


_STYLE = (
    "body{font:17px/1.55 system-ui,sans-serif;max-width:44rem;margin:2rem auto;"
    "padding:0 1rem;color:#1d1d1f;background:#fff}h1{font-size:1.6rem;line-height:1.25}"
    "h2{font-size:1rem;margin:1.4rem 0 .2rem}p,ul{margin:0}.gap{color:#8a3b00}"
    "p,li,h1{overflow-wrap:anywhere;white-space:pre-wrap}"
    "img{max-width:100%;height:auto;margin:.5rem 0;display:block}"
    "@media print{body{margin:0}}"
)


def _page(found, pictures):
    """The sheet as one file without scripts, links or anything from outside."""
    gap, parts = f'<p class="gap">{MISSING}</p>', []
    for title, said in found[1:]:
        if isinstance(said, list):
            body = "<ul>" + "".join(f"<li>{escape(row)}</li>" for row in said) + "</ul>"
        else:
            body = f"<p>{escape(said)}</p>" if said else gap
        parts.append(f"<h2>{escape(title)}</h2>{body}")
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
        f"<title>Brief for a new ad</title><style>{_STYLE}</style></head><body><main>"
        f"<h1>{escape(found[0][1])}</h1>{''.join(parts)}</main></body></html>\n"
    )


def _references(brief, ads, small):
    """The pictures that may go along, and why another one doesn't."""
    found, left = [], []
    by_name = {ad["ad"]: ad["versions"][-1] for ad in ads}
    for name in dict.fromkeys(approved(brief).get("pictures", ())):
        version = by_name.get(name)
        parts = [p for p in (version or {}).get("parts", ()) if p]
        stills = [part for part in parts if part["media"] == "image"]
        if not version or version["permission"] != "documented":
            left.append(f"{name} stays out, because nobody said that you may use it.")
        elif not stills:
            left.append(f"{name} stays out, because it has no picture.")
        elif len(found) < REFERENCES:
            found.append(small(stills[0]))
    return found, left


def sheet(brief, names, ads, account, currency, small, brand=""):
    """The sheet for the page and the command, or what stops it from going out.

    `account` has the names and the IDs that stay here. The kit finds those, and it can
    miss another way to say the same. So a person still reads the sheet first.
    """
    given, stops = approved(brief), []
    rows = [(*row, "")[:3] for row in _rows(brief, names)]
    # The finished ad often gets the title or the headline of its brief. And a group can
    # have the same name as an ad, or a campaign the name of the brand.
    fine = [given.get("title") or brief["title"], brief["title"], given.get("headline")]
    fine.append(brand)
    fine = {spelled(said).casefold() for said in (*fine, *names.values()) if said}
    others = [n for n in account["names"] if spelled(n).casefold() not in fine]
    for title, said, key in rows:
        text = "\n".join(said) if isinstance(said, list) else said or ""
        if key in COPY:
            some = leaks_in_copy(text, account["ids"])
        else:
            some = key and leaks(text, others, account["ids"], currency)
        if some:
            stops.append(
                f"“{title}” has {listed(some)}. That belongs to your account. Approve"
                f" other words as {key}."
            )
    if stops:
        return dict(stops=stops)
    found = [(title, said) for title, said, _ in rows]
    pictures, left = _references(brief, ads, small)
    missing = [title for title, said in found if not said]
    name = (given.get("title") or brief["title"]).casefold()
    return dict(
        text=_text(found, pictures),
        page=_page(found, pictures),
        name=(re.sub(r"[^a-z0-9]+", "-", name).strip("-") or "new-ad") + ".html",
        missing=missing + ([] if pictures else [PICTURES]),
        left=left,
    )
