"""Prices, discounts, dates and promises in a draft, next to what the brand approved.

It finds exact words, numbers and dates, and names the sentence each one stands in. What a
picture or a sentence means without saying it is for a person to read. Nothing here says
that a claim is true, or that a law or a platform allows it.
"""

import re
from datetime import date, timedelta

from .contracts import NOT_WRITTEN
from .problems import listed
from .quotes import EMPTY, MONEY, given, locate, quotes, sentences, words
from .review import clean, says

ADD = (
    "No approved claims are saved yet, so the kit can’t say which promises of this ad have"
    " a source. Say “Add my brand rules” to your assistant, or run brand-rules. Each claim"
    " needs its exact words, what proves it and until when."
)
CATALOG_WORDS = (
    "The words of this ad come from your product catalog, and your files don’t have them. So"
    " nobody checked them for prices, discounts or promises."
)
QUIET = "The kit found no price, discount, deadline, superlative or promise in the words."
READ = (
    "The kit only finds exact words. It knows the usual English ones, and in a few other"
    " languages those for a saving, a gift and a last day. What the picture"
    " or a sentence says between the lines is for a person to read."
)
ASK = (
    "Read each of these sentences and the picture. If one promises a result, a comparison"
    " or a date without one of the words above, quote it and ask the person what proves"
    " it. Don’t decide that yourself, and don’t call a claim true or allowed."
)
NAMES = dict(
    price="Price",
    discount="Discount",
    deadline="Deadline",
    superlative="Superlative",
    promise="Promise",
)
STATES = dict(
    covered="Approved words",
    source="Ask for a source",
    rule="Against a brand rule",
)
PLACES = dict(headline="headline", text="post text", button="button", picture="picture")
NAMED = 6  # So many words fit into one question.
MOST = 12  # An ad with more is a page. The reply says how many are left out.

_MONTHS = (
    "January February March April May June July August September October November December"
).split()
_MONTH = "|".join(
    rf"{name}|{name.upper()}|{name[:3]}\.?|{name[:3].upper()}\.?" for name in _MONTHS
)
_MONTH += r"|Sept\.?|SEPT\.?"
_DAY = r"\d{1,2}(?:st|nd|rd|th)?"
_TO = r"\s?(?:-|–|—|to|until|through)\s?"
_YEAR = r"(?:,?\s(?P<year>20\d\d)(?!\d))?"
# The month has a capital letter, because “may” and “march” are also other words.
_DATES = (
    re.compile(r"(?<!\d)(?P<year>20\d\d)-(?P<month>\d\d)-(?P<day>\d\d)(?!\d)"),
    re.compile(
        rf"\b(?P<month>{_MONTH})\s(?:{_DAY}{_TO}(?:(?P<other>{_MONTH})\s)?)?"
        rf"(?P<day>{_DAY})(?![\d:%]){_YEAR}"
    ),
    re.compile(
        rf"(?<![\d.,])(?:{_DAY}(?:\s(?:{_MONTH}))?{_TO})?(?P<day>{_DAY})\s(?:of\s)?"
        rf"(?P<month>{_MONTH})\b{_YEAR}"
    ),
)
# 12/15, 15/12/2026 or 15.12.2026. Without a year it can be a part of something, such as
# 1/2, so then a word such as “until” has to stand in front.
_NUMERIC = re.compile(
    r"(?<![\d/.,])(?P<a>\d{1,2})(?P<s>[./])(?P<b>\d{1,2})"
    r"(?:(?P=s)(?P<year>20\d\d|\d\d)(?![\d/]))?(?![\d/])"
)
_UNTIL = re.compile(
    r"\b(?:until|till|by|before|through|ends?|ending|expires?|valid)\s(?:on\s|until\s)?$",
    re.I,
)
_SALE = "sale|offer|offers|deal|deals|special|specials|prices"
_WHOLE = re.compile(rf"\b(?:(?i:this)\s(?P<a>{_MONTH})|(?P<b>{_MONTH})\s(?i:{_SALE}))\b")
_BEGINS = re.compile(
    r"\b(?:since|from|starts?|starting|started|opens?|opened|opening|founded|est\.?"
    r"|established|as of|after|born)\s(?:on\s)?$",
    re.I,
)
_SEASON = re.compile(
    r"\b(?:this\s(?P<a>spring|summer|autumn|fall|winter)"
    rf"|(?P<b>spring|summer|autumn|fall|winter)\s(?:{_SALE}))\b",
    re.I,
)
_LAST = dict(spring=(6, 20), summer=(9, 22), autumn=(12, 20), fall=(12, 20), winter=(3, 19))
LATE = 92  # A season or a feast that ended longer ago is more likely the next one.

_WEEKDAY = "(?:mon|tues|wednes|thurs|fri|satur|sun)day"
_WHEN = (
    rf"(?:{_MONTH}|{_DAY}\s(?:{_MONTH})|20\d\d-\d\d-\d\d|\d{{1,2}}/\d{{1,2}}(?:/\d{{2,4}})?"
    rf"|\d{{1,2}}\.\d{{1,2}}\.(?:\d{{2,4}})?|{_WEEKDAY}|tonight|tomorrow"
    r"|today|midnight|christmas|new year|easter|halloween|the end of)"
)
_CODE = (
    "USD|CAD|AUD|NZD|SGD|HKD|EUR|GBP|CHF|TRY|SEK|NOK|DKK|ISK|PLN|CZK|HUF|RON|BGN|UAH|BRL"
    "|MXN|ARS|CLP|COP|PEN|ZAR|INR|JPY|CNY|KRW|THB|IDR|MYR|VND|ILS|AED|SAR|EGP|MAD|NGN"
    "|KES|TWD|RUB"
)
# Signs made of letters. They stand after the amount, or before it in some places.
_SHORT = r"(?-i:TL|[Kk]r\.?|KR|zł|Kč|Ft|[Ll]ei|лв|грн|руб\.?|Fr\.|RM|Rp|Rs\.?)"
# C$20 and $20 aren't the same amount, so what stands before the sign belongs to it.
_WHOSE = "(?:US|CA|C|AU|A|NZ|HK|SG|S|NT|MX|R)?"
_NUMBER = r"(?:\d{1,3}(?:[ \u00a0\u202f\u2009'’]\d{3})+(?!\d)|\d+)(?:[.,]\d+)*"
_AMOUNT = (
    rf"(?:(?:\b(?:{_CODE}|{_SHORT})|(?<!\w){_WHOSE}[{MONEY}]|[{MONEY}])\s?{_NUMBER}"
    rf"|(?<![\w.,]){_NUMBER}\s?(?:[{MONEY}]|(?:dollars|euros|pounds(?!\sof\b)|cents|lira|{_CODE}"
    rf"|{_SHORT})(?!\w)))"
)
# “On orders over $75” is the condition of an offer, and no price.
_FROM = re.compile(r"\b(?:orders?|purchases?|baskets?)\s(?:over|above|of|from)\s$", re.I)
_PERCENT = (
    r"(?:(?<![\w.,])\d+(?:[.,]\d+)?\s?(?:[%％٪]|percent\b|per cent\b|prozent\b|pour cent\b"
    r"|por ciento\b|por cento\b|per cento\b|procent\b)"
    r"|(?:(?<![\w%])%\s?|\byüzde\s)\d+(?:[.,]\d+)?(?![\w%]))"
)
_PLAIN = (
    r"popular|trusted|loved|advanced|effective|comfortable|affordable|durable|powerful"
    r"|reliable|complete|beautiful|accurate|innovative|efficient|natural|sustainable"
    r"|experienced|delicious|luxurious|flexible|secure|awarded|recommended|wanted|exclusive"
)
_MUCH = (
    r"comfort|support|protection|results?|strength|performance|power|hold|impact|savings"
    r"|freshness|hydration|durability|stability|warmth|relief|cushioning"
)
# What a thing never does, or what can’t hurt it.
_FAILS = (
    r"sags?|fades?|rusts?|leaks?|cracks?|breaks?|stains?|shrinks?|peels?|tears?|wears? out"
    r"|warps?|pills?|wrinkles?|chips?|tarnish(?:es)?|scratch(?:es)?|squeaks?|flakes?|clumps?"
)
_HARM = (
    r"water|stain|scratch|rust|fade|heat|shock|weather|wind|fire|dust|odou?r|wrinkle|tear|leak"
    r"|shatter|sweat|uv|chip|crack|frost|oil|dirt|slip|pet|kid|child|sound|oven|dishwasher"
    r"|smudge|spill|mou?ld|tarnish"
)
# The words shops use most in German, French, Spanish, Italian, Portuguese, Dutch and
# Turkish. Only a saving, a gift, an end or a pain is in here, and not every promise.
_LESS = (
    r"rabatt|nachlass|ermäßigung|reduziert|günstiger|(?:de\s)?(?:réduction|rabais|remise)"
    r"|(?:de\s)?(?:descuento|desconto)|(?:di\s)?sconto|korting|[iİ]nd[iİ]r[iİ]m(?:l[iİ])?"
    r"|sparen|gespart|d['’]économies?|de ahorro|di risparmio|besparing|tasarruf"
)
_KEEP = (
    r"(?:spare?(?:n sie)?(?:\sdir)?(?:\sbis zu)?|(?:économisez|épargnez)(?:\sjusqu['’]à)?"
    r"|(?:ahorr[ae]|risparmi[ao]?|economize|bespaar)(?:\s(?:hasta|fino a|até|tot))?|sconto)"
)
# What a shop can save somebody that is no money.
_NO_MONEY = r"(?:\w+\s){0,2}(?:time|space|energy|water|storage|effort|room|trips?)\b"
# The first kind that fits some words keeps them, so “save $20” is no price.
CUES = (
    ("discount", rf"\b{_KEEP}\s(?:{_AMOUNT}|{_PERCENT})(?:\s(?:{_LESS})\b)?"),
    ("discount", rf"(?:{_PERCENT}|{_AMOUNT})\s(?:{_LESS})\b"),
    (
        "discount",
        r"\b(?:gratis|kosten(?:los|frei)(?:e[mnrs]?)?|gratuite?s?|gratuitement|gratuit[oa]s?|grátis"
        r"|ücretsiz|bedava)\b"
        r"|\b(?:livraison|consultation|essai|frais de port)\s(?:est\s|sont\s)?offerte?s?\b",
    ),
    (
        "deadline",
        r"\bnur (?:für )?kurze zeit\b|\bnur noch (?:heute|\w+ (?:tage?|stunden?|plätze?))\b"
        r"|\bsolange (?:der )?vorrat reicht\b|\b(?:endet|expire) (?:in|dans) \w+ "
        r"(?:tagen|stunden|jours?|heures?)\b"
        r"|\b(?:durée|temps) limitée?\b|\bjusqu['’]à épuisement des stocks\b"
        r"|\bderni(?:ers?|ères?) (?:jours?|chances?|places?|heures?)\b"
        r"|\b(?:tiempo|tempo) limitado\b|\btempo limitato\b|\búltim[oa]s? (?:días?|horas?|plazas?)\b"
        r"|\bletzte[rnms]? (?:tage?|chance|stunden?|plätze)\b"
        r"|\bultim[oaie] (?:giorn[oi]|ore|posti|occasion[ei])\b|\búltim[oa]s? (?:dias?|horas?|vagas?"
        r"|oportunidad(?:e?s)?)\b|\blaatste (?:dag(?:en)?|kans|uren|plaatsen)\b"
        r"|\bsınırlı süre\b|\bson (?:gün|\d+ gün|saatler)\b|\bstoklarla sınırlı",
    ),
    ("promise", r"\bsans (?:aucune )?douleur\b|\bschmerz(?:frei|los)\w*|\bağrısız\b"),
    ("discount", rf"\bsave\s(?:up to\s|over\s)?(?:{_AMOUNT}|{_PERCENT})"),
    # Without an amount it still promises a saving. “Save on time” or “save on space” isn’t one.
    (
        "discount",
        rf"\bsave\s(?:big\b|(?:even\s)?more\b(?!\s{_NO_MONEY})|money\b|when\syou\b"
        rf"|with\s(?:our|a|the)\b|on\s(?!{_NO_MONEY}))"
        r"|\b(?:bundle|buy|order|shop|stock up|subscribe)(?:\s\w+){0,2}?,?\s(?:and|&|to|then)?\s?save\b"
        r"|\bbuy more,?\s(?:and\s)?save more\b",
    ),
    ("discount", rf"(?:{_PERCENT}|{_AMOUNT})\s(?:off|discount|cheaper|less)\b"),
    ("discount", rf"\b(?:extra|additional)\s{_PERCENT}"),
    ("discount", r"\bcomplimentary\b"),
    ("discount", r"\bhalf[\s-](?:price|off)\b|\bbuy one,?\sget one\b|\bbogo\b"),
    ("discount", r"\b(?:2|3|two|three) for (?:1|2|one|two)\b"),
    ("discount", r"\bdiscount(?:s|ed)?\b|\bon sale\b|\b(?:clearance|flash)\ssale\b"),
    ("promise", r"\b(?:risk|worry)[\s-]free\b|\bno risk\b|\bmoney[\s-]back\b"),
    (
        "discount",
        r"(?<![\w-])(?<!feel )(?<!set )(?<!break )(?<!be )(?:for )?free\b"
        r"(?!\s(?:of|from|time|hand|spirit|range|fall|form|will|up|to)\b)(?!-)",
    ),
    (
        "deadline",
        rf"\b(?:until|till|by|before|through|ends?|ending|expires?|valid)\s"
        rf"(?:on\s|at\s|to\s|until\s|the\s)?(?-i:[A-Z]{{2,4}}\s)?{_WHEN}(?:\s{_DAY}\b)?",
    ),
    (
        "deadline",
        r"\b(?:today|tonight|this week|this weekend|this month) only\b|\bends soon\b"
        r"|\blast (?:day|days|chance|call|spots?|seats?|places?)\b|\blimited[\s-]time\b"
        r"|\bwhile (?:supplies|stocks?|they) last\b"
        r"|\bonly \d+ (?:spots?|seats?|places?|days?|hours?|left)\b"
        r"|\b\d+ (?:spots?|seats?|places?|days?|hours?) left\b"
        r"|\b\d+ (?:hours?|days?) only\b"
        r"|\b(?:ends?|closes?|expires?) in (?:just |only )?\w+ (?:hours?|days?|weeks?)\b",
    ),
    (
        "superlative",
        r"(?<!at )(?<!suits you )(?<!your )(?<!my )(?<!their )(?<!his )(?<!her )\b(?:best|cheapest|fastest"
        r"|easiest|lowest|highest|largest|biggest|strongest|safest|finest|simplest|smartest"
        r"|greatest|softest|lightest|healthiest|freshest)\b"
        r"(?!\s(?:friends?|wishes|before|of luck|man)\b)",
    ),
    (
        "superlative",
        rf"(?<!\w)#\s?1\b|\b(?:number one|no\. ?1(?!\s[A-Z])|top[\s-]rated|award[\s-]winning"
        rf"|world[\s-]class|world['’]s (?:first|only|most \w+)|unbeatable|unmatched"
        rf"|the leading|the only|most (?:{_PLAIN})"
        rf"|(?:our|the) most (?:\w+\s){{1,4}}(?:yet|ever|in the world|on the market|on earth)"
        rf"|maximum (?:{_MUCH}))\b",
    ),
    (
        "promise",
        r"\b(?:lose|drop|shed)\s(?:up to\s)?\d+\s?(?:kg|kilos?|lbs?|pounds?|stone|inches)\b"
        r"|\b(?:results?|relief)\s(?:in|within|after)\s(?:just\s|only\s)?\w+\s"
        r"(?:minutes?|hours?|days?|weeks?|months?)\b"
        r"|\bhalf the (?:cost|price)\b|\bpain[\s-]?(?:free|less(?:ly)?)\b"
        r"|\b(?:no|zero|without)\s(?:any\s)?pain\b(?!\s(?:au|aux|de)\b)"
        r"|\b(?:no|zero|without)\sside[\s-]effects?\b|\bheals?\b|\btwice as \w+\b"
        r"|\btrusted by\s(?:over\s|more than\s)?\d[\d,.]*\b"
        r"|\bguarantee(?:s|d)?\b|\b(?:clinically|scientifically)\s\w+\b|\bproven\b"
        r"|\bcertified\b|\bcures?\b|\bpermanent(?:ly)?\b|\binstant(?:ly)?\b(?!\s(?:coffee|noodles?|camera|photos?|pot|message))"
        r"|\blifetime\b(?!\s(?:at|in|ago)\b)"
        r"|\b\d+[\s-](?:day|week|month|year)s?[\s-](?:warranty|guarantee|returns?)\b"
        r"|\b\d+\s?(?:x|times) (?:faster|longer|stronger|better|cheaper|more)\b"
        r"|\b\d+(?:\.\d)?[\s-]stars?\b|\b\d+ (?:out of|in) \d+ (?!minutes|hours|days)\w+"
        r"|\b\d[\d,.]*\+? (?:happy |five[\s-]star )?(?:customers|reviews|clients|members)\b"
        rf"|\b(?:never|won['’]t|will not|doesn['’]t|don['’]t) (?:{_FAILS})\b"
        r"(?!\s(?:the bank|a sweat|the mou?ld|your|my|it|them)\b)"
        r"|\b(?:no|zero|without) (?:any )?loss of \w+\b"
        rf"|\b(?:{_HARM})[\s-]?(?:resistant|proof|repellent)\b"
        r"|\b(?:ships?|arrives?|delivered|delivery|shipping) (?:in|within) (?:just |only )?"
        r"\w+(?:\s?(?:-|–|to)\s?\d+)? (?:business |working )?(?:hours?|days?|weeks?)\b"
        r"|\b(?:next|same|one|two|1|2)[\s-]day (?:delivery|shipping|dispatch)\b"
        r"|\bships (?:fast|today|tomorrow|quickly)\b"
        r"|\b(?:fast|quick|express) (?:shipping|delivery)\b",
    ),
    ("price", _AMOUNT),
    ("promise", _PERCENT),
)
_CUES = [(kind, re.compile(pattern, re.I)) for kind, pattern in CUES]
_TERMS = re.compile(
    r"\b(?:when|if|with|on orders|orders? over|over|min\.?|minimum|first|new customers?"
    r"|members?|code|terms|conditions?|per|for|plus|except|excluding|only|until|from)\b",
    re.I,
)
_NOT = re.compile(r"\b(?:not|no|never|without|\w+n['’]t)\s+(?:\w+\s+)?$", re.I)


def forbidden(terms, *texts):
    """The words of a brand's list that these texts use. Every check asks this one."""
    return [term for term in terms if any(says(term, text) for text in texts)]


def live(claim, today, place):
    """Why an approved claim doesn't count for this ad, or nothing if it does."""
    if claim["expires"] < today:
        return f"Its proof ran out on {claim['expires']}."
    if place and place not in claim["locations"]:
        return "It’s approved for another place."
    return ""


def found(text):
    """Each price, discount, deadline, superlative and promise: kind, start and end."""
    taken = []
    for kind, pattern in _CUES:
        for hit in pattern.finditer(text):
            if kind == "price" and _FROM.search(text[: hit.start()]):
                continue
            if not any(a < hit.end() and b > hit.start() for _, a, b in taken):
                taken.append((kind, *hit.span()))
    return sorted(taken, key=lambda row: row[1:])


def _around(text, start, end):
    """The sentence of these words, as the ad has it."""
    for one in sentences(text):
        at = text.find(one)
        while at >= 0:
            if at < end and at + len(one) > start:
                return " ".join(one.split())
            at = text.find(one, at + 1)
    return " ".join(text.split())


def fields(new):
    """What an ad says: its own words, and those an assistant quoted from the picture."""
    texts = {name: given(name, new.get(name)) for name in EMPTY}
    notes = [
        row["note"]
        for row in (new.get("vision") or {}).get("evidence", ())
        if row.get("source") == "ocr"
    ]
    texts["picture"] = "\n".join(dict.fromkeys(q for note in notes for q in quotes(note)))
    return {name: text for name, text in texts.items() if text.strip()}


def _covering(text, span, brand, today, place):
    """The approved claim around these words, or why an approved one doesn't count."""
    why = ""
    for key, claim in brand["claims"].items():
        for start, end in locate(claim["text"], text, any_case=True):
            if not (start <= span[0] and span[1] <= end):
                continue
            if _NOT.search(text[:start]):
                why = why or f"“{claim['text']}” is approved, but a “no” is before it."
            elif off := live(claim, today, place):
                why = why or f"“{claim['text']}” was approved. {off}"
            else:
                return key, ""
    return None, why


def _same_amount(text, words_of, kind, sentence):
    """If a text has the same words with a condition that this sentence leaves out."""
    for _, start, end in found(text):
        if words(text[start:end]) != words_of:
            continue
        around = _around(text, start, end)
        rest = text[end:] if kind == "claim" else around
        lacks = [w for w in _TERMS.findall(rest) if clean(w) not in clean(sentence)]
        if lacks:
            return around
    return None


def _row(name, text, hit, brand, today, place):
    kind, start, end = hit
    said, sentence = " ".join(text[start:end].split()), _around(text, start, end)
    row = dict(about=NAMES[kind], words=said, sentence=sentence, where=PLACES[name])
    key, why = _covering(text, (start, end), brand, today, place)
    if key:
        claim = brand["claims"][key]
        row.update(state="covered", claim=key, approved=claim["text"])
        row["why"] = f"“{claim['text']}” is approved until {claim['expires']}."
        if words(sentence) != words(claim["text"]):
            row["why"] += " Only these words are. Read the rest of the sentence too."
        return row
    if not why:
        for claim in brand["claims"].values():
            if _same_amount(claim["text"], words(said), "claim", sentence):
                why = f"“{claim['text']}” is approved, and this leaves out a part of it."
                break
    more = " Ask what proves it" + (
        ", and if a condition goes with it." if kind in ("price", "discount") else "."
    )
    return row | dict(state="source", why=(why or "No approved claim has these words.") + more)


def _near(day, month, year, today):
    """A date without a year is the one closest to today."""
    years = [year] if year else [today.year + n for n in (-1, 0, 1)]
    found_ = []
    for one in years:
        try:
            found_.append(date(one, month, day))
        except ValueError:
            continue  # February 30, or a leap day.
    return min(found_, key=lambda on: abs(on - today), default=None)


def _month(name):
    return next(n for n, full in enumerate(_MONTHS, 1) if full[:3] == name[:3].title())


def _month_end(year, month):
    return date(year + month // 12, month % 12 + 1, 1) - timedelta(1)


def _easter(year):
    """The Western date, by the usual Gregorian rule."""
    a, b, c = year % 19, year // 100, year % 100
    d = (19 * a + b - b // 4 - (b - (b + 8) // 25 + 1) // 3 + 15) % 30
    e = (32 + 2 * (b % 4) + 2 * (c // 4) - d - c % 4) % 7
    f = d + e - 7 * ((a + 11 * d + 22 * e) // 451) + 114
    return date(year, f // 31, f % 31 + 1)


def _black_friday(year):
    first = date(year, 11, 1)
    return first + timedelta((3 - first.weekday()) % 7 + 22)


FEASTS = {
    r"valentine['’]?s?(?: day)?": lambda y: date(y, 2, 14),
    r"easter": _easter,
    r"halloween": lambda y: date(y, 10, 31),
    r"black friday": _black_friday,
    r"cyber monday": lambda y: _black_friday(y) + timedelta(3),
    r"christmas|xmas": lambda y: date(y, 12, 25),
    r"boxing day": lambda y: date(y, 12, 26),
}


def over(text, today):
    """Dates in a text that are over today, each with its place and its last day."""
    rows = []
    for pattern in _DATES:
        for hit in pattern.finditer(text):
            name, day = hit["month"], int(re.match(r"\d+", hit["day"])[0])
            month = int(name) if name.isdigit() else _month(
                hit.groupdict().get("other") or name
            )
            year = int(hit["year"]) if hit["year"] else None
            whole = re.search(r"-|–|—|\bto\b|until|through", hit[0]) and not name.isdigit()
            if _BEGINS.search(text[: hit.start()]) and not whole:
                continue
            on = _near(day, month, year, today) if 1 <= month <= 12 else None
            rows.append((hit.span(), on, year))
    for hit in _NUMERIC.finditer(text):
        before = text[: hit.start()]
        whole = len(hit["year"] or "") == 4  # 1.2.20 can be a version of something.
        if _BEGINS.search(before) or not (whole or _UNTIL.search(before)):
            continue
        year = int(hit["year"]) + 2000 * (len(hit["year"]) == 2) if hit["year"] else None
        pairs = {(int(hit["a"]), int(hit["b"]))}
        if hit["s"] == "/":  # Either one can be the month, so both have to be over.
            pairs.add((int(hit["b"]), int(hit["a"])))
        days = [_near(d, m, year, today) for d, m in pairs if 1 <= m <= 12 and 1 <= d <= 31]
        if days and all(days):
            rows.append((hit.span(), max(days), year))
    for hit in _WHOLE.finditer(text):
        month = _month(hit["a"] or hit["b"])
        near = (_month_end(today.year + n, month) for n in (-1, 0, 1))
        on = min(near, key=lambda d: abs(d - today))
        rows.append((hit.span(), on if (today - on).days <= LATE else None, None))
    for pattern, when in FEASTS.items():
        for hit in re.finditer(rf"\b(?:{pattern})\b", text, re.I):
            past = [when(today.year + n) for n in (-1, 0)]
            on = max((d for d in past if d < today), default=None)
            late = on and (today - on).days <= LATE
            rows.append((hit.span(), on if late else None, None))
    seen, kept = [], []
    for (start, end), on, year in rows:
        if on and on < today and not any(a < end and b > start for a, b in seen):
            seen.append((start, end))
            kept.append((start, end, on, year))
    return sorted(kept)


def _dates(name, text, today):
    for start, end, on, year in over(text, today):
        why = f"That was over on {on}." if year else f"The nearest one was over on {on}."
        yield dict(
            about="A date that is over",
            words=text[start:end],
            sentence=_around(text, start, end),
            where=PLACES[name],
            why=why,
        )
    for hit in _SEASON.finditer(text):
        season = (hit["a"] or hit["b"]).casefold()
        ends = [date(today.year + n, *_LAST[season]) for n in (-1, 0)]
        on = max(d for d in ends if d < today)
        if (today - on).days <= LATE:
            yield dict(
                about="A season that may be over",
                words=hit[0],
                sentence=_around(text, *hit.span()),
                where=PLACES[name],
                why=f"North of the equator, that {season} ended around {on}. Ask which"
                " one is meant.",
            )


_WORTH = re.compile(
    r"\b(?:value[ds]?(?:\s(?:at|of))?|worth|valeur|wert|valor|valore|waarde|değer[i]?)"
    r"(?:\s(?:over|up to|more than|about|von|über|bis zu|de|di|van|plus de))?\W*$",
    re.I,
)
_VALUE = re.compile(r"^\s?(?:value|worth|wert|değerinde)\b", re.I)


def _offers(texts):
    """The amounts and discounts in an ad's own words, each with its sentence."""
    rows = {}
    for text in texts.values():
        for kind, start, end in found(text):
            # “Full exam (value $380)” is what a part of it is worth, and not the price.
            worth = _WORTH.search(text[:start]) or _VALUE.match(text[end:])
            worth = kind == "price" and worth
            if kind in ("price", "discount") and not worth:
                said = text[start:end]
                said = (said, _around(text, start, end), kind)
                rows.setdefault(tuple(words(said[0])), said)
    return rows


# A question about what something else costs, and not “Why pay $40? Now $15?”.
_ASKED = re.compile(
    rf"^(?!.*\b(?:for|now|only|just|from|minimum|it[’']?s)\s(?:only\s|just\s)?[{MONEY}]?\s?\d)"
    rf"(?=\W*an?\s[{MONEY}]\s?\d|.*\b(?:another|again|still|tired|sick of|why"
    r"|spend|spending|pay|paying|schon wieder|immer noch|warum|zahlst|encore|pourquoi|marre|otra vez|cansad[oa]|ancora|yine)\b)"
    r".*\?\W*$",
    re.I | re.S,
)


def _ended(text):
    """A line of an ad as a sentence, so the next one doesn’t run into it."""
    return text if re.search(r"[.!?…。！？]\W*$", text) else f"{text}."


def _next_to(texts, near, title, known):
    """How the offer differs from the closest ad, by the labels or by the words."""
    if known:
        yield dict(about="Another offer than the closest ad", why=f"Next to “{title}”: {known}")
    mine, theirs = _offers(texts), _offers(near)
    new, old = [mine[k] for k in mine if k not in theirs], [*theirs.values()]
    kinds = lambda rows: {kind for *_, kind in rows}
    both = [mine[k] for k in mine if k in theirs]
    if "discount" in kinds(both) and "price" not in kinds(old):
        # The same offer in both. “$15 for one mug, again?” is no price of this ad.
        new = [row for row in new if row[2] != "price" or not _ASKED.search(row[1])]
    if new and old and not known:
        yield dict(
            about="Another offer than the closest ad",
            words=new[0][0],
            sentence=new[0][1],
            why=f"“{title}” says: {_ended(old[0][1])} Ask if both are right.",
        )
    for key in mine.keys() & theirs.keys():
        whole = " ".join(texts.values())
        for text in near.values():
            if around := _same_amount(text, list(key), "ad", whole):
                yield dict(
                    about="Maybe a missing condition",
                    words=mine[key][0],
                    sentence=mine[key][1],
                    why=f"“{title}” has the same offer with more words: {around}",
                )
                break


def _stars(name, text, whole):
    """A star behind an amount leads to a condition. Here it leads nowhere."""
    for kind, _, end in found(text):
        sign = re.match(r"\s?([*†‡])", text[end:])
        if sign and whole.count(sign[1]) == 1:
            yield dict(
                about="A missing condition",
                words=text[:end].split()[-1] + sign[1],
                sentence=_around(text, 0, end),
                where=PLACES[name],
                why=f"The {sign[1]} points to a condition, and the words don’t have it.",
            )


def written(brand):
    """If a person wrote the rules. Buttons that came with loaded ads are no rule."""
    return brand["voice"] != [NOT_WRITTEN] or bool(
        brand["forbidden_terms"] or brand["claims"]
    )


def _rules(texts, brand):
    for name, text in texts.items():
        for term in forbidden(brand["forbidden_terms"], text):
            rows = [one for one in sentences(text) if says(term, one)]
            yield dict(
                about="A word the brand doesn’t use",
                words=term,
                sentence=" ".join((rows or [text])[0].split()),
                where=PLACES[name],
                state="rule",
                why=f"The brand file says never “{term}”.",
            )
    button, may = texts.get("button"), brand["allowed_ctas"]
    if button and written(brand) and clean(button) not in map(clean, may):
        yield dict(
            about="A button the brand doesn’t use",
            words=button,
            sentence=button,
            where=PLACES["button"],
            state="rule",
            why=f"The brand file allows {', '.join(f'“{one}”' for one in may)}.",
        )


def review(new, brand, today, *, place="", near=None, title="", offer=""):
    """What to look at in the words of one draft.

    `near` is the closest ad, and `offer` says how its offer differs if the labels know.
    """
    texts, on = fields(new), date.fromisoformat(today)
    rows, look, rest, cued = [*_rules(texts, brand)], [], [], []
    whole = "\n".join(texts.values())
    for name, text in texts.items():
        hits = found(text)
        cued += [" ".join(text[start:end].split()) for _, start, end in hits]
        if brand["claims"]:
            rows += [_row(name, text, hit, brand, today, place) for hit in hits]
            rows += _plain_claims(name, text, hits, brand, today, place)
        look += [*_dates(name, text, on), *_stars(name, text, whole)]
        if name != "button":
            said = [" ".join(one.split()) for one in sentences(text)]
            about = {_around(text, a, b) for _, a, b in hits}
            rest += [one for one in said if one not in about]
    if near or offer:
        look += _next_to(texts, fields(near or {}), title, offer)
    rows = [*{(r["words"], r["sentence"], r["where"]): r for r in rows}.values()]
    rows.sort(key=lambda row: ["rule", "source", "covered"].index(row["state"]))
    count = {state: sum(row["state"] == state for row in rows) for state in STATES}
    say = [
        f"{count[state]} {text}"
        for state, text in (
            ("rule", "against a brand rule"),
            ("source", "without an approved claim"),
            ("covered", "covered by an approved claim"),
        )
        if count[state]
    ]
    return dict(
        on=today,
        say=f"In the words of this ad: {', '.join(say)}." * bool(say)
        or ("" if cued else CATALOG_WORDS if new.get("from_catalog") else QUIET),
        **({} if brand["claims"] else dict(add=_to_prove(cued) + ADD)),
        rows=[dict(row, says=STATES[row["state"]]) for row in rows[:MOST]],
        more=max(0, len(rows) - MOST),
        look=look[:MOST],
        read=READ,
        ask=ASK,
        sentences=list(dict.fromkeys(rest))[:MOST],
    )


def _to_prove(cued):
    """The words to ask about if no claim is saved yet, in one sentence."""
    found_ = {}
    for one in cued:
        found_.setdefault(" ".join(words(one)), f"“{one}”")
    if not found_:
        return ""
    said, more = [*found_.values()], len(found_) - NAMED
    names = [*said[:NAMED], *([f"{more} more"] if more > 0 else [])]
    return f"Ask what proves {listed(names)}. "


def _plain_claims(name, text, hits, brand, today, place):
    """Approved words in an ad that have no number or big word in them."""
    for key, claim in brand["claims"].items():
        for start, end in locate(claim["text"], text, any_case=True):
            # A hit that only overlaps is another amount, such as C$20 around $20.
            if not any(a < end and b > start for _, a, b in hits):
                yield _row(name, text, ("promise", start, end), brand, today, place)
