"""Read the ads of one Meta ad account into the folder that add-ads takes. GET only."""

import http.client
import io
import json
import os
import re
from collections import Counter
from datetime import date, datetime, timedelta
from decimal import Decimal
from urllib.parse import urlencode, urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from PIL import Image

from .ad_store import LIMIT

VERSION = "v27.0"
HOST = "graph.facebook.com"
PICTURE_HOSTS = (".fbcdn.net", ".cdninstagram.com")
MAX_JSON, MAX_PICTURE = 32 * 1024 * 1024, 40 * 1024 * 1024
MAX_DAYS = 90
LONGEST = 2000  # The most words of one ad the kit holds, in characters.
TYPES = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp", "GIF": ".gif"}
AD_FIELDS = (
    "name,effective_status,created_time,campaign{name,objective},adset{name},creative{id,body,title,"
    "call_to_action_type,link_url,image_hash,image_url,video_id,object_story_spec,"
    "asset_feed_spec}"
)
DAY_FIELDS = "ad_id,date_start,spend,impressions,outbound_clicks"
# Results count by one window, asked for by name. Meta's own default can also count
# people who only saw the ad, and it differs from one ad set to the next.
WINDOW, RULE = "7d_click", "7-day click"
RESULT_FIELDS = "actions,conversions"
# How far people watched. Meta calls a 3-second play a video view.
PLAYS = "video_view"
FILM_FIELDS = tuple(f"video_p{far}_watched_actions" for far in (25, 50, 75, 100))
CUSTOM = "offsite_conversion.custom."
OWN_EVENT = "offsite_conversion.fb_pixel_custom."
# Types that mean the same thing share a line. The first one Meta gives counts.
RESULTS = {
    "Leads, website and Meta together": ("lead",),
    "Website leads": ("offsite_conversion.fb_pixel_lead",),
    "Leads on Facebook and Instagram": ("onsite_conversion.lead_grouped",),
    "Purchases, all kinds": ("omni_purchase", "purchase"),
    "Website purchases": ("offsite_conversion.fb_pixel_purchase",),
    "Registrations, all kinds": ("omni_complete_registration", "complete_registration"),
    "Website registrations": ("offsite_conversion.fb_pixel_complete_registration",),
    "Appointments": ("schedule_total",),
    "Applications": ("submit_application_total",),
    "Contacts": ("contact_total",),
    "Subscriptions": ("subscribe_total",),
    "Trials started": ("start_trial_total",),
    "Donations": ("donate_total",),
    "Conversations started": ("onsite_conversion.messaging_conversation_started_7d",),
    "App installs": ("omni_app_install", "mobile_app_install"),
    "Checkouts started": ("omni_initiated_checkout", "initiate_checkout"),
    "Added to cart": ("omni_add_to_cart", "add_to_cart"),
    "All your own website events": ("offsite_conversion.fb_pixel_custom",),
}
ADS = ("Ad ID", "Ad name", "Campaign", "Ad set", "Status", "Headline", "Post text")
ADS += ("Button", "Link", "Files", "Other placements", "Card headlines", "Format")
ADS += ("Goal", "Created")
LIMITS = {4, 17, 32, 613, *range(80000, 80015)}
SAVED = {*TYPES.values(), ".jpeg", ".mp4"}
SAY = {
    "token": "Your Meta token no longer works. Make a new one and paste it in the token"
    " file in place of the old one.",
    "access": "Your Meta token isn’t allowed to read these ads. Make one with the"
    " ads_read permission, for a person or system user who can see the ad account.",
    "busy": "Meta couldn’t answer just now. Please try again in a few minutes.",
    "offline": "I couldn’t reach Meta. Check your internet connection and try again.",
    "odd": "Meta answered in a way the kit doesn’t know. Nothing was changed. You can"
    " use another way to bring in your ads for now.",
}


class Refused(Exception):
    """Holds only the kit's own words and Meta's error number, never its text or the token."""

    code = 0

    def __init__(self, kind, say=None):
        super().__init__(kind)
        self.kind, self.say = kind, say or SAY[kind]


class _TooMuch(Refused):
    pass


def _get(host, target, headers, most):
    """One direct HTTPS read. It follows no redirect."""
    link = None
    try:
        link = http.client.HTTPSConnection(host, timeout=60)
        link.request("GET", target, headers=headers)
        reply = link.getresponse()
        body = reply.read(most + 1)
        return reply.status, body, reply.getheader("X-Business-Use-Case-Usage")
    except (OSError, http.client.HTTPException):
        raise Refused("offline") from None
    finally:
        if link:
            link.close()


def _wait(usage):
    """How long Meta says to wait, in a sentence."""
    try:
        minutes = max(
            int(row["estimated_time_to_regain_access"])
            for rows in json.loads(usage).values()
            for row in rows
        )
    except (TypeError, ValueError, KeyError, AttributeError):
        minutes = 0
    time = "about an hour" if minutes < 1 else f"{minutes} minutes"
    time = "1 minute" if minutes == 1 else time
    return f"Meta limits how often anyone can ask. Please wait {time} and try again."


def _refusal(status, body, usage):
    try:
        code = int(json.loads(body)["error"]["code"])
    except (ValueError, KeyError, TypeError):
        code = 0
    found = _reason(status, code, usage)
    found.code = code
    return found


def _reason(status, code, usage):
    if code in (102, 190) or (status == 401 and not code):
        return Refused("token")
    if code in (3, 10) or 200 <= code <= 299:
        return Refused("access")
    if code in LIMITS or status == 429:
        return Refused("wait", _wait(usage))
    if code in (1, 2) or status >= 500:
        return _TooMuch("busy")
    return Refused("odd")


class Reader:
    def __init__(self, token):
        self._headers = {
            "Authorization": "Bearer " + token,
            "Accept": "application/json",
        }
        version = os.environ.get("META_API_VERSION", VERSION)
        self.version = version if re.fullmatch(r"v\d{2}\.0", version) else VERSION

    def ask(self, path, **query):
        target = f"/{self.version}/{path}?{urlencode(query)}"
        status, body, usage = _get(HOST, target, self._headers, MAX_JSON)
        if status != 200:
            raise _refusal(status, body, usage)
        try:
            reply = json.loads(body)
        except ValueError:
            reply = None
        if not isinstance(reply, dict) or "error" in reply:
            raise _refusal(status, body, usage)
        return reply

    def pages(self, path, **query):
        """Every row. Meta's own link to the next page holds the token, so skip it."""
        rows, seen = [], set()
        while True:
            reply = self.ask(path, **query)
            rows += [row for row in reply.get("data") or [] if isinstance(row, dict)]
            paging = reply.get("paging") or {}
            after = (paging.get("cursors") or {}).get("after")
            if not paging.get("next"):
                return rows
            if not after or after in seen:
                raise Refused("odd")
            seen.add(after)
            query["after"] = after

    def accounts(self):
        """The ad accounts this token can see, and which of them are open."""
        fields = "name,account_id,currency,timezone_name,account_status"
        rows = self.pages("me/adaccounts", fields=fields, limit=100)
        names = Counter(str(r.get("name") or "").casefold() for r in rows)
        found = []
        for row in rows:
            ident = re.sub(r"\D", "", str(row.get("account_id") or row.get("id")))
            name = str(row.get("name") or "").strip()
            if names[name.casefold()] > 1 or not name:
                name = f"{name} (number ends in {ident[-4:]})".strip()
            found.append(
                dict(
                    id=ident,
                    name=name,
                    currency=row.get("currency") or "",
                    timezone=row.get("timezone_name") or "UTC",
                    open=row.get("account_status") == 1,
                )
            )
        return found

    def days(self, account, first, last, daily=True, counted=False, films=False):
        """Results for each ad, in smaller pieces if Meta finds it too much."""
        query = dict(
            level="ad",
            fields=DAY_FIELDS,
            time_range=json.dumps({"since": str(first), "until": str(last)}),
            limit=500,
        )
        if counted:
            query["fields"] += "," + RESULT_FIELDS
            query["action_attribution_windows"] = json.dumps([WINDOW])
        if films:
            query["fields"] = ",".join(("ad_id,date_start,actions", *FILM_FIELDS))
        if daily:
            query["time_increment"] = 1
        try:
            return self.pages(f"act_{account}/insights", **query)
        except _TooMuch:
            if not daily or first == last:
                raise
        middle = first + (last - first) // 2
        more = dict(counted=counted, films=films)
        return self.days(account, first, middle, **more) + self.days(
            account, middle + timedelta(1), last, **more
        )

    def total(self, account, first, last):
        """What the whole account spent, with ads Meta leaves out of the list."""
        rows = self.pages(
            f"act_{account}/insights",
            level="account",
            fields="spend",
            time_range=json.dumps({"since": str(first), "until": str(last)}),
        )
        return sum(Decimal(str(row.get("spend") or 0)) for row in rows)

    def counted(self, account, first, last):
        """How often each type of result happened in the whole account."""
        try:
            rows = self.pages(
                f"act_{account}/insights",
                level="account",
                fields=RESULT_FIELDS,
                time_range=json.dumps({"since": str(first), "until": str(last)}),
                action_attribution_windows=json.dumps([WINDOW]),
            )
        except _TooMuch:
            if first == last:
                raise
            middle = first + (last - first) // 2
            parts = (first, middle), (middle + timedelta(1), last)
            one, two = (self.counted(account, *part) for part in parts)
            return dict(Counter(one) + Counter(two))
        found = {}
        for row in rows:
            for kind in _kinds(row):
                found[kind] = found.get(kind, 0) + _count(row, kind)
        return found

    def custom_names(self, account):
        """What someone called their own conversions, if Meta says it."""
        try:
            rows = self.pages(
                f"act_{account}/customconversions", fields="id,name", limit=100
            )
        except Refused as exc:
            if exc.kind in ("token", "wait", "offline"):
                raise
            return {}
        return {str(r.get("id")): str(r.get("name") or "") for r in rows}

    def ads(self, idents):
        """What each ad says now. One ad Meta can't show doesn't stop the others."""
        try:
            reply = self.ask("", ids=",".join(idents), fields=AD_FIELDS)
            return {k: v for k, v in reply.items() if isinstance(v, dict)}
        except Refused as exc:
            if exc.kind != "odd" and not isinstance(exc, _TooMuch):
                raise
            if len(idents) == 1:
                if isinstance(exc, _TooMuch):
                    raise
                return {}
        half = len(idents) // 2
        return self.ads(idents[:half]) | self.ads(idents[half:])

    def links(self, account, hashes):
        """Where the pictures are now. These links stop working after a while."""
        found = {}
        for start in range(0, len(hashes), 50):
            rows = self.pages(
                f"act_{account}/adimages",
                hashes=json.dumps(hashes[start : start + 50]),
                fields="hash,url",
                limit=50,
            )
            found |= {
                row["hash"]: row["url"]
                for row in rows
                if row.get("url") and row.get("hash")
            }
        return found


def _picture(url):
    """A picture from Meta's own servers, asked without the token."""
    link = urlsplit(url or "")
    host = link.hostname or ""
    if link.scheme != "https" or link.port or not host.endswith(PICTURE_HOSTS):
        return None
    target = (link.path or "/") + ("?" + link.query if link.query else "")
    try:
        status, body, _ = _get(host, target, {"Accept": "image/*"}, MAX_PICTURE)
        if status != 200 or len(body) > MAX_PICTURE:
            return None
        with Image.open(io.BytesIO(body)) as image:
            kind = TYPES.get(image.format)
            image.verify()
    except (Refused, OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        return None
    return (kind, body) if kind else None


def _button(action):
    """LEARN_MORE becomes Learn more, the way people see it."""
    kind = (action or {}).get("type") or ""
    if kind in ("", "NO_BUTTON"):
        return "none"
    return kind.replace("_", " ").capitalize()


def _link(*places):
    for place in places:
        if place:
            return place
    return ""


def _site(link):
    """A web address the kit can keep, or none for a phone number and the like."""
    if not link:
        return ""
    try:
        host = (urlsplit(link).hostname or "").encode("idna").decode()
    except (ValueError, UnicodeError):
        host = ""
    good = re.fullmatch(r"[a-z0-9-]+(\.[a-z0-9-]+)+", host)
    if not good or not re.match("https?:", link):
        return "none"
    return link if link.isascii() else "https://" + host


def _one(rows, key):
    """The only value in a list of choices, None if there are several."""
    values = {str(r.get(key)) for r in rows or [] if r.get(key)}
    return None if len(values) > 1 else next(iter(values), "")


def _is_place(key):
    return key == "publisher_platforms" or key.endswith("_positions")


def _where(spec):
    """How close a placement rule is to the feed. Nothing for a rule by age or so."""
    if not isinstance(spec, dict) or not all(map(_is_place, spec)):
        return None
    apps = spec.get("publisher_platforms") or []
    near = (
        "feed" in (spec.get("facebook_positions") or []),
        "stream" in (spec.get("instagram_positions") or []),
        "facebook" in apps and not spec.get("facebook_positions"),
        "instagram" in apps and not spec.get("instagram_positions"),
        not spec,
    )
    return near.index(True) if True in near else len(near)


FEED = {
    "text": ("bodies", "text", "body_label"),
    "title": ("titles", "text", "title_label"),
    "image": ("images", "hash", "image_label"),
    "clip": ("videos", "video_id", "video_label"),
    "site": ("link_urls", "website_url", "link_url_label"),
}


def _placements(feed):
    """What each placement shows, the feed first. None if Meta picks the mix."""
    rules = feed.get("asset_customization_rules") or []
    kind = feed.get("optimization_type") or "PLACEMENT"
    if not rules or kind not in ("PLACEMENT", "ASSET_CUSTOMIZATION"):
        return None
    specs = [
        r.get("customization_spec") if isinstance(r, dict) else None for r in rules
    ]
    if not all(isinstance(spec, dict) for spec in specs):
        return None
    # A setting with one value everywhere, such as an age, doesn't choose anything.
    values = {}
    for key, value in ((k, v) for spec in specs for k, v in spec.items()):
        if value not in values.setdefault(key, []):
            values[key].append(value)
    kept = {k for k, found in values.items() if _is_place(k) or len(found) > 1}
    if len(rules) > 1:
        specs = [{k: v for k, v in spec.items() if k in kept} for spec in specs]
    if any(spec in specs[:n] for n, spec in enumerate(specs)):
        return None  # Two rules for one place, so Meta picks.
    shown = []
    for place, rule in enumerate(rules):
        near = _where(specs[place])
        if near is None:
            return None
        found = {}
        for key, (many, value, label) in FEED.items():
            name = (rule.get(label) or {}).get("name")
            film = {"image": "video_label", "clip": "image_label"}.get(key)
            if film and not name and rule.get(film):
                found[key] = ""  # This place has a picture or a video, not both.
                continue
            rows = [
                row
                for row in feed.get(many) or []
                if not name
                or name in [tag.get("name") for tag in row.get("adlabels") or []]
            ]
            found[key] = _one(rows, value)
            if found[key] is None or (name and not (found[key] if film else rows)):
                return None
        first = rule.get("priority")
        shown.append((near, first if isinstance(first, int) else place, place, found))
    shown.sort(key=lambda row: row[:3])
    return [found for *_, found in shown]


def describe(creative):
    """The words of an ad, its format and where its files are."""
    spec = creative.get("object_story_spec") or {}
    feed = creative.get("asset_feed_spec") or {}
    link, video = spec.get("link_data") or {}, spec.get("video_data") or {}
    photo = spec.get("photo_data") or {}
    mixed = dict(format="mixed", headline="", text="", button="", link="", files=[])
    if spec.get("template_data"):
        return mixed
    own = str(creative.get("id") or "")

    def picture(n=1, hashed=None, url=None):
        named = hashed if re.fullmatch("[a-f0-9]{32}", hashed or "") else ""
        return dict(name=named or f"creative-{own}-{n}", hash=named, url=url)

    def film(ident):
        return dict(name=f"video-{re.sub(r'[^0-9]', '', str(ident))}", video=True)

    cards = link.get("child_attachments") or []
    if feed:
        every = _placements(feed)
        found = (
            every[0]
            if every
            else {k: _one(feed.get(v[0]), v[1]) for k, v in FEED.items()}
        )
        text, title, image, clip, site = found.values()
        words = {tuple(p[k] for k in ("text", "title", "site")) for p in every or []}
        rest = dict.fromkeys((p["image"], p["clip"]) for p in every or [])
        others = [
            film(also) if also else picture(n, hashed)
            for n, (hashed, also) in enumerate(rest, 1)
            if (hashed or also) and (hashed, also) != (image, clip)
        ]
        buttons = set(feed.get("call_to_action_types") or [])
        several = None in (text, title, image, clip, site) or len(buttons) > 1
        if several or (image and clip):
            return mixed
        if (text or title or image or clip) and not (len(cards) > 1 and not clip):
            kind = next(iter(buttons), creative.get("call_to_action_type"))
            hashed = image or link.get("image_hash") or creative.get("image_hash")
            clip = clip or video.get("video_id")
            kinds = "video" if clip else "image"
            return dict(
                format="by placement" if len(words) > 1 else kinds,
                others=others,
                headline=title or link.get("name") or video.get("title") or "",
                text=text or link.get("message") or video.get("message") or "",
                button=_button({"type": kind}) if kind else "",
                link=site or link.get("link") or "",
                files=[film(clip) if clip else picture(1, hashed)],
            )
    if video:
        action = video.get("call_to_action") or {}
        value = action.get("value") or {}
        return dict(
            format="video",
            headline=video.get("title") or "",
            text=video.get("message") or "",
            button=_button(action),
            link=_link(value.get("link"), creative.get("link_url")) or "none",
            files=[film(video.get("video_id"))],
        )
    if len(cards) > 1:
        names = [str(card.get("name") or "").strip() for card in cards]
        action = link.get("call_to_action") or cards[0].get("call_to_action")
        return dict(
            format="carousel",
            headline=link.get("name") or names[0],
            text=link.get("message") or "",
            button=_button(action),
            link=_link(link.get("link"), cards[0].get("link")),
            files=[
                film(card["video_id"])
                if card.get("video_id")
                else picture(n, card.get("image_hash"), card.get("picture"))
                for n, card in enumerate(cards, 1)
            ],
            cards=names if all(names) and not any("|" in n for n in names) else [],
        )
    if link:
        return dict(
            format="image",
            headline=link.get("name") or "",
            text=link.get("message") or "",
            button=_button(link.get("call_to_action")),
            link=link.get("link") or "",
            files=[
                picture(
                    1,
                    link.get("image_hash") or creative.get("image_hash"),
                    link.get("picture") or creative.get("image_url"),
                )
            ],
        )
    if photo:
        return dict(
            format="image",
            headline="none",
            text=photo.get("caption") or "",
            button="none",
            link="none",
            files=[picture(1, photo.get("image_hash"), photo.get("url"))],
        )
    # An older post that was turned into an ad. Leave what Meta doesn't say empty.
    kind, clip = creative.get("call_to_action_type"), creative.get("video_id")
    return dict(
        format="video" if clip else "image",
        headline=creative.get("title") or "",
        text=creative.get("body") or "",
        button=_button({"type": kind}) if kind else "",
        link=creative.get("link_url") or "",
        files=[
            film(clip)
            if clip
            else picture(1, creative.get("image_hash"), creative.get("image_url"))
        ],
    )


def period(days, today):
    """The last completed days before today, in the account's own timezone."""
    last = date.fromisoformat(today) - timedelta(1)
    return last - timedelta(days - 1), last


def _clicks(row):
    values = [r.get("value") for r in row.get("outbound_clicks") or []]
    return sum(int(v) for v in values) if values else None


def _kinds(row):
    """The types of result in a row that have a number for the chosen window."""
    entries = [e for key in ("actions", "conversions") for e in row.get(key) or []]
    return dict.fromkeys(e["action_type"] for e in entries if WINDOW in e)


def _count(row, kind):
    """One type in one window. Meta can list a type in both fields, so take it once."""
    for key in ("actions", "conversions"):
        for entry in row.get(key) or []:
            if entry.get("action_type") == kind and WINDOW in entry:
                many = Decimal(str(entry[WINDOW]))
                if many != int(many):
                    raise ValueError("Expected a whole number of results")
                return int(many)
    return None


def _called(text):
    """A name that fits in a column title, without a long number in it."""
    text = re.sub(r"[0-9]{8,}", "…", re.sub(r"[()\s]+", " ", text))
    return text.strip()[:60].strip()


def kinds(reader, account, days, today):
    """The results this account has, by plain name, with how many there were."""
    try:
        found = reader.counted(account["id"], *period(days, today))
    except (KeyError, TypeError, ValueError, ArithmeticError):
        raise Refused("odd") from None
    found = {kind: many for kind, many in found.items() if many}
    listed = []
    for name, types in RESULTS.items():
        kind = next((t for t in types if t in found), None)
        if kind:
            listed.append(dict(type=kind, name=name, total=found[kind]))
    own = [k for k in found if k.startswith((CUSTOM, OWN_EVENT))]
    names = {}
    if any(kind.startswith(CUSTOM) for kind in own):
        names = reader.custom_names(account["id"])
    said = {}
    for kind in own:
        ident = kind.removeprefix(CUSTOM).removeprefix(OWN_EVENT)
        said[kind] = _called(names.get(ident) or "" if CUSTOM in kind else ident)
    often = Counter(name.casefold() for name in [*said.values(), *RESULTS])
    for kind, name in sorted(said.items(), key=lambda pair: -found[pair[0]]):
        if not name or often[name.casefold()] > 1:
            name = f"{name or 'Your own conversion'}, number ending {kind[-4:]}"
        listed.append(dict(type=kind, name=name, total=found[kind]))
    return listed


def _add_results(reader, account, first, last, rows, kind):
    """Put one type of result in every row. An empty one is only zero with proof."""
    known = {(row["id"], row["day"]): row for row in rows}
    added, whole = Counter(), {}
    for row in rows:
        row["leads"] = None
    for r in reader.days(account["id"], first, last, counted=True):
        key = str(r["ad_id"]), date.fromisoformat(r["date_start"]).isoformat()
        many = _count(r, kind)
        if key not in known:
            if not many:
                continue
            # A result can come in after the ad stopped, on a day without a view.
            known[key] = _row(r)
            rows.append(known[key])
        known[key]["leads"] = many
        added[key[0]] += many or 0
    empty = {row["id"] for row in rows if row["leads"] is None}
    if not empty:
        return
    # An ad without one result has no total either. Then the account's total can prove
    # it: if the ads that have results add up to it, the others have none.
    if sum(added.values()) == reader.counted(account["id"], first, last).get(kind):
        proven = empty
    else:
        try:
            totals = reader.days(account["id"], first, last, daily=False, counted=True)
        except _TooMuch:
            totals = []  # Then nothing is proven, and the empty days stay empty.
        for r in totals:
            whole[str(r["ad_id"])] = _count(r, kind)
        proven = {i for i in empty if whole.get(i) and whole[i] == added[i]}
    for row in rows:
        if row["leads"] is None and row["id"] in proven:
            row["leads"] = 0


def _plays(r):
    """3-second plays, and plays to a quarter, half, three quarters and the end."""
    views = [e for e in r.get("actions") or [] if e.get("action_type") == PLAYS]
    found = [views, *(r.get(field) or [] for field in FILM_FIELDS)]
    return [sum(int(e["value"]) for e in rows) if rows else None for rows in found]


def _add_plays(reader, account, first, last, rows, films):
    """Put how far people watched in the rows of the videos. Empty is only zero with proof."""
    known = {(row["id"], row["day"]): row for row in rows if row["id"] in films}
    added, found = Counter(), {}
    for r in reader.days(account["id"], first, last, films=True):
        key = str(r["ad_id"]), date.fromisoformat(r["date_start"]).isoformat()
        if key in known:
            found[key] = _plays(r)
            for n, many in enumerate(found[key]):
                added[key[0], n] += many or 0
    whole = {}
    if any(None in found.get(key, [None]) for key in known):
        try:
            totals = reader.days(account["id"], first, last, daily=False, films=True)
        except _TooMuch:
            totals = []  # Then nothing is proven, and the empty days stay empty.
        whole = {str(r["ad_id"]): _plays(r) for r in totals}
    for key, row in known.items():
        total = whole.get(key[0]) or [None] * 5
        row["video"] = [
            0 if many is None and total[n] and total[n] == added[key[0], n] else many
            for n, many in enumerate(found.get(key) or [None] * 5)
        ]


def _row(r):
    return dict(
        id=str(r["ad_id"]),
        day=date.fromisoformat(r["date_start"]).isoformat(),
        spend=r.get("spend", ""),
        impressions=r.get("impressions", ""),
        clicks=_clicks(r),
    )


def _results(reader, account, first, last, kind=None):
    """Daily rows. Meta leaves a zero out, so only an ad's own total proves one."""
    rows = [_row(r) for r in reader.days(account["id"], first, last)]
    if kind:
        _add_results(reader, account, first, last, rows, kind)
    if any(row["clicks"] is None for row in rows):
        whole = reader.days(account["id"], first, last, daily=False)
        totals = {str(r["ad_id"]): _clicks(r) for r in whole}
        added = Counter()
        for row in rows:
            added[row["id"]] += row["clicks"] or 0
        for row in rows:
            total = totals.get(row["id"])
            if row["clicks"] is None and total and added[row["id"]] == total:
                row["clicks"] = 0
    return rows


def fetch(reader, account, media, days, today, kind=None):
    """Everything for the folder: the ads, their results and what couldn't be saved."""
    if not re.fullmatch("[A-Z]{3}", account["currency"]):
        raise Refused("odd")
    first, last = period(days, today)
    try:
        results = _results(reader, account, first, last, kind)
    except (KeyError, TypeError, ValueError, ArithmeticError):
        raise Refused("odd") from None
    whole = reader.total(account["id"], first, last) if results else 0
    spent = Counter()
    for row in results:
        spent[row["id"]] += float(row["spend"] or 0)
    idents = [ident for ident, _ in spent.most_common()]
    if len(idents) > LIMIT:
        raise Refused(
            "many",
            f"{len(idents)} ads ran in these {days} days, and one workspace holds"
            f" {LIMIT}. I can try the last 7 days.",
        )
    found = {}
    for start in range(0, len(idents), 50):
        found |= reader.ads(idents[start : start + 50])
    ads = [
        (i, found[i], describe(found[i].get("creative") or {}))
        for i in idents
        if i in found
    ]
    missing = _files(reader, account, media, ads)
    films, unwatched = {i for i, _, said in ads if said["format"] == "video"}, False
    if films:
        try:
            _add_plays(reader, account, first, last, results, films)
        except (Refused, KeyError, TypeError, ValueError):
            unwatched = True  # Everything else is here, so this doesn't stop the load.
    rows, cut = [], []
    for ident, ad, said in ads:
        for key in ("headline", "text"):
            said[key] = str(said[key]).strip()
            if len(said[key]) > LONGEST:
                said[key] = said[key][: LONGEST - 1].rstrip() + "…"
                cut.append(ad.get("name") or "")
        campaign, adset = ad.get("campaign") or {}, ad.get("adset") or {}
        rows.append(
            dict(
                zip(
                    ADS,
                    (
                        ident,
                        ad.get("name") or "",
                        campaign.get("name") or "",
                        adset.get("name") or "",
                        ad.get("effective_status") or "",
                        said["headline"],
                        said["text"],
                        said["button"],
                        _site(said["link"]) if said["link"] != "none" else "none",
                        "|".join(file["saved"] for file in said["files"]),
                        "|".join(file["saved"] for file in said.get("others", [])),
                        " | ".join(said.get("cards", [])),
                        said["format"],
                        campaign.get("objective") or "",
                        _made(ad.get("created_time"), account["timezone"]),
                    ),
                )
            )
        )
    return dict(
        ads=rows,
        results=results,
        missing=missing,
        unread=len(idents) - len(rows),
        unwatched=unwatched,
        cut=cut,
        # With a number missing, nobody knows how far the two are apart.
        unlisted="0"
        if any(row["spend"] in (None, "") for row in results)
        else format(whole - sum(Decimal(row["spend"]) for row in results), "f"),
        first=str(first),
        last=str(last),
    )


def _made(text, zone):
    """The day an ad was made, where the ad account is. Its results count by that day."""
    try:
        when = datetime.fromisoformat(str(text))
    except ValueError:
        return ""
    try:
        when = when.astimezone(ZoneInfo(zone)) if when.tzinfo else when
    except (ZoneInfoNotFoundError, ValueError):
        pass  # Then it's the day as Meta wrote it.
    return when.date().isoformat()


def _files(reader, account, media, ads):
    """Save each picture once. Say which files someone has to add."""
    media.mkdir(mode=0o700, parents=True, exist_ok=True)
    have = {path.stem: path.name for path in media.iterdir() if path.suffix in SAVED}
    wanted = {}
    for _, _, said in ads:
        for file in said["files"] + said.get("others", []):
            if file["name"] not in have and not file.get("video"):
                wanted.setdefault(file["name"], file)
    links = {}
    hashes = [file["hash"] for file in wanted.values() if file["hash"]]
    if hashes:
        try:
            links = reader.links(account["id"], hashes)
        except Refused as exc:
            if exc.kind in ("token", "wait", "offline"):
                raise
    for name, file in wanted.items():
        got = _picture(links.get(file["hash"]) or file["url"])
        if got:
            kind, body = got
            partial = media / (name + ".part")
            partial.write_bytes(body)
            partial.replace(media / (name + kind))
            have[name] = name + kind
    missing = []
    for _, ad, said in ads:
        for file in said["files"] + said.get("others", []):
            ending = ".mp4" if file.get("video") else ".jpg"
            file["saved"] = have.get(file["name"], file["name"] + ending)
            waits = file in said["files"] and said["format"] != "by placement"
            if file["name"] not in have and waits:
                missing.append(
                    dict(
                        ad=ad.get("name") or "",
                        file=file["saved"],
                        kind="video" if file.get("video") else "picture",
                    )
                )
    return missing
