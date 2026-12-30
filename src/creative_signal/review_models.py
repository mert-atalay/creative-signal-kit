"""Pinned model identities. Reading the table grants no permission to dispatch."""

from .contracts import ROOT
from .operations import decode, digest, require

RATE_PATH = ROOT / "config/review-prices.json"
RATE_DIGEST = "9e175604fe6aa6e98e5e16c52fdf6b17423cbb0f2096d7b5f2d568e408d582ef"


def load_sheet(path, expected_digest):
    raw = path.read_bytes()
    require(
        digest(raw) == expected_digest,
        "Review and pin the new rate sheet before cloud work.",
    )
    sheet = decode(raw)
    roles = [spec["role"] for spec in sheet["models"].values()]
    require(
        sorted(roles) == ["compact", "decision", "embedding", "primary"],
        "Provide exactly one approved model for each review role.",
    )
    return sheet


RATES = load_sheet(RATE_PATH, RATE_DIGEST)
_IDS = {spec["role"]: model for model, spec in RATES["models"].items()}
PRIMARY = _IDS["primary"]
COMPACT = _IDS["compact"]
DECISION = _IDS["decision"]
EMBED = _IDS["embedding"]
