"""A made-up Meta that answers the kit's reads. No real account, token or network.

It stands in for http.client.HTTPSConnection, so tests see every request the kit makes.
"""

import io
import json
from datetime import date, timedelta
from urllib.parse import parse_qs, urlsplit

from PIL import Image, ImageDraw

TOKEN = "EAAmadeUpTokenForTestsOnly000000000000"
PIXELS = "scontent.xx.fbcdn.net"


def ad_id(n):
    return f"88000000000{n:03d}"


def picture(n, size=(400, 500)):
    image = Image.new("RGB", size, (30 + n * 37 % 200, 60 + n * 53 % 180, 90))
    ImageDraw.Draw(image).rectangle((40, 60 + n, 200, 300), fill=(240, 230, 200))
    out = io.BytesIO()
    image.save(out, "PNG")
    return out.getvalue()


def image_hash(n):
    return f"{n:032x}"


def creative(n, **changes):
    """A single picture, the way Meta describes it."""
    link = {
        "message": f"Words above ad {n}.",
        "name": f"Headline {n}",
        "link": "https://harbour.kilnleaf.example/classes",
        "image_hash": image_hash(n),
        "call_to_action": {"type": "LEARN_MORE"},
    }
    link.update(changes)
    return {"id": f"77{n:013d}", "object_story_spec": {"link_data": link}}


def ad(n, content=None, **changes):
    return {
        "id": ad_id(n),
        "name": f"Made-up ad {n}",
        "effective_status": "ACTIVE",
        "campaign": {"name": "Autumn", "objective": "OUTCOME_TRAFFIC"},
        "adset": {"name": "West"},
        "creative": content or creative(n),
        **changes,
    }


def placed(n, story, *, words=None, **changes):
    """An ad with one picture for the feed and another one for stories."""
    label = lambda name: [{"name": name}]
    bodies = [{"text": f"Words above ad {n}.", "adlabels": label("feed-words")}]
    if words:
        bodies.append({"text": words, "adlabels": label("story-words")})
    rules = [
        {
            "customization_spec": {
                "publisher_platforms": ["facebook", "instagram"],
                "facebook_positions": ["story"],
                "instagram_positions": ["story"],
            },
            "image_label": {"name": "story"},
            "body_label": {"name": "story-words" if words else "feed-words"},
            "priority": 1,
        },
        {
            "customization_spec": {
                "publisher_platforms": ["facebook", "instagram"],
                "facebook_positions": ["feed"],
                "instagram_positions": ["stream"],
            },
            "image_label": {"name": "feed"},
            "body_label": {"name": "feed-words"},
            "priority": 2,
        },
    ]
    feed = {
        "images": [
            {"hash": image_hash(story), "adlabels": label("story")},
            {"hash": image_hash(n), "adlabels": label("feed")},
        ],
        "bodies": bodies,
        "titles": [{"text": f"Headline {n}"}],
        "link_urls": [{"website_url": "https://harbour.kilnleaf.example/classes"}],
        "call_to_action_types": ["LEARN_MORE"],
        "optimization_type": "PLACEMENT",
        "asset_customization_rules": rules,
        **changes,
    }
    return {"id": f"77{n:013d}", "asset_feed_spec": feed}


def everywhere(n, story, column, search):
    """An ad with a picture of its own for the feed, stories, right column and search."""
    content = placed(n, story)
    feed = content["asset_feed_spec"]
    for place, (picture_n, where) in enumerate(
        ((column, "right_hand_column"), (search, "search")), 3
    ):
        feed["images"].append(
            {"hash": image_hash(picture_n), "adlabels": [{"name": where}]}
        )
        feed["asset_customization_rules"].append(
            {
                "customization_spec": {
                    "publisher_platforms": ["facebook"],
                    "facebook_positions": [where],
                },
                "image_label": {"name": where},
                "body_label": {"name": "feed-words"},
                "priority": place,
            }
        )
    return content


class FakeMeta:
    """`fail` maps part of a path to (status, error code), for one request each."""

    def __init__(self, ads=None, days=30, quiet=()):
        self.ads = {row["id"]: row for row in ads or [ad(n) for n in range(1, 13)]}
        self.accounts = [self.account(1, "Kilnleaf Studio")]
        self.pictures = {image_hash(n): picture(n) for n in range(1, 60)}
        self.quiet = set(quiet)  # (ad, day number) where Meta leaves clicks out
        self.silent = set()  # Ads where Meta never says anything about clicks
        self.extra, self.most = 0, 50  # Unlisted spend, and ads Meta answers at once.
        self.unpriced = set()  # Ads whose rows have no spend.
        self.actions = {}  # A type of result, and how many an ad had on a day.
        self.views, self.unlisted = set(), {}  # Only seen, and of ads not listed.
        self.names = {}  # Custom conversions by their number.
        # How far people watched a video: five numbers for a day. Then what only the
        # total holds, and Meta's number for a refusal of just these fields.
        self.films, self.hidden, self.no_films = {}, 0, None
        self.requests, self.fail = [], {}
        self.headers = {}

    @staticmethod
    def account(n, name, **changes):
        return {
            "id": f"act_66{n:010d}",
            "account_id": f"66{n:010d}",
            "name": name,
            "currency": "USD",
            "timezone_name": "America/Vancouver",
            "account_status": 1,
            **changes,
        }

    def clicks(self, ident, day):
        return 0 if (ident, day.day) in self.quiet else 10 + int(ident[-3:])

    def connection(self, host, port=None, timeout=None, **_):
        return _Connection(self, host)

    def answer(self, method, host, target, headers):
        link = urlsplit(target)
        query = {k: v[0] for k, v in parse_qs(link.query).items()}
        self.requests.append((method, host, target, dict(headers)))
        for part, (status, code) in list(self.fail.items()):
            if part in link.path:
                del self.fail[part]
                error = {"message": "Private words from Meta", "code": code}
                return status, json.dumps({"error": error}).encode()
        if host == PIXELS:
            return 200, self.pictures[link.path.strip("/").split(".")[0]]
        assert host == "graph.facebook.com", host
        assert headers.get("Authorization") == "Bearer " + TOKEN
        if self.no_films and "video_p25" in query.get("fields", ""):
            error = {"message": "Private words from Meta", "code": self.no_films}
            return 400, json.dumps({"error": error}).encode()
        path = link.path.split("/", 2)[2]
        if len(query.get("ids", "").split(",")) > self.most:
            error = {"message": "Private words from Meta", "code": 1}
            return 500, json.dumps({"error": error}).encode()
        return 200, json.dumps(self.graph(path, query)).encode()

    def graph(self, path, query):
        if path == "me/adaccounts":
            return self.page(self.accounts, query)
        if path.endswith("/adimages"):
            hashes = json.loads(query["hashes"])
            return self.page(
                [
                    {"hash": h, "url": f"https://{PIXELS}/{h}.png?temporary=1"}
                    for h in hashes
                    if h in self.pictures
                ],
                query,
            )
        if path.endswith("/customconversions"):
            rows = [{"id": i, "name": name} for i, name in self.names.items()]
            return self.page(rows, query)
        if path.endswith("/insights"):
            return self.page(self.insights(query), query)
        if "ids" in query:
            return {i: self.ads[i] for i in query["ids"].split(",") if i in self.ads}
        raise AssertionError(path)

    def insights(self, query):
        span = json.loads(query["time_range"])
        first, last = (date.fromisoformat(span[k]) for k in ("since", "until"))
        days = [first + timedelta(n) for n in range((last - first).days + 1)]
        if query["level"] == "account":
            spend = 10.5 * len(days) * len(self.ads) + self.extra
            row = {"spend": f"{spend:.2f}"}
            self.count(row, query, self.ads, days, self.unlisted)
            return [row] if self.ads else []
        rows = []
        for ident in self.ads:
            groups = [[d] for d in days] if "time_increment" in query else [days]
            for group in groups:
                clicks = sum(self.clicks(ident, d) for d in group)
                row = {
                    "ad_id": ident,
                    "date_start": group[0].isoformat(),
                    "date_stop": group[-1].isoformat(),
                    "spend": f"{10.5 * len(group):.2f}",
                    "impressions": str(1000 * len(group)),
                    "account_currency": "USD",
                }
                if ident in self.unpriced:
                    row.pop("spend")
                if clicks and ident not in self.silent:
                    row["outbound_clicks"] = [
                        {"action_type": "outbound_click", "value": str(clicks)}
                    ]
                self.count(row, query, [ident], group)
                if "video_p25" in query["fields"] and ident in self.films:
                    self.watch(row, ident, group, "time_increment" in query)
                rows.append(row)
        return rows

    def count(self, row, query, idents, days, more=()):
        """Meta's own total, and beside it the window that was asked for."""
        if "action_attribution_windows" not in query:
            return
        windows = json.loads(query["action_attribution_windows"])
        for kind, many in self.actions.items():
            n = sum(many(int(i[-3:]), day) for i in idents for day in days)
            n += dict(more).get(kind, 0)
            if n:
                entry = {"action_type": kind, "value": str(n * 2 + 1)}
                if kind not in self.views:
                    entry |= {window: str(n) for window in windows}
                field = "conversions" if "_custom." in kind else "actions"
                row.setdefault(field, []).append(entry)

    def watch(self, row, ident, days, daily):
        """Like Meta, it leaves a zero out."""
        far = [f"video_p{n}_watched_actions" for n in (25, 50, 75, 100)]
        for field, many in zip(["actions", *far], zip(*map(self.films[ident], days))):
            if n := sum(many) + (0 if daily else self.hidden):
                entry = {"action_type": "video_view", "value": str(n)}
                row.setdefault(field, []).insert(0, entry)
        row.setdefault("actions", []).append({"action_type": "like", "value": "7"})

    @staticmethod
    def page(rows, query):
        """Two short pages, with the kind of link that carries a token."""
        start, size = int(query.get("after", 0)), int(query.get("limit", 25))
        size = min(size, 100)
        reply = {"data": rows[start : start + size]}
        if start + size < len(rows):
            reply["paging"] = {
                "cursors": {"after": str(start + size)},
                "next": "https://graph.facebook.com/next?access_token=" + TOKEN,
            }
        return reply


class _Connection:
    def __init__(self, meta, host):
        self.meta, self.host = meta, host

    def request(self, method, target, body=None, headers=None):
        assert body is None
        self.status, self.body = self.meta.answer(
            method, self.host, target, headers or {}
        )

    def getresponse(self):
        return self

    def read(self, size=-1):
        return self.body[:size] if size and size > 0 else self.body

    def getheader(self, name, default=None):
        return self.meta.headers.get(name, default)

    def close(self):
        pass
