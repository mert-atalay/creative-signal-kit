"""An opt-in adapter seam. The caller selects the observer explicitly."""

from copy import deepcopy
from typing import Protocol
from .contracts import DISPLAY_LABELS, ROOT, schemas
from .review import validate, policy, verify_unit, ts, check


def instructions(taxonomy):
    """Share only the bundled static rubric. Never insert private definitions by default."""
    from .contracts import read
    import json

    base = (ROOT / "skills/evidence-tagging/SKILL.md").read_text(encoding="utf8")
    if taxonomy["version"] != "strategy-v1":
        return base
    check(
        taxonomy == read(ROOT / "config/strategy.json"),
        "Give a customized taxonomy its own version before tagging.",
    )
    guide = read(ROOT / "config/strategy-guide.json")
    check(guide["version"] == taxonomy["version"], "Mismatched strategy guide")
    for group in ("axes", "frames"):
        check(set(guide[group]) == set(taxonomy[group]), "Missing strategy field guide")
        for key, choices in taxonomy[group].items():
            check(
                set(guide[group][key]["values"])
                == set(choices if isinstance(choices, list) else []),
                "Strategy vocabulary differs from the guide",
            )
    return (
        base
        + "\n\nUse these field definitions for ambiguous choices.\n"
        + json.dumps(guide, ensure_ascii=False, separators=(",", ":"))
    )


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
            for p, raw in zip(unit["parts"], media)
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
