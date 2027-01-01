"""Build a local starter from an interview. No credentials or network access."""

import json
import re
import sys
from pathlib import Path

from .contracts import (
    DISPLAY_LABELS,
    ROOT,
    SLUG,
    TEXT,
    arr,
    brand_schema,
    enum,
    longer_list,
    read,
    schemas,
)
from .adviser import maximum_usd
from .intake import save
from .metrics import DIMENSIONS
from .review import check, says, policy, validate
from .workspace import ADVISERS, REVIEW_LEVELS, START


CONNECTORS = {
    "csv": "Reconcile a permitted daily export with revision IDs. See docs/analytics.md.",
    "meta": "Check read access and verify the exact ad mapping. See docs/meta.md.",
    "gemini_tag": "Check media rights, metadata and model coverage. See docs/gemini.md.",
    "gemini_write": "Review assignment and brand disclosures. See docs/gemini.md.",
    "gemini_embed": "Verify rights for media and text. See docs/embeddings.md.",
    "watch": "Use approved public observations in a separate watch inbox. See docs/watch.md.",
    "custom": "Define a permitted read-only source and scope. See docs/connectors.md.",
}
BRAND_FIELDS = (
    "workspace_id",
    "brand_name",
    "voice",
    "palette",
    "allowed_ctas",
    "forbidden_terms",
    "needs",
    "audiences",
    "themes",
)
OPTIONAL = {
    "start_with": None,
    "palette": [],
    "manual_checks": [],
    "tag_mode": "full",
    "report_by": ["revision_id"],
    "integrations": [],
    "review_level": None,
    "adviser": None,
}
ONE_IDEA = (
    "Only one so far. Ads are compared by these, and adding one after your first "
    "results means a new workspace.\nEnter the whole list again with more, or press "
    "Enter to keep it"
)
# Catch common accidental pastes. Free text still needs a human privacy check.
SENSITIVE = re.compile(
    r"://|\S+@\S+|\bbearer\s+|-----BEGIN |\b(?:api[_ -]?key|token|secret|password)\s*[:=]"
    r"|\b(?:sk-|ghp_|AIza|EAA)[\w-]{16,}|\b\d{12,}\b",
    re.I,
)


def _questions(taxonomies, placements):
    brand = brand_schema()["properties"]
    location = brand["locations"]["additionalProperties"]["properties"]
    split_choices = {
        name: arr(enum(sorted(DIMENSIONS | set(tax["axes"]))), 1, unique=True)
        for name, tax in taxonomies.items()
    }
    return {
        "start_with": (
            "Making a new ad, or comparing ads you already ran? Blank if unsure",
            enum(START),
        ),
        "workspace_id": ("Local workspace ID, e.g. studio", SLUG),
        "brand_name": ("Brand name", TEXT),
        "location_id": ("First market or site ID", SLUG),
        "host": ("Destination host only, e.g. shop.example", location["host"]),
        "mark": ("Expected logo or lockup ID", SLUG),
        "voice": ("How should a writer sound? Give short directions", brand["voice"]),
        "palette": ("Brand colours in #RRGGBB, blank for none yet", brand["palette"]),
        "allowed_ctas": ("Calls to action, preferred first", brand["allowed_ctas"]),
        "forbidden_terms": ("Prohibited phrases, if any", brand["forbidden_terms"]),
        "needs": ("Customer needs as id=question | id=question", brand["needs"]),
        "audiences": ("Audience IDs or id=display name", brand["audiences"]),
        "themes": (
            "Recurring theme IDs or id=display name",
            brand["themes"],
        ),
        "need": ("Which need ID should the first brief address?", SLUG),
        "objective": (
            "Objective",
            enum("awareness consideration conversion retention"),
        ),
        "placement": ("Example layout to start from", enum(placements.keys())),
        "hypothesis": ("What change do you expect, and how could you spot it?", TEXT),
        "manual_checks": ("Visual rules or human review steps, optional", arr(TEXT)),
        "tag_mode": ("Tag set, blank for full", enum(taxonomies)),
        "report_by": ("Reporting fields, blank for revision_id", split_choices),
        "integrations": (
            "Connectors to consider, blank for none",
            arr(enum(CONNECTORS), unique=True),
        ),
        "review_level": (
            "Review two PNGs with your assistant (Easy) or US Vertex AI (Advanced). "
            "Blank for Easy. See docs/levels.md for optional settings. "
            "This preference does not connect or authorize anything",
            enum(REVIEW_LEVELS),
        ),
        "adviser": (
            "Advanced suggests a next test with Hermes after each saved review, for up to "
            f"USD {maximum_usd():.2f} more per pair. Blank for hermes. Choose none for the "
            "main review only. Nothing is installed or started now",
            enum(ADVISERS),
        ),
    }


def _interactive_value(name, prompt, schema):
    options = schema.get("items", schema).get("enum")
    if options:
        # Agentic is an Advanced add-on. Keep it valid in files and piped interviews.
        shown = ("easy", "advanced") if name == "review_level" else options
        prompt += " (" + ", ".join(shown) + ")"
    print(prompt + " > ", file=sys.stderr, end="", flush=True)
    line = input().strip()
    if not line and name in OPTIONAL:
        return OPTIONAL[name]
    if schema["type"] == "array":
        return [s.strip() for s in line.split("|")] if line else []
    if name == "needs":
        result = {}
        for pair in line.split("|") if line else []:
            key, sep, question = pair.partition("=")
            key = key.strip()
            check(sep and key not in result, "Give each question a unique ID")
            result[key] = question.strip()
        return result
    return line


def _verify(name, value, schema, answers):
    if value is None and name in OPTIONAL:
        return
    validate(value, schema)
    if isinstance(value, dict):
        entries = [*value, *value.values()]
    else:
        entries = value if isinstance(value, list) else [value]
    for term in entries:
        check(
            term == term.strip() and term.isprintable(), "Use plain, single-line text"
        )
        check(
            not SENSITIVE.search(term), "Remove links, contact details, IDs or secrets"
        )
    if name in ("needs", "audiences", "themes"):
        check(not {"unclear", "inapplicable"}.intersection(value), "Reserved tag")
    if name == "need":
        check(value in answers["needs"], "Choose an ID from needs")
    if name == "forbidden_terms":
        for cta in answers["allowed_ctas"]:
            check(
                not any(says(t, cta) for t in value),
                "A CTA contains a forbidden term",
            )


def _collect(questions, supplied):
    labels_for = {source: field for field, source in DISPLAY_LABELS.items()}
    if supplied is None:
        print(
            "Local setup. Never enter keys, account identifiers or personal data.\n"
            "Separate lists with |. Start IDs with a letter. Use a-z, 0-9, _ or -.",
            file=sys.stderr,
        )
    else:
        check(
            isinstance(supplied, dict)
            and supplied.keys() <= questions.keys() | DISPLAY_LABELS.keys(),
            "Expected only the fields in examples/onboarding.json",
        )
    answers = {}
    for name, (prompt, schema) in questions.items():
        field = labels_for.get(name)
        if name == "adviser" and answers.get("review_level") in (None, "easy"):
            check(
                not (supplied or {}).get(name),
                "Check adviser. Only Advanced has one",
            )
            continue
        if name == "report_by":
            schema = schema[answers["tag_mode"]]
        while True:
            try:
                if supplied is None:
                    value = _interactive_value(name, prompt, schema)
                    if name in answers and not value:
                        break  # Keep the one idea.
                    if field:
                        pairs = [s.partition("=") for s in value]
                        value = [k.strip() for k, _, _ in pairs]
                        labels = {k.strip(): v.strip() for k, sep, v in pairs if sep}
                else:
                    value = supplied.get(name)
                    if value is None:  # Left out, or null for a skipped question.
                        value = OPTIONAL.get(name)
                    if field:
                        labels = supplied.get(field, {})
                _verify(name, value, schema, answers)
                if field:
                    _verify(field, labels, brand_schema()["properties"][field], answers)
                    answers.pop(field, None)
                    if labels:
                        answers[field] = labels
            except EOFError:
                if name in ("review_level", "adviser"):  # Older piped ones end here.
                    break
                raise ValueError("Interview ended before setup was complete") from None
            except ValueError as exc:
                if supplied is not None:
                    raise ValueError(f"Check {name}. {exc}") from None
                print(f"Check {name}. {exc}", file=sys.stderr)
                continue
            lonely = name in ("needs", "audiences", "themes") and len(value) == 1
            again = supplied is None and lonely and name not in answers
            answers[name] = value
            if not again:
                break
            prompt = ONE_IDEA
    return answers


def onboard(directory: Path, answers: dict | None = None):
    """Create a new private directory after validating all interview answers."""
    check(
        not directory.exists() and not directory.is_symlink(), "Choose a new directory"
    )
    template = read(ROOT / "config/brand.example.json")
    taxonomies = {
        "full": read(ROOT / "config/taxonomy.json"),
        "compact": read(ROOT / "config/focus.json"),
        "strategy": longer_list()[0],
    }
    from .workspace import EXTRA, assignment, profile, metric
    from .pages import signed, workspace_pages
    from .benchmark import validate_criteria

    extra = {}
    if isinstance(answers, dict):
        answers = answers.copy()
        for k, rule in EXTRA.items():
            if k in answers:
                extra[k] = answers.pop(k)
                validate(extra[k], rule)
    a = _collect(_questions(taxonomies, template["placements"]), answers)
    a.update(extra)
    tax = taxonomies[a["tag_mode"]]
    site = a["location_id"]
    brand = {field: a[field] for field in BRAND_FIELDS}
    brand.update({field: a[field] for field in DISPLAY_LABELS if field in a})
    brand.update(
        version="local-1",
        locations={site: {"host": a["host"], "mark": a["mark"]}},
        claims={},
        placements=template["placements"],
        policy=template["policy"],
    )
    policy(brand)
    schemas(brand, tax)  # Resolve the brand vocabularies before writing anything.
    brief = {
        "concept_id": "concept-a",
        "execution_id": "execution-a",
        "revision_id": "draft-a",
        "location_id": site,
        "placement": a["placement"],
        "intent": {key: a[key] for key in ("need", "objective", "hypothesis")},
        "copy": {
            "primary": "[Replace with primary text]",
            "headline": "[Replace with headline]",
            "cta": a["allowed_ctas"][0],
            "host": a["host"],
            "claim_refs": [],
        },
        "checks": {"rights": "unknown", "mark": None, "claim_review": "needs_review"},
    }
    cfg = profile(a, brand, tax, brief)
    draft = assignment(cfg, brand, brief)
    checklist = [
        "For human reviewers. Setup does not connect services or approve work.",
        "Measure " + metric(cfg, brief) + " by " + a["report_by"][0] + ".",
        *(
            [
                f"[ ] {cfg['review_level'].title()} review. {REVIEW_LEVELS[cfg['review_level']]}"
            ]
            if "review_level" in cfg
            else []
        ),
        *([f"Adviser. {ADVISERS[cfg['adviser']]}"] if "adviser" in cfg else []),
        "[ ] Add your daily results. See step 3 in index.html.",
        "[ ] Replace example placement sizes, safe rectangles and review thresholds.",
        "[ ] Verify the host, logo and rights. Replace both copy placeholders.",
        "[ ] Check claim wording, evidence, expiry and market before adding any claim.",
        *("[ ] " + item for item in cfg["visual_rules"] + a["manual_checks"]),
        "",
        "Delivery comparisons to plan. Use one --split at a time.",
        *("[ ] " + field for field in a["report_by"]),
        "",
        "Optional integrations. No services connected.",
        *(f"[ ] {item} — {CONNECTORS[item]}" for item in a["integrations"]),
    ]
    criteria = read(ROOT / "examples/benchmark/criteria.json")
    criteria["fields"] = {
        k: v
        for k, v in criteria["fields"].items()
        if k.startswith("geometry.") or k.split(".")[1] in tax[k.split(".")[0]]
    }
    # Evaluate the axes that the team actually uses, not just style defaults.
    decisions = ["need"] + a["report_by"]
    if cfg["theme"]:
        decisions.append("messaging_theme")
    if cfg["audience"]:
        decisions.append("intended_audience")
    for axis in decisions:
        if axis in tax["axes"]:
            criteria["fields"].setdefault(
                "axes." + axis,
                {
                    "kind": "judged",
                    "goal": f"Check evidence for {axis.replace('_', ' ')} before comparing or reviewing ads.",
                },
            )
    validate_criteria(criteria, brand, tax)
    files = {
        "workspace.json": cfg,
        **signed(workspace_pages(directory, brand, tax, cfg, brief, criteria)),
        "criteria.json": criteria,
        "brand.json": brand,
        "taxonomy.json": tax,
        "brief.json": brief,
        "assignment.txt": draft,
        "checklist.txt": "\n".join(checklist) + "\n",
    }
    directory.mkdir(mode=0o700, parents=True)
    for name, content in files.items():
        if isinstance(content, dict):
            content = json.dumps(content, ensure_ascii=False, indent=2) + "\n"
        save(directory / name, content)
    (directory / "learning" / "inbox").mkdir(mode=0o700, parents=True)
    return {
        "created": [*files, "learning"],
        "network": False,
        "review_level": cfg.get("review_level", "easy"),
        **({"adviser": cfg["adviser"]} if "adviser" in cfg else {}),
        "next": "Open index.html. "
        + {
            "new_ad": "Then hand brief.html to whoever makes the ad.",
            "compare_ads": "Then add two ads that ran in campaign.html.",
        }.get(
            cfg.get("start_with"),
            "Then open brief.html for a new ad, or campaign.html to compare two that ran.",
        ),
    }
