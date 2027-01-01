"""Who suggests the next test after a saved Advanced review, and whether it can work now.

The choice is made once, at setup, and kept in the workspace profile. A profile without
the field is from before the choice existed. It keeps its old meaning: advice only for a
job that asks for it with --hermes.
"""

import os
from pathlib import Path

from .advice_run import STEPS
from .operations import decode, digest, encode, now, ordinary, output, private, require

VERSION = 1
HERMES, NONE = "hermes", "none"
CHOICES = (HERMES, NONE)
OFF = "--main-only"
# What a person reads for each state. Health, the preview and the board use the same words.
WORDS = {
    "ready": "Hermes is installed, its last local check passed and this workspace may use it.",
    "not_checked": "Hermes is installed but not checked yet. Run harness check-hermes. It makes no paid request.",
    "not_configured": "Hermes isn’t set up here. Main reviews work without it. See docs/always-on.md.",
    "unreachable": "Hermes is set up but doesn’t answer. Main reviews work without it. Repair it, then run harness check-hermes.",
    "not_permitted": "Cloud work is closed, expired or not approved here, so no advice can run.",
}


def choice(value):
    """The stored setup field, read strictly. None means that nobody was asked yet."""
    if value is None:
        return None
    require(
        isinstance(value, dict)
        and set(value) == {"version", "choice"}
        and value["version"] == VERSION
        and value["choice"] in CHOICES,
        "This adviser setting is from another version of the kit.",
    )
    return value["choice"]


def setting(picked):
    require(picked in CHOICES, "Choose hermes or none as the adviser.")
    return dict(version=VERSION, choice=picked)


def first_choice(picked, config):
    """Decide once, when Advanced is set up. A level that was saved earlier gains nothing."""
    if picked is None:
        picked = config.get("adviser")
        if picked is None and config.get("review_level") in ("advanced", "agentic"):
            return None
    return setting(picked or HERMES)


def for_job(profile, asked, advanced, main_only):
    """Whether this job has the advice step, and who chose that."""
    require(not (asked and main_only), f"Use either --hermes or {OFF}.")
    if asked:
        return dict(version=VERSION, adviser=HERMES, chosen="job")
    if advanced and not main_only and choice(profile.get("adviser")) == HERMES:
        return dict(version=VERSION, adviser=HERMES, chosen="setup")
    return None


def maximum_usd():
    from .studio_cloud import ALLOW

    return sum(ALLOW[s] for s in STEPS) / 1e6


def _runtime_mark():
    """Changes when another Hermes, or another version of it, is set up."""
    from .hermes_bridge import runtime

    python, src = runtime()
    marks = [Path(python).stat(), (Path(src) / "run_agent.py").stat()]
    return digest([python, src, [[m.st_size, m.st_mtime_ns] for m in marks]])


def check(log=None):
    """Try the tool exchange with fictional replies and remember the outcome in this workspace."""
    from .hermes_bridge import self_test

    try:
        result = self_test()
    except (ValueError, OSError):
        _remember(log, "failed")
        raise
    _remember(log, "passed")
    return result


def _remember(log, outcome):
    if log is None:
        return
    try:
        mark = _runtime_mark()
    except (ValueError, OSError):
        return
    output(
        log.root / "adviser.json",
        encode(dict(outcome=outcome, runtime=mark, at=now())).encode(),
    )


def last_check(log):
    """Only a check of the Hermes that is set up now counts."""
    path = log.root / "adviser.json"
    if not ordinary(path):
        return None
    try:
        private(path)
        saved = decode(path.read_bytes())
        if saved["runtime"] == _runtime_mark() and saved["outcome"] in (
            "passed",
            "failed",
        ):
            return dict(outcome=saved["outcome"], at=str(saved["at"])[:40])
    except (KeyError, TypeError, ValueError, OSError):
        pass
    return None


def cloud_state(log):
    """Local facts only. “Configured” doesn't prove that the provider would accept a request."""
    from . import studio_cloud

    profile = log.profile if log else {}
    if not profile.get("project"):
        return "not_configured"
    with log.tx() as db:
        closed = log.closed(db)
    if closed:
        return "closed"
    if studio_cloud.now() >= min(profile["expires"], studio_cloud.VALID_UNTIL):
        return "expired"
    studio_cloud.scope(profile)
    return "configured"


def installed():
    """Tell “never set up” apart from “set up, but it isn’t there”. Starts nothing."""
    from .hermes_bridge import available

    if available():
        return "present"
    named = os.environ.get("CSK_HERMES_ROOT") or os.environ.get("CSK_HERMES_PYTHON")
    return "unreachable" if named else "not_configured"


def readiness(log, cloud):
    """One answer for status, health and the board. No SDK start, no network, no model call."""
    picked = choice(log.profile.get("adviser")) if log else None
    here, checked = installed(), last_check(log) if log else None
    if cloud in ("closed", "expired"):
        state = "not_permitted"
    elif here != "present":
        state = here
    elif checked is None:
        state = "not_checked"
    elif checked["outcome"] == "failed":
        state = "unreachable"
    else:
        state = "ready" if cloud == "configured" else "not_permitted"
    return dict(
        adviser="Hermes",
        state=state,
        means=WORDS[state],
        default={HERMES: "every_advanced_job", NONE: "main_review_only"}.get(
            picked, "only_when_asked"
        ),
        last_check=checked,
        maximum_usd_per_job=maximum_usd(),
    )
