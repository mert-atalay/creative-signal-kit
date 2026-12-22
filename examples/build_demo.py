"""Generate fictional metadata. Hex strings and vectors are test inputs only."""

from pathlib import Path
import json
from hashlib import sha256

folder = Path(__file__).resolve().parent
tax = json.loads((folder.parent / "config/taxonomy.json").read_text())


def write(fn, obj):
    (folder / fn).write_text(json.dumps(obj, indent=2, ensure_ascii=False) + "\n")


def unknown(names):
    return {k: dict(value="unclear", evidence_ids=[], confidence=None) for k in names}


def tag(value, ref):
    return dict(value=value, evidence_ids=[ref], confidence=0.91)


def vectors(a, b, c):
    return {
        k: dict(space="toy-" + k + "-v1", values=v)
        for k, v in zip(("visual", "message", "joint"), (a, b, c))
    }


def media(label, part=1, movie=False):
    return dict(
        part=part,
        asset_id=label,
        media="video" if movie else "image",
        sha256=sha256(("fictional-" + label).encode()).hexdigest(),
        dhash64={
            "remote-pull": "00ff00ff00ff00fe",
            "pull": "00ff00ff00ff00ff",
            "bag": "5555555555555555",
            "strap": "aaaaaaaaaaaaaaaa",
            "opening": "ffffffffffffffff",
        }[label]
        if not movie
        else None,
        width=1080,
        height=1350,
        duration_ms=6000 if movie else None,
        regions=[
            dict(
                kind="logo",
                box=[0.1, 0.1, 0.23, 0.2],
                source="layer",
                start_ms=None,
                end_ms=None,
            )
        ],
    )


def base(rev, concept, loc="northport", state="draft"):
    return dict(
        revision_id=rev,
        concept_id=concept,
        execution_id="exec-" + concept,
        location_id=loc,
        parent_revision_id=None,
        experiment="none",
        status=state,
        last_delivery=None,
        intent=dict(
            need="repair",
            objective="consideration",
            hypothesis="Viewers can name the part they can replace.",
        ),
        format="static",
        placement="portrait",
        completeness="full",
        copy=dict(
            primary="Look closely at the pull on the zipper.",
            headline="Replaceable zipper pulls",
            cta="See the part",
            host=loc + ".example",
            claim_refs=["pull"],
        ),
        checks=dict(
            rights="documented",
            mark="np-lockup" if loc == "northport" else "ls-lockup",
            claim_review="confirmed",
        ),
        parts=[media("pull")],
        vision=None,
        vectors=vectors([1, 0, 0], [1, 0, 0], [1, 0, 0]),
    )


def anchor(id, source, note, part=None, box=None, start=None, end=None):
    return dict(
        id=id, source=source, note=note, part=part, box=box, start_ms=start, end_ms=end
    )


def observe(u):
    v = dict(
        taxonomy_version=tax["version"],
        source="synthetic",
        model_ref="fictional",
        prompt_version="demo-v1",
        observed_at="2026-04-03T10:00:00Z",
        segments=[],
        evidence=[],
        locale="en",
        axes=unknown(tax["axes"]),
    )
    v["evidence"] = [
        anchor("h", "headline", u["copy"]["headline"]),
        anchor("p", "primary", u["copy"]["primary"]),
        anchor("cta", "platform_cta", u["copy"]["cta"]),
    ]
    for item in u["parts"]:
        j = item["part"]
        vid = item["media"] == "video"
        for m, (start, end) in enumerate(
            [(0, 2000), (2000, 6000)] if vid else [(None, None)]
        ):
            ref = f"part-{j}-{m}"
            mark = ref + "-logo"
            detail = item["asset_id"] in ["pull", "remote-pull"] or vid and m == 1
            desc = (
                "Close view of the pull tab in the centre."
                if detail
                else "The bag fills the middle of a tabletop shot."
            )
            v["evidence"].extend(
                [
                    anchor(ref, "pixels", desc, j, [0.25, 0.3, 0.75, 0.73], start, end),
                    anchor(
                        mark,
                        "pixels",
                        "A clear brand mark appears at top left.",
                        j,
                        [0.1, 0.1, 0.23, 0.2],
                        start,
                        end,
                    ),
                ]
            )
            values = unknown(tax["frames"])
            for k, val in [
                ("subject", "product"),
                ("framing", "macro" if detail else "wide"),
                ("role", "opening" if j == 1 and m == 0 else "proof"),
                ("attention_anchor", "object"),
            ]:
                values[k] = tag(val, ref)
            values["brand_mark"] = tag("clear", mark)
            v["segments"].append(dict(part=j, start_ms=start, end_ms=end, tags=values))
    for k, val, ev in [
        ("need", "repair", "h"),
        ("messaging_theme", "small_repairs", "h"),
        ("angle", "how_it_works", "p"),
        ("hook_tactic", "direct_address", "p"),
        (
            "headline_tactic",
            "question" if u["copy"]["headline"].endswith("?") else "feature",
            "h",
        ),
        ("proof_type", "feature_detail", "h"),
        ("call_to_action", "learn", "cta"),
    ]:
        v["axes"][k] = tag(val, ev)
    if u["format"] == "static":
        for k in ["audio_role", "sound_off"]:
            v["axes"][k] = {
                "value": "inapplicable",
                "confidence": None,
                "evidence_ids": [],
            }
    u["vision"] = v
    return u


a = base("control", "detail", state="active")
b = base("headline-test", "detail")
b.update(experiment="hook_test", parent_revision_id="control")
b["vectors"]["message"]["values"] = [0, 1, 0]
b["copy"]["headline"] = "Which part of this zipper can you replace?"
c = base("remote", "detail", "lakeside", "active")
c["parts"] = [media("remote-pull")]
c["copy"]["headline"] = b["copy"]["headline"]
d = base("sequence", "walkthrough")
d.update(
    format="carousel",
    parts=[media("bag"), media("strap", 2)],
    vectors=vectors([0, 1, 0], [1, 0, 0], [0, 1, 0]),
)
d["parts"][1]["regions"].append(
    dict(
        kind="copy",
        box=[0.3, 0.88, 0.8, 0.98],
        source="ocr",
        start_ms=None,
        end_ms=None,
    )
)
e = base("local-video", "video")
e.update(
    format="video",
    parts=[media("opening", movie=True)],
    vectors=vectors([0, 0, 1], [0, 0, 1], [0, 0, 1]),
)
e["copy"].update(
    host="lakeside.example",
    primary="Look at this part of the bag.",
    headline="Which pull is replaceable?",
)
write(
    "driftloom.json",
    dict(
        schema_version="1.0",
        workspace_id="demo",
        brand_version="driftloom-1",
        as_of="2026-04-03T11:00:00Z",
        inventory=dict(
            captured_at="2026-04-03T10:30:00Z", complete=True, scope_verified=True
        ),
        overlaps=[],
        units=list(map(observe, [a, b, c, d, e])),
    ),
)
write(
    "usage.json",
    dict(
        workspace_id="demo",
        usage_id="placement-a",
        platform="example",
        account_ref="regional",
        campaign_ref="commute",
        ad_group_ref="local",
        ad_ref="pull-detail",
        creative_ref="pull-close",
        location_id="northport",
        placement="portrait",
        revision_id="control",
        combination="verified",
        starts_at="2026-04-02T00:00:00Z",
        ends_before=None,
        observed_at="2026-04-03T10:30:00Z",
        provenance_ref="fixture-export",
    ),
)
finding_id = (
    "flag-"
    + sha256(
        "\n".join(
            [
                "demo",
                "driftloom-1",
                "signals-v1",
                "sequence",
                "safe_rect",
                "Part 2. Check copy against the configured safe rectangle.",
            ]
        ).encode()
    ).hexdigest()[:20]
)
write(
    "feedback.json",
    dict(
        workspace_id="demo",
        event_id="note-one",
        revision_id="sequence",
        finding_id=finding_id,
        actor_ref="reviewer-one",
        role="designer",
        recorded_at="2026-04-03T11:30:00Z",
        policy_version="driftloom-1",
        taxonomy_version="signals-v1",
        response="request_review",
    ),
)
