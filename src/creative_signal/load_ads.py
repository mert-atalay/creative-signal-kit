"""Load my ads: one choice, one connection, then My ads. Every answer says what's next."""

import csv
import hashlib
import io
import json
import os
import re
import shlex
from collections import Counter
from datetime import date, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError, available_timezones

from . import ad_import, meta_signals, meta_token
from .ad_folder import FILMS, read_folder
from .ad_import import add_ads
from .ad_store import Store, _dump
from .ads_html import many
from .contracts import (
    DISPLAY_LABELS,
    NOT_SORTED,
    NOT_WRITTEN,
    ROOT,
    brand_schema,
    read,
    schemas,
)
from .learning import write_current
from .meta_ads import ADS, MAX_DAYS, RULE, Reader, Refused, fetch, kinds, period
from .review import check, policy
from .sheet_cells import known, mark

ROUTES = ("mcp", "api", "files")
WEEK = 7
ADDRESS = "https://mcp.facebook.com/ads"
# Without ads_management. The person still allows only the tools that read.
SERVER = {
    "type": "http",
    "url": ADDRESS,
    "oauth": {"scopes": "ads_read ads_mcp_management"},
}
TOOLS = ("ads_get_ad_accounts", "ads_get_ad_entities", "ads_get_creatives")
TOOLS += ("ads_get_creative_ads", "ads_get_ad_images", "ads_get_ad_videos")
TOOLS += ("ads_get_ad_preview",)
OPTIONS = [
    dict(
        route="mcp",
        name="Connect through your AI app (MCP)",
        needs="Claude, ChatGPT or Perplexity, if it can save files on this computer, and"
        " a plan that allows custom connectors. Claude Code can do both. You sign in to"
        " Meta there. No token.",
        limits="It’s a quick look: the 20 ads that spent the most, for 7 days. Not every ad account has it yet, and you add videos"
        " yourself. Your AI app sees the ads and results. Saving pictures worked in one"
        " test, in Claude Code.",
    ),
    dict(
        route="api",
        name="Use your own Meta API access",
        needs="Any assistant that can run the kit, also Codex. A Meta access token that"
        " can read your ads. An admin of your Meta"
        " business can make one. You save it once in a file on this computer.",
        limits="It loads every ad that ran, for 30 days. Making the token takes some steps in Meta’s settings. You add videos"
        " yourself. So far this was only tested with a simulated Meta account.",
    ),
]


SYSTEM = {"Thumbs.db", "desktop.ini"}


class _Folder:
    """The folder both ways fill, and the small file that remembers the choice."""

    def __init__(self, workspace):
        workspace = Path(workspace).resolve()
        self.path = workspace.parent / (workspace.name + "-ads")
        self.file = self.path / "source.json"
        self.source = read(self.file) if self.file.is_file() else {}
        self.kept, self.said, self.told = [], {}, False

    def remember(self, **facts):
        new = {**self.source, **{k: v for k, v in facts.items() if v}}
        if new != self.source or not self.file.exists():
            self.path.mkdir(mode=0o700, parents=True, exist_ok=True)
            self.source = new
            write_current(self.file, _dump(new))

    def state(self):
        """A mark of what is in the folder now, to notice that someone added files."""
        media = self.path / "media"
        files = [self.path / n for n in ("ads.csv", "results.csv", "to-fix.csv")]
        marks = [_mark(p) for p in files if p.is_file()]
        if media.is_dir():
            marks += sorted(
                [p.name, p.stat().st_size, p.stat().st_mtime_ns]
                for p in media.iterdir()
                if not p.name.startswith(".") and p.name not in SYSTEM
            )
        return hashlib.sha256(json.dumps(marks).encode()).hexdigest()[:16]

    def use(self, route):
        """Remember that these files are in, and which way they came."""
        read_on = {n: facts[:2] for n, facts in self.source.get("read", {}).items()}
        self.remember(used=self.state(), by=route, read=read_on)

    def days(self, today, said=None):
        """The day each file was put here. A new file can hold the same words.

        `said` is the day someone names, because a file can be older than its place here.
        """
        read_on, there = dict(self.source.get("read", {})), []
        for name in ("ads", "results"):
            path = self.path / f"{name}.csv"
            if path.is_file():
                there.append(name)
                if read_on.get(name, [None])[0] != _mark(path):
                    read_on[name] = [_mark(path), today]
        # What someone says counts at once, but the folder keeps it only if it fits.
        # It stays marked until these files are in, so an answer in between loses nothing.
        if said:
            read_on.update({n: [read_on[n][0], said, "said"] for n in there})
        self.said = read_on
        self.told = bool(there) and all("said" in read_on[name][2:] for name in there)
        return {name: min(day, today) for name, (_, day, *_) in read_on.items()}

    def keep_days(self, **options):
        """Only a successful file operation can replace the folder defaults."""
        self.remember(read=self.said, **options)

    def set_aside(self, path, today):
        stem, n = f"{path.stem}-before-{today}", 1
        while (kept := self.path / f"{stem}-{n}.csv").exists():
            n += 1
        path.replace(kept)
        self.kept.append(kept.name)

    def put(self, name, head, rows, today):
        """Write a table. Keep a file that someone changed since the last load."""
        path, wrote = self.path / name, self.source.get("wrote", {})
        if path.exists() and _digest(path) != wrote.get(name):
            self.set_aside(path, today)
        out = io.StringIO(newline="")
        cells = [[mark(c) if isinstance(c, str) else c for c in row] for row in rows]
        csv.writer(out, lineterminator="\n").writerows([head, *cells])
        # Written first, so that no file with marks is ever read without knowing it.
        ours = [
            known(row[0], title, cell)
            for row, old in zip(cells, rows)
            for title, cell, text in zip(head, row, old)
            if cell != text
        ]
        self.remember(marked={**self.source.get("marked", {}), name: ours})
        write_current(path, out.getvalue())
        self.remember(wrote={**wrote, name: _digest(path)})


def _digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def _mark(path):
    return [path.name, _digest(path), path.stat().st_mtime_ns]


def _kit(workspace, words):
    """A command that works as it is, also where there is only uv."""
    from .pages import typed

    kit = "uv run --locked kit.py" if os.environ.get("UV") else "python kit.py"
    return f"{kit} --workspace {typed(workspace)} {words}".strip()


def _command(workspace, words=""):
    return _kit(workspace, "load-ads " + words)


def _own_token():
    """If the token comes from a variable. Then a file can't replace it."""
    return bool(os.environ.get("META_ACCESS_TOKEN", "").strip())


def _choose(workspace):
    ready = _own_token() or meta_token.place().exists()
    return dict(
        step="choose",
        say="How would you like to connect your Meta ads?",
        options=OPTIONS,
        fallback="If neither fits, you can export files from Ads Manager. That is"
        " --route files.",
        then=_command(workspace, "--route mcp")
        + (
            ", or --route api"
            if ready
            else ", or --route api --open-token-file, which opens the file for the token"
        ),
    )


def _back_to(workspace, today, least=30):
    """Enough days to reach the last load, so no day is left out."""
    last = _last_day(workspace)
    since = (date.fromisoformat(today) - date.fromisoformat(last)).days if last else 0
    return max(least, since)


FIRST = "First show me which results"
COUNT = "- In the title of the last column"


def _wanted(workspace, folder, wanted):
    """The result to ask the connector for. None if the person still has to choose."""
    name = " ".join((wanted or "").split())
    if name.casefold() == "list":
        return None
    if name:
        folder.remember(result=dict(account=None, type=None, name=name))
    chosen = (folder.source.get("result") or {}).get("name")
    if not name and chosen != "none" and _saved_result(workspace):
        return _saved_result(workspace)
    return dict(name=chosen, rule=RULE) if chosen else None


def _asks_for(prompt, result):
    """The prompt for one result, or for none, without the question."""
    if not result:
        return prompt
    none = result["name"].casefold() == "none"
    column = f"Results ({result['name']}, {result['rule']})"
    lines = []
    for line in prompt.split("\n"):
        if line.startswith(FIRST):
            if none:
                continue
            line = (
                f"The result that counts is {result['name']}. Call its column exactly"
                f" {column}."
            )
        elif line.startswith(COUNT):
            if none:
                continue
            line = (
                f"- In the last column, count only {result['name']}, by the rule"
                f" {result['rule']}. Don’t add other results, or people who only saw the"
                " ad. If Meta can’t count it that way, write the rule it used in the"
                " title instead."
            )
        lines.append(
            line.replace(", Results (NAME, 7-day click)", "" if none else ", " + column)
        )
    return "\n".join(lines)


def _mcp(workspace, folder, days, account, wanted):
    today = ad_import._today(folder.source.get("timezone") or "UTC")
    first, last = map(str, period(days or _back_to(workspace, today, WEEK), today))
    before = "asked" in folder.source
    folder.remember(asked=[first, last])
    prompt = (ROOT / "examples/many-ads/connector-prompt.txt").read_text("utf8")
    for old, new in (
        ("ACCOUNT NAME", account or "the ad account I choose"),
        ("START to END", f"{first} to {last}"),
        ("a folder called my-ads", f"the folder {folder.path}"),
        ("(USD)", "(the account’s own currency, such as USD)"),
    ):
        prompt = prompt.replace(old, new)
    prompt = _asks_for(prompt, _wanted(workspace, folder, wanted))
    if (folder.path / "ads.csv").exists():
        prompt += "\nReplace the ads.csv and results.csv that are already there.\n"
    return dict(
        step="connect",
        say=(
            "I’ll read your ads through Meta’s connector."
            if before
            else "Add Meta’s connector to your AI app and sign in there. You only do this"
            " once."
        )
        + f" This is a quick look: the 20 ads that spent the most, from {first} to"
        f" {last}. Your own Meta API access loads every ad that ran.",
        address=ADDRESS,
        allow_only=list(TOOLS),
        do="If you are the assistant and already have these tools, go on with the prompt"
        " yourself. If not, take the person through the steps for the app you run in."
        " If you run in Codex or another app that isn’t in steps, stop: Meta only lets"
        " those connect with the person’s own Meta app. Offer"
        f" {_command(workspace, '--route api')} instead."
        " The connector can also change ads, so it matters that only the tools in"
        " allow_only stay on.",
        steps={
            "Claude app": [
                "Open Settings, then Connectors, and choose Add custom connector.",
                f"Paste {ADDRESS} and add it.",
                "Choose Connect and sign in with the Facebook login that has the ad"
                " account.",
                "Open the connector’s tools and block all of them except the ones in"
                " allow_only.",
            ],
            "Claude Code": [
                f"In a terminal, in the folder {ROOT}, run: claude mcp add-json"
                f" meta-ads '{json.dumps(SERVER)}' --scope local",
                "In the same terminal, run: claude mcp login meta-ads. A browser opens."
                " Sign in with the Facebook login that has the ad account.",
                "This chat can’t see the new tools. Open a new chat in the same folder"
                f" and say “Load my ads in {workspace}”. It goes on from here.",
                "When Claude asks to use a tool of meta-ads, allow only the ones in"
                " allow_only.",
            ],
            "ChatGPT or Perplexity": [
                "Only if it can save files on this computer. Follow Meta’s help page:"
                " https://www.facebook.com/business/help/1456422242197840",
            ],
        },
        if_it_fails="If Meta says the account doesn’t have it yet, offer --route api or"
        " --route files.",
        prompt=prompt,
        folder=str(folder.path),
        then="When ads.csv is in that folder, run "
        + _command(
            workspace, "--timezone ZONE" + ("" if account else ' --account "NAME"')
        )
        + " with the ad account’s timezone, such as America/Vancouver"
        + ("." if account else ", and its name. The pages then carry that name."),
    )


def _files(workspace, folder):
    return dict(
        step="connect",
        say="Export your ads from Ads Manager and put the files in one folder.",
        do=f"Make {folder.path} with ads.csv, results.csv and a media folder for the"
        " pictures. needs says what goes in each. If something is missing, start anyway:"
        " the kit says what each ad lacks, and the ads that have everything go on.",
        needs={
            "ads.csv": "One row for each ad, with Ad ID. To compare an ad, the kit also"
            " needs its picture, Headline, Post text, Button, Link and Goal. If an ad has"
            " no button or no link, write none. Ad name, Campaign and Status help.",
            "results.csv": "One row for each ad and day: Ad ID, Day, Amount spent (USD)"
            " with your currency, Impressions, Outbound clicks. For leads or purchases,"
            f" one column such as Results (Website leads, {RULE}). You can add this file"
            " later.",
            "media": "A folder with the pictures and videos. Name each file after its ad"
            " ID, such as 123.png, or write the file names under Files in ads.csv.",
        },
        folder=str(folder.path),
        corrections="Don’t change your own files to fix something. After the first save"
        f" the kit writes {folder.path / 'to-fix.csv'} with a row for each ad that"
        " waits. Fill in that one.",
        then=_command(workspace)
        + ". If you exported the files on an earlier day, add --read-on with that day,"
        " such as --read-on 2026-10-31.",
        more="docs/many-ads.md says how to export each file.",
    )


VARIABLE = (
    "The Meta token in META_ACCESS_TOKEN on this computer doesn’t work. Put a new one"
    " there, or remove that setting. Then I can open a file for the token instead."
)


def _token(workspace, path, found, opened):
    if _own_token():
        return dict(step="connect", say=VARIABLE, then=_command(workspace))
    if found is None:
        say = (
            f"What’s in {path} doesn’t look like a Meta token. Paste only the token,"
            " save the file as plain text and close it."
        )
    elif opened:
        say = "I opened a file for your Meta token. Paste it there, save and close."
    elif opened is False:
        say = f"I couldn’t open the file for your token. Open {path}, paste it there,"
        say += " save and close."
    else:
        say = f"Paste your Meta token in {path}, then save and close it."
    step = dict(
        step="connect",
        say=say + " If you don’t have one yet, I can take you through it.",
        do="Never ask for the token in the chat, and never open or print this file"
        " yourself."
        + (
            " Add --open-token-file when the person has a token. It opens the file."
            if opened is None
            else ""
        ),
        file=str(path),
        get_a_token=[
            "You need to be an admin of the Meta business that has the ad account, or"
            " ask one.",
            "If the business has no Meta app yet, create one at"
            " https://developers.facebook.com/apps/ and pick that business. It only has"
            " to exist. Nobody has to build anything.",
            "Open https://business.facebook.com/settings, then Users, then System users."
            " A system user is a login for tools. Add one, or pick one you have.",
            "Choose Assign assets. Give it the app, and your ad account with only the"
            " permission to view performance.",
            "Choose Generate token. Pick the app and ads_read. For how long, 60 days is"
            " the safer choice, and never saves you doing this again. Copy the token.",
        ],
        help="docs/meta.md#use-your-own-meta-api-access",
        then=_command(workspace),
    )
    return step


def _problem(workspace, exc):
    step = {"token": "connect", "access": "connect", "wait": "wait"}
    if exc.kind == "token" and _own_token():
        return dict(step="connect", say=VARIABLE, then=_command(workspace))
    more = {"token": "--open-token-file", "many": "--days 7"}.get(exc.kind, "")
    then = _command(workspace, more)
    return dict(step=step.get(exc.kind, "again"), say=exc.say, then=then)


def _is(account, known):
    """The connector gives only a name, so an ID isn't always there."""
    if known.get("id") and account.get("id"):
        return account["id"] == known["id"]
    return account["name"].casefold() == known["name"].casefold()


def _pick(accounts, wanted, saved):
    """The account to read, or None if a person has to choose."""
    if wanted:
        match = [a for a in accounts if a["name"].casefold() == wanted.casefold()]
    elif saved:
        match = [a for a in accounts if _is(a, saved)]
    else:
        match = [a for a in accounts if a["open"]] or accounts
    return match[0] if len(match) == 1 else None


def _last_day(workspace):
    """The last day with saved results, or None."""
    if not (Path(workspace) / "ads/ids.json").is_file():
        return None
    records = Store(workspace).load().records.values()
    return max((day for r in records for day in r["days"]), default=None)


def _saved_result(workspace):
    """The result that the saved ads count, or None."""
    if not (Path(workspace) / "ads/ids.json").is_file():
        return None
    return Store(workspace).load().settings.get("result")


def _first_day(workspace):
    records = Store(workspace).load().records.values()
    return min((day for r in records for day in r["days"]), default=None)


def _result(workspace, folder, reader, one, days, today, wanted, asked=None):
    """The type of result to count, and a step if the person has to choose it."""
    chosen = folder.source.get("result") or {}
    if chosen.get("account") != one["id"]:
        chosen = {}
    name = " ".join((wanted or "").split()).casefold()
    if name == "none":
        chosen = dict(account=one["id"], type=None, name="none")
    elif name or not chosen:
        listed = kinds(reader, one, days, today)
        match = next((r for r in listed if r["name"].casefold() == name), None)
        folder.remember(no_results=not listed)
        if not match:
            if not listed:
                return None, None
            return None, dict(
                step="pick_result",
                say="Which result should I count? These are the ones people had after"
                f" they clicked your ads, with the totals of the last {days} days. I"
                f" count one, by the rule {RULE}, so the cost per result is right. That"
                " can be lower than Ads Manager, which can also count people who only"
                " saw the ad.",
                results=[dict(name=r["name"], total=r["total"]) for r in listed],
                do="Each total is Meta’s own count. Never add these totals up. One lead can be in several of them. If"
                " nothing here matters to the person, use --result none.",
                then=_command(
                    workspace,
                    (f"--days {asked} " if asked else "") + '--result "NAME"',
                ),
            )
        chosen = dict(account=one["id"], type=match["type"], name=match["name"])
    folder.remember(result=chosen)
    return chosen, None


def _other(workspace, one, saved, route):
    name, n = _slug(one["name"], "second-brand"), 1
    place = Path(workspace).with_name(name)
    while place.exists() or place == Path(workspace) or _Folder(place).path.exists():
        there = _Folder(place).source.get("account")
        if there and _is(one, there):
            break
        n += 1
        place = place.with_name(f"{name}-{n}")
    return dict(
        step="other_workspace",
        say=f"These are the ads of {saved['name']}. {one['name']} gets its own page, so"
        " their numbers don’t mix.",
        then=_command(place, f'--route {route} --account "{one["name"]}"'),
    )


def _api(workspace, folder, days, account, opened, wanted, signals=False):
    """Fill the folder from Meta. Return a step if a person has to do something."""
    token = meta_token.find()
    if not token:
        return _token(workspace, meta_token.place(), token, opened)
    home = folder.source.get("home")  # The account of the ads that are saved here.
    reader, saved = Reader(token), home or folder.source.get("account")
    try:
        accounts = reader.accounts()
        if not accounts:
            raise Refused(
                "access",
                "Your Meta token works, but it can’t see an ad account. In Meta"
                " Business settings, assign your ad account to the person or system"
                " user the token is for.",
            )
        one = _pick(accounts, account, saved)
        if not one:
            shown = [a["name"] for a in accounts if a["open"]]
            return dict(
                step="pick_account",
                say="Which ad account should I load? Each one gets its own page.",
                accounts=shown or [a["name"] for a in accounts],
                not_active=[a["name"] for a in accounts if not a["open"] and shown],
                then=_command(workspace, '--account "NAME"'),
            )
        last = _last_day(workspace)
        if last and home and not _is(one, home):
            return _other(workspace, one, home, "api")
        today = ad_import._today(one["timezone"])
        asked, days = days, days or min(MAX_DAYS, _back_to(workspace, today))
        chosen, waiting = _result(
            workspace, folder, reader, one, days, today, wanted, asked
        )
        if waiting:
            folder.remember(account=one, timezone=one["timezone"])
            return waiting
        kind = chosen and chosen["type"]
        named = dict(name=chosen["name"], rule=RULE) if kind else None
        if last and kind and not asked and _saved_result(workspace) != named:
            # The days that are here already need the same result as the new ones.
            first = date.fromisoformat(_first_day(workspace))
            days = min(MAX_DAYS, max(days, (date.fromisoformat(today) - first).days))
        got = fetch(reader, one, folder.path / "media", days, today, kind)
    except Refused as exc:
        return _problem(workspace, exc)
    except (KeyError, TypeError, AttributeError, ValueError, ArithmeticError):
        return _problem(workspace, Refused("odd"))
    folder.remember(account=one, timezone=one["timezone"])
    if not got["results"]:
        say = f"No ads ran in {one['name']} from {got['first']} to {got['last']}."
        if days < MAX_DAYS:
            say += f" I can look {MAX_DAYS} days back."
            then = _command(workspace, f"--days {MAX_DAYS}")
        else:
            say += " Is this the right ad account?"
            then = _command(workspace, '--account "NAME"')
        return dict(step="again", say=say, then=then)
    if not Path(workspace).exists() and (folder.path / "to-fix.csv").is_file():
        # The sheet of an earlier workspace doesn't fit a new one.
        folder.set_aside(folder.path / "to-fix.csv", today)
    ads = [list(row.values()) for row in got["ads"]]
    folder.put("ads.csv", ADS, ads, today)
    spend = f"Amount spent ({one['currency']})"
    counted = (f"Results ({named['name']}, {RULE})",) if named else ()
    films = FILMS if any("video" in row for row in got["results"]) else ()
    results = []
    for row in got["results"]:
        plays = row.pop("video", [None] * len(films))
        cells = [*row.values(), *plays]
        results.append(["" if value is None else value for value in cells])
    folder.put(
        "results.csv",
        ("Ad ID", "Day", spend, "Impressions", "Outbound clicks", *counted, *films),
        results,
        today,
    )
    gap = date.fromisoformat(last) + timedelta(1) if last else None
    before = date.fromisoformat(got["first"]) - timedelta(1)
    folder.source.update(
        {k: got[k] for k in ("missing", "unread", "unwatched", "cut", "unlisted")},
        kept=folder.kept,
        gap=[str(gap), str(before)] if gap and gap <= before else None,
        loaded=today,
    )
    write_current(folder.file, _dump(folder.source))
    folder.use("api")
    if signals:  # Everything above is safe by now, whatever Meta says here.
        found = meta_signals.fetch(reader, one, got["first"], got["last"], today)
        write_current(folder.path / meta_signals.FILE, _dump(found))
    return None


def _keep_signals(workspace, folder, advice=None):
    """Put the signals that wait in the folder in the workspace, and say what they are.

    The ads are saved by now. So a problem here is a sentence and never a stop.
    """
    from .signals_view import saved

    waiting = folder.path / meta_signals.FILE
    if not waiting.is_file():
        return None
    try:
        reading = read(waiting)
        home = folder.source.get("home") or folder.source.get("account")
        if home and not _is(reading["account"], home):
            waiting.unlink()
            return "Meta’s signals were from another ad account, so they were left out."
        meta_signals.save(workspace, reading)
        waiting.unlink()
        ad_import.refresh(workspace, advice=advice)
        brand, _, ads, guide, _ = ad_import.load(workspace)
        return saved(workspace, ads, brand, guide)["say"]
    except (ValueError, OSError, LookupError, TypeError) as exc:
        said = str(exc) if str(exc).startswith("The saved signals") else ""
        return said or "Meta’s own signals couldn’t be saved. Your ads are fine."


def refresh_signals(
    workspace, *, days=None, account=None, open_token=False, advice=None
):
    """Ask Meta for its own signals about ads that are here. It loads no ads or results."""
    from .signals_view import saved

    check(days is None or 1 <= days <= MAX_DAYS, f"Choose 1 to {MAX_DAYS} days.")
    check(
        (Path(workspace) / "ads/ids.json").is_file(),
        f"Load your ads first. Run {_command(workspace)}.",
    )
    folder = _Folder(workspace)
    home, again = folder.source.get("home"), _kit(workspace, "meta-signals")
    opened = meta_token.show(meta_token.prepare()) if open_token else None
    token = meta_token.find()
    if not token:
        step = _token(workspace, meta_token.place(), token, opened)
        return dict(step, then=again, network=False, saved=False)
    stop = lambda step, say, then=again, **more: dict(
        more, step=step, say=say, then=then, network=True, saved=False
    )
    if account and home and not _is({"name": account}, home):
        return dict(
            stop(
                "other_account",
                f"These are the ads of {home['name']}. Signals of {account} don’t belong"
                " here, so nothing was asked. Use the workspace of that account.",
            ),
            network=False,
        )
    reader = Reader(token)
    try:
        accounts = reader.accounts()
    except Refused as exc:
        step = _problem(workspace, exc)
        more = " --open-token-file" if exc.kind == "token" and not _own_token() else ""
        return stop(step["step"], step["say"], again + more)
    except (KeyError, TypeError, AttributeError, ValueError):
        return stop("again", Refused("odd").say)
    one = _pick(accounts, account, home)
    if not one and home:
        return stop(
            "connect",
            f"Your Meta token can’t see {home['name']}, the ad account of these ads. So"
            " nothing was read. Use a token for that account.",
        )
    if not one:
        return stop(
            "pick_account",
            "Which ad account are these ads from?",
            again + ' --account "NAME"',
            accounts=[a["name"] for a in accounts],
        )
    today = ad_import._today(one["timezone"])
    first, last = period(days or 30, today)
    reading = meta_signals.fetch(reader, one, first, last, today)
    ids = Store(workspace).load().ids["ads"]
    there = {ad for row in reading["sets"] for ad in row["ads"]}
    if not home and there and there.isdisjoint(ids):
        return stop(
            "other_account",
            f"None of your loaded ads are in {one['name']}. So its signals weren’t saved.",
            again + ' --account "NAME"',
        )
    if not home and not there:
        return stop(
            "again",
            f"Meta listed no ad of {one['name']} for these days, so nobody can tell if"
            " it’s the account of your ads. Nothing was saved.",
            again + f" --days {MAX_DAYS}",
        )
    meta_signals.save(workspace, reading)
    ad_import.refresh(workspace, advice=advice)
    brand, _, ads, guide, _ = ad_import.load(workspace)
    found = saved(workspace, ads, brand, guide)
    page = str(Path(workspace) / "ads/index.html") + "#meta"
    return dict(
        step="done",
        say=found["say"],
        asked=found.get("asked", []),
        page=page,
        then=f"Open {page} for the person. For the details, run"
        f" {_kit(workspace, 'ask-ads meta')}. Say each label and score as Meta’s own"
        " word. What it says about an ad set isn’t about a single ad.",
        network=True,
        saved=True,
    )


def _slug(text, fallback):
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:40].strip("-")
    return slug if re.match("[a-z]", slug) else fallback


def _brand_name(workspace, folder):
    """The ad account's name, or the folder's name as words."""
    if name := (folder.source.get("account") or {}).get("name"):
        name = re.sub(r"\(number ends in \d+\)|\d{8,}", "", name)
    if not (name and name.strip()):
        name = re.sub(r"[-_]+", " ", Path(workspace).name).strip()
        name = name[:1].upper() + name[1:]
    return " ".join(name.split())[:80] or "My brand"


def _rename(workspace, folder):
    """Give a workspace that is named after its folder the ad account's name."""
    from .workspace import load_workspace

    file, name = Path(workspace) / "brand.json", _brand_name(workspace, folder)
    brand = load_workspace(workspace)[0]
    plain = {Path(workspace).name, _brand_name(workspace, _Unnamed)}
    if brand["brand_name"] not in plain or name in plain:
        return
    if (Path(workspace) / "learning/history.sqlite").exists():
        return  # A test history is tied to the brand file.
    try:
        policy(new := {**brand, "brand_name": name})
        write_current(file, _dump(new))
    except ValueError:  # An account can have a name the setup doesn't take.
        return


class _Unnamed:
    source = {}


def _starter(workspace, folder, ads):
    """Answers for a simple workspace, so nobody has to fill in a form first."""
    hosts = Counter(row["host"] for row in ads if "." in row["host"])
    buttons = {row["button"] for row in ads if not row["button"].startswith("(")}
    return dict(
        workspace_id=_slug(Path(workspace).name, "my-brand"),
        brand_name=_brand_name(workspace, folder),
        location_id="main",
        host=hosts.most_common(1)[0][0] if hosts else "website.example",
        mark="main-logo",
        voice=[NOT_WRITTEN],
        allowed_ctas=sorted(filter(None, buttons))[:100] or ["Learn more"],
        forbidden_terms=[],
        needs={NOT_SORTED: "Not sorted yet"},
        audiences=[NOT_SORTED],
        themes=[NOT_SORTED],
        need=NOT_SORTED,
        objective="consideration",
        placement="portrait",
        hypothesis=NOT_WRITTEN,
        start_with="compare_ads",
        tag_mode="strategy",
    )


def _money(results):
    if results["spend"] is None:
        return "spend unknown"
    least = "at least " * bool(results.get("unknown_spend"))
    return f"{least}{results['currency']} {float(results['spend']):,.2f} spent"


def _count(results, key, name):
    if results[key] is None:
        return f"{name} unknown"
    least = "at least " * bool(results.get(f"unknown_{key}"))
    return f"{least}{results[key]:,} {name}"


def _names(names, most=10):
    names = [n for n in names if n]
    more = f" and {len(names) - most} more" if len(names) > most else ""
    return ", ".join(names[:most]) + more


SAME_IDEA = (
    "Add --same-idea yes if all of those are the same idea, --same-idea with the names"
    " in quotes if only some are, or --same-idea no. If they want to see them first,"
    " leave it out: My ads shows the pictures."
)


def _look(workspace, folder, report, here, strange, given=()):
    """What to tell the person, and the few things only they can answer."""
    notes, source = report["check"], folder.source
    api = source["route"] == "api"
    results, say = report.get("results"), f"I found {many(here, 'ad')}"
    if api:
        say += f" in {source['account']['name']}"
    ask, check_too, flags = [], [], []
    if strange:
        ask.append(
            "None of these ads were here before. Are they from the same ad account? If"
            " not, don’t save them here. Load that account with another workspace name."
        )
    if results:
        say += (
            f" with results from {results['first_day']} to {results['last_day']}"
            f" ({results['timezone']} time): {_money(results)},"
            f" {_count(results, 'impressions', 'impressions')} and"
            f" {_count(results, 'outbound_clicks', 'outbound clicks')}"
        )
        if "results" in results:
            say += f", with {_count(results, 'results', results['result'])}"
        first, last = source.get("asked") or ("", "9999")
        if source["route"] == "mcp" and (
            results["first_day"] < first or results["last_day"] > last
        ):
            ask.append(
                f"I asked for {first} to {last}, but these files have other dates. Is"
                " that what you want?"
            )
        column = (
            f" For {report['results']['result'].split(' (')[0]}, choose the {RULE}"
            " column there."
            if RULE in results.get("result", "")
            else ""
        )
        ask.append("Do these numbers match Ads Manager for the same dates?" + column)
    if report["ads"] > here:
        say += (
            f". With the ones from before that’s {report['ads']}, and {report['ready']}"
            " can be compared now."
        )
    elif report["ready"] == report["ads"]:
        say += (
            ". They’re all ready to compare." if report["ads"] > 1 else ". It’s ready."
        )
    else:
        say += f". {report['ready']} of them can be compared now."
    if "permission" in notes:
        ask.append("May you use all of these pictures? Then I’ll show them.")
        flags.append("Add --permission yes only if they may use the pictures.")
    if "empty" in notes:
        ads = re.search(r"\((.*)\)", notes["empty"])[1]
        ask.append(
            f"Outbound clicks are blank in results.csv here: {ads}. Does Ads Manager show"
            " 0 or a dash for all of them?"
        )
        flags.append(
            "Add --zeros-checked only if they saw 0 or a dash for all of them."
        )
    if "totals" in notes:
        ask.append(notes["totals"])
        flags = [f for f in flags if "--zeros-checked" not in f]
        flags.append(
            "Add --zeros-checked only if they said yes to every question about empty"
            " numbers."
        )
    if "apart" in notes:
        ask.append(notes["apart"])
        flags.append(SAME_IDEA)
    if "edits" in notes:
        check_too.append(
            "If you changed the words or picture of an ad while it ran, tell me. Its"
            " results would count for the new one only."
        )
    if "earlier" in notes:
        first = re.search(r"from (\d{4}-\d\d-\d\d)", notes["earlier"])[1]
        if api:  # Only then the kit can fetch them again itself.
            back = date.fromisoformat(source["loaded"]) - date.fromisoformat(first)
            if back.days <= MAX_DAYS:
                again = _command(workspace, f"--days {back.days}")
                notes["earlier"] += f" To load those days again, run {again}."
    if "counted" in notes:  # That already says why the saved days change.
        notes.pop("replaced", None)
    for key in ("no_spend", "no_impressions", "status"):
        if key in notes:
            ask.append(notes[key])
    for key in (
        "moved",
        "stays",
        "status_from",
        "timezone_change",
        "counted",
        "earlier",
        "rising",
        "found",
        "replaced",
        "older",
        "alike",
        "catalog",
    ):
        if key in notes:
            check_too.append(notes[key])
    if source["route"] == "mcp":
        check_too.append(
            "This is a quick look at the ads that spent the most. To load every ad, use"
            f" {_command(workspace, '--route api')}."
        )
        if not folder.source.get("account"):
            flags.append(
                'Add --account "NAME" with the ad account’s name. The pages carry it.'
            )
    if api:
        check_too += _api_notes(folder, results)
    report.pop("next")
    code = report["confirmation"]
    return dict(
        report,
        step="check",
        say=say,
        ask=ask,
        check=check_too,
        then="Put say and the questions under ask in one short message, with what they"
        " should know from check. After their yes, run"
        f" {_command(workspace, '--confirm')} {' '.join([code, *given])}."
        f" {' '.join(flags)}".rstrip(),
        if_an_ad_was_edited=f"Put a row for each version in {folder.path / 'ads.csv'},"
        " oldest first, with a Version start date for the newer one. Then run"
        f" {_command(workspace, '--use-folder')}. See docs/many-ads.md.",
    )


def _api_notes(folder, results):
    source, say = folder.source, []
    media = folder.path / "media"
    missing = [m for m in source.get("missing", []) if not (media / m["file"]).exists()]
    if missing:
        listed = _names([f"{m['ad']} as {m['file']}" for m in missing])
        say.append(
            f"Meta gave no file for {listed}. Save it in {media}. Until then the ad"
            " waits."
        )
    if source.get("no_results") and not source.get("result"):
        say.append(
            f"Meta shows no leads or purchases in these days, by the rule {RULE}. If"
            " they come later, I’ll ask which one counts."
        )
    if source.get("unread"):
        say.append(
            f"Meta gave no words or pictures for {many(source['unread'], 'ad')}. Their"
            " results still count."
        )
    if source.get("unwatched"):
        say.append(
            "Meta didn’t say how far people watched your videos. Everything else is"
            " here. The next load asks again."
        )
    if source.get("cut"):
        say.append(
            "The words of these ads are longer than the kit can hold, so it keeps the"
            f" first 2,000 characters: {_names(source['cut'])}."
        )
    if results and float(source.get("unlisted") or 0) >= 0.01:
        say.append(
            f"Meta’s total for the account is {results['currency']}"
            f" {float(source['unlisted']):,.2f} higher. That can be from ads that were"
            " deleted or archived. They aren’t here."
        )
    if source.get("gap"):
        first, last = source["gap"]
        back = date.fromisoformat(source["loaded"]) - date.fromisoformat(first)
        say.append(
            f"There are no results from {first} to {last}. "
            + (
                f"Run it again with --days {back.days} to fill that in."
                if back.days <= MAX_DAYS
                else f"One load goes back up to {MAX_DAYS} days."
            )
        )
    if source.get("kept"):
        say.append(
            f"New files replaced the ones in {folder.path}. The earlier copy is"
            f" {_names(source['kept'])}."
        )
    return say


def _nothing_new(workspace, report):
    results = report.get("results")
    upto = f" up to {results['last_day']}" if results else ""
    page, more, notes = Path(workspace) / "ads/index.html", "", report["check"]
    zeros = []
    if "empty" in notes:
        zeros.append("Ads Manager shows 0 or a dash for all the empty clicks")
    if "totals" in notes:
        zeros.append("it shows the same totals")
        more += f" {notes['totals']}"
    if zeros:
        more += f" If {' and '.join(zeros)}, run"
        more += f" {_command(workspace, '--zeros-checked')}."
    if "apart" in notes:
        more += f" {notes['apart']} {SAME_IDEA.split(' If they want')[0]}"
        more += f" Such as {_command(workspace, '--same-idea yes')}."
    if "permission" in notes:
        more += " If the person may use the pictures, run"
        more += f" {_command(workspace, '--permission yes')}."
    return dict(
        {key: report[key] for key in ("ads", "ready", "needs")},
        step="nothing_new",
        say=f"Nothing is new since your last load. My ads already has"
        f" {many(report['ads'], 'ad')} with results{upto}.",
        page=str(page),
        then=f"Open {page} for the person. There is nothing to save.{more}",
    )


def _done(workspace, report):
    from .workspace import load_workspace

    needs = load_workspace(Path(workspace))[0]["needs"]
    then = [f"Open {report['page']} for the person. needs says what is missing."]
    if report["costs"]:
        then.append(
            f"Tell them what one of the {report['counted']} cost for the ads at the top"
            " of costs. each is empty if there were none, or if a day has no number."
            " Never say 0 for an empty spend or empty results. With days_without_spend"
            " or days_without_results, it is at least that much."
        )
        if report["quick"]:
            then.append("These days are too few to call any ad better or worse.")
    if report["ready"]:
        labels = (
            "Go on with labels, because they put the ads in groups: themes, customer"
            " questions, hooks and more. "
        )
        first = set(needs) == {NOT_SORTED}
        more = topics_first(workspace) if first else _kit(workspace, "save-labels")
        then.append(labels + more)
    report.pop("next")
    report["then"] = " ".join(then)
    n = len(report["not_compared"])
    apart = f" {n} {'isn’t' if n == 1 else 'aren’t'} compared." if n else ""
    return dict(
        report,
        step="done",
        say=f"Your ads are in. {report['ready']} of {report['ads']} are ready to"
        f" compare.{apart} Open {report['page']}.",
    )


def _is_zone(name):
    """If there is such a timezone. Some computers have no list of them."""
    try:
        return bool(ZoneInfo(name))
    except (ZoneInfoNotFoundError, ValueError, OSError):
        return not available_timezones()


def _export_day(text, today):
    """Refuse a wrong day before the folder remembers it."""
    try:
        good = date.fromisoformat(text).isoformat() == text
    except ValueError:
        good = False
    check(good, "The day in --read-on should look like 2026-10-31.")
    check(text <= today, "The day in --read-on is later than today.")


def load_ads(
    workspace,
    *,
    route=None,
    account=None,
    days=None,
    confirm=None,
    permission=False,
    zeros=False,
    timezone=None,
    currency=None,
    open_token=False,
    as_is=False,
    result=None,
    same=None,
    read_on=None,
    advice=None,
    signals=False,
):
    """Do the next step, and say what the person or the assistant does after it."""
    check(
        days is None or 1 <= days <= MAX_DAYS,
        f"Choose 1 to {MAX_DAYS} days.",
    )
    folder = _Folder(workspace)
    route = route or folder.source.get("route")
    if not route:
        return dict(_choose(workspace), network=False)
    # Check every answer before the folder remembers one of them.
    zone = timezone or folder.source.get("timezone") or "UTC"
    check(
        not timezone or _is_zone(timezone),
        f"There is no timezone {timezone}. Give it like America/Vancouver.",
    )
    check(
        not currency or re.fullmatch("[A-Z]{3}", currency),
        "Give the currency as three letters, such as USD.",
    )
    check(
        not result or route != "files",
        "With your own files, the column in results.csv names the result, such as"
        f" Results (Website leads, {RULE}).",
    )
    check(
        not signals or route == "api",
        "Only your own Meta API access can read Meta’s own signals. Load your ads first,"
        f" the way you like. Then run {_kit(workspace, 'meta-signals')}.",
    )
    check(
        not signals or not (confirm or as_is),
        "Use --meta-signals in the run that reads from Meta. What it reads is saved with"
        " your ads when you confirm.",
    )
    if read_on:
        check(
            route == "files",
            "--read-on is for files you exported yourself. The other ways know the day.",
        )
        _export_day(read_on, ad_import._today(zone))
    saved, home = _last_day(workspace), folder.source.get("home")
    if route == "mcp" and account:
        if saved and home and not _is({"name": account}, home):
            return dict(
                _other(workspace, {"name": account}, home, route), network=False
            )
        if not _is({"name": account}, folder.source.get("account") or {"name": ""}):
            folder.remember(account={"name": account})
    # An answer about the same files, so there's no need for new ones.
    answered = (
        permission
        or zeros
        or same
        or read_on
        or any(
            said and said != folder.source.get(key)
            for key, said in (("timezone", timezone), ("currency", currency))
        )
    )
    pending = dict(route=route, timezone=timezone, currency=currency)
    if route != "files":
        folder.remember(**pending)
        pending = {}
    opened = meta_token.show(meta_token.prepare()) if open_token else None
    there = (folder.path / "ads.csv").is_file()
    if not confirm and not (as_is and there):
        waiting = None
        used = folder.source.get("used") == folder.state()
        by_api = folder.source.get("by") == "api"
        if route == "api":
            waiting = _api(workspace, folder, days, account, opened, result, signals)
        elif not there or (
            used and not answered and (by_api or Path(workspace).exists())
        ):
            waiting = (
                _mcp(workspace, folder, days, account, result)
                if route == "mcp"
                else _files(workspace, folder)
            )
        if waiting:
            folder.remember(**pending)
            return dict(waiting, route=route, network=route == "api")
    zone = pending.get("timezone") or folder.source.get("timezone")
    today = ad_import._today(zone or "UTC")
    options = dict(
        permission=permission,
        zeros=zeros,
        same=same,
        timezone=zone,
        currency=None if route == "api" else currency or folder.source.get("currency"),
        read_on=folder.source.get("loaded")
        if route == "api"
        else folder.days(today, read_on),
        none=route != "files"
        and (folder.source.get("result") or {}).get("name") == "none",
    )
    options["said"] = folder.told
    workspace = Path(workspace)
    if not workspace.exists():
        from .onboard import onboard

        answers = _starter(workspace, folder, read_folder(folder.path).ads)
        with TemporaryDirectory() as trial:
            # Try it elsewhere first, so a wrong code leaves no workspace behind.
            try:
                onboard(Path(trial) / "try", answers)
            except ValueError:  # An account can have a name the setup doesn't take.
                answers["brand_name"] = "My brand"
                onboard(Path(trial) / "try", answers)
            report = add_ads(Path(trial) / "try", folder.path, named=True, **options)
        if confirm:
            check(confirm == report["confirmation"], CHANGED)
            onboard(workspace, answers)
    # An unnamed file import may belong to a different account. Keep the
    # account question visible without ever offering to merge incompatible dates.
    if saved and route == "api" and zone and not home:
        state = Store(workspace).load()
        previous = state.settings.get("timezone", "UTC")
        if previous != zone:
            incoming = read_folder(folder.path)
            names = {r["id"] for r in [*incoming.ads, *(incoming.results or [])]}
            if names and names.isdisjoint(state.ids["ads"]):
                one = folder.source["account"]
                alternate = _other(
                    workspace, one, {"name": "the saved workspace"}, route
                )
                alternate.update(
                    say=f"I found {many(len(names), 'ad')} in {one['name']}. The timezone is"
                    f" {zone}, while the saved results use {previous}. Keep these results in a separate workspace.",
                    ask=[
                        "Are these from the same ad account? Check the timezone on the original export."
                    ],
                )
                return dict(alternate, route=route, network=True)
    if confirm:
        _rename(workspace, folder)
        report = add_ads(
            workspace, folder.path, confirm=confirm, advice=advice, **options
        )
        folder.keep_days(**pending)
        folder.use(route)
        folder.remember(home=home or folder.source.get("account"))
        said = _keep_signals(workspace, folder, advice)
        more = dict(meta_signals=said) if said else {}
        return dict(_done(workspace, report), route=route, **more)
    if workspace.exists():
        report = add_ads(
            workspace, folder.path, named=True, looked=True, advice=advice, **options
        )
    folder.keep_days(**pending)
    if workspace.exists():
        if report["nothing_new"]:
            folder.use(route)
            said = _keep_signals(workspace, folder, advice)
            return dict(
                _nothing_new(workspace, report),
                route=route,
                network=route == "api",
                **(dict(meta_signals=said) if said else {}),
            )
    found = read_folder(folder.path)
    here = {row["id"] for row in [*found.ads, *(found.results or [])]}
    before = Store(workspace).load().ids["ads"] if saved else {}
    known = home and _is(folder.source.get("account") or home, home)
    strange = bool(before) and not here & before.keys() and not known
    given = ["--permission yes"] * permission + ["--zeros-checked"] * zeros
    if same:
        given.append(shlex.join(["--same-idea", *same]))
    look = _look(workspace, folder, report, len(here), strange, given)
    if (folder.path / meta_signals.FILE).is_file():
        look["check"].append(
            "I also asked Meta for its own signals about variety and fatigue. What it said"
            " is saved with your ads, on the page What Meta says."
        )
    return dict(look, route=route, network=route == "api")


CHANGED = "Something changed since you looked. Run load-ads again without --confirm."
# No example of a real topic here. One from another trade ends up in the workspace.
SHAPE = {
    "needs": {"question_id": "A question their customers ask, with a question mark?"},
    "audiences": ["audience_id"],
    "themes": ["theme_id"],
    "audience_labels": {"audience_id": "Who these people are"},
    "theme_labels": {"theme_id": "What these ads are about"},
}


def topics_first(workspace):
    return (
        "Before labels, the workspace needs topics. Read what the ads say, which"
        f" {_kit(workspace, 'save-topics')} lists, and suggest 2 to"
        " 6 customer questions, 2 to 5 audiences and 2 to 6 themes in one short message."
        " Each id becomes the name of a group in My ads, so keep it short and plain, in"
        " small letters with _ between words. Give each audience and theme one plain sentence under"
        " audience_labels and theme_labels. In the same message, ask how they want to"
        " label the ads: with you, which is easy and needs no extra key, or with a vision"
        " agent of their own, which needs a Gemini key or an agent they host, such as in"
        " Google Cloud. When the person agrees to the topics,"
        f" save them as JSON in this shape, with your own words in place of every value and"
        f" id: {json.dumps(SHAPE)}. Then run"
        f" {_kit(workspace, 'save-topics FILE')}."
    )


def _plain_text(topics):
    """The same rules as the setup has for these lists."""
    from .onboard import _verify

    fields = brand_schema()["properties"]
    for key, value in topics.items():
        _verify(key, value, fields[key], {})


def list_topics(workspace):
    """What the loaded ads say, so that somebody can suggest topics. Saves nothing."""
    from . import in_order
    from .ad_import import _command, load
    from .ad_store import Store

    workspace = Path(workspace)
    check(
        (workspace / "ads/ids.json").is_file(),
        "Load your ads first. Topics come from what they say. To save your own, name a"
        f" JSON file in this shape: {json.dumps(SHAPE)}",
    )
    brand, _, ads, _, _ = load(workspace)
    media, rows = Store(workspace).media, []
    for ad in ads:
        version = ad["versions"][-1]
        # Opening a picture sends it to the company behind the assistant.
        mine = version["parts"] if version["permission"] == "documented" else []
        rows.append(
            dict(
                ad=version["name"],
                headline=version["headline"],
                primary=version["text"],
                cta=version["button"],
                files=[str(media / part["file"]) for part in mine if part],
            )
        )
        if mine and mine[0] and version["format"] == "video":
            make = _command(workspace)(f"check-ad {version['name']} --in-order")
            rows[-1] |= in_order.to_see(in_order.Kept(workspace), version, make)
    used = {
        "needs": {k: v for k, v in brand["needs"].items() if k != NOT_SORTED},
        **{k: [v for v in brand[k] if v != NOT_SORTED] for k in ("audiences", "themes")},
        **{field: brand[field] for field in DISPLAY_LABELS if brand.get(field)},
    }
    return dict(
        network=False,
        saved=False,
        say=f"This is what {many(len(rows), 'ad says', 'ads say')}."
        + (" These topics are in use." if used["needs"] else " There are no topics yet."),
        ads=rows,
        in_use=used if used["needs"] else {},
        write=SHAPE,
        next=(f"{IN_A_FILM} " if any({"see_it", "stills"} & {*row} for row in rows) else "")
        + _next_topics(workspace, used),
    )


IN_A_FILM = (
    "What a video says and shows isn’t in this list. Open its stills too, or play it. If it"
    " has none yet, run see_it."
)


def _next_topics(workspace, used):
    from .ad_import import _command

    return (
        "Keep every topic under in_use as it is, and add the new ones next to them in"
        f" one JSON file. Then run {_command(workspace)('save-topics FILE')}."
        if used["needs"]
        else topics_first(workspace)
    )


def save_topics(workspace, topics):
    """Add customer questions, audiences and themes to a workspace that is in use."""
    from .ad_import import refresh
    from .pages import rebuild
    from .workspace import load_workspace

    workspace = Path(workspace)
    brand, tax, cfg, brief, _ = load_workspace(workspace)
    lists = ("needs", "audiences", "themes")
    check(
        isinstance(topics, dict)
        and set(lists) <= set(topics) <= {*lists, *DISPLAY_LABELS}
        and isinstance(topics["needs"], dict)
        and all(isinstance(topics[k], list) for k in lists[1:])
        and all(topics[k] for k in lists),
        f"Give questions, audiences and themes in this shape: {json.dumps(SHAPE)}",
    )
    for field in DISPLAY_LABELS:
        if field in topics:
            check(
                isinstance(topics[field], dict), f"{field} should be a list of names."
            )
            topics[field] = {**brand.get(field, {}), **topics[field]}
    _plain_text(topics)
    new = {**brand, **topics}
    for key in lists:
        check(NOT_SORTED not in topics[key], f"{NOT_SORTED} is a name the kit uses.")
        used = set(brand[key]) - {NOT_SORTED}
        check(
            used <= set(topics[key])
            and all(topics[key][k] == brand[key][k] for k in used if key == "needs"),
            f"Some {key} are already in use. Keep these as they are and add new ones:"
            f" {', '.join(sorted(used))}.",
        )
    if NOT_SORTED in brand["needs"]:
        # Ads nobody sorted yet keep a place of their own on the board.
        new["needs"] = {**topics["needs"], NOT_SORTED: brand["needs"][NOT_SORTED]}
    if new == brand:
        return dict(network=False, saved=False, questions=len(topics["needs"]))
    check(
        not (workspace / "learning/history.sqlite").exists(),
        "This workspace already has a test history, which is tied to its topics. See"
        " docs/history-upgrades.md.",
    )
    policy(new)
    schemas(new, tax)
    for key in ("theme", "audience"):
        if cfg[key] == NOT_SORTED:
            cfg[key] = None
    # Each file fits the ones before and after it, so stopping here breaks nothing.
    write_current(workspace / "workspace.json", _dump(cfg))
    write_current(workspace / "brand.json", _dump(new))
    if brief["intent"]["need"] == NOT_SORTED:
        brief["intent"]["need"] = next(iter(topics["needs"]))
        write_current(workspace / "brief.json", _dump(brief))
    if (workspace / "ads/ids.json").is_file():
        refresh(workspace)
    rebuild(workspace)
    return dict(
        network=False,
        saved=True,
        questions=len(topics["needs"]),
        next="Label the ads now. Run "
        + _kit(workspace, "save-labels --with assistant")
        + ", or put gemini or hosted in place of assistant if they chose their own agent."
        " If they haven’t chosen yet, run it without --with. It gives you the question.",
    )
