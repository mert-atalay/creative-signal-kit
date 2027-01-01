"""Bring many ads into a workspace, and rebuild the pages that show them. Offline."""

import base64
import csv
import io
import tempfile
import sys
from collections import Counter
from contextlib import suppress
from copy import deepcopy
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from functools import partial
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from PIL import Image, ImageOps

from . import ad_briefs, in_order, new_ads, board as boards
from .ad_folder import AD_COLUMNS, read_folder
from .ad_groups import PAGES, READ, choices, coverage, known, plain_guide, to_check
from .ad_groups import ASKED_FIRST, EDITABLE, MESSAGE, unlike, waiting
from .ad_store import State, Store, _dump, built, counted_as, filled, gaps, plan
from .ad_store import other_places, revision, status_day, verified
from .ad_status import WEEK, cents, explain, no_status, quick_look, rule
from .ads_data import campaigns, plain_name, titles
from .ads_html import WHY, many, render_ads, todo
from .assistant_labels import code_of, job, save_labels
from .contracts import NOT_SORTED, read
from .learning import write_current
from .problems import listed
from .review import check
from .shapes import eight_bits
from .sheet_cells import mark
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


def _covers(store, ads, left):
    """Small copies of the pictures someone may use, kept so the page builds quickly.

    `left` gets a sentence for each ad whose file is missing or isn't the loaded one.
    """
    covers, parts, cards, kept = {}, [], [], in_order.Kept(store.root.parent)
    for ad in ads:
        version = ad["versions"][-1]
        if version["permission"] != "documented":
            continue
        own = [p for p in version["parts"] if p]
        mine = [*own[:1], *(other["part"] for other in version.get("others", []))]
        parts += [(ad["ad"], part) for part in mine]
        cards += [(ad["ad"], part) for part in own[1:]]
    for name, part in parts + cards[: max(0, PICTURES * 2 - len(parts))]:
        if part and part["media"] == "image" and part["sha256"] not in covers:
            try:
                covers[part["sha256"]] = _small(store, part)
            except (ValueError, OSError):
                left.append(_not_shown(name))
        elif part and part["media"] == "video" and (still := _still(kept, part)):
            covers[part["sha256"]] = still
    return covers


def _still(kept, part):
    """A small copy of one still of a video, if somebody made them."""
    home = kept.folder(part)
    with suppress(ValueError, OSError):
        if row := in_order.showing(kept, part):
            return _small(SimpleNamespace(root=home, media=home), row)
    return None


def _not_shown(name):
    """What the page says about a picture that it can't show."""
    return (
        f"The picture of {name} isn’t shown, because its saved file is missing or was"
        " changed. Load your ads again with the original picture."
    )


def _save_small(store, digest, copy):
    """Keep a local copy. A filename cannot prove which original made a thumbnail."""
    folder = store.root / "small"
    if folder.is_symlink():
        return
    folder.mkdir(mode=0o700, exist_ok=True)
    small = folder / f"{digest}-{sha256(copy).hexdigest()}.jpg"
    if not small.is_symlink() and small.is_file():
        with small.open("rb") as kept:
            if kept.read(len(copy) + 1) == copy:
                return
    with tempfile.TemporaryDirectory(dir=folder, prefix=".small-") as staging:
        part = Path(staging) / "picture"
        part.write_bytes(copy)
        part.replace(small)
    for old in folder.glob(f"{digest}-*.jpg"):
        if old != small:
            old.unlink()


def _small(store, part, *, rendered=None):
    """Use verified source bytes or a copy already made from them on this page."""
    raw = verified(store.media, part)
    digest = part["sha256"]
    if rendered is not None and digest in rendered:
        return rendered[digest]
    out = io.BytesIO()
    with Image.open(io.BytesIO(raw)) as image:
        image = eight_bits(ImageOps.exif_transpose(image)).convert("RGB")
        image.thumbnail((520, 520))
        image.info.clear()
        image.save(out, "JPEG", quality=80)
    copy = out.getvalue()
    with suppress(OSError):
        _save_small(store, digest, copy)
    return "data:image/jpeg;base64," + base64.b64encode(copy).decode()


def small(workspace):
    """Makes the copy of a picture that can go out: smaller, and only its pixels."""
    return partial(_small, Store(workspace))


def _fresh(workspace, covers, left):
    """The new ads for the page. Their pictures join the others in `covers`."""
    rows, drafts = new_ads.shown(workspace), new_ads.Drafts(workspace)
    kept = in_order.Kept(workspace)
    for row in rows:
        first = row.pop("parts")[0]
        said = row.pop("permission")
        if row.pop("draft_missing") and said == "documented":
            left.append(new_ads.restore_picture(row["id"]))
        if said != "documented":
            row["art"] = "Hidden until you say you may use it"
            if said == "restricted":
                row["art"] = "Hidden, because you may not use it"
        elif first["media"] != "image":
            if still := _still(kept, first):
                covers[first["sha256"]], row["pic"] = still, first["sha256"]
            else:
                row["art"] = "Video"
        else:
            try:
                covers[first["sha256"]] = _small(drafts, first)
                row["pic"] = first["sha256"]
            except (ValueError, OSError):
                row["art"] = "Not shown. Its saved file is missing or was changed"
                left.append(new_ads.restore_picture(row["id"]))
        if one := row.get("in_order"):
            row["in_order"] = _steps(workspace, drafts, one, covers)
    return rows


def _steps(workspace, store, one, covers):
    """The cards or stills of one ad with small copies. A lost one only has its words."""
    steps = []
    for row in one["steps"]:
        row, part = {k: v for k, v in row.items() if k != "part"}, row["part"]
        folder = store
        if one["kind"] == "video":  # Its stills have a folder of their own.
            home = Path(one["folder"])
            folder = SimpleNamespace(root=home, media=home)
        with suppress(ValueError, OSError):
            if part["sha256"] not in covers:
                covers[part["sha256"]] = _small(folder, part)
            row["pic"] = part["sha256"]
        steps.append(row)
    return {k: v for k, v in one.items() if k != "folder"} | dict(steps=steps)


def _in_order(workspace, store, ads, covers):
    """What somebody read in order of the ads that ran, for the version people see now."""
    kept, found = in_order.Kept(workspace), {}
    if kept.root.is_dir():
        for ad in ads:
            if one := in_order.panel(kept, ad["versions"][-1]):
                found[ad["ad"]] = _steps(workspace, store, one, covers)
    return found


def _names(store, ads):
    """What the board calls campaigns, ad sets and labels, as on My ads."""
    ids = store.load().ids
    adsets = {}
    for key, slug in ids["adsets"].items():
        campaign, name = key.split("|", 1)
        adsets[campaign, slug] = plain_name(name)
    now, called_ = campaigns(ads), titles(ads)
    return dict(
        campaigns={
            slug: now.get(name) or plain_name(name)
            for name, slug in ids["campaigns"].items()
        },
        adsets=adsets,
        axes={key: title for key, title, _ in PAGES},
        titles={v["name"]: called_[ad["ad"]] for ad in ads for v in ad["versions"]},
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


def _board(
    store, result, brand, tax, cfg, brief, advice, named=None, quick=None, early=False
):
    """The board, or a sentence that says why there is none.

    `early` is if too few days have results, so it doesn't open with what one costs.
    """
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
    pictures, stills, kept = {}, {}, in_order.Kept(store.root.parent)
    files = {
        part["sha256"]: part
        for ad in result.ads
        for version in ad["versions"]
        for part in version["parts"]
        if part
    }
    for name in names:
        unit = ran[name]
        if unit["checks"]["rights"] == "documented":
            for part in unit["parts"]:
                file = files.get(part["sha256"])
                if part["media"] == "video" and file and len(stills) < PICTURES:
                    if copy := _still(kept, file):
                        stills[name] = copy.partition("base64,")[2]
                if part["media"] != "image" or not file:
                    continue
                if part["sha256"] in pictures or len(pictures) == PICTURES:
                    continue
                # Without its file the board only leaves out this picture.
                with suppress(ValueError):
                    pictures[part["sha256"]] = verified(store.media, file)
    try:
        html = boards.board(
            brand,
            tax,
            result.batch,
            delivery,
            list(pictures.values()),
            preferences=reporting(cfg, brief),
            result=named,
            quick=quick,
            early=early,
            loaded=dict(_names(store, result.ads), stills=stills),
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
    return quick_look([dict(daily=r["days"]) for r in state.records.values()])


def _on_board(state):
    """All the days, also without results. The board counts those by itself for a cost."""
    days = {day for r in state.records.values() for day in r["days"]}
    return len(days) if len(days) <= WEEK else 0


def load(workspace):
    """The saved ads with their labels and results, and what names the groups."""
    brand, tax, *_ = load_workspace(Path(workspace))
    state = Store(workspace).load()
    ads = built(state, brand, _here(state), taxonomy=tax["version"]).ads
    return brand, tax, ads, plain_guide(), state.settings


def refresh(workspace, *, advice=None, sheet=None, report=None, board=True):
    """Build My ads, the board and the files behind them from the saved ads.

    A new ad is in none of the other files. So `board=False` writes only My ads.
    """
    store = Store(workspace)
    brand, tax, cfg, brief, _ = load_workspace(Path(workspace))
    state = store.load()
    result = built(state, brand, _here(state), taxonomy=tax["version"])
    problem = None
    if board:
        for name, text in (
            ("batch.json", result.batch and _dump(result.batch)),
            ("delivery.csv", result.delivery),
        ):
            if text:
                write_current(store.root / name, text)
            else:
                (store.root / name).unlink(missing_ok=True)
        named, quick = state.settings.get("result"), _on_board(state)
        early = bool(_quick(state))
        problem = _board(
            store, result, brand, tax, cfg, brief, advice, named, quick, early
        )
    left = []
    guide, covers = plain_guide(), _covers(store, result.ads, left)
    from .pair_review import opening_history
    from . import message_review, signals_view, week

    readings, notice = message_review.saved_with_notice(store, brand, tax, result.ads)
    if notice:
        print(notice, file=sys.stderr)
        if report is not None:
            report["message_review_notice"] = notice
    page = render_ads(
        brand,
        result.ads,
        covers,
        state.settings,
        fresh=_fresh(workspace, covers, left),
        in_order=_in_order(workspace, store, result.ads, covers),
        starts=in_order.starts(in_order.Kept(workspace), result.ads, every=True),
        opening_comparisons=opening_history(workspace, include_evidence=True),
        message_reviews=readings,
        message_review_notice=notice,
        meta_signals=signals_view.shown(
            workspace, result.ads, brand, guide, state, _here(state)
        ),
        week=week.shown(
            workspace,
            result.ads,
            state.settings,
            brand,
            guide,
            choices(brand, tax),
            _here(state),
        ),
        guide=guide,
        lists=choices(brand, tax),
        left_out=result.left_out,
        command=_command(workspace),
        briefs=ad_briefs.shown(
            workspace,
            brand,
            guide,
            state.settings,
            result.ads,
            partial(_small, store, rendered=covers),
        ),
        board=(store.root / "board.html").exists(),
        media_gaps=[*dict.fromkeys(left)],
        sheet=bool(store.sheet()) if sheet is None else sheet,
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
    cells = [[mark(c) if isinstance(c, str) else c for c in row] for row in rows]
    csv.writer(out).writerows([SHEET, *cells])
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
    if planned.corrected_timezone:
        say["timezone_change"] = (
            f"The first import assumed UTC. All saved results will use"
            f" {planned.settings['timezone']} with their original calendar dates."
            " Confirm that the original export used this timezone."
        )
    if planned.words_from:
        say["same_file"] = (
            f"This is the same ads.csv as on {planned.words_from}, so its words count as"
            " read then. If you exported it again and nothing had changed, add"
            f" --read-on {planned.read_on}."
        )
    if planned.asked:
        some = [ad for ad in result.ads if ad["ad"] in planned.asked]
        why = [f"{called(ad)} ({planned.asked[ad['ad']]})" for ad in some[:10]]
        more = f"; and {len(some) - 10} more" if len(some) > 10 else ""
        say["status"] = (
            f"Nobody can tell if these ads run now: {'; '.join(why)}{more}. Look in Ads"
            " Manager, and write Active or Paused under Status in ads.csv."
        )
    if planned.status_from:
        say["status_from"] = (
            f"This is the same ads.csv as on {planned.status_from}. So the kit knows"
            " which ads ran then, and not which ones run now. To know that, export"
            " ads.csv again."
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
    filled_ = [ad for ad in result.ads if ad["versions"][-1]["from_catalog"]]
    if catalog_ := [ad for ad in filled_ if ad["ad"] in planned.new]:
        n, more = len(catalog_), len(catalog_) - 20
        names = ", ".join(map(called, catalog_[:20])) + (f" and {more} more" * (more > 0))
        say["catalog"] = (
            f"{many(n, 'ad')} {'takes its' if n == 1 else 'take their'} words from your"
            f" product catalog: {names}. Your files have only the name of the field, such"
            " as {{product.name}}, and not the words people saw. So the kit goes by the"
            f" picture of {'this ad' if n == 1 else 'these ads'}."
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
    if planned.goal:
        say["goal"] = (
            f"Your goal of {planned.goal} was for another result, so it goes away too."
            " You can set a new one with good-cost."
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
            "results.csv left days empty, so I can’t be sure of"
            f" {counted_as(named)}. Does Ads"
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
            f" saved, so the saved numbers stay. Those count as read on"
            f" {planned.older_than}. If that day is wrong, export these days again"
            " today, and load that file without --read-on."
        )
    if planned.moved:
        say["moved"] = _moved(planned.moved)
    if planned.stays:
        say["stays"] = _stays(planned.stays)
    if planned.alike:
        say["alike"] = (
            f"The picture file changed for {', '.join(sorted(planned.alike))}, but it"
            " looks the same. If the picture itself changed, give the new one its own"
            " row and a Version start date."
        )
    here = [ad for ad in result.ads if ad["ad"] in planned.here]
    if found := _gone(here, "clicks"):
        say["empty"] = (
            f"{found[0]} no number for outbound clicks ({found[1]}). It’s blank in"
            " results.csv. Look them up in Ads Manager. If the outbound clicks are zero on all of them, add"
            " --zeros-checked."
        )
    for key in ("spend", "impressions"):
        if found := _gone(here, key):
            say[f"no_{key}"] = (
                f"{found[0]} no number for {key} ({found[1]}). It’s blank in results.csv,"
                " and the kit can’t work it out. Export these days again, or fill the numbers in from Ads Manager."
            )
    return say


def _moved(files):
    """Which files had a wrong day, and which day counts now."""
    said = []
    for was, now in dict.fromkeys(files.values()):
        names = [name for name, days in files.items() if days == (was, now)]
        verb = "counts" if len(names) == 1 else "count"
        said.append(f"{listed(names)} now {verb} as read on {now}, not on {was}.")
    return " ".join(said)


def _stays(files):
    """Which files keep a later day than the person says, and the way out."""
    said = []
    for day in dict.fromkeys(files.values()):
        names = [name for name, on in files.items() if on == day]
        verb = "counts" if len(names) == 1 else "count"
        it = "it" if len(names) == 1 else "them"
        said.append(
            f"{listed(names)} still {verb} as read on {day}, because you loaded {it}"
            f" for that day before. If it’s wrong, export {it} again today, and load"
            f" {it} without --read-on."
        )
    return " ".join(said)


def _gone(ads, key):
    """How many ads miss one number, and on which days. Nothing if none does."""
    ads = [ad for ad in ads if key in ad["results"]["gone"]]
    if not ads:
        return None
    listed = "; ".join(f"{called(ad)}: {_which(ad, key)}" for ad in ads[:10])
    if len(ads) > 10:
        listed += f"; and {len(ads) - 10} more ads"
    return many(len(ads), "ad has", "ads have"), listed


def called(ad):
    """What a person calls the ad."""
    return ad["name"] or ad["ad"]


def _which(ad, key):
    """The empty days of an ad. Never a part of the list without saying so."""
    empty, days = ad["results"]["gone"][key], ad["results"]["days"]
    if len(empty) == days and days > 1:
        return f"all {days} days"
    more = f" and {len(empty) - 5} more days" if len(empty) > 5 else ""
    return ", ".join(empty[:5]) + more


def _none_ready(report, planned, brand):
    """Why no ad can be compared yet, and the shortest way out. Usually one answer."""
    if report["ready"] or not report["ads"]:
        return ""
    said = "No ad is ready to compare yet."
    lacks = Counter(
        title
        for record in filled(planned.records, brand).values()
        for title, _ in gaps(
            record["versions"][-1], brand, first=len(record["versions"]) == 1
        )
    )
    every = [title for title in report["missing"] if lacks[title] == report["ads"]]
    others = [title for title in every if title not in ("Question", "Permission")]
    if others:  # The question alone wouldn't help.
        said += f" Every ad lacks {listed(others)}."
    if "Question" not in every:
        return f"{said} needs says what each one lacks."
    named = [record["campaign"] for record in planned.records.values()]
    campaigns, bare = {*named} - {""}, named.count("")
    ways = listed([key for key in brand["needs"] if key != NOT_SORTED], "or")
    once = f"once for each of your {len(campaigns)} campaigns"
    if len(campaigns) < 2:
        once = "once" if campaigns else "in each row"
    alone = ""
    if bare and campaigns:
        has = "ad has" if bare == 1 else "ads have"
        alone = f" {bare} {has} no campaign, so write it in each of those rows."
    others = " The other ads of that campaign take the same one." if campaigns else ""
    return (
        f"{said} Your workspace has {len(brand['needs'])} customer questions, and no ad"
        f" says which one it answers. Write {ways} under Question {once}.{others}{alone}"
        " Your results are kept while they wait."
        " Permission isn’t needed for that. It decides if a page may show the picture"
        " and if it may go to whoever labels it."
    )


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
    looked=False,
    said=False,
):
    """`looked` keeps the days of these files at once if they say nothing new.

    An older file could undo what they confirm otherwise.
    """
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
        said=said,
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
        **_waiting(**result.left_out),
        needs=[
            dict(ad=called(ad), needs=" ".join(todo(ad, ad["versions"][-1])))
            for ad in result.ads
            if ad["lacking"]
        ][:20],
    )
    waits = _none_ready(report, planned, brand)
    if waits:
        report["none_ready"] = waits
    if not confirm:
        before = store.load()
        # An older file that says something else isn't nothing, also if it changes nothing.
        equal = _content(before) == _content(state)
        report["nothing_new"] = equal and not (
            planned.older or planned.moved or planned.stays
        )
        if looked and report["nothing_new"] and before.records != state.records:
            store.commit(planned)
            _again(workspace, advice)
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
                **_known(ad["results"]),
                each=cents(ad["results"]["outcome"]["each"]),
            )
            for ad in by_spend
            if named
            and (
                ad["results"]["outcome"]["known"] or ad["results"]["outcome"]["unknown"]
            )
        ][:20],
        not_compared=[
            dict(ad=called(ad), why=WHY[ad["mixed"]])
            for ad in result.ads
            if ad["mixed"] and not ad["lacking"]
        ],
    )
    store.commit(planned)
    report["to_fix"] = _to_fix(folder, store, planned, brand)
    if report["to_fix"]:
        report["to_fix_file"] = str((Path(folder) / "to-fix.csv").resolve())
    result, problem = refresh(
        workspace, advice=advice, sheet=bool(report["to_fix"]), report=report
    )
    from .pages import rebuild, shown

    rebuild(workspace)
    report.update(page=shown(store.root / "index.html"), board=problem)
    if not problem and (store.root / "board.html").exists():
        report["board"] = shown(store.root / "board.html")
    report["next"] = "Open the page My ads. It shows what each ad has and still needs."
    if report["to_fix"]:
        report["next"] += (
            f" Fill in {report['to_fix_file']} and run the command again. The kit reads"
            " it together with your own files and never changes those."
        )
    if waits:
        report["next"] += f" {waits}"
    if report["ready"]:
        report["next"] += " To label the ads that are ready, run save-labels."
    return report


def _known(results):
    """What an ad cost and got, as far as it's known. No number at all isn't 0."""
    outcome, empty = results["outcome"], len(results["gone"].get("spend", ()))
    row = dict(spend=results["spend"], blank=empty, unknown=outcome["unknown"])
    row["results"] = outcome["count"] if outcome["known"] else None
    found = known(row)
    there = [key for key in ("spend", "results") if found[key] is not None]
    return found | {key: row[key] for key in there}


def _waiting(spend, blank):
    """What the ads that wait have cost, or the least it can be."""
    said = None if blank and not spend else format(spend, "f")
    days = {"waiting_days_without_spend": blank} if blank else {}
    return dict(waiting_spend=said) | days


def _content(state):
    """What is saved, without the days on which the files were read."""
    files = ("read", "read_history", "listed", "marks")
    settings = {k: v for k, v in state.settings.items() if k not in files}
    records = deepcopy(state.records)
    newest = max((day for r in records.values() for day in r["days"]), default="")
    for record in records.values():
        # A newer status only matters if the numbers were newer than the old one.
        record["status_on"] = status_day(record) < newest
        record["unsure"] = record.get("unsure", False)
        for name in ("status_by", "said_on"):
            record.pop(name, None)
        for version in record["versions"]:
            version["last_seen"] = None
            for name in ("page_on", "said_on", "looks"):
                version.pop(name, None)
            version["source"].pop("names", None)
            if not version.get("linked"):  # It says how long a corrected page holds.
                version["source"].pop("page_on", None)
        for day in record["days"].values():
            day["read_on"] = None
            day.pop("looks", None)
    return settings, records


def _contents(batch):
    """What each ad says and shows, to notice a change between listing and sending."""
    return {unit["revision_id"]: code_of(unit) for unit in batch["units"]}


LABEL_WAYS = [
    dict(
        choose="assistant",
        name="Easy: the assistant you’re using now",
        needs="Nothing else. No extra key and nothing to install.",
        good_for="Getting started, and up to a few dozen ads.",
        limits="It only works while you’re in the chat. If you change the assistant or"
        " its model, labels can turn out differently.",
    ),
    dict(
        choose="gemini, or hosted for an agent of your own",
        name="Advanced: your own vision agent",
        needs="A Gemini API key, or an agent you host yourself, such as in Google Cloud.",
        good_for="Many ads, and the same model and instructions each time.",
        limits="The provider may charge you. The Gemini route first shows what it would"
        " send. Live testing used fictional ads. Tags without evidence stay unresolved.",
    ),
]


def _ask_how(workspace):
    """One question before the first labels: who makes them."""
    return dict(
        network=False,
        saved=False,
        step="choose",
        say="How would you like to label your ads?",
        options=LABEL_WAYS,
        then="Ask the person in plain words and wait. Nobody has measured which way is"
        " more accurate, so don’t promise that. Then run "
        + _command(workspace)("save-labels --with assistant")
        + ", or with gemini or hosted in place of assistant. They can change it later"
        " with the same command.",
    )


def _use_gemini(workspace):
    """What someone does who chose Gemini. The assistant never sees the key."""
    return dict(
        network=False,
        saved=False,
        step="agent",
        say="Your Gemini agent labels the ads, up to 20 at a time. The first run only"
        " shows what it would send.",
        then="The person sets their key as GEMINI_API_KEY themselves. Never ask for it in"
        " the chat. Ask which Gemini model they want to use. Then run "
        + _command(workspace)(
            "tag-batch --model MODEL_ID --share-glossary --share-labels"
        )
        + ". Tell them what it would send, and add --allow-upload and --confirm with"
        " the code only after a yes. To label with the assistant after all, run "
        + _command(workspace)("save-labels --with assistant")
        + ".",
    )


def label_ads(
    workspace,
    labels,
    assistant,
    *,
    locale="en",
    replace=False,
    labeller=None,
    advice=None,
):
    """List the imported ads for whoever labels them, or save what they wrote."""
    store = Store(workspace)
    brand, tax, *_ = load_workspace(Path(workspace))
    check(
        set(brand["needs"]) != {NOT_SORTED},
        "This workspace has no topics yet. Labels need customer questions, audiences and"
        " themes. Run save-topics first. It lists what your ads say and what to write.",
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
    chosen = labeller or state.settings.get("labeller")
    made_by = [u["vision"]["model_ref"] for u in batch["units"] if u["vision"]]
    if not chosen and made_by:  # They began before the kit asked.
        own = not any(name.startswith("assistant-") for name in made_by)
        chosen = "gemini" if own else "assistant"
    if not labels and not assistant:
        if not chosen:
            return _ask_how(workspace)
        if _remember(store, state, chosen):
            refresh(workspace, advice=advice)
        if chosen == "gemini":
            reply = _use_gemini(workspace)
            if reread := _to_reread(workspace):
                reply["offers_to_reread"] = reread
                reply["then"] += (
                    " The offers under offers_to_reread don’t count yet, because the"
                    " labels don’t prove them. Those ads need new labels."
                )
            asked = _to_ask(workspace)
            if asked["ask"]:
                reply["then"] += f" {ASK_ONCE}"
            return reply | asked
        listed = job(
            brand,
            tax,
            batch,
            media,
            replace=replace,
            imported=True,
            fields=ASKED_OF_EACH,
        )

        not_ready = _not_ready(state, brand, tax)
        if not listed["to_label"]:
            return _all_labelled(workspace, len(batch["units"]), not_ready)
        if chosen == "hosted":
            listed["next"] = (
                "Give this list and the files to the person’s own agent, or save it for"
                f" them. It does this: {listed['next']} NAME is the name of the agent."
            )
        if _from_catalog(state, brand, listed["to_label"]):
            listed["next"] += " " + FIELDS_ONLY
        if _shown_elsewhere(store, state, brand, listed["to_label"]):
            listed["next"] += " " + ELSEWHERE
        listed["not_ready"] = not_ready
        listed["next"] += " " + NOT_READY if not_ready else ""
        if _show_films(workspace, batch, listed["to_label"]):
            listed["next"] += " " + STILLS
        from .pages import shown

        path = store.root / "to-label.json"
        write_current(path, _dump(listed))
        whole = f"If this reply is cut off, all of it is in {shown(path)}."
        return dict(whole_list=whole, **_counted(workspace), **listed)
    check(
        labels and assistant, "To save labels, give --labels and --assistant together."
    )
    files = [read(path) for path in labels]
    batch, report = save_labels(
        brand,
        tax,
        batch,
        media,
        files,
        assistant,
        locale=locale,
        replace=replace,
        fields=ASKED_OF_EACH,
    )
    _remember(store, state, chosen or "assistant")
    problem = _keep_labels(workspace, state, batch, advice)
    asked = _to_ask(workspace)
    report["next"] = _after(workspace, asked)
    del report["held_back"]
    alike = _look_alikes(workspace)
    bare, reread = _no_question(workspace), _to_reread(workspace)
    report["next"] += (" " + ASK_ALIKE if alike else "") + (" " + BARE if bare else "")
    report["next"] += " " + REREAD if reread else ""
    waits = dict(asked, look_alikes=alike, no_question=bare, offers_to_reread=reread)
    # The list is about versions. My ads counts ads, so the report says both.
    report["versions_ready"] = report.pop("ads")
    report["versions_labelled"] = report.pop("labelled")
    counted = _counted(workspace)
    return dict(counted, **report, **waits, see_them=_see(store, problem))


def _counted(workspace):
    """How many ads have labels, in the same words and numbers as My ads."""
    _, _, ads, _, _ = load(workspace)
    n = coverage(ads)
    said = f"{n['labelled']} of {many(n['ads'], 'ad')} have labels."
    if n["versions"] > n["ads"]:
        said += (
            f" An ad you edited has more than one version, so that is"
            f" {n['versions_labelled']} of {n['versions']} versions."
        )
    if open_ := n["labelled"] - n["clear"]:
        said += f" For {n['clear']} it’s clear" if n["clear"] else " It isn’t clear yet"
        said += " which question they answer and who they speak to."
        if asked := waiting(ads, MESSAGE):
            said += f" {asked} {'waits' if asked == 1 else 'wait'} for a yes."
        if left := min(waiting(ads, MESSAGE, unknown=True), open_ - asked):
            said += f" You couldn’t tell for {left}, so {'it stays' if left == 1 else 'they stay'} open."
        if silent := open_ - asked - left:
            said += f" {silent} {'doesn’t' if silent == 1 else 'don’t'} show it clearly."
    if waits := n["ads"] - n["ready"]:
        what = "it needs" if waits == 1 else "they need"
        said += f" {waits} can’t take labels before you add what {what}."
    return dict(say=said, counts=n)


FIELDS_ONLY = (
    "Under from_catalog, Meta fills in the words from a product catalog, and nobody knows"
    " them. Label those ads for the picture and the words that are there, and don’t guess"
    " the product."
)


def _from_catalog(state, brand, rows):
    """Name the words of each ad that come from a product catalog. True if there are any."""
    called_ = dict(headline="headline", text="primary", cards="cards")
    found = {
        revision(record, version): [called_[key] for key in version["from_catalog"]]
        for record in filled(state.records, brand).values()
        for version in record["versions"]
        if version["from_catalog"]
    }
    for row in rows:
        if row["ad"] in found:
            row["from_catalog"] = found[row["ad"]]
    return any("from_catalog" in row for row in rows)


ELSEWHERE = (
    "Under other_places are pictures that an ad shows in stories or other places. Label"
    " only files. Open the others too, and tell the person if one of them promises"
    " something else or has a condition of the offer. No label covers that."
)


def _shown_elsewhere(store, state, brand, rows):
    """Name the other pictures of each ad. True if there are any."""
    found = {
        revision(record, version): [str(store.media / part["file"]) for part in parts]
        for record in filled(state.records, brand).values()
        for version in record["versions"]
        if (parts := other_places(version))
    }
    for row in rows:
        if row["ad"] in found:
            row["other_places"] = found[row["ad"]]
    return any("other_places" in row for row in rows)


NOT_READY = (
    "The ads under not_ready can’t take labels yet. Tell the person what each one needs."
    " What’s missing goes in to-fix.csv in their ads folder. Then run add-ads again."
)


def _not_ready(state, brand, tax):
    """The ads that can't take labels yet, and what each one needs."""
    result = built(state, brand, _here(state), taxonomy=tax["version"])
    ours = {unit["revision_id"] for unit in result.batch["units"]}
    return [
        dict(
            ad=version["name"],
            needs=WHY.get(version["mixed"]) or " ".join(todo(ad, version)),
        )
        for ad in result.ads
        for version in ad["versions"]
        if version["name"] not in ours
    ]


BARE = (
    "The ads under no_question have no customer question, so nothing compares what they"
    " say. Look at them again, or ask the person which question they answer."
)


def _no_question(workspace):
    """The labelled ads that show no customer question at all."""
    _, _, ads, _, _ = load(workspace)
    return [
        version["name"]
        for ad in ads
        for version in ad["versions"]
        if version["labels"]
        and version["labels"].get("need", {}).get("state") in (None, "unclear")
    ]


# What a label of a loaded ad covers. The list and its errors name the same fields.
ASKED_OF_EACH = {key for key, *_ in PAGES if key not in READ} | {
    "call_to_action",
    "benefit",
}
REREAD = (
    "For a still, run tools/recheck_offer.py on the revision and inspect the original. The offers under offers_to_reread don’t count yet, because the labels don’t prove"
    " them. The person can’t confirm that away. Look at those ads again with"
    " save-labels --replace, and save new labels for only them."
)


def _to_reread(workspace):
    """The offers that need another look at the ad, and why. All other labels stay."""
    from .offer_reread import inventory

    _, _, ads, _, _ = load(workspace)
    media = Store(workspace).media
    rows = []
    for ad in ads:
        for version in ad["versions"]:
            label = (version["labels"] or {}).get("offer_type")
            if not label or not label.get("needs_evidence"):
                continue
            row = dict(ad=version["name"], why=label["why"])
            rows.append(row)
            if version["format"] != "static" or version["permission"] != "documented":
                continue
            part = version["parts"][0]
            try:
                row["inventory"] = inventory(version, verified(media, part))
            except ValueError as error:
                row["reread_unavailable"] = str(error)
    return rows


def _all_labelled(workspace, count, not_ready):
    """Nothing to list. Say what still waits for an answer instead."""
    asked, alike = _to_ask(workspace), _look_alikes(workspace)
    bare, reread = _no_question(workspace), _to_reread(workspace)
    steps = ["All ads that are ready have labels."]
    steps += [ASK_ONCE] if asked["ask"] else []
    steps += [REREAD] if reread else []
    steps += [ASK_ALIKE] if alike else []
    steps += [BARE] if bare else []
    steps += [NOT_READY] if not_ready else []
    steps.append("To label ads again, add --replace.")
    return dict(
        _counted(workspace),
        network=False,
        saved=False,
        versions_labelled=count,
        to_label=[],
        not_ready=not_ready,
        **asked,
        look_alikes=alike,
        no_question=bare,
        offers_to_reread=reread,
        next=" ".join(steps),
    )


def _remember(store, state, labeller):
    """Save who labels. True if that is news."""
    if state.settings.get("labeller") == labeller:
        return False
    state.settings["labeller"] = labeller
    write_current(store.root / "settings.json", _dump(state.settings))
    return True


ASK_ONCE = (
    "Ask the person about the rows under ask before anything else, in one short message."
    " Until they say yes, these ads stay out of their groups and nothing compares what"
    " they say. Ask by group and not per ad, with the names of its ads. If it’s too much,"
    " the first few rows matter most. After a yes to all of them run yes_to_all, or else"
    " if_yes of the rows they agree to. If one ad doesn’t fit its group, run the yes first"
    " and then save-labels --correct AD:LABEL=VALUE, with the value unclear if they don’t"
    " know. For a row that they can’t tell at all, run if_unknown. It will stay open, and"
    " nobody asks for it again."
)
AT_ONCE, FEW = 12, 5  # Nobody answers fifty rows.
STILLS = (
    "If you can’t play a video, open its stills and whole_video. If it has none yet, run"
    " see_it first. Under inspection its picture is then partial, and a sound that you"
    " didn’t hear is unknown."
)


def _show_films(workspace, batch, listed):
    """Say next to each video how to see it. True if there is one."""
    units = {unit["revision_id"]: unit for unit in batch["units"]}
    films = [ad for ad in listed if ad["format"] == "video"]
    for ad in films:
        make = _command(workspace)(f"check-ad {ad['ad']} --in-order")
        ad |= in_order.to_see(in_order.Kept(workspace), units[ad["ad"]], make)
    return bool(films)


def _after(workspace, asked):
    """What comes after the labels: the answer of the person, or new briefs."""
    if asked["ask"]:
        return ASK_ONCE
    briefs = _command(workspace)("next-briefs")
    return f"Tell the person what you found. Then suggest briefs with {briefs}."


ASK_ALIKE = (
    "Under look_alikes are similar pictures with different labels. Keep the individual"
    " labels unless the person chooses a shared value. No need to stop comparing."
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
            from .result_writer import vision_writer

            with vision_writer(store.root, before, record):
                path = store.root / "records" / f"{name}.json"
                check(
                    not path.is_symlink() and read(path) == before,
                    "This revision changed while labeling. Read the current ad again.",
                )
                store.preserve_readings(before, record)
                write_current(path, _dump(record))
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
    """The unsure labels to ask about now, one row per label, and one yes for all.

    What an ad is about and who it speaks to comes first, because all groups and
    comparisons need it. The other kinds are one sentence, and a page lists them.
    """
    brand, tax, ads, guide, _ = load(workspace)
    every = rows = to_check(ads, brand, guide)
    if len(rows) > FEW:
        rows = [row for key in FIRST for row in rows if row["key"] == key][:AT_ONCE]
    run = lambda said, some: _command(workspace)(
        f"save-labels --{said} " + " ".join(row["yes"] for row in some)
    )
    found = dict(
        ask=[
            dict(
                label=row["title"],
                says=row["name"],
                ads=row["ads"],
                why=row["why"],
                answer=row["answer"],
                **(dict(sentence=row["sentence"]) if row["sentence"] else {}),
                if_yes=run("agree", [row]),
                if_unknown=run("unknown", [row]),
            )
            for row in rows
        ]
    )
    # A yes to an offer is about one sentence and its terms, so it is never one of many.
    if plain := [row for row in rows if row["key"] != "offer_type"]:
        found["yes_to_all"] = run("agree", plain)
        lists = choices(brand, tax)
        found["if_no"] = dict(
            then="If a label is wrong for an ad, correct that one ad instead. It needs no yes"
            " first. Put another value of values in place of VALUE, and the ad’s name from ads"
            " in place of AD. If the others of that row are right, ask for the yes again"
            " afterwards, because its code is about the ads that were left.",
            run=_command(workspace)("save-labels --correct AD:LABEL=VALUE"),
            values={
                key: [v for v in lists[key] if v not in ("unclear", "inapplicable", NOT_SORTED)]
                for key in dict.fromkeys(row["key"] for row in plain)
                if key in lists
            },
        )
    if any(row["key"] == "offer_type" for row in rows):
        found["if_no_offer"] = (
            "If the ad makes no such offer, or not on these terms, run if_unknown of that row."
            " The ad then counts for no offer. To save what it really offers, label it again"
            " with --replace."
        )
    if later := [row for row in every if row not in rows]:
        found["unsure_too"] = _left(later)
    return found


FIRST = (*ASKED_FIRST, "offer_type")


def _left(rows):
    """What waits besides the rows that are asked now, by its kind."""
    say = lambda some: listed(
        [f"{n} for {key}" for key, n in Counter(r["title"] for r in some).items()]
    )
    said = f"{many(len(rows), 'more label')} {'waits' if len(rows) == 1 else 'wait'} for a yes."
    if soon := [row for row in rows if row["key"] in FIRST]:
        said += (
            f" {say(soon)} {'comes' if len(soon) == 1 else 'come'} next, right after this"
            " answer, so tell the person that there’s another round."
        )
    if rest := [row for row in rows if row["key"] not in FIRST]:
        said += f" {say(rest)} can wait. Each stays out of its own group."
    return f"{said} The page Labels in My ads lists them."


def _look_alikes(workspace):
    """The look-alike ads with different labels, with a command for each answer."""
    brand, _, ads, guide, _ = load(workspace)
    run = lambda row, value: _command(workspace)(
        f"save-labels --same {row['id']}:{row['key']}={value}"
    )
    return [
        dict(
            label=row["title"],
            answers=[
                dict(says=o["name"], ads=o["ads"], run=run(row, o["value"]))
                for o in row["options"]
            ],
            if_they_differ=run(row, "keep"),
            **(dict(words_that_differ=row["differ"]) if row["differ"] else {}),
        )
        for row in unlike(ads, brand, guide)
    ]


def correct(workspace, answer, *, advice=None):
    """A reversible correction on one revision. Keep the model observation intact."""
    name, _, command = answer.partition(":")
    key, _, value = command.partition("=")
    store = Store(workspace)
    brand, tax, *_ = load_workspace(Path(workspace))
    fields = choices(brand, tax)
    check(
        key in EDITABLE and key in fields, "Choose a reporting tag other than an offer."
    )
    state = store.load()
    ads = built(state, brand, _here(state), taxonomy=tax["version"]).ads
    current = next((v for ad in ads for v in ad["versions"] if v["name"] == name), None)
    check(current, "Choose an existing ad revision.")
    label = (current["labels"] or {}).get(key)
    if value == "unclear" or (value == "original" and (label or {}).get("unknown")):
        return _one_unknown(workspace, state, name, key, label, value, advice)
    waits = label and label["state"] == "check" and not label.get("needs_evidence")
    check(
        label and (label["state"] == "sure" or waits),
        "Only a supported tag can be corrected. Relabel missing evidence instead.",
    )
    initial = label.get("settled", label["value"])
    restore = value == "original"
    check(
        restore
        or (
            value in fields[key]
            and value not in {"unclear", "inapplicable", NOT_SORTED}
        ),
        "Choose a value from this workspace's list.",
    )
    record = next(
        r
        for r in state.records.values()
        if any(revision(r, v) == name for v in r["versions"])
    )
    version = next(v for v in record["versions"] if revision(record, v) == name)
    if restore:
        version.get("settled", {}).pop(key, None)
        if label.get("agreed") and not label.get("chosen"):
            version.get("agreed", {}).pop(key, None)  # Back to the question.
    elif waits and value == label["value"]:  # That is a yes, for this ad only.
        version.get("settled", {}).pop(key, None)
        version.get("unknown", {}).pop(key, None)
        version["agreed"] = {**version.get("agreed", {}), key: value}
    else:
        version.setdefault("settled", {})[key] = [initial, value]
    write_current(store.root / "records" / f"{record['ad']}.json", _dump(record))
    problem = _again(workspace, advice)
    return dict(
        network=False,
        saved=True,
        changed=[name],
        field=key,
        original=initial,
        value=initial if restore else value,
        see_them=_see(store, problem),
    )


def _one_unknown(workspace, state, name, key, label, value, advice):
    """The person can't tell this label of one ad. Before or after a yes to its group."""
    store = Store(workspace)
    own = label and label["state"] == "check" and not label.get("needs_evidence")
    check(
        own or (label and label.get("agreed") and not label.get("chosen")),
        "Only a label that waits for a yes, or got one, can stay open. Relabel the ad if"
        " another label is wrong.",
    )
    for ad, record in state.records.items():
        for version in record["versions"]:
            if revision(record, version) == name:
                version.get("agreed", {}).pop(key, None)
                version.setdefault("unknown", {})[key] = label["value"]
                if value == "original":
                    version["unknown"].pop(key)
                write_current(store.root / "records" / f"{ad}.json", _dump(record))
    problem = _again(workspace, advice)
    return dict(
        network=False,
        saved=True,
        changed=[name],
        field=key,
        original=label["value"],
        value=value if value == "unclear" else label["value"],
        see_them=_see(store, problem),
    )


def settle(workspace, answers, *, advice=None):
    """Give look-alike ads the label a person chose, or keep that they differ."""
    store = Store(workspace)
    brand, _, ads, guide, _ = load(workspace)
    rows = {}
    for row in unlike(ads, brand, guide):
        for value in [o["value"] for o in row["options"]] + ["keep"]:
            rows[f"{row['id']}:{row['key']}={value}"] = (row, value)
    unknown = [text for text in answers if text not in rows]
    check(
        not unknown,
        f"No look-alike ads wait for {', '.join(unknown)}. "
        + (f"These do: {', '.join(rows)}." if rows else "These do: none."),
    )
    labels = {v["name"]: v["labels"] for ad in ads for v in ad["versions"]}
    state, changed = store.load(), set()
    for text in answers:
        row, value = rows[text]
        for option in row["options"]:
            for name, record in state.records.items():
                for version in record["versions"]:
                    called = revision(record, version)
                    if called not in option["ads"]:
                        continue
                    was = labels[called][row["key"]]
                    given = was.get("settled", was["value"])
                    chosen = option["value"] if value == "keep" else value
                    settled = version.setdefault("settled", {})
                    settled[row["key"]] = [given, chosen]
                    if chosen != option["value"]:
                        changed.add(called)
    for name, record in state.records.items():
        write_current(store.root / "records" / f"{name}.json", _dump(record))
    problem = _again(workspace, advice)
    return dict(
        network=False,
        saved=True,
        changed=sorted(changed),
        look_alikes=_look_alikes(workspace),
        see_them=_see(store, problem),
    )


def _still_asked(answers, rows):
    """The rows that a yes is about, and those where other ads came in since the question.

    A row from a question that got its answer in the meantime needs nothing more.
    """
    found, later = {}, []
    for text in answers:
        answer, _, code = text.partition("@")
        row = rows.get(answer)
        if not row and not code:
            waiting = [*rows]
            more = f" and {len(waiting) - FEW} more" if len(waiting) > FEW else ""
            check(
                False,
                f"No label waits for {answer}. "
                + (
                    f"These do: {', '.join(waiting[:FEW])}{more}."
                    if waiting
                    else "Nothing waits for an answer."
                ),
            )
        if row and code and text != row["yes"]:
            later.append(row)
        elif row:
            found[answer] = row
    names = ", ".join(f"“{row['name']}”" for row in later[:FEW])
    check(
        found or not later,
        f"Nothing was saved. The ads behind {names} changed after you asked. Run"
        " save-labels and ask again.",
    )
    check(found, "Nothing to save. None of these labels waits for a yes any more.")
    return found, later


def agree(workspace, answers, *, unknown=False, advice=None):
    """Keep what a person said about an unsure label: that it's right.

    With `unknown` they looked and couldn't tell. It then stays open without a question,
    and a later yes still counts.
    """
    store = Store(workspace)
    brand, _, ads, guide, _ = load(workspace)
    rows = [] if unknown else to_check(ads, brand, guide, unknown=True)
    rows = {row["answer"]: row for row in (*rows, *to_check(ads, brand, guide))}
    rows, later = _still_asked(answers, rows)
    # One yes can be for several ads. It is kept for each with that ad's own evidence.
    own = {v["name"]: v["labels"] or {} for ad in ads for v in ad["versions"]}
    state = store.load()
    for row in rows.values():
        for name, record in state.records.items():
            for version in record["versions"]:
                name = revision(record, version)
                if name in row["ads"]:
                    label, given = own[name][row["key"]], version.get("agreed", {})
                    said = label.get("answer", label["value"])
                    if unknown:
                        version.setdefault("unknown", {})[row["key"]] = said
                        continue
                    version["agreed"] = {**given, row["key"]: said}
                    version.get("unknown", {}).pop(row["key"], None)
    for name, record in state.records.items():
        write_current(store.root / "records" / f"{name}.json", _dump(record))
    problem = _again(workspace, advice)
    asked = _to_ask(workspace)
    return dict(
        _counted(workspace),
        network=False,
        saved=True,
        **{
            "left_open" if unknown else "agreed": {
                answer: row["ads"] for answer, row in rows.items()
            }
        },
        **(
            dict(
                ask_again=[row["answer"] for row in later],
                why_again="The ads behind these labels changed after you asked, so the yes"
                " didn’t count for them. They wait for a new one.",
            )
            if later
            else {}
        ),
        **asked,
        next=_after(workspace, asked),
        see_them=_see(store, problem),
    )


def own_amount(workspace, key, amount, *, advice=None):
    """Keep a person's own amount: enough spend to judge, or a good cost of a result."""
    store = Store(workspace)
    state = store.load()
    check(state.records, "Load your ads first. Then My ads can say how they’re doing.")
    if amount.strip().lower() == "auto":
        state.settings.pop(key, None)
    else:
        try:
            value = Decimal(amount.replace(",", ""))
        except InvalidOperation:
            value = Decimal("nan")
        check(
            value.is_finite() and Decimal("0.01") <= value <= 10**9,
            "Give an amount above 0, such as 250, or auto.",
        )
        state.settings[key] = format(value.quantize(Decimal("0.01")), "f")
        if value == value.to_integral():
            state.settings[key] = str(int(value))
    write_current(store.root / "settings.json", _dump(state.settings))
    problem = _again(workspace, advice)
    ads = built(state, load_workspace(Path(workspace))[0], _here(state)).ads
    now = rule(ads, state.settings, _quick(state))
    return dict(
        network=False,
        saved=True,
        minimum=now and now["minimum"],
        goal=state.settings.get("goal"),
        currency=state.settings.get("currency"),
        rule=explain(now) or no_status(ads),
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
        "This workspace has no topics yet. Run save-topics first. It lists what your ads"
        " say and what to write.",
    )
    state = store.load()
    batch = built(state, brand, _here(state), taxonomy=tax["version"]).batch
    check(batch, "There are no ads to label yet. Load your ads first.")
    fresh, pictures = new_ads.waiting(workspace, brand)
    batch["units"] += fresh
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
        if part and (store.media / part["file"]).is_file()
    } | {name: path for name, path in pictures.items() if path.is_file()}
    spent = {v["name"]: v["sums"]["spend"] for ad in ads for v in ad["versions"]}
    fits = [
        unit
        for unit in batch["units"]
        if not unit["vision"]
        and unit["checks"]["rights"] == "documented"
        and unit["completeness"] == "full"
        and all(
            p["sha256"] in files and files[p["sha256"]].stat().st_size <= 15_000_000
            for p in unit["parts"]
        )
    ]
    # Someone waits for the answer about a new ad, so it goes first.
    ours = {unit["revision_id"] for unit in fresh}
    fits.sort(
        key=lambda u: (u["revision_id"] not in ours, -spent.get(u["revision_id"], 0))
    )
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
        [files[name] for name in sorted(media & files.keys())],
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
    done = read(output / "batch.json")
    _remember(store, state, "gemini")
    checked = new_ads.keep(workspace, done)
    problem = _keep_labels(workspace, state, done, advice)
    kept.unlink(missing_ok=True)
    asked = _to_ask(workspace)
    return dict(
        report,
        **asked,
        **({} if "next" in report else dict(next=_after(workspace, asked))),
        look_alikes=_look_alikes(workspace),
        new_ads=checked,
        see_them=_see(store, problem),
    )
