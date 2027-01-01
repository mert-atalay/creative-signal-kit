"""An opt-in adapter seam. The caller selects the observer explicitly."""

import json
from copy import deepcopy
from typing import Protocol

from .contracts import DISPLAY_LABELS, ROOT, STRATEGY, longer_list, read, schemas
from .review import check, policy, ts, validate, verify_unit
from .evidence_basis import card_digest

BUILT_INS = {"focus-v1": "focus", "signals-v1": "taxonomy"} | dict.fromkeys(
    STRATEGY, "strategy"
)
_GUIDE = "\n\nUse these field definitions for ambiguous choices.\n"
# From here on, the skill talks to an assistant that works in the kit's folder.
_SAVE = "\n## Save the labels\n"


# Shared by the assistant and the observer. These distinctions explain the
# existing strategy choices without changing the published taxonomy.
BENEFIT_GUIDE = (
    "Name the main gain for the customer. Quote the exact words or point to the"
    " part and action that show it. Separate the gain from the feature, proof and"
    " CTA. Keep the same gain across formats and visual styles. Use access when"
    " the gain is a new chance to obtain something or participate. Use functional"
    " when using it enables a task or improves performance. If access is only the"
    " means, choose the promised outcome. Choose knowledge for understanding,"
    " emotional for a stated feeling, social for connection or recognition,"
    " convenience for less time or effort, economic for saving money or resources,"
    " and continuity for keeping something valued in use. Use unclear for tied"
    " gains or missing evidence. Use none only after checking the whole ad and"
    " finding no gain."
)


# Additional instructions belong to the versioned request, not to the published
# taxonomy. Use plain language so smaller profiles never receive unavailable IDs.
_DIRECTION = {
    "intended_audience": "Identify who is addressed, independently of the speaker.",
    "messaging_theme": "Find the recurring topic. Separate problem, motivation and evidence.",
    "angle": "Ask what the viewer gains. Distinguish a named barrier being resolved, reassuring guidance and an explanation of the steps. A price tells what someone pays. Value weighs the gain against that cost. Comparison requires a choice between alternatives.",
    "hook_tactic": "Anchor to the first card or observed opening. A thumbnail cannot establish a video's opening. A written headline can use a different tactic.",
    "headline_tactic": "Use only the supplied headline. Leave a missing headline unknown.",
    "benefit": BENEFIT_GUIDE,
    "seasonality": "Use timing in the creative only.",
    "offer_type": "Distinguish a regular price from an added incentive.",
    "proof_type": "Distinguish policy, feature, steps and demonstration. Repetition adds no proof.",
}


def guidance(fields):
    return " ".join(
        f"{name}: {rule}" for name, rule in _DIRECTION.items() if name in fields
    )


# This is a part of the Gemini request, and a saved reply only fits the exact request. So
# new words here need a new PROMPT_VERSION in gemini.py.
OFFER_GUIDE = (
    " offers_now: yes for an incentive available here, no for denied, expired,"
    " future or third-party offers, unclear for gaps. Copy full_sentence and"
    " condition (one limit per line, else null). Give source_kind text/image/both,"
    " ending complete/cut_off/unclear. Cite each source. OCR and speech notes hold"
    " only ad words. Include part and box for OCR. Copy all unrelated lines,"
    " including buttons, in not_terms. Never put restrictions there."
    " amounts: one entry per occurrence, with its own evidence_id, role and exact"
    " quote including unit, both range ends and + or %. Missing value: null quote."
    " Use [] for unpriced claims without inline limits. Roles: saving, minimum"
    " (also in condition), price, range, quantity, context (e.g. dates), restriction"
    " (inline nonnumeric limits and those on priced offers). Never borrow digits."
)
INSPECTED = (
    " In inspection mark each picture and each video's sound separately."
    " Use inspected only after a complete check, required even for none."
)


def definition_scope(taxonomy):
    if taxonomy["version"] in STRATEGY:
        return "strategy"
    if taxonomy["version"] in BUILT_INS:
        return "angle"
    return "ids_only"


def field_guide(taxonomy):
    """Reviewed definitions, only for their exact built-in profile. Otherwise None."""
    profile = BUILT_INS.get(taxonomy["version"])
    if not profile:
        return None
    built_in = read(ROOT / "config" / (profile + ".json"))
    guide = read(ROOT / "config/strategy-guide.json")
    if taxonomy["version"] == STRATEGY[1]:
        built_in, guide = longer_list()
    check(
        taxonomy == built_in,
        "Give a customized taxonomy its own version before tagging.",
    )
    check(guide["version"] in STRATEGY, "Mismatched strategy guide")
    if profile != "strategy":
        # Each smaller profile defines its own angle list. Avoid hints for
        # absent choices and rules referring to a broader hook vocabulary.
        angle = guide["axes"]["angle"]
        keys = taxonomy["axes"]["angle"]
        check(set(keys) <= angle["values"].keys(), "Missing angle definition")
        angle["values"] = {k: angle["values"][k] for k in keys}
        guide = {"axes": {"angle": angle}}
    else:
        for group in ("axes", "frames"):
            check(
                set(guide[group]) == set(taxonomy[group]),
                "Missing strategy field guide",
            )
            for key, choices in taxonomy[group].items():
                check(
                    list(guide[group][key]["values"])
                    == (choices if isinstance(choices, list) else []),
                    "Strategy vocabulary differs from the guide",
                )
    return guide


def instructions(taxonomy):
    skill = (ROOT / "skills/evidence-tagging/SKILL.md").read_text(encoding="utf8")
    base, guide = skill.partition(_SAVE)[0], field_guide(taxonomy)
    if not guide:
        return base
    # The interactive questions are headings for people. The transport already
    # names each field and needs only its rule and vocabulary.
    for section in ("axes", "frames"):
        for field in guide.get(section, {}).values():
            field.pop("question", None)
    if "benefit" in guide["axes"]:
        # The shared paragraph already defines each benefit. Keep the published
        # tie-break rule. The schema and compact_choices supply the exact IDs.
        guide["axes"]["benefit"].pop("values")
    base += "\n" + guidance(guide["axes"])
    return base + _GUIDE + json.dumps(guide, ensure_ascii=False, separators=(",", ":"))


def compact_choices(instructions, axes, frames):
    """Keep the complete wire schema. Remove only choices already in the exact guide."""
    _, marker, tail = instructions.rpartition(_GUIDE)
    guide = json.loads(tail) if marker else {}
    choices = {}
    for group, key, fields in (("axes", "axes", axes), ("frames", "tags", frames)):
        supplied = guide.get(group, {})
        choices[key] = {}
        for name, values in fields.items():
            defined = supplied.get(name, {}).get("values", {})
            if not defined or values != [*defined, "unclear", "inapplicable"]:
                choices[key][name] = values
    return choices


class Observer(Protocol):
    def observe(
        self, *, instructions: str, schema: dict, media: tuple[bytes, ...], text: dict
    ) -> dict:
        """Return an already parsed object. Credential handling belongs to the caller."""
        ...


def annotate_unit(
    *,
    unit,
    brand,
    taxonomy,
    observer: Observer,
    media: tuple[bytes, ...],
    model_ref,
    prompt_version,
    observed_at,
    locale,
    processing_authorized: bool = False,
    synthetic: bool = False,
    share_glossary: bool = False,
    share_labels: bool = False,
):
    """Use only under an external, scoped access decision. The example runs offline."""
    from hashlib import sha256

    check(processing_authorized is True, "Processing not authorized")
    policy(brand)
    check(unit["checks"]["rights"] == "documented", "Resolve rights first")
    check(
        len(media) == len(unit["parts"])
        and all(
            isinstance(raw, bytes) and raw and sha256(raw).hexdigest() == p["sha256"]
            for p, raw in zip(unit["parts"], media, strict=True)
        ),
        "Input bytes differ from bound version",
    )
    full = schemas(brand, taxonomy)["vision"]
    model = deepcopy(full)
    fields = ["evidence", "segments", "axes"]
    model["properties"] = {k: model["properties"][k] for k in [*fields, "inspection"]}
    model["required"] = fields
    text = {k: unit["copy"][k] for k in ["headline", "primary", "cta"]}
    if cards := unit["copy"].get("cards"):
        text["cards"] = list(cards)
    text.update(
        locale=locale,
        format=unit["format"],
        completeness=unit["completeness"],
        parts=[
            {k: p[k] for k in ["part", "media", "width", "height", "duration_ms"]}
            for p in unit["parts"]
        ],
    )
    if share_glossary is True:
        text["need_definitions"] = dict(brand["needs"])
    if share_labels is True:
        for field in DISPLAY_LABELS:
            if brand.get(field):
                text[field] = dict(brand[field])
    rules = instructions(taxonomy)
    reply = observer.observe(
        instructions=rules, schema=deepcopy(model), media=media, text=text
    )
    validate(reply, model)
    bound = dict(
        **deepcopy(reply),
        taxonomy_version=taxonomy["version"],
        source="synthetic" if synthetic else "model",
        model_ref=model_ref,
        prompt_version=prompt_version,
        observed_at=observed_at,
        locale=locale,
    )
    if binding := card_digest(unit["copy"].get("cards")):
        bound["card_digest"] = binding
    validate(bound, full)
    verify_unit({**unit, "vision": bound}, ts(observed_at))
    return bound
