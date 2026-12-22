"""Describe what a pair shares, without guessing a platform's decision."""

from .vision_audit import audit_unit

# Only compare observable choices. Brand recognition, CTA text and colour are not ideas.
LENSES = {
    "message": ("need", "messaging_theme", "angle", "benefit", "objection"),
    "proof": ("proof_type", "story_structure", "hook_tactic", "headline_tactic"),
    "treatment": (
        "visual_format",
        "subject",
        "setting",
        "framing",
        "layout",
        "action",
        "style",
    ),
}
STRATEGY_FIELDS = {
    "message": ("use_case", "awareness_cue", "cta_commitment"),
    "proof": ("mechanism", "speaker_role", "voice_style", "opening_channel"),
    "treatment": ("visual_device",),
}
ABSENT = {"none", "absent", "inapplicable", "unclear", "zero"}


def signature(unit, minimum):
    """Select supported attributes and the actual opening, never the first available highlight."""
    audit = audit_unit(unit, minimum)
    fields = audit["eligible_axes"].copy()
    if unit["completeness"] != "full":
        return {}
    first = next(
        (s for s in audit["segments"] if s["part"] == 1 and s["start_ms"] in (0, None)),
        None,
    )
    if first:
        fields.update(first["eligible_tags"])
    return {k: v for k, v in fields.items() if v not in ABSENT}


def overlap(left, right, axes):
    """Compare sets of field/value pairs over their shared observed fields only."""
    keys = [k for k in axes if k in left and k in right]
    same = {k: left[k] for k in keys if left[k] == right[k]}
    changed = {k: [left[k], right[k]] for k in keys if left[k] != right[k]}
    union = len(same) + 2 * len(changed)
    return {
        "same": same,
        "changed": changed,
        "compared": len(keys),
        "possible": len(axes),
        "jaccard": round(len(same) / union, 4) if union else None,
    }


def explain(a, b, match, policy, signatures=None):
    """Treat strategic overlap, shared production assets and tests independently."""

    def get(u):
        return (
            signatures[u["revision_id"]]
            if signatures is not None
            else signature(u, policy["minimum_confidence"])
        )

    one, two = get(a), get(b)
    extended = any(
        (u.get("vision") or {}).get("taxonomy_version") == "strategy-v1" for u in (a, b)
    )
    lenses = {
        k: overlap(one, two, axes + (STRATEGY_FIELDS[k] if extended else ()))
        for k, axes in LENSES.items()
    }
    common = lenses["message"]["same"]
    different = lenses["message"]["changed"]
    art = lenses["treatment"]
    first, second = [[p["sha256"] for p in u["parts"]] for u in (a, b)]
    shared = sorted(set(first).intersection(second) - {None})
    shared_parts = [
        [i + 1, j + 1]
        for i, x in enumerate(first)
        for j, y in enumerate(second)
        if x and x == y
    ]
    opening = bool(first[0] and first[0] == second[0])
    same_media = bool(all(first) and first == second)
    relation = match["relationship"]
    if relation == "declared_headline_test":
        kind = "controlled_headline"
        reason = "Same artwork and post. Only the headline changes."
        action = "Keep the control. Count this as one headline test."
    elif relation == "declared_visual_test":
        kind = "controlled_visual"
        reason = "The supplied still changes under the same copy and placement."
        action = "Confirm the intended visual change on the final exports."
    elif a["completeness"] != "full" or b["completeness"] != "full":
        kind = "partial"
        reason = "At least one version is incomplete."
        action = "Check the missing cards or media before judging the idea."
    elif relation == "same_art_and_copy":
        kind = "same_export"
        reason = "The ordered media, visible copy and destination match."
        action = "Check the placement and delivery purpose before keeping both."
    elif same_media:
        kind = "same_art"
        reason = "Both versions use the same ordered media."
        action = (
            "Keep the asset for a copy test, or show a different customer situation."
        )
    elif shared:
        kind = "shared_opening" if opening else "shared_part"
        reason = (
            "The opening file matches."
            if opening
            else "The versions reuse a file, but have different opening files."
        )
        action = (
            "Check if the first moment makes a different promise."
            if opening
            else "Inspect the shared part. A repeated end card can preserve brand recognition."
        )
    elif "need" in common and "mechanism" in lenses["proof"]["changed"]:
        kind = "different_mechanism"
        reason = "The same customer question is answered in two different ways."
        action = "Check which proof is easier to understand. Keep the brand cues and measure the complete treatments."
    elif "use_case" in different:
        kind = "different_use_case"
        reason = "The ads show different customer situations."
        action = (
            "Check whether each situation supports a genuinely different reason to act."
        )
    elif {"need", "messaging_theme", "angle"} <= common.keys():
        kind = "same_idea_signals"
        reason = "The customer need, theme and angle match."
        action = (
            "Check whether the new treatment adds a different kind of proof."
            if art["changed"]
            else "Try another customer question or demonstrate a different benefit."
        )
    elif relation == "repeated_message":
        kind = "similar_copy"
        reason = "The copy matches or crosses the configured message threshold."
        action = "Check the promise and proof. A shared call to action can inflate similarity."
    elif relation == "review_similarity":
        kind = "similarity_candidate"
        reason = "At least one file or embedding comparison reached a local threshold."
        action = "Check the shared features. A crop, common backdrop or brand style may explain the match."
    elif "need" in different:
        kind = "different_need"
        reason = "The ads appear to address different customer needs."
        action = (
            "Verify the evidence for each need before treating these as separate ideas."
        )
    elif "need" in common and ("angle" in different or "messaging_theme" in different):
        kind = "different_approach"
        reason = "A shared need is approached through a different angle or theme."
        action = "Name what the viewer learns from the second approach."
    else:
        kind = "unresolved"
        reason = "The available fields do not establish whether the ideas differ."
        action = "Inspect the missing evidence or compare the opening and the proof manually."
    return {
        "pattern": kind,
        "reason": reason,
        "action": action,
        "lenses": lenses,
        "shared_parts": shared_parts[:20],
        "shared_part_count": len(shared_parts),
        "same_opening_file": opening,
        "same_ordered_media": same_media,
        "same_concept_id": a["concept_id"] == b["concept_id"],
        "same_execution_id": a["execution_id"] == b["execution_id"],
        "same_format": a["format"] == b["format"],
    }
