"""Offline comparison of normalized observations against a frozen reference set."""

import json
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path

from .contracts import SLUG, DIGEST, read, schemas, vocab
from .review import check, policy, ts, validate, verify_unit
from .vision_audit import audit_unit

SPLITS = ("development", "calibration", "test")
ABSTAIN = {"unclear", "inapplicable"}
MISSING, MALFORMED = "<missing>", "<malformed>"
WITHHELD = "<withheld>"  # The model said it, but the kit wouldn't use it.
FAILURES = {MISSING, MALFORMED}


def digest(value):
    data = json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
        ensure_ascii=False,
    )
    return sha256(data.encode()).hexdigest()


def _input(unit):
    return {k: v for k, v in unit.items() if k not in ("vision", "vectors")}


def validate_plan(plan, batch, brand, taxonomy):
    """Validate blind inputs only. Never open labels or inspect model answers."""
    policy(brand)
    validate(batch, schemas(brand, taxonomy)["batch"])
    check(plan["split"] in SPLITS, "Invalid benchmark split")
    check(plan.get("comparison", "model") in ("model", "prompt"), "Invalid comparison")
    units = {u["revision_id"]: u for u in batch["units"]}
    check(len(units) == len(batch["units"]), "Repeated input revision")
    assigned, links, selected = {}, {}, {}
    for case in plan["cases"]:
        revision, family, split = case["revision_id"], case["family"], case["split"]
        validate(family, SLUG)
        check(
            split in SPLITS and revision in units and revision not in assigned,
            "Assign each input revision to exactly one family and split",
        )
        assigned[revision] = family
        unit = units[revision]
        verify_unit(unit, ts(batch["as_of"]))
        check(unit["vision"] is None, "Start with a blind, untagged input batch")
        keys = [
            ("family", family),
            ("revision", revision),
            ("concept", unit["concept_id"]),
            ("execution", unit["execution_id"]),
        ]
        if unit["parent_revision_id"]:
            keys.append(("revision", unit["parent_revision_id"]))
        for part in unit["parts"]:
            check(part["sha256"], "Each benchmark part requires a byte digest")
            keys.extend([("asset", part["asset_id"]), ("bytes", part["sha256"])])
        for key in keys:
            check(
                links.setdefault(key, (family, split)) == (family, split),
                "Family leakage or related inputs assigned to separate families",
            )
        if split == plan["split"]:
            selected[revision] = unit
    check(selected and assigned.keys() == units.keys(), "Incomplete or empty split")
    return selected


def _geometry(units):
    """Normalized union area for annotated stills. Unknown coverage stays missing."""
    values = []
    stills = 0
    for unit in units.values():
        for part in unit["parts"]:
            if part["media"] != "image":
                continue
            stills += 1
            regions = [
                r for r in part["regions"] if r["kind"] in ("copy", "cta", "subtitle")
            ]
            if not regions or any(
                r["source"] not in ("human", "layer") for r in regions
            ):
                continue
            boxes = [r["box"] for r in regions]
            edges = sorted({x for l, _, r, _ in boxes for x in (l, r)})
            area = 0
            for x, y in zip(edges, edges[1:]):
                bottom = 0
                for t, b in sorted((t, b) for l, t, r, b in boxes if l <= x < r):
                    area += (y - x) * max(0, b - max(t, bottom))
                    bottom = max(bottom, b)
            values.append(area)
    return dict(
        image_parts=stills,
        measured=len(values),
        missing=stills - len(values),
        mean_area_fraction=sum(values) / len(values) if values else None,
    )


def validate_criteria(config, brand, taxonomy):
    check(
        isinstance(config, dict)
        and set(config) == {"fields", "gates"}
        and isinstance(config["fields"], dict)
        and isinstance(config["gates"], dict),
        "Expected benchmark fields and gates",
    )
    allowed = {
        f"{g}.{k}": v
        for g, fields in vocab(brand, taxonomy).items()
        for k, v in fields.items()
    }
    judged = {}
    for field, spec in config["fields"].items():
        check(
            isinstance(spec, dict) and set(spec) == {"kind", "goal"},
            "Each criterion needs a kind and a goal",
        )
        kind = spec["kind"]
        check(
            isinstance(spec["goal"], str) and spec["goal"].strip(),
            "Missing decision goal",
        )
        if kind == "measured":
            check(field == "geometry.text_area", "Unsupported measurement")
        else:
            check(
                kind in ("descriptive", "judged") and field in allowed,
                "Invalid criterion or vocabulary field",
            )
            if kind == "judged":
                judged[field] = allowed[field]
    gates = config["gates"]
    check(
        judged
        and set(gates)
        == {
            "min_families",
            "coverage",
            "supported_accuracy",
            "stability",
            "justified_abstention",
            "correct_skip",
        },
        "Declare judged fields and all benchmark gates",
    )
    for name, target in gates.items():
        if name == "min_families":
            check(type(target) is int and target > 0, "Invalid family minimum")
        else:
            check(
                type(target) in (float, int) and 0 <= target <= 1, "Invalid rate target"
            )
    return judged


def _key(row):
    return (
        row["revision_id"],
        row["field"],
        row.get("part"),
        row.get("start_ms"),
        row.get("end_ms"),
    )


def _references(rows, units, fields):
    expected = {}
    for rev, unit in units.items():
        for field in fields:
            if field.startswith("axes."):
                expected[rev, field, None] = None
            else:
                for part in unit["parts"]:
                    expected[rev, field, part["part"]] = part["duration_ms"]
    labels, intervals = {}, defaultdict(list)
    for row in rows:
        key = _key(row)
        rev, field, part, start, end = key
        check(part is None or type(part) is int, "Invalid reference part")
        check(
            key[:3] in expected and key not in labels,
            "Unexpected or duplicate reference",
        )
        duration = expected[key[:3]]
        if duration is None:
            check(start is end is None, "Unexpected reference timing")
        else:
            check(
                type(start) is type(end) is int and 0 <= start < end <= duration,
                "Expected an exact reference interval",
            )
        intervals[key[:3]].append((start, end))
        state = row["state"]
        if state == "answerable":
            check(
                row["value"] in fields[field] and row["value"] not in ABSTAIN,
                "Reference value outside vocabulary",
            )
            labels[key] = row["value"]
        else:
            check(
                state in ("unknown", "inapplicable") and row.get("value") is None,
                "Invalid reference state",
            )
            labels[key] = "unclear" if state == "unknown" else state
    check(
        intervals.keys() == expected.keys(),
        "Supply labels for all selected units, parts and judged fields",
    )
    for spans in intervals.values():
        spans.sort()
        check(
            all(a[1] <= b[0] for a, b in zip(spans, spans[1:])),
            "Overlapping reference intervals",
        )
    return labels


def _recipe(recipe, mode):
    for key in ("provider", "model_ref", "prompt_version"):
        validate(recipe[key], SLUG)
    validate(recipe["prompt_digest"], DIGEST)
    check(
        recipe["source"] in ("model", "human", "synthetic")
        and isinstance(recipe["settings"], dict),
        "Invalid observation recipe",
    )
    validate(
        recipe["locale"],
        {"type": "string", "pattern": "^[a-z]{2,3}(-[A-Za-z0-9]{2,8})*$"},
    )
    model = (recipe["provider"], recipe["model_ref"], recipe.get("requested_model"))
    prompt = (recipe["prompt_version"], recipe["prompt_digest"])
    fixed, changing = (prompt, model[:2]) if mode == "model" else (model, prompt[1])
    controls = (recipe["locale"], recipe["source"], recipe["settings"], fixed)
    return digest(controls), changing


def _load_run(path, schema, frozen, selected, recipe, timestamps):
    """Keep failed attempts in the denominator. Reject different experiments."""
    result = {}
    try:
        run = read(path)
        validate({**run, "units": frozen["units"][:1]}, schema["batch"])
        check(isinstance(run["units"], list), "Missing run units")
        now = ts(run["as_of"])
    except FileNotFoundError:
        return {}
    except (TypeError, ValueError, KeyError, OverflowError):
        return dict.fromkeys(selected, MALFORMED)
    allowed = {u["revision_id"] for u in frozen["units"]}
    seen = set()
    for unit in run["units"]:
        check(
            isinstance(unit, dict) and unit.get("revision_id") in allowed,
            "Cannot bind run output to a frozen revision",
        )
        rev = unit["revision_id"]
        check(rev not in seen, "Duplicate run revision")
        seen.add(rev)
        if rev not in selected:
            continue
        check(
            digest(_input(unit)) == digest(_input(selected[rev])),
            "Benchmark input changed",
        )
        vision = unit.get("vision")
        if vision is None:
            continue
        if isinstance(vision, dict):
            for k in ("model_ref", "prompt_version", "locale", "source"):
                check(
                    k not in vision or vision[k] == recipe[k],
                    "Observation recipe changed",
                )
        try:
            validate({**run, "units": [unit]}, schema["batch"])
            verify_unit(unit, now)
            instant = ts(vision["observed_at"])
        except (TypeError, ValueError, KeyError, OverflowError):
            result[rev] = MALFORMED
            continue
        check(instant not in timestamps[rev], "Repeated observation time on one input")
        timestamps[rev].add(instant)
        result[rev] = vision
    return result


def _prediction(run, key):
    rev, field, part, start, end = key
    vision = run.get(rev, MISSING)
    if not isinstance(vision, dict):
        return vision
    name = field.split(".", 1)[1]
    if part is None:
        return vision["axes"][name]["value"]
    for seg in vision["segments"]:
        if (seg["part"], seg["start_ms"], seg["end_ms"]) == (part, start, end):
            return seg["tags"][name]["value"]
    return MISSING


def _usable(run, units, floor, predictions):
    """The same answers, without those that the rest of the kit would hold back."""
    accepted = {}
    for rev, vision in run.items():
        if isinstance(vision, dict):
            audit = audit_unit({**units[rev], "vision": vision}, floor)
            accepted[rev, None, None, None] = audit["eligible_axes"]
            for seg in audit["segments"]:
                place = rev, seg["part"], seg["start_ms"], seg["end_ms"]
                accepted[place] = seg["eligible_tags"]
    found = {}
    for key, value in predictions.items():
        rev, field, *place = key
        fine = field.split(".", 1)[1] in accepted.get((rev, *place), {})
        found[key] = value if fine or value in ABSTAIN | FAILURES else WITHHELD
    return found


def _rate(n, d):
    return n / d if d else None


def _trial(labels, predictions, usable, reviews):
    confusion = defaultdict(Counter)
    counts = Counter(predictions.values())
    answered = correct = answerable = supported = abstained = justified = 0
    unknown = skips = inapplicable = unchecked = unverified = 0
    accepted = right = 0
    for key, expected in labels.items():
        actual = predictions[key]
        confusion[expected][actual] += 1
        if expected == "inapplicable":
            inapplicable += 1
            skips += actual == expected
        elif expected == "unclear":
            unknown += 1
            if actual == expected:
                abstained += 1
                justified += reviews.get(key) is True
                unverified += key not in reviews
        else:
            answerable += 1
            answered += actual not in ABSTAIN | FAILURES
            correct += actual == expected
            accepted += usable[key] not in ABSTAIN | FAILURES | {WITHHELD}
            if usable[key] == expected:
                right += 1
                supported += reviews.get(key) is True
                unchecked += key not in reviews
    return dict(
        missing=counts[MISSING],
        malformed=counts[MALFORMED],
        unclear=counts["unclear"],
        inapplicable=counts["inapplicable"],
        answerable=answerable,
        answered=answered,
        matching=correct,
        coverage=_rate(answered, answerable),
        accuracy=_rate(correct, answered),
        solved=_rate(correct, answerable),
        usable=accepted,
        usable_coverage=_rate(accepted, answerable),
        usable_accuracy=_rate(right, accepted),
        unchecked_matches=unchecked,
        supported=supported,
        supported_accuracy=None if unchecked else _rate(supported, accepted),
        unknown_cases=unknown,
        abstention=_rate(abstained, unknown),
        unchecked_reasons=unverified,
        justified_abstention=None if unverified else _rate(justified, unknown),
        inapplicable_cases=inapplicable,
        correct_skip=_rate(skips, inapplicable),
        confusion=dict(confusion),
    )


def _score(labels, runs, reviews, families, gates, units, floor):
    predictions = [{key: _prediction(run, key) for key in labels} for run in runs]
    usable = [_usable(run, units, floor, p) for run, p in zip(runs, predictions)]
    trials = [_trial(labels, *row) for row in zip(predictions, usable, reviews)]
    stable = changed = steady = 0
    for key in labels:
        decisions = {p[key] for p in predictions}
        if not decisions & FAILURES:
            stable += len(decisions) == 1
            changed += len(decisions) > 1
            steady += len({p[key] for p in usable} | decisions) == 1
    size = len(labels)
    family_count = len({families[k[0]] for k in labels})
    rates = dict(
        stability=stable / size,
        usable_stability=steady / size,
        disagreement=changed / size,
    )
    checks = {}
    for metric, target in gates.items():
        if metric == "min_families":
            checks[metric] = "met" if family_count >= target else "pending"
            continue
        # An answer that the kit holds back covers nothing.
        name = "usable_coverage" if metric == "coverage" else metric
        values = [rates[name]] if name in rates else [t[name] for t in trials]
        checks[metric] = (
            "below"
            if any(v is not None and v < target for v in values)
            else "pending"
            if None in values
            else "met"
        )
    return dict(
        cases=size,
        families=family_count,
        stable=stable,
        changed=changed,
        incomplete=size - stable - changed,
        **rates,
        gates=checks,
        runs=trials,
    )


def _reviews(path, runs, labels):
    by_run = [{}, {}, {}]
    if path is not None:
        for row in read(path):
            key, trial = _key(row), row["trial"]
            check(
                type(trial) is int and 1 <= trial <= 3 and key in labels,
                "Invalid evidence review target",
            )
            vision = runs[trial - 1].get(key[0])
            check(
                isinstance(vision, dict) and digest(vision) == row["vision_digest"],
                "Evidence review does not match observation",
            )
            check(
                key not in by_run[trial - 1] and type(row["supported"]) is bool,
                "Duplicate or invalid evidence decision",
            )
            by_run[trial - 1][key] = row["supported"]
    return by_run


def benchmark(path: Path) -> dict:
    """Score a local manifest. No media, credentials or network are required."""
    path = Path(path)
    plan = read(path)
    base = path.parent
    batch, brand, taxonomy, criteria, rows = (
        read(base / plan[k])
        for k in ("batch", "brand", "taxonomy", "criteria", "labels")
    )
    units = validate_plan(plan, batch, brand, taxonomy)
    schema = schemas(brand, taxonomy)
    mode = plan.get("comparison", "model")
    labels = _references(rows, units, validate_criteria(criteria, brand, taxonomy))
    families = {c["revision_id"]: c["family"] for c in plan["cases"]}
    slices = defaultdict(dict)
    for key, value in labels.items():
        slices[key[1], units[key[0]]["format"]][key] = value
    common = dict(
        batch=digest(batch),
        policy=digest(brand),
        taxonomy=digest(taxonomy),
        schema=digest(schema["vision"]),
        criteria=digest(criteria),
        labels=digest(rows),
        cases=digest(plan["cases"]),
    )
    measured = {}
    if "geometry.text_area" in criteria["fields"]:
        measured["geometry.text_area"] = _geometry(units)
    methods, candidates, shared = {}, set(), set()
    check(isinstance(plan["methods"], dict), "Expected named benchmark methods")
    for name, method in plan["methods"].items():
        validate(name, SLUG)
        recipe = method["recipe"]
        controls, candidate = _recipe(recipe, mode)
        shared.add(controls)
        check(
            len(shared) == 1, "Candidates must share the declared comparison controls"
        )
        recipe_hash = digest(
            dict(
                recipe=recipe,
                schema=common["schema"],
                policy=common["policy"],
                taxonomy=common["taxonomy"],
            )
        )
        check(candidate not in candidates, "Repeated benchmark candidate")
        candidates.add(candidate)
        paths = method["runs"]
        check(
            isinstance(paths, list)
            and len(paths) == 3
            and all(isinstance(p, str) and p for p in paths)
            and len({(base / p).resolve() for p in paths}) == 3,
            "Supply exactly three separate run files per method",
        )
        times = defaultdict(set)
        runs = [_load_run(base / p, schema, batch, units, recipe, times) for p in paths]
        reviews = _reviews(
            base / method["reviews"] if "reviews" in method else None, runs, labels
        )
        fields = defaultdict(dict)
        for (field, fmt), group in slices.items():
            fields[field][fmt] = _score(
                group,
                runs,
                reviews,
                families,
                criteria["gates"],
                units,
                brand["policy"]["minimum_confidence"],
            )
        cost = method.get("cost")
        if cost is not None:
            validate(
                cost,
                {
                    "type": "object",
                    "required": ["currency", "total"],
                    "additionalProperties": False,
                    "properties": {
                        "currency": {"type": "string", "pattern": "^[A-Z]{3}$"},
                        "total": {"type": "number", "minimum": 0},
                    },
                },
            )
            digest(cost)
        methods[name] = dict(
            recipe_digest=recipe_hash,
            source=recipe["source"],
            cost=cost,
            fields=dict(fields),
        )
    check(methods, "No benchmark candidates")
    return dict(
        scope="Offline point estimates only. Synthetic observations demonstrate scoring. Human review required.",
        split=plan["split"],
        comparison=mode,
        units=len(units),
        digests=common,
        criteria=criteria,
        measured=measured,
        methods=methods,
    )
