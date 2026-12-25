"""Build a private draft from explicit local inputs, without inferring approval."""

import hashlib
import json
import subprocess
import math
import os
from datetime import datetime, timezone
from pathlib import Path
from .review import check, fingerprint, review


def now():
    return (
        datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    )


def save(path, text):
    text.encode("utf8")  # Half a character fails here, before there is a file.
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with os.fdopen(
        os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600),
        "w",
        encoding="utf8",
        newline="",  # Windows would change the line breaks inside a post text.
    ) as f:
        f.write(text)


def mp4(path):
    check(
        path.stat().st_size <= 512 * 1024 * 1024, "Video exceeds the local ingest limit"
    )
    with path.open("rb") as f:
        check(f.read(12)[4:8] == b"ftyp", "Expected MP4")
        f.seek(0)
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    try:
        r = subprocess.run(
            [
                "ffprobe",
                "-protocol_whitelist",
                "file",
                "-f",
                "mov",
                "-v",
                "error",
                "-select_streams",
                "v:0",
                "-show_entries",
                "stream=width,height,duration:stream_side_data=rotation",
                "-of",
                "json",
                str(path.resolve()),
            ],
            capture_output=True,
            timeout=30,
            check=True,
        )
        s = json.loads(r.stdout)["streams"][0]
        w, h = s["width"], s["height"]
        rotation = next(
            (
                row["rotation"]
                for row in s.get("side_data_list", [])
                if "rotation" in row
            ),
            0,
        )
        if abs(rotation) % 180 == 90:
            w, h = h, w
        return dict(
            width=w,
            height=h,
            sha256=digest,
            dhash64=None,
            duration_ms=math.ceil(1000 * float(s["duration"])),
        )
    except (
        OSError,
        subprocess.SubprocessError,
        ValueError,
        KeyError,
        IndexError,
        TypeError,
        OverflowError,
    ) as exc:
        raise ValueError(
            "A readable MP4 with duration and ffprobe on PATH are required"
        ) from exc


def prepare(brand, tax, spec, paths, base=None):
    required = {
        "revision_id",
        "concept_id",
        "execution_id",
        "intent",
        "copy",
        "location_id",
        "checks",
        "placement",
    }
    check(isinstance(spec, dict), "Give the brief as in examples/brief.json.")
    wrong = [f"{key} is missing" for key in sorted(required - set(spec))]
    wrong += [f"{key} doesn’t belong there" for key in sorted(set(spec) - required)]
    check(
        not wrong,
        f"In the brief, {'; '.join(wrong)}. It takes exactly the fields in"
        " examples/brief.json.",
    )
    check(0 < len(paths) <= 128, "Supply images in card order or one MP4")
    parts = []
    for j, path in enumerate(paths, 1):
        check(path.is_file(), "Expected a local file")
        video = path.suffix.lower() == ".mp4"
        values = mp4(path) if video else dict(**fingerprint(path), duration_ms=None)
        parts.append(
            dict(
                **values,
                asset_id="file-" + values["sha256"],
                part=j,
                media="video" if video else "image",
                regions=[],
            )
        )
    stamp = now()
    batch = (
        base
        if base is not None
        else dict(
            schema_version="1.0",
            workspace_id=brand["workspace_id"],
            brand_version=brand["version"],
            overlaps=[],
            inventory=dict(captured_at=None, complete=False, scope_verified=False),
            units=[],
        )
    )
    batch["as_of"] = stamp
    batch["units"].append(
        dict(
            **spec,
            status="draft",
            parent_revision_id=None,
            experiment="none",
            last_delivery=None,
            format="carousel"
            if len(parts) > 1
            else parts[0]["media"].replace("image", "static"),
            parts=parts,
            vision=None,
            completeness="full",
            vectors=dict(visual=None, message=None, joint=None),
        )
    )
    review(brand, tax, batch)
    return batch


def bound_media(unit, paths):
    check(
        unit["checks"]["rights"] == "documented",
        "Confirm the exact rights for processing before upload",
    )
    check(
        len(paths) == len(unit["parts"]), "Expected all source files in original order"
    )
    check(
        all(p.is_file() for p in paths)
        and sum(p.stat().st_size for p in paths) <= 15_000_000,
        "Use approved local files up to 15 MB total",
    )
    blobs = tuple(path.read_bytes() for path in paths)
    check(
        all(
            hashlib.sha256(b).hexdigest() == part["sha256"]
            for b, part in zip(blobs, unit["parts"])
        ),
        "Source files changed. Prepare a new revision.",
    )
    return blobs
