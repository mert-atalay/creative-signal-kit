"""Readable offline model/recipe comparison. No inputs or raw labels in the page."""

import base64
import hashlib
from html import escape
from .metrics_html import _STYLE


def _rate(value):
    return "—" if value is None else f"{value:.1%}"


def show(report):
    css = (
        _STYLE
        + """
    .pending,.below,.met{border-radius:6px;padding:4px 9px;font-weight:600;display:inline-block}
    .pending{background:#fff1bb}.below{background:#ffddce}.met{background:#dbf4c9}
    .meter{margin:6px 0 0;display:flex;gap:6px;flex-wrap:wrap}
    .meter span{font-size:12px}
    """
    )
    digest = base64.b64encode(hashlib.sha256(css.encode()).digest()).decode()
    artificial = any(v["source"] == "synthetic" for v in report["methods"].values())
    parts = [
        '<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
        f"""<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'sha256-{digest}'; base-uri 'none'">""",
        f"<title>Field benchmark · Creative Signal Kit</title><style>{css}</style></head><body><header><div><strong>Creative Signal Kit</strong><small>",
        "Synthetic trial" if artificial else "Private benchmark",
        "</small></div></header><main><h1>Can we trust these tags?</h1>",
        f"<p>{report['units']} units · {escape(report['comparison'])} comparison · {escape(report['split'])} split · three trials per method</p>",
        "<section><h2>Field results</h2><p>Compare the weakest run on each measure. Stability requires all three predictions to agree. A dash means at least one run lacks an evaluable denominator.</p>",
        '<div class="scroll" tabindex="0"><table><thead><tr>'
        + "".join(
            f"<th>{x}</th>"
            for x in [
                "Field",
                "Method",
                "Format",
                "Families",
                "Coverage",
                "Label match",
                "Human-supported",
                "Stable",
                "Checks",
            ]
        )
        + "</tr></thead><tbody>",
    ]
    details = []
    for field, spec in report["criteria"]["fields"].items():
        if spec["kind"] != "judged":
            continue
        name = escape(field.split(".")[-1].replace("_", " ").capitalize())
        for method, info in report["methods"].items():
            for fmt, r in info["fields"].get(field, {}).items():

                def lowest(k):
                    vals = [record[k] for record in r["runs"]]
                    return "—" if None in vals else _rate(min(vals))

                gates = r["gates"]
                status = next(
                    (s for s in ("below", "pending") if s in gates.values()), "met"
                )
                cells = [
                    escape(method),
                    escape(fmt),
                    str(r["families"]),
                    lowest("coverage"),
                    lowest("accuracy"),
                    lowest("supported_accuracy"),
                    _rate(r["stability"]),
                    f'<span class="{status}">{status.title()}</span>',
                ]
                parts.append(
                    f"<tr><th>{name}</th>"
                    + "".join(f"<td>{v}</td>" for v in cells)
                    + "</tr>"
                )
                key = f"{name} · {escape(method)} · {escape(fmt)}"
                detail = [
                    f'<details><summary>{key}</summary><p>{escape(spec["goal"])}</p><div class="meter">'
                ]
                detail.extend(
                    f'<span class="{state}">{escape(k.replace("_", " "))} · {state}</span>'
                    for k, state in gates.items()
                )
                detail.append(
                    f"</div><p>{r['stable']} stable · {r['changed']} changed · {r['incomplete']} incomplete.</p>"
                )
                for n, t in enumerate(r["runs"], 1):
                    detail.append(
                        f"<p>Run {n} · {t['matching']} matched of {t['answerable']} answerable · {t['unchecked_matches']} matches awaiting evidence review · {t['missing']} missing · {t['malformed']} malformed.</p>"
                    )
                details.append("".join(detail) + "</details>")
    parts.append(
        "</tbody></table></div><p>Below means at least one target was missed. Pending means more evidence is required. Neither a high score nor a stable answer establishes approval.</p></section>"
    )
    if report["measured"]:
        r = report["measured"]["geometry.text_area"]
        parts.append(
            f"<section><h2>Measured text coverage</h2><p>{_rate(r['mean_area_fraction'])} mean area · {r['measured']} images measured · {r['missing']} missing. Human or layer bounds only. Overlapping areas count once.</p></section>"
        )
    return (
        "".join(parts)
        + "<section><h2>Inspect each check</h2>"
        + "".join(details)
        + "</section><footer>Point estimates only. Use independent evidence review and uncertainty analysis before adopting a method.</footer></main></body></html>"
    )
