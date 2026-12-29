"""One explicit customer project, US Vertex AI and optional temporary BigQuery search."""

from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import http.client
import os
import math
import re
import subprocess
import ssl
from .operations import RateLimited, require, decode, digest, encode, now

MODEL = "gemini-3.8-flash"
COMPACT = "gemini-3.1-flash-lite"
COMPACT_STEPS = ("label-left", "label-right", "opening", "reading")
DECISION = "gemini-decision-2"
EMBED = "gemini-embedding-2"
VERTEX = "aiplatform.us.rep.googleapis.com"
WAREHOUSE = "bigquery.googleapis.com"
# The reviewed release pins the price sheet. No clock rollover or workspace file
# can silently authorize new prices, regions or a longer exposure.
from .contracts import ROOT

RATE_PATH = ROOT / "config/review-prices.json"
RATE_DIGEST = "ac6a77822fcb2e10ae0fb83e121cb6b807bf9b2b64d7a5daaf19db37df5dfdbe"


def rate_sheet():
    raw = RATE_PATH.read_bytes()
    require(
        digest(raw) == RATE_DIGEST,
        "Review and pin the new rate sheet before cloud work.",
    )
    return decode(raw)


RATES = rate_sheet()
VALID_UNTIL = RATES["review_before_utc"]
INPUT = RATES["models"][MODEL]["input"]
OUTPUT = RATES["models"][MODEL]["output"]
DECISION_RATE = RATES["models"][DECISION]["input"]
EMBED_RATE = RATES["models"][EMBED]["input"]
SEARCH_BYTES = 16 * 1024 * 1024
ALLOW = dict(RATES["ceilings_micro_usd"])
EMBED_CEILING = ALLOW.pop("embedding")


def scope(p):
    require(
        p["region"] == "us"
        and re.fullmatch("[a-z][a-z0-9-]{4,28}[a-z0-9]", p["project"] or ""),
        "Set a valid cloud project for US processing.",
    )
    require(
        re.fullmatch("[a-z][a-z0-9-]{4,28}[a-z0-9]", p["service_account"] or ""),
        "Use the short inference service-account name in this project.",
    )
    for v in (
        p["configuration"],
        p["warehouse_configuration"] if p["dataset"] else p["configuration"],
    ):
        require(
            re.fullmatch("[a-z][a-z0-9_-]{0,62}", v or ""),
            "Set an explicit gcloud configuration.",
        )
    require(
        not p["dataset"] or re.fullmatch("[A-Za-z_][A-Za-z0-9_]{0,100}", p["dataset"]),
        "Choose a BigQuery dataset name.",
    )
    require(
        now() < VALID_UNTIL and now() < p["expires"] and p["expires"] <= VALID_UNTIL,
        "Review expired cloud terms, price bounds or permissions before dispatch.",
    )
    require(type(p["cap"]) is int and p["cap"] > 0, "Set a positive total cloud limit.")


def profile(args, workspace_id):
    try:
        money = Decimal(args.limit_usd or "0")
        require(
            money.is_finite()
            and 0 <= money <= 100000
            and money.as_tuple().exponent >= -6,
            "Use up to six decimals for USD.",
        )
    except (ValueError, InvalidOperation) as e:
        raise ValueError("Invalid USD ceiling.") from e
    p = dict(
        version=1,
        workspace=workspace_id,
        project=args.project,
        configuration=args.configuration,
        service_account=args.service_account,
        region="us",
        dataset=args.dataset,
        warehouse_configuration=args.warehouse_configuration,
        cap=int(money * 1000000),
        expires=VALID_UNTIL,
    )
    if getattr(args, "metering", "ceiling") == "verified":
        require(args.project, "Choose a cloud project before estimating usage.")
        p["metering"] = "verified"
    if args.project:
        if args.expires:
            x = datetime.fromisoformat(args.expires)
            require(x.tzinfo is not None, "Supply an expiry with a UTC offset.")
            p["expires"] = x.astimezone(timezone.utc).isoformat()
        scope(p)
    else:
        require(
            not any(
                [
                    args.configuration,
                    args.service_account,
                    args.dataset,
                    args.warehouse_configuration,
                    args.expires,
                    money,
                ]
            ),
            "Local mode requires no cloud settings.",
        )
    return p


def access(profile, warehouse=False):
    scope(profile)
    project = profile["project"]
    cfg = profile["warehouse_configuration"] if warehouse else profile["configuration"]
    cmd = [
        "gcloud",
        "auth",
        "print-access-token",
        "--quiet",
        "--configuration=" + cfg,
        "--project=" + project,
    ]
    if not warehouse:
        cmd.append(
            "--impersonate-service-account="
            + profile["service_account"]
            + "@"
            + project
            + ".iam.gserviceaccount.com"
        )
    env = {
        k: os.environ[k]
        for k in (
            "PATH",
            "HOME",
            "USERPROFILE",
            "SystemRoot",
            "LOCALAPPDATA",
            "APPDATA",
            "PATHEXT",
        )
        if k in os.environ
    }
    env["CLOUDSDK_CORE_DISABLE_PROMPTS"] = "1"
    result = subprocess.run(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        stdin=subprocess.DEVNULL,
        env=env,
        timeout=55,
    )
    token = result.stdout.strip()
    require(
        result.returncode == 0 and re.fullmatch(rb"[a-zA-Z0-9_.+/=~-]{20,8192}", token),
        "Sign in to the selected Google Cloud configuration and check service-account permissions.",
    )
    return token


def _retry_after(value):
    from email.utils import parsedate_to_datetime
    import time

    if not value:
        return 0
    if re.fullmatch("[0-9]{1,12}", value.strip()):
        return int(value.strip())
    try:
        when = parsedate_to_datetime(value)
        if when.tzinfo is not None:
            return max(0, math.ceil(when.timestamp() - time.time()))
    except (ValueError, OverflowError, TypeError, OSError):
        pass
    raise ValueError("Malformed provider retry window.")


def _quota_delay(raw, header):
    # Do not treat a proxy error, a partial success or returned usage as proof
    # that the inference was rejected. No provider text enters the ledger.
    try:
        value = decode(raw)
    except (ValueError, UnicodeError):
        return None
    error = value.get("error") if type(value) is dict else None
    if not (
        isinstance(error, dict)
        and set(value) == {"error"}
        and set(error) <= {"code", "status", "message", "details"}
        and type(error.get("code")) is int
        and isinstance(error.get("message", ""), str)
        and error.get("code") == 429
        and error.get("status") == "RESOURCE_EXHAUSTED"
    ):
        return None

    def conflicting(v):
        if isinstance(v, dict):
            return any(
                k.replace("_", "").lower()
                in (
                    "usagemetadata",
                    "usage",
                    "candidates",
                    "answers",
                    "embedding",
                    "embeddings",
                    "totaltokencount",
                    "prompttokencount",
                    "candidatestokencount",
                    "outputtokens",
                    "response",
                    "predictions",
                    "totalinputtokens",
                    "totaltokens",
                )
                or conflicting(x)
                for k, x in v.items()
            )
        return isinstance(v, list) and any(map(conflicting, v))

    details = error.get("details", [])
    if not isinstance(details, list) or conflicting(error):
        return None
    delay = _retry_after(header)
    for item in details:
        if not isinstance(item, dict):
            return None
        if item.get("@type") == "type.googleapis.com/google.rpc.RetryInfo":
            raw_delay = item.get("retryDelay")
            if not isinstance(raw_delay, str) or not re.fullmatch(
                r"[0-9]{1,12}(?:[.][0-9]{1,9})?s", raw_delay
            ):
                return None
            delay = max(delay, math.ceil(Decimal(raw_delay[:-1])))
    return delay


def post(host, path, body, token, project):
    require(host in (VERTEX, WAREHOUSE) and path.startswith("/"), "Unknown provider.")
    con = http.client.HTTPSConnection(
        host, timeout=95, context=ssl.create_default_context()
    )
    try:
        con.request(
            "POST",
            path,
            encode(body).encode(),
            {
                "Content-Type": "application/json",
                "Authorization": b"Bearer " + token,
                "X-Goog-User-Project": project,
            },
        )
        r = con.getresponse()
        data = r.read(4000001)
        if (
            host == VERTEX
            and r.status == 429
            and len(data) <= 4000000
            and token not in data
        ):
            delay = _quota_delay(data, r.getheader("Retry-After"))
            if delay is not None:
                raise RateLimited(delay)
        require(
            r.status == 200,
            f"Provider returned HTTP {r.status}. Check the request before any further work.",
        )
        require(
            len(data) <= 4000000 and token not in data, "Invalid provider response."
        )
        result = decode(data)
        require(
            isinstance(result, dict)
            and "error" not in result
            and not result.get("errors")
            and token not in encode(result).encode(),
            "Malformed provider result.",
        )
        return result
    finally:
        con.close()


def reader_for(plan, step):
    """One approved reader per step. Never fall back after an error."""
    compact = plan.get("compact_reader", False)
    require(
        type(compact) is bool
        and (
            not compact
            or plan.get("advanced") is True
            and plan.get("evidence_first") is True
        ),
        "The compact reader requires --advanced --evidence-first.",
    )
    return COMPACT if compact and step in COMPACT_STEPS else MODEL


def route(p, m):
    require(m in (MODEL, COMPACT, EMBED, DECISION), "Select a supported model.")
    base = "/projects/" + p["project"] + "/locations/us"
    if m == DECISION:
        return "/v1beta1" + base + "/decisions"
    return (
        "/v1"
        + base
        + "/publishers/google/models/"
        + m
        + (":embedContent" if m == EMBED else ":generateContent")
    )


def limits(p, advanced, judge, hermes, *, evidence_first=False, compact_reader=False):
    reader_for(
        dict(
            advanced=advanced,
            evidence_first=evidence_first,
            compact_reader=compact_reader,
        ),
        "reading",
    )
    if not advanced:
        require(
            not judge and not hermes and not evidence_first,
            "A remote second opinion or agent needs the Advanced option.",
        )
        return {}
    scope(p)
    actions = ["opening", "reading", "label-left", "label-right"]
    if judge:
        actions += ["opinion"]
    if p["dataset"]:
        actions += ["warehouse"]
    if hermes:
        actions += ["agent-request", "agent-reply"]
    d = {k: ALLOW[k] for k in actions}
    if evidence_first:
        # Each isolated opening sends only one image. Reserve the pinned label ceiling.
        d.update({"first-" + s: ALLOW["label-" + s] for s in ("left", "right")})
    d.update(
        {
            f"{side}-{lane}": EMBED_CEILING
            for side in ("left", "right")
            for lane in ("visual", "message", "joint")
        }
    )
    return d


def bound(body, model):
    pictures = []

    def shorten(x):
        if isinstance(x, dict):
            require(
                not set(x)
                & {
                    "fileData",
                    "uri",
                    "file_data",
                    "cachedContent",
                    "codeExecution",
                    "googleSearch",
                },
                "Inline images only.",
            )
            if "data" in x and ("mimeType" in x or "mime_type" in x):
                require(
                    x.get("mimeType", x.get("mime_type")) == "image/png",
                    "Only PNG images are supported in the pair route.",
                )
                pictures.append(1)
                return {"png": True}
            return {k: shorten(v) for k, v in x.items()}
        if isinstance(x, list):
            return [shorten(y) for y in x]
        return x

    n = len(encode(shorten(body)).encode()) + len(pictures) * 2400 + 640
    require(
        len(pictures) <= 2 and len(encode(body)) <= 21000000,
        "Unsupported request size.",
    )
    if model == EMBED:
        return math.ceil(EMBED_RATE * n) + 80
    if model == DECISION:
        require(body["model"] == DECISION, "Decision model mismatch.")
        return math.ceil(DECISION_RATE * n) + 80
    cfg = body["generationConfig"]
    require(
        cfg.get("candidateCount", 1) == 1 and 0 < cfg["maxOutputTokens"] <= 3200,
        "Bound the generated response.",
    )
    return math.ceil(INPUT * n + OUTPUT * cfg["maxOutputTokens"]) + 100


def generate_config(body, max_tokens=2100, *, model=MODEL):
    require(
        model in (MODEL, COMPACT) and (model != COMPACT or max_tokens == 2100),
        "Unsupported generation settings.",
    )
    cfg = body["generationConfig"]
    cfg.pop("temperature", None)
    cfg.pop("candidateCount", None)
    cfg.update(
        maxOutputTokens=max_tokens,
        thinkingConfig={"thinkingLevel": "MINIMAL" if model == COMPACT else "LOW"},
        mediaResolution="MEDIA_RESOLUTION_MEDIUM",
    )
    return body


def message(data):
    candidates = data.get("candidates", [])
    require(
        len(candidates) == 1 and candidates[0].get("finishReason") == "STOP",
        "Cloud reading is incomplete.",
    )
    return candidates[0]["content"]


def json_answer(data):
    v = decode(
        "".join(
            p["text"]
            for p in message(data)["parts"]
            if "text" in p and not p.get("thought")
        )
    )
    require(isinstance(v, dict), "Expected one structured reading.")
    return v


def within_reserve(value, model, allowance):
    """An omitted counter retains the full reservation. An inconsistent one freezes the pool."""
    if not isinstance(value, dict):
        return False
    if model == "warehouse":
        billed = value.get("totalBytesBilled")
        return billed is None or (
            type(billed) in (int, str)
            and re.fullmatch("[0-9]{1,19}", str(billed)) is not None
            and 0 <= int(billed) <= SEARCH_BYTES
        )
    u = value.get("usage" if model == DECISION else "usageMetadata", {})
    if not isinstance(u, dict):
        return False
    if model == DECISION:
        inp = u.get("total_input_tokens", u.get("total_tokens"))
        total = u.get("total_tokens", inp)
        rate = DECISION_RATE
    else:
        inp = u.get(
            "promptTokenCount", u.get("totalTokenCount") if model == EMBED else None
        )
        total = u.get("totalTokenCount")
        rate = EMBED_RATE if model == EMBED else INPUT
    if total is None and inp is None:
        return not any(
            k in u
            for k in (
                "candidatesTokenCount",
                "thoughtsTokenCount",
                "promptTokenCount",
                "totalTokenCount",
                "total_input_tokens",
                "total_tokens",
            )
        )
    if not (type(total) is int and type(inp) is int and 0 < inp <= total < 10000000):
        return False
    if model in (MODEL, COMPACT):
        for key in ("candidatesTokenCount", "thoughtsTokenCount"):
            if key in u and not (type(u[key]) is int and 0 <= u[key] <= total - inp):
                return False
        if (
            u.get("candidatesTokenCount", 0) + u.get("thoughtsTokenCount", 0)
            > total - inp
        ):
            return False
    return math.ceil(rate * inp + OUTPUT * (total - inp)) <= allowance


class Cloud:
    def __init__(self, log, run, lease, before):
        self.log = log
        self.r = run
        self.lease = lease
        self.before = before
        self.profile = log.profile
        self.auth = {}
        self.plan = decode(log.record(run)["plan"])
        self.limits = self.plan["limits"]
        reader_for(self.plan, "reading")

    def dispatch(self, k, body, model):
        p = self.profile
        if (
            model in (MODEL, COMPACT)
            or k in COMPACT_STEPS
            or k in ("first-left", "first-right")
        ):
            require(
                model == reader_for(self.plan, k),
                "Reader does not match the approved step.",
            )
        warehouse = model == "warehouse"
        if warehouse:
            require(
                k == "warehouse"
                and p["dataset"]
                and body["maximumBytesBilled"] == str(SEARCH_BYTES),
                "Unexpected warehouse request.",
            )
            host = WAREHOUSE
            path = "/bigquery/v2/projects/" + p["project"] + "/queries"
        else:
            host = VERTEX
            path = route(p, model)
            require(
                bound(body, model) <= self.limits[k],
                "This request exceeds its reviewed reserve. Use shorter text or smaller media.",
            )
        frozen = encode(body)

        def before():
            scope(p)
            if host not in self.auth:
                self.auth[host] = getattr(self.log, "cloud_access", access)(
                    p, warehouse
                )
            self.before()
            scope(p)  # Credential acquisition and input checks may span expiry.

        def send():
            raw = post(host, path, decode(frozen), self.auth[host], p["project"])
            if not within_reserve(raw, model, self.limits[k]):
                self.log.close_cloud("usage anomaly")
                raise ValueError(
                    "Reported usage exceeds the approved bounds. Cloud spending has stopped."
                )
            if model in (MODEL, COMPACT):
                require(raw.get("modelVersion") == model, "Unexpected returned model.")
                for c in raw.get("candidates", []):
                    # Persist visible data only. Agent tool calls are handled by a separate text turn.
                    content = c.get("content", {})
                    if "parts" in content:
                        content["parts"] = [
                            {"text": v["text"]}
                            if "text" in v
                            else {"functionCall": v["functionCall"]}
                            for v in content["parts"]
                            if not v.get("thought")
                            and (
                                "text" in v
                                or (k == "agent-request" and "functionCall" in v)
                            )
                        ]
                return {
                    f: raw[f]
                    for f in ("modelVersion", "candidates", "usageMetadata")
                    if f in raw
                }
            if warehouse:
                require(
                    raw.get("jobComplete") is True and not raw.get("pageToken"),
                    "BigQuery results incomplete. Inspect the job.",
                )
                return {
                    f: raw[f]
                    for f in (
                        "rows",
                        "totalBytesBilled",
                        "totalBytesProcessed",
                        "totalRows",
                    )
                    if f in raw
                }
            if model == EMBED:
                return {f: raw[f] for f in ("embedding", "usageMetadata") if f in raw}
            return {f: raw[f] for f in ("answers", "usage") if f in raw}

        return self.log.effect(
            self.r,
            self.lease,
            k,
            [host, path, digest(frozen.encode())],
            send,
            before=before,
            at_reservation=lambda: scope(p),
            meter_model=model,
        )

    def generate(self, k, body):
        model = reader_for(self.plan, k)
        raw = self.dispatch(k, generate_config(body, model=model), model)
        require(raw.get("modelVersion") == model, "Unexpected stored model.")
        return json_answer(raw)


def vector(response):
    record = response["embedding"]
    v = record["values"]
    require(
        len(v) == 3072
        and all(type(i) in (float, int) and math.isfinite(i) for i in v)
        and not record.get("statistics", {}).get("truncated"),
        "Expected a complete 3,072-dimensional embedding.",
    )
    norm = math.hypot(*v)
    require(0 < norm < math.inf, "Invalid vector length.")
    return [x / norm for x in v]


LANES = ("visual", "message", "joint")


def embeddings(cloud, parts):
    data = {}
    for i, side in enumerate(("left", "right")):
        art = parts[2 * i + 1]
        copy = parts[2 * i]["text"].split(" ", 1)[1]
        data[side] = {}
        for lane in LANES:
            text = (
                "task: sentence similarity | query: " + copy
                if lane == "message"
                else copy
            )
            body = {
                "content": {
                    "parts": ([] if lane == "visual" else [{"text": text}])
                    + ([] if lane == "message" else [art])
                }
            }
            data[side][lane] = vector(cloud.dispatch(side + "-" + lane, body, EMBED))
    return data


def search(cloud, records):
    """Compute all lanes for this selected pair and eligible earlier revisions."""
    data = []
    for idx, row in enumerate(records):
        for lane, v in row.items():
            require(lane in LANES, "Unknown search view.")
            data.append(dict(slot=idx, lane=lane, values=v))
    local = {
        (a["slot"], b["slot"], a["lane"]): math.fsum(
            i * j for i, j in zip(a["values"], b["values"], strict=True)
        )
        for a in data
        if a["slot"] < 2
        for b in data
        if a["lane"] == b["lane"] and a["slot"] != b["slot"]
    }
    if cloud.profile["dataset"]:
        sql = """WITH v AS (SELECT CAST(JSON_VALUE(item,'$.slot') AS INT64) AS slot,
            JSON_VALUE(item,'$.lane') AS lane, ARRAY(SELECT CAST(x AS FLOAT64)
            FROM UNNEST(JSON_VALUE_ARRAY(item,'$.values')) AS x WITH OFFSET AS n ORDER BY n) AS vec
            FROM UNNEST(JSON_QUERY_ARRAY(@items)) AS item)
            SELECT a.slot,b.slot,a.lane,1-COSINE_DISTANCE(a.vec,b.vec) AS score
            FROM v a JOIN v b ON a.lane=b.lane WHERE a.slot IN (0,1) AND a.slot!=b.slot"""
        req = dict(
            query=sql,
            location="US",
            useLegacySql=False,
            useQueryCache=False,
            timeoutMs=65000,
            parameterMode="NAMED",
            maximumBytesBilled=str(SEARCH_BYTES),
            maxResults=1000,
            defaultDataset=dict(
                projectId=cloud.profile["project"], datasetId=cloud.profile["dataset"]
            ),
            queryParameters=[
                dict(
                    name="items",
                    parameterType={"type": "STRING"},
                    parameterValue={"value": encode(data)},
                )
            ],
        )
        require(len(encode(req).encode()) < 8500000, "Shorten the search shortlist.")
        reply = cloud.dispatch("warehouse", req, "warehouse")
        scores = {}
        for row in reply["rows"]:
            a, b, lane, value = [x["v"] for x in row["f"]]
            scores[int(a), int(b), lane] = float(value)
        require(
            len(reply["rows"]) == len(local)
            and set(scores) == set(local)
            and all(abs(scores[key] - val) < 1e-8 for key, val in local.items()),
            "Warehouse ranks disagree with local arithmetic.",
        )
    else:
        scores = local
    return [
        {
            lane: [
                dict(slot=j, similarity=round(scores[i, j, lane], 6))
                for j in sorted(
                    (j for j in range(len(records)) if j != i),
                    key=lambda j: (-scores[i, j, lane], j),
                )[:3]
            ]
            for lane in LANES
        }
        for i in range(2)
    ]
