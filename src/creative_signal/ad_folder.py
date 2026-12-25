"""Read a folder of many ads: ads.csv, results.csv and media. No network access.

Every route makes this folder: two exports from Ads Manager, an AI app with Meta's
connector, or a script. Problems are given by file and row, never by what a cell says.
"""

import csv
import hashlib
import io
import json
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit

from .sheet_cells import MARKED, known, unmark

from .review import check

# The kit's own name first, then the names Meta's exports use.
AD_COLUMNS = {
    "id": ("Ad ID",),
    "ad": ("Ad",),
    "key": ("Key",),
    "version": ("Version",),
    "name": ("Ad name",),
    "campaign": ("Campaign", "Campaign name"),
    "adset": ("Ad set", "Ad set name"),
    "status": ("Status", "Ad status"),
    "headline": ("Headline", "Title"),
    "text": ("Post text", "Primary text", "Body"),
    "button": ("Button", "Call to action"),
    "link": ("Link", "Website URL"),
    "files": ("Files", "Video file name", "Image"),
    "others": ("Other placements",),
    "cards": ("Card headlines",),
    "format": ("Format",),
    "permission": ("Permission",),
    "changed": ("Version start date",),
    "question": ("Question", "Customer question"),
    "market": ("Market",),
    "goal": ("Goal", "Campaign objective"),
    "layout": ("Layout",),
    "created": ("Created", "Date created", "Creation date"),
}
RESULT_COLUMNS = {
    "id": ("Ad ID",),
    "day": ("Day", "Date"),
    "spend": ("Amount spent", "Spend"),
    "impressions": ("Impressions",),
    "clicks": ("Outbound clicks",),
    "leads": ("Leads", "Inquiries"),
    "qualified": ("Qualified leads", "Qualified inquiries"),
}
# How often a video was watched that far, by Meta's own names for these columns.
FILMS = (
    "3-second video plays",
    "Video plays at 25%",
    "Video plays at 50%",
    "Video plays at 75%",
    "Video plays at 100%",
)
RESULT_COLUMNS |= {name: (name,) for name in FILMS}
OPTIONAL = {"leads", "qualified", *FILMS}
# The column says which result it holds and how that counts. Meta's own column is just
# called Results. It can hold another result for each ad, so the kit doesn't take it.
NAMED = re.compile(r"results \((.+), ([^,]+)\)", re.IGNORECASE)
FORMATS = {
    "": "",
    "image": "static",
    "carousel": "carousel",
    "video": "video",
    "mixed": "mixed",
    "by placement": "placed",
}
PERMISSION = {"": "", "yes": "documented", "no": "restricted"}
# Meta's objectives, as the nearest goal the kit has. The preview shows them to check.
GOALS = {
    "awareness": "awareness",
    "traffic": "consideration",
    "engagement": "consideration",
    "leads": "conversion",
    "sales": "conversion",
    "app promotion": "conversion",
    "reach": "awareness",
    "brand awareness": "awareness",
    "link clicks": "consideration",
    "video views": "consideration",
    "lead generation": "conversion",
    "conversions": "conversion",
}
PICTURES = (".png", ".jpg", ".jpeg", ".webp", ".mp4")
MAX_BYTES = 32 * 1024 * 1024
MAX_ROWS = 100_000
SHOWN = 12
STOPPED = "Nothing was saved. Fix this and run it again:"


@dataclass
class Folder:
    ads: list = field(default_factory=list)
    fixes: list = field(default_factory=list)
    results: list = field(default_factory=list)
    currency: str | None = None
    totals: int = 0
    result: dict | None = None  # The name of the leads column, and its counting rule.
    leads: bool = False
    digests: dict = field(default_factory=dict)
    marks: dict = field(default_factory=dict)  # When each file was written.


def stop(wrong):
    """Name every problem at once, so nobody fixes them one by one."""
    more = len(wrong) - SHOWN
    lines = [*wrong[:SHOWN], *([f"{more} more like these."] if more > 0 else [])]
    check(not wrong, "\n- ".join([STOPPED, *lines]))


# What Meta's API and Ads Manager say. Any other word means that nobody knows.
RUNS = {"active", "learning", "learning limited", "on"}
NOT_RUNNING = {
    *("paused", "inactive", "off", "archived", "deleted", "disapproved", "rejected"),
    *("campaign paused", "adset paused", "ad set paused", "not delivering", "error"),
    *("campaign off", "adset off", "ad set off", "completed", "recently completed"),
    *("in process", "processing", "in review", "pending review", "preapproved"),
    *("pending billing info", "with issues", "scheduled", "not running"),
}


def _key(text):
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


def _name(text):
    """A file name as it is. Only the way accents are stored can differ."""
    return unicodedata.normalize("NFC", text)


def _table(path):
    """Rows of a comma, semicolon or tab file. Meta exports UTF-16 with tabs."""
    check(
        path.is_file() and not path.is_symlink() and path.stat().st_size <= MAX_BYTES,
        f"{path.name} should be an ordinary file of up to 32 MB.",
    )
    raw = path.read_bytes()
    wide = raw.startswith((b"\xff\xfe", b"\xfe\xff"))
    try:
        text = raw.decode("utf-16" if wide else "utf-8-sig")
        first = text.partition("\n")[0]
        mark = max(",;\t", key=first.count)
        reader = csv.reader(io.StringIO(text, newline=""), delimiter=mark, strict=True)
        rows = [[cell.strip() for cell in row] for row in reader]
    except (UnicodeError, csv.Error):
        raise ValueError(
            f"{path.name} can't be read. Save it as a CSV in UTF-8."
        ) from None
    check(rows and any(rows[0]), f"{path.name} is empty.")
    check(len(rows) <= MAX_ROWS, f"{path.name} has over 100,000 rows.")
    return rows


def _columns(head, wanted, name, rows=None):
    """Where each field is. The kit's own column comes before Meta's.

    With `rows`, each field gets the one column that has values. Two of them could be two
    currencies or two kinds of results, and only the person knows which one counts.
    """
    plain = [re.sub(r" \([a-z]{3}\)$", "", _key(h)) for h in head]
    if "leads" in wanted:
        plain = ["leads" if NAMED.fullmatch(h) else h for h in plain]
    found = {}
    for key, titles in wanted.items():
        for title in titles:
            places = [i for i, h in enumerate(plain) if h == _key(title)]
            if rows is None:
                check(len(places) < 2, f"{name} has two columns for {title}.")
            if places:
                found.setdefault(key, []).extend(places)
    if rows is not None and "id" in found:
        cell = lambda row, i: row[i] if i < len(row) else ""
        rows = [row for row in rows if any(cell(row, i) for i in found["id"])]
        for key, places in found.items():
            values = {i: [cell(row, i) for row in rows] for i in places}
            used = [i for i in places if any(values[i])]
            if key == "day" and all(values[i] == values[used[0]] for i in used):
                used = used[:1]
            check(
                len(used) < 2,
                f"{name} has numbers in {' and '.join(head[i] for i in used)}. Only one"
                " of them can count. Keep the one that counts and delete the other"
                " column.",
            )
            found[key] = used or places[:1]
    return found


def _records(path, wanted, *, one=False, clean=lambda head, where, row: row):
    """The rows by field. `clean` takes off the marks that the kit put on a row."""
    head, *rows = _table(path)
    where = _columns(head, wanted, path.name, rows if one else None)
    records = []
    for line, row in enumerate(rows, 2):
        if not any(row):
            continue
        row = clean(head, where, row)
        cells = {
            k: next((row[i] for i in places if i < len(row) and row[i]), "")
            for k, places in where.items()
        }
        records.append((line, cells))
    return head, where, records


def _identity(text):
    """Meta's exports write an ad ID as a:123."""
    text = re.sub(r"^a:", "", text)
    if re.fullmatch(r"[0-9][.,]?[0-9]*[eE]\+?[0-9]+", text):
        return None, "A spreadsheet shortened the ad ID. Format that column as text."
    if not re.fullmatch(r"[0-9]{1,30}", text):
        return None, "Ad ID should be the number from Ads Manager."
    return text, None


def _rounded(ids):
    """A spreadsheet keeps 15 digits and turns the rest into zeros."""
    long = [i for i in set(ids) if len(i) > 15]
    zeros = [i for i in long if set(i[15:]) == {"0"}]
    return len(zeros) > 1 and len(zeros) == len(long)


def _day(text):
    try:
        return text if date.fromisoformat(text).isoformat() == text else None
    except ValueError:
        return None


def _made(text):
    """The day at the front of a date or a time. Anything else says nothing.

    Nobody knows the account's time zone here. A time in UTC can be a day ahead of it, so
    the earlier day counts. Else an ad that ran before would look new.
    """
    try:
        when = datetime.fromisoformat(text)
        if when.tzinfo and not when.utcoffset():
            return (when - timedelta(hours=12)).date().isoformat()
    except ValueError:
        pass
    return _day(text[:10]) or ""


def _host(text):
    if _key(text) in ("", "none"):
        return _key(text)
    try:
        host = urlsplit(text if "//" in text else "//" + text).hostname or ""
    except ValueError:
        host = ""
    host = host.removeprefix("www.")
    return host if re.fullmatch(r"[a-z0-9-]+(\.[a-z0-9-]+)+", host) else None


def _page(text, host):
    """The page a link leads to, without the part that says who clicked it."""
    if "." not in (host or ""):
        return host or ""
    path = urlsplit(text if "//" in text else "//" + text).path
    return (host + path).rstrip("/")[:300]


class _Media:
    def __init__(self, folder):
        self.exact, self.alike = {}, {}
        if folder.is_dir() and not folder.is_symlink():
            for path in sorted(folder.iterdir()):
                if path.is_file() and not path.is_symlink():
                    self.exact[_name(path.name)] = path
                    self.alike.setdefault(_key(path.name), []).append(path)

    def named(self, name):
        """The file with this name, or the only one with nearly the same name."""
        alike = self.alike.get(_key(name), [])
        return self.exact.get(_name(name)) or (alike[0] if len(alike) == 1 else None)

    def of(self, ad):
        """Files named after the ad: 123.png, or 123-1.png and so on for its cards."""
        numbered = []
        for path in self.exact.values():
            match = re.fullmatch(re.escape(ad) + r"(?:[-_]([0-9]{1,3}))?", path.stem)
            if match and path.suffix.lower() in PICTURES:
                numbered.append((int(match[1] or 0), path))
        numbered = dict(sorted(numbered))
        if not numbered or min(numbered) == 0:
            return list(numbered.values())
        # Cards 1 and 3 mean that card 2 is missing.
        return [numbered.get(n) for n in range(1, max(numbered) + 1)]


def _split(text):
    return [part.strip() for part in text.split("|")] if text else []


def _ad(cells, media, wrong):
    """One row of ads.csv or to-fix.csv. `wrong` takes a sentence for each problem."""
    get = lambda key: cells.get(key, "")
    if len(get("text")) > 2000 or len(get("headline")) > 2000:
        wrong("The words are over 2,000 characters.")
    choices = {"format": FORMATS, "permission": PERMISSION}
    names = {"format": "image, carousel, video, mixed, by placement"}
    names["permission"] = "yes, no"
    chosen = {}
    for key, allowed in choices.items():
        value = _key(get(key))
        if value not in allowed:
            wrong(f"{key.capitalize()} should be {names[key]} or empty.")
        chosen[key] = allowed.get(value, "")
    if get("changed") and not _day(get("changed")):
        wrong("Version start date should look like 2026-10-31.")
    host = _host(get("link"))
    if host is None:
        wrong("Link should be a web address, or none.")
    status = _key(get("status").replace("_", " "))
    goal = _key(get("goal").replace("_", " ")).removeprefix("outcome ")
    return dict(
        name=" ".join(get("name").split()),
        running=True if status in RUNS else False if status in NOT_RUNNING else None,
        status=get("status"),
        campaign=" ".join(get("campaign").split()),
        adset=" ".join(get("adset").split()),
        **{
            key: f"(no {name})" if _key(get(key)) == "none" else get(key)
            for key, name in (
                ("headline", "headline"),
                ("text", "post text"),
                ("button", "button"),
            )
        },
        host=host or "",
        page=_page(get("link"), host),
        files=[media.named(name) for name in _split(get("files"))],
        names=[_key(name) for name in _split(get("files"))],
        others=[(name, media.named(name)) for name in _split(get("others"))],
        single="others" in cells and not get("others"),
        cards=_split(get("cards")),
        changed=get("changed"),
        question=get("question"),
        market=get("market"),
        goal=GOALS.get(goal, goal),
        layout=get("layout"),
        created=_made(get("created")),
        **chosen,
    )


def _marked(path):
    """Takes the marks off the cells that load-ads marked, and off no others.

    Someone can put an own file there, with the same columns. So each marked cell is
    known by its ad, its column and its text.
    """
    try:
        source = json.loads((path.parent / "source.json").read_text(encoding="utf8"))
        marked = set(source["marked"][path.name])
    except (OSError, ValueError, KeyError, TypeError):
        marked = set()

    def clean(head, where, row):
        ident = next((row[i] for i in where.get("id", []) if i < len(row)), "")
        return [
            unmark(cell).strip() if known(ident, title, cell) in marked else cell
            for title, cell in zip(head, row)
        ]

    return clean if marked else lambda head, where, row: row


def _ads(path, media, wrong):
    _, where, records = _records(path, AD_COLUMNS, clean=_marked(path))
    check("id" in where, f"{path.name} has no column for Ad ID.")
    ads = []
    for line, cells in records:
        said = lambda text, line=line: wrong.append(f"{path.name}, row {line}: {text}")
        ident, problem = _identity(cells["id"])
        if problem:
            said(problem)
            continue
        ad = dict(id=ident, line=line, **_ad(cells, media, said))
        ad["files"] = ad["files"] or media.of(ident)
        if ad["files"]:
            ad["files"] += [None] * (len(ad["cards"]) - len(ad["files"]))
        ads.append(ad)
    return ads


def _fixes(path, media, wrong):
    """The sheet the kit made. It names ads the kit's way, so no ID can be mangled."""

    def clean(head, where, row):
        keys = [row[i] for i in where.get("key", []) if i < len(row)]
        if not any(key.startswith(MARKED) for key in keys):
            return row
        return [unmark(cell).strip() for cell in row]

    _, where, records = _records(path, AD_COLUMNS, clean=clean)
    check(
        {"ad", "version"} <= set(where),
        f"{path.name} needs its Ad and Version columns.",
    )
    fixes = []
    for line, cells in records:
        said = lambda text, line=line: wrong.append(f"{path.name}, row {line}: {text}")
        if not re.fullmatch(r"ad-[0-9]{3,}", cells["ad"]) or not re.fullmatch(
            r"[1-9][0-9]{0,2}", cells["version"]
        ):
            said("Keep the Ad and Version cells as the kit wrote them.")
            continue
        fixes.append(
            dict(
                ad=cells["ad"],
                version=int(cells["version"]),
                line=line,
                raw=cells,
                **_ad(cells, media, said),
            )
        )
    return fixes


def _results(path, wrong):
    head, where, records = _records(path, RESULT_COLUMNS, one=True, clean=_marked(path))
    for key, titles in RESULT_COLUMNS.items():
        if key not in where and key not in OPTIONAL:
            wrong.append(f"{path.name} has no column for {titles[0]}.")
    if wrong:
        return [], None, 0, None, False
    named = NAMED.fullmatch(head[where["leads"][0]]) if "leads" in where else None
    # The name shows on the pages, so a long number from Meta stays out.
    plain = lambda text: re.sub(r"[0-9]{8,}", "…", text).strip()
    result = named and dict(name=plain(named[1])[:80], rule=plain(named[2])[:40])
    money = head[where["spend"][0]]
    code = re.search(r"\(([A-Za-z]{3})\)$", money)
    results, seen, totals = [], set(), 0
    for line, cells in records:
        said = lambda text, line=line: wrong.append(f"{path.name}, row {line}: {text}")
        if not cells["id"] and not cells["day"]:
            totals += 1
            continue
        ident, problem = _identity(cells["id"])
        if problem:
            said(problem)
            continue
        day = _day(cells["day"])
        if not day:
            said("Day should look like 2026-10-31.")
            continue
        if (ident, day) in seen:
            said(
                "This ad already has a row for that day. Export without breakdowns"
                " such as age or placement."
            )
            continue
        seen.add((ident, day))
        row = dict(id=ident, day=day)
        good = True
        for key, titles in list(RESULT_COLUMNS.items())[2:]:
            if key not in where:
                continue  # Not zero and not empty. This file says nothing about it.
            text = cells.get(key, "")
            pattern = r"[0-9]{1,10}"
            kind = "a whole number, without commas"
            if key == "spend":
                pattern = r"[0-9]{1,12}(\.[0-9]{1,6})?"
                kind = "a plain number like 1234.50"
            if text and not re.fullmatch(pattern, text):
                said(f"{titles[0]} should be {kind}, or empty.")
                good = False
                continue
            row[key] = (text if key == "spend" else int(text)) if text else None
        if not good:
            continue
        if row["clicks"] and row["impressions"] == 0:
            said("It has clicks but no impressions.")
        if row.get("qualified") is not None and (
            row.get("leads") is None or row["qualified"] > row["leads"]
        ):
            said("It has more qualified leads than leads.")
        video = [row.pop(name, None) for name in FILMS]
        if set(video) != {None}:
            row["video"] = video
        results.append(row)
    return results, code and code[1].upper(), totals, result, "leads" in where


def read_folder(folder):
    folder = Path(folder)
    check(folder.is_dir(), "Can't find that folder. Check its name.")
    tables = {n: folder / f"{n}.csv" for n in ("ads", "results", "to-fix")}
    check(
        tables["ads"].exists()
        or tables["results"].exists()
        or tables["to-fix"].exists(),
        "Put ads.csv or results.csv in the folder. See docs/many-ads.md.",
    )
    media, wrong, found = _Media(folder / "media"), [], Folder()
    if tables["ads"].exists():
        found.ads = _ads(tables["ads"], media, wrong)
    if tables["to-fix"].exists():
        found.fixes = _fixes(tables["to-fix"], media, wrong)
    if tables["results"].exists():
        problems = []
        found.results, found.currency, found.totals, found.result, found.leads = (
            _results(tables["results"], problems)
        )
        wrong += problems
    for name in ("ads", "results"):
        if tables[name].exists():
            digest = hashlib.sha256(tables[name].read_bytes()).hexdigest()
            found.digests[name] = digest[:16]
            found.marks[name] = tables[name].stat().st_mtime_ns
    if any(
        _rounded([row["id"] for row in rows]) for rows in (found.ads, found.results)
    ):
        wrong.insert(
            0, "A spreadsheet rounded the ad IDs. Export again and don't resave it."
        )
    stop(wrong)
    return found
