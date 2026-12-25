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
# Units in one sign, as ㎡.
_UNITS = "\u32c0-\u32cb\u3358-\u33fe"
# A letter or digit of a script that has spaces between its words.
_LETTER = rf"(?:(?![{_JOINED}])[\w{_SIGNS}{_UNITS}])"
_MONEY = "$¢£¤¥֏؋৳฿៛\u20a0-\u20cf"
# These show another quantity than the plain digits in them: ½ isn't 1/2 next to a 2, and
# $29⁹⁹ isn't $2999. So they stay as they are.
_RAISED = "\u00b2\u00b3\u00b9\u2070\u2074-\u207c\u2080-\u208c"
_PART = "\u00bc-\u00be\u2150-\u215f\u2189"
# A space that never breaks a line holds the parts of one number together: 1 000. Any
# other one can also stand between a count and a size: 2 500 g.
_GAP = "[ \u00a0]"
_FIRM = "\u00a0\u2007\u2008\u2009\u200a\u202f"
_GROUPS = rf"(?<!\d)\d{{1,3}}(?:{_GAP}\d{{3}})+(?!\d)"
# But 3 100% is three of something, unless a part starts with 0 or the space is firm.
_COUNTED = (
    rf"(?<!\d)\d{{1,3}}(?:\u00a0\d{{3}})+(?!\d)"
    rf"|(?<!\d)\d{{1,3}}{_GAP}0\d\d(?:{_GAP}\d{{3}})*(?!\d)"
    rf"|{_GROUPS}(?!{_GAP}?[%‰])"
)
_MATHS = "<>=≤≥≦≧≠≈±×÷+"
# What the kit writes into a field that the ad doesn't have. Only exactly this counts: a
# headline can start with “(no deposit)”.
EMPTY = dict(headline="(no headline)", text="(no post text)", button="(no button)")


def _pattern(groups):
    """An amount is one word with its sign, its separators and its unit.

    So $1 isn't a part of $1,000, 20% isn't $20, and 8+ isn't 8.
    """
    return (
        rf"(?P<sign>(?<!\w)[-+]|(?:[<>]=?|[≤≥≦≧≠~≈±]){_GAP}?)?"
        rf"(?P<before>[{_MONEY}]{_GAP}?)?"
        rf"(?P<number>(?:(?<![\w.])\.)?(?:{groups}"
        rf"|\d+(?:{_GAP}?[{_PART}]|{_GAP}\d+/\d+(?![\d/]))|\d+[{_RAISED}]*"
        rf"|[{_RAISED}]+/[{_RAISED}]+|[{_PART}])"
        rf"(?:[.,:/'\-+×][\d{_RAISED}]+)*{_LETTER}*(?:'{_LETTER}+)?)"
        rf"(?P<after>{_GAP}?[%‰°]|{_GAP}?[{_MONEY}](?!{_GAP}?\d)|[万億千百]*[円元圓])?"
        r"(?P<more>[+×](?!\w))?"
    )


# “Can't” is one word, and so is “non-toxic”: half of it can say the opposite. Only the
# short words that French and Italian write before a vowel stand alone, as in l'argile.
_BEFORE_VOWEL = "[cdjlmst]|qu|jusqu|lorsqu|puisqu|un|[dn]ell|d?all|sull|quell"
_WORD, _JOINT = (
    re.compile(
        rf"{_pattern(groups)}|(?=\w)[{_JOINED}]"
        rf"|(?:{_BEFORE_VOWEL})(?='{_LETTER})|(?:non-)?{_LETTER}+(?:'{_LETTER}+)*"
        rf"|[{_MATHS}](?={_GAP}?[\d{_PART}{_MONEY}])|(?<=\d{_GAP})[{_MATHS}]"
    )
    for groups in (_COUNTED, _GROUPS)
)
# These say something without a word: ✅ and ❌, an arrow, or a star that leads to a
# condition. A party popper doesn't.
_MEANS = "✓✗👍👎🚫⛔🆓🔞➕➖➡⬅-⬇\u2190-\u21ff\U0001f53a-\U0001f53d"
_ONE_MARK = str.maketrans(dict.fromkeys("✅✔☑", "✓") | dict.fromkeys("❌✖✘☒❎", "✗"))
_SEEN = re.compile(rf"{_WORD.pattern}|[{_MEANS}]|(?<=[\w%])[*†‡+]")
# A letter with its accents, or all the space between two words.
_SIGN = re.compile("\\s+|.[\u0300-\u036f\uff9e\uff9f]*", re.S)
_ONE_SIGN = str.maketrans({"−": "-", "–": "-", "‐": "-", "‑": "-", "⁄": "/"})
_APOSTROPHE = str.maketrans(dict.fromkeys("’‘´`′ʼ＇", "'"))
_QUOTATION = str.maketrans(dict.fromkeys("“”„‟«»″＂", '"'))


def given(field, text):
    """What an ad says in one field, or nothing if it has none there."""
    return "" if not text or text == EMPTY[field] else text


def words(text):
    """Words only. Marks, case and spaces differ between an ad and a note about it."""
    return [word for word, *_ in _read(text)]


def _read(text, pattern=_WORD):
    """Each word in one spelling to compare, and where it starts and ends in the text.

    Only the first one is for looking up. Nobody ever sees it, because it can put an
    amount together in a way that the ad doesn't.
    """
    plain, places = [], []
    for sign in _SIGN.finditer(_composed(text)):
        new = _one_spelling(sign[0])
        plain.append(new)
        places += [sign.span()] * len(new)
    return [
        (
            _amount(hit) if hit["number"] else hit[0],
            places[hit.start()][0],
            places[hit.end() - 1][1],
        )
        for hit in pattern.finditer("".join(plain))
    ]


def _composed(text):
    """A letter with its accents as one sign. Places in a text count these."""
    return unicodedata.normalize("NFC", text)


def spelled(text):
    """A text with one kind of space and quotation mark. Any other sign can matter."""
    text = _composed(text).translate(_APOSTROPHE).translate(_QUOTATION)
    return " ".join(text.split())


def _one_spelling(sign):
    if sign.isspace():
        return "\u00a0" if sign in _FIRM else " "
    if _is_number(sign[0]):
        return sign
    new = unicodedata.normalize("NFKC", sign.translate(_APOSTROPHE))
    new = new.translate(_ONE_SIGN).casefold()
    return new.replace("i\u0307", "i")  # The Turkish İ.


def _is_number(sign):
    """If this is a number in one sign, or a raised one. A wide or a bold digit isn't."""
    kind = unicodedata.decomposition(sign).partition(">")[0]
    if not kind or kind in ("<wide", "<font", "<narrow", "<small"):
        return False
    new = unicodedata.normalize("NFKC", sign)
    return any(one.isdigit() or one in "+−=" for one in new)


def differences(one, two):
    """The words that two texts don't share, the way each of them shows them.

    A sign that says something counts as a word here.

    It says the same in both directions, so it always looks from the same side.
    """
    one, two = _composed(one), _composed(two)
    if one > two:
        return [(mine, theirs) for theirs, mine in differences(two, one)]
    mine, theirs = (_read(text.translate(_ONE_MARK), _SEEN) for text in (one, two))
    look = [[word for word, *_ in text] for text in (mine, theirs)]
    found = SequenceMatcher(None, *look, autojunk=False).get_opcodes()
    shown = lambda text, some: text[some[0][1] : some[-1][2]] if some else ""
    return [
        (shown(one, mine[a:b]), shown(two, theirs[c:d]))
        for kind, a, b, c, d in found
        if kind != "equal"
    ]


def _amount(hit):
    """An amount in one spelling: 20 € is €20, and 20 % is 20%."""
    after, before = (hit["after"] or "").strip(), (hit["before"] or "").strip()
    if after and re.fullmatch(f"[{_MONEY}]", after) and not before:
        before, after = after, ""
    # The space in a number stays: 2 500 can be two numbers. Only 2 ½ is always 2½.
    number = re.sub(f" (?=[{_PART}])", "", hit["number"].replace("\u00a0", " "))
    sign, more = (hit["sign"] or "").strip(), hit["more"] or ""
    return sign + before + number + after + more


def stand(quote, field):
    """If the whole words of a quote stand in a field, its pieces in that order.

    A person or a chat types a plain space where the ad has a firm one.
    """
    return any(
        _stand([[word for word, *_ in _read(p, pattern)] for p in pieces], field)
        for pieces in [re.split(r"…|\.\.\.", quote)]
        for pattern in (_WORD, _JOINT)
    )


def _stand(pieces, field):
    pieces, start = [piece for piece in pieces if piece], 0
    for piece in pieces:
        size = len(piece)
        places = range(start, len(field) - size + 1)
        place = next((n for n in places if field[n : n + size] == piece), None)
        if place is None:
            return False
        start = place + size
    return bool(pieces)


# English words that turn what comes after them. The first ones turn the next thing only,
# as in “no deposit”, and the others the rest of the clause, as in “we don't offer”.
_NO = {"no", "without", "zero", "except", "excluding", "excludes", "exclude", "nor"}
_NOT = {"not", "never", "cannot", "neither", "dont", "doesnt", "isnt", "cant", "wont"}
# “No obligation free trial” is still a free trial: people put these before an offer to
# say what it doesn't come with. So “no deposit refunds” is read wrong.
_ASKS = set(
    "obligation obligations risk deposit contract contracts commitment commitments"
    " hassle stress pressure fuss strings mess catch waitlist waitlists waiting worries"
    " experience".split()
)
_BEST = {"better", "easier", "greater", "finer", "safer", "quicker", "faster", "nicer"}
# “You don't pay more for a class” isn't about the class.
_PAYS = {"need", "require", "pay"}
# After these, “not” and “never” say something else: don't miss it, not only, no matter.
_IDIOM = set(
    "miss wait forget worry hesitate settle skip delay beat only just merely simply"
    " matter wonder one other regret".split()
)
_ENDS = {"and", "but", "so", "because", "while", "plus", "if", "when", "until", "then"}
# “No experience needed for your first class” isn't about the class. “No need for” is.
_ENDS_NO = set(
    "for on in at with by to from before after during than is are was were can will do"
    " does has have may get gets".split()
)
_FOR = {"need", "reason", "room", "chance"}
# Between a thing and the word that takes it back: “is currently not”.
_HELPS = set(
    "is are was were be been being has have can do does did will may to any yet also"
    " still now always longer".split()
)
_GONE = {"unavailable", "excluded", "expired"}
_OFFERED = set(
    "available included offered valid possible provided guaranteed applicable covered"
    " allowed accepted required needed necessary given free part apply applies include"
    " exist".split()
)
_BREAK = re.compile(r"[.!?;:…|•()\[\]\n—–]|\s-\s")


_STOPS = re.compile(r"[.!?;…|•\n]")  # Of these ends, the ones that end a sentence.


def _negates(word):
    return word in _NO or word in _NOT or word.endswith("n't")


def _reaches(look, no, at, listed):
    """If the word at `no` turns what starts at `at`, some words later."""
    after, then = look[no + 1 : at], look[no + 1 : no + 3]
    if {*then[:1]} & _IDIOM or then == ["go", "wrong"]:
        return False
    if look[no] in _NO:
        if {*then[:1]} & _BEST:
            return False
        if {*after[:1]} & _ASKS and not listed and not {"or", "nor"} & {*after}:
            return False
    if no and look[no - 1] == "why" or _ENDS & {*after}:
        return False
    only = look[no] in _NO and after[:1] != ["longer"]
    for n, word in enumerate(after):
        if only and word in _ENDS_NO and not (word == "for" and after[n - 1] in _FOR):
            return False
        # “You don't have to pay” is about paying. In “you don't need experience to
        # book”, the second part stands.
        if not only and n > 1:
            if word == "to" or word == "for" and after[0] in _PAYS:
                return False
    return True


def _taken_back(look):
    """Which of the words after a quote takes it back, as in “is currently not included”.

    Only if they say that there is no such thing. “Parents don't have time” takes no
    parents back.
    """
    turn = None
    for n, word in enumerate(look[:7]):
        if word in _GONE:
            return n if turn is None else None  # “Hasn't expired” is good news.
        if word in _OFFERED:
            return turn
        if word in _NOT or word.endswith("n't") or look[n : n + 2] == ["no", "longer"]:
            turn = n
        elif word not in _HELPS and not word.endswith("ly"):
            return None
    return None


def turned(quoted, text):
    """The clause of the ad that turns the meaning of a quote, or None.

    A quote can stand in the ad word for word and still say the opposite: “free trial” out
    of “No free trial available”. This looks for a few English words around it, up to the
    end of the clause. It doesn't understand the sentence, so a person decides. A quote
    that holds the turning word itself is honest, and so is another one that does.
    """
    text = _composed(text)
    read = _read(text)
    look = [word for word, *_ in read]
    gap = lambda n: text[read[n - 1][2] : read[n][1]]
    ends = {n for n in range(1, len(read)) if _BREAK.search(gap(n))}
    commas = {n for n in range(1, len(read)) if "," in gap(n)} - ends
    # “We don't, sadly, offer” is one clause.
    for n in sorted(commas):
        close = {n + 1, n + 2} & commas
        if (
            n in commas
            and close
            and (look[n - 1] in _NOT or look[n - 1].endswith("n't"))
        ):
            commas -= {n, min(close)}
    places, covered = [], set()
    for piece in (p for q in quoted for p in re.split(r"…|\.\.\.", q)):
        for pattern in (_WORD, _JOINT):
            mine = [word for word, *_ in _read(piece, pattern)]
            found = [
                (n, n + len(mine))
                for n in range(len(look) - len(mine) + 1 if mine else 0)
                if look[n : n + len(mine)] == mine
            ]
            if found:
                places += found
                for start, end in found:
                    covered.update(range(start, end))
                break
    for start, end in sorted(places):
        first = max((n for n in ends | commas if n <= start), default=0)
        last = min((n for n in ends | commas if n >= end), default=len(read))
        # “No deposit, refund or exchange” is one list, so its commas end nothing.
        sentence = max((n for n in ends if n <= start), default=0)
        close = min((n for n in ends if n >= end), default=len(read))
        listed = False
        if {"or", "nor"} & {*look[first:close]} and any(
            look[n] in _NO for n in range(sentence, first)
        ):
            short = sorted({sentence, *(c for c in commas if sentence < c < close)})
            parts = zip(short, [*short[1:], close])
            if all(b - a <= 4 for a, b in parts):
                first, last, listed = sentence, close, True
        before = [
            n
            for n in range(first, start)
            if _negates(look[n])
            and n not in covered
            and _reaches(look, n, start, listed)
        ]
        back = _taken_back(look[end:last])
        if back is None and last == end < len(look) and not _STOPS.search(gap(end)):
            # “Free trial (not available)” and “Free trial: not available”.
            after = min((n for n in ends | commas if n > end), default=len(read))
            back = _taken_back(look[end:after])
            last = last if back is None else after
        if before or back is not None and end + back not in covered:
            stop = read[last - 1][2]
            shown = text[read[first][1] : stop]
            return shown + ")" * ("(" in shown and text[stop : stop + 1] == ")")
    return None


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
