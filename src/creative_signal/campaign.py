"""A first comparison with two real stills. No implied rights, claims or delivery."""

import base64
import json
from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
from html import escape
from pathlib import Path

from . import chat_labels
from .contracts import (
    DIGEST,
    DISPLAY_LABELS,
    NUM,
    SLUG,
    TEXT,
    arr,
    enum,
    nullable,
    obj,
    vocab,
)
from .dashboard import render
from .first_run import _folder, _json
from .intake import prepare, save
from .review import check, review, ts, validate, validate_inventory

VERSION = "creative-signal/pair-v1"


SAMPLE = """<p class="sample"><b>This is a sample with a made-up brand.</b> Try it with any two pictures. To compare your own ads, <a href="start.html">set up your brand</a> first. You then get this form with your own questions and lists.</p>
"""


def _digest(settings):
    return sha256(json.dumps(settings, sort_keys=True).encode()).hexdigest()


def _settings(brand, tax, brief):
    # A form must not silently change the meaning of its controls on import. Colours,
    # voice and display names don't, so they can change after a form was saved.
    outer = {"palette", "voice", *DISPLAY_LABELS}
    return _digest([{k: v for k, v in brand.items() if k not in outer}, tax, brief])


def campaign_form(
    brand,
    tax,
    brief,
    *,
    folder="private/my-brand",
    results="import.html",
    sample=False,
):
    """`folder` is what a person types in a command. `results` opens Import results.
    `sample` marks the form of the made-up brand, which anyone can open."""
    axes = vocab(brand, tax)["axes"]
    setup = {
        "schema": VERSION,
        "settings": _settings(brand, tax, brief),
        "brand": brand["brand_name"],
        "market": brief["location_id"],
        "host": brief["copy"]["host"],
        "objective": brief["intent"]["objective"],
        "placement": brief["placement"],
        "question": brand["needs"][brief["intent"]["need"]],
        "needs": {
            k: name for k, name in brand["needs"].items() if k in axes.get("need", [])
        },
        "hooks": axes.get("hook_tactic", [])[:-2],
        "actions": brand["allowed_ctas"],
        "questions": chat_labels.questions(brand, tax),
        "prompt": chat_labels.prompt(brand, tax),
        "floor": brand["policy"]["minimum_confidence"],
        "chats": list(chat_labels.CHATS.items()),
    }
    here = Path(__file__)
    page = here.with_name("campaign.html").read_text(encoding="utf8")
    reader = here.with_name("chat_labels.js").read_text(encoding="utf8")
    page = page.replace("@chat@", reader.strip())
    for tag in ("style", "script"):
        content = page.split(f"<{tag}>")[1].split(f"</{tag}>")[0]
        digest = base64.b64encode(sha256(content.encode()).digest()).decode()
        page = page.replace(f"@{tag}@", digest)
    page = page.replace("@folder@", escape(folder)).replace("@results@", results)
    page = page.replace("@sample@", SAMPLE if sample else "")
    return page.replace("@config@", json.dumps(setup).replace("<", r"\u003c"))


def _human_observation(tax, ad, stamp, locale):
    """Bind only labels supported by the selected copy line. Never infer the rest."""
    if not ad["need"] and not ad["hook"]:
        return None
    check(ad["confidence"] is not None, "Rate your confidence in the selected labels.")
    axes = chat_labels.unclear(tax["axes"])
    for key, choice in (("need", ad["need"]), ("hook_tactic", ad["hook"])):
        if choice:
            axes[key] = dict(
                value=choice, confidence=ad["confidence"], evidence_ids=["line"]
            )
    return dict(
        source="human",
        model_ref="local-reviewer",
        prompt_version="copy-v1",
        taxonomy_version=tax["version"],
        observed_at=stamp,
        locale=locale,
        evidence=[
            dict(
                id="line",
                source=ad["evidence"],
                note=ad[ad["evidence"]][:220],
                box=None,
                part=None,
                start_ms=None,
                end_ms=None,
            )
        ],
        axes=axes,
        segments=[
            dict(
                part=1,
                start_ms=None,
                end_ms=None,
                tags=chat_labels.unclear(tax["frames"]),
            )
        ],
    )


def _observation(tax, ad, stamp, locale):
    chat = ad.get("chat")
    if not chat:
        return _human_observation(tax, ad, stamp, locale)
    check(
        not ad["need"] and not ad["hook"],
        "Label each ad one way, by hand or with a chat's answer.",
    )
    return chat_labels.observation(tax, chat, stamp, locale)


def first_campaign(brand, tax, cfg, brief, plan, media, output):
    axes = vocab(brand, tax)["axes"]

    def optional(axis):
        return nullable(enum(axes[axis][:-2])) if axis in axes else {"type": "null"}

    row = obj(
        revision=SLUG,
        concept=SLUG,
        digest=DIGEST,
        headline=TEXT,
        primary=TEXT,
        cta=enum(brand["allowed_ctas"]),
        rights={"type": "boolean"},
        reviewed={"type": "boolean"},
        evidence=enum("headline primary"),
        confidence=nullable(NUM),
        need=optional("need"),
        hook=optional("hook_tactic"),
    )
    # Optional, so forms saved before it existed still open.
    row["properties"]["chat"] = nullable(chat_labels.contract(brand, tax))
    # Another brand's form has other choices, so name that before any single field.
    # Forms from before 1.3.0 are bound to every setting.
    known = {_settings(brand, tax, brief), _digest([brand, tax, brief])}
    saved = plan.get("settings") if isinstance(plan, dict) else None
    check(
        not isinstance(saved, str) or saved in known,
        "This file was made with other brand settings. Open the two-ad form of this "
        "workspace, fill in both ads and download again.",
    )
    validate(
        plan,
        obj(
            schema={"const": VERSION},
            settings=DIGEST,
            ads=arr(row, 2, 2),
            locale={"type": "string", "pattern": "^[a-z]{2,3}(-[A-Za-z0-9]{2,8})*$"},
        ),
    )
    check(len(media) == 2, "Supply exactly two stills in the order shown on the form.")
    check(
        not brief["copy"]["claim_refs"]
        and brief["checks"]["rights"] != "restricted"
        and brief["checks"]["claim_review"] != "rejected",
        "Use prepare with individual briefs for claim references or restricted work.",
    )
    batch, previews = None, {}
    for ad, path in zip(plan["ads"], media, strict=True):
        check(
            path.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"},
            "Choose two static images.",
        )
        check(
            path.is_file() and 0 < path.stat().st_size <= 25_000_000,
            "Choose an original still up to 25 MB. Gemini tagging has a separate 15 MB limit.",
        )
        spec = deepcopy(brief)
        spec.update(
            concept_id=ad["concept"],
            execution_id=ad["revision"],
            revision_id=ad["revision"],
        )
        spec["copy"].update({k: ad[k] for k in ("headline", "primary", "cta")})
        spec["checks"] = dict(
            rights="documented" if ad["rights"] else "unknown",
            claim_review="confirmed" if ad["reviewed"] else "needs_review",
            mark=None,
        )
        batch = prepare(brand, tax, spec, [path], base=batch)
        unit = batch["units"][-1]
        check(
            unit["parts"][0]["sha256"] == ad["digest"],
            "The image differs from the form. Check file order and exact versions.",
        )
        unit["vision"] = _observation(tax, ad, batch["as_of"], plan["locale"])
        if ad["rights"]:
            previews.setdefault(ad["digest"], path)
    report = review(brand, tax, batch, workspace=(cfg, brief))
    page = render(brand, batch, report, list(previews.values()))
    _folder(output, {"draft.json": _json(batch), "review.html": page})
    return dict(
        network=False,
        approval=False,
        revisions=[u["revision_id"] for u in batch["units"]],
        next="Open review.html to see what to fix. Then use draft.json in Import results and run match.",
    )


def verify_inventory(brand, tax, batch, captured_at, confirm, output):
    """Confirm an operator check of the full scope separately from a delivery join."""
    stamp = datetime.now(timezone.utc)
    previous, units, _ = validate_inventory(brand, tax, batch)
    check(previous <= stamp, "The inventory is dated in the future.")
    check(
        all(
            u["status"] in {"active", "recent"}
            and u["completeness"] == "full"
            and all(p["sha256"] for p in u["parts"])
            for u in units
        ),
        "Supply complete, media-bound active or recent ads in the verified scope.",
    )
    reviewed = deepcopy(batch)
    reviewed["as_of"] = stamp.isoformat().replace("+00:00", "Z")
    capture = reviewed["as_of"] if captured_at == "now" else captured_at
    reviewed["inventory"] = dict(
        complete=True, scope_verified=True, captured_at=capture
    )
    _, _, current = validate_inventory(brand, tax, reviewed)
    check(
        current,
        "Supply a current UTC capture of the complete ad inventory for this market.",
    )
    check(
        all(
            not u["last_delivery"]
            or u["last_delivery"] <= ts(capture).date().isoformat()
            for u in units
        ),
        "The inventory capture predates delivery. Review the latest inventory.",
    )
    token = sha256(
        _json([brand, tax, batch, captured_at, stamp.date().isoformat()]).encode()
    ).hexdigest()[:16]
    if not confirm:
        return dict(
            network=False,
            saved=False,
            confirmation=token,
            captured_at=captured_at,
            ads=[
                dict(
                    revision=u["revision_id"],
                    market=u["location_id"],
                    placement=u["placement"],
                    headline=u["copy"]["headline"],
                    status=u["status"],
                    checks=u["checks"],
                )
                for u in units
            ],
            next="Compare with the complete active and recent inventory for each market. "
            "If anything is absent, stop. Only after checking scope and coverage, repeat with --confirm "
            + token
            + ".",
        )
    check(
        confirm == token,
        "Inventory or review day changed. Preview the latest inventory again.",
    )
    save(output, _json(reviewed))
    return dict(
        network=False,
        saved=True,
        approval=False,
        revisions=len(units),
        next="Keep this reviewed inventory with the matching CSV. Run learn sync to import the pair.",
    )
