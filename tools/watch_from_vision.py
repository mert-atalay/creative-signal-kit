"""Review and project a dedicated, permissioned research batch into a watch snapshot."""

import argparse
import json
import re
import sys
from datetime import date, datetime, timezone
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.creative_signal.benchmark import digest
from src.creative_signal.contracts import SLUG, arr, enum, nullable, obj, read
from src.creative_signal.gemini import model_ref
from src.creative_signal.intake import save
from src.creative_signal.review import validate, validate_inventory
from src.creative_signal.tag_batch import MAX_CALLS
from src.creative_signal.vision_audit import audit_unit, opening_tags
from src.creative_signal.watch import SOURCES, _guard, watch_schema
from src.creative_signal.workspace import load_workspace

ALIAS = {"type": "string", "pattern": "^[a-z][a-z0-9_-]{0,47}$"}
MAPPING = obj(
    schema={"const": "creative-signal/research-review-v1"},
    research_id=SLUG,
    workspace_id=SLUG,
    competitor=ALIAS,
    entries=arr(
        obj(
            revision_id=SLUG,
            ad_alias=ALIAS,
            evidence_ref=ALIAS,
            rights_ref=ALIAS,
            state=enum("active inactive unknown"),
            status_ref=nullable(ALIAS),
            fields=arr(SLUG, 1, 96, True),
        ),
        1,
        MAX_CALLS,
    ),
)


class Rejected(ValueError):
    """Only fixed, public diagnostics belong in this exception."""


def require(condition, message):
    if not condition:
        raise Rejected(message)


def _bounded(path, root, limit=2_097_152):
    require(
        path.is_file()
        and not path.is_symlink()
        and path.resolve().is_relative_to(root)
        and 0 < path.stat().st_size <= limit,
        "Choose bounded local input files in the correct workspace.",
    )


def _workspace(root):
    for name in (
        "brand.json",
        "taxonomy.json",
        "workspace.json",
        "brief.json",
        "criteria.json",
    ):
        _bounded(root / name, root)
    brand, tax, *_ = load_workspace(root)
    require(
        brand["workspace_id"] != "demo", "Use private workspaces with distinct IDs."
    )
    return brand, tax


def _safe_aliases(*values):
    require(
        all(
            re.fullmatch(SLUG["pattern"], s) and not re.search(r"[0-9]{5}", s)
            for s in values
        ),
        "Use neutral local IDs without provider identifiers.",
    )
    _guard(dict(enumerate(values)))


def _projection(u, entry, floor, receipt):
    require(
        u["status"] == "draft"
        and not u["last_delivery"]
        and u["completeness"] == "full"
        and u["checks"]["rights"] == "documented"
        and (u["vision"] or {}).get("source") == "model",
        "Require complete research drafts with documented rights and a model observation.",
    )
    require(
        receipt["rights"] == "documented"
        and receipt["state"] == "eligible"
        and all(p["sha256"] for p in u["parts"])
        and receipt["parts"]
        == [{"sha256": p["sha256"], "matched": True} for p in u["parts"]],
        "The receipt must match every permitted file in order.",
    )
    require(
        (entry["state"] == "unknown") == (entry["status_ref"] is None),
        "Provide an independent status reference for active or inactive observations.",
    )
    _safe_aliases(
        entry["ad_alias"],
        entry["evidence_ref"],
        entry["rights_ref"],
        entry["status_ref"] or "unknown",
    )
    audit = audit_unit(u, floor)
    tags = dict(audit["eligible_axes"])
    tags.update(opening_tags(u, audit))
    kept = {k: tags[k] for k in entry["fields"] if k in tags}
    withheld = len(entry["fields"]) - len(kept)
    _safe_aliases(*kept, *kept.values())
    # The caller can inspect the private originals by evidence reference.
    # Do not forward any free text from observations or input notes.
    return dict(
        ad_alias=entry["ad_alias"],
        state=entry["state"],
        evidence_ref=entry["evidence_ref"],
        basis="reviewed_vision",
        format=u["format"],
        tags=kept,
        note=f"Reviewed whole ad and opening. {len(kept)} selected labels supported, {withheld} withheld.",
    ), withheld


def project(args):
    src, dst = (d.resolve(strict=True) for d in (args.research, args.workspace))
    require(
        not src.is_relative_to(dst) and not dst.is_relative_to(src),
        "Use separate research and brand folders.",
    )
    output = args.output
    require(
        not output.exists()
        and not output.is_symlink()
        and output.suffix == ".json"
        and not output.resolve().is_relative_to(src)
        and not output.resolve().is_relative_to(dst),
        "Choose a new watch file outside both workspaces.",
    )
    research, tax = _workspace(src)
    brand, target_tax = _workspace(dst)
    require(
        research["workspace_id"] != brand["workspace_id"], "Use distinct workspace IDs."
    )
    require(
        tax == target_tax
        and research["needs"] == brand["needs"]
        and all(set(research[f]) == set(brand[f]) for f in ("audiences", "themes"))
        and all(
            research.get(f, {}) == brand.get(f, {})
            for f in ("audience_labels", "theme_labels")
        )
        and set(tax["axes"]).isdisjoint(tax["frames"]),
        "Align taxonomy, question definitions and vocabulary IDs before reviewing.",
    )
    sidecar = args.batch.with_name("receipt.json")
    _bounded(args.batch, src, 16 * 1024 * 1024)
    _bounded(sidecar, src)
    _bounded(args.mapping, src, 128 * 1024)
    batch, run, mapping = [read(p) for p in (args.batch, sidecar, args.mapping)]
    validate(mapping, MAPPING)
    require(
        mapping["research_id"] == research["workspace_id"]
        and mapping["workspace_id"] == brand["workspace_id"]
        and mapping["competitor"] == args.competitor,
        "Mapping must identify both workspaces and the advertiser.",
    )
    _safe_aliases(
        args.competitor, args.scope_key, brand["workspace_id"], tax["version"]
    )
    require(
        1 <= len(batch["units"]) <= MAX_CALLS
        and not batch["overlaps"]
        and batch["inventory"]
        == dict(complete=False, scope_verified=False, captured_at=None),
        "Use only the dedicated research draft batch from one tagging run.",
    )
    stamp, units, _ = validate_inventory(research, tax, batch)
    require(
        date.fromisoformat(args.observed_on) <= stamp.date()
        and stamp <= datetime.now(timezone.utc),
        "Choose the actual observation date at or before tagging.",
    )
    entries = {e["revision_id"]: e for e in mapping["entries"]}
    keys = {u["revision_id"] for u in units}
    receipts = {r["revision_id"]: r for r in run["revisions"]}
    require(
        run["valid"] is True
        and run["status"] == "complete"
        and run["dry_run"] is False
        and keys
        == set(receipts)
        == set(run["completed"])
        == set(entries)
        == set(run["requests"])
        and run["planned_calls"] == run["attempted"] == run["selected"] == len(keys)
        and run["skipped"] == 0
        and len(keys)
        == len(mapping["entries"])
        == len(run["revisions"])
        == len(run["completed"])
        and len(keys) == len({e["ad_alias"] for e in entries.values()})
        and keys.isdisjoint({args.competitor, args.scope_key})
        and keys.isdisjoint(
            e[k] for e in entries.values() for k in ("ad_alias", "evidence_ref")
        ),
        "Require a completed dedicated tagging run and one separate ad alias per revision.",
    )
    fields = set(tax["axes"]) | set(tax["frames"])
    floor = max(x["policy"]["minimum_confidence"] for x in (research, brand))
    rows = []
    withheld = 0
    for u in units:
        key = u["revision_id"]
        item = entries[key]
        obs = u["vision"] or {}
        # Preserve binding to legacy v3 receipts without re-labelling old observations.
        legacy = (
            "model_ref" not in run
            and "prompt_version" not in run
            and obs.get("prompt_version", "").split("-")[:2] == ["evidence", "v3"]
        )
        expected = run["model"].replace(".", "-") if legacy else model_ref(run["model"])
        require(
            obs.get("model_ref") == expected
            and (
                legacy
                or (
                    run.get("model_ref") == expected
                    and obs.get("prompt_version") == run.get("prompt_version")
                )
            )
            and obs.get("locale") == run["locale"],
            "Each observation must match its tagging run.",
        )
        require(set(item["fields"]) <= fields, "Choose only configured label names.")
        row, n = _projection(u, item, floor, receipts[key])
        rows.append(row)
        withheld += n
    capture = dict(
        competitor=args.competitor,
        source=args.source,
        country=args.country,
        scope_key=args.scope_key,
        observed_on=args.observed_on,
        complete=False,
        ads=rows,
    )
    report = dict(
        schema="creative-signal/watch-v1",
        workspace_id=brand["workspace_id"],
        taxonomy=tax["version"],
        captures=[capture],
    )
    validate(report, watch_schema(brand, tax))
    totals = dict(
        network=False,
        ads=len(rows),
        labels=sum(len(r["tags"]) for r in rows),
        withheld=withheld,
        unlabelled=sum(not r["tags"] for r in rows),
    )
    code = digest([batch, run, mapping, report, tax, research, brand])[:16]
    if not args.reviewed and args.confirm is None:
        return dict(
            **totals,
            saved=False,
            preview=report,
            confirmation=code,
            next="Check each retained label, status, alias and permission. If authorized, repeat with --reviewed --confirm "
            + code,
        )
    require(
        args.reviewed and args.confirm == code,
        "Preview again. Use both --reviewed and the exact confirmation code.",
    )
    save(output, json.dumps(report, indent=2, allow_nan=False) + "\n")
    return dict(**totals, saved=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for field in ("research", "workspace", "batch", "mapping", "output"):
        parser.add_argument("--" + field, type=Path, required=True)
    for field in ("competitor", "country", "scope-key", "observed-on"):
        parser.add_argument("--" + field, required=True)
    parser.add_argument(
        "--source", choices=sorted(set(SOURCES["enum"]) - {"fictional"}), required=True
    )
    parser.add_argument("--reviewed", action="store_true")
    parser.add_argument("--confirm")
    args = parser.parse_args(argv)
    try:
        print(json.dumps(project(args), indent=2))
    except Rejected as exc:
        print(str(exc), file=sys.stderr)
        return 2
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        OverflowError,
        RuntimeError,
    ):
        print(
            "Check the workspace, receipt, source batch, dates and mapping locally.",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
