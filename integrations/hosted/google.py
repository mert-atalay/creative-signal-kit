"""Optional managed deployment. Imported only by its private server entry point."""

import base64
import os
import re
import hashlib
import random
import zlib
import time
from urllib.parse import quote

from src.creative_signal.operations import require
from .app import Desk, endpoint
from .store import Retry, encoded


def _checked(value, pattern):
    require(re.fullmatch(pattern, value), "Check the deployment configuration.")
    return value


MAGIC = b"CSKZ1"
SQLITE = b"SQLite format 3\0"


def pack(key, data):
    """Compression is confined to hosted job transport. Local checkpoints stay SQLite."""
    if not key.startswith("jobs/"):
        return data
    require(data.startswith(SQLITE), "Expected a SQLite checkpoint.")
    envelope = MAGIC + hashlib.sha256(data).digest() + zlib.compress(data, level=1)
    return envelope if len(envelope) < len(data) else data


def unpack(key, data, maximum):
    require(0 < len(data) <= maximum, "Storage limit.")
    if not key.startswith("jobs/") or data.startswith(SQLITE):
        return data
    start = len(MAGIC) + 32
    require(data.startswith(MAGIC) and len(data) > start, "Unknown checkpoint format.")
    reader = zlib.decompressobj()
    try:
        raw = reader.decompress(data[start:], maximum + 1)
    except zlib.error:
        raise ValueError("Corrupt checkpoint.") from None
    require(
        reader.eof
        and not reader.unused_data
        and not reader.unconsumed_tail
        and len(raw) <= maximum
        and raw.startswith(SQLITE)
        and data[len(MAGIC) : start] == hashlib.sha256(raw).digest(),
        "Invalid or oversized checkpoint.",
    )
    return raw


class CloudObjects:
    """Google Cloud Storage JSON API. Keep local replay separate from HTTP retries."""

    host = "https://storage.googleapis.com"

    def __init__(self, request, bucket):
        self.request = request
        self.location = (
            "/storage/v1/b/"
            + _checked(bucket, r"[a-z0-9][-a-z0-9]{1,61}[a-z0-9]")
            + "/o"
        )
        self.previous = {}

    def metadata(self, key):
        url = self.host + self.location + "/" + quote(key, safe="")
        r = self.request(
            "GET", url, params={"fields": "generation,size,contentEncoding"}
        )
        if r.status_code == 404:
            return None
        if r.status_code != 200:
            raise Retry("Storage lookup unavailable.")
        return r.json()

    def version(self, key):
        meta = self.metadata(key)
        return 0 if meta is None else int(meta["generation"])

    def read(self, key, maximum):
        meta = self.metadata(key)
        if meta is None:
            raise ValueError("Missing object.")
        require(
            not meta.get("contentEncoding") and 0 < int(meta["size"]) <= maximum,
            "Storage limit.",
        )
        gen = int(meta["generation"])
        url = self.host + self.location + "/" + quote(key, safe="")
        r = self.request("GET", url, params={"alt": "media", "ifGenerationMatch": gen})
        if r.status_code != 200 or len(r.content) != int(meta["size"]):
            raise Retry("Material changed.")
        return unpack(key, r.content, maximum), gen

    def cas(self, key, data, expected):
        # Pace writes to the same object. Never retry an ambiguous remote commit here.
        gap = self.previous.get(key, 0) + 1.05 - time.monotonic()
        if gap > 0:
            time.sleep(gap)
        payload = pack(key, data)
        for attempt in range(3):
            response = self.request(
                "POST",
                self.host + "/upload" + self.location,
                data=payload,
                headers={"Content-Type": "application/octet-stream"},
                params={
                    "name": key,
                    "uploadType": "media",
                    "ifGenerationMatch": expected,
                },
            )
            self.previous[key] = time.monotonic()
            # Retry an explicit storage backpressure response only. If a
            # concurrent writer wins, 412 still forces a fresh state read.
            if response.status_code != 429 or attempt == 2:
                break
            delay = 1.05 * (2**attempt)
            raw = getattr(response, "headers", {}).get("Retry-After")
            if raw:
                from src.creative_signal.studio_cloud import _retry_after

                wait = _retry_after(raw)
                if wait > 10:
                    break
                delay = max(delay, wait)
            time.sleep(delay + random.uniform(0.05, 0.4))
        if response.status_code not in (200, 201):
            raise Retry("Reopen the current generation.")
        return int(response.json()["generation"])


def queue(request, project, name, url, invoker):
    name = _checked(name, r"[a-zA-Z0-9_-]{1,100}")

    def send(intent):
        path = (
            "https://cloudtasks.googleapis.com/v2/projects/"
            + project
            + "/locations/us-central1/queues/"
            + name
            + "/tasks"
        )
        msg = dict(
            httpMethod="POST",
            url=url + "/work",
            headers={"Content-Type": "application/json"},
            oidcToken=dict(serviceAccountEmail=invoker, audience=url),
            body=base64.b64encode(encoded({"intent": intent})).decode("ascii"),
        )
        result = request(
            "POST",
            path,
            json={"task": {"dispatchDeadline": "1500s", "httpRequest": msg}},
        )
        if result.status_code not in (200, 201):
            raise Retry("Retry submission with the original intent.")

    return send


def authenticate(raw, verify, audience, caller):
    if not raw.startswith("Bearer "):
        return False
    try:
        claims = verify(raw[7:], audience)
        return (
            claims.get("email") == caller
            and claims.get("email_verified") is True
            and claims.get("aud") == audience
            and claims.get("iss")
            in ("accounts.google.com", "https://accounts.google.com")
        )
    except (ValueError, TypeError):
        return False


def application():
    """Load only on a managed instance. Use metadata credentials, no key file fallback."""
    from google.auth import compute_engine
    from google.auth.transport.requests import Request
    from google.oauth2 import id_token
    import requests

    cfg = os.environ
    require(
        cfg.get("K_SERVICE") and cfg.get("CSK_ALLOW_UPLOAD") == "yes",
        "Select a reviewed deployment and explicitly enable approved jobs.",
    )
    role = cfg["CSK_ROLE"]
    project = _checked(cfg["CSK_PROJECT"], r"[a-z][a-z0-9-]{4,28}[a-z0-9]")
    email = (
        r"[a-z][a-z0-9-]{4,28}[a-z0-9]@"
        + re.escape(project)
        + r"\.iam\.gserviceaccount\.com"
    )
    caller = _checked(cfg["CSK_API_CALLER"], email)
    task_identity = _checked(cfg["CSK_TASK_CALLER"], email)
    require(caller != task_identity, "Use different principals.")
    url = r"https://[a-zA-Z0-9.-]+\.run\.app"
    target = _checked(cfg["CSK_WORKER_URL"], url)
    audience = _checked(cfg["CSK_AUDIENCE"], url)
    require((role == "worker") == (target == audience), "Use separate services.")
    binding = _checked(cfg["CSK_BINDING"], r"[0-9a-f]{64}")
    principal = task_identity if role == "worker" else caller
    session = requests.Session()
    session.trust_env = False
    auth = Request(session=session)
    cred = compute_engine.Credentials(
        scopes=["https://www.googleapis.com/auth/cloud-platform"]
    )

    def token():
        if not cred.valid:
            cred.refresh(auth)
        return cred.token

    def request(method, path, **kwargs):
        headers = kwargs.pop("headers", {})
        headers["Authorization"] = "Bearer " + token()
        return session.request(
            method, path, headers=headers, timeout=25, allow_redirects=False, **kwargs
        )

    def access(p, warehouse):
        raw = token()
        require(
            not warehouse
            and p["project"] == project
            and cred.service_account_email
            == p["service_account"] + "@" + project + ".iam.gserviceaccount.com",
            "Wrong prediction identity.",
        )
        return raw.encode("ascii")

    def verify(raw, aud):
        return id_token.verify_oauth2_token(raw, auth, audience=aud)

    def authorized(raw):
        return authenticate(raw, verify, audience, principal)

    store = CloudObjects(request, cfg["CSK_BUCKET"])
    common = ("/tmp/creative-signal-private", store, binding)
    api = (
        Desk(
            *common,
            queue=queue(request, project, cfg["CSK_QUEUE"], target, task_identity),
        )
        if role == "api"
        else Desk(*common, access=access)
    )
    return endpoint(role, api, authorized)
