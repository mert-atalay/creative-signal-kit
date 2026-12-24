"""Which words a note quotes, and if they stand in the ad.

Labels that rest on the ad's words have to quote them, so a quote that is overlooked or
read as something else would be a claim that nobody checked.
"""

import re
import unicodedata

# Thai, Lao, Burmese, Khmer, Japanese and Chinese put no spaces between words. There,
# each sign counts as one.
_JOINED = (
    "\u0e00-\u0eff\u1000-\u109f\u1780-\u17ff\u3040-\u30ff\u3400-\u9fff\uf900-\ufaff"
    "\U00020000-\U0003ffff"
)
_LETTER = rf"[^\W{_JOINED}]"  # Of a script that has spaces between its words.
_MONEY = "$¢£¤¥֏؋৳฿៛\u20a0-\u20cf"
# An amount is one word with its sign, its separators and its unit. So $1 isn't a part of
# $1,000, and 20% isn't $20.
_AMOUNT = (
    r"(?P<sign>(?<!\w)[-+])?"
    rf"(?P<before>[{_MONEY}] ?)?"
    r"(?P<number>(?:(?<![\w.])\.)?(?:(?<!\d)\d{1,3}(?: \d{3})+(?!\d)|\d+)"
    rf"(?:[.,:/'\-]\d+)*{_LETTER}*)"
    rf"(?P<after> ?[%‰°]| ?[{_MONEY}](?! ?\d)|[万億千百]*[円元圓])?"
)
_WORD = re.compile(rf"{_AMOUNT}|(?=\w)[{_JOINED}]|{_LETTER}+")
_ONE_SIGN = str.maketrans({"−": "-", "–": "-", "‐": "-", "‑": "-", "⁄": "/", "’": "'"})


def words(text):
    """Words only. Marks, case and spaces differ between an ad and a note about it."""
    text = unicodedata.normalize("NFKC", text).translate(_ONE_SIGN).casefold()
    return [_amount(hit) if hit["number"] else hit[0] for hit in _WORD.finditer(text)]


def _amount(hit):
    """An amount in one spelling: 20 € is €20, and 20 % is 20%."""
    after, before = (hit["after"] or "").strip(), (hit["before"] or "").strip()
    if after and re.fullmatch(f"[{_MONEY}]", after) and not before:
        before, after = after, ""
    return (hit["sign"] or "") + before + hit["number"].replace(" ", "") + after


def stand(quote, field):
    """If the whole words of a quote stand in a field, its pieces in that order."""
    pieces = [words(piece) for piece in re.split(r"…|\.\.\.", quote)]
    pieces, start = [piece for piece in pieces if piece], 0
    for piece in pieces:
        size = len(piece)
        places = range(start, len(field) - size + 1)
        place = next((n for n in places if field[n : n + size] == piece), None)
        if place is None:
            return False
        start = place + size
    return bool(pieces)


# The marks people and chats put around words. Each kind counts in every note, so a true
# quote in one kind never hides a false one in another.
_DOUBLE = '“”„‟"'
_SINGLE = {"‘": "’'", "'": "'’", "’": "’'", "‚": "‘’'"}
_PAIRS = {"«": "»", "»": "«", "‹": "›", "「": "」", "『": "』", "《": "》", "`": "`"}
_SAME = str.maketrans("＂＇｢｣", "\"'「」")
# Single marks are also apostrophes: in the '90s, 'til then.
_SHORT = r"(?!(?:\d0s|tis|twas|til|em|cause|n)\b)"
_OPEN = re.compile(
    rf"[“”„‟«»‹「『《`]|(?<!\d)\"|(?<!{_LETTER})[‘'‚]{_SHORT}(?=\S)|(?<!\S)’{_SHORT}(?=\w)",
    re.I,
)
# Without an end, these still open a quote. The others can be an arrow or an apostrophe.
_SURE = '“„"«「『‘'


def quotes(note):
    """The quoted pieces of a note, in every kind of marks. Without marks, no piece."""
    note, found, at = note.translate(_SAME), [], 0
    while hit := _OPEN.search(note, at):
        start = hit.end()
        end = _end(note, start, hit[0])
        if end is None and hit[0] not in _SURE:
            at = start
            continue
        end = len(note) if end is None else end
        found.append(note[start:end])
        at = end + 1
    return found


def _end(note, start, mark):
    """Where the quote ends that this mark opened, or None if nothing closes it."""
    if mark in _PAIRS:
        depth, closer = 1, _PAIRS[mark]
        for n in range(start, len(note)):
            depth += -1 if note[n] == closer else note[n] == mark
            if not depth:
                return n
        return None
    double, n = mark in _DOUBLE, start
    closers = _DOUBLE if double else _SINGLE[mark]
    while n < len(note):
        if note[n] in closers:
            if double and _opens(note, n):
                n = _end(note, n + 1, note[n]) or len(note)  # A quote in the quote.
            elif _closes(note, n, double) and not _inside(note, n, closers, double):
                return n
        n += 1
    return None


def _opens(note, n):
    return note[n - 1] in " \t\n([{" and note[n + 1 : n + 2].strip() != ""


def _closes(note, n, double):
    """An apostrophe has a letter after it. The end of a quote doesn't."""
    return double or not re.match(_LETTER, note[n + 1 : n + 2])


def _inside(note, n, closers, double):
    """If this is an apostrophe after an s, or an inch sign, and the end comes later."""
    if not (
        note[n - 1].isdigit() and note[n] == '"' if double else note[n - 1] in "sS"
    ):
        return False
    for later in range(n + 1, len(note)):
        if note[later] in closers or _OPEN.match(note, later):
            if _opens(note, later) or _OPEN.match(note, later) and not double:
                return False
            if note[later] in closers and _closes(note, later, double):
                return True
    return False
