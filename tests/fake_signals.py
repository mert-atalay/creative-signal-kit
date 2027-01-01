"""The made-up Meta that also has signals about variety and fatigue. All of it is fictional.

Meta publishes no example of these answers. The names and the types of the fields are from
its public SDK. The words, the numbers and what is inside the lists are invented here.
"""

import json
from urllib.parse import parse_qs, urlsplit

import fake_meta as fake

LABEL, SCORE = "creative_diversity_label", "creative_diversity_score"
DATA = "creative_diversity_data"
FATIGUE, FATIGUED = "creative_fatigue_summary", "creative_fatigued_ads"
WEST, EAST = "55000000000001", "55000000000002"
LEVELS = {"ad": "ad_id", "adset": "adset_id", "account": "account_id"}


def signal_requests(meta):
    """The requests that are about the signals, as path and query."""
    found = []
    for _, _, target, _ in meta.requests:
        link = urlsplit(target)
        query = {k: v[0] for k, v in parse_qs(link.query).items()}
        fields = query.get("fields", "")
        if "creative_" in fields or "adset_id" in fields:
            found.append((link.path, query))
    return found


class SignalMeta(fake.FakeMeta):
    """`said` holds a value for (object, level, field, id). `refuse` maps a field, or an
    object, level and field, to Meta's status and error number.
    """

    def __init__(self, *args, **options):
        super().__init__(*args, **options)
        self.said, self.refuse, self.whole = {}, {}, {}
        self.sets = {WEST: "West", EAST: "East"}
        self.split = 6  # The first so many ads are in West, the others in East.

    def say(self, level, field, ident, value, source="adsinsights"):
        self.said[source, level, field, ident] = value

    def set_of(self, ident):
        return WEST if int(ident[-3:]) <= self.split else EAST

    def answer(self, method, host, target, headers):
        link = urlsplit(target)
        query = {k: v[0] for k, v in parse_qs(link.query).items()}
        fields = query.get("fields", "").split(",")
        asked = [f for f in fields if f.startswith("creative_")]
        place = "adset_id" in fields and "adset_name" in fields
        if host != "graph.facebook.com" or not (asked or place):
            return super().answer(method, host, target, headers)
        self.requests.append((method, host, target, dict(headers)))
        assert method == "GET"
        source = "adset" if link.path.endswith("/adsets") else "adsinsights"
        level = query.get("level", "adset")
        for key in ["place"] if place else asked:
            refused = self.refuse.get(key) or self.refuse.get((source, level, key))
            if refused:
                status, code = refused
                said = (
                    f"(#{code}) Private words https://x.example/?access_token="
                    + fake.TOKEN
                )
                error = {"message": said, "code": code}
                return status, json.dumps({"error": error}).encode()
        if (source, level) in self.whole:
            return 200, self.whole[source, level]
        account = link.path.split("act_")[1].split("/")[0]
        if place:
            rows = [
                {
                    "ad_id": ident,
                    "adset_id": self.set_of(ident),
                    "adset_name": self.sets[self.set_of(ident)],
                    "campaign_name": "Autumn",
                }
                for ident in self.ads
            ]
        else:
            idents = dict(ad=list(self.ads), adset=list(self.sets), account=[account])
            rows = [self.row(source, level, ident, asked) for ident in idents[level]]
        return 200, json.dumps(self.page(rows, query)).encode()

    def row(self, source, level, ident, asked):
        row = {"id" if source == "adset" else LEVELS[level]: ident}
        for field in asked:
            if (source, level, field, ident) in self.said:
                row[field] = self.said[source, level, field, ident]
        return row
