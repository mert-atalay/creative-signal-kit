"""What a careful reader also says since 1.7.0, for the made-up labels of older tests.

The kit counts an offer, or “no offer”, only if the reader says which pictures and sounds
it looked at in full, and which other lines of the ad don't limit the offer. The older
tests are about something else, so their labels get both here. A test that is about one of
the two gives it itself, and then nothing is added.
"""

import re

LINE = r"[^\n.!?…。！？؟۔।]+[.!?…。！？؟۔।]*"


def amount(role, quote, evidence_id="body"):
    """One exact term supplied by the fictional reader, with its own citation."""
    return dict(role=role, quote=quote, evidence_id=evidence_id)


def looked_at(parts):
    """Every picture and every sound of these parts, looked at in full."""
    return [
        dict(surface=surface, part=n, state="inspected")
        for n, part in enumerate(parts, 1)
        for surface in (
            ("picture", "sound") if part["media"] == "video" else ("picture",)
        )
    ]


def other_lines(tag, texts):
    """The lines that aren't the offer or its condition, copied as they are.

    Of several sentences that were copied as the offer, the first one is the offer.
    """
    flat = lambda text: " ".join((text or "").split()).casefold()
    whole = tag.get("full_sentence")
    rest = re.findall(LINE, whole) if isinstance(whole, str) else []
    said = flat(rest[0]) if rest else ""
    limit = " ".join((tag.get("condition") or "").split()).casefold()
    found = []
    for text in texts:
        for line in re.findall(LINE, text or ""):
            line = " ".join(line.split())
            low = line.casefold()
            mine = said and said in low or limit and limit in low
            if re.search(r"\w", line) and not mine and line not in found:
                found.append(line)
    return found


def fill(labels, unit):
    """Add both to one set of labels, unless they are there."""
    labels.setdefault("inspection", looked_at(unit["parts"]))
    tag = labels.get("axes", {}).get("offer_type")
    if isinstance(tag, dict) and tag.get("offers_now") and "not_terms" not in tag:
        noted = [
            row["note"]
            for row in labels.get("evidence", ())
            if row.get("source") in ("ocr", "speech")
        ]
        quoted = [q for note in noted for q in re.findall('“([^”]*)”|"([^"]*)"', note)]
        words = [*unit["copy"].values(), *("".join(pair) for pair in quoted)]
        more = dict(offer_type=tag | dict(not_terms=other_lines(tag, words)))
        labels["axes"] = labels["axes"] | more
    return labels
