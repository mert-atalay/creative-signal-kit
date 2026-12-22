"""Render the audited learning snapshot as a self-contained local dashboard."""

import base64
import hashlib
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
    return page.replace("@data@", payload)
