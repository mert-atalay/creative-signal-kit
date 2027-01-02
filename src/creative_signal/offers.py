"""What an ad shows about an offer, and if that is enough to count it.

A label can always say what somebody read: that is an observation. It only counts in a
group, a total or a brief if the ad's own words show the whole offer. So these checks
never read a meaning. They ask if the exact sentence stands in the ad, if somebody saw
every picture and heard every sound, and if each other line was named as a condition or
as something else. The same rules hold for every way to label.
"""

import html
import json
import re
from hashlib import sha256
from itertools import combinations
from unicodedata import category

from .evidence_basis import CALLED, COPY, VISUAL, card_headline, uninspected
from .offer_amounts import _places as _amount_places, _support, check_amounts, value
from .quotes import (
    given,
    left_out,
    locate,
    quotes,
    sentence_around,
    sentences,
    spelled,
    told,
    unfinished,
    unmarked,
    words,
)

POLICY = "offer-v5"  # A yes from a person is about these rules too.
WITHOUT = {"unclear", "inapplicable", "none"}
NOTED = {"ocr", "speech"}  # Notes that hold words from a picture or a sound.
# A quotation mark at the edge of a word, not the sign in “don’t” or “6’”.
_QUOTED = re.compile(r"[“”„«»\"]|(?<![\w])['‘‚‹](?=\w)|(?<=[^\W\d])['’›](?!\w)")
_AMOUNT = re.compile(r"\d\s?%|%\s?\d|\b[A-Z]{3}\s?\d|\d\s?[A-Z]{3}\b")
# A line that a label set aside can still take money off or limit the offer. These words
# only hold a label back until a person looked. What they say never gets into it.
_NUMBER = r"\d+(?:[.,]\d+)*"
_CODE = r"(?-i:[A-Z]{3})"
_SUM = (
    rf"(?:{_NUMBER}\s?(?:[%٪％$€£¥₺₹]|(?:percent|per cent|prozent|procent|TL|{_CODE})\b)"
    rf"|(?:[%٪％$€£¥₺₹]|\b{_CODE})\s?{_NUMBER})"
)
_SAVING = re.compile(
    r"\b(?:sav(?:e|es|ed|ings?)|spar\w*|économis\w*|ahorr\w*|risparmi\w*|bespaar\w*)"
    rf"(?:\s\w+){{0,3}}\s({_SUM})"
    rf"|({_SUM})(?:\s\w+){{0,2}}\s(?:off|discount\w*|savings?|rabatt\w*|rabais|remise"
    r"|réduction|descuento|desconto|sconto|korting|indirim\w*)\b"
    rf"|(?<!\w)[-−–]\s?({_NUMBER}\s?[%٪％])"
    rf"|^(?:up to\s)?({_NUMBER}\s?[%٪％])\W*$",
    re.I,
)
_GIVES = re.compile(
    r"\b(?:free|gratis|kostenlos\w*|kostenfrei\w*|gratuit\w*|ücretsiz|bedava)\b", re.I
)
_BUYS = r"(?:orders?|purchases?|baskets?|spend)"
_SOME = r"(?:\d|two\b|three\b|four\b|five\b)"
_LIMITS = re.compile(
    rf"\b{_BUYS}\s(?:over|above|of|from|at least|more than)\s\D{{0,5}}\d"
    rf"|\bminimum\s{_BUYS}\b|\bwhen you (?:buy|order|spend)\s\D{{0,8}}{_SOME}"
    rf"|\b(?:buy|order)\s{_SOME}\w*\sor\smore\b"
    rf"|\b(?:minimum|at least|over|above|more than)\s(?:[$€£¥₺₹]|{_CODE}\s)\s?\d"
    rf"|\bmin(?:\.|imum)?\s{_BUYS}|\bmin\.?\s{_SUM}|\borders?\s{_SUM}|^\W*from\s{_SUM}|{_SUM}\s(?:minimum|min)\b|\bspend\s(?:over\s|at least\s)?{_SUM}"
    r"|\b(?:members|subscribers|students|new customers|online|in[- ]store|first (?:order|purchase)"
    r"|today|app|days?|hours?|this week(?:end)?)[ -]only\b|\bonly (?:online|in[- ](?:store|app))\b"
    r"|^\W*(?:new customers|members|subscribers|students)\W*$|\bstudent id\b|\bexclud\w+"
    r"|\b(?:one|1|limit) per (?:customer|person|household|order)\b|\b(?:terms|conditions) apply\b|\bwhile (?:stocks?|supplies) lasts?\b"
    r"|\bfor (?:our )?(?:members|subscribers|students|new customers|first[- ]time \w+)\b"
    r"|\b(?:your|a|the|on) first (?:order|purchase)\b"
    r"|\b(?:until|till|ends?|expires?|valid)\s(?:(?:on|until|through|this)\s)?(?:\d|midnight\b"
    r"|tonight\b|tomorrow\b|(?:mon|tues|wednes|thurs|fri|satur|sun)day\b"
    r"|(?:jan|feb|mar|apr|may|june?|july?|aug|sept?|oct|nov|dec)[a-z]*\s\d)"
    # “Monday through Friday” and “Open through Sunday” are the hours of a shop.
    r"|(?<!day )(?<!mon )(?<!tue )(?<!tues )(?<!wed )(?<!thu )(?<!thurs )(?<!fri )(?<!sat )"
    r"(?<!sun )(?<!open )\b(?:through|thru|before)\s(?:tonight\b|tomorrow\b|\d+[/.]\d"
    r"|\d{1,2}(?:st|nd|rd|th)?\s(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)"
    r"|(?:mon|tues|wednes|thurs|fri|satur|sun)day\b"
    r"|(?:jan|feb|mar|apr|may|june?|july?|aug|sept?|oct|nov|dec)[a-z]*\s\d)"
    r"|(?<!dress )(?<!post )(?<!zip )(?<!qr )(?<!scan )(?<!area )\bcode:?\s(?-i:[A-Z][A-Z0-9]{2,})\b"
    r"|\b(?:with|use)(?: the)? code\b|\bmindest(?:bestell|einkauf)\w*|\bachat minimum\b"
    r"|\b(?:pedido|compra|ordine|acquisto)\sm[ií]nim[oa]\b|\b(?:en az|asgari)\s\D{0,3}\d",
    re.I,
)
# The same limits in the words that shops use in German, French, Spanish, Italian,
# Portuguese, Dutch and Turkish. A question too many costs less than a lost condition. For
# other groups, as in “nur für neue Gäste”, the labeller decides, as before.
_DAYS = (
    r"(?:montag|dienstag|mittwoch|donnerstag|freitag|samstag|sonnabend|sonntag|heute|morgen"
    r"|mitternacht|monatsende|ende)\b"
)
# “Ab 50 € Einkauf” is a minimum. “Kurse ab 120 €” is only what something else costs.
_OVER = r"(?:ab|dès|à partir de|a partir de|a partire da|vanaf)"
_FROM = (
    rf"(?:^\W*{_OVER}\s{_SUM}|\b{_OVER}\s{_SUM}\s(?:\w+\s|d['’])?"
    r"(?:\w*(?:einkauf|bestell|kauf|wert)\w*|achats?|compras?|pedidos?|spesa|acquist[io]"
    r"|bestedingen?|besteding|aankoop)\b)"
)
_MANY = rf"\d+\.?\s(?!{_CODE}\b|euros?\b|dollars?\b|franken\b|francs\b)[^\W\d_]{{3,}}"
_LIMITS_TOO = re.compile(
    r"\bnur\s(?:bis|ab|online|heute|im|in|am|an|mit|bei|noch|solange|neu)\b"
    r"|\b(?:neukund|stammkund|bestandskund|neumitglied|mitglieder|studierende|studenten"
    r"|abonnent)\w*\b|\bonline[- ]?shop\b"
    rf"|\b(?:bis|gültig|endet|gilt)\s(?:zum\s|am\s|bis\s|einschließlich\s|nur\s|für\s)*"
    rf"(?:\d{{1,2}}\.(?!\d{{3}})|{_DAYS})"
    rf"|{_FROM}|\bab\s(?:{_MANY}|zwei\b|drei\b|dem\b|der\b|einem\b|einer\b|[mds]einer?\b"
    rf"|{_DAYS})"
    r"|\bbei\s(?:\w+\s)?(?:bestellung|einkauf|kauf|abnahme|buchung)\b|\bmindest\w+"
    r"|\bsolange\s(?:der\s)?vorrat\b|\bmit\s(?:dem\s)?(?:gutschein|rabatt|aktions)?code\b"
    r"|\b(?:erste[mnrs]?|1\.)\s(?:bestellung|einkauf|box|buchung|besuch|monat)\b"
    r"|\b(?:pro|je)\s(?:person|kund\w*|haushalt|bestellung)\b|\bausgenommen\b|\bausgeschlossen\b"
    # French
    r"|\br[ée]serv[ée]e?s?\saux?\b|\bnouve(?:aux?|lles?)\s(?:client|membre|abonné)\w*\b"
    r"|\b(?:uniquement|seulement)\b|\bjusqu['’]au\b"
    rf"|\bdès\s{_MANY}|\bpremi[èe]re?\s(?:commande|achat|visite)\b"
    r"|\bpour les (?:membres|étudiants|abonnés)\b|\bavec le code\b|\bdans la limite\b|\bsauf\b"
    # Spanish, Italian and Portuguese
    r"|\b(?:s[oó]lo|s[óo]|apenas|somente|soltanto)\s(?:para|per|hasta|fino|até|en|online|hoy|oggi|hoje"
    r"|con|com)\b|\b(?:nuevos|nuovi|novos)\sclient\w+\b|\b(?:hasta el|fino al?|até o?)\s\d"
    r"|\bprim(?:er|era|o|a|eiro|eira)\s(?:compra|pedido|acquisto|ordine)\b"
    r"|\b(?:con el|con il|com o) c[óo]di(?:go|ce)\b|\bexcepto\b|\bexceto\b|\besclus\w+"
    # Dutch and Turkish
    r"|\balleen\s(?:voor|online|vandaag|met|in|bij)\b|\bnieuwe\sklanten\b"
    rf"|\b(?:t/m|tot|tot en met)\s\d|\beerste\s(?:bestelling|aankoop)\b"
    r"|\bmet\s(?:de\s)?(?:kortings)?code\b"
    r"|\b(?:sadece|yalnızca)\b|\byeni\s(?:müşteri|üye)\w*|\bilk\s(?:sipariş|alışveriş|üyeli)\w*"
    r"|\büzeri(?:ne|nde)?\b|\bkod(?:u|uyla)?\sile\b"
    r"|\b(?:ocak|şubat|mart|nisan|mayıs|haziran|temmuz|ağustos|eylül|ekim|kasım|aralık|pazar|cuma)"
    r"['’]?\w*\s(?:\w+\s)?kadar\b",
    re.I,
)
# Words that are a whole limit by themselves, inside the sentence of the offer.
_LIMITS_ALONE = re.compile(
    r"^\W*(?:members?|subscribers?|students?|teachers?|seniors?|newcomers?|customers?|online"
    r"|in-?store|today|tonight|tomorrow|weekdays|weekends|(?:mon|tues|wednes|thurs|fri|satur"
    r"|sun)days?|heute|morgen|wochentags)\W*$",
    re.I,
)

_INCLUDES = re.compile(
    r"^\W*(?:incl(?:\.|uding|udes?)?|inkl(?:\.|usive)?|inbegriffen|comprise?s?|y compris"
    r"|incluid[oa]s?|incluye|inclus[oaie]?s?|dahil)(?!\w)",
    re.I,
)


# “Nur noch 12 €” and “Ab 3 € pro Tasse” are what something costs.
_ONLY_PRICE = re.compile(
    rf"\b(?:nur|seulement|uniquement|sadece|yalnızca|s[oó]lo|apenas|soltanto|alleen|slechts)"
    rf"\s(?:noch\s|nog\s)?{_SUM}(?=\W*$|\s(?:pro|je|par|por|per|statt)\b)"
    rf"|^\W*{_OVER}\s{_SUM}\s(?:pro|je|par|por|per)\s"
    r"(?!\w*(?:bestell|einkauf|kauf|person|kopf|command|achat|personne|compra|pedido|ordine))",
    re.I,
)
_ONLY = re.compile(r"\bonly\b|^\W*(?:for|für|pour|para|per|voor)\s", re.I)


def _limits(line):
    return bool(_LIMITS.search(line) or _LIMITS_TOO.search(_ONLY_PRICE.sub(" ", line)))


# A bare “$20” is a price, but “$20 for teachers” can be the saving again with a limit.
_FOR_WHOM = re.compile(r"\b(?:for|with|when|if|only|less|vouchers?|get)\b", re.I)
# What can stand in a second copy of an offer without saying anything more.
_ADDS_NOTHING = frozenset(
    "a an the of on in at to up and or our your you all any every each this that is are be"
    " it get take enjoy now just extra off save saving savings discount discounts sale offer"
    " deal price free bis zu auf alle der die das und jusqu à sur tout tous les et hasta en"
    " todo todos y fino su tutto tutti e tot op van de en korting"
    " shop book learn more see come by for with here too also".split()  # Also the words of a button.
)
# “Spring sale” is a name. “Members sale” says who it's for.
_SALE = re.compile(
    r"\b(?!exclud|except|outside|clearance|final|not?\b|member|teacher|student|subscriber|customer|online|store|app\b|club|vip)[^\W\d_]+\ssale\b",
    re.I,
)
# Without a saving or a sale in the offer, such as for a free trial, this is about the sale.
_SALE_ENDS = re.compile(r"\bsale\s(?:ends?|expires?)\b", re.I)


def _clean(text):
    unseen = "[\u061c\u200b\u200e\u200f\u202a-\u202e\u2060\u2066-\u2069\ufeff\u00ad]"
    return re.sub(unseen, "", html.unescape(text or ""))


def _stands(said, text):
    """If exactly these words stand in a text.

    Capital letters and the shape of quotation marks don't matter here.
    """
    return any(
        locate(one, some, any_case=True)
        for one, some in (
            (said, text),
            (_QUOTED.sub('"', said), _QUOTED.sub('"', text)),
        )
    )


def _field(source, copy, part=None):
    if source == "headline" and part:
        return _clean(card_headline(copy, part))
    key, slot = COPY[source]
    return _clean(given(slot, copy.get(key)))


def _signs(text):
    """A sentence to compare: its words, and the signs that can turn them, as ❌ or ?."""
    text = _clean(text)
    # Tokenization may discard a standalone symbol such as a trailing dollar sign.
    marks = tuple(c for c in text if category(c) == "Sc" or c in "%٪％‰‱")
    return tuple(told(text)) + marks


def _cut_off(text):
    """If a text ends in three dots, also inside of quotation marks or brackets."""
    return bool(
        re.search(r"""(?:…|\.{3,})[\s"'»›”’）)\]}」』.!?。！？]*$""", _clean(text))
    )


def _pieces(condition):
    """The parts of a condition, which can stand in different places of the ad."""
    rows = re.split(r"\n|\s(?:…|\.{3})\s", _clean(condition))
    return [row.strip() for row in rows if row.strip()]


# Where the words stand


def _spots(cited):
    """OCR with a shared point in time. A persistent logo cannot join two scenes."""
    seen = [e for e in cited if e["source"] == "ocr" and e.get("box") is not None]
    result = []
    for part, time in dict.fromkeys((e["part"], e["start_ms"]) for e in seen):
        relevant = [
            e
            for e in seen
            if e["part"] == part
            and (
                (time is None and e["start_ms"] is None)
                or (
                    time is not None
                    and e["start_ms"] is not None
                    and e["start_ms"] <= time < e["end_ms"]
                )
            )
        ]
        result.append(
            (
                relevant,
                "\n".join(
                    _clean(piece) for e in relevant for piece in unmarked(e["note"])[0]
                ),
            )
        )
    return result


def _in_text(said, copy):
    """The whole sentences of the headline and the post text that hold these words."""
    texts = [_field(source, copy) for source in ("headline", "primary")]
    texts.extend(_clean(title) for title in copy.get("cards", ()))
    found = [sentence_around(_clean(said), text) for text in texts if said and text]
    return [*{_signs(one): one for one in found if one}.values()]


def _states(said, text):
    """If a text has exactly this sentence. “No free pouch” isn't “free pouch”."""
    around = sentence_around(_clean(said), text)
    return bool(around) and _signs(around) == _signs(said)


def _own_line(said, text, others):
    """If this sentence stands in a text, next to nothing but lines that the label names.

    “30% off mugs. 15% off for members.” has one full stop that could also belong to an
    abbreviation. The label copied both lines, so there they are two.
    """
    if _states(said, text):
        return True
    around, cut = sentence_around(_clean(said), text) or "", False
    for piece in others:
        for start, end in locate(piece, around, any_case=True):
            before, after = around[:start].rstrip(), around[end:]
            # A part of a sentence, such as “for members”, stays in.
            ends = not after or around[end - 1] in ".!?" or after[0] in ".!?"
            if before and before[-1] in ".!?" and ends:
                around, cut = before + " " * (end - len(before)) + after, True
    return cut and _signs(around.rstrip(" .")) == _signs(_clean(said).rstrip(" ."))


def _wrapped_claim(unit, tag, cited):
    """Only complete neighbouring OCR lines on one original still can wrap.

    Check original order as well as citation order. A missing intervening note
    cannot be hidden by omitting its ID or classifying it as unrelated.
    """
    lines = (tag.get("full_sentence") or "").strip().splitlines()
    if (
        len(lines) < 2
        or tag.get("source_kind") not in ("image", "both")
        or unit.get("format") != "static"
        or len(unit["parts"]) != 1
        or unit["parts"][0].get("media") != "image"
        or any(not line.strip() or _cut_off(line) for line in lines)
    ):
        return []
    ocr = [e for e in unit["vision"]["evidence"] if e["source"] == "ocr"]
    ids = [e["id"] for e in cited if e["source"] == "ocr"]
    text = [unmarked(e["note"])[1].strip() for e in ocr]
    for i in range(len(ocr) - len(lines) + 1):
        if text[i : i + len(lines)] != lines:
            continue
        # A preceding fragment can change the whole claim, even if uncited.
        if i and not text[i - 1].endswith((".", "!", "?", "。", "！", "？")):
            continue
        group = ocr[i : i + len(lines)]
        keys = [e["id"] for e in group]
        if keys[0] not in ids:
            continue
        start = ids.index(keys[0])
        if ids[start : start + len(keys)] != keys:
            continue
        if any(
            e["part"] != 1
            or not e.get("box")
            or e.get("start_ms") is not None
            or e.get("end_ms") is not None
            for e in group
        ):
            continue
        # The rows must share a column, run top to bottom and be separated
        # by no more than the taller of the two rows.
        boxes = [e["box"] for e in group]
        if any(
            min(a[2], b[2]) <= max(a[0], b[0])
            or b[1] < a[1]
            or b[1] - a[3] > max(a[3] - a[1], b[3] - b[1])
            for a, b in zip(boxes, boxes[1:])
        ):
            continue
        return keys
    return []


def _sources(vision, copy, covered=()):
    """Every text that an offer can depend on, with what to call it."""
    rows = [(CALLED[key], _field(key, copy)) for key in ("headline", "primary")]
    rows.extend(
        (f"the headline of card {n}", _clean(title))
        for n, title in enumerate(copy.get("cards", ()), 1)
    )
    button = _field("platform_cta", copy)
    if button:
        rows.append((CALLED["platform_cta"], button))
    parts = {row["part"] for row in (*vision["segments"], *vision["evidence"])}
    many = len(parts - {None}) > 1
    for e in vision["evidence"]:
        if e["id"] in covered:
            continue  # This exact OCR line is part of the verified whole sentence.
        pieces, whole = unmarked(e["note"])
        where = f"card {e['part']}" if many and e["part"] else "the picture"
        if e["source"] in NOTED:
            called = "the sound" if e["source"] == "speech" else where
            rows.append((called, _clean(whole)))
        elif e["source"] == "pixels":
            # A scene is described in somebody's own words. Quoted ones and amounts are
            # from the ad.
            rows += [(where, _clean(piece)) for piece in quotes(e["note"])]
            rows += [
                (where, _clean(one))
                for one in sentences(whole)
                if _AMOUNT.search(one) or any(category(s) == "Sc" for s in one)
            ]
    return [(called, text) for called, text in rows if text]


def _unstarred(text):
    """A condition without the star in front. With “*” or “**” it’s the same one."""
    return text.strip("*†‡ .").casefold()


def _open_lines(tag, sources):
    """The lines that the label doesn't explain, each with where it stands."""
    said, limits = _clean(tag.get("full_sentence")), _pieces(tag.get("condition"))
    others = [_clean(line) for line in tag.get("not_terms") or ()]
    named = {_signs(one) for one in (said, *limits, *others)}
    same = set(map(_unstarred, limits))
    found = {}
    for called, text in sources:
        for line in left_out([said, *limits, *others], text):
            # Only a sign that says nothing differs, as 🎉, or the star of a footnote.
            if _signs(line) in named or _unstarred(line) in same:
                continue
            found.setdefault(_signs(line) or line, (called, line))
    return [*found.values()]


def _copied_along(tag):
    """The sentences in the copy of the offer, if more than one isn't a condition.

    Nobody can tell from the words which of them is the offer. A line that doesn't limit
    it has no place there. A few words of it only count here if they go across a full
    stop, because then that is no end of a sentence, as in “inkl. Montage”.
    """
    said, limits = _clean(tag["full_sentence"]), _pieces(tag.get("condition"))
    lines = sentences(said)
    across = [
        one
        for one in map(_clean, tag.get("not_terms") or ())
        if not any(_stands(one, line) or _stands(line, one) for line in lines[:-1])
        and not _stands(one, lines[-1])
    ]
    rest = [one for one in left_out([*limits, *across], said) if words(one)]
    return rest if len(rest) > 1 else []


# If it's enough


def _doubt(tag, cited, unit, wrapped):
    """What is missing before this offer can count, or None. Only new evidence helps."""
    vision, copy = unit["vision"], unit["copy"]
    said, kind = (tag.get("full_sentence") or "").strip(), tag.get("source_kind")
    now, limits = tag.get("offers_now"), _pieces(tag.get("condition"))
    if now == "no":
        return "The labeller says that the ad doesn’t offer this now."
    if not now:
        return "The label doesn’t say if the ad offers this now."
    if not kind:
        return (
            "The label doesn’t say where the offer is, in the words or in the picture."
        )
    if not words(said):
        return "The label doesn’t give the sentence with the offer."
    if _cut_off(said):
        return "The sentence with the offer is cut off."
    if (
        kind in ("image", "both") and "\n" in said and not wrapped
        and not (kind == "both" and _in_text(said, copy))
        and not any(
            e["source"] == "ocr" and _states(said, unmarked(e["note"])[1])
            for e in cited
        )
    ):
        return "Check the whole offer in order on one picture, including every line."
    return (
        _unproven(said, kind, limits, cited, copy, tag.get("not_terms") or ())
        or _loose_condition(tag, limits, cited, unit)
        or _incomplete(tag, limits, cited, copy)
        or _unexplained(tag, vision, copy, wrapped)
        # What the labeller can correct comes before what only a person can settle.
        or _amount_gap(tag, said, limits, cited, copy, wrapped)
        or _unseen(unit)
        or None
    )


def _amount_gap(tag, claim, limits, cited, copy, wrapped):
    # The number must be in the named source as well as in the claim or condition.
    # Keep separate notes separate. Never borrow a number from an uncited field.
    excluded = [_clean(piece) for piece in tag.get("not_terms") or () if piece.strip()]

    # Remove excluded spans before looking for amounts. Keep the pieces apart:
    # joining their edges could manufacture a quote that never existed.
    def kept(line):
        # An unrelated headline can reappear inside the actual claim.
        # Exclude only the separately named source or complete sentence, not
        # every reuse of a substring in another field.
        whole = {spelled(s).rstrip(".!。").casefold() for s in sentences(line)}
        whole.add(spelled(line).rstrip(".!。").casefold())
        spans = sorted(
            span for piece in excluded
            if spelled(piece).rstrip(".!。").casefold() in whole
            for span in locate(piece, line, any_case=True)
        )
        pos = 0
        for start, end in spans:
            if start > pos:
                yield spelled(line[pos:start])
            pos = max(pos, end)
        if pos < len(line):
            yield spelled(line[pos:])

    # Each visual citation must itself share a card and moment with its claim.
    # An identical condition in a later, unrelated scene cannot supply its ID.
    glimpses = _spots(cited)
    related = {
        entry["id"]
        for group, text in glimpses
        if _states(claim, text)
        for entry in group
    }
    sources = {}
    for e in cited:
        source = e["source"]
        if source in COPY:
            sources[e["id"]] = list(kept(_field(source, copy, e.get("part"))))
        elif source in NOTED:
            if source == "ocr" and related and e["id"] not in related:
                continue
            sources[e["id"]] = [
                part for piece in unmarked(e["note"])[0] for part in kept(_clean(piece))
            ]
    # The checker needs sentence context around a quantity. Supply that context
    # only after every quote on this ID matches its own complete OCR line and
    # has a unique position in the whole claim. Never combine parts of an amount.
    if wrapped:
        whole = spelled(_clean(claim))
        for ref in wrapped:
            amounts = [
                spelled(a.get("quote") or "")
                for a in tag.get("amounts") or ()
                if a["evidence_id"] == ref
            ]
            if amounts and all(
                any(any(_amount_places(q, text)) for text in sources.get(ref, ()))
                and len(list(_amount_places(q, whole))) == 1
                for q in amounts
            ):
                sources[ref] = [whole]
    terms, shown = tag.get("amounts"), [_clean(claim), *limits]
    if again := [a for a in terms or () if _said_again(a, shown, excluded, sources)]:
        # A sale ad often says its offer in the picture and in the text. The second time
        # its line is under not_terms, and the same amount there adds nothing.
        terms = [a for a in terms if a not in again]
        is_ = lambda a: (a["role"], value(a["quote"]))
        others = [is_(a) for a in terms]
        if left := [a["quote"] for a in again if is_(a) not in others]:
            return (
                "Cite the amounts of the offer sentence itself, and leave"
                f" {' and '.join(f'“{one}”' for one in left)} out of amounts, because that"
                " line is under not_terms. If it’s a part of this offer, put the line into"
                " condition."
            )
    return check_amounts(tag | dict(amounts=terms), _clean(claim), limits, sources)


def _said_again(amount, shown, excluded, sources):
    """If an amount only stands in a line that the label put under not_terms."""
    quote = spelled(_clean(amount.get("quote") or ""))
    if not quote or amount["role"] == "restriction":
        return False
    here = sources.get(amount["evidence_id"], ())
    return not any(any(_support(quote, spelled(line), here)) for line in shown) and any(
        any(_amount_places(quote, spelled(line))) for line in excluded
    )


def _unproven(said, kind, limits, cited, copy, others=()):
    """Why the exact sentence doesn't stand where the label says, or None."""
    sentences_, spots = _in_text(said, copy), _spots(cited)
    in_picture = any(_states(said, text) for _, text in spots)
    seen = any(e["source"] in VISUAL for e in cited)
    if kind in ("image", "both") and not seen:
        return "The label doesn’t point to the place in the ad that shows the offer."
    if kind == "image" or (kind == "both" and in_picture and not sentences_):
        if not in_picture:
            return (
                "The picture does not establish the offer. Copy its exact words as ocr,"
                " with their place."
            )
        if kind == "both" and not any(
            _stands(limit, _field(source, copy)) for limit in limits for source in COPY
        ):
            return (
                "Only the picture has this offer. So the source is image, and not both."
            )
        return None
    if not sentences_:
        return "The sentence it gives isn’t in the headline or the post text."
    # Another sentence with the same words has to be explained, as every other line.
    others = [*limits, *map(_clean, others)]
    same = [
        one
        for one in sentences_
        if _signs(one) == _signs(said) or _own_line(said, one, others)
    ]
    if not same and len(sentences_) > 1:
        return (
            "The headline and the post text both say something about it. Copy the one"
            " sentence that states the offer."
        )
    if _cut_off((same or sentences_)[0]):
        return "The sentence with the offer is cut off."
    if not same:
        return (
            "The label only gives a part of what the ad says about it. Copy the whole"
            " sentence, with every sign in it."
        )
    supports = False
    for e in cited:
        if e["source"] not in COPY:
            continue
        field = _field(e["source"], copy, e.get("part"))
        pieces = [_clean(piece) for piece in quotes(e["note"])]
        if any(not _holds(piece, field) for piece in pieces):
            return "The quoted words aren’t in the cited field."
        if e["source"] != "platform_cta" and _own_line(said, field, others):
            supports |= not pieces or any(
                _holds(piece, _clean(said)) or _stands(_clean(said), piece)
                for piece in pieces
            )
    return None if supports else "The cited field doesn’t contain the offer sentence."


def _holds(piece, text):
    """If a quote stands in a text, or all its parts around an ellipsis do."""
    if _stands(piece, text):
        return True
    parts = [part for part in re.split(r"…|\.\.\.", piece) if part.strip()]
    return len(parts) > 1 and all(_stands(part, text) for part in parts)


def _loose_condition(tag, limits, cited, unit):
    """Why a condition doesn't belong to this offer, or None.

    The headline, the post text and the button are about the whole ad. Words in a
    picture only limit an offer in the same place.
    """
    condition, copy = tag.get("condition"), unit["copy"]
    if condition is not None and (not limits or _cut_off(condition)):
        return "The condition is missing or cut off."
    said, kind = tag["full_sentence"], tag["source_kind"]
    spots = _spots(cited)
    here = [text for _, text in spots if _states(said, text)]
    if not here and len(unit["parts"]) == 1 and unit.get("format") != "video":
        here = [text for _, text in spots]  # A post next to one still picture.
    noted = [_field(e["source"], copy, e.get("part")) for e in cited if e["source"] in COPY]
    noted += [_clean(piece) for e in cited for piece in (*quotes(e["note"]), e["note"])]
    noted += [text for _, text in spots]  # Some conditions go over two lines.
    for limit in limits:
        if any(_stands(limit, _field(source, copy)) for source in COPY):
            continue
        if kind != "text" and not any(_stands(limit, text) for text in noted):
            return (
                f"No note under its evidence_ids has this part of the condition: “{limit}”."
                " Add a note with these exact words and where they stand, or copy them as"
                " the ad has them."
            )
        if any(
            e["source"] == "headline" and e.get("part")
            and _states(said, title := _field("headline", copy, e["part"]))
            and _stands(limit, title)
            for e in cited
        ):
            continue
        if kind == "text":
            return (
                "The condition it gives isn’t in the ad’s words. If it’s in the picture,"
                " the source is both."
            )
        if not any(_stands(limit, text) for text in here):
            return (
                "The condition it gives stands in another place than the offer, such as on"
                " another card. The kit can’t tell if they belong together, so the offer"
                " stays a mention. If one place of the ad says both, use the offer and the"
                " condition from there. If the condition limits the offer, don’t move it to"
                " not_terms."
            )
    return None


def _incomplete(tag, limits, cited, copy):
    """Why nobody can tell where the offer ends, or None.

    Text that stops without any sign can miss its minimum or its date. Only who saw the
    ad can say that it doesn't. A missing amount stays missing, whatever anybody says.
    """
    said, ending = _clean(tag["full_sentence"]), tag.get("ending")
    if ending == "cut_off":
        return "The labeller says that the sentence with the offer is cut off."
    if ending == "unclear":
        return "The labeller couldn’t tell if the sentence with the offer is finished."
    if ending == "complete":
        return None
    texts = [_field(source, copy) for source in COPY if source != "platform_cta"]
    texts.extend(_clean(title) for title in copy.get("cards", ()))
    texts += [
        _clean(piece)
        for e in cited
        if e["source"] in NOTED
        for piece in unmarked(e["note"])[0]
    ]
    if any(unfinished(quote, text) for quote in (said, *limits) for text in texts):
        return (
            "The offer stops without a clear end, so a condition can be missing. Look"
            " at the ad again and say if the sentence is finished."
        )
    return None


def _unexplained(tag, vision, copy, wrapped):
    if along := _copied_along(tag):
        return (
            f"The label copied more than one sentence: {' · '.join(f'“{one}”' for one in along)}."
            " Copy only the sentence with the offer. Add each other line to condition if"
            " it limits the offer, or else to not_terms. If a full stop ends no sentence"
            " there, as in “Dr. Kim”, add those words to not_terms."
        )
    rows = _open_lines(tag, _sources(vision, copy, wrapped))
    if not rows:
        return None
    said = " · ".join(f"“{line}” in {called}" for called, line in rows[:3])
    more = f", and {len(rows) - 3} more" if len(rows) > 3 else ""
    noted = any(called not in CALLED.values() for called, _ in rows)
    return (
        f"The label doesn’t say if this limits the offer: {said}{more}. Add each line to"
        " condition or to not_terms. A line that only says the same offer"
        " again goes to not_terms. If it says more, such as a minimum, a date or for whom,"
        " put that part into condition."
        + (
            " Only if these are your own words and not the ad’s, leave them out of the note."
            if noted
            else ""
        )
    )


def _sums(text):
    """The percentages and the amounts of money in a text, each as a number."""
    found = set()
    for one in re.findall(_SUM, text, re.I):
        number = re.search(_NUMBER, one)[0]
        number = re.sub(r"[.,](?=\d{3}(?:\D|$))", "", number).replace(",", ".")
        percent = re.search(r"[%٪％]|per ?cent|prozent|procent", one, re.I)
        if number.count(".") < 2:
            found.add((float(number), bool(percent)))
    return found


def _without(line, pieces):
    """A line without these words of the ad, such as a condition that the label has."""
    # “Orders over $100” is the same condition as “on orders over $100”.
    short = [re.sub(r"^(?:on|with|for)\s", "", piece, flags=re.I) for piece in pieces]
    bare = [piece.strip("*†‡ .") for piece in pieces]
    for piece in [*pieces, *short, *filter(None, bare)]:
        for start, end in reversed([*locate(piece, line, any_case=True)]):
            line = line[:start] + " " + line[end:]
    return line


def _plain_words(text):
    """Its words without an ending for many, so “mug” and “mugs” are one."""
    return {
        word.removesuffix("s") if len(word) > 3 else word
        for word in re.findall(r"[^\W_]+", text.casefold())
    }


_PLACE = re.compile(
    r"\b(first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|\d+(?:st|nd|rd|th))"
    r"\s([^\W_]+)(?:\s([^\W_]+))?"  # “First class”, also “first free class”.
)
_NUMBERED = dict(zip("first second third fourth fifth sixth seventh eighth ninth tenth".split(),
                     "1st 2nd 3rd 4th 5th 6th 7th 8th 9th 10th".split()))


def _places(text, words_):
    """Which one of these things a text means, such as the tenth class.

    Each way to write it, as “first” and “1st”.
    """
    found = _PLACE.findall(text.casefold())
    said = {place for place, *things in found if _plain_words(" ".join(things)) & words_}
    both = {word: {word, n} for word, n in _NUMBERED.items()}
    both |= {n: {word, n} for word, n in _NUMBERED.items()}
    return set().union(*(both.get(place, {place}) for place in said))


def _ways(text):
    """Its amounts, each with what it is. “Save $20” and “it costs $20” aren't the same."""
    saved = _sums(" · ".join(map(" ".join, _SAVING.findall(text))))
    return {(amount, amount in saved or amount[1]) for amount in _sums(text)}


def _says_more(line, shown, known, offered):
    """If a line says the offer again and has something that the label doesn't have.

    “30% off with your first order” isn't only “30% off”. No list can hold every condition,
    so any other word is a reason to ask. `offered` are its amounts without the condition:
    a price that is as high as the minimum order isn't the offer again.
    """
    again = bool(_ways(line) & offered)
    if not again and _FOR_WHOM.search(line):
        again = bool(_sums(line) & {amount for amount, _ in offered})
    places = set()
    told_, here = _plain_words(shown), _plain_words(line)
    if not again and _GIVES.search(line) and _GIVES.search(shown):
        gives = _plain_words(" ".join(_GIVES.findall(f"{line} {shown}")))
        shared = here & told_ - gives - _ADDS_NOTHING
        # “Your tenth class is free too” is another gift than “Your first class is free”.
        here_, there = _places(line, shared), _places(shown, shared)
        again = bool(shared) and (not here_ or not there or bool(here_ & there))
        # “Your first class is free” next to “Free class today” has no condition in it.
        places = here_
    if not again:
        return False
    rest = re.sub(_SUM, lambda m: " " if _sums(m[0]) <= known else m[0], line, flags=re.I)
    rest = _SALE.sub(" ", _GIVES.sub(" ", rest))
    return bool(_plain_words(rest) - told_ - _ADDS_NOTHING - places)


def _part_of_it(line, tag, sources):
    """If a label set words of the offer’s own sentence aside that could limit it.

    A line that the ad has on its own too, such as its headline, is set aside as that line.
    """
    shown, limits = _clean(tag.get("full_sentence")), _pieces(tag.get("condition"))
    gives, whole = _GIVES.search(line), tag.get("full_sentence") or ""
    limit = _ONLY.search(line) or not gives and (_limits(line) or _LIMITS_ALONE.search(line))
    others = [one for one in tag.get("not_terms") or () if _signs(_clean(one)) != _signs(line)]
    own = _open_lines({**tag, "not_terms": others}, sources)
    if any(_signs(row) == _signs(line) for _, row in own):
        return False
    # “BECHER” next to the logo is the one of the picture, and “Becher” is in the offer.
    if not limit and line not in shown:
        return False
    line, cut = line.rstrip(" .!?"), lambda text: text.strip(" .!?…").casefold()
    if _plain_words(line) >= _plain_words(shown):
        return False  # The whole sentence once more.
    # The condition can have only a part of these words, such as the day and not for whom.
    if any(_stands(line, limit) for limit in limits):
        return False
    if limits and not _plain_words(_without(line, limits)) - _ADDS_NOTHING:
        return False
    if limit:
        return True
    address = rf"\w\.{re.escape(line)}(?!\w)|(?<!\w){re.escape(line)}\.\w"
    if _INCLUDES.match(line) or re.search(address, shown):
        return False  # What else there is, as in “inkl. Montage”, or a web address.
    # Somebody took a sign inside the sentence for its end, as in “4.99” or “Dr. Kim”.
    if cut(line) in map(cut, re.split(r"[.!?]", whole)):
        return False
    # “Your first class” and “is free for new guests” are two halves of the offer itself.
    # And “Kiln sale: 20% off” starts with a name.
    first, *rest = map(cut, re.split(r"[…:\n]", whole))
    if cut(line) == first or gives and cut(line) in rest:
        return False
    return bool(_plain_words(line) - _ADDS_NOTHING - {*re.findall(r"\d+", line)})


def _aside(tag, sources):
    """What a person has to know about lines that the label set aside, or None.

    Nobody can tell from the words if “Minimum order $30” is about this offer. Without the
    question, the offer would say more than the ad does. A yes is about all those lines, so
    the question names each of them.
    """
    shown, limits = _clean(tag.get("full_sentence")), _pieces(tag.get("condition"))
    every = " · ".join([shown, *limits])
    known = _sums(every)
    prices = sorted(number for number, percent in known if not percent)
    for low, high in combinations(prices, 2):  # “Was $30, now $24” is also “20% off”.
        known |= {(round(high - low, 2), False), (round(100 - 100 * low / high), True)}
    about_sale = bool(known) or re.search(r"\bsale\b", every, re.I)
    offered = _ways(_without(shown, limits))
    offered |= {(amount, True) for amount in known - _sums(every)}  # The same, worked out.
    others, terms, inside = [], [], []
    same = set(map(_unstarred, limits))
    for line in {_signs(_clean(one)): _clean(one) for one in tag.get("not_terms") or ()}.values():
        if _unstarred(line) in same:
            continue  # The condition once more, such as with one star instead of two.
        quote = f"“{' '.join(line.split())}”"
        if line.casefold().rstrip(" .!") in shown.casefold():
            # A full stop that ends no sentence, as in “1.5%” or “incl. delivery”. Other
            # words of the sentence can be its condition, as “after your 5. box”.
            if _part_of_it(line, tag, sources):
                inside.append(quote)
            continue
        if _sums(" · ".join(map(" ".join, _SAVING.findall(line)))) - known:
            others.append(quote)
        # “Free shipping on orders over $75” limits itself and nothing else. And a limit
        # that the label has already is in the offer.
        elif (
            _limits(_without(line, limits))
            and not _GIVES.search(_without(line, limits))
            and not (_SALE_ENDS.search(line) and not about_sale)
        ):
            terms.append(quote)
        elif _says_more(_without(line, limits), every, known, offered):
            terms.append(quote)
    said = []
    if inside:
        said.append(
            f"The sentence with the offer also says {' · '.join(inside)}. If that limits the"
            " offer, it belongs into condition. A yes means that the offer holds without it."
        )
    if others:
        which = "Which of the two" if len(others) == 1 else "Which of them"
        rest = "the other one" if len(others) == 1 else "the others"
        said.append(
            f"The ad names another saving too: {' · '.join(others)}. {which} is the offer"
            f" of this ad? A yes means the sentence above, without {rest}."
        )
    if terms:
        said.append(
            f"The ad also says {' · '.join(terms)}. If that limits this offer, it belongs"
            " into condition. A yes means that the offer holds without it."
        )
    return " ".join(said) or None


def _unseen(unit):
    from .problems import listed

    gaps = uninspected(unit["vision"], unit["parts"])
    return gaps and (
        f"Nobody said that they looked at all of {listed(gaps)}. So a condition can be"
        " missing."
    )


def _only_film(unit):
    """If all that nobody saw or heard belongs to a video. A person can watch that."""
    stills = [
        part
        for part in unit["parts"]
        if not (part["media"] == "video" if "media" in part else part["duration_ms"])
    ]
    return not uninspected(unit["vision"], stills)


WATCH = (
    "Nobody watched the whole video with its sound, so a condition can be missing. Watch it"
    " once. Say yes only if nothing {}in it limits this offer."
)


def offer(unit):
    """What a label says about an offer, and what is missing. None if it names none.

    `doubt` says why it doesn't count. With `ask`, a person can settle that by looking
    at the ad. Otherwise only another look with better evidence can.
    """
    vision = unit.get("vision") or {}
    tag = (vision.get("axes") or {}).get("offer_type")
    if not tag or tag["value"] in WITHOUT:
        return None
    copy = unit["copy"]
    anchors = {e["id"]: e for e in vision.get("evidence", ())}
    cited = [anchors[k] for k in tag.get("evidence_ids", ()) if k in anchors]
    said = (tag.get("full_sentence") or "").strip()
    wrapped = _wrapped_claim(unit, tag, cited)
    doubt = _doubt(tag, cited, unit, wrapped)
    ask = not doubt and tag.get("offers_now") == "unclear"
    if ask:
        doubt = "The labeller couldn’t tell if the ad offers this now."
    elif doubt and doubt == _unseen(unit) and tag["offers_now"] == "yes" and _only_film(unit):
        # An assistant sees stills of a video and hears nothing. The words are all there.
        doubt, ask = WATCH.format("else " * bool(_pieces(tag.get("condition")))), True
    if (ask or not doubt) and (aside := _aside(tag, _sources(vision, copy, wrapped))):
        doubt, ask = " ".join(filter(None, (doubt, aside))), True
    notes = [e["note"].strip() for e in cited]
    pieces = [piece for note in notes for piece in quotes(note)]
    sentence = said or " ".join(
        dict.fromkeys(s for piece in pieces for s in _in_text(piece, copy))
    )
    if tag.get("source_kind") != "image":  # Those words are in the picture.
        sentence = " ".join(_in_text(said, copy)) or sentence
    sentence = sentence or " … ".join(pieces or notes)
    details = [f"Condition · {limit}" for limit in _pieces(tag.get("condition"))]
    if said:
        for e in cited:
            if e["source"] in VISUAL:
                start = e.get("start_ms")
                time = f" at {start}–{e['end_ms']} ms" if start is not None else ""
                details.append(f"Part {e['part']}{time}")
    # A mention only describes the ad. It gives no spend and no brief to an offer.
    mentioned = bool(wrapped) or bool(said) and any(
        _stands(_clean(said), text)
        for text in (
            *(_field(e["source"], copy, e.get("part")) for e in cited if e["source"] in COPY),
            *(_clean(unmarked(e["note"])[1]) for e in cited if e["source"] == "ocr"),
        )
    )
    return dict(
        sentence="\n".join([sentence, *dict.fromkeys(details)]),
        key=key(unit),
        doubt=doubt,
        ask=ask,
        mentioned=mentioned,
    )


def key(unit):
    """What a person's yes to an offer, or to no offer, is about.

    That is everything they could have looked at. The confidence, the names of the notes
    and their order can change without another question.
    """
    vision, copy = unit["vision"], unit["copy"]
    tag = vision["axes"]["offer_type"]
    cited = set(tag.get("evidence_ids", ()))
    line = lambda text: spelled(_clean(text)).casefold()
    notes = {
        json.dumps(
            [
                e["source"],
                e.get("part"),
                [round(n, 2) for n in e.get("box") or ()],
                e.get("start_ms"),
                e.get("end_ms"),
                spelled(e["note"]),
            ]
        )
        for e in vision["evidence"]
        if e["id"] in cited or e["source"] in NOTED
    }
    looked = {
        json.dumps([row["surface"], row["part"], row["state"]])
        for row in vision.get("inspection") or ()
    }
    refs = {e["id"]: e for e in vision["evidence"]}
    # Bind to the source itself. Local evidence names can change on a re-read.
    amounts = sorted(
        json.dumps(
            [
                a["role"],
                a["quote"],
                {k: v for k, v in refs.get(a["evidence_id"], {}).items() if k != "id"},
            ],
            sort_keys=True,
        )
        for a in (tag.get("amounts") or [])
    )
    identity = [
        POLICY,
        amounts if "amounts" in tag else None,
        [copy.get(field) for field, _ in COPY.values()],
        [part.get("sha256") for part in unit["parts"]],
        tag["value"],
        tag.get("source_kind"),
        tag.get("offers_now"),
        line(tag.get("full_sentence")),
        [line(piece) for piece in _pieces(tag.get("condition"))],
        tag.get("ending") or "complete",  # Without one, no yes is asked for a cut line.
        sorted({line(one) for one in tag.get("not_terms") or ()}),
        sorted(looked),
        sorted(notes),
    ]
    if copy.get("cards"):
        identity.append(copy["cards"])
    raw = json.dumps(identity, separators=(",", ":")).encode()
    return sha256(raw).hexdigest()[:12]
