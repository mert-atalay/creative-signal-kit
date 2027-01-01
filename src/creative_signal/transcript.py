"""The spoken words of a video, from a file somebody made. Nothing here listens.

A transcript is text from outside. It’s read strictly, so that a broken time never moves
a sentence into the first seconds, and it’s only ever shown as words.
"""

import html
import re
import unicodedata
from pathlib import Path

from .review import check

KINDS = (".srt", ".vtt", ".txt")
BIGGEST, LINES, LONGEST = 1_000_000, 5_000, 1_000
WORD = 350  # About 170 words in a minute.
OVER = 2_000  # A line of subtitles is on screen for a few seconds.
LATE = 500  # Many tools let the last line end a little after the video does.
_CLOCK = r"(?:(\d{1,2}):)?(\d{1,2}):(\d{2})(?:[.,](\d{1,3}))?"
_FULL = re.compile(r"(?:(\d{1,2}):)?([0-5]\d):([0-5]\d)[.,](\d{3})")
_ARROW = re.compile(r"(\S+)[ \t]+-->[ \t]+(\S+)(?:[ \t]+(.*))?")
_LINE = re.compile(rf"\[?{_CLOCK}(?:\s*(?:-->|-|–)\s*{_CLOCK})?\]?[ \t]+(\S.*)")
_TAG = re.compile(r"</?(?:[bicuv]|ruby|rt|lang|font)(?:[.\s][^<>]*)?>|<[\d:.]+>", re.I)
# What a file says about a sound isn't something that somebody says. Somebody can say
# what stands in round brackets, unless nothing else is on that line.
_SOUND = re.compile(r"[\[［【][^\[\]［］【】]*[\]］】]|^[(（][^()（）]*[)）]$|[♪♫][^♪♫]*[♪♫]?")
SHAPE = "Give each line a time, such as “0:02 Your first bowl”, or use an .srt or .vtt file."


def _ms(hours, minutes, seconds, part):
    clock = (int(hours or 0) * 60 + int(minutes)) * 60 + int(seconds)
    return clock * 1000 + int((part or "0").ljust(3, "0"))


def _full(text, n):
    found = _FULL.fullmatch(text)
    check(found, f"Line {n} of the transcript has a broken time. Use 00:00:02,500.")
    return _ms(*found.groups())


def _words(text):
    """Plain words on one line, without markup, line breaks or signs nobody can see."""
    text = html.unescape(_TAG.sub("", text))
    joins = "\u200c\u200d"  # Some letters and emoji need these two.
    kept = (
        c for c in text if c in joins or unicodedata.category(c) not in ("Cf", "Cs")
    )
    return " ".join(
        "".join(c if c.isprintable() or c in joins else " " for c in kept).split()
    )


def _blocks(lines):
    """Groups of lines with an empty line between them, each with its first number."""
    block, first = [], 1
    for n, line in enumerate([*lines, ""], 1):
        if line.strip():
            first = first if block else n
            block.append(line)
        elif block:
            yield first, block
            block = []


def _cues(lines, web):
    """The lines of an .srt or a .vtt file."""
    rows = []
    for first, block in _blocks(lines):
        if web and (first == 1 or re.match(r"(NOTE|STYLE|REGION)\b", block[0])):
            check(
                not any("-->" in line for line in block[1:]) or first > 1,
                "Leave an empty line after WEBVTT in the transcript.",
            )
            continue
        at = 0 if "-->" in block[0] else 1
        found = at < len(block) and _ARROW.fullmatch(block[at].strip())
        check(
            found and (at == 0 or web or block[0].strip().isdigit()),
            f"The transcript goes wrong at line {first}. Each part needs its time, such"
            " as 00:00:00,000 --> 00:00:02,500, and then the words.",
        )
        start, end, more = found.groups()
        check(
            web or not more,
            f"Line {first + at} of the transcript has more than a time.",
        )
        check(
            not any("-->" in line for line in block[at + 1 :]),
            f"Leave an empty line between two parts of the transcript, after line {first}.",
        )
        said = " ".join(block[at + 1 :])
        rows.append(
            (first + at, _full(start, first + at), _full(end, first + at), said)
        )
    return rows


def _plain(lines, duration):
    """Lines that start with a time. Each one lasts until the next, or to its own end."""
    rows = []
    for n, line in enumerate(lines, 1):
        if not line.strip():
            continue
        found = _LINE.fullmatch(line.strip())
        check(found, f"Line {n} of the transcript has no time. {SHAPE}")
        clock = found.groups()
        check(
            all(
                int(one) < 60 for one in (clock[1], clock[2], clock[5], clock[6]) if one
            ),
            f"Line {n} of the transcript has a broken time. {SHAPE}",
        )
        end = _ms(*clock[4:8]) if clock[5] else None
        rows.append([n, _ms(*clock[:4]), end, clock[8]])
    for row, after in zip(rows, [*rows[1:], None]):
        if row[2] is None:
            # Two people can speak in the same second.
            row[2] = max(after[1] if after else duration, row[1] + 1)
            row.append(True)
    return rows


def parse(path, duration):
    """The lines with their times, or a sentence that says what to correct."""
    path = Path(path)
    check(path.suffix.lower() in KINDS, "Give the transcript as .srt, .vtt or .txt.")
    check(
        path.is_file() and not path.is_symlink() and path.stat().st_size <= BIGGEST,
        "Give the transcript as an ordinary file of up to 1 MB.",
    )
    try:
        text = path.read_bytes().decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError("Save the transcript as UTF-8 text.") from None
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    web = path.suffix.lower() == ".vtt"
    if web:
        check(
            re.fullmatch(r"WEBVTT(?:[ \t].*)?", lines[0]),
            "A .vtt file starts with the word WEBVTT.",
        )
    rows = (
        _plain(lines, duration) if path.suffix.lower() == ".txt" else _cues(lines, web)
    )
    check(
        rows, f"The transcript is empty. {SHAPE} If nobody speaks, write 0:00 [music]."
    )
    check(len(rows) <= LINES, "The transcript has too many lines for one ad.")
    found, before = [], 0
    for n, start, end, said, *guessed in rows:
        check(start < end, f"Line {n} of the transcript ends before it starts.")
        check(
            start >= before,
            f"Line {n} of the transcript starts before the one above it.",
        )
        before, said = start, _words(said)
        check(said, f"Line {n} of the transcript has a time but no words.")
        check(
            len(said) <= LONGEST,
            f"Line {n} of the transcript is too long for one line.",
        )
        row = dict(start_ms=start, end_ms=end, text=said)
        found.append(row | dict(no_end=True) if guessed else row)
    last = max(row["end_ms"] for row in found)
    check(
        last <= duration + LATE,
        f"The transcript goes on until {last / 1000:g} seconds, and the video ends at"
        f" {duration / 1000:g}. Is it the one of another video?",
    )
    return found


def _ends(row):
    """When a line is over. Without an end of its own, from how long it takes to say."""
    if not row.get("no_end"):
        return row["end_ms"]
    said = max(len(row["text"].split()), len(row["text"]) / 6)
    return min(row["end_ms"], row["start_ms"] + said * WORD)


def goes_on(rows, until):
    """The first line that starts before a moment and lasts until long after it.

    Nobody knows from the file which of its words come first.
    """
    return next(
        (r for r in rows if r["start_ms"] < until and _ends(r) > until + OVER and spoken([r])),
        None,
    )


def spoken(rows, until=None):
    """What somebody says in the lines that belong to a moment, without the sounds."""
    some = [
        r["text"]
        for r in rows
        if until is None or (r["start_ms"] < until and _ends(r) <= until + OVER)
    ]
    return " ".join(" ".join(_SOUND.sub(" ", text) for text in some).split())


def first_words(rows):
    """When somebody starts to speak, or None if nobody does."""
    return next((r["start_ms"] for r in rows if spoken([r])), None)
