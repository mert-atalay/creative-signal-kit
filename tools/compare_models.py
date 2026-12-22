"""Preflight a paired Gemini comparison locally. Upload only by explicit opt-in."""

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path

if not __package__:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.creative_signal import gemini
from src.creative_signal.benchmark import validate_criteria, validate_plan
from src.creative_signal.contracts import ROOT, SLUG, read
from src.creative_signal.intake import bound_media, save
from src.creative_signal.provider import annotate_unit


def stamp():
    return (
        datetime.now(timezone.utc)
        .isoformat(timespec="microseconds")
        .replace("+00:00", "Z")
    )


def encoded(data):
    return json.dumps(data, allow_nan=False) + "\n"


class SetupError(ValueError):
    """Only display fixed, non-sensitive configuration messages."""


def require(condition, message):
    if not condition:
        raise SetupError(message)


class Preview(Exception):
    """Stop annotate_unit before a network call or a fabricated response."""


class FrozenObserver:
    def __init__(self, spec, folder, skill):
        require(
            set(spec) in ({"model"}, {"model", "examples"}), "Unexpected method field"
        )
        self.client = gemini.GeminiObserver(spec["model"])
        self.model_ref = self.client.model.replace(".", "-")
        require(re.fullmatch(SLUG["pattern"], self.model_ref), "Invalid model alias")
        self.instructions = skill
        if "examples" in spec:
            examples = (folder / spec["examples"]).read_text(encoding="utf8").strip()
            require(
                0 < len(examples) <= 8000,
                "Use 1 to 8000 characters of reviewed examples",
            )
            self.instructions = (
                "Reviewed development examples:\n" + examples + "\n\n" + skill
            )
        self.digest = None
        self.preview = True

    def observe(self, *, instructions, **inputs):
        # Pin the instructions loaded before trial one, even if the file changes.
        if self.preview:
            body, _ = gemini._request(self.instructions, **inputs)
            request = json.loads(body)
            prompt = [request["systemInstruction"], request["generationConfig"]]
            digest = sha256(encoded(prompt).encode()).hexdigest()
            require(self.digest in (None, digest), "Prompt or schema drift")
            self.digest = digest
            raise Preview
        return self.client.observe(instructions=self.instructions, **inputs)

    def recipe(self, locale):
        return dict(
            provider="gemini",
            source="model",
            model_ref=self.model_ref,
            prompt_version="tag-" + self.digest[:16],
            prompt_digest=self.digest,
            locale=locale,
            requested_model=self.client.model,
            settings=dict(
                preprocessing="original_bytes",
                generation_controls="provider_defaults",
            ),
        )


def compare(path, *, allow_upload=False, max_calls=None, output=None):
    config = read(path)
    require(set(config) == {"plan", "media", "methods", "locale"}, "Invalid config")
    locale = config["locale"]
    require(re.fullmatch(r"[a-z]{2,3}(-[A-Za-z0-9]{2,8})*", locale), "Invalid locale")
    plan_path = path.parent / config["plan"]
    plan = read(plan_path)
    require("methods" not in plan, "Use a blind plan")
    inputs = {
        name: read(plan_path.parent / plan[name])
        for name in ("brand", "taxonomy", "batch", "criteria")
    }
    labels = plan_path.parent / plan["labels"]  # Kept sealed until scoring.
    batch = inputs["batch"]
    selected = validate_plan(plan, batch, inputs["brand"], inputs["taxonomy"])
    validate_criteria(inputs["criteria"], inputs["brand"], inputs["taxonomy"])
    require(
        set(config["media"]) == set(selected),
        "List media for exactly the selected revisions",
    )
    files = {}
    for ref, names in config["media"].items():
        require(isinstance(names, list) and names, "List every part in order")
        files[ref] = [path.parent / name for name in names]

    from src.creative_signal.provider import instructions

    skill = instructions(inputs["taxonomy"])
    methods = {}
    for name, spec in config["methods"].items():
        if "examples" in spec:
            require(
                (path.parent / spec["examples"]).resolve() != labels.resolve(),
                "Keep the answer key out of the prompt",
            )
        require(re.fullmatch(SLUG["pattern"], name), "Invalid method name")
        methods[name] = FrozenObserver(spec, path.parent, skill)
    comparison = plan.get("comparison", "model")
    calls = len(selected) * len(methods) * 3
    require(len(methods) >= 2, "Supply at least two methods")

    def tag(unit, media, observer, version):
        return annotate_unit(
            unit=unit,
            brand=inputs["brand"],
            taxonomy=inputs["taxonomy"],
            media=media,
            observer=observer,
            model_ref=observer.model_ref,
            prompt_version=version,
            observed_at=stamp(),
            locale=locale,
            processing_authorized=True,
        )

    # Prepare every request before sending the first. No labels or responses needed.
    for ref, unit in selected.items():
        media = bound_media(unit, files[ref])
        for observer in methods.values():
            try:
                tag(unit, media, observer, "preview")
            except Preview:
                pass
    models = {m.model_ref for m in methods.values()}
    prompts = {m.digest for m in methods.values()}
    require(
        (comparison == "model" and len(models) == len(methods) and len(prompts) == 1)
        or (
            comparison == "prompt"
            and len(models) == 1
            and len(prompts) == len(methods)
            and len({m.client.model for m in methods.values()}) == 1
        ),
        "Change only models or only prompts",
    )
    summary = dict(
        comparison=comparison,
        units=len(selected),
        methods=len(methods),
        trials_per_method=3,
        planned_calls=calls,
    )
    if allow_upload is not True:
        return dict(summary, dry_run=True, attempted=0)
    require(
        output is not None and max_calls is not None and max_calls >= calls,
        "Supply --output and --max-calls covering all planned requests",
    )
    require(
        all(not m.client.model.startswith("gemini-replace-") for m in methods.values()),
        "Replace the model placeholders",
    )
    require(
        re.fullmatch(r"[!-~]{1,512}", os.environ.get("GEMINI_API_KEY", "")),
        "Set a valid GEMINI_API_KEY in the environment",
    )

    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    for name, item in inputs.items():
        plan[name] = name + ".json"
        save(output / plan[name], encoded(item))
    plan["labels"] = os.path.relpath(labels, output)
    plan["methods"] = {}
    for i, (name, observer) in enumerate(methods.items(), 1):
        observer.preview = False
        plan["methods"][name] = dict(
            recipe=observer.recipe(locale),
            runs=[f"method-{i}-run-{j}.json" for j in range(1, 4)],
        )
    save(output / "manifest.json", encoded(plan))

    attempted = failed = 0
    ledger = output / "attempts.jsonl"
    with os.fdopen(
        os.open(ledger, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600),
        "w",
        encoding="utf8",
        buffering=1,
    ) as log:
        for trial in range(3):
            for name, observer in methods.items():
                method = plan["methods"][name]
                units = []
                for ref, unit in selected.items():
                    event = dict(method=name, run=trial + 1, revision_id=ref)
                    vision = None
                    status = "input_error"
                    try:
                        media = bound_media(unit, files[ref])
                        log.write(encoded(dict(event, state="started", at=stamp())))
                        attempted += 1
                        status = "observation_error"
                        vision = tag(
                            unit, media, observer, method["recipe"]["prompt_version"]
                        )
                        status = "accepted"
                    except (
                        OSError,
                        ValueError,
                        TypeError,
                        KeyError,
                        RuntimeError,
                        OverflowError,
                    ):
                        failed += 1
                    log.write(encoded(dict(event, state=status, at=stamp())))
                    units.append(dict(unit, vision=vision))
                save(
                    output / method["runs"][trial],
                    encoded(dict(batch, units=units, as_of=stamp())),
                )
    return dict(summary, dry_run=False, attempted=attempted, failed=failed)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("config", type=Path)
    parser.add_argument(
        "--allow-upload",
        action="store_true",
        help="Send selected media, copy and instructions to Google. Charges may apply.",
    )
    parser.add_argument(
        "--max-calls", type=int, help="Required upper bound for an upload"
    )
    parser.add_argument("--output", type=Path, help="New private directory for trials")
    args = parser.parse_args()
    try:
        result = compare(
            args.config,
            output=args.output,
            max_calls=args.max_calls,
            allow_upload=args.allow_upload,
        )
    except SetupError as exc:
        parser.exit(2, f"Comparison stopped. {exc}.\n")
    except FileExistsError:
        parser.exit(2, "Comparison stopped. Choose a new output directory.\n")
    except (
        OSError,
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
        RuntimeError,
        OverflowError,
    ):
        parser.exit(
            2,
            "Comparison stopped. Check the plan, methods, rights, media, "
            "upload settings and output directory. Check any local attempts before retrying.\n",
        )
    print(encoded(result), end="")
    return int(bool(result.get("failed")))


if __name__ == "__main__":
    sys.exit(main())
