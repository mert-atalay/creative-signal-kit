"""Build strict JSON Schema 2020-12 documents from a brand's owned vocabularies."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VERSION = "1.0"
SLUG = {"type": "string", "pattern": "^[a-z][a-z0-9_-]{0,70}$"}
DIGEST = {"type": "string", "pattern": "^[a-f0-9]{64}$"}
INSTANT = {"type": "string", "format": "date-time", "pattern": "Z$"}
DATE = {"type": "string", "format": "date"}
NUM = {"type": "number", "minimum": 0, "maximum": 1}
INT = {"type": "integer", "minimum": 0}
TEXT = {"type": "string", "minLength": 1, "maxLength": 2000, "pattern": r"\S"}
STRATEGY = ("strategy-v1", "strategy-v2")
DISPLAY_LABELS = {"audience_labels": "audiences", "theme_labels": "themes"}


def read(path):
    def unique(items):
        result = {}
        for k, v in items:
            if k in result:
                raise ValueError("Duplicate JSON key")
            result[k] = v
        return result

    def finite(value):
        raise ValueError("Non-finite input")

    return json.loads(
        Path(path).read_text(encoding="utf8"),
        object_pairs_hook=unique,
        parse_constant=finite,
    )


def longer_list():
    """The strategy tags with the ones added later, and what each of them means.

    The first list keeps its version and its file, because saved labels name it.
    """
    tax, guide, more = (
        read(ROOT / f"config/strategy{part}.json")
        for part in ("", "-guide", "-additions")
    )
    for group in ("axes", "frames"):
        for field, added in more[group].items():
            guide[group][field]["values"].update(added)
            tax[group][field] = list(guide[group][field]["values"])
    tax["version"] = guide["version"] = more["version"]
    return tax, guide


def enum(items):
    return {
        "type": "string",
        "enum": items.split() if isinstance(items, str) else list(items),
    }


def nullable(schema):
    return {"anyOf": [schema, {"type": "null"}]}


def obj(**props):
    return {
        "type": "object",
        "properties": props,
        "required": list(props),
        "additionalProperties": False,
    }


def arr(item, minimum=0, maximum=2048, unique=False):
    return {
        "type": "array",
        "items": item,
        "minItems": minimum,
        "maxItems": maximum,
        "uniqueItems": unique,
    }


def mapping(value, min_items=1):
    return {
        "type": "object",
        "propertyNames": SLUG,
        "additionalProperties": value,
        "minProperties": min_items,
    }


def doc(title, body):
    return {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": title,
        **body,
    }


BOX = arr(NUM, 4, 4)
POS = {"type": "integer", "minimum": 1}


# The question of an ad before anyone wrote the customer questions.
NOT_WRITTEN = "Not written yet."
NOT_SORTED = "not_sorted"


def brand_schema():
    choices = arr(SLUG, 1, 256, True)
    schema = doc(
        "Brand policy",
        obj(
            version=SLUG,
            workspace_id=SLUG,
            brand_name=TEXT,
            voice=arr(TEXT, 1),
            palette=arr({"type": "string", "pattern": "^#[a-fA-F0-9]{6}$"}),
            needs=mapping(TEXT),
            themes=choices,
            audiences=choices,
            allowed_ctas=arr(TEXT, 1, 100, True),
            forbidden_terms=arr(TEXT),
            locations=mapping(
                obj(
                    host={
                        "type": "string",
                        "pattern": r"^[a-z0-9-]+(?:\.[a-z0-9-]+)+$",
                    },
                    mark=SLUG,
                )
            ),
            claims=mapping(
                obj(text=TEXT, evidence_ref=SLUG, expires=DATE, locations=choices), 0
            ),
            placements=mapping(obj(width=POS, height=POS, safe_rect=BOX)),
            policy=obj(
                recent_days=POS,
                max_snapshot_age_hours=POS,
                similarity_candidates=obj(visual=NUM, message=NUM, joint=NUM),
                hash_distance={"type": "integer", "minimum": 0, "maximum": 64},
                minimum_confidence=NUM,
            ),
        ),
    )
    schema["properties"]["policy"]["properties"]["similarity_spaces"] = obj(
        visual=SLUG, message=SLUG, joint=SLUG
    )
    # Keep existing workspaces valid. Only IDs enter the observation enums.
    for field in DISPLAY_LABELS:
        schema["properties"][field] = mapping(TEXT, 0)
    return schema


def vocab(brand, tax):
    if set(tax) != {"version", "axes", "frames"}:
        raise ValueError("Expected a version and two vocabulary groups")
    out = {}
    for group in ("axes", "frames"):
        out[group] = {}
        for name, values in tax[group].items():
            if isinstance(values, str) and values in (
                "$needs",
                "$themes",
                "$audiences",
            ):
                values = list(brand[values[1:]])
            if (
                not isinstance(values, list)
                or not values
                or not all(isinstance(v, str) and v.strip() for v in values)
            ):
                raise ValueError("Empty or invalid vocabulary")
            final = values + ["unclear", "inapplicable"]
            if len(set(final)) != len(final):
                raise ValueError("Duplicate or reserved tag")
            out[group][name] = final
    return out


# What an offer says next to its value. Labels from before 1.7.0 don't have it, and then
# the offer waits for a person. All of it is optional, also `ending`.
OFFER = dict(
    offers_now=enum("yes no unclear"),
    condition=nullable({"type": "string", "maxLength": 500}),
    full_sentence=nullable({"type": "string", "maxLength": 1000}),
    source_kind=nullable(enum("text image both")),
    ending=nullable(enum("complete cut_off unclear")),
    not_terms=arr({"type": "string", "maxLength": 1000}, 0, 200),
    # Older labels still load. Only a reader can say that no amount applies.
    amounts=arr(
        obj(
            role=enum("saving minimum price range quantity context restriction"),
            evidence_id=SLUG,
            quote=nullable({"type": "string", "minLength": 1, "maxLength": 220}),
        ),
        0,
        64,
    ),
)
# Which pictures and sounds somebody really went through, and how far.
INSPECTION = arr(
    obj(
        surface=enum("picture sound"),
        part=POS,
        state=enum("inspected partial unavailable unknown"),
    ),
    0,
    256,
)


def schemas(brand, tax):
    values = vocab(brand, tax)

    def tags(group):
        return obj(
            **{
                k: obj(
                    value=enum(v),
                    evidence_ids=arr(SLUG, 0, 64, True),
                    confidence=nullable(NUM),
                )
                for k, v in values[group].items()
            }
        )

    # Part numbers are ordered from 1. The media box is always expressed on the original canvas.
    part = obj(
        part=POS,
        asset_id=SLUG,
        media=enum("image video"),
        sha256=nullable(DIGEST),
        dhash64=nullable({"type": "string", "pattern": "^[0-9a-f]{16}$"}),
        width=POS,
        height=POS,
        duration_ms=nullable(POS),
        regions=arr(
            obj(
                kind=enum("logo copy subtitle cta product"),
                box=BOX,
                source=enum("layer human ocr model"),
                start_ms=nullable(INT),
                end_ms=nullable(POS),
            )
        ),
    )
    anchor = obj(
        id=SLUG,
        part=nullable(POS),
        source=enum(
            "pixels ocr speech sound primary headline destination platform_cta sequence"
        ),
        box=nullable(BOX),
        start_ms=nullable(INT),
        end_ms=nullable(POS),
        note={**TEXT, "maxLength": 220},
    )
    segment = obj(
        part=POS,
        start_ms=nullable(INT),
        end_ms=nullable(POS),
        tags={"$ref": "#/$defs/visual"},
    )
    vision = obj(
        taxonomy_version={"const": tax["version"]},
        source=enum("model human synthetic"),
        model_ref=SLUG,
        prompt_version=SLUG,
        observed_at=INSTANT,
        locale={"type": "string", "pattern": "^[a-z]{2,3}(-[A-Za-z0-9]{2,8})*$"},
        evidence=arr(anchor, 0, 5000),
        segments=arr(segment, 1),
        axes=tags("axes"),
        inspection=INSPECTION,
    )
    vision["required"].remove("inspection")  # Older labels don't say it.
    if offer := vision["properties"]["axes"]["properties"].get("offer_type"):
        offer["properties"] |= OFFER
    vector = nullable(
        obj(
            space=SLUG,
            values=arr({"type": "number", "minimum": -1e9, "maximum": 1e9}, 1, 8192),
        )
    )
    unit = obj(
        concept_id=SLUG,
        execution_id=SLUG,
        revision_id=SLUG,
        location_id=enum(brand["locations"]),
        parent_revision_id=nullable(SLUG),
        experiment=enum("none hook_test visual_test placement_variant localization"),
        status=enum("draft active recent archived"),
        last_delivery=nullable(DATE),
        intent=obj(
            need=enum(brand["needs"]),
            objective=enum("awareness consideration conversion retention"),
            hypothesis=TEXT,
        ),
        placement=enum(brand["placements"]),
        format=enum("static carousel video"),
        completeness=enum("full partial dynamic_pool"),
        copy=obj(
            primary=TEXT,
            headline=TEXT,
            cta=TEXT,
            host={"type": "string", "pattern": "^[a-z0-9.-]+$"},
            claim_refs=arr(SLUG, 0, 80, True),
        ),
        checks=obj(
            rights=enum("documented restricted unknown"),
            mark=nullable(SLUG),
            claim_review=enum("confirmed needs_review rejected"),
        ),
        parts=arr(part, 1, 128),
        vision=nullable(vision),
        vectors=obj(visual=vector, message=vector, joint=vector),
    )
    # Older batches have no exported card headlines or evidence binding.
    unit["properties"]["copy"]["properties"]["cards"] = arr({"type": "string"}, 1, 128)
    vision["properties"]["card_digest"] = DIGEST
    batch = doc(
        "Scoped creative batch",
        obj(
            schema_version={"const": VERSION},
            workspace_id={"const": brand["workspace_id"]},
            brand_version={"const": brand["version"]},
            as_of=INSTANT,
            inventory=obj(
                captured_at=nullable(INSTANT),
                complete={"type": "boolean"},
                scope_verified={"type": "boolean"},
            ),
            overlaps=arr(
                obj(
                    locations=arr(enum(brand["locations"]), 2, 2, True),
                    valid_from=DATE,
                    valid_to=DATE,
                    evidence_ref=SLUG,
                )
            ),
            units=arr(unit, 1, 500),
        ),
    )
    batch["$defs"] = {"visual": tags("frames")}
    annotation = doc("Vision response after provenance binding", vision)
    annotation["$defs"] = batch["$defs"]
    log = doc(
        "Feedback event",
        obj(
            workspace_id=SLUG,
            event_id=SLUG,
            revision_id=SLUG,
            finding_id=SLUG,
            actor_ref=SLUG,
            role=enum("designer operator reviewer"),
            recorded_at=INSTANT,
            policy_version=SLUG,
            taxonomy_version=SLUG,
            response=enum(
                [
                    "accept",
                    "incorrect",
                    "intentional_variation",
                    "irrelevant",
                    "request_review",
                ]
            ),
        ),
    )
    usage = doc(
        "Historical placement binding",
        obj(
            workspace_id=SLUG,
            usage_id=SLUG,
            platform=SLUG,
            account_ref=SLUG,
            campaign_ref=SLUG,
            ad_group_ref=SLUG,
            ad_ref=SLUG,
            creative_ref=SLUG,
            location_id=nullable(SLUG),
            placement=SLUG,
            revision_id=nullable(SLUG),
            combination=enum("verified mixed unknown"),
            starts_at=INSTANT,
            ends_before=nullable(INSTANT),
            observed_at=INSTANT,
            provenance_ref=SLUG,
        ),
    )
    run = doc(
        "Private analysis receipt",
        obj(
            workspace_id=SLUG,
            run_id=SLUG,
            revision_id=SLUG,
            input_digest=DIGEST,
            output_digest=nullable(DIGEST),
            model_ref=SLUG,
            model_revision=SLUG,
            provider=SLUG,
            region=SLUG,
            preprocessing_ref=SLUG,
            taxonomy_digest=DIGEST,
            policy_digest=DIGEST,
            prompt_digest=DIGEST,
            requested_sampling_ref=SLUG,
            effective_sampling_ref=SLUG,
            trial=POS,
            started_at=INSTANT,
            finished_at=INSTANT,
            status=enum("ok partial blocked failed"),
            coverage=obj(
                images=enum("complete sampled missing inapplicable"),
                frames=enum("complete sampled missing inapplicable"),
                speech=enum("complete sampled missing inapplicable"),
                copy=enum("complete partial missing inapplicable"),
            ),
            vector_spaces=arr(
                obj(
                    view=enum("visual message joint"),
                    space=SLUG,
                    dimensions=POS,
                    model_ref=SLUG,
                    pooling=SLUG,
                    normalization=SLUG,
                ),
                0,
                3,
                True,
            ),
            human_status=enum("unreviewed disputed reviewed adjudicated"),
            retention_until=DATE,
        ),
    )
    return {
        "run": run,
        "brand": brand_schema(),
        "batch": batch,
        "vision": annotation,
        "feedback": log,
        "usage": usage,
    }


def export(brand, tax, folder):
    folder.mkdir(parents=True, exist_ok=True)
    for k, s in schemas(brand, tax).items():
        (folder / (k + ".schema.json")).write_text(
            json.dumps(s, indent=2, ensure_ascii=False) + "\n", encoding="utf8"
        )
