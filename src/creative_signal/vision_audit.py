"""Read-only evidence checks after schema and inventory validation.

These checks cannot establish that a model inspected a frame, read a word
correctly or saw a complete audio track. They constrain how labels are reused.
"""

import html
import re
from collections import Counter, defaultdict

from .evidence_basis import (
    absence,
    card_headline,
    coverage_refs,
    current_policy,
    needs_coverage,
    valid_copy,
)
from .offers import offer
from .quotes import given, quotes, stand, words

VISUAL = {"pixels", "ocr"}
AUDIO = {"sound", "speech"}
SPEAKING = {"dialogue", "voiceover", "sync_speech"}
# An evidence policy for opening-specific analysis, independent of delivery metrics.
OPENING_MS = 3000
CONTENT = VISUAL | AUDIO | {"primary", "headline"}
# A button or destination alone cannot substantiate a customer motivation.
CONTENT_AXES = {
    "need",
    "messaging_theme",
    "intended_audience",
    "angle",
    "objection",
    "benefit",
    "proof_type",
    "hook_tactic",
    "seasonality",
    "offer_type",
    "use_case",
    "mechanism",
    "awareness_cue",
}
TEMPORAL_AXES = {
    "first_reveal",
    "story_structure",
    "sequence_logic",
    "audio_role",
    "sound_off",
}
# These claims require the visual itself, even when OCR is available.
PIXELS_REQUIRED = {
    "framing",
    "camera",
    "style",
    "action",
    "contrast",
    "setting",
    "brand_mark",
    "visual_device",
}
ABSTENTIONS = {"unclear", "inapplicable"}
# These three say what an ad is about, and every comparison of two ads starts there. If
# one comes from the words alone, its note has to hold the exact words of that field.
DECIDING = ("need", "intended_audience", "angle")
WRITTEN = {
    "headline": "the headline",
    "primary": "the text above the ad",
    "platform_cta": "the button",
}
# Labellers were asked for exact words from these versions on. Older labels stay.
_ASKED = re.compile(r"(assistant-v([2-9]|\d\d)|evidence-v([5-9]|\d\d))(-|$)")
# What a unit and an ad call the field that a source stands for.
FIELD = dict(
    headline=("headline", "headline"),
    primary=("primary", "text"),
    platform_cta=("cta", "button"),
)


def written(source, copy):
    """The text of one field, or nothing if the ad has none there."""
    key, field = FIELD[source]
    return given(field, copy[key])


def _invented(pieces, anchor, copy):
    """The first of these quotes that the field doesn't have, or None."""
    # Older standalone quote checks mark a single still with part 1 even
    # for its main headline. Never fall back to it for a missing card title.
    part = anchor.get("part")
    if anchor["source"] == "headline" and part and (copy.get("cards") or part != 1):
        field = words(card_headline(copy, part))
    else:
        field = words(written(anchor["source"], copy))
    return next((piece for piece in pieces if not stand(piece, field)), None)


def unquoted(vision, copy):
    """The deciding labels with words that the ad doesn't have, or with none at all.

    Gives the source and the words that aren't there for each one. Every quote from a
    field is looked up, also next to a picture or to another quote that is right. What a
    picture, a sound or a word in the picture shows needs no quote, because the kit can't
    read it. A label that rests on words alone needs at least one quote.
    """
    anchors, found = {e["id"]: e for e in vision["evidence"]}, {}
    for name in DECIDING:
        tag = vision["axes"].get(name)
        if not tag or tag["value"] in ABSTENTIONS:
            continue
        cited = [anchors[k] for k in tag.get("evidence_ids", []) if k in anchors]
        said, proven = [e for e in cited if e["source"] in WRITTEN], len(cited)
        proven -= len(said)
        bare = []
        for anchor in said:
            pieces = quotes(anchor["note"])
            wrong = _invented(pieces or [anchor["note"]], anchor, copy)
            if wrong is None:
                proven += 1
            elif pieces:
                found.setdefault(name, (anchor["source"], wrong))
            else:
                bare.append((anchor["source"], wrong))
        if bare and not proven:
            found.setdefault(name, bare[0])
    return found


def _cut_off(text):
    """Check for an unfinished claim inside quotation marks or brackets."""
    return bool(
        re.search(
            r"""(?:…|\.{3,})[\s"'»›”’）)\]}」』.!?。！？]*$""", html.unescape(text)
        )
    )


def not_checked(gaps):
    """Why a “none” doesn't count, with what it left out."""
    from .problems import listed

    return (
        f"It says that there is none, but not that somebody looked at {listed(gaps)}."
        " So nobody knows."
    )


def _coverage(part, intervals):
    """Union of declared half-open intervals. Sampling telemetry is unavailable."""
    duration = part["duration_ms"]
    row = {
        "part": part["part"],
        "duration_ms": duration,
        "sampled_ms": None,
        "opening_annotated": None,
        "ending_annotated": None,
        "segments": len(intervals),
        "gaps_ms": [],
        "annotated_ms": None,
    }
    if duration is None:
        return row
    cursor = 0
    for start, end in sorted(intervals):
        if start > cursor:
            row["gaps_ms"].append([cursor, start])
        cursor = max(cursor, end)
    if cursor < duration:
        row["gaps_ms"].append([cursor, duration])
    row["annotated_ms"] = duration - sum(b - a for a, b in row["gaps_ms"])
    row["opening_annotated"] = not row["gaps_ms"] or row["gaps_ms"][0][0] != 0
    row["ending_annotated"] = not row["gaps_ms"] or row["gaps_ms"][-1][1] != duration
    return row


def _tag_issue(tag, anchors, minimum):
    if tag["value"] in ABSTENTIONS:
        return tag["value"]
    ids = tag.get("evidence_ids", [])
    if not ids or any(k not in anchors or not anchors[k]["note"].strip() for k in ids):
        return "missing_evidence"
    if tag["confidence"] is None or tag["confidence"] < minimum:
        return "low_confidence"
    return None


def _opening_copy(anchor):
    return anchor["source"] in {"headline", "primary"} and anchor.get("part") in (None, 1)


def _axis_issue(name, value, evidence, video, gap):
    sources = {e["source"] for e in evidence}
    if name == "headline_tactic" and "headline" not in sources:
        return "needs_headline"
    if name in ("asset_type", "visual_format") and not sources & VISUAL:
        return "needs_visual"
    if name in CONTENT_AXES and not sources & CONTENT:
        return "needs_content"
    if name == "hook_tactic" and not any(
        _opening_copy(e) or e["part"] == 1 for e in evidence
    ):
        return "needs_opening"
    if name == "opening_channel":
        opening = {
            e["source"]
            for e in evidence
            if e["part"] == 1 or _opening_copy(e)
        }
        channels = {
            "visual": {"pixels"},
            "on_art_text": {"ocr"},
            "speech": {"speech"},
            "sound": {"sound"},
            "post_text": {"headline", "primary"},
        }
        if value == "mixed" and sum(bool(s & opening) for s in channels.values()) < 2:
            return "needs_multiple_channels"
        if value in channels and not channels[value] & opening:
            return "needs_opening_channel"
    if (
        name in {"speaker_role", "voice_style"}
        and value != "none"
        and not sources & {"speech", "ocr", "headline", "primary"}
    ):
        return "needs_attributed_words"
    if name in {"call_to_action", "cta_commitment"} and not sources & (
        CONTENT | {"platform_cta"}
    ):
        return "needs_action_cue"
    if name == "first_reveal" and not sources & (VISUAL | AUDIO):
        return "needs_part_evidence"
    if name == "story_structure" and not sources & (CONTENT | {"sequence"}):
        return "needs_content"
    if name == "sequence_logic" and not sources & (VISUAL | AUDIO | {"sequence"}):
        return "needs_sequence"
    if name == "audio_role":
        if not video:
            return "needs_video"
        if value in SPEAKING and "speech" not in sources:
            return "needs_speech"
        if (
            value in ("music", "ambient", "silent", "effects")
            and "sound" not in sources
        ):
            return "needs_sound"
        if not sources & AUDIO:
            return "needs_audio"
    if name == "sound_off":
        if not video:
            return "needs_video"
        if not sources & VISUAL:
            return "needs_visual"
        if not sources & AUDIO:
            return "needs_audio"
    if gap and name in TEMPORAL_AXES:
        return "annotation_gap"
    return None


def _segment_issue(name, value, anchors, segment, video):
    for e in anchors:
        if e["part"] != segment["part"] or e["source"] not in VISUAL:
            return "needs_matching_visual"
        if video and not (
            segment["start_ms"] <= e["start_ms"] < e["end_ms"] <= segment["end_ms"]
        ):
            return "outside_interval"
    if name == "camera" and not video:
        return "needs_video"
    needs_pixels = (
        name in PIXELS_REQUIRED
        or (name == "visible_cta" and value in {"button", "both", "absent"})
        or (name == "subject" and value != "text")
    )
    if needs_pixels and not any(e["source"] == "pixels" for e in anchors):
        return "needs_pixels"
    return None


def _in_opening(anchor, first_end):
    # A broad whole-clip citation cannot establish where within the clip a cue occurs.
    return (
        first_end is not None
        and anchor["part"] == 1
        and anchor["start_ms"] is not None
        and anchor["end_ms"] is not None
        and 0 <= anchor["start_ms"] < anchor["end_ms"] <= min(first_end, OPENING_MS)
    )


def opening_tags(unit, audit=None):
    """Return opening-specific visual choices without suppressing valid later evidence.

    Use a raw creative with its audit or an already audited, confidence-gated
    ledger snapshot. Preserve segment labels in both representations.
    """
    if unit["completeness"] != "full":
        return {}
    source = (unit.get("vision") or {}) if audit is not None else unit
    segments = source.get("segments", [])
    if (
        not segments
        or segments[0]["part"] != 1
        or segments[0]["start_ms"] not in (0, None)
    ):
        return {}
    segment = segments[0]
    if audit is not None:
        values = audit["segments"][0]["eligible_tags"]
    else:
        values = {
            key: tag["value"]
            for key, tag in segment["tags"].items()
            if tag["value"] not in ABSTENTIONS
        }
    if segment["end_ms"] is None:
        return values.copy()
    lookup = {
        e["id"]: e for e in source["evidence"] if _in_opening(e, segment["end_ms"])
    }
    opening = {}
    for key, value in values.items():
        refs = [lookup[k] for k in segment["tags"][key]["evidence_ids"] if k in lookup]
        if refs and not _segment_issue(key, value, refs, segment, True):
            opening[key] = value
    return opening


def audit_unit(unit, minimum):
    """Return eligible values plus exact reasons for all withheld labels.

    Supply one validated batch unit and the brand's confidence floor. The input
    remains intact. An eligible label is still an observation, never an approval.
    """
    if (
        isinstance(minimum, bool)
        or not isinstance(minimum, (int, float))
        or not 0 <= minimum <= 1
    ):
        raise ValueError("Expected a confidence floor between 0 and 1")
    vision = unit.get("vision") or {}
    anchors = {e["id"]: e for e in vision.get("evidence", [])}
    declared = defaultdict(list)
    for s in vision.get("segments", []):
        declared[s["part"]].append((s["start_ms"], s["end_ms"]))
    coverage = [_coverage(p, declared[p["part"]]) for p in unit["parts"]]
    videos = {p["part"] for p in unit["parts"] if p["media"] == "video"}
    warnings = []
    if not vision:
        warnings.append(
            "No vision labels. Tag this version before comparing its content."
        )
    elif unit["completeness"] != "full":
        warnings.append("Partial creative. Only supported part labels can be reused.")
    gap = False
    for c in coverage if vision else ():
        if c["gaps_ms"]:
            gap = True
            first = c["gaps_ms"][0]
            warnings.append(
                f"Part {c['part']} lacks annotations from {first[0]} to {first[1]} ms. "
                "Check all gaps against the original clip."
            )
        elif not c["segments"]:
            warnings.append(f"Part {c['part']} has no annotation.")
    if videos:
        warnings.append(
            "Video intervals describe annotations. Actual frame and audio sampling are unknown."
        )

    eligible, issues, segments = {}, {}, []
    asked = vision and _ASKED.match(vision.get("prompt_version") or "")
    bare = unquoted(vision, unit["copy"]) if asked else {}
    promise = offer(unit)
    descriptive, states, checked, unseen = {}, {}, {}, {}
    scoped = current_policy(vision)
    supplied = dict(
        unit.get("copy", {}), parts=unit["parts"], completeness=unit["completeness"]
    )
    for name, tag in vision.get("axes", {}).items():
        problem = _tag_issue(tag, anchors, minimum)
        if needs_coverage(name, tag["value"], vision) and (
            scoped or unit["completeness"] == "full"
        ):
            ids, gaps = coverage_refs(name, tag, supplied, vision, minimum)
            if gaps or not ids:
                problem, unseen[name] = "incomplete_review", gaps
            elif not problem:
                checked[name] = ids
        if not problem and name in bare:
            problem = "needs_quote"
        if not problem and unit["completeness"] != "full":
            problem = "partial_creative"
        if not problem:
            evidence = [anchors[k] for k in tag["evidence_ids"]]
            problem = _axis_issue(name, tag["value"], evidence, bool(videos), gap)
            if scoped and not problem:
                if any(
                    e["source"] in WRITTEN
                    and not valid_copy(e, unit["copy"], excerpt=name in DECIDING)
                    for e in evidence
                ):
                    problem = "needs_quote"
                elif name in {
                    "need",
                    "angle",
                    "benefit",
                    "intended_audience",
                    "proof_type",
                    "messaging_theme",
                } and all(
                    e["source"] in WRITTEN
                    and _cut_off(written(e["source"], unit["copy"]))
                    for e in evidence
                ):
                    problem = "incomplete_review"
            if (
                not problem
                and name == "sound_off"
                and vision["axes"].get("audio_role", {}).get("value") in SPEAKING
                and not any(e["source"] == "speech" for e in evidence)
            ):
                problem = "needs_speech"
            if (
                not problem
                and name in {"opening_channel", "hook_tactic"}
                and 1 in videos
            ):
                first = next((end for start, end in declared[1] if start == 0), None)
                early = [
                    e
                    for e in evidence
                    if _opening_copy(e) or _in_opening(e, first)
                ]
                if not early or _axis_issue(name, tag["value"], early, True, gap):
                    problem = "needs_opening"
        if not problem:
            if name == "offer_type" and promise and promise["doubt"]:
                if promise["mentioned"]:
                    descriptive[name] = tag["value"]
                problem = "offer_needs_check"
            else:
                eligible[name] = descriptive[name] = tag["value"]
        if problem:
            issues[name] = problem
        if name == "offer_type" and problem == "low_confidence":
            if promise and promise["mentioned"]:  # The words are in the ad.
                descriptive[name] = tag["value"]
        states[name] = (
            "unknown"
            if name not in descriptive
            else "absent"
            if absence(name, tag["value"])
            else "present"
        )

    counts = Counter(issues.values())
    for s in vision.get("segments", []):
        part_tags, part_issues = {}, {}
        for name, tag in s["tags"].items():
            problem = _tag_issue(tag, anchors, minimum)
            if not problem:
                evidence = [anchors[k] for k in tag["evidence_ids"]]
                problem = _segment_issue(
                    name, tag["value"], evidence, s, s["part"] in videos
                )
            if problem:
                part_issues[name] = problem
                counts[problem] += 1
            else:
                part_tags[name] = tag["value"]
        segments.append(
            {
                "part": s["part"],
                "start_ms": s["start_ms"],
                "end_ms": s["end_ms"],
                "eligible_tags": part_tags,
                "tag_issues": part_issues,
            }
        )

    if vision and not eligible and unit["completeness"] == "full":
        warnings.append("No whole-ad label cleared the evidence checks.")
    if any(not s["eligible_tags"] for s in segments):
        warnings.append("At least one annotation has no eligible visual labels.")
    if counts["low_confidence"]:
        warnings.append(
            f"Labels below the confidence floor · {counts['low_confidence']}"
        )
    unsupported = sum(
        n
        for reason, n in counts.items()
        if reason
        not in ABSTENTIONS | {"low_confidence", "partial_creative", "annotation_gap"}
    )
    if unsupported:
        warnings.append(f"Labels needing better source evidence · {unsupported}")
    return {
        "warnings": warnings,
        "withheld_axes": sorted(issues),
        "eligible_axes": eligible,
        "descriptive_axes": descriptive,
        "evidence_states": states,
        "checked_sources": checked,
        "unchecked_sources": unseen,
        "axis_issues": issues,
        "segments": segments,
        "coverage": coverage,
        "issue_counts": dict(sorted(counts.items())),
    }
