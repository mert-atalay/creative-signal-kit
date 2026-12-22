"""Check repeat observations on identical inputs. No external calls."""

import json
from .review import check, ts, validate_inventory


def compare_trials(brand, tax, batches, revision):
    check(len(batches) == 3, "Supply exactly three independently observed batches")
    records = []
    keys = set()
    times = set()
    for batch in batches:
        _, units, _ = validate_inventory(brand, tax, batch)
        u = next((x for x in units if x["revision_id"] == revision), None)
        check(
            u and u["vision"] and all(p["sha256"] for p in u["parts"]),
            "Missing tagged revision or identity",
        )
        obs = u["vision"]
        keys.add(
            json.dumps(
                {k: v for k, v in u.items() if k not in {"vision", "vectors"}}
                | {
                    "recipe": [
                        obs[k]
                        for k in (
                            "taxonomy_version",
                            "model_ref",
                            "source",
                            "prompt_version",
                            "locale",
                        )
                    ]
                },
                sort_keys=True,
            )
        )
        times.add(ts(obs["observed_at"]))
        fields = {("unit", k): v["value"] for k, v in obs["axes"].items()}
        for s in obs["segments"]:
            locator = (s["part"], s["start_ms"], s["end_ms"])
            fields.update({(str(locator), k): v["value"] for k, v in s["tags"].items()})
        records.append(fields)
    check(len(keys) == 1, "Revision, input or declared recipe differs between trials")
    check(len(times) == 3, "Trials must have distinct observation times")
    matched = {}
    locations = set().union(*records)
    for key in sorted(locations):
        values = [r.get(key) for r in records]
        name = key[1]
        info = matched.setdefault(
            name, dict(units=0, same=0, same_and_clear=0, unaligned=0)
        )
        info["units"] += 1
        if None in values:
            info["unaligned"] += 1
        elif len(set(values)) == 1:
            info["same"] += 1
            if values[0] not in ("inapplicable", "unclear"):
                info["same_and_clear"] += 1
    return {
        "revision_id": revision,
        "trials": 3,
        "meaning": "Agreement at exact segment boundaries only. Review timing changes manually. Repeatability does not measure correctness.",
        "fields": matched,
    }
