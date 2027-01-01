"""Reusable local context. Keep brief intent, observer input and approvals separate."""

from datetime import datetime, timezone
from .contracts import SLUG, TEXT, DATE, arr, obj, enum, nullable, read, schemas
from .review import check, validate, says, policy
from .metrics import DIMENSIONS

KPI = {
    "outbound_ctr_pct": "ctr",
    "cost_per_outbound_click": "cpc",
    "inquiries": "leads",
    "cost_per_inquiry": "cpl",
    "qualified_inquiries": "q",
    "cost_per_qualified_inquiry": "cpq",
    "impressions": "imp",
    "outbound_clicks": "clicks",
}
DEFAULT = {
    "awareness": "impressions",
    "consideration": "outbound_ctr_pct",
    "conversion": "inquiries",
    "retention": "outbound_clicks",
}
METRIC_NAMES = {"outbound_ctr_pct": "Outbound click-through rate"}
# What a team wants to do first. It decides the first button on the workspace page.
START = ("new_ad", "compare_ads")
# These describe how to get started. They never select a provider or grant access.
REVIEW_LEVELS = {
    "easy": "Use your assistant to compare two PNGs. No extra key needed. "
    "For an offline example with prepared answers, see docs/levels.md.",
    "advanced": "Use US Vertex AI for approved pairs of PNGs. Check your project, "
    "access and spending limit in docs/levels.md. For repeat reviews, follow "
    "docs/always-on.md to keep a queue ready without idle model calls.",
    "agentic": "Advanced with Hermes, which suggests a next test after each saved "
    "review. Set up US Vertex AI, a spending limit and Hermes first. Follow "
    "docs/levels.md and docs/always-on.md. The review never waits for Hermes.",
}
# The adviser for Advanced, decided once. A workspace without it is from before the choice.
ADVISERS = {
    "hermes": "Hermes suggests a next test after each saved Advanced review. The preview "
    "names its highest cost.",
    "none": "Main review only. No suggestion from Hermes.",
}
# What people call the reporting fields. Files and commands keep the field names.
SPLIT_NAMES = {
    "revision_id": "ad version",
    "concept_id": "ad idea",
    "execution_id": "treatment",
    "location_id": "market",
    "need": "customer question",
    "hook_tactic": "opening tactic",
    "intended_audience": "audience",
    "messaging_theme": "theme",
}
SOURCE = obj(
    id=SLUG,
    kind=enum("product voice visual audience campaign template"),
    basis=enum("documented observed inferred conflict"),
    note=TEXT,
    as_of=DATE,
)
EXTRA = {
    "product": TEXT,
    "decision": TEXT,
    "message": TEXT,
    "audience": SLUG,
    "theme": SLUG,
    "primary_metric": enum(KPI),
    "visual_rules": arr(TEXT, 0, 20, True),
    "voice_examples": arr(TEXT, 0, 10, True),
    "references": arr(SOURCE, 0, 60),
}


def _safe_strings(value):
    from .onboard import SENSITIVE

    if isinstance(value, str):
        check(
            value == value.strip()
            and value.isprintable()
            and not SENSITIVE.search(value),
            "Use short plain text without contacts, links or secrets",
        )
    elif isinstance(value, dict):
        for child in value.values():
            _safe_strings(child)
    elif isinstance(value, list):
        for child in value:
            _safe_strings(child)


def profile(answers, brand, tax, brief):
    """Only explicit selections drive a campaign. Never choose among ambiguous options."""
    fields = {
        k: answers.get(
            k, [] if k in {"voice_examples", "references", "visual_rules"} else None
        )
        for k in EXTRA
    }
    for key, choices in (("audience", brand["audiences"]), ("theme", brand["themes"])):
        if fields[key] is None and len(choices) == 1:
            fields[key] = choices[0]
    result = dict(
        version="profile-v1",
        workspace_id=brand["workspace_id"],
        taxonomy_version=tax["version"],
        report_by=answers["report_by"],
        manual_checks=answers["manual_checks"],
        integrations=answers["integrations"],
        **fields,
    )
    if answers.get("start_with"):
        result["start_with"] = answers["start_with"]
    if answers.get("review_level"):
        result["review_level"] = answers["review_level"]
    if result.get("review_level") in ("advanced", "agentic"):
        result["adviser"] = answers.get("adviser") or "hermes"
    validate_profile(result, brand, tax, brief)
    return result


def validate_profile(cfg, brand, tax, brief):
    from .onboard import CONNECTORS

    policy(brand)
    pair = schemas(brand, tax)
    fields = pair["batch"]["properties"]["units"]["items"]["properties"]
    validate(
        brief,
        obj(
            **{
                k: fields[k]
                for k in (
                    "revision_id",
                    "concept_id",
                    "execution_id",
                    "location_id",
                    "intent",
                    "copy",
                    "checks",
                    "placement",
                )
            }
        ),
    )
    shape = obj(
        version={"const": "profile-v1"},
        workspace_id={"const": brand["workspace_id"]},
        taxonomy_version={"const": tax["version"]},
        manual_checks=arr(TEXT),
        integrations=arr(enum(CONNECTORS), unique=True),
        report_by=arr(enum(sorted(DIMENSIONS | set(tax["axes"]))), 1, unique=True),
        **{k: (nullable(v) if v["type"] != "array" else v) for k, v in EXTRA.items()},
    )
    # Optional, so a workspace from before the question existed still opens.
    shape["properties"]["start_with"] = enum(START)
    shape["properties"]["review_level"] = enum(REVIEW_LEVELS)
    shape["properties"]["adviser"] = enum(ADVISERS)
    validate(cfg, shape)
    check(
        "adviser" not in cfg
        or cfg.get("review_level") == "advanced"
        or (cfg.get("review_level"), cfg["adviser"]) == ("agentic", "hermes"),
        "Choose the adviser for Advanced only. Agentic always means Hermes",
    )
    _safe_strings(cfg)
    for k, options in [("theme", brand["themes"]), ("audience", brand["audiences"])]:
        check(
            not cfg[k] or cfg[k] in options,
            f"Selected {k} is outside the brand vocabulary",
        )
    refs = cfg["references"]
    check(len({r["id"] for r in refs}) == len(refs), "Reference IDs must be unique")
    check(
        not any(
            says(term, action)
            for term in brand["forbidden_terms"]
            for action in brand["allowed_ctas"]
        ),
        "A CTA conflicts with the brand rules",
    )
    check(
        brief["copy"]["cta"] in brand["allowed_ctas"],
        "Choose an allowed CTA for the working brief",
    )


def own_name(directory):
    """Stop if a folder holds the files of the ads. The workspace has another name."""
    from pathlib import Path

    directory = Path(directory)
    here = directory.resolve()
    if (here / "workspace.json").exists():
        return  # The name doesn't matter. A workspace can be called summer-ads.
    name = here.name.removesuffix("-ads")
    other = directory.with_name(name) if name and name != here.name else None
    files = [n for n in ("ads.csv", "results.csv", "source.json") if (here / n).exists()]
    if files:
        use = f"Use --workspace {other}." if other else "Use another name for it."
        check(
            False,
            f"This folder holds the files of your ads, such as {files[0]}. It isn’t the"
            f" workspace. {use}",
        )
    check(
        here.exists() or not other or not (other / "workspace.json").exists(),
        f"{other} is a workspace already, and the kit keeps the files of its ads in"
        f" {directory}. Use --workspace {other}. For another brand, use another name.",
    )


def load_workspace(directory):
    from .benchmark import validate_criteria

    own_name(directory)

    brand, tax, cfg, brief, criteria = [
        read(directory / name)
        for name in (
            "brand.json",
            "taxonomy.json",
            "workspace.json",
            "brief.json",
            "criteria.json",
        )
    ]
    validate_profile(cfg, brand, tax, brief)
    validate_criteria(criteria, brand, tax)
    return brand, tax, cfg, brief, criteria


def split_name(key):
    return SPLIT_NAMES.get(key, key.replace("_", " "))


def plain(key):
    """An ID or a field name as a person would say it."""
    return METRIC_NAMES.get(key) or key.replace("_", " ").capitalize()


def metric(cfg, brief):
    return cfg["primary_metric"] or DEFAULT[brief["intent"]["objective"]]


def selected_claims(brand, brief):
    asof = datetime.now(timezone.utc).date().isoformat()
    if brief["checks"]["claim_review"] != "confirmed":
        return {}
    return {
        k: v["text"]
        for k, v in brand["claims"].items()
        if k in brief["copy"]["claim_refs"]
        and brief["location_id"] in v["locations"]
        and v["expires"] >= asof
    }


def _selected_labels(cfg, brand):
    """Preserve stable keys alongside the chosen display names only."""
    result = {}
    for field in ("audience", "theme"):
        label = brand.get(field + "_labels", {}).get(cfg[field])
        if label:
            result[field + "_label"] = label
    return result


def drafting_context(cfg, brand, brief):
    # Allowlist only. No original documents, local references or reviewer notes.
    ctx = {
        k: cfg[k]
        for k in (
            "product",
            "decision",
            "message",
            "audience",
            "theme",
            "voice_examples",
            "visual_rules",
        )
        if cfg[k]
    }
    ctx.update(_selected_labels(cfg, brand))
    ctx.update(
        objective=brief["intent"]["objective"],
        customer_question=brand["needs"][brief["intent"]["need"]],
        hypothesis=brief["intent"]["hypothesis"],
        placement=brief["placement"],
        cta=brief["copy"]["cta"],
        primary_metric=metric(cfg, brief),
        brand_name=brand["brand_name"],
        voice=brand["voice"],
        palette=brand["palette"],
        allowed_ctas=brand["allowed_ctas"],
        forbidden_terms=brand["forbidden_terms"],
        approved_wording=selected_claims(brand, brief),
    )
    return ctx


def assignment(cfg, brand, brief):
    intent = brief["intent"]
    labels = _selected_labels(cfg, brand)
    lines = [f"Draft a {brief['placement']} creative brief for {brand['brand_name']}."]
    for label, k in [
        ("Product", "product"),
        ("Decision", "decision"),
        ("Audience", "audience"),
        ("Theme", "theme"),
        ("Message to test", "message"),
    ]:
        if cfg[k]:
            lines.append(f"{label} · {labels.get(k + '_label', cfg[k])}")
    for key in ("audience", "theme"):
        if not cfg[key]:
            # Opaque IDs convey no meaning. Keep unselected display names local.
            if brand.get(key + "_labels"):
                lines.append(f"Ask which {key} to use before drafting.")
            else:
                options = ", ".join(brand[key + "s"])
                lines.append(f"Choose a relevant {key} from {options}.")
    lines.extend(
        [
            brand["needs"][intent["need"]],
            f"Objective · {intent['objective']}",
            f"Hypothesis · {intent['hypothesis']}",
            f"Action · {brief['copy']['cta']}",
            f"Measure · {metric(cfg, brief)} by {cfg['report_by'][0]}",
            "Use the voice and visual directions. Treat examples as style guidance only.",
            "Use only cleared wording for factual claims. List gaps and a test that could disprove the hypothesis.",
        ]
    )
    return "\n".join(lines) + "\n"


def reporting(cfg, brief):
    return {
        "primary_metric": metric(cfg, brief),
        "sort": KPI[metric(cfg, brief)],
        "report_by": cfg["report_by"],
    }


def _few(brand):
    """The lists with a single idea, in words. There is nothing to compare it with."""
    names = {"needs": "customer question", "audiences": "audience", "themes": "theme"}
    few = ["one " + name for key, name in names.items() if len(brand[key]) == 1]
    return " and ".join([", ".join(few[:-1]), few[-1]] if few[1:] else few)


def open_items(cfg, brand, brief):
    items = []
    if not cfg["audience"]:
        items.append("Select the audience for this brief.")
    if not cfg["theme"]:
        items.append("Select the main message theme.")
    if brief["copy"]["host"] != brand["locations"][brief["location_id"]]["host"]:
        items.append("Replace the destination with the intended location host.")
    if not cfg["message"]:
        items.append("Choose the message to test.")
    if not cfg["primary_metric"]:
        items.append("Confirm the suggested reporting metric.")
    if any(brief["copy"][k].startswith("[Replace") for k in ("primary", "headline")):
        items.append("Write the headline and the text above the ad.")
    if brief["checks"]["rights"] != "documented":
        items.append("Check that you may use the pictures.")
    if brief["checks"]["mark"] != brand["locations"][brief["location_id"]]["mark"]:
        items.append("Confirm the correct logo.")
    if brief["checks"]["claim_review"] != "confirmed":
        items.append("Review what the words and images promise.")
    if set(brief["copy"]["claim_refs"]) - selected_claims(brand, brief).keys():
        items.append("Resolve missing, unconfirmed, expired or out-of-market claims.")
    if _few(brand):
        items.append(
            f"Only {_few(brand)}. Add more before your first results. After that, it"
            " takes a new workspace."
        )
    if not brand["palette"]:
        items.append("Add your brand colours. Drafts are black and white until then.")
    if any(r["basis"] == "conflict" for r in cfg["references"]):
        items.append(
            "Resolve conflicting sources with their owner. No source overrides policy."
        )
    return items


def summary(brand, tax, cfg, brief, criteria):
    return dict(
        brand=brand["brand_name"],
        workspace=brand["workspace_id"],
        taxonomy=tax["version"],
        start_with=cfg.get("start_with"),
        review_level=cfg.get("review_level", "easy"),
        adviser=cfg.get("adviser"),
        focus={
            **{
                k: cfg[k]
                for k in ["product", "decision", "audience", "theme", "message"]
            },
            **_selected_labels(cfg, brand),
            "location": brief["location_id"],
            "question": brand["needs"][brief["intent"]["need"]],
            "objective": brief["intent"]["objective"],
        },
        reporting=reporting(cfg, brief),
        metric_explicit=bool(cfg["primary_metric"]),
        field_counts={"whole_ad": len(tax["axes"]), "visual": len(tax["frames"])},
        benchmark_fields=list(criteria["fields"]),
        references=len(cfg["references"]),
        manual_checks=len(cfg["manual_checks"]),
        optional_integrations=cfg["integrations"],
        open_items=open_items(cfg, brand, brief),
        network=False,
        approval=False,
    )


def matching_guidance(cfg, brief, unit, minimum, *, brand=None):
    """Compare AFTER observation. Apply campaign intent only within the working brief's scope."""
    applies = unit["location_id"] == brief["location_id"] and all(
        unit["intent"][k] == brief["intent"][k] for k in ("objective", "need")
    )
    findings = []
    if applies and unit["vision"]:
        from .vision_audit import audit_unit

        eligible = audit_unit(unit, minimum)["eligible_axes"]
        for key, axis in [
            ("theme", "messaging_theme"),
            ("audience", "intended_audience"),
        ]:
            tag = unit["vision"]["axes"].get(axis)
            if not cfg[key] or not tag:
                continue
            if eligible.get(axis) != cfg[key]:
                label = _selected_labels(cfg, brand or {}).get(key + "_label", cfg[key])
                findings.append(
                    dict(
                        level="Refine",
                        code="check_" + key,
                        action=f"Check the intended {key} against the visible evidence. The brief selects {label}.",
                    )
                )
    if any(unit["copy"][k].startswith("[Replace") for k in ("primary", "headline")):
        findings.append(
            dict(
                level="Refine",
                code="placeholder",
                action="Replace the starter copy before sharing.",
            )
        )
    if applies and any(r["basis"] == "conflict" for r in cfg["references"]):
        findings.append(
            dict(
                level="Refine",
                code="source_conflict",
                action="Resolve conflicting references with their owner before relying on the brief.",
            )
        )
    checks = (
        list(cfg["visual_rules"]) + list(cfg["manual_checks"])
        if unit["location_id"] == brief["location_id"]
        else []
    )
    return findings, checks
