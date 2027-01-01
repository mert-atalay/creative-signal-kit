"""A local, read-only view of chosen outcomes and separate reviewed guidance.

The host supplies the authorized workspace. A slug is a filter, never
authorization. Current facts are read from the signed-off result and checked
against the current asset and days. No model claim is accepted as a receipt.
"""

from decimal import Decimal
import csv
import io
import json
from pathlib import Path
import re

from . import ad_briefs, ad_import, brief_results, ledger, learning
from .ad_store import Store, built, verified
from .benchmark import digest
from .contracts import SLUG, read
from .intake import now
from .performance_import import inbox_current
from .result_writer import result_writer
from .review import check, validate, validate_inventory
from .workspace import KPI, load_workspace, metric as default_metric

COMMANDS = ("evidence", "link-evidence", "review-offer")
VERSION = "creative_context.v1"
LINKS = "evidence-links.json"
COSTS = ("cost_per_inquiry", "cost_per_qualified_inquiry")
_DIMENSIONS = ("platform", "account_ref", "campaign_id", "adset_id", "comparison_group")


def _regular(path):
    check(
        not path.is_symlink() and (not path.exists() or path.is_file()),
        "Use ordinary local files for the workspace and saved evidence.",
    )


def _directory(workspace):
    check(workspace, "Supply --workspace DIR for the local evidence.")
    root = Path(workspace)
    check(
        root.is_dir() and not root.is_symlink(), "Select an ordinary private workspace."
    )
    root = root.resolve()
    for file in (
        "workspace.json",
        "brand.json",
        "brief.json",
        "taxonomy.json",
        "criteria.json",
    ):
        _regular(root / file)
    folder = root / "ads"
    for sub in (folder, folder / "media", folder / "records"):
        check(
            not sub.is_symlink() and (not sub.exists() or sub.is_dir()),
            "Use ordinary local folders for your ads.",
        )
    for name in (
        "settings.json",
        "ids.json",
        "briefs.json",
        "brief-results.jsonl",
        LINKS,
    ):
        _regular(folder / name)
    for p in (folder / "records").glob("ad-*.json"):
        _regular(p)
    return root


def _key(key, kind):
    check(
        isinstance(key, str)
        and re.fullmatch(
            r"brief-[0-9]{3,}" if kind == "brief" else r"ad-[0-9]{3,}-v[1-9][0-9]*", key
        ),
        "Name an exact brief or version, such as brief-001 or ad-003-v1.",
    )


def _links(root):
    path = root / "ads" / LINKS
    contents = read(path) if path.is_file() else {}
    check(
        isinstance(contents, dict)
        and all(isinstance(v, dict) for v in contents.values()),
        "Check the assignment links.",
    )
    return contents


def _policy(brand, tax):
    return ledger._settings(brand, tax)["policy_digest"]


def _binding(brand, tax, brief, record, assignment, metric):
    plan = brief["result_plan"]
    return dict(
        workspace_id=brand["workspace_id"],
        policy=_policy(brand, tax),
        brief=brief["id"],
        choice=digest(plan),
        assignment=assignment,
        revision=record["ad"],
        asset=record["revision"],
        window=record["period"],
        metric=metric,
        need=brief.get("question"),
        format=brief.get("format"),
    )


def _withdrawn_since(link, history):
    """If the result behind a saved link was taken back after it was linked."""
    receipts = [entry["receipt"] for entry in history]
    if link.get("source_receipt") not in receipts:
        return False
    later = history[receipts.index(link["source_receipt"]) :]
    return any(entry["outcome"] == "withdrawn" for entry in later)


def _preview(root, brief_id, assignment, metric):
    brand, tax, _, brief, _ = load_workspace(root)
    choices = {b["id"]: b for b in ad_briefs.saved(root)}
    chosen = choices.get(brief_id)
    check(
        chosen and chosen["status"] == "chosen",
        "Choose a brief that has a saved result.",
    )
    row = brief_results.result(root, brief_id)
    check(
        row.get("observed") and row["outcome"] in ("worked", "missed", "inconclusive"),
        "Review a current, complete result before linking it.",
    )
    target = row["target"]
    check(
        target["market"] in brand["locations"]
        and target["goal"] in learning.OBJECTIVES,
        "Check the market and objective.",
    )
    candidate = _binding(brand, tax, chosen, row, assignment, metric)
    # The explicit operator mapping is specific to this chosen brief, need and placement.
    check(
        brief["location_id"] == target["market"]
        and brief["intent"]["objective"] == target["goal"]
        and chosen.get("question") == brief["intent"]["need"],
        "Align the working brief's market, objective and customer need before linking.",
    )
    candidate.update(placement=brief["placement"])
    existing = _links(root)
    prior = existing.get(brief_id)
    check(
        not any(
            k != brief_id and bind.get("assignment") == assignment
            for k, bind in existing.items()
        ),
        "This assignment is already linked. Choose a different assignment.",
    )
    if prior and _withdrawn_since(prior, row["history"]):
        prior = None  # The person took that result back, so its link ended with it.
    check(
        not prior or all(prior.get(k) == v for k, v in candidate.items()),
        "This choice has another assignment. Do not replace a link implicitly.",
    )
    binding = dict(candidate, source_receipt=row["receipt"])
    return dict(
        contract=VERSION,
        network=False,
        saved=False,
        already_linked=bool(prior),
        statement="Verify this assignment, the exact version, the dates, and the meaning "
        "of the selected cost metric. The link does not create a reviewed lesson.",
        mapping=binding,
        target=target,
        confirmation=digest([str(root), binding, existing]),
    )


def link(workspace, brief_id, assignment, metric, *, confirm=None):
    """Preview or save an explicit, one-to-one operator mapping. Never infer equivalence."""
    root = _directory(workspace)
    _key(brief_id, "brief")
    validate(assignment, SLUG)
    check(metric in COSTS, "Select the cost metric matching the ad account result.")
    preview = _preview(root, brief_id, assignment, metric)
    if confirm is None:
        return preview
    with result_writer(root / "ads"):
        approved = _preview(root, brief_id, assignment, metric)
        check(
            confirm == approved["confirmation"] == preview["confirmation"],
            "The proposed link changed. Preview this assignment again.",
        )
        if approved["already_linked"]:
            return approved
        links = _links(root)
        mapping = approved["mapping"]
        links[brief_id] = dict(mapping, seal=digest(mapping))
        learning.write_current(
            root / "ads" / LINKS,
            json.dumps(links, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        )
        return dict(approved, saved=True)


def _minor(s):
    if s is None:
        return None
    v = Decimal(str(s)) * 100
    check(
        v.is_finite() and v == v.to_integral_value(),
        "Expected a monetary value in cents.",
    )
    return int(v)


def _observation(row, alias, previous):
    target = row["target"]
    obs = row["observed"]
    return dict(
        brief=row["brief"],
        ad_revision=row["ad"],
        asset_digest=row["revision"],
        assignment=alias,
        window=row["period"],
        reported_through=row["read_on"][-1],
        metric=target["result"],
        counting_rule=target["rule"],
        attribution=target["attribution"],
        timezone=target["timezone"],
        currency=obs["currency"],
        spend_minor=_minor(obs["spend"]),
        results=obs["results"],
        observed_cost_per_result_minor=_minor(obs["cost_per_result"]),
        original_target_minor=_minor(target["amount"]),
        outcome=row["outcome"],
        source_revision=row["receipt"],
        supersedes=previous,
    )


def _ledger_match(files, brand, tax, record, binding, scope, ads):
    """Identify the *same* assignment in a second store, if supplied.

    A separately supplied delivery is a consistency check only. Do not add
    the same observation twice or infer identical usage from an ad name.
    """
    if not files.db.exists():
        return "group_unverified" if scope["group"] else None
    assignment = binding["assignment"]
    with ledger._connect(
        files.db, brand["workspace_id"], settings=ledger._settings(brand, tax)
    ) as (db, _):
        rows = [
            d
            for _, d in ledger._latest(db, "delivery", "9999-12-31T24")
            if d.get("usage_id") == assignment
            and record["period"][0] <= d["day"] <= record["period"][1]
        ]
        if any(v["data_through"] > scope["as_of"] for v in rows):
            return "future_observation"
        if not rows:
            linked = any(
                r.get("revision_id") == record["ad"].removesuffix("-v1")
                for _, r in ledger._latest(db, "delivery", "9999-12-31T24")
            )
            return "group_unverified" if scope["group"] or linked else None
        source_id = record["ad"].removesuffix("-v1")
        meta = db.execute(
            "SELECT signature FROM history WHERE kind='revision' AND ref=?",
            (source_id,),
        ).fetchone()
        unit = ads["units"].get(source_id)
        if not unit or not meta or ledger.revision_signature(unit) != meta[0]:
            return "identity_mismatch"
        states = dict(ledger._latest(db, "state", scope["as_of"] + "T24"))
        live = states.get(source_id, {})
        current = dict(ledger._latest(db, "state", "9999-12-31T24")).get(source_id, {})
        if any(value.get("rights") != "documented" for value in (live, current)):
            return "rights_not_verified"
    targets = record["target"]
    expected = dict(
        objective=scope["objective"],
        currency=targets["currency"],
        timezone=targets["timezone"],
        attribution=targets["attribution"],
        revision_id=source_id,
        **scope["group"],
    )
    # An operator alias cannot silently override the source delivery group.
    local = ads["delivery"].get(source_id)
    if not local or any(
        any((r.get(k) or "") != (local.get(k) or "") for k in _DIMENSIONS) for r in rows
    ):
        return "delivery_scope_conflict"
    sessions = {tuple(v.get(k) for k in _DIMENSIONS) for v in rows}
    if len(sessions) != 1 or any(
        r.get(k) != v for r in rows for k, v in expected.items()
    ):
        return "delivery_scope_conflict"
    ad = ads["by_id"][record["ad"].split("-v")[0]]
    if len(rows) != record["observed"]["days"] or len({r["day"] for r in rows}) != len(
        rows
    ):
        return "incomplete_delivery"
    field = (
        "inquiries"
        if binding["metric"] == "cost_per_inquiry"
        else "qualified_inquiries"
    )
    for r in rows:
        d = ad["daily"].get(r["day"])
        if (
            not d
            or d["leads"] != r.get(field)
            or d["impressions"] != r.get("impressions")
            or Decimal(d["spend"]) != Decimal(r["spend"])
        ):
            return "measurement_conflict"
    return "delivery_verified"


def _read_current(root, brand, tax, scope, files):
    """Read the confirmed result chain. Consumer code never gets old values on a hold."""
    path = root / "ads/brief-results.jsonl"
    if not path.exists():
        return [], ["no_confirmed_result"]
    state = Store(root).load()
    parsed = built(state, brand, ad_import._here(state), taxonomy=tax["version"])
    units = {u["revision_id"]: u for u in (parsed.batch or {}).get("units", [])}
    delivery = {
        r["revision_id"]: r
        for r in csv.DictReader(io.StringIO(parsed.delivery or ""))
        if r["revision_id"]
    }
    ads = dict(by_id={a["ad"]: a for a in parsed.ads}, units=units, delivery=delivery)
    briefs = {v["id"]: v for v in ad_briefs.saved(root)}
    _, chains = brief_results._history(path, briefs, brand)
    store = Store(root)
    links = _links(root)
    current = []
    excluded = set()
    for name, chain in chains.items():
        choice = briefs[name]
        plan = choice["result_plan"]
        value = chain[-1]
        t = plan["target"]
        if choice["status"] != "chosen" or (
            scope["brief_id"] and scope["brief_id"] != name
        ):
            continue
        if (scope["location"], scope["objective"]) != (t["market"], t["goal"]):
            continue
        if scope["revision"] and scope["revision"] != value["ad"]:
            continue
        binding = links.get(name)
        if not binding:
            excluded.add("assignment_not_linked")
            continue
        if scope["assignment"] and scope["assignment"] != binding.get("assignment"):
            continue
        if binding.get("metric") != scope["metric"]:
            excluded.add("incompatible_metric")
            continue
        candidate = _binding(
            brand, tax, choice, value, binding["assignment"], scope["metric"]
        )
        candidate.update(
            placement=scope["placement"], source_receipt=binding.get("source_receipt")
        )
        if dict(candidate, seal=digest(candidate)) != binding or candidate[
            "source_receipt"
        ] not in {row["receipt"] for row in chain}:
            excluded.add("stale_mapping")
            continue
        if (
            scope["need"] != candidate["need"]
            or scope.get("format")
            and scope["format"] != candidate["format"]
        ):
            excluded.add("different_assignment")
            continue
        if value["read_on"][-1] > scope["as_of"]:
            excluded.add("future_observation")
            continue
        fresh = brief_results._latest(store, plan, parsed.ads, state.settings, value)
        if not fresh.get("observed"):
            excluded.add("correction_pending")
            continue
        blocker = _ledger_match(files, brand, tax, fresh, binding, scope, ads)
        if blocker and blocker != "delivery_verified":
            excluded.add(blocker)
            continue
        outcome = _observation(
            fresh,
            binding["assignment"],
            chain[-2]["receipt"] if len(chain) > 1 else None,
        )
        outcome["corroboration"] = blocker or "confirmed_assignment"
        outcome["certainty"] = brief_results.certainty(fresh, plan, parsed.ads)
        current.append(outcome)
    if len(current) > 1 and not scope["assignment"]:
        return [], ["choose_an_assignment"]
    return current, sorted(excluded or ([] if current else ["no_matching_observation"]))


def facts(view):
    """What was observed, without how sure the kit is of it.

    The kit works that out again each time, also for a review saved by an older version.
    If it counted here, each of those would say that its history changed.
    """
    seen = [
        {key: value for key, value in row.items() if key != "certainty"}
        for row in view.get("observations", ())
    ]
    return {**view, "observations": seen} if "observations" in view else view


def _project(root, brand, tax, scope, files, selected, blocked=False):
    if blocked:
        values, excluded = [], ["inbox_not_current"]
    else:
        values, excluded = _read_current(root, brand, tax, scope, files)
    reviewed = []
    # Preserve the existing policy of projecting only reviewed, scoped instructions.
    if not blocked and not any(
        scope[k] for k in ("assignment", "brief_id", "revision")
    ):
        for item in selected.get("contributors", selected["items"]):
            if item.get("decision") in (
                "supported",
                "contradicted",
                "hold",
                "discard",
            ) and not item.get("historical_evidence"):
                reviewed.append(
                    {
                        k: item[k]
                        for k in (
                            "decision",
                            "signal_id",
                            "recorded_on",
                            "classification",
                            "direction",
                            "evidence",
                        )
                        if k in item
                    }
                )
    data = dict(
        contract=VERSION,
        scope=scope,
        observations=values,
        excluded=excluded,
        reviewed_guidance=reviewed,
        status="current"
        if values
        else "review"
        if blocked
        or any(
            reason
            in (
                "measurement_conflict",
                "stale_mapping",
                "correction_pending",
                "delivery_scope_conflict",
            )
            for reason in excluded
        )
        else "guidance"
        if reviewed
        else "abstain",
        context_id=selected.get("context_id"),
        network=False,
        saved=False,
    )
    return dict(data, snapshot=digest([facts(data), _policy(brand, tax)]))


def resolve_context(
    workspace,
    *,
    location=None,
    objective=None,
    metric=None,
    as_of=None,
    assignment=None,
    brief_id=None,
    revision=None,
    purpose="draft",
    **group,
):
    """No imports, workspace changes, model calls or claims of authority."""
    root = _directory(workspace)
    brand, tax, cfg, brief, _ = load_workspace(root)
    day = learning._check_day(as_of or now()[:10])
    market = location if location is not None else brief["location_id"]
    goal = objective if objective is not None else brief["intent"]["objective"]
    kpi = metric if metric is not None else default_metric(cfg, brief)
    check(
        purpose in ("draft", "review", "history", "blind"),
        "Select an evidence purpose.",
    )
    if purpose == "blind":
        return dict(
            contract=VERSION,
            purpose="blind",
            status="withheld",
            observations=[],
            excluded=["blind_review"],
            reviewed_guidance=[],
            network=False,
            saved=False,
            snapshot=digest([VERSION, "blind"]),
        )
    if assignment is not None:
        validate(assignment, SLUG)
    if brief_id is not None:
        _key(brief_id, "brief")
    if revision is not None:
        _key(revision, "revision")
    check(set(group) <= set(_DIMENSIONS), "Use only a known delivery filter.")
    files = learning.paths(root)
    choice = learning.memory_for(
        files,
        brand,
        tax,
        as_of=day,
        metric=kpi,
        unit=dict(
            brief, location_id=market, intent=dict(brief["intent"], objective=goal)
        ),
        **group,
    )
    blocked = not inbox_current(files, brand, tax)
    scope = dict(
        workspace=brand["workspace_id"],
        location=market,
        objective=goal,
        metric=kpi,
        as_of=day,
        need=brief["intent"]["need"],
        placement=brief["placement"],
        format=brief.get("format"),
        revision=revision,
        assignment=assignment,
        brief_id=brief_id,
        purpose=purpose,
        group={k: v for k, v in group.items() if v is not None},
    )
    return _project(root, brand, tax, scope, files, choice, blocked)


def review_offer(workspace, revision, *, expected=None):
    """Validate one current still, with no raw notes or filenames in the response."""
    from .gemini import _mime
    from .offer_reread import inventory

    root = _directory(workspace)
    _key(revision, "revision")
    store = Store(root)
    state = store.load()
    base, number = revision.rsplit("-v", 1)
    record = state.records.get(base)
    check(
        record and record["versions"] and record["versions"][-1]["n"] == int(number),
        "Select the current saved revision.",
    )
    version = record["versions"][-1]
    check(
        version.get("permission") == "documented", "Document rights for this revision."
    )
    brand, tax, *_ = load_workspace(root)
    parsed = built(state, brand, ad_import._here(state), taxonomy=tax["version"])
    check(parsed.batch, "Select a complete current still with an offer reading.")
    _, units, _ = validate_inventory(brand, tax, parsed.batch)
    key = base if number == "1" else revision
    unit = next((x for x in units if x["revision_id"] == key), None)
    check(
        unit
        and unit["format"] == "static"
        and unit["completeness"] == "full"
        and unit["checks"]["rights"] == "documented"
        and not version.get("others")
        and unit.get("vision")
        and "offer_type" in unit["vision"]["axes"],
        "Select a complete current still with an offer reading.",
    )
    (part,) = version["parts"]
    raw = verified(store.media, part)
    _mime(raw, unit["parts"][0])
    inv = inventory(unit, raw)
    check(inv["media"] == "inspected", "Review the current picture first.")
    code = digest(
        [str(root), revision, record, brand, tax, inv["code"], part["sha256"]]
    )
    check(
        expected is None or code == expected, "The current reading or source changed."
    )
    ad = next(a for a in parsed.ads if a["ad"] == base)
    row = ad["versions"][-1]["labels"]["offer_type"]
    check(
        store.load().records.get(base) == record
        and verified(store.media, part) == raw
        and tuple(load_workspace(root)[:2]) == (brand, tax),
        "Recheck the updated evidence.",
    )
    return dict(
        network=False,
        saved=False,
        approval=False,
        revision=revision,
        code=code,
        creative_offer=row["creative_offer"],
        commercially_supported=row["commercially_supported"],
        needs_evidence=row.get("needs_evidence", False),
        offer_status=row["offer_status"],
        reason=row.get("why"),
    )


def register(actions):
    e = actions.add_parser(
        "evidence",
        description="Read current, scoped observations and exclusions offline",
    )
    e.add_argument("--location")
    e.add_argument("--objective", choices=learning.OBJECTIVES)
    e.add_argument("--metric", choices=sorted(KPI))
    e.add_argument("--as-of")
    e.add_argument("--assignment", "--assignment-id")
    e.add_argument("--brief-id")
    e.add_argument("--revision")
    e.add_argument(
        "--purpose", choices=("draft", "review", "history", "blind"), default="draft"
    )
    for d in _DIMENSIONS:
        e.add_argument("--" + d.replace("_", "-"))
    l = actions.add_parser(
        "link-evidence", description="Preview or confirm one result-to-assignment link"
    )
    l.add_argument("--brief-id", required=True)
    l.add_argument("--assignment", "--assignment-id", required=True)
    l.add_argument("--metric", choices=COSTS, required=True)
    l.add_argument("--confirm", metavar="CODE")
    f = actions.add_parser(
        "review-offer",
        description="Check offer terms on a current still without relabeling",
    )
    f.add_argument("--revision", required=True)
    f.add_argument("--expected")


def run(args):
    check(
        args.workspace and not args.brand and not args.taxonomy,
        "Use --workspace DIR by itself.",
    )
    if args.action == "link-evidence":
        return link(
            args.workspace,
            args.brief_id,
            args.assignment,
            args.metric,
            confirm=args.confirm,
        )
    if args.action == "review-offer":
        return review_offer(args.workspace, args.revision, expected=args.expected)
    check(args.action == "evidence", "Select an evidence command.")
    return resolve_context(
        args.workspace,
        location=args.location,
        objective=args.objective,
        metric=args.metric,
        as_of=args.as_of,
        assignment=args.assignment,
        brief_id=args.brief_id,
        revision=args.revision,
        purpose=args.purpose,
        **{k: getattr(args, k) for k in _DIMENSIONS if getattr(args, k) is not None},
    )


def selected_context(session, unit, source, fmt, metric, blocked):
    """Reuse the active learning selection and the same eligibility function."""
    if session.assignment is not None:
        validate(session.assignment, SLUG)
    root = _directory(session.files.root.parent)
    revision = source
    if source and re.fullmatch(r"ad-[0-9]{3,}", source):
        revision += "-v1"
    scope = dict(
        workspace=session.brand["workspace_id"],
        location=unit["location_id"],
        objective=unit["intent"]["objective"],
        metric=metric,
        as_of=session.day,
        need=unit["intent"]["need"],
        placement=unit["placement"],
        format=fmt or unit.get("format"),
        revision=revision,
        assignment=session.assignment,
        brief_id=None,
        purpose="draft",
        group=session.delivery_group,
    )
    return _project(
        root,
        session.brand,
        session.tax,
        scope,
        session.files,
        session.choice,
        bool(blocked),
    )
