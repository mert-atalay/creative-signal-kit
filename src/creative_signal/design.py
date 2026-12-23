"""Local handoff boundary. External designs and approved creatives never share approval state."""

import base64
import io
import json
import re
from pathlib import Path
from PIL import Image
from .contracts import SLUG, arr, doc, enum, nullable, obj, read
from .intake import fingerprint, now
from .review import check, validate, validate_inventory, review

MAX_BYTES = 32 * 1024 * 1024
# In a page's HTML, styles and script, these marks surround what only the editor uses.
_EDITOR_PART = re.compile(
    r"[ \t]*(?:/\*|<!--) editor (?:\*/|-->)\n?(.*?)"
    r"[ \t]*(?:/\*|<!--) end editor (?:\*/|-->)\n?",
    re.S,
)


def design_schema():
    def label(limit):
        return {"type": "string", "minLength": 1, "maxLength": limit, "pattern": r"\S"}

    def inline(mime):
        return nullable(
            {
                "type": "string",
                "maxLength": 11184850,
                "pattern": f"^data:image/{mime};base64,[A-Za-z0-9+/]+=*$",
            }
        )

    dim = {"type": "integer", "minimum": 320, "maximum": 4096}
    page = obj(
        source=SLUG,
        revision=SLUG,
        headline=label(180),
        primary=label(2000),
        cta=label(60),
        location=SLUG,
        placement=SLUG,
        host={
            "type": "string",
            "maxLength": 253,
            "pattern": r"^[a-z0-9-]+(?:\.[a-z0-9-]+)+$",
        },
        width=dim,
        height=dim,
        layout=enum("split overlay type"),
        images=arr(inline("jpeg"), 1, 20),
        logo=inline("png"),
    )
    return doc(
        "Creative Signal Kit · editable design handoff",
        obj(
            schema={"const": "creative-signal/design-v1"},
            brand=label(120),
            palette=arr({"type": "string", "pattern": r"^#[a-fA-F0-9]{6}$"}, 1, 10),
            drafts=arr(page, 1, 80),
        ),
    )


def palette(brand):
    """The brand's own colours. Black on white until it has some."""
    return brand["palette"][:10] or ["#FFFFFF", "#222222", "#222222"]


def _image(uri, fmt):
    try:
        raw = base64.b64decode(uri.split(",", 1)[1], validate=True)
        check(0 < len(raw) <= 8 * 1024 * 1024, "Image too large")
        with Image.open(io.BytesIO(raw), formats=(fmt,)) as pic:
            check(
                max(pic.size) <= 4096 and not getattr(pic, "is_animated", False),
                "Unsupported media size",
            )
            pic.load()
    except (
        OSError,
        ValueError,
        IndexError,
        SyntaxError,
        Image.DecompressionBombError,
    ) as exc:
        raise ValueError(
            "Expected a single valid JPEG photo or PNG logo under the image limit"
        ) from exc


def validate_design(payload):
    check(
        len(json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode())
        <= MAX_BYTES,
        "Design exceeds 32 MiB",
    )
    validate(payload, design_schema())
    drafts = payload["drafts"]
    check(sum(len(d["images"]) for d in drafts) <= 80, "At most 80 frames")
    ids = {d["revision"] for d in drafts}
    check(
        len(ids) == len(drafts) and ids.isdisjoint(d["source"] for d in drafts),
        "Each draft needs a fresh unique revision",
    )
    for row in [payload, *drafts]:
        for key, v in row.items():
            if isinstance(v, str) and key != "logo":
                check(
                    not re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", v),
                    "Invalid character",
                )
                if key != "primary":
                    check("\n" not in v and "\r" not in v, "Use single-line fields")
    for d in drafts:
        for photo in d["images"]:
            if photo:
                _image(photo, "JPEG")
        if d["logo"]:
            _image(d["logo"], "PNG")
    return payload


def handoff(path):
    check(
        path.is_file() and path.stat().st_size <= MAX_BYTES,
        "Expected a local design file up to 32 MiB",
    )
    return validate_design(read(path))


def apply_design(brand, tax, batch, design, renders):
    """Bind actual post-design exports, never thumbnails or assumed rendered files."""
    from copy import deepcopy

    validate_design(design)
    validate_inventory(brand, tax, batch)
    check(design["brand"] == brand["brand_name"], "Wrong brand")
    output = deepcopy(batch)
    sources = {u["revision_id"]: u for u in batch["units"]}
    folder = Path(renders).resolve(strict=True)
    check(folder.is_dir(), "Expected a local render directory")
    for d in design["drafts"]:
        source = sources.get(d["source"])
        check(
            source and d["revision"] not in sources, "Unknown source or reused revision"
        )
        dims = brand["placements"].get(d["placement"])
        check(
            dims and all(d[k] == dims[k] for k in ["width", "height"]),
            "Placement does not match brand configuration",
        )
        check(d["location"] in brand["locations"], "Unknown market")
        check(
            len(d["images"]) == len(source["parts"]),
            "Export parts must match the original sequence",
        )
        parts = []
        for card, original in enumerate(source["parts"], 1):
            stem = d["revision"] + "-" + str(card)
            extensions = (
                ["mp4"]
                if original["media"] == "video"
                else ["jpg", "jpeg", "png", "webp"]
            )
            paths = [
                folder / (stem + "." + s)
                for s in extensions
                if (folder / (stem + "." + s)).is_file()
            ]
            check(
                len(paths) == 1 and not paths[0].is_symlink(),
                "Each draft part requires one matching final export",
            )
            if original["media"] == "image":
                sig = dict(**fingerprint(paths[0]), duration_ms=None)
            else:
                from .intake import mp4

                sig = mp4(paths[0])
            parts.append(
                dict(
                    part=card,
                    asset_id="file-" + sig["sha256"],
                    media=original["media"],
                    regions=[],
                    **sig,
                )
            )
        unit = deepcopy(source)
        unit.update(
            status="draft",
            parent_revision_id=source["revision_id"],
            revision_id=d["revision"],
            last_delivery=None,
            placement=d["placement"],
            location_id=d["location"],
            experiment="none",
            vision=None,
            vectors=dict(visual=None, message=None, joint=None),
            parts=parts,
            checks=dict(mark=None, rights="unknown", claim_review="needs_review"),
            copy=dict(
                headline=d["headline"],
                primary=d["primary"],
                cta=d["cta"],
                host=d["host"],
                claim_refs=[],
            ),
        )
        output["units"].append(unit)
    output["as_of"] = now()
    review(brand, tax, output)
    return output


def _next_drafts(batch, visible):
    """One draft slot per editable source. Keep unshown inventory out of the page."""
    used = {u["revision_id"] for u in batch["units"]}
    assigned = {}
    for key in sorted(visible):
        # Leave room for the suffix, even when long source keys share a prefix.
        base = key[:64]
        version = 2
        while f"{base}-v{version}" in used:
            version += 1
        assigned[key] = f"{base}-v{version}"
        used.add(assigned[key])
    return assigned


def shown_labels(brand, visible):
    """The brand's own names for the audiences and themes on the page, no others."""
    labels = {}
    for axis, field in (
        ("intended_audience", "audience_labels"),
        ("messaging_theme", "theme_labels"),
    ):
        names = brand.get(field, {})
        labels[axis] = {
            tags[axis]: names[tags[axis]]
            for tags in visible.values()
            if tags.get(axis) in names
        }
    return labels


def editor_config(brand, locations, batch, visible):
    """What the draft editor needs. Reserve across the supplied inventory."""
    return dict(
        draft_ids=_next_drafts(batch, visible),
        palette=palette(brand),
        hosts={
            key: v["host"] for key, v in brand["locations"].items() if key in locations
        },
        sizes={
            key: [v["width"], v["height"]] for key, v in brand["placements"].items()
        },
        actions=brand["allowed_ctas"],
    )


def editor_template(template, editor):
    """Fill in the draft editor, or leave out every part that only it uses."""
    template = _EDITOR_PART.sub(lambda part: part[1] if editor else "", template)
    for ext in ["html", "css", "js"]:
        fragment = Path(__file__).with_name("studio." + ext).read_text(encoding="utf8")
        template = template.replace("@studio-" + ext + "@", fragment)
    return template
