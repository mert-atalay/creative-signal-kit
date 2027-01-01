"""Stage approved, bounded material locally. Never upload, initialize cloud or sign in."""

import argparse
import csv
import io
import os
from pathlib import Path
from types import SimpleNamespace
from src.creative_signal import adviser, creative_pair, studio_read, studio_cloud
from src.creative_signal.folder_compare import _rows
from src.creative_signal.operations import digest, handle, ordinary, require, decode
from .app import PAIR, WORKSPACE
from .store import MIB, encoded


def bootstrap(
    workspace,
    project,
    identity,
    limit,
    *,
    expires=None,
    metering="ceiling",
    advice=None,
):
    selection = studio_read.settings(workspace)
    config = encoded(
        {name: decode((workspace / name).read_bytes()) for name in WORKSPACE}
    )
    require(len(config) <= MIB, "Workspace settings exceed the hosting limit.")
    profile = studio_cloud.profile(
        SimpleNamespace(
            project=project,
            service_account=identity,
            configuration="managed",
            dataset=None,
            warehouse_configuration=None,
            limit_usd=limit,
            metering=metering,
            expires=expires,
            adviser=None if advice is None else adviser.setting(advice),
        ),
        selection["workspace"],
    )
    profile["workspace_digest"] = digest(config)
    return {
        "workspace.json": config,
        "account.json": encoded(dict(profile=profile, jobs={}, closed=False)),
    }


def pair(
    folder,
    left,
    right,
    intent,
    binding,
    judge=False,
    *,
    evidence_first=False,
    compact_reader=False,
    advice=None,
):
    handle(intent)
    studio_cloud.reader_for(
        dict(
            advanced=True, evidence_first=evidence_first, compact_reader=compact_reader
        ),
        "reading",
    )
    _, parts = creative_pair.source(folder, left, right, True)
    rows, _ = _rows(folder)
    require(
        len(rows) == 2 and {x["file"] for _, x in rows} == {left, right},
        "Prepare exactly two PNGs and two rows.",
    )
    lookup = {r["file"]: r for _, r in rows}
    data = {}
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["file", "headline", "primary", "button", "permission"])
    for dest, src, ad in zip(
        ("left.png", "right.png"), (left, right), parts, strict=True
    ):
        original = folder / src
        require(
            ordinary(original) and original.stat().st_size <= PAIR[dest],
            "Choose a small, ordinary PNG.",
        )
        data[dest] = original.read_bytes()
        require(digest(data[dest]) == ad["parts"][0]["sha256"], "Source changed.")
        rec = lookup[src]
        writer.writerow([dest, rec["headline"], rec["primary"], rec["button"], "yes"])
    data["copy.csv"] = output.getvalue().encode()
    require(len(data["copy.csv"]) <= PAIR["copy.csv"], "Shorten the supplied text.")
    files = {"pairs/" + intent + "/" + name: value for name, value in data.items()}
    files["grants/" + intent + ".json"] = encoded(
        dict(
            intent=intent,
            approved_us=True,
            profile=binding,
            judge=judge,
            evidence_first=evidence_first,
            compact_reader=compact_reader,
            files={k: digest(v) for k, v in data.items()},
            # Left out unless it was decided, so an older grant reads exactly as before.
            **({} if advice is None else {"advice": permission(advice)}),
        )
    )
    return files


def permission(advice):
    """The grant names the adviser and the most that its step may cost for this pair."""
    setting = adviser.setting(advice)
    most = round(adviser.maximum_usd() * 1e6) if advice == adviser.HERMES else 0
    return dict(
        version=setting["version"], adviser=setting["choice"], maximum_microusd=most
    )


def setup(binding, build):
    """The adviser default that a running bucket was set up with. None for an older one."""
    for advice in (None, *adviser.CHOICES):
        files = build(advice)
        if digest(decode(files["account.json"])["profile"]) == binding:
            return advice
    raise ValueError(
        "These settings don’t match that profile digest. Use the values from its first setup."
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("workspace", type=Path)
    p.add_argument("folder", type=Path)
    for key in ("left", "right", "intent", "project", "service-account", "limit-usd"):
        p.add_argument("--" + key, required=True)
    p.add_argument("--output", required=True, type=Path)
    p.add_argument("--expires")
    p.add_argument("--metering", choices=["ceiling", "verified"], default="ceiling")
    p.add_argument("--evidence-first", action="store_true")
    p.add_argument("--compact-reader", action="store_true")
    p.add_argument("--judge", action="store_true")
    p.add_argument(
        "--adviser",
        choices=adviser.CHOICES,
        help="hermes suggests a next test after the main review (default for a new bucket). none for the main review only.",
    )
    p.add_argument(
        "--existing",
        metavar="PROFILE_DIGEST",
        help="Add a pair to a bucket that already runs. Stages only the pair and its grant.",
    )
    p.add_argument("--approved-us-processing", action="store_true", required=True)
    a = p.parse_args()
    os.umask(0o077)

    def build(advice):
        return bootstrap(
            a.workspace.resolve(),
            a.project,
            a.service_account,
            a.limit_usd,
            expires=a.expires,
            metering=a.metering,
            advice=advice,
        )

    if a.existing:
        # The pair follows what the bucket was set up with, unless it is told otherwise.
        advice, binding, files = setup(a.existing, build), a.existing, {}
    else:
        advice = a.adviser or adviser.HERMES
        files = build(advice)
        binding = digest(decode(files["account.json"])["profile"])
    advice = a.adviser or advice
    files.update(
        pair(
            a.folder.resolve(),
            a.left,
            a.right,
            a.intent,
            binding,
            a.judge,
            evidence_first=a.evidence_first,
            compact_reader=a.compact_reader,
            advice=advice,
        )
    )
    a.output.mkdir(mode=0o700)
    for name, raw in files.items():
        path = a.output / name
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with path.open("xb") as f:
            f.write(raw)
    print("Profile digest", binding)
    if advice == adviser.HERMES:
        print(
            "Advice: Hermes, after the main review is saved. Up to USD "
            f"{adviser.maximum_usd():.2f} more for this pair. It needs the image with Hermes."
        )
    else:
        print("Advice: none. Main review only.")
    print("Private files staged locally. Never replace an existing account.json.")


if __name__ == "__main__":
    main()
