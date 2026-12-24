"""Which words a note quotes, and if they stand in the ad.

Labels that rest on the ad's words have to quote them, so a quote that is overlooked or
read as something else would be a claim that nobody checked.
"""

import html
import re
import unicodedata
from difflib import SequenceMatcher

# Thai, Lao, Burmese, Khmer, Japanese and Chinese put no spaces between words. There,
# each sign counts as one.
_JOINED = (
    "\u0e00-\u0eff\u1000-\u109f\u1780-\u17ff\u3040-\u30ff\u3400-\u9fff\uf900-\ufaff"
    "\U00020000-\U0003ffff"
)
# Vowel signs and accents belong to the letter before them, and so does a Persian joiner.
_SIGNS = (
    "\u0300-\u036f\u0591-\u05c7\u0610-\u061a\u064b-\u065f\u0670\u0900-\u0963"
    "\u0966-\u0dff\u200c\u200d"
)
# A letter or digit of a script that has spaces between its words.
_LETTER = rf"(?:(?![{_JOINED}])[\w{_SIGNS}])"
_MONEY = "$¢£¤¥֏؋৳฿៛\u20a0-\u20cf"
# An amount is one word with its sign, its separators and its unit. So $1 isn't a part of
# $1,000, 20% isn't $20, and 8+ isn't 8.
_AMOUNT = (
    r"(?P<sign>(?<!\w)[-+]|(?:[<>]=?|[≤≥~≈±]) ?)?"
    rf"(?P<before>[{_MONEY}] ?)?"
    r"(?P<number>(?:(?<![\w.])\.)?(?:(?<!\d)\d{1,3}(?: \d{3})+(?!\d)|\d+)"
    rf"(?:[.,:/'\-]\d+)*{_LETTER}*(?:'{_LETTER}+)?)"
    rf"(?P<after> ?[%‰°]| ?[{_MONEY}](?! ?\d)|[万億千百]*[円元圓])?"
    r"(?P<more>\+(?!\w))?"
)
# “Can't” is one word, and so is “non-toxic”: half of it can say the opposite. Only the
# short words that French and Italian write before a vowel stand alone, as in l'argile.
_BEFORE_VOWEL = "[cdjlmst]|qu|jusqu|lorsqu|puisqu|un|[dn]ell|d?all|sull|quell"
_WORD = re.compile(
    rf"{_AMOUNT}|(?=\w)[{_JOINED}]|(?:{_BEFORE_VOWEL})(?='{_LETTER})"
    rf"|(?:non-)?{_LETTER}+(?:'{_LETTER}+)*"
)
_ONE_SIGN = str.maketrans({"−": "-", "–": "-", "‐": "-", "‑": "-", "⁄": "/"})
_APOSTROPHE = str.maketrans(dict.fromkeys("’‘´`′ʼ＇", "'"))


def words(text, fold=True):
    """Words only. Marks, case and spaces differ between an ad and a note about it."""
    text = unicodedata.normalize("NFKC", text.translate(_APOSTROPHE))
    text = text.translate(_ONE_SIGN)
    if fold:
        text = text.casefold().replace("i\u0307", "i")  # The Turkish İ.
    return [_amount(hit) if hit["number"] else hit[0] for hit in _WORD.finditer(text)]


def differences(one, two):
    """The words that two texts don't share: what the first has there, and the second."""
    mine, theirs = words(one), words(two)
    found = SequenceMatcher(None, mine, theirs, autojunk=False).get_opcodes()
    written = []
    for text, folded in ((one, mine), (two, theirs)):
        plain = words(text, fold=False)
        written.append(plain if len(plain) == len(folded) else folded)
    return [
        (" ".join(written[0][a:b]), " ".join(written[1][c:d]))
        for kind, a, b, c, d in found
        if kind != "equal"
    ]


def _amount(hit):
    """An amount in one spelling: 20 € is €20, and 20 % is 20%."""
    after, before = (hit["after"] or "").strip(), (hit["before"] or "").strip()
    if after and re.fullmatch(f"[{_MONEY}]", after) and not before:
        before, after = after, ""
    sign, more = (hit["sign"] or "").strip(), hit["more"] or ""
    return sign + before + hit["number"].replace(" ", "") + after + more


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
_SINGLE = {"‘": "’'‘", "'": "'’", "’": "’'", "‚": "‘’'‚"}
_PAIRS = {"«": "»", "»": "«", "‹": "›", "›": "‹", "「": "」", "『": "』"}
# Fonts, keyboards and scripts have many signs for the same few marks.
_SAME = {
    ord(sign): mark
    for mark, signs in {
        '"': "＂″‶ʺ˝ˮ״",
        "'": "＇′‵´`ˋˊʹʼ׳",
        "‘": "‛❛ʻʽ",
        "’": "❜",
        "‚": "❟",
        "“": "❝🙶〝",
        "”": "❞🙷〞〟",
        "„": "❠🙸⹂",
        "«": "《⟪︽",
        "»": "》⟫︾",
        "‹": "\u2329〈⟨❬❮❰︿",
        "›": "\u232a〉⟩❭❯❱﹀",
        "「": "｢﹁",
        "」": "｣﹂",
        "『": "﹃",
        "』": "﹄",
    }.items()
    for sign in signs
}
# Two signs in a row, for a keyboard without the mark: <<so>>, ,,so'' and ''so''.
_TWO = re.compile(
    r"<<(.+?)>>|>>(.+?)<<|,,(?=\S)(.+?)(?:['‘’]{2}|[\"“”])"
    r"|(?<!\w)['‘’]{2}(?=\S)(.+?)['‘’]{2}"
)
# Single marks are also apostrophes: in the '90s, 'til then.
_SHORT = re.compile(r"(?:\d0s|tis|twas|til|em|cause|n)\b", re.I)
_OPEN = re.compile(
    rf"[“”„‟«»‹›「『]|(?<!\d)\"|(?<!{_LETTER})['‚](?=\S)|‘(?=\S)|(?<![\w”\"'’])’(?=\w)"
)
# Without an end, these still open a quote. The others can be an arrow or an apostrophe.
_SURE = '“„"«「『‘'


def quotes(note):
    """The quoted pieces of a note, in every kind of marks. Without marks, no piece."""
    note, found, at = html.unescape(note).translate(_SAME), [], 0
    note = _TWO.sub(lambda hit: f"«{next(filter(None, hit.groups()))}»", note)
    while hit := _OPEN.search(note, at):
        start = hit.end()
        end = _end(note, start, hit[0])
        short = _apostrophe(note, hit.start())
        if short and end and any(_starts(note, n) for n in range(start, end)):
            end = None  # The quote starts later: the '90s, and 'so on'.
        if end is None and (short or hit[0] not in _SURE):
            at = start
            continue
        end = len(note) if end is None else end
        found.append(note[start:end])
        at = end + 1
    return found


def _apostrophe(note, n):
    """If this mark can also stand for letters that are left out, as in '90s."""
    inside = note[n] == "‘" and re.match(_LETTER, note[n - 1 : n])
    return note[n] in _SINGLE and bool(inside or _SHORT.match(note, n + 1))


def _starts(note, n):
    return bool(_OPEN.match(note, n)) and not _apostrophe(note, n)


def _end(note, start, mark):
    """Where the quote ends that this mark opened, or None if nothing closes it."""
    if mark in _PAIRS:
        depth, closer = 1, _PAIRS[mark]
        for n in range(start, len(note)):
            depth += -1 if note[n] == closer else note[n] == mark
            if not depth:
                return n
        return next((n for n in range(start, len(note)) if note[n] == mark), None)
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
        if note[later] in closers or _starts(note, later):
            if _opens(note, later) or _starts(note, later) and not double:
                return False
            if note[later] in closers and _closes(note, later, double):
                return True
    return False
