"""Link explicit observations to the relevant material without creating evidence."""

import html
import json
import re
from hashlib import sha256

from .quotes import covers, given, left_out, locate, quotes, stand, words

COPY = {
    "headline": ("headline", "headline"),
    "primary": ("primary", "text"),
    "platform_cta": ("cta", "button"),
}
CALLED = {
    "headline": "the headline",
    "primary": "the post text",
    "platform_cta": "the button",
}
VISUAL = {"ocr", "pixels"}
NEGATIVES = {
    "offer_type": "none",
    "proof_type": "none",
    "hook_tactic": "none",
    "headline_tactic": "none",
    "seasonality": "evergreen",
}


def card_digest(cards):
    """Bind an imported reading to the ordered, separately exported headlines."""
    if cards and any(cards):
        return sha256(json.dumps(cards).encode()).hexdigest()
    return None


def card_headline(copy, n):
    cards = copy.get("cards", ())
    return cards[n - 1] if n and 1 <= n <= len(cards) else ""


def absence(name, value):
    return name in NEGATIVES and NEGATIVES[name] == value


def _located(piece, text, excerpt):
    """Only a quoted topic may use separated spans, in the original order.

    An omission never stands for coverage, an offer, a condition or proof.
    The ordinary whole-word check already handles a continuous passage
    with trailing punctuation. Leave its separate coverage rules untouched.
    """
    if locate(piece, text, any_case=True):
        return True
    if not excerpt:
        return False
    parts = re.split(r"…|\.{3}", piece)
    if len(parts) == 1:
        return False
    cursor = 0
    for part in parts:
        if not words(part):
            return False
        end = next(
            (j for i, j in locate(part, text, any_case=True) if i >= cursor), None
        )
        if end is None:
            return False
        cursor = end
    return True


def valid_copy(anchor, copy, *, excerpt=False):
    """A quote from the wrong field does not establish that a source was read."""
    key, slot = COPY[anchor["source"]]
    text = given(slot, copy.get(key))
    if anchor["source"] == "headline" and anchor.get("part"):
        text = card_headline(copy, anchor["part"])
    # A bare note must itself be a literal passage. Otherwise all([]) makes
    # any original prose count even when it never appeared in the source.
    quoted = quotes(anchor["note"])
    pieces = quoted or [anchor["note"]]
    source = words(html.unescape(text))
    return bool(text and anchor["note"].strip()) and all(
        piece.strip()
        and _located(
            html.unescape(piece), html.unescape(text), excerpt and bool(quoted)
        )
        and (
            stand(html.unescape(piece), source)
            # A text of signs alone, such as 🎉, has no words to compare.
            or not source
            and "".join(piece.split()) == "".join(text.split())
        )
        for piece in pieces
    )


def _spans(intervals, end):
    cursor = 0
    for start, stop in sorted(intervals):
        if start > cursor:
            return False
        cursor = max(cursor, stop)
    return cursor >= end


def _segment_shown(segment, lookup, minimum):
    """If a part has a description of its own, so that it wasn't left out."""
    return any(
        tag["value"] not in {"unclear", "inapplicable", "none", "absent"}
        and tag["confidence"] is not None
        and tag["confidence"] >= minimum
        and any(
            lookup[key]["source"] in VISUAL
            and lookup[key]["part"] == segment["part"]
            and lookup[key]["note"].strip()
            for key in tag["evidence_ids"]
        )
        for tag in segment["tags"].values()
    )


def whole_view(box):
    """A corner of a picture says nothing about the rest of it."""
    return box is None or (box[2] - box[0] >= 0.8 and box[3] - box[1] >= 0.8)


def _surfaces(parts):
    """Each picture and sound somebody has to look at or listen to, and its name."""
    many = len(parts) > 1
    for part in parts:
        n = part["part"]
        video = part["media"] == "video" if "media" in part else part["duration_ms"]
        called = f"card {n}" if many else "the video" if video else "the picture"
        yield "picture", n, called
        if video:
            yield "sound", n, f"the sound of {called}"


def uninspected(vision, parts):
    """The pictures and sounds that nobody said they looked at as a whole.

    A place or a time in a note only shows where one thing is. It doesn't say that
    somebody saw the rest, so a missing answer is unknown.
    """
    states = {}
    for row in vision.get("inspection") or ():
        states.setdefault((row["surface"], row["part"]), set()).add(row["state"])
    return [
        called
        for surface, n, called in _surfaces(parts)
        if states.get((surface, n)) != {"inspected"}
    ]


def _all_of_it(notes, text):
    """If the quotes in these notes hold every word and sign of a text.

    Several quotes can add up. What an ellipsis skips stays open.
    """
    text, pieces = html.unescape(text), []
    find = lambda some: locate(some, text, any_case=True)
    for note in notes:
        said = quotes(note)  # A note without any marks can be somebody's own words.
        parts = [
            one
            for piece in said
            for one in ([piece] if find(piece) else re.split(r"…|\.{3}", piece))
            if one.strip()
        ]
        # A note with words that aren't there can't show that somebody read this text.
        if parts and all(find(one) for one in parts):
            pieces += parts
    return bool(pieces) and not left_out(pieces, text)


def coverage_refs(name, tag, text, vision, minimum=0):
    """The evidence with which this tag looked at the ad, and what it left out.

    Only what the tag names itself counts. Evidence of another tag shows that somebody
    saw a part, not that they looked for this there. It never infers a value.
    """
    if text.get("completeness") != "full":
        return [], ["the whole ad"]
    anchors = {e["id"]: e for e in vision["evidence"]}
    own = [anchors[key] for key in tag["evidence_ids"] if key in anchors]
    # Spend and advice rest on “no offer”. So it needs every word, and somebody who says
    # that they saw and heard all of it.
    used, gaps, offer = {}, [], name == "offer_type"
    for source, (key, slot) in COPY.items():
        if name == "headline_tactic" and source != "headline":
            continue
        if source == "platform_cta" and name not in ("offer_type", "seasonality"):
            continue
        field = given(slot, text.get(key))
        said = [e for e in own if e["source"] == source and not e.get("part")]
        if not field:
            if name == "headline_tactic":
                gaps.append("the headline")
        elif (_all_of_it if offer or name == "seasonality" else covers)(
            [e["note"] for e in said], field
        ):
            used |= {e["id"]: None for e in said}
        else:
            gaps.append(CALLED[source])
    if offer or name == "seasonality":
        for n, title in enumerate(text.get("cards", ()), 1):
            if not title:
                continue
            cited = [e for e in own if e["source"] == "headline" and e.get("part") == n]
            if _all_of_it([e["note"] for e in cited], title):
                used |= {e["id"]: None for e in cited}
            else:
                gaps.append(f"the headline of card {n}")
    if name == "headline_tactic":
        return list(used), gaps

    many = len(text["parts"]) > 1
    for part in text["parts"]:
        n, duration = part["part"], part["duration_ms"]
        called = f"card {n}" if many else "the video" if duration else "the picture"
        mine = [e for e in own if e["part"] == n and e["note"].strip()]
        channels = {called: [e for e in mine if e["source"] in VISUAL]}
        channels[called] = [e for e in channels[called] if whole_view(e.get("box"))]
        if duration:
            heard = [e for e in mine if e["source"] in {"speech", "sound"}]
            channels[f"the sound of {called}"] = heard
        for channel, found in channels.items():
            times = [(e.get("start_ms"), e.get("end_ms")) for e in found]
            times = [span for span in times if None not in span]
            if found and (not duration or _spans(times, duration)):
                used |= {e["id"]: None for e in found}
            else:
                gaps.append(channel)
        if current_policy(vision) and not offer:  # Gemini describes each part too.
            rows = [seg for seg in vision["segments"] if seg["part"] == n]
            times = [(seg["start_ms"], seg["end_ms"]) for seg in rows]
            if (
                not rows
                or not all(_segment_shown(seg, anchors, minimum) for seg in rows)
                or duration
                and (any(None in span for span in times) or not _spans(times, duration))
            ):
                gaps.append(called)
        if name == "hook_tactic":
            break
    if offer or name == "seasonality":
        gaps += uninspected(vision, text["parts"])
    return list(used), list(dict.fromkeys(gaps))


def needs_coverage(name, value, vision):
    """If a tag says that something isn't there, and has to show where it looked.

    No offer and no timing cue require complete surface evidence on every route.
    Preserve the previous evidence policy for other axes.
    """
    if not absence(name, value):
        return False
    return name in ("offer_type", "seasonality") or (
        vision.get("source") != "human" and current_policy(vision)
    )


def poster_refs(name, tag, text, vision):
    """A text-led still can use the image evidence behind its layout and subject."""
    if (name, tag["value"]) not in {
        ("asset_type", "graphic"),
        ("visual_format", "type_poster"),
    }:
        return []
    if (
        text.get("format") != "static"
        or text.get("completeness") != "full"
        or len(vision["segments"]) != 1
    ):
        return []
    segment = vision["segments"][0]
    ids = {}
    for field, expected in (("layout", "text_led"), ("subject", "text")):
        support = segment["tags"].get(field)
        if not support or support["value"] != expected or not support["evidence_ids"]:
            return []
        if support["confidence"] is None or support["confidence"] < tag["confidence"]:
            return []
        ids.update(dict.fromkeys(support["evidence_ids"]))
    return list(ids) if len(ids) <= 64 else []


def current_policy(vision):
    """The first adapter to record coverage-based absences is Gemini v9."""
    return bool(
        re.match(r"^evidence-v(?:9|[1-9]\d+)(?:-|$)", vision.get("prompt_version", ""))
    )
