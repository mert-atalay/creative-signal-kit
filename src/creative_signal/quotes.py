"""Which words a note quotes, and if they stand in the ad.

Labels that rest on the ad's words have to quote them, so a quote that is overlooked or
read as something else would be a claim that nobody checked.
"""

import html
import re
import unicodedata
from difflib import SequenceMatcher
from functools import lru_cache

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
MONEY = "$¢£¤¥֏؋৳฿៛\u20a0-\u20cf"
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
        rf"(?P<before>[{MONEY}]{_GAP}?)?"
        rf"(?P<number>(?:(?<![\w.])\.)?(?:{groups}"
        rf"|\d+(?:{_GAP}?[{_PART}]|{_GAP}\d+/\d+(?![\d/]))|\d+[{_RAISED}]*"
        rf"|[{_RAISED}]+/[{_RAISED}]+|[{_PART}])"
        rf"(?:[.,٫٬:/'\-+×][\d{_RAISED}]+)*{_LETTER}*(?:'{_LETTER}+)?)"
        rf"(?P<after>{_GAP}?[%‰°٪％]|{_GAP}?[{MONEY}](?!{_GAP}?\d)|[万億千百]*[円元圓])?"
        r"(?P<more>[+×](?!\w))?"
    )


# “Can't” is one word, and so is “non-toxic”: half of it can say the opposite. Only the
# short words that French and Italian write before a vowel stand alone, as in l'argile.
_BEFORE_VOWEL = "[cdjlmst]|qu|jusqu|lorsqu|puisqu|un|[dn]ell|d?all|sull|quell"
_WORD, _JOINT = (
    re.compile(
        rf"{_pattern(groups)}|(?=\w)[{_JOINED}]"
        rf"|(?:{_BEFORE_VOWEL})(?='{_LETTER})|(?:non-)?{_LETTER}+(?:'{_LETTER}+)*"
        rf"|[{_MATHS}](?={_GAP}?[\d{_PART}{MONEY}])|(?<=\d{_GAP})[{_MATHS}]"
    )
    for groups in (_COUNTED, _GROUPS)
)
# These say something without a word: ✅ and ❌, an arrow, or a star that leads to a
# condition. A party popper doesn't.
_MEANS = "✓✗👍👎🚫⛔🆓🔞➕➖➡⬅-⬇\u2190-\u21ff\U0001f53a-\U0001f53d"
_ONE_MARK = str.maketrans(dict.fromkeys("✅✔☑", "✓") | dict.fromkeys("❌✖✘☒❎", "✗"))
_SEEN = re.compile(rf"{_WORD.pattern}|[{_MEANS}]|(?<=[\w%])[*†‡+]")
_TOLD = re.compile(rf"{_SEEN.pattern}|[?？؟()\[\]…*†‡]|\.\.\.")
# A letter with its accents, or all the space between two words.
_SIGN = re.compile("\\s+|.[\u0300-\u036f\uff9e\uff9f]*", re.S)
_ONE_SIGN = str.maketrans({"−": "-", "–": "-", "‐": "-", "‑": "-", "⁄": "/"})
_APOSTROPHE = str.maketrans(dict.fromkeys("’‘´`′ʼ＇", "'"))
_QUOTATION = str.maketrans(dict.fromkeys("“”„‟«»″＂", '"'))


_FIELD = re.compile(r"\{\{[^{}]*\}\}")


def from_catalog(text):
    """If Meta fills in all of a text from a product catalog, as “{{product.name}}”.

    The file has the name of the field there, and nobody knows the words people saw.
    """
    rest, fields = _FIELD.subn(" ", text or "")
    return bool(fields) and not re.search(r"\w", rest)


def given(field, text):
    """What an ad says in one field, or nothing if it has none there."""
    return "" if not text or text == EMPTY[field] else text


def words(text):
    """Words only. Marks, case and spaces differ between an ad and a note about it."""
    return [word for word, *_ in _read(text)]


def told(text):
    """The words of a text and the signs that can turn them, in order.

    Other signs, such as a dash, a 🎉 or one that nobody sees, say nothing.
    """
    text = re.sub("[\u200b-\u200f\u2060\ufe0e\ufe0f\ufeff\u00ad]", "", spelled(text))
    return [hit.group().casefold() for hit in _TOLD.finditer(text.translate(_ONE_MARK))]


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
    if after and re.fullmatch(f"[{MONEY}]", after) and not before:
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


# Where a sentence can end: at its own sign, which needs no space after it in some
# scripts, or at a line break.
_CLOSE, _OPEN = "[\"'”’»)\\]]*", "[\"'“„‘«(\\[¿¡]*"
_END = re.compile(
    rf"(?P<own>[。！？।؟۔]+{_CLOSE}\s*)|(?P<sign>[.!?…]+){_CLOSE}\s+|\s*\n\s*"
)


# A German noun has a capital letter also in the middle of a sentence. So the full stop of
# “nach deinem 3. Kurs” or “am 26. Dezember” ends nothing. “Ages 5 to 12. Book now.” does.
_BEFORE = (
    r"\b(?:de[rmns]|die|das|zu[mr]|am|im|vom|beim|[mdsk]?ein(?:e[mnrs]?)?|unser(?:e[mnrs]?)?"
    r"|eure?[mnrs]?|ihr(?:e[mnrs]?)?|(?:jed|dies)e[mnrs]?)\s"
)
_ORDINAL = re.compile(rf"{_BEFORE}\d{{1,3}}$", re.I)
# “Kinder bis 12. Jetzt buchen.” are two sentences, and “bis 24. Dezember” is a day. So after
# these words, and after nothing at all, what follows the number decides.
_MAYBE = re.compile(
    r"(?:\b(?:bis|ab|seit|nach|vor|und|oder|montag|dienstag|mittwoch|donnerstag|freitag|samstag"
    r"|sonntag),?\s|^\W*|[-–—]\s?)\d{1,3}$",
    re.I,
)
_NTH = re.compile(
    r"(?:Januar|Jänner|Februar|März|April|Mai|Juni|Juli|August|September|Oktober|November"
    r"|Dezember|Jan\.|Feb\.|Apr\.|Aug\.|Sept?\.|Okt\.|Nov\.|Dez\.|Advent|Tag|Woche|Monat|Jahr"
    r"|Box|Bestellung|Lieferung|Einkauf|Kauf|Artikel|Produkt|Stück|Paar|Flasche|Paket|Person"
    r"|Kind|Gast|Besuch|Termin|Kurs|Stunde|Buchung|Mal|Platz)(?![^\W\d_])"
)


def _counted(before, after):
    """If the full stop behind this number only makes it “the third”, as in German."""
    if _ORDINAL.search(before):
        return True
    return bool(_MAYBE.search(before) and _NTH.match(after))



def _sentences(text):
    """Where each sentence of a text starts and ends.

    Apart from the German numbers above, it needs no list of words, so it works the same in
    every language. A small letter goes on with the sentence, as after “incl.” or in a line
    that is only wrapped.
    """
    start = 0
    for hit in _END.finditer(text):
        after = re.compile(_OPEN).sub("", text[hit.end() :], count=1)[:1]
        number = hit["sign"] == "." and "\n" not in hit[0] and after.isdigit()
        link = "\n" in hit[0] and re.match(r"https?://|www\.", text[hit.end() :])
        if hit["sign"] == ".":
            number |= _counted(text[start : hit.start()], text[hit.end() :])
        if hit["own"] or link or not (after.islower() or number):
            yield start, hit.end()
            start = hit.end()
    yield start, len(text)


def _places(quote, text):
    """Every place where the whole words of a quote stand, its pieces in that order."""
    pieces = [piece for piece in re.split(r"…|\.\.\.", quote) if words(piece)]
    for pattern in (_WORD, _JOINT):
        field = _read(text)
        said = [[word for word, *_ in _read(piece, pattern)] for piece in pieces]
        for n in range(len(field)):
            place, spans = n, []
            for piece in said:
                size, last = len(piece), len(field) - len(piece) + 1
                look = [n] if not spans else range(place, last)
                same = lambda at: [w for w, *_ in field[at : at + size]] == piece
                at = next((at for at in look if same(at)), None)
                if at is None:
                    break
                spans.append((field[at][1], field[at + size - 1][2]))
                place = at + size
            if spans and len(spans) == len(said):
                yield spans[0][0], spans[-1][1]


# Nobody sees these. Next to one, a word can go on without a sign of it.
_UNSEEN = "\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufe0e\ufe0f\ufeff\u00ad"
_HYPHEN = "-‐‑"


def locate(quote, text, any_case=False):
    """Every place in a text where exactly this quote stands, as (start, end).

    Whole words only: “it won” isn't in “it won't last”, 5 isn't in 7.5 or 5%, and
    “toxic” isn't in “non-toxic”. Only the kind of space and the style of quotation marks
    can differ, and with `any_case` also capital letters. A full stop at the end of the
    quote can be missing in the text, but no sign that says something, such as ? or 🆓.
    """
    base, back = _origins(text)
    quote = _composed(quote).strip()
    inside = [(a, b) for _, a, b in _field(quote)]
    if not inside:
        return _bare_signs(quote, base, back)
    first, last = inside[0][0], inside[-1][1]
    core, field, found = _exact(quote[first:last]), _field(base), []
    for pattern in (_WORD, _JOINT):
        said = [word for word, *_ in _read(quote, pattern)]
        for n in range(len(field) - len(said) + 1):
            if [word for word, *_ in field[n : n + len(said)]] != said:
                continue
            start, end = field[n][1], field[n + len(said) - 1][2]
            here = base[start:end]
            if _exact(here) != core or _goes_on(base, start, end):
                continue
            if not any_case and _typed(here) != _typed(quote[first:last]):
                continue
            start, one = _reach(quote[:first][::-1], base[:start][::-1], start, -1)
            end, two = _reach(quote[last:], base[end:], end, 1)
            if one and two:
                found.append((back[start][0], back[end - 1][1]))
    return sorted(set(found))


@lru_cache(maxsize=4096)
def _field(text):
    return tuple(_read(text))


def _origins(text):
    """The text with whole letters, and where each of them is in the original."""
    new, back = [], []
    for hit in re.finditer("(?s).[\u0300-\u036f\u1160-\u11ff\u3099\u309a]*", text):
        one = _composed(hit[0])
        new.append(one)
        back += [hit.span()] * len(one)
    whole = "".join(new)
    if whole != _composed(text):  # Rare marks that join across letters.
        return text, [(n, n + 1) for n in range(len(text))]
    return whole, back


def _exact(text):
    """A quote to compare sign by sign, without how somebody typed it."""
    text = re.sub(f"[{_UNSEEN}]", "", text).translate(_QUOTATION)
    text = "".join(_one_spelling(sign[0]) for sign in _SIGN.finditer(text))
    return " ".join(text.split())


def _typed(text):
    """The capital letters of a text, in order."""
    return [sign for sign in unicodedata.normalize("NFKC", text) if sign.isupper()]


def _goes_on(text, start, end):
    """If the word before or after goes on: in a hyphenated word, or unseen."""
    for part, step in ((text[:start][::-1], -1), (text[end:], 1)):
        hidden = re.match(f"[{_UNSEEN}]+", part)
        next_ = part[hidden.end() :] if hidden else part
        # A sign nobody sees doesn't end a word, a number or a price.
        if hidden and re.match(rf"{_LETTER}|\s?[%‰]|[.,]\d", next_):
            return True
        # A joiner can be on either side of an apostrophe or hyphen. Leave
        # ordinary elisions such as l'argile to the word matcher.
        if (hidden or re.match(f".[{_UNSEEN}]", next_)) and re.match(
            rf"['{re.escape(_HYPHEN)}][{_UNSEEN}]*{_LETTER}",
            next_.translate(_APOSTROPHE),
        ):
            return True
        edge = text[start] if step < 0 else text[end - 1]
        if (
            next_[:1] in _HYPHEN
            and next_[:1]
            and re.match(_LETTER, next_[1:2])
            and re.match(_LETTER, edge)
        ):
            return True
    return False


def _reach(more, text, at, step):
    """How far the signs around the words of a quote go on in the text."""
    n = 0
    for sign in more:
        if sign.isspace() or re.match(f"[{_UNSEEN}]", sign):
            continue
        here = n
        while here < len(text) and (
            text[here].isspace() or re.match(f"[{_UNSEEN}]", text[here])
        ):
            here += 1
        if here < len(text) and _exact(text[here]) == _exact(sign):
            n = here + 1
        elif says(sign):
            return at, False
    return at + step * n, True


def in_context(quote, text):
    """The whole sentences around each place where exactly this quote stands.

    If there is more than one, nobody can tell which sentence it is from. One can say
    yes and the other one no.
    """
    text, found = _composed(text), {}
    for first, last in locate(quote, text):
        rows = [text[a:b] for a, b in _sentences(text) if a < last and b > first]
        said = " ".join(" ".join(rows).split())
        # A comma or an emoji can change the meaning of otherwise identical words.
        found[said] = None
    return list(found)


def says(sign):
    """If a sign can say something: a letter, a number, a symbol, ? or a star.

    A full stop, a dash or a quotation mark only sets words apart.
    """
    kind = unicodedata.category(sign)
    if sign == "|" or kind in ("Sk", "Mn", "Me") and ord(sign) in range(0xFE00, 0xFE10):
        return False
    return kind[0] in "LN" or kind in ("Sm", "Sc", "So") or sign in "?？؟…*†‡%‰٪"


def _bare_signs(quote, base, back):
    """The places of a quote without any word, such as 🎉."""
    signs = [s for s in quote if says(s)]
    if not signs:
        return []
    places = [(n, s) for n, s in enumerate(base) if says(s)]
    size = len(signs)
    return [
        (back[places[n][0]][0], back[places[n + size - 1][0]][1])
        for n in range(len(places) - size + 1)
        if [s for _, s in places[n : n + size]] == signs
    ]


def left_out(pieces, text):
    """The sentences of a text with anything that none of these pieces holds.

    Each piece counts where it stands and nowhere else. An ellipsis doesn't count for
    what it skips.
    """
    seen = [False] * len(text)
    for piece in pieces:
        find = lambda some: locate(some, text, any_case=True)
        parts = [piece] if find(piece) else re.split(r"…|\.\.\.", piece)
        for start, end in (span for part in parts for span in find(part)):
            seen[start:end] = [True] * (end - start)
    return [
        " ".join(text[start:end].split())
        for start, end in _sentences(text)
        if any(not seen[n] and says(text[n]) for n in range(start, end))
    ]


def sentences(text):
    """The sentences of a text that have a word."""
    found = [text[start:end].strip() for start, end in _sentences(text)]
    return [one for one in found if words(one)]


def unmarked(note):
    """What a note copies piece by piece, and all of it without the marks around those.

    A note without any marks is a copy as a whole.
    """
    pieces, at = quotes(note), 0
    if not pieces:
        return [html.unescape(note)], html.unescape(note)
    whole = html.unescape(note).translate(_SAME)
    whole = _TWO.sub(lambda hit: f"«{next(filter(None, hit.groups()))}»", whole)
    for piece in pieces:
        start = whole.index(piece, at)
        at = start + len(piece)
        whole = f"{whole[: start - 1]} {piece} {whole[at + 1 :]}"
    return pieces, whole


def covers(notes, text):
    """If the quotes in these notes hold a whole text, from its first to its last word.

    A long text can be quoted as its beginning, … and its end. Each side then needs three
    words, so a word that stands anywhere can't stand for the rest.
    """
    text, pieces = _composed(html.unescape(text)), []
    if not words(text):  # Only signs, such as 🎉. Then the signs are the text.
        bare = "".join(text.split())
        return any(bare == "".join(p.split()) for note in notes for p in quotes(note))
    for note in notes:
        said = quotes(note)
        # A note with words that aren't there can't show that somebody read this text.
        if all(stand(piece, words(text)) for piece in said):
            pieces += said
    field, seen = _read(text), set()
    for piece in pieces:
        parts = [part for part in re.split(r"…|\.\.\.", piece) if words(part)]
        spans = [span for part in parts for span in _places(part, text)]
        if len(parts) > 1 and all(len(words(part)) >= 3 for part in parts):
            first, last = ([*_places(part, text)] for part in (parts[0], parts[-1]))
            spans.append((min(first)[0], max(last)[1]))
        for start, end in spans:
            seen |= {n for n, (_, a, b) in enumerate(field) if start <= a and b <= end}
    return bool(pieces) and len(seen) == len(field)


# What can stand after the sign that ends a sentence, or can't be seen.
_AFTER = re.compile(
    "[\\s\"'”’»›)\\]}」』\u200b-\u200f\u2060\ufe0e\ufe0f\ufeff\u00ad]+$"
)
_ENDS = set(".!?…。！？।॥؟۔։።՜՞‼⁇⁈⁉")


def ended(text):
    """If a text has a sign that it is finished: a mark, a symbol such as 🎉, or a number.

    “Free class if you order at least” has none. It needs no list of words for that.
    """
    text = _AFTER.sub("", text).rstrip("🏻🏼🏽🏾🏿")  # The color of a hand is no sign.
    text = _AFTER.sub("", text)
    if not text:
        return True
    last = text[-1]
    if last in "%‰٪":
        return text[-2:-1].isnumeric() or text[-3:-2].isnumeric()
    if last in _POINTS:
        return False
    symbol = unicodedata.category(last) in ("So", "Sk", "Me")
    return last in _ENDS or last.isnumeric() or symbol


# Signs that point at what comes next. They end nothing.
_POINTS = set("👉👇👈👆☞☛☟➡⬇⬅⬆↓→←↑➔➜➤►▶▼🔽⤵")


# Lines at the end of a post that add no sentence: hashtags, names and links.
_LABELS = re.compile(
    r"(?:\s+(?:[#＃@]\w[\w.-]*|https?://\S+|www\.\S+)(?:\s+[^\w\s]+)*)+\s*$"
)


def unfinished(quote, text):
    """If a quote is the last thing a text says, and no sign ends it.

    With another sentence after it, only who saw the ad can tell. That is `ending`.
    """
    text, quote = _LABELS.sub("", text), _LABELS.sub("", quote)
    return closes(quote, text) and not ended(text)


def closes(quote, text):
    """If these are the last words of a text."""
    said, field = words(quote), words(text)
    return bool(said) and field[-len(said) :] == said


def sentence_around(quote, text):
    """The whole sentences that hold a quote, the way the ad has them, or None.

    If it stands in more than one place, all of them come back. One can say yes and the
    other one no.
    """
    text, found = _composed(text), {}
    places = [*_places(quote, text)]
    for start, end in _sentences(text):
        if any(first < end and last > start for first, last in places):
            said = " ".join(text[start:end].split())
            found.setdefault(spelled(said).casefold(), said)
    return " ".join(found.values()) or None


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
