"""Explicit, offline analysis of saved replies. Never manufacture a whole-ad record.

A receipt fingerprint must come from the operator's separate trusted run log.
This verifies consistency with that log and current input bytes. It cannot
authenticate a vendor, prove visibility or confer processing rights by itself.
"""

import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

from . import gemini, provider, vision_audit, offer_amounts
from .quotes import quotes, spelled
from .evidence_basis import COPY, absence, valid_copy
from .intake import bound_media, now
from .operations import digest, encode, decode, ordinary
from .review import check, ts, validate_inventory

VERSION = "field-review-v1"
HOLD = {
    "offer_type",
    "price",
    "discount",
    "amount",
    "minimum",
    "offers_now",
    "price_range",
    "savings",
    "commercial_approval",
    "approval",
    "approved",
}
SAFE_AXES = frozenset(
    "asset_type visual_format intended_audience need messaging_theme angle "
    "hook_tactic headline_tactic seasonality story_structure proof_type objection "
    "benefit call_to_action first_reveal audio_role sound_off sequence_logic "
    "mechanism use_case speaker_role voice_style opening_channel awareness_cue "
    "cta_commitment".split()
)


def _hash(raw):
    return sha256(raw).hexdigest()


def _payload_hash(body, profile):
    if profile == "developer":
        return _hash(body)
    check(profile == "vertex-us-low", "Unknown transport profile.")
    payload = decode(body)
    payload["generationConfig"].update(
        maxOutputTokens=10500,
        thinkingConfig={"thinkingLevel": "LOW"},
        mediaResolution="MEDIA_RESOLUTION_MEDIUM",
    )
    return digest(payload)


def _receipt(brand, taxonomy, unit_bytes, response_bytes, model, receipt, pin):
    check(
        isinstance(receipt, dict)
        and set(receipt)
        == {
            "model",
            "profile",
            "locale",
            "prompt_version",
            "share_glossary",
            "share_labels",
            "unit_sha256",
            "response_sha256",
            "request_sha256",
            "observed_at",
            "scope_sha256",
        }
        and digest(receipt) == pin,
        "The trusted receipt is missing or changed.",
    )
    check(
        receipt["profile"] in ("developer", "vertex-us-low")
        and receipt["model"] == model
        and receipt["prompt_version"] in (gemini.PROMPT_VERSION, gemini.PREVIOUS_PROMPT)
        and type(receipt["share_glossary"]) is bool
        and type(receipt["share_labels"]) is bool,
        "Unknown observation recipe.",
    )
    check(
        type(unit_bytes) is bytes
        and _hash(unit_bytes) == receipt["unit_sha256"]
        and type(response_bytes) is bytes
        and 0 < len(response_bytes) <= gemini._MAX_RESPONSE
        and _hash(response_bytes) == receipt["response_sha256"]
        and receipt["scope_sha256"] == digest([brand, taxonomy]),
        "Source, scope or response changed.",
    )
    unit = decode(unit_bytes)
    check(
        unit.get("vision") is None
        and unit.get("completeness") == "full"
        and unit.get("checks", {}).get("rights") == "documented",
        "Use a complete authorized source revision.",
    )
    check(ts(receipt["observed_at"]) <= ts(now()), "Future observation.")
    validate_inventory(
        brand,
        taxonomy,
        dict(
            schema_version="1.0",
            workspace_id=brand["workspace_id"],
            brand_version=brand["version"],
            as_of=receipt["observed_at"],
            overlaps=[],
            inventory=dict(captured_at=None, complete=False, scope_verified=False),
            units=[unit],
        ),
    )
    check(
        gemini._parse(response_bytes.decode("utf8")).get("modelVersion") == model,
        "Model identity does not match.",
    )
    return unit


def _bad_links(data, unit):
    invalid = {}
    anchors = {e["id"]: e for e in data["evidence"]}
    check(len(anchors) == len(data["evidence"]), "Duplicate evidence id.")
    check(len(anchors) <= 5000, "Too many anchors.")
    for i, e in anchors.items():
        box = e["box"]
        if len(e["note"]) > 220:
            invalid[i] = "overlong_note"
        elif box is not None and (
            len(box) != 4
            or any(not 0 <= n <= 1 for n in box)
            or box[0] >= box[2]
            or box[1] >= box[3]
            or e["source"] not in ("pixels", "ocr")
        ):
            invalid[i] = "invalid_region"
        # The final per-axis audit separately disallows excerpted copy for
        # coverage, offers and other fields that require one continuous span.
        elif e["source"] in COPY and not valid_copy(e, unit["copy"], excerpt=True):
            invalid[i] = "nonliteral_copy"
    # A frame assigning an anchor to a different card or clip makes every consumer
    # of that id suspect. Keep its siblings and duration inventory unchanged.
    for seg in data["segments"]:
        for tag in seg["tags"].values():
            for ref in tag["evidence_ids"]:
                a = anchors.get(ref)
                if not a:
                    invalid[ref] = "unknown_reference"
                elif a["source"] not in ("pixels", "ocr") or a["part"] != seg["part"]:
                    invalid.setdefault(ref, "segment_scope")
                elif (
                    seg["start_ms"] is not None
                    and unit["format"] == "video"
                    and (
                        a["start_ms"] is None
                        or a["end_ms"] is None
                        or seg["end_ms"] is None
                        or not seg["start_ms"]
                        <= a["start_ms"]
                        < a["end_ms"]
                        <= seg["end_ms"]
                    )
                ):
                    invalid.setdefault(ref, "segment_scope")
    return invalid


def _dual_support(data, unit, offer, protected, invalid):
    """An availability notice may corroborate an independent descriptive tag.

    Never use a broken citation, a price, an unexamined condition or a second ID
    for the same passage. No offer, proof, benefit or CTA can use this exception.
    """
    anchors = {a["id"]: a for a in data["evidence"]}
    claim = offer.get("full_sentence")
    if not (
        protected
        and protected.isdisjoint(invalid)
        and offer.get("value") == "availability"
        and offer.get("offers_now") == "yes"
        and offer.get("source_kind") in ("image", "both")
        and offer.get("ending") == "complete"
        and offer.get("condition", "") is None
        and offer.get("amounts") == []
        and isinstance(offer.get("not_terms"), list)
        and claim
        and claim.strip()
    ):
        return {}

    def monetary(text):
        # Short currency abbreviations also occur as everyday words. Treat
        # a code as commercial when capitalised, beside digits, or in an
        # incomplete purchasing condition. Never parse or infer an amount.
        return (
            any(map(offer_amounts._marker, text))
            or offer_amounts._unfilled(text, lambda position: None)
            or offer_amounts._financial_gap([text], lambda i, p: p, {})
            or any(
                hit.group().upper() in offer_amounts._UNITS
                and (
                    hit.group().isupper()
                    or text[: hit.start()].rstrip()[-1:].isnumeric()
                    or text[hit.end() :].lstrip()[:1].isnumeric()
                )
                for hit in offer_amounts._UNIT_WORD.finditer(text)
            )
        )

    def literal(text):
        return spelled(text).casefold().strip('“”"')

    if monetary(claim) or any(monetary(anchors[k]["note"]) for k in protected):
        return {}

    def independent(a):
        if a["source"] not in ("headline", "primary") or not valid_copy(
            a, unit["copy"]
        ):
            return False
        pieces = quotes(a["note"]) or [a["note"]]
        return all(
            literal(part) not in literal(anchors[k]["note"])
            and literal(anchors[k]["note"]) not in literal(part)
            for k in protected
            for part in pieces
        )

    supported = {}
    for axis in (
        "intended_audience",
        "awareness_cue",
        "use_case",
        "story_structure",
        "speaker_role",
        "voice_style",
    ):
        ids = set(data["axes"].get(axis, {}).get("evidence_ids", []))
        shared = ids & protected
        if (
            not shared
            or ids & set(invalid)
            or any(monetary(anchors[k]["note"]) for k in ids)
        ):
            continue
        if all(
            anchors[k]["source"] == "ocr"
            and anchors[k]["box"]
            and literal(anchors[k]["note"]) == literal(claim)
            for k in shared
        ) and any(independent(anchors[k]) for k in ids - protected):
            supported[axis] = shared
    return supported


def _project(data, unit):
    """A temporary candidate for the unchanged provider validator; never exported."""
    invalid = _bad_links(data, unit)
    check(
        any(
            x in ("overlong_note", "invalid_region", "segment_scope")
            for x in invalid.values()
        ),
        "Unsupported failure, cannot isolate.",
    )
    check(
        "unknown_reference" not in invalid.values(),
        "An unresolved reference blocks replay.",
    )
    offer = data["axes"].get("offer_type", {})
    protected = {m["evidence_id"] for m in offer.get("amounts", [])}
    known = {e["id"] for e in data["evidence"]}
    check(protected <= known, "Unbound amount evidence.")
    if protected or offer.get("value") not in (None, "unclear", "inapplicable", "none"):
        protected.update(offer.get("evidence_ids", []))
    for row in [
        *data["axes"].values(),
        *(t for s in data["segments"] for t in s["tags"].values()),
    ]:
        ids = row["evidence_ids"]
        check(
            set(ids) <= known and len(ids) == len(set(ids)) <= 64, "Invalid references."
        )
    dual = _dual_support(data, unit, offer, protected, invalid)
    for ref in protected:
        invalid.setdefault(ref, "commercial_evidence")
    retained = set().union(*dual.values())
    out = deepcopy(data)
    out["evidence"] = [
        e for e in out["evidence"] if e["id"] not in invalid or e["id"] in retained
    ]

    def unknown():
        return {"value": "unclear", "confidence": None, "evidence_ids": []}

    held = {}
    for n, tag in data["axes"].items():
        why = None
        if n in HOLD or n not in SAFE_AXES:
            why = "commercial_or_custom_field"
        elif tag["value"] in vision_audit.ABSTENTIONS:
            why = tag["value"]
        elif absence(n, tag["value"]) or tag["value"] in (
            "none",
            "absent",
            "no",
            "silent",
        ):
            why = "requires_intact_record"
        elif not tag["evidence_ids"]:
            why = "missing_evidence"
        else:
            why = next(
                (
                    invalid[k]
                    for k in tag["evidence_ids"]
                    if k in invalid and k not in dual.get(n, ())
                ),
                None,
            )
        if why:
            held[n] = why
            out["axes"][n] = unknown()
    if "audio_role" in held and "sound_off" in out["axes"]:
        held.setdefault("sound_off", "dependent_audio")
        out["axes"]["sound_off"] = unknown()
    for seg in out["segments"]:
        for n, t in seg["tags"].items():
            if set(t["evidence_ids"]) & set(invalid):
                seg["tags"][n] = unknown()
    return out, held, sorted(set(invalid.values())), dual


def diagnose(
    *,
    brand,
    taxonomy,
    model,
    unit_bytes,
    media,
    response_bytes,
    receipt,
    receipt_sha256,
):
    """Read one previously authorized attempt. Return a scoped tag map or abstain."""
    unit = _receipt(
        brand, taxonomy, unit_bytes, response_bytes, model, receipt, receipt_sha256
    )
    minimum = brand["policy"]["minimum_confidence"]
    source = receipt["prompt_version"]
    profile = receipt["profile"]
    meta = dict(
        unit=unit,
        brand=brand,
        taxonomy=taxonomy,
        media=media,
        model_ref=gemini.model_ref(model),
        locale=receipt["locale"],
        processing_authorized=True,
        observed_at=receipt["observed_at"],
        share_labels=receipt["share_labels"],
        share_glossary=receipt["share_glossary"],
        prompt_version=source + ("-vertex-us" if profile == "vertex-us-low" else ""),
    )
    head = dict(
        contract=VERSION,
        revision_id=unit["revision_id"],
        taxonomy_version=taxonomy["version"],
        observed_at=receipt["observed_at"],
        request_sha256=receipt["request_sha256"],
        scope_sha256=receipt["scope_sha256"],
        receipt_sha256=receipt_sha256,
        unit_sha256=receipt["unit_sha256"],
        response_sha256=receipt["response_sha256"],
        network=False,
        saved=False,
        commercial_approval=False,
        automatic_reuse=False,
        uses=["creative_filter", "creative_comparison"],
        prompt_version=source,
    )
    state = {}

    class Saved:
        def observe(self, **kwargs):
            body, wire = gemini._request(**kwargs, prompt_version=source)
            check(
                _payload_hash(body, profile) == receipt["request_sha256"],
                "Request changed.",
            )
            state["matched"] = True
            parsed = gemini._decode(response_bytes, wire)
            if "projection" not in state:
                state["original"] = deepcopy(parsed)
            else:
                parsed = state["projection"]
            return gemini._observation(parsed, kwargs["schema"], kwargs["text"])

    def reject(why):
        return dict(
            head,
            state="rejected",
            whole_record_valid=False,
            root_reasons=[why],
            eligible={},
            axis_issues=dict.fromkeys(taxonomy["axes"], why),
        )

    held = {}
    dual = {}
    reasons = []
    try:
        vision = provider.annotate_unit(observer=Saved(), **meta)
    except ValueError:
        if not state.get("matched"):
            raise
        if "original" not in state:
            return reject("invalid_wire")
        try:
            state["projection"], held, reasons, dual = _project(state["original"], unit)
            vision = provider.annotate_unit(observer=Saved(), **meta)
        except (ValueError, TypeError, KeyError):
            return reject("non_isolatable")
    audit = vision_audit.audit_unit(dict(unit, vision=vision), minimum)
    partial = "projection" in state
    labels = audit["eligible_axes"].copy()
    reasons_by_axis = {**audit["axis_issues"], **held}
    if partial:
        # Verify every recovered field retains its own exact confidence, value
        # and set of direct citations, with no new label projected from a sibling.
        for n in list(labels):
            original = state["original"]["axes"].get(n)
            if (
                n in held
                or n not in SAFE_AXES
                or not original
                or original != vision["axes"][n]
            ):
                del labels[n]
                reasons_by_axis.setdefault(n, "not_independent")
        if "sound_off" in labels and "audio_role" not in labels:
            del labels["sound_off"]
            reasons_by_axis["sound_off"] = "dependent_audio"
    check(
        set(labels).isdisjoint(reasons_by_axis)
        and set(labels) | set(reasons_by_axis) == set(taxonomy["axes"]),
        "Field review is incomplete.",
    )
    return dict(
        head,
        state="partial_diagnostic" if partial else "stock_valid",
        whole_record_valid=not partial,
        root_reasons=reasons,
        corroborated_fields=sorted(set(dual) & set(labels)),
        eligible=labels,
        axis_issues=reasons_by_axis,
        evidence={
            n: dict(
                confidence=vision["axes"][n]["confidence"],
                ids=[
                    digest([receipt_sha256, ref])
                    for ref in vision["axes"][n]["evidence_ids"]
                ],
            )
            for n in labels
        },
    )


def review_attempt(
    *,
    client,
    brand,
    taxonomy,
    unit,
    media,
    response,
    request_sha256,
    locale,
    share_labels,
    share_glossary,
):
    """Local replay of the reply captured during this one confirmed upload."""
    buf = encode(unit).encode()
    receipt = dict(
        model=client.model,
        profile="developer",
        prompt_version=gemini.PROMPT_VERSION,
        locale=locale,
        share_labels=share_labels,
        share_glossary=share_glossary,
        unit_sha256=_hash(buf),
        response_sha256=_hash(response),
        request_sha256=request_sha256,
        observed_at=now(),
        scope_sha256=digest([brand, taxonomy]),
    )
    return client.review_fields(
        brand=brand,
        taxonomy=taxonomy,
        unit_bytes=buf,
        media=media,
        response_bytes=response,
        receipt=receipt,
        receipt_sha256=digest(receipt),
    )


def main():
    parser = argparse.ArgumentParser(
        description="Check independent tags from a saved reply. No uploads."
    )
    for arg in ("workspace", "unit", "response", "receipt"):
        parser.add_argument("--" + arg, type=Path, required=True)
    parser.add_argument("--media", type=Path, nargs="+", required=True)
    parser.add_argument("--receipt-sha256", required=True)
    args = parser.parse_args()
    try:
        from .workspace import load_workspace

        brand, tax, *_ = load_workspace(args.workspace)

        def safe(path, limit):
            check(
                ordinary(path.parent.resolve() / path.name)
                and 0 < path.stat().st_size <= limit,
                "Bad file.",
            )
            return path.read_bytes()

        raw = safe(args.unit, 2_000_000)
        receipt = decode(safe(args.receipt, 65536))
        out = gemini.GeminiObserver(receipt["model"]).review_fields(
            brand=brand,
            taxonomy=tax,
            unit_bytes=raw,
            media=bound_media(decode(raw), args.media),
            response_bytes=safe(args.response, gemini._MAX_RESPONSE),
            receipt=receipt,
            receipt_sha256=args.receipt_sha256,
        )
    except (
        ValueError,
        TypeError,
        OSError,
        KeyError,
        AttributeError,
        IndexError,
        OverflowError,
        RecursionError,
    ):
        parser.exit(
            2,
            "Check the saved response, trusted receipt, workspace and original files.\n",
        )
    print(json.dumps(out, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
