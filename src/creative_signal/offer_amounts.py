"""Check a reader's quantity evidence against the ad. Never parse a price from prose.

Keep the original spelling. A number in the headline cannot stand in for a missing
minimum, and a quoted amount cannot establish that a promotion is actually running.
"""

import re
from unicodedata import category

from .quotes import _JOINED, spelled, sentences

_JOIN = re.compile(f"[{_JOINED}]")

_PERCENT = "%٪％‰‱"
_DIGITS = re.compile(r"\d+(?:[.,٫٬:'’/]\d+|[ \u00a0\u202f]\d{3}(?!\d))*")
_DASH = re.compile(r"[-–—−~〜]")


# Unit identifiers only. From Intl.supportedValuesOf("currency") and alphabetic
# narrowSymbol in en (ICU 78.3), plus TL. Used only for an unresolved boundary.
_UNITS = frozenset(
    (
        "AED AFN ALL AMD ANG AOA AR ARS AUD AWG AZN BAM BBD BDT BGN BHD BIF BMD BND "
        "BOB BRL BS BSD BTN BWP BYN BZD CAD CDF CF CHF CLP CNY COP CRC CUC CUP CVE "
        "CZK DB DJF DKK DOP DZD EGP ERN ETB EUR FG FJD FKP FT GBP GEL GHS GIP GMD GNF "
        "GTQ GYD HKD HNL HRK HTG HUF IDR ILS INR IQD IRR ISK JMD JOD JPY KES KGS KHR "
        "KM KMF KN KPW KR KRW KWD KYD KZ KZT LAK LBP LEI LKR LRD LSL LYD MAD MDL MGA "
        "MKD MMK MNT MOP MRU MUR MVR MWK MXN MYR MZN NAD NGN NIO NOK NPR NZD OMR PAB "
        "PEN PGK PHP PKR PLN PYG QAR RF RM RON RP RS RSD RUB RWF SAR SBD SCR SDG SEK "
        "SGD SHP SLE SLL SOS SRD SSP STN SVC SYP SZL THB TJS TL TMT TND TOP TRY TTD "
        "TWD TZS UAH UGX USD UYU UZS VES VND VUV WST XAF XCD XCG XDR XOF XPF XSU YER "
        "ZAR ZK ZMW ZWG ZWL "
    ).split()
)
_UNIT_WORD = re.compile(r"(?<!\w)[a-zA-Z]{2,3}(?!\w)")


# The number in “code GLAZE20” belongs to a name that people type in. It costs nothing.
_CODES = re.compile(
    r"\b(?:\w*code|cupón|kupon\w*|kod\w*|código|codice|codes?)\b\W{0,3}(?:\w+\W{1,2})?"
    r"(?P<name>(?-i:[A-Z]{3,}\d{1,4}))(?![^\W_]|\s?[$€£¥₺₹%٪％])",
    re.I,
)
# A code of letters and digits in any order, as in “code: B7-KL20PQ”.
_MIXED_CODES = re.compile(
    r"\b(?:\w*code|cupón|kupon\w*|kod\w*|código|codice|codes?)\b\W{0,3}"
    r"(?P<name>(?-i:(?=[A-Z\d-]*[A-Z])(?=[A-Z\d-]*\d)[A-Z\d]+(?:-[A-Z\d]+)*))"
    r"(?![^\W_]|\s?[$€£¥₺₹%٪％]|[.,]\d)",
    re.I,
)


def _in_codes(line):
    """Where the numbers of discount codes stand in a line."""
    spots = set()
    for hit in _CODES.finditer(line):
        if re.match(r"[A-Z]+", hit["name"])[0] not in _UNITS:
            spots.update(range(*hit.span("name")))
    for hit in _MIXED_CODES.finditer(line):
        name = hit["name"]
        if len(name) > 5 and re.sub(r"[\d-]", "", name) not in _UNITS:
            spots.update(range(*hit.span("name")))
    return spots


def _marker(c):
    return category(c) == "Sc" or c in _PERCENT


def _material(c):
    return c.isnumeric() or _marker(c)


def _norm(text):
    # Keep accents, currency, signs, decimal and grouping marks as supplied.
    return spelled(text)


def _places(quote, text):
    """Match source spans, preserving complete numerals and adjacent qualifiers.

    A word joined to a price or punctuation in a headline does not by itself
    make a price incomplete. Never rewrite the literal printed representation.
    """
    if not quote:
        return
    numbers = [m.span() for m in _DIGITS.finditer(text)]
    for hit in re.finditer(re.escape(quote), text):
        start, end = hit.span()
        if any(a < start < b or a < end < b for a, b in numbers):
            continue
        before, after = text[:start], text[end:]
        if before and _attached(before[-1], quote[0]):
            continue
        if after and _attached(quote[-1], after[0]):
            # Amounts with a symbol can be attached to a following word.
            if not (after[0].isalpha() and any(_marker(c) for c in quote)):
                continue
        if any(map(_material, quote)):
            tail = after.lstrip()
            # Never split a range into two individual values. An operator with
            # its own operand is different from a trailing plus qualifier.
            # “10 meals + free dessert” adds a gift. “10+ meals” is another amount.
            if (
                tail.startswith(("+", "×"))
                and not _DIGITS.match(tail[1:].lstrip())
                and not re.match(r"\s\+\s+[^\W\d_]", after)
            ):
                continue
            if _DASH.match(tail):
                rest = tail[1:].lstrip()
                if not rest or _material(rest[0]):
                    continue
                if tail[0] != "—" and not tail[1].isalpha():
                    continue
            if before and _DASH.fullmatch(before[-1]):
                continue
            if after and after[0] in "*†‡":
                continue
            if not any(c in _PERCENT for c in quote):
                right = re.match(r"^ \(?([A-Z]{3})\b", after)
                left = re.search(r"\b([A-Z]{3}) $", before)
                if any(m and m[1] in _UNITS for m in (left, right)):
                    continue
        yield start, end


def _longer(quote, lines):
    """This amount with the sign behind it, such as the star of a footnote, or None."""
    for line in lines:
        if hit := re.search(re.escape(quote) + r"[*†‡+]+", line):
            return hit[0]
    return None


def _attached(left, right):
    if _JOIN.search(left + right):
        return False
    return (left.isalnum() or _marker(left)) and (right.isalnum() or _marker(right))


# Legacy readings declare the roles of amounts but do not state whether
# a separate minimum is required. Only an amount in the operand position
# can satisfy an explicit purchase comparison. A restriction, unrelated
# number, selling price or "complete" flag cannot fill it.
_PURCHASE = r"orders?|purchases?|baskets?|spend"
_PURCHASE_FIELD = re.compile(rf"\b(?:{_PURCHASE})\b", re.IGNORECASE)
_RELATION = re.compile(
    r"(?P<symbol>[<>≤≥]=?)|"
    rf"\b(?:(?P<purchase>{_PURCHASE})\s+)?"
    r"(?P<comparison>over|above|under|below|at least|more than|less than|"
    r"minimum(?: spend| purchase| order)?(?: of)?|ab|über|au-delà de|à partir de)\b",
    re.IGNORECASE,
)


def _unfilled(text, owner):
    """Require matching, complete evidence at the start of a comparison.

    This guard can withhold a contradictory reading. It never infers an
    amount or grants eligibility based on a short word in the source.
    """
    for match in _RELATION.finditer(text):
        tail = text[match.end() :]
        cursor = len(text) - len(tail.lstrip(" \t\n:([“‘"))
        operand = text[cursor:]
        unit = _UNIT_WORD.match(operand)
        purchase = match["purchase"] or match["symbol"]
        if not purchase and not (unit and unit.group().upper() in _UNITS):
            continue
        role = owner(cursor)
        if role in ("minimum", "quantity", "range"):
            continue
        if not purchase and role in ("price", "saving"):
            continue
        # A quoted non-numeric scope (e.g. a period of time) is a
        # reader interpretation. A bare unit or operator remains open.
        if (
            role == "restriction"
            and operand
            and operand[0].isalpha()
            and not (unit and unit.group().upper() in _UNITS)
            and any(c.isspace() for c in operand)
        ):
            continue
        return True
    return False


def _financial_gap(lines, address, used):
    """A cited monetary unit and its numeral must belong to the same value.

    The ordinary context/date and nonnumerical restriction roles cannot
    satisfy a monetary condition. Unknown or contradictory roles keep the
    observation available for creative analysis only. No amount is inferred.
    """
    for index, text in enumerate(lines):
        for token in _UNIT_WORD.finditer(text):
            start, end = token.span()
            word = token.group()
            if word.upper() not in _UNITS:
                continue
            role = used.get(address(index, start))
            if role in ("saving", "price", "minimum", "range"):
                # Eligibility is not established by a standalone selling price.
                if index and role == "price":
                    return True
                continue
            # Never infer a financial condition from the case of a word.
            # An unbound unit in an explicit purchase field remains open.
            # A product name or abbreviation alone creates no such field.
            if _PURCHASE_FIELD.search(text[:start]):
                return True
    return False


def _separate_measurements(quote):
    """Check adjacency within the quotation, before assigning any role."""
    for token in _UNIT_WORD.finditer(quote):
        if token.group().upper() not in _UNITS:
            continue
        before = quote[: token.start()].rstrip(" .,‐-–—")
        after = quote[token.end() :].lstrip(" .,-–—")
        if not (before and _material(before[-1]) or after and _material(after[0])):
            return True
    return False


def _quantity(role, quote):
    """Enforce complete measurements without a grammar of retail spellings."""
    numbers = list(_DIGITS.finditer(quote))
    if role == "restriction":
        return not any(map(_material, quote))
    if _separate_measurements(quote):
        return False
    if role in ("quantity", "context"):
        return bool(numbers) and not any(map(_marker, quote))
    if role == "range":
        if len(numbers) != 2:
            return False
        gap = quote[numbers[0].end() : numbers[1].start()]
        # Both bounds must appear, and at least one unit belongs to the span.
        return bool(
            _DASH.search(gap)
            and not any(c.isalpha() for c in gap.strip(" -–—"))
            and any(c.isalpha() or _marker(c) for c in quote)
        )
    if len(numbers) != 1:
        return False
    if role in ("price", "minimum") and any(c in _PERCENT for c in quote):
        return False
    # A price cannot be inferred from a bare digit, a date and a detached
    # symbol, or two price signs on either side of a single numeral.
    n = numbers[0]
    left, right = quote[: n.start()], quote[n.end() :]
    if sum(_marker(c) for c in quote) > 1:
        return False
    if any(_marker(c) for c in quote):
        if _DASH.search(right) and right.rstrip().endswith(("-", "–", "—", "−")):
            return False
        side = right if any(_marker(c) for c in right) else left[::-1]
        gap = side[: next(i for i, c in enumerate(side) if _marker(c))]
        if len(gap.split()) > 1:
            return False
        return not (
            len(gap.strip()) > 1
            and gap[0].isalpha()
            and gap[-1].isspace()
            and not gap.strip().isupper()
        )
    # A printed unit without a symbol needs a separate letter group.
    return any(c.isalpha() for c in quote) and any(c.isspace() for c in quote)


def _inline(claim, line):
    """An included condition and the claim can describe the very same occurrence."""
    phrase = line.rstrip(".!。")
    spans = list(_places(phrase, claim)) if phrase else []
    return spans[0] if len(spans) == 1 else None


def _support(quote, line, sources):
    """Bind a quantity to the cited line, never to a coincidental number elsewhere."""
    phrase = line.rstrip(".!。")
    for source in sources:
        for lo, hi in _places(phrase, source):
            for a, b in _places(quote, source):
                if lo <= a and b <= hi:
                    yield a - lo, b - lo


def value(quote):
    """The number of an amount with its sign or unit, as in “UP TO 30%” and “30%”."""
    text = _norm(quote or "")
    codes = [m[0].upper() for m in _UNIT_WORD.finditer(text) if m[0].upper() in _UNITS]
    return _DIGITS.findall(text), sorted(filter(_marker, text)), sorted(codes)


def _has_no_amount(line):
    """If nothing in a condition looks like money or a comparison. So no minimum is missing."""
    codes = _in_codes(line)
    return not (
        any(_material(c) for n, c in enumerate(line) if n not in codes)
        or _RELATION.search(line)
        or any(m[0].upper() in _UNITS for m in _UNIT_WORD.finditer(line))
    )


def _conflict(amounts, conditions):
    """Only lower eligibility. Never choose a price or convert units.

    The current contract describes a single promotion. A second distinct
    minimum, comparison clause or payment unit is not safe to consolidate.
    Use literal role-bound values only, not currency guessing on body text.
    """
    minima = [a for a in amounts if a["role"] == "minimum"]
    if not minima:
        return None
    currencies = set()
    for a in amounts:
        if a["role"] not in ("saving", "minimum", "price", "range"):
            continue
        value = _norm(a.get("quote") or "")
        codes = [
            m[0].upper() for m in _UNIT_WORD.finditer(value) if m[0].upper() in _UNITS
        ]
        if codes:
            currencies.update(codes)
        else:
            currencies.update(c for c in value if category(c) == "Sc")
    if len(currencies) > 1:
        return "The cited monetary units differ. Verify the offer and minimum in every source."
    values = {_norm(a["quote"]).casefold() for a in minima}
    if len(values) > 1:
        return "The minimum amounts differ. Check the full terms on every surface."
    literal = _norm(minima[0]["quote"])
    clauses = [line for line in conditions if any(_places(literal, line))]
    if len({line.rstrip(".!。").casefold() for line in clauses}) > 1:
        return "The conditions on the minimum differ. Check each complete clause."
    if len(clauses) > 1 and (
        len(clauses) != len(minima)
        or len({m["evidence_id"] for m in minima}) != len(minima)
    ):
        return "Check each occurrence of the minimum against its own cited source."
    return None


def check_amounts(tag, claim, limits, sources):
    """Map each cited quantity to one occurrence, even for equal-valued terms."""
    terms = tag.get("amounts")
    if terms is None:
        return (
            f"Check the amounts in “{claim}”. Copy each amount with its role and"
            " source. Use an empty amounts list only when none applies."
        )
    lines = [_norm(line) for line in (claim, *limits)]
    if any(re.search(r"\[[^\]\n]*\]|\{[^{}\n]*\}", line) for line in lines):
        return "Check the unresolved field in the printed offer before reporting it."
    # An occurrence has one owner. A condition repeated *inside* the claim is an
    # alias for that span, while two separate occurrences of $20 need two citations.
    # One copy occurrence may alias one condition. If art or another
    # surface repeats the same text, require its own source-bound amount.
    spans = {}
    claimed = set()
    for i, line in enumerate(lines[1:], start=1):
        span = _inline(lines[0], line)
        spans[i] = None if span in claimed else span
        if span is not None:
            claimed.add(span)

    def address(index, pos):
        span = spans.get(index)
        return (0, span[0] + pos) if span else (index, pos)

    pending = {
        address(i, j)
        for i, line in enumerate(lines)
        for codes in (_in_codes(line),)
        for j, c in enumerate(line)
        if _material(c) and j not in codes
    }
    used, covered = {}, set()
    # Bind the constrained terms before free-standing ones so JSON order cannot
    # decide which occurrence proves a minimum.
    for item in sorted(
        terms, key=lambda row: row["role"] not in ("minimum", "restriction")
    ):
        role, ref = item["role"], item["evidence_id"]
        quote = _norm(item.get("quote") or "")
        if role == "restriction":
            # Align the optional sentence punctuation exactly as _support does.
            quote = quote.rstrip(".!。")
        if not quote or not _quantity(role, quote):
            return (
                f"Check the {role} amount and cite its full printed value in “{claim}”."
            )
        options = sources.get(ref, ())
        for n, line in enumerate(lines):
            if (role in ("minimum", "restriction") and not n) or (
                role == "saving" and n
            ):
                continue
            # An inline term belongs to its own claim. The same words can
            # appear under another product in a different field.
            found = False
            span = spans.get(n)
            owner = lines[0] if span else line
            for start, end in _support(quote, owner, options):
                if span:
                    if start < span[0] or end > span[1]:
                        continue
                    start, end = start - span[0], end - span[0]
                positions = {address(n, j) for j in range(start, end)}
                if positions.isdisjoint(used):
                    pending.difference_update(positions)
                    used.update(dict.fromkeys(positions, role))
                    covered.add(n)
                    found = True
                    break
            if found:
                break
        else:
            if whole := _longer(quote, lines):
                return (
                    f"The {role} “{quote}” goes on in the ad. Copy it with its sign, as"
                    f" “{whole}”."
                )
            return f"The cited claim or condition does not show a separate {role} “{quote}”."
    if _financial_gap(lines, address, used):
        return "The printed unit needs a complete, separately cited amount in this condition."
    for i, text in enumerate(lines):
        if _unfilled(text, lambda j: used.get(address(i, j))):
            return (
                f"Check the minimum in “{text}”. Cite its own value and role. "
                "If it is missing, leave the amount unresolved."
            )
    if pending:
        n, _ = min(pending)
        return f"Check the amount in “{lines[n]}”. Copy every number with its complete unit and role."
    for n, span in spans.items():
        if n in covered or (span and any((0, j) in used for j in range(*span))):
            continue
        if _has_no_amount(lines[n]):
            continue
        # A standalone nonnumeric restriction is already quoted independently.
        # Inside a claim, ask for its role rather than guessing if "kr" is money.
        separate = any(
            _norm(sent).rstrip(".!。") == lines[n].rstrip(".!。")
            for sent in sentences(claim)
        )
        # The same unbound unit check applies to a separate condition. A
        # reader can cite an unpriced restriction verbatim to resolve ambiguity.
        if terms or (span and not separate):
            return f"Check the condition “{lines[n]}”. Cite the minimum or identify the non-numeric restriction."
    return _conflict(terms, lines[1:])
