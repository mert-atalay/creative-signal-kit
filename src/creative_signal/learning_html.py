"""Render the audited learning snapshot as a self-contained local dashboard."""

import base64
import hashlib
from html import escape
import json
from pathlib import Path


def render_learning(data: dict) -> str:
    """Embed data as inert text, separately from the hashed program and style."""
    root = Path(__file__).parent
    page = (root / "learning.html").read_text(encoding="utf-8")
    logic = (root / "learning.js").read_text(encoding="utf-8")
    page = page.replace("@logic@", logic)
    for part in ("style", "script"):
        code = page.split(f"<{part}>", 1)[1].split(f"</{part}>", 1)[0]
        key = base64.b64encode(hashlib.sha256(code.encode()).digest()).decode()
        page = page.replace(f"@{part}@", key)
    payload = json.dumps(
        data, ensure_ascii=True, allow_nan=False, separators=(",", ":")
    )
    payload = (
        payload.replace("<", r"\u003c").replace(">", r"\u003e").replace("&", r"\u0026")
    )
    return page.replace("@data@", payload).replace(
        '@linked@<div id="stats"', _observed(data) + '<div id="stats"', 1
    )


def _observed(data):
    """A dated workspace summary. Never mix observations with scored trial counts."""
    view = data.get("evidence_context")
    if not view:
        return ""
    scope = view["scope"]
    market = scope["location"]
    if data.get("location_filter") not in (None, market) or data.get(
        "objective_filter"
    ) not in (None, scope["objective"]):
        return ""
    observations = view["observations"]
    badge = f"{market} · {scope['as_of']} · {scope['metric'].replace('_', ' ')}"
    summary = (
        "Linked result" if observations else "No current result for this assignment"
    )
    html = [
        '<details class="panel"><summary>',
        escape(summary + " · " + badge),
        "</summary>",
    ]
    html.append(
        '<p class="small">Fixed workspace snapshot. Filters below affect the other records. Rebuild after an import or correction.</p>'
    )
    for r in observations:
        cost = r["observed_cost_per_result_minor"]
        price = (
            "No cost per result"
            if cost is None
            else f"{r['currency']} {cost / 100:.2f} per result"
        )
        title = f"{r['brief']} · {r['ad_revision']} · {r['assignment']}"
        observed = f"{r['metric']} · {r['results']} · {price}"
        info = f"Original target {r['currency']} {r['original_target_minor'] / 100:.2f} · {r['outcome']}"
        dates = f"{' to '.join(r['window'])} · {r['counting_rule']} · Reported through {r['reported_through']}"
        html.extend(
            [
                "<h3>",
                escape(title),
                "</h3>",
                "<p>",
                escape(observed),
                "</p>",
                "<p>",
                escape(info),
                "</p>",
                '<p class="small">',
                escape(dates),
                "</p>",
            ]
        )
    if observations:
        html.append(
            '<p class="small">An observation about this version does not demonstrate a cause or approve reuse.</p>'
        )
    for gap in view["excluded"]:
        html.extend(
            [
                "<p>",
                escape(gap.replace("_", " ").capitalize()),
                ". Run the evidence command to check the current assignment.</p>",
            ]
        )
    html.append("</details>\n")
    return "".join(html)
