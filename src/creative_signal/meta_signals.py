"""What Meta itself says about creative diversity and fatigue. GET only, and only on request.

These fields are apart from the ads and their results. If Meta gives none of them, or the
saved file can't be read, everything else works as before. Meta publishes the names and
types of the fields, but not at which level it fills them, which words a label can be or
what a good score is. So each field is asked at each level, and a value stays as given.
docs/meta-signals.md says what is known about each one.
"""

import json
import math
import re
import unicodedata
from decimal import Decimal, InvalidOperation
from pathlib import Path

from .ad_store import Store, _dump
from .contracts import read
from .intake import now
from .learning import write_current
from .meta_ads import Refused
from .result_writer import result_writer
from .review import check

SCHEMA = "creative-signal/meta-signals-v1"
FILE = "meta-signals.json"
LABEL, SCORE = "creative_diversity_label", "creative_diversity_score"
DATA = "creative_diversity_data"
FATIGUE, FATIGUED = "creative_fatigue_summary", "creative_fatigued_ads"
FIELDS = (LABEL, SCORE, DATA, FATIGUE, FATIGUED)
PLACE = "ad_id,adset_id,adset_name,campaign_name"
# Meta's object, the level and the fields. An ad set has two of them on itself, too.
ASKS = (
    ("adsinsights", "adset", FIELDS),
    ("adsinsights", "ad", FIELDS),
    ("adsinsights", "account", FIELDS),
    ("adset", "adset", (LABEL, SCORE)),
)
GIVEN = ("given", "zero")
# One refusal that is true for every other question as well, so the kit stops asking.
STOPS = ("token", "wait", "offline")
# Meta's numbers for a question it doesn't know. The same question without the field
# worked right before, so it's about the field.
UNKNOWN_FIELD = {100, 2500, 3001}
MOST = 20_000  # Characters of one value. A label or a score is far shorter.
WORDS, DEEP = 200, 6
SECRET_NAME = re.compile(r"(?i)token|secret|password|authorization|signature")
HIDDEN = re.compile(
    r"(?i)[a-z][a-z0-9+.-]*://\S*|access_token\S*|bearer\s+\S+|\bEAA[a-z0-9]{12,}"
    r"|[a-z0-9_|-]{48,}"
)
LEFT_OUT = "(left out)"


class _Odd(ValueError):
    """A value that isn't what Meta's own list of types says."""


# Reading


def _clean(text, secret=""):
    """Words as given, without invisible signs, links or anything like a token."""
    if secret:
        text = text.replace(secret, LEFT_OUT)
    text = "".join(
        " " if sign.isspace() else sign
        for sign in text
        if sign.isspace() or unicodedata.category(sign)[0] != "C"
    )
    return " ".join(HIDDEN.sub(LEFT_OUT, text).split())


def _tidy(value, secret, deep=0):
    if deep > DEEP:
        raise OverflowError
    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, str):
        return _clean(value, secret)
    if isinstance(value, (int, float)):
        if not math.isfinite(value):
            raise _Odd
        return value
    if isinstance(value, list):
        return [_tidy(one, secret, deep + 1) for one in value]
    return {
        _clean(key, secret): LEFT_OUT
        if SECRET_NAME.search(key)
        else _tidy(one, secret, deep + 1)
        for key, one in value.items()
    }


def _nothing(value):
    """If there is nothing in it. A zero and a no are something."""
    if isinstance(value, dict):
        return all(map(_nothing, value.values()))
    if isinstance(value, list):
        return all(map(_nothing, value))
    return value is None or value == ""


def _is_zero(value):
    try:
        return not isinstance(value, bool) and Decimal(str(value)) == 0
    except InvalidOperation:
        return False


def _value(field, raw, secret=""):
    """The state of one value, and the value as Meta gave it."""
    try:
        if len(json.dumps(raw, ensure_ascii=False)) > MOST:
            return "too_large", None
        value = _tidy(raw, secret)
    except (OverflowError, RecursionError):
        return "too_large", None
    except ValueError:
        return "malformed", None
    if isinstance(value, str) and not value:
        return "empty", None
    if _nothing(value):
        return "empty", None
    if field in (LABEL, SCORE):
        # An ad set lists them as a list of words, and a report as one word.
        parts = value if isinstance(value, list) else [value]
        kinds = (str, int, float) if field == SCORE else (str,)
        if any(isinstance(p, bool) or not isinstance(p, kinds) for p in parts):
            return "malformed", None
        if len(parts) > DEEP or any(len(str(part)) > WORDS for part in parts):
            return "too_large", None
        if field == SCORE and all(map(_is_zero, parts)):
            return "zero", value
        return "given", value
    if not isinstance(value, (list, dict)):
        return "malformed", None
    return "given", value


def _why(exc):
    """The state of a field Meta refused. It never holds Meta's own words."""
    if exc.kind == "access":
        return "not_permitted"
    if exc.kind == "wait":
        return "limited"
    if exc.kind == "odd":
        return "unsupported" if exc.code in UNKNOWN_FIELD else "malformed"
    return "failed"


def _rows(reader, path, query, names, fields):
    """The rows for each field or why there are none, and a reason to stop asking.

    One field Meta refuses must not hide the others. So after a refusal each one is
    asked once more on its own, and never again after that. If Meta can't answer two of
    them either, it's Meta that is busy, and the kit leaves it alone.
    """
    try:
        rows = reader.pages(path, fields=",".join((names, *fields)), **query)
        return dict.fromkeys(fields, rows), None
    except Refused as exc:
        why, stop = _why(exc), exc.kind in STOPS
    except (TypeError, AttributeError, ValueError, RecursionError):
        why, stop = "malformed", False
    if stop or len(fields) == 1:
        return dict.fromkeys(fields, why), why if stop else None
    found, busy = {}, 0
    for n, field in enumerate(fields):
        part, stopped = _rows(reader, path, query, names, (field,))
        found |= part
        busy += part[field] == "failed"
        stopped = stopped or ("failed" if busy > 1 else None)
        if stopped:
            return found | dict.fromkeys(fields[n + 1 :], stopped), stopped
    return found, None


def _ident(value):
    text = str(value or "")
    return text if re.fullmatch(r"[0-9]{1,30}", text) else ""


def _sets(rows, secret):
    """The ad sets that delivered, each with its ads."""
    sets = {}
    for row in rows:
        ad, ident = _ident(row.get("ad_id")), _ident(row.get("adset_id"))
        if not ad or not ident:
            continue
        name = lambda key: _clean(str(row.get(key) or ""), secret)[:WORDS]
        one = sets.setdefault(
            ident,
            dict(
                id=ident,
                name=name("adset_name"),
                campaign=name("campaign_name"),
                ads=[],
            ),
        )
        if ad not in one["ads"]:
            one["ads"].append(ad)
    return sets


def _who(level, source, row):
    if level == "account":
        return _ident(row.get("account_id"))
    return _ident(row.get("id" if source == "adset" else f"{level}_id"))


def fetch(reader, account, first, last, today):
    """One reading: what Meta said for these days, field by field. It never stops a load."""
    path = f"act_{account['id']}"
    secret = reader._headers["Authorization"].removeprefix("Bearer ")
    span = dict(time_range=json.dumps({"since": str(first), "until": str(last)}))
    stop, sets, asks, found = None, {}, [], []
    try:
        rows = reader.pages(
            f"{path}/insights", level="ad", fields=PLACE, limit=500, **span
        )
        sets = _sets(rows, secret)
    except Refused as exc:
        # Without the signals in it, no refusal is about one of them.
        stop = _why(exc).replace("unsupported", "failed")
    except (TypeError, AttributeError, ValueError, RecursionError):
        stop = "malformed"
    ads = {ad: one for one in sets.values() for ad in one["ads"]}
    read_at, whole = now(), _clean(str(account["name"]), secret)[:WORDS]
    concerns = {
        "ad": lambda i: ([i], "") if i in ads else None,
        "adset": lambda i: (sets[i]["ads"], sets[i]["name"]) if i in sets else None,
        "account": lambda i: (list(ads), whole) if i == account["id"] else None,
    }
    place, doubt = stop or "given", set()
    for source, level, fields in ASKS:
        names = "id" if source == "adset" else f"{level}_id"
        query = dict(level=level, limit=500, **span)
        edge = f"{path}/insights"
        if source == "adset":
            edge, query = f"{path}/adsets", dict(limit=200)
        # A field Meta refused before is asked alone, so it can't spoil the others again.
        sure = tuple(field for field in fields if field not in doubt)
        parts = [sure, *((field,) for field in fields if field in doubt)]
        answers = {}
        for part in filter(None, parts):
            if stop:
                answers |= dict.fromkeys(part, stop)
                continue
            got, stop = _rows(reader, edge, query, names, part)
            answers |= got
        doubt |= {field for field, rows in answers.items() if isinstance(rows, str)}
        for field in fields:
            rows = answers[field]
            ask = dict(object=source, level=level, field=field)
            if isinstance(rows, str):
                asks.append(dict(ask, state=rows, given=0, listed=0))
                continue
            values, strange = {}, False
            for row in rows:
                ident = _who(level, source, row)
                about = concerns[level](ident) if ident else None
                if about:
                    values[ident] = (*_value(field, row.get(field), secret), *about)
                # An account or an ad set nobody asked about says nothing about these.
                strange |= not ident or (level == "account" and not about)
            states = [state for state, *_ in values.values()]
            given = sum(state in GIVEN for state in states)
            bad = next((s for s in states if s in ("malformed", "too_large")), None)
            state = "given" if given else bad or ("malformed" if strange else "empty")
            asks.append(dict(ask, state=state, given=given, listed=len(values)))
            found += [
                dict(
                    source=f"{source}.{field}",
                    version=reader.version,
                    level=level,
                    id=ident,
                    name=name,
                    ads=about,
                    # An ad set's own field has no days. It's how the set is when read.
                    first=str(first) if source == "adsinsights" else None,
                    last=str(last) if source == "adsinsights" else None,
                    read_at=read_at,
                    state=state,
                    value=value,
                )
                for ident, (state, value, about, name) in values.items()
                if state != "empty"
            ]
    return dict(
        account=dict(id=account["id"], name=whole),
        version=reader.version,
        first=str(first),
        last=str(last),
        read_at=read_at,
        read_on=today,
        seen_at=read_at,
        seen_on=today,
        place=place,
        sets=list(sets.values()),
        asks=asks,
        observations=found,
    )


# Keeping


def load(path):
    """The saved readings, the oldest first. None of them if there is no file."""
    path = Path(path)
    if not path.exists() and not path.is_symlink():
        return []
    try:
        check(path.is_file() and not path.is_symlink(), "Use an ordinary file.")
        saved = read(path)
        check(saved["schema"] == SCHEMA, "Another kit wrote it.")
        readings = saved["readings"]
        for one in readings:
            _shape(one)
        return sorted(readings, key=lambda one: one["read_at"])
    except (ValueError, OSError, LookupError, TypeError, RecursionError):
        raise ValueError(
            f"The saved signals of Meta in {path.name} can’t be read. Your ads and"
            " results aren’t touched. Update the kit, or move that file away and ask"
            " Meta again."
        ) from None


def _shape(one):
    """Enough of a look that a page can't trip over it."""
    text = lambda row, *keys: all(isinstance(row[key], str) for key in keys)
    good = text(one, "version", "first", "last", "read_at", "read_on", "place")
    good = good and text(one, "seen_at", "seen_on") and text(one["account"], "name")
    good = good and all(
        text(row, "id", "name", "campaign") and isinstance(row["ads"], list)
        for row in one["sets"]
    )
    good = good and all(
        text(r, "object", "level", "field", "state") for r in one["asks"]
    )
    good = good and all(
        text(row, "source", "level", "id", "state", "read_at") and "value" in row
        for row in one["observations"]
    )
    check(good, "A part is missing.")


def _content(reading):
    """What a reading says, without when it was read."""
    when = ("read_at", "read_on", "seen_at", "seen_on")
    rest = {key: value for key, value in reading.items() if key not in when}
    rest["observations"] = [
        {key: value for key, value in one.items() if key != "read_at"}
        for one in reading["observations"]
    ]
    return rest


def add(readings, new):
    """All readings with the new one, in order. The same answer again is no duplicate."""
    readings = [dict(one) for one in readings]
    same = [one for one in readings if _content(one) == _content(new)]
    if any(one["read_at"] <= new["read_at"] <= one["seen_at"] for one in same):
        return readings
    before = [
        one
        for one in readings
        if one["account"] == new["account"] and one["seen_at"] < new["read_at"]
    ]
    newest = max(before, key=lambda one: one["seen_at"], default=None)
    if newest in same:
        newest.update(seen_at=new["seen_at"], seen_on=new["seen_on"])
        return readings
    return sorted([*readings, new], key=lambda one: one["read_at"])


def save(workspace, reading):
    """Keep a reading beside the ads, never in them. Say if it's news."""
    store = Store(workspace)
    check((store.root / "ids.json").is_file(), "Load your ads first.")
    _shape(reading)
    with result_writer(store.root):
        before = load(store.root / FILE)
        after = add(before, reading)
        write_current(store.root / FILE, _dump(dict(schema=SCHEMA, readings=after)))
    return len(after) > len(before)
