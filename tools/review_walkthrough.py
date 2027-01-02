"""A local tour using only bundled, checksum-bound fictional pictures and readings."""

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def demo(target):
    import kit
    from src.creative_signal.onboard import onboard
    from src.creative_signal.operations import output, encode, require
    from src.creative_signal.pages import typed
    from src.creative_signal.workspace import load_workspace

    root = Path(target).absolute()
    root.mkdir(mode=0o700, parents=True, exist_ok=False)
    answers = json.loads((ROOT / "examples/onboarding.json").read_bytes())
    answers.update(
        workspace_id="trail-sample",
        brand_name="Trail sample",
        host="trail.example",
        mark="sample-mark",
        voice=["Be concrete."],
        allowed_ctas=["Meet the flask"],
        needs={"carry": "What stays dry in my pack?"},
        audiences=["walkers"],
        themes=["equipment"],
        need="carry",
        hypothesis="A visible leak test may help a walker choose a flask.",
        manual_checks=["Verify the product benefit before use."],
    )
    ws = root / "workspace"
    onboard(ws, answers)
    assert load_workspace(ws)[0]["workspace_id"] == "trail-sample"

    def run(*a):
        return kit.execute(
            kit.parser().parse_args(["--workspace", str(ws), "harness", *a])
        )

    run("init")
    args = [
        str(ROOT / "examples/pair"),
        "warm.png",
        "dry.png",
        "--permission",
        "yes",
        "--intent",
        "fictional-flasks",
    ]
    plan = run("preview", *args)
    require(
        not plan["steps"] and plan["maximum_calls"] == 0,
        "Only an offline example is allowed.",
    )
    r = run("enqueue", *args, "--confirm", plan["confirm"])["run"]
    first = run("resume", r)["opening"]
    early = dict(
        code=first["code"],
        visual="different",
        promise="different",
        left=dict(part=1, detail="Steam above the flask", gain="Keep tea hot outdoors"),
        right=dict(
            part=1, detail="A tipped flask above a map", gain="Keep belongings dry"
        ),
    )
    output(ws / "opening.json", encode(early).encode())
    packet = run("answer", r, "--opening", str(ws / "opening.json"))["assessment"]
    require(
        packet["code"]
        == "a8bbc882032d5188575f89cc7b9497181dfc2f7b73524580c0a0415371aa18e1",
        "Review the fictional inputs before using the example reading.",
    )
    full = dict(
        code=packet["code"],
        promise="different",
        layout="same",
        execution="different",
        left=dict(field="headline", quote="Still hot at the summit."),
        right=dict(field="headline", quote="Keep the map dry."),
        why="One picture illustrates heat retention. The other demonstrates a sealed lid. Both use the same grid.",
    )
    output(ws / "full.json", encode(full).encode())
    run("answer", r, "--assessment", str(ws / "full.json"))
    require(run("status", r)["state"] == "completed", "Inspect the sample task.")
    # What an assistant would send back for this form. Nothing is attached until you do it.
    form = run("advice", r)["packet"]
    choice = ws / "choice.json"
    output(
        choice,
        encode(dict(form["write"], action="separate_visual", focus="picture")).encode(),
    )
    ask = f"kit.py --workspace {typed(ws)} harness advice {r}"
    return dict(
        run("board"),
        source="Fictional ads and scripted readings. Local walkthrough only.",
        next_test=dict(
            read_the_form=ask,
            attach_the_answer=f"{ask} --answer {typed(choice)}",
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    try:
        print(json.dumps(demo(parser.parse_args().destination), indent=2))
    except (OSError, ValueError) as e:
        parser.exit(
            2,
            "Choose a fresh private folder and check the installed example. "
            + type(e).__name__
            + "\n",
        )
