"""An opt-in adapter seam. The caller selects the observer explicitly."""

import json
from copy import deepcopy
from typing import Protocol

from .contracts import DISPLAY_LABELS, ROOT, STRATEGY, longer_list, read, schemas
from .review import check, policy, ts, validate, verify_unit

BUILT_INS = {"focus-v1": "focus", "signals-v1": "taxonomy"} | dict.fromkeys(
    STRATEGY, "strategy"
)
_GUIDE = "\n\nUse these field definitions for ambiguous choices.\n"
# From here on, the skill talks to an assistant that works in the kit's folder.
_SAVE = "\n## Save the labels\n"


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
    model["properties"] = {k: model["properties"][k] for k in fields}
    model["required"] = fields
    text = {k: unit["copy"][k] for k in ["headline", "primary", "cta"]}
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
    validate(bound, full)
    verify_unit({**unit, "vision": bound}, ts(observed_at))
    return bound
