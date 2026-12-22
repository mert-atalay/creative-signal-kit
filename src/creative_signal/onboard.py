"""Build a local starter from an interview. No credentials or network access."""

import json
import re
import sys
from pathlib import Path

from .contracts import ROOT, SLUG, TEXT, arr, brand_schema, enum, read, schemas
from .intake import save
from .metrics import DIMENSIONS
from .review import check, clean, policy, validate


CONNECTORS = {
    "csv": "Reconcile a permitted daily export with revision IDs. See docs/analytics.md.",
    "meta": "Check read access and verify the exact ad mapping. See docs/meta.md.",
    "gemini_tag": "Check media rights, metadata and model coverage. See docs/gemini.md.",
    "gemini_write": "Review assignment and brand disclosures. See docs/gemini.md.",
    "gemini_embed": "Verify rights for media and text. See docs/embeddings.md.",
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
    "manual_checks": [],
    "tag_mode": "full",
    "report_by": ["revision_id"],
    "integrations": [],
}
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
        "workspace_id": ("Local workspace ID, e.g. studio", SLUG),
        "brand_name": ("Brand name", TEXT),
        "location_id": ("First market or site ID", SLUG),
        "host": ("Destination host only, e.g. shop.example", location["host"]),
        "mark": ("Expected logo or lockup ID", SLUG),
        "voice": ("How should a writer sound? Give short directions", brand["voice"]),
        "palette": ("Brand colours in #RRGGBB", brand["palette"]),
        "allowed_ctas": ("Calls to action, preferred first", brand["allowed_ctas"]),
        "forbidden_terms": ("Prohibited phrases, if any", brand["forbidden_terms"]),
        "needs": ("Customer needs as id=question | id=question", brand["needs"]),
        "audiences": ("Audience IDs, e.g. first_time_visitors", brand["audiences"]),
        "themes": (
            "Recurring message theme IDs, e.g. getting_started",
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
    }


def _interactive_value(name, prompt, schema):
    options = schema.get("items", schema).get("enum")
    if options:
        prompt += " (" + ", ".join(options) + ")"
    print(prompt + " > ", file=sys.stderr, end="", flush=True)
    line = input().strip()
    if not line and name in OPTIONAL:
        return OPTIONAL[name]
    if schema["type"] == "array":
        return [s.strip() for s in line.split("|")] if line else []
    if name == "needs":
        result = {}
        for pair in line.split("|"):
            key, sep, question = pair.partition("=")
            key = key.strip()
            check(sep and key not in result, "Give each question a unique ID")
            result[key] = question.strip()
        return result
    return line


def _verify(name, value, schema, answers):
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
                not any(clean(t) in clean(cta) for t in value),
                "A CTA contains a forbidden term",
            )


def _collect(questions, supplied):
    if supplied is None:
        print(
            "Local setup. Never enter keys, account identifiers or personal data.\n"
            "Separate lists with |. Start IDs with a letter. Use a-z, 0-9, _ or -.",
            file=sys.stderr,
        )
    else:
        check(
            isinstance(supplied, dict) and supplied.keys() <= questions.keys(),
            "Expected only the fields in examples/onboarding.json",
        )
    answers = {}
    for name, (prompt, schema) in questions.items():
        if name == "report_by":
            schema = schema[answers["tag_mode"]]
        while True:
            try:
                if supplied is None:
                    value = _interactive_value(name, prompt, schema)
                else:
                    value = supplied.get(name, OPTIONAL.get(name))
                _verify(name, value, schema, answers)
            except EOFError:
                raise ValueError("Interview ended before setup was complete") from None
            except ValueError as exc:
                if supplied is not None:
                    raise ValueError(f"Check {name}. {exc}") from None
                print(f"Check {name}. {exc}", file=sys.stderr)
                continue
            answers[name] = value
            break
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
    }
    a = _collect(_questions(taxonomies, template["placements"]), answers)
    tax = taxonomies[a["tag_mode"]]
    site = a["location_id"]
    brand = {field: a[field] for field in BRAND_FIELDS}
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
    assignment = (
        f"Draft a {a['placement']} creative brief for {a['brand_name']} in {site}.\n"
        f"The objective is {a['objective']}. Explore this customer question.\n"
        f"{a['needs'][a['need']]}\n"
        f"Test this hypothesis. {a['hypothesis']}\n"
        f"Consider {', '.join(a['audiences'])}.\n"
        f"Choose a theme from {', '.join(a['themes'])}.\n"
        f"Use the CTA “{a['allowed_ctas'][0]}”.\n"
        "No factual claims are cleared. List missing proof and test understanding.\n"
    )
    checklist = [
        "For human reviewers. These reminders leave checks and access unchanged.",
        "[ ] Replace example placement sizes, safe rectangles and review thresholds.",
        "[ ] Verify the host, logo and rights. Replace both copy placeholders.",
        "[ ] Check claim wording, evidence, expiry and market before adding any claim.",
        *("[ ] " + item for item in a["manual_checks"]),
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
    files = {
        "criteria.json": criteria,
        "brand.json": brand,
        "taxonomy.json": tax,
        "brief.json": brief,
        "assignment.txt": assignment,
        "checklist.txt": "\n".join(checklist) + "\n",
    }
    directory.mkdir(mode=0o700, parents=True)
    for name, content in files.items():
        if isinstance(content, dict):
            content = json.dumps(content, ensure_ascii=False, indent=2) + "\n"
        save(directory / name, content)
    return {
        "created": list(files),
        "network": False,
        "next": "Review checklist.txt, adjust brand.json and edit copy in brief.json.",
    }
