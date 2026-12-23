"""Bring many ads into a workspace, and rebuild the pages that show them. Offline."""

import base64
import csv
import hashlib
import io
import json
from collections import Counter
from copy import deepcopy
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from PIL import Image, ImageOps

from . import ad_briefs, board as boards
from .ad_folder import AD_COLUMNS, read_folder, stop
from .ad_groups import PAGES, READ, choices, plain_guide, to_check
from .ad_store import State, Store, _dump, built, counted_as, filled, gaps, plan
from .ad_store import revision
from .ad_status import explain, quick_look, rule
from .ads_html import WHY, _name, many, render_ads, todo
from .assistant_labels import job, save_labels
from .contracts import NOT_SORTED, read
from .learning import write_current
from .review import check
from .workspace import load_workspace, reporting

SHEET = ("Ad", "Version", "What is missing", "Ad name", "Headline", "Post text")
SHEET += ("Button", "Link", "Files", "Format", "Question", "Market", "Goal", "Layout")
SHEET += ("Permission", "Version start date", "Key")
SAID = {"documented": "yes", "restricted": "no", "": ""}
KINDS = {"static": "image", "placed": "by placement"}
PICTURES = 100  # A board embeds its pictures, so it stays small enough to open.


def _today(zone="UTC"):
    """The day where the ad account is, because its results count by that day."""
    try:
        return datetime.now(ZoneInfo(zone)).date().isoformat()
    except (ZoneInfoNotFoundError, ValueError):
        return datetime.now(timezone.utc).date().isoformat()


def _here(state):
    return _today(state.settings.get("timezone", "UTC"))


def _covers(store, ads):
    """Small copies of the pictures someone may use, kept so the page builds quickly."""
    folder = store.root / "small"
    folder.mkdir(mode=0o700, exist_ok=True)
    covers, parts, cards = {}, [], []
    for ad in ads:
        version = ad["versions"][-1]
        if version["permission"] != "documented":
            continue
        own = [p for p in version["parts"] if p]
        parts += [*own[:1], *(other["part"] for other in version.get("others", []))]
        cards += own[1:]
    for part in parts + cards[: max(0, PICTURES * 2 - len(parts))]:
        if not part or part["media"] != "image":
            continue
        small = folder / f"{part['sha256']}.jpg"
        if not small.exists():
            out = io.BytesIO()
            with Image.open(store.media / part["file"]) as image:
                image = ImageOps.exif_transpose(image).convert("RGB")
                image.thumbnail((520, 520))
                image.info.clear()
                image.save(out, "JPEG", quality=80)
            partial = small.with_suffix(".part")
            partial.write_bytes(out.getvalue())
            partial.replace(small)
        text = base64.b64encode(small.read_bytes()).decode()
        covers[part["sha256"]] = "data:image/jpeg;base64," + text
    return covers


def _names(store, ads):
    """What the board calls campaigns, ad sets and labels, as on My ads."""
    ids = store.load().ids
    adsets = {}
    for key, slug in ids["adsets"].items():
        campaign, name = key.split("|", 1)
        adsets[campaign, slug] = _name(name)
    return dict(
        campaigns={slug: _name(name) for name, slug in ids["campaigns"].items()},
        adsets=adsets,
        axes={key: title for key, title, _ in PAGES},
        titles={v["name"]: _name(ad["name"]) for ad in ads for v in ad["versions"]},
        agreed={
            v["name"]: {
                axis: label["value"]
                for axis, label in (v["labels"] or {}).items()
                if label.get("agreed")
            }
            for ad in ads
            for v in ad["versions"]
        },
    )


def _board(store, result, brand, tax, cfg, brief, advice, named=None, quick=None):
    """The board, or a sentence that says why there is none."""
    page, delivery = store.root / "board.html", store.root / "delivery.csv"
    ran = {u["revision_id"]: u for u in (result.batch or {}).get("units", [])}
    spent = {}
    for ad in result.ads:
        for version in ad["versions"]:
            if version["days"] and not ad["results"]["empty"]:
                spent[version["name"]] = float(ad["results"]["spend"])
    names = sorted(spent.keys() & ran.keys(), key=lambda name: -spent[name])
    if not names:
        page.unlink(missing_ok=True)
        return None
    pictures = {}
    for name in names:
        unit = ran[name]
        if unit["checks"]["rights"] == "documented":
            for part in unit["parts"]:
                if part["media"] == "image":
                    found = next(store.media.glob(part["sha256"] + ".*"))
                    pictures.setdefault(part["sha256"], found)
    try:
        html = boards.board(
            brand,
            tax,
            result.batch,
            delivery,
            list(pictures.values())[:PICTURES],
            preferences=reporting(cfg, brief),
            result=named,
            quick=quick,
            loaded=_names(store, result.ads),
            # Only an existing test history has advice. Don't start one here: that
            # would lock the customer questions before anyone wrote them.
            advice=advice(result.batch)
            if advice and (store.root.parent / "learning/history.sqlite").exists()
            else None,
        )
    except ValueError as exc:
        page.unlink(missing_ok=True)
        return f"Not made. {exc}"
    write_current(page, html)
    return None


ASKED = 3  # Ads a person looks up in Ads Manager, at most.


def _command(workspace):
    from .pages import typed

    return lambda words: f"python kit.py --workspace {typed(workspace)} {words}"


def _quick(state):
    """The board looks at its own days too."""
    return quick_look([day for r in state.records.values() for day in r["days"]])


def load(workspace):
    """The saved ads with their labels and results, and what names the groups."""
    brand, tax, *_ = load_workspace(Path(workspace))
    state = Store(workspace).load()
    ads = built(state, brand, _here(state), taxonomy=tax["version"]).ads
    return brand, tax, ads, plain_guide(), state.settings


def refresh(workspace, *, advice=None, sheet=None):
    """Build My ads, the board and the files behind them from the saved ads."""
    store = Store(workspace)
    brand, tax, cfg, brief, _ = load_workspace(Path(workspace))
    state = store.load()
    result = built(state, brand, _here(state), taxonomy=tax["version"])
    for name, text in (
        ("batch.json", result.batch and _dump(result.batch)),
        ("delivery.csv", result.delivery),
    ):
        if text:
            write_current(store.root / name, text)
        else:
            (store.root / name).unlink(missing_ok=True)
    named, quick = state.settings.get("result"), _quick(state)
    problem = _board(store, result, brand, tax, cfg, brief, advice, named, quick)
    guide = plain_guide()
    page = render_ads(
        brand,
        result.ads,
        _covers(store, result.ads),
        state.settings,
        guide=guide,
        lists=choices(brand, tax),
        left_out=result.left_out,
        command=_command(workspace),
        briefs=ad_briefs.shown(workspace, brand, guide),
        rule=rule(result.ads, state.settings, quick),
        board=(store.root / "board.html").exists(),
        sheet=bool(store.sheet()) if sheet is None else sheet,
        quick=quick,
    )
    write_current(store.root / "index.html", page)
    return result, problem


def counts(workspace, brand, tax):
    """What the start page says about imported ads, or None before the first one."""
    if not (Path(workspace) / "ads/ids.json").is_file():
        return None
    state = Store(workspace).load()
    ads = built(state, brand, _here(state), taxonomy=tax["version"]).ads
    return dict(
        ads=len(ads),
        ready=sum(ad["compare"] for ad in ads),
        labelled=sum(ad["labelled"] for ad in ads),
    )


def _to_fix(folder, store, state, brand):
    """A sheet with one row for each ad that needs something, or no sheet at all."""
    rows = []
    for record in filled(state.records, brand).values():
        for version in record["versions"]:
            found = gaps(version, brand, first=version is record["versions"][0])
            if not found:
                continue
            kind = version["format"]
            rows.append(
                (
                    record["ad"],
                    version["n"],
                    " ".join(text for _, text in found),
                    record["name"],
                    version["headline"],
                    version["text"],
                    version["button"],
                    version["host"],
                    "",
                    KINDS.get(kind, kind),
                    version["question"],
                    version["market"],
                    version["goal"],
                    version["layout"],
                    SAID[version["permission"]],
                    version["changed"] or "",
                    state.key(record["ad"]),
                )
            )
    target = Path(folder) / "to-fix.csv"
    names = {title: key for key, titles in AD_COLUMNS.items() for title in titles}
    wrote = {
        f"{row[0]}|{row[1]}": {
            names[title]: str(cell).strip()
            for title, cell in zip(SHEET, row)
            if title in names
        }
        for row in rows
    }
    if not rows:
        target.unlink(missing_ok=True)
        write_current(store.root / "sheet.json", _dump(wrote))
        return 0
    out = io.StringIO(newline="")
    csv.writer(out).writerows([SHEET, *rows])
    # The mark at the start makes a spreadsheet read accents correctly.
    write_current(target, "\ufeff" + out.getvalue())
    write_current(store.root / "sheet.json", _dump(wrote))
    return len(rows)


def _checks(planned, result, needs):
    """What a person has to look at before saving, each under a name."""
    say = {}
    if planned.totals:
        say["compare"] = (
            "Compare the dates, spend, impressions and outbound clicks with Ads Manager."
            f" The results count as read on {planned.read_on}, in the timezone"
            f" {planned.settings['timezone']}. If that’s wrong, add --read-on or"
            " --timezone."
        )
    if planned.words_from:
        say["same_file"] = (
            f"This is the same ads.csv as on {planned.words_from}, so its words count as"
            " read then. If you exported it again and nothing had changed, add"
            f" --read-on {planned.read_on}."
        )
    if planned.new:
        say["edits"] = (
            "Ask if any ad’s words or pictures changed while it ran. The files may not"
            " show that. If so, give each version its own row and a Version start date."
        )
    # An edit with a start date was the person's own answer. Ask about the others.
    found = [
        name
        for name in planned.edited
        if not planned.records[name]["versions"][-1]["changed"]
    ]
    if found:
        say["found"] = (
            f"New words or pictures were found for {', '.join(found)}. The"
            " earlier version stays. If you only corrected a mistake, don’t confirm."
            " Correct it in to-fix.csv with the ad and version number."
        )
    if needs["Permission"]:
        say["permission"] = (
            f"{many(needs['Permission'], 'ad')} without a word on permission. If the"
            " person may use every picture in this folder, add --permission yes."
        )
    if planned.apart:
        n, more = len(planned.apart), len(planned.apart) - 20
        listed = ", ".join(planned.apart[:20]) + (f" and {more} more" * (more > 0))
        say["apart"] = (
            f"In {many(n, 'ad')}, a picture for stories or another place looks different"
            f" from the feed picture: {listed}. Are they versions of the same ad idea?"
            f" Then I’ll compare {'it' if n == 1 else 'them'}."
        )
    named = planned.settings.get("result")
    if planned.counted and not named:
        say["counted"] = (
            f"The page no longer counts {planned.counted}. You can choose a result again"
            " later."
        )
    elif planned.counted:
        say["counted"] = (
            f"The page now counts {counted_as(named)}. The saved {planned.counted} go"
            " away, because two kinds of results don’t add up. Older days can stay"
            " without a number."
        )
    unknown = [
        (called(ad), planned.unsure[ad["ad"]])
        for ad in sorted(result.ads, key=lambda ad: -float(ad["results"]["spend"]))
        if ad["ad"] in planned.unsure
    ]
    if unknown:
        # The ads come by spend. A few are enough to see what an empty day means.
        listed = "; ".join(f"{name}: {count}" for name, count in unknown[:ASKED])
        rest = len(unknown) - ASKED
        some = f" These spent the most of the {len(unknown)} ads with empty days."
        say["totals"] = (
            f"Meta left days empty, so I can’t be sure of {counted_as(named)}. Does Ads"
            f" Manager show the same totals from {planned.totals['first_day']} to"
            f" {planned.totals['last_day']}? {listed}."
            + (some if rest > 0 else "")
            + " If so, the empty days are zero and I can show what one cost."
        )
    if planned.earlier:
        say["earlier"] = (
            f"Some ads also have days before {planned.totals['first_day']} without a"
            f" number of results, from {planned.earlier}. They show no cost until that"
            " is known."
        )
    if "results" in planned.totals:
        say["rising"] = (
            "The results of the last days can still rise, because people can act days"
            " after they click."
        )
    if planned.replaced:
        say["replaced"] = (
            f"{many(planned.replaced, 'saved day changes', 'saved days change')} to the"
            " numbers in this file, because it was read later."
        )
    if planned.older:
        verb = "is" if planned.older == 1 else "are"
        say["older"] = (
            f"{many(planned.older, 'day')} in this file {verb} older than what is"
            " saved, so the saved numbers stay."
        )
    if planned.alike:
        say["alike"] = (
            f"The picture file changed for {', '.join(sorted(planned.alike))}, but it"
            " looks the same. If the picture itself changed, give the new one its own"
            " row and a Version start date."
        )
    empty = [
        ad for ad in result.ads if ad["results"]["empty"] and ad["ad"] in planned.here
    ]
    if empty:
        listed = "; ".join(f"{called(ad)}: {_which(ad)}" for ad in empty[:10])
        if len(empty) > 10:
            listed += f"; and {len(empty) - 10} more ads"
        say["empty"] = (
            f"{many(len(empty), 'ad has', 'ads have')} empty cells ({listed}). Look them"
            " up in Ads Manager. If the outbound clicks are zero on all of them, add"
            " --zeros-checked."
        )
    return say


def called(ad):
    """What a person calls the ad."""
    return ad["name"] or ad["ad"]


def _which(ad):
    """The empty days of an ad. Never a part of the list without saying so."""
    empty, days = ad["results"]["empty"], ad["results"]["days"]
    if len(empty) == days and days > 1:
        return f"all {days} days"
    more = f" and {len(empty) - 5} more days" if len(empty) > 5 else ""
    return ", ".join(empty[:5]) + more


def add_ads(
    workspace,
    folder,
    *,
    confirm=None,
    permission=False,
    zeros=False,
    read_on=None,
    currency=None,
    timezone=None,
    attribution=None,
    advice=None,
    named=False,
    none=False,
    same=None,
):
    brand, tax, *_ = load_workspace(Path(workspace))
    store = Store(workspace)
    today = _today(timezone) if timezone else _here(store.load())
    planned = plan(
        store,
        read_folder(folder),
        brand,
        today=today,
        read_on=read_on,
        permission=permission,
        zeros=zeros,
        currency=currency,
        timezone=timezone,
        attribution=attribution,
        none=none,
        same=same,
    )
    state = State(planned.ids, planned.settings, planned.records)
    result = built(state, brand, today, taxonomy=tax["version"])
    needs = Counter(
        title
        for record in filled(planned.records, brand).values()
        for version in record["versions"]
        for title, _ in gaps(version, brand, first=version is record["versions"][0])
    )
    report = dict(
        network=False,
        saved=bool(confirm),
        ads=len(result.ads),
        new=len(planned.new),
        edited=planned.edited,
        ready=sum(ad["compare"] for ad in result.ads),
        missing=dict(needs),
        waiting_spend=format(result.left_out, "f"),
        needs=[
            dict(ad=called(ad), needs=" ".join(todo(ad, ad["versions"][-1])))
            for ad in result.ads
            if ad["lacking"]
        ][:20],
    )
    if not confirm:
        report["nothing_new"] = _content(store.load()) == _content(state)
        notes = _checks(planned, result, needs)
        if "apart" in notes and not named:
            notes["apart"] += (
                " Add --same-idea yes for all, --same-idea with the names for some, or"
                " --same-idea no."
            )
        if planned.totals:
            report["results"] = {
                **planned.totals,
                "currency": planned.settings["currency"],
                "timezone": planned.settings["timezone"],
            }
            if "results" in planned.totals:
                name = counted_as(planned.settings.get("result"))
                report["results"]["result"] = name
        goals = Counter(ad["versions"][-1]["goal"] for ad in result.ads)
        report["goals"] = {goal or "missing": n for goal, n in goals.items()}
        report.update(
            check=notes if named else list(notes.values()),
            confirmation=planned.code,
            next="Nothing is saved yet. If this is right, run the same command again"
            f" with --confirm {planned.code}.",
        )
        return report
    check(
        confirm == planned.code,
        "Something changed since you looked. Run it without --confirm and look again.",
    )
    named = planned.settings.get("result")
    by_spend = sorted(result.ads, key=lambda ad: -float(ad["results"]["spend"] or 0))
    report.update(
        counted=named and counted_as(named),
        quick=_quick(planned),
        costs=[
            dict(
                ad=called(ad),
                spend=ad["results"]["spend"],
                results=ad["results"]["outcome"]["count"],
                each=ad["results"]["outcome"]["each"],
            )
            for ad in by_spend
            if named and ad["results"]["outcome"]["known"]
        ][:20],
        not_compared=[
            dict(ad=called(ad), why=WHY[ad["mixed"]])
            for ad in result.ads
            if ad["mixed"] and not ad["lacking"]
        ],
    )
    store.commit(planned)
    report["to_fix"] = _to_fix(folder, store, planned, brand)
    result, problem = refresh(workspace, advice=advice, sheet=bool(report["to_fix"]))
    from .pages import rebuild, shown

    rebuild(workspace)
    report.update(page=shown(store.root / "index.html"), board=problem)
    if not problem and (store.root / "board.html").exists():
        report["board"] = shown(store.root / "board.html")
    report["next"] = "Open the page My ads. It shows what each ad has and still needs."
    if report["to_fix"]:
        report["next"] += (
            " Fill in to-fix.csv in the ads folder and run the command again."
        )
    if report["ready"]:
        report["next"] += " To label the ads that are ready, run save-labels."
    return report


def _content(state):
    """What is saved, without the days on which the files were read."""
    settings = {k: v for k, v in state.settings.items() if k != "read"}
    records = deepcopy(state.records)
    for record in records.values():
        for version in record["versions"]:
            version["last_seen"] = None
            version["source"].pop("names", None)
        for day in record["days"].values():
            day["read_on"] = None
    return settings, records


def _contents(batch):
    """What each ad says and shows, to notice a change between listing and saving."""
    return {
        unit["revision_id"]: hashlib.sha256(
            json.dumps([unit["copy"], [p["sha256"] for p in unit["parts"]]]).encode()
        ).hexdigest()[:16]
        for unit in batch["units"]
    }


def label_ads(workspace, labels, assistant, *, locale="en", replace=False, advice=None):
    """List the imported ads for an assistant, or save what it wrote."""
    store = Store(workspace)
    brand, tax, *_ = load_workspace(Path(workspace))
    check(
        set(brand["needs"]) != {NOT_SORTED},
        "This workspace has no topics yet. Labels need customer questions, audiences and"
        " themes. Suggest some from the ads’ words, ask the person, and save them with"
        " save-topics.",
    )
    state = store.load()
    batch = built(state, brand, _here(state), taxonomy=tax["version"]).batch
    check(
        batch,
        "There are no ads to label yet. Bring them in with add-ads, or give a batch"
        " file and --media.",
    )
    media = [
        store.media / part["file"]
        for record in state.records.values()
        for version in record["versions"]
        for part in version["parts"]
        if part
    ]
    if not labels and not assistant:
        listed = job(
            brand,
            tax,
            batch,
            media,
            replace=replace,
            imported=True,
            fields={key for key, *_ in PAGES if key not in READ} | {"call_to_action"},
        )
        write_current(store.root / "listed.json", _dump(_contents(batch)))
        return listed
    check(
        labels and assistant, "To save labels, give --labels and --assistant together."
    )
    files, now = [read(path) for path in labels], _contents(batch)
    try:
        before = read(store.root / "listed.json")
    except (OSError, ValueError):
        before = {}
    names = {name for file in files if isinstance(file, dict) for name in file}
    changed = sorted(n for n in names & now.keys() if before.get(n) != now[n])
    stop(
        [
            f"{name}: Its words or pictures changed after you listed the ads. Run"
            " save-labels without --labels, and label it again."
            for name in changed
        ]
    )
    batch, report = save_labels(
        brand,
        tax,
        batch,
        media,
        files,
        assistant,
        locale=locale,
        replace=replace,
    )
    problem = _keep_labels(workspace, state, batch, advice)
    ask = _to_ask(workspace)
    report["next"] = (
        ASK_ONCE
        if ask
        else "Tell the person what you found. Then suggest briefs with "
        + _command(workspace)("next-briefs")
        + "."
    )
    del report["held_back"]
    return dict(report, ask=ask, see_them=_see(store, problem))


ASK_ONCE = (
    "You weren’t sure about the labels under ask, so no group uses them yet. Show the"
    " person the page Labels to check in My ads, and ask once per row, not per ad. If"
    " a row is right, run its if_yes. If it’s wrong, label those ads again with"
    " --replace. They can also leave it for later."
)


def _keep_labels(workspace, state, batch, advice=None):
    """Write new labels to the saved ads and build the pages again."""
    store = Store(workspace)
    found = {u["revision_id"]: u["vision"] for u in batch["units"]}
    for name, record in state.records.items():
        before = deepcopy(record)
        for version in record["versions"]:
            seen = found.get(revision(record, version))
            version["vision"] = seen or version["vision"]
        if record != before:
            write_current(store.root / "records" / f"{name}.json", _dump(record))
    return _again(workspace, advice)


def _again(workspace, advice):
    from .pages import rebuild

    _, problem = refresh(workspace, advice=advice)
    rebuild(workspace)
    return problem


def _see(store, problem):
    from .pages import shown

    pages = {"My ads": shown(store.root / "index.html")}
    if (store.root / "board.html").exists():
        pages["board"] = shown(store.root / "board.html")
    elif problem:
        pages["board"] = problem
    return pages


def _to_ask(workspace):
    """The unsure labels, one row per label and not per ad."""
    brand, _, ads, guide, _ = load(workspace)
    return [
        dict(
            label=row["title"],
            says=row["name"],
            ads=row["ads"],
            why=row["why"],
            if_yes=_command(workspace)(
                f"save-labels --agree {row['key']}={row['value']}"
            ),
        )
        for row in to_check(ads, brand, guide)
    ]


def agree(workspace, answers, *, advice=None):
    """Keep that a person looked at an unsure label and said it's right."""
    store = Store(workspace)
    brand, _, ads, guide, _ = load(workspace)
    rows = {f"{r['key']}={r['value']}": r for r in to_check(ads, brand, guide)}
    unknown = [text for text in answers if text not in rows]
    check(
        not unknown,
        f"No label waits for {', '.join(unknown)}. "
        + (f"These do: {', '.join(rows)}." if rows else "Nothing waits for an answer."),
    )
    state = store.load()
    for text in answers:
        row = rows[text]
        for name, record in state.records.items():
            for version in record["versions"]:
                if revision(record, version) in row["ads"]:
                    version["agreed"] = {
                        **version.get("agreed", {}),
                        row["key"]: row["value"],
                    }
    for name, record in state.records.items():
        write_current(store.root / "records" / f"{name}.json", _dump(record))
    problem = _again(workspace, advice)
    return dict(
        network=False,
        saved=True,
        agreed={text: rows[text]["ads"] for text in answers},
        ask=_to_ask(workspace),
        see_them=_see(store, problem),
    )


def minimum_spend(workspace, amount, *, advice=None):
    """Keep how much a group has to spend before My ads says how it's doing."""
    store = Store(workspace)
    state = store.load()
    check(state.records, "Load your ads first. Then My ads can say how they’re doing.")
    if amount.strip().lower() == "auto":
        state.settings.pop("minimum", None)
    else:
        try:
            value = Decimal(amount.replace(",", ""))
        except InvalidOperation:
            value = Decimal("nan")
        check(
            value.is_finite() and 0 < value <= 10**9,
            "Give an amount above 0, such as 250, or auto.",
        )
        state.settings["minimum"] = format(value.quantize(Decimal("0.01")), "f")
        if value == value.to_integral():
            state.settings["minimum"] = str(int(value))
    write_current(store.root / "settings.json", _dump(state.settings))
    problem = _again(workspace, advice)
    ads = built(state, load_workspace(Path(workspace))[0], _here(state)).ads
    now = rule(ads, state.settings, _quick(state))
    return dict(
        network=False,
        saved=True,
        minimum=now and now["minimum"],
        currency=state.settings.get("currency"),
        rule=explain(now)
        or "There is no status yet, because no result counts or none came.",
        see_them=_see(store, problem),
    )


def tag_loaded(
    workspace, model, *, revisions=None, confirm=None, advice=None, **options
):
    """Label the loaded ads with a person's own Gemini key, up to 20 at a time.

    The first run lists what it would send and keeps that list. The second one, with
    its code, sends exactly that.
    """
    from .tag_batch import MAX_CALLS, tag_batch

    store = Store(workspace)
    brand, tax, ads, _, _ = load(workspace)
    check(
        set(brand["needs"]) != {NOT_SORTED},
        "This workspace has no topics yet. Save them with save-topics first.",
    )
    state = store.load()
    batch = built(state, brand, _here(state), taxonomy=tax["version"]).batch
    check(batch, "There are no ads to label yet. Load your ads first.")
    kept = store.root / "to-tag.json"
    if confirm:
        check(kept.exists(), "Run this without --confirm first, to see what it sends.")
        listed = read(kept)
        check(
            _contents(listed) == _contents(batch),
            "Your ads changed after you saw the list. Run it without --confirm again.",
        )
        batch = listed
    files = {
        part["sha256"]: store.media / part["file"]
        for record in state.records.values()
        for version in record["versions"]
        for part in version["parts"]
        if part
    }
    spent = {v["name"]: v["sums"]["spend"] for ad in ads for v in ad["versions"]}
    fits = [
        unit
        for unit in batch["units"]
        if not unit["vision"]
        and unit["checks"]["rights"] == "documented"
        and unit["completeness"] == "full"
        and all(files[p["sha256"]].stat().st_size <= 15_000_000 for p in unit["parts"])
    ]
    fits.sort(key=lambda unit: -spent.get(unit["revision_id"], 0))
    chosen = revisions or [unit["revision_id"] for unit in fits[:MAX_CALLS]]
    check(
        chosen,
        "No ad can go to the agent now. It needs a picture you may use, a file of up to"
        " 15 MB, and no labels yet.",
    )
    media = {
        p["sha256"]
        for u in batch["units"]
        if u["revision_id"] in chosen
        for p in u["parts"]
    }
    output = store.root / "agent" / (confirm or "preview")
    report = tag_batch(
        brand,
        tax,
        batch,
        [files[name] for name in sorted(media)],
        model,
        output,
        revisions=chosen,
        confirm=confirm,
        **options,
    )
    report["later"] = max(0, len(fits) - len(chosen))
    if report["dry_run"]:
        write_current(kept, _dump(batch))
        return report
    problem = _keep_labels(workspace, state, read(output / "batch.json"), advice)
    kept.unlink(missing_ok=True)
    return dict(report, ask=_to_ask(workspace), see_them=_see(store, problem))
