"""Screen candidate pair thresholds on separate, source-disjoint splits."""

from collections import defaultdict

from .benchmark import digest
from .contracts import NUM, SLUG, arr, enum, mapping, nullable, obj
from .review import (
    candidate,
    check,
    clean,
    compare,
    cosine,
    validate,
    validate_inventory,
)

VIEWS = ("visual", "message", "joint")
HASH = "hash_distance"
CHANNELS = (*VIEWS, HASH)
SPLITS = ("development", "test")
POSITIVE = {"type": "integer", "minimum": 1, "maximum": 1_000_000}
REFERENCE = obj(
    workspace_id=SLUG,
    rubric_version=SLUG,
    synthetic={"type": "boolean"},
    criteria=obj(
        min_pairs_per_class=POSITIVE,
        min_families_per_class=POSITIVE,
        min_class_coverage=NUM,
        min_precision=NUM,
        min_recall=NUM,
        max_false_positive_rate=NUM,
        false_alarm_cost=POSITIVE,
        miss_cost=POSITIVE,
    ),
    grid=obj(
        **{k: arr(NUM, 1, 101, True) for k in VIEWS},
        hash_distance=arr(
            {"type": "integer", "minimum": 0, "maximum": 64}, 1, 65, True
        ),
    ),
    families=mapping(SLUG),
    pairs=arr(
        obj(
            left=SLUG,
            right=SLUG,
            split=enum(SPLITS),
            labels=obj(**{k: nullable({"type": "boolean"}) for k in CHANNELS}),
        ),
        2,
        10000,
    ),
)


def _families(units, declared):
    """Link source reuse transitively, including through unlabelled units."""
    edges = defaultdict(set)
    for unit in units:
        key = unit["revision_id"]
        node = ("revision", key)
        related = [
            ("concept", unit["concept_id"]),
            ("execution", unit["execution_id"]),
            (
                "copy",
                tuple(clean(unit["copy"][k]) for k in ("headline", "primary", "cta")),
            ),
            ("revision", unit["parent_revision_id"]),
            ("family", declared.get(key)),
        ]
        for part in unit["parts"]:
            related.extend([("asset", part["asset_id"]), ("bytes", part["sha256"])])
        for other in related:
            if other[1]:
                edges[node].add(other)
                edges[other].add(node)
    owners = {}
    for start in edges:
        if start in owners:
            continue
        stack = [start]
        while stack:
            node = stack.pop()
            if node not in owners:
                owners[node] = start
                stack.extend(edges[node])
    return {u["revision_id"]: owners["revision", u["revision_id"]] for u in units}


def _pairs(brand, batch, units, ready, labels):
    by_id = {u["revision_id"]: u for u in units}
    families = _families(units, labels["families"])
    owners, spaces, seen, used = {}, {}, set(), set()
    samples = {split: [] for split in SPLITS}
    for pair in labels["pairs"]:
        left, right, split = pair["left"], pair["right"], pair["split"]
        keys = frozenset((left, right))
        check(
            len(keys) == 2 and keys <= by_id.keys() and keys not in seen,
            "Each pair needs two known revisions. Repeated or reversed pairs are invalid.",
        )
        seen.add(keys)
        used.update(keys)
        a, b = by_id[left], by_id[right]
        check(
            candidate(a, b, batch, brand, ready)
            and candidate(b, a, batch, brand, ready),
            "Pair outside current comparison scope. Check market, overlaps, status and inventory.",
        )
        groups = {families[left], families[right]}
        for owner in groups:
            check(
                owners.setdefault(owner, split) == split, "Source family crosses splits"
            )
        for u in (a, b):
            check(
                u["completeness"] == "full" and all(p["sha256"] for p in u["parts"]),
                "Use complete revisions with file identities",
            )
            for view, vector in u["vectors"].items():
                if vector:
                    recipe = vector["space"], len(vector["values"])
                    check(
                        spaces.setdefault(view, recipe) == recipe,
                        "Use one vector space and dimension per view across both splits",
                    )
        # Review rounds scores for display. Fit on the underlying cosine instead.
        scores = {k: cosine(a["vectors"][k], b["vectors"][k]) for k in VIEWS}
        scores[HASH] = compare(a, b, brand["policy"])["min_dhash_distance"]
        samples[split].append((pair, scores, groups))
    check(
        used == labels["families"].keys(),
        "Declare a family for each paired revision only",
    )
    check(all(samples.values()), "Supply a development split and a separate test split")
    return samples, spaces


def _ratio(n, d):
    return n / d if d else None


def _metrics(samples, channel, threshold, criteria, *, examples=False):
    total = [0, 0]
    scored = [0, 0]
    families = [set(), set()]
    errors = []
    tp = fp = 0
    for pair, scores, groups in samples:
        label = pair["labels"][channel]
        if label is None:
            continue
        total[label] += 1
        value = scores[channel]
        if value is None:
            reason = "missing_score"
        else:
            scored[label] += 1
            families[label].update(groups)
            predicted = value <= threshold if channel == HASH else value >= threshold
            tp += int(predicted and label)
            fp += int(predicted and not label)
            if predicted == label:
                continue
            reason = "miss" if label else "false_alarm"
        if examples:
            errors.append(
                dict(
                    left=pair["left"],
                    right=pair["right"],
                    reason=reason,
                    score=value,
                    expected_match=label,
                )
            )

    tn, fn = scored[0] - fp, scored[1] - tp
    stats = dict(
        threshold=threshold,
        true_positive=tp,
        true_negative=tn,
        false_positive=fp,
        false_negative=fn,
        precision=_ratio(tp, tp + fp),
        recall=_ratio(tp, total[1]),
        false_positive_rate=_ratio(fp, scored[0]),
        cost=fp * criteria["false_alarm_cost"]
        + (total[1] - tp) * criteria["miss_cost"],
        unlabelled=len(samples) - sum(total),
    )
    reasons = []
    for i, category in enumerate(("negative", "positive")):
        coverage = _ratio(scored[i], total[i])
        stats[category] = dict(
            labelled=total[i],
            scored=scored[i],
            families=len(families[i]),
            coverage=coverage,
        )
        if scored[i] < criteria["min_pairs_per_class"]:
            reasons.append(category + "_support")
        if len(families[i]) < criteria["min_families_per_class"]:
            reasons.append(category + "_families")
        if coverage is None or coverage < criteria["min_class_coverage"]:
            reasons.append(category + "_coverage")
    for metric in ("precision", "recall"):
        if stats[metric] is None or stats[metric] < criteria["min_" + metric]:
            reasons.append(metric)
    rate = stats["false_positive_rate"]
    if rate is None or rate > criteria["max_false_positive_rate"]:
        reasons.append("false_positive_rate")
    stats["failed_checks"] = reasons
    if examples:
        stats["review_pairs"] = errors
    return stats


def _fit(channel, grid, samples, criteria, baseline):
    # Never use the test split to shortlist, rank, adjust, or rescue a threshold.
    dev = samples["development"]
    rows = [_metrics(dev, channel, value, criteria) for value in sorted(grid)]
    result = dict(
        comparison="<=" if channel == HASH else ">=",
        current_development=_metrics(dev, channel, baseline, criteria, examples=True),
        development_grid=rows,
        candidate=None,
        status="abstain",
    )
    eligible = [row for row in rows if not row["failed_checks"]]
    if not eligible:
        result["reason"] = "no_development_threshold_passed"
        return result
    best = min(
        eligible,
        key=lambda r: (
            r["cost"],
            -r["precision"],
            -r["recall"],
            r["threshold"] if channel == HASH else -r["threshold"],
        ),
    )
    threshold = best["threshold"]
    test = samples["test"]
    held_out = _metrics(test, channel, threshold, criteria, examples=True)
    result.update(
        candidate=threshold,
        development=_metrics(dev, channel, threshold, criteria, examples=True),
        test=held_out,
        current_test=_metrics(test, channel, baseline, criteria, examples=True),
    )
    if held_out["failed_checks"]:
        result["reason"] = "test_checks_failed"
    else:
        result["status"] = "review"
    return result


def calibrate(brand, tax, batch, labels):
    """Assess independent advisory screens without changing a review policy."""
    _, units, ready = validate_inventory(brand, tax, batch)
    validate(labels, REFERENCE)
    check(
        labels["workspace_id"] == batch["workspace_id"], "Wrong calibration workspace"
    )
    samples, spaces = _pairs(brand, batch, units, ready, labels)
    policy = brand["policy"]
    for view, (space, _) in spaces.items():
        check(
            policy.get("similarity_spaces", {}).get(view, space) == space,
            "The calibration space differs from the selected policy. Use a separate evaluation policy.",
        )
    current = {**policy["similarity_candidates"], HASH: policy[HASH]}
    synthetic = (
        labels["synthetic"]
        or batch["workspace_id"] == "demo"
        or any((u["vision"] or {}).get("source") == "synthetic" for u in units)
    )
    results = {}
    for channel in CHANNELS:
        result = _fit(
            channel,
            labels["grid"][channel],
            samples,
            labels["criteria"],
            current[channel],
        )
        if channel in spaces:
            result["space"], result["dimensions"] = spaces[channel]
        if synthetic and result["status"] == "review":
            result["status"] = "example_only"
        results[channel] = result
    return dict(
        synthetic=synthetic,
        policy_changed=False,
        network=False,
        workspace_id=batch["workspace_id"],
        as_of=batch["as_of"],
        rubric_version=labels["rubric_version"],
        criteria=labels["criteria"],
        input_digest=digest([brand, tax, batch, labels]),
        pair_counts={key: len(rows) for key, rows in samples.items()},
        channels=results,
    )
