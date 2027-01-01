"""My ads in the browser, with a place to drop a new ad. Only for this computer.

My ads is a file, so it can't take a picture. This small server shows the same page from
127.0.0.1 and runs `check_ad` on what a person drops there. It serves that one page and
takes one kind of change: a new ad, or new words or pictures for one. It deletes and
imports nothing, asks no provider, and says nothing about an ad outside of the page.
"""

import json
import os
import re
import secrets
import shutil
import signal
import sys
import time
import unicodedata
import webbrowser
from contextlib import contextmanager, suppress
from hashlib import sha256
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from socketserver import TCPServer
from tempfile import mkdtemp
from threading import Lock, Thread, current_thread, main_thread

from . import ads_html, in_order, new_ads
from .ad_store import Store, _dump
from .contracts import read
from .learning import _regular, write_current
from .new_ads import TESTS, Drafts
from .result_writer import _writer
from .review import check

QUIET = 60 * 60  # Seconds without a visit or a change. Then it stops by itself.
CARDS, MB = 10, 1024 * 1024
LIMITS = dict(image=30 * MB, video=200 * MB)
WORDS = dict(headline=2000, text=2000, button=100)  # As in the contract for an ad.
HEAD = 64 * 1024  # The words, before the files.
CHUNK = 256 * 1024
FIELDS = {"ad", "seen", *WORDS, "market", "testing", "permission", "files"}
SAFE = {
    "Cache-Control": "no-store",
    "Cross-Origin-Opener-Policy": "same-origin",
    "Cross-Origin-Resource-Policy": "same-origin",
    "Referrer-Policy": "same-origin",  # A link to a guide doesn't tell the address.
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
}
MAY = "img-src data: blob:; connect-src 'self'"  # blob: shows a picture before it's sent.
ASIDE, NOTE = "desk-undo", "before.json"  # How a new ad was, while it's checked.
READING = "in-order"  # Next to the note: what somebody read of its cards or video.
HALF = (".drop-", ".copy-", ".refresh-", ".small-")
PHOTO = (b"heic", b"heix", b"hevc", b"mif1", b"msf1", b"avif", b"avis")
BUSY = "Another change is being saved. Wait a moment, and try again."


class Busy(ValueError):
    """Someone else holds the lock."""


class Refused(ValueError):
    """A request that gets an answer of its own, with its status."""

    def __init__(self, status, text):
        super().__init__(text)
        self.status = status


def need(condition, status, text):
    if not condition:
        raise Refused(status, text)


# One change at a time, and none by half


@contextmanager
def changing(workspace, wait=60):
    """One check of a new ad at a time, here or from a command."""
    root, end = Path(workspace) / "ads", time.monotonic() + wait
    if not root.is_dir():  # Nothing is loaded yet. The check says so.
        yield
        return
    while True:
        lock = _writer(root, "new-ads.writer", Busy)
        try:
            lock.__enter__()
            break
        except Busy:
            check(time.monotonic() < end, BUSY)
            time.sleep(0.2)
    try:
        # A check that broke off is settled first, so it never undoes what comes later.
        if (root / "new" / ASIDE).is_dir():
            _settle(Drafts(workspace))
        yield
    finally:
        lock.__exit__(None, None, None)


def check_one(workspace, what=(), **options):
    """`check_ad` for a command. My ads can be open and save a new ad at the same time."""
    if not what and not options.get("remove"):
        return new_ads.check_ad(workspace, what, **options)  # It only reads.
    with changing(workspace):
        return new_ads.check_ad(workspace, what, **options)


def _text(path):
    return path.read_text(encoding="utf8") if path.exists() else None


def _put(path, text):
    if text is None:
        path.unlink(missing_ok=True)
    else:
        write_current(path, text)


@contextmanager
def _whole(workspace, ident):
    """Keep how a new ad was, so a check that breaks off leaves nothing behind.

    The note goes last. While it's there, the next one to come undoes what is half done.
    """
    drafts = Drafts(workspace)
    drafts.root.mkdir(mode=0o700, parents=True, exist_ok=True)
    count, aside = _text(drafts.root / "count.json"), drafts.root / ASIDE
    last = json.loads(count)["last"] if count else 0
    ident = ident or f"new-{last + 1:03d}"
    before = dict(ad=ident, draft=_text(drafts.root / f"{ident}.json"), count=count)
    before["alike"] = _text(drafts.root / "alike.json")
    _forget(aside)
    aside.mkdir(mode=0o700)
    parts = _parts(before)
    for part in parts:
        if (file := drafts.media / part["file"]).is_file():
            shutil.copy2(file, aside / file.name)  # A check deletes replaced ones.
    if parts and (read_ := _reading(workspace, parts)).is_dir():
        shutil.copytree(read_, aside / READING)
    write_current(aside / NOTE, _dump(before))
    try:
        yield
        (aside / NOTE).unlink()
    except BaseException:
        _undo(drafts, before)
        with suppress(Exception):  # The page still shows what was there.
            _page(workspace)
        _forget(aside)
        raise
    with suppress(OSError):  # The note is gone, so the change counts.
        shutil.rmtree(aside)


def _parts(before):
    return json.loads(before["draft"] or '{"parts": []}')["parts"]


def _reading(workspace, parts):
    """What somebody read or heard of these files in order, with the stills."""
    return in_order.Kept(workspace).folder_of(parts)


def _forget(aside):
    """Without its note, the folder means nothing. So that goes first."""
    (aside / NOTE).unlink(missing_ok=True)
    with suppress(OSError):
        shutil.rmtree(aside)


def _undo(drafts, before):
    aside, parts = drafts.root / ASIDE, _parts(before)
    for name in {part["file"] for part in parts}:
        if (aside / name).is_file() and not (drafts.media / name).exists():
            os.replace(aside / name, drafts.media / name)
    if (aside / READING).is_dir():
        home = _reading(drafts.root.parent.parent, parts)
        shutil.rmtree(home, ignore_errors=True)  # A stop can leave half of it.
        home.parent.mkdir(mode=0o700, exist_ok=True)
        os.replace(aside / READING, home)
    _put(drafts.root / f"{before['ad']}.json", before["draft"])
    _put(drafts.root / "alike.json", before["alike"])
    count = drafts.root / "count.json"
    if count.exists() and f"new-{read(count)['last']:03d}" == before["ad"]:
        _put(count, before["count"])  # The name is free again.
    drafts.tidy()


def _half(drafts, before):
    """If a check ended between its first and its last step, and nobody went on since."""
    path, old = drafts.root / f"{before['ad']}.json", before["draft"]
    if not path.exists() or "result" not in (now := read(path)):
        return True
    old = json.loads(old) if old else {}
    return all(now[key] in (old.get(key), None) for key in ("result", "vision"))


def _settle(drafts):
    drafts.saved()  # It refuses a folder that leads somewhere else.
    aside = drafts.root / ASIDE
    if (aside / NOTE).is_file() and _half(drafts, before := read(aside / NOTE)):
        _undo(drafts, before)
    _forget(aside)


def recover(workspace):
    """After a computer that stopped in the middle: undo what is only half done."""
    drafts = Drafts(workspace)
    _settle(drafts)
    root = drafts.root.parent
    _sweep(*(drafts.root / name for name in ("", "media", "small")), root / "in-order")
    with suppress(Busy), _writer(root, taken=Busy):  # Nobody is importing right now.
        _sweep(root, root / "media", root / "small")


@contextmanager
def _dropped(root):
    """A folder for what came. If it can't go at the end, the check still counts."""
    folder = Path(mkdtemp(dir=root, prefix=".drop-"))
    try:
        yield folder
    finally:
        with suppress(OSError):
            shutil.rmtree(folder)


def _sweep(*folders):
    """Copies that a stop left in a folder for one step. They can hold private words."""
    for folder in folders:
        for left in folder.glob(".*-*") if not folder.is_symlink() else ():
            if left.name.startswith(HALF) and left.is_dir() and not left.is_symlink():
                shutil.rmtree(left, ignore_errors=True)


def _page(workspace):
    from .ad_import import refresh

    refresh(workspace, board=False)


# What a person dropped


def kind(start):
    """What a file is by its first bytes. Its name doesn't count."""
    if start.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if start.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if start[:4] == b"RIFF" and start[8:12] == b"WEBP":
        return ".webp"
    film = start[4:8] == b"ftyp" and start[8:12] not in PHOTO  # A phone's photo isn't.
    return ".mp4" if film else None


def asked(raw):
    """The words and answers, checked. What doesn't belong here stops it."""
    try:
        given = json.loads(raw)
    except (ValueError, RecursionError):
        given = None
    fits = isinstance(given, dict) and set(given) == FIELDS
    need(fits, 400, "This page is from another version. Load it again.")
    sizes, texts = given["files"], {k: v for k, v in given.items() if k != "files"}
    fits = isinstance(sizes, list) and all(type(size) is int for size in sizes)
    fits = fits and all(isinstance(text, str) for text in texts.values())
    need(fits, 400, "This page is from another version. Load it again.")
    for key, most in WORDS.items():
        called = "post text" if key == "text" else key
        check(len(given[key]) <= most, f"The {called} can have {most} characters.")
        odd = (c for c in given[key] if unicodedata.category(c) in ("Cc", "Cs"))
        check(not {*odd} - {*"\n\r\t"}, f"A sign in the {called} can’t be saved.")
    check(not given["ad"] or re.fullmatch(r"new-\d{3,}", given["ad"]), "Use new-001.")
    check(given["testing"] in ("", "none", *TESTS), "Choose what you test.")
    check(given["permission"] in ("", "yes", "no"), "Say if you may use it.")
    check(len(sizes) <= CARDS, f"A carousel has up to {CARDS} cards.")
    check(sizes or given["ad"], "Add a picture or a video first.")
    check(all(size > 0 for size in sizes), "A file is empty.")
    return given


def seen(draft):
    """What the page showed of a new ad, so an old tab can't undo a newer change."""
    shown = [draft.get(key, "") for key in (*WORDS, "market", "testing", "permission")]
    shown.append([part["sha256"] for part in draft["parts"]])
    return sha256(_dump(shown).encode()).hexdigest()


def _save(source, sizes, folder):
    """Each file under a plain name, with the ending that its content has."""
    saved = []
    for n, size in enumerate(sizes, 1):
        called = f"File {n}" if len(sizes) > 1 else "This file"
        ending = kind(start := source(min(12, size)))
        check(
            ending,
            f"{called} isn’t a PNG, JPEG, WebP or MP4, whatever its name says. Save it"
            " again as one of these.",
        )
        most = LIMITS["video" if ending == ".mp4" else "image"]
        need(size <= most, 413, f"{called} is over {most // MB} MB. Make it smaller.")
        path = folder / f"{called}{ending}"
        with path.open("xb") as file:
            file.write(start)
            left = size - len(start)
            while left:
                file.write(part := source(min(left, CHUNK)))
                left -= len(part)
        saved.append(path)
    return saved


def _plain(problem):
    return str(problem) if type(problem) is ValueError else type(problem).__name__


class Desk:
    """One workspace, open in the browser for a while."""

    def __init__(self, workspace, explain=_plain):
        self.workspace, self.explain = Path(workspace), explain
        self.secret, self.lock = secrets.token_urlsafe(32), Lock()
        self.index = self.workspace / "ads/index.html"
        self.used = time.monotonic()

    def version(self):
        check(_regular(self.index), "My ads has to be an ordinary file.")
        about = self.index.stat()
        return f"{about.st_mtime_ns:x}-{about.st_size:x}"

    def page(self):
        """My ads, and the form. Both keep the rule that only their own script runs."""
        from .workspace import load_workspace

        style, script = ads_html.parts()
        mine = [Path(__file__).with_name(f"desk.{x}").read_text("utf8") for x in ("css", "js")]
        drafts = {
            new["id"]: dict(
                {k: new.get(k, "") for k in (*WORDS, "market", "testing", "permission")},
                cards=len(new["parts"]),
                seen=seen(new),
            )
            for new in Drafts(self.workspace).saved()
        }
        brand = load_workspace(self.workspace)[0]
        about = ads_html.as_data(
            dict(
                version=self.version(),
                drafts=drafts,
                places=list(brand["locations"]),
                limits=dict(LIMITS, cards=CARDS, **WORDS),
            )
        )
        text = self.index.read_text(encoding="utf8")
        old = ads_html.policy([style], [script])
        new = ads_html.policy([style, mine[0]], [script, mine[1]], MAY)
        head, middle, end = text.rpartition("</body>")
        check(
            old in head and middle,
            "My ads is from another version of the kit. Close this and start it again.",
        )
        head = head.replace(old, new, 1)
        head = head.replace("</head>", f"<style>{mine[0]}</style></head>", 1)
        data = f'<script type="application/json" id="desk">{about}</script>'
        return f"{head}{data}<script>{mine[1]}</script>{middle}{end}", new

    def take(self, source, length):
        """Save what came, check it, and say which new ad it is."""
        need(self.lock.acquire(blocking=False), 409, BUSY)
        try:
            return self._take(source, length)
        finally:
            self.used = time.monotonic()
            self.lock.release()

    def _take(self, source, length):
        size = int.from_bytes(source(4), "big")
        need(0 < size <= min(HEAD, length - 4), 400, "These words are too long.")
        given = asked(source(size))
        sizes, ident = given["files"], given["ad"]
        need(sum(sizes) == length - 4 - size, 400, "Something is missing. Try again.")
        drafts = Drafts(self.workspace)
        drafts.root.mkdir(mode=0o700, parents=True, exist_ok=True)
        with (
            _dropped(drafts.root) as folder,
            changing(self.workspace),
        ):
            files = _save(source, sizes, folder)
            if ident:
                need(
                    seen(drafts.one(ident)) == given["seen"],
                    409,
                    f"{ident} changed since you opened this page. Load the page again.",
                )
            with _whole(self.workspace, ident):
                done = new_ads.check_ad(
                    self.workspace,
                    [ident, *files] if ident else files,
                    **{key: given[key] for key in WORDS},
                    market=given["market"] or None,
                    testing=given["testing"] or None,
                    permission=given["permission"],
                    board=False,
                )
        return dict(ad=done["ad"])

    def told(self, problem):
        """A problem for the page: its status and a sentence that holds no ad words."""
        if isinstance(problem, Refused):
            return problem.status, str(problem)
        said = self.explain(problem)
        if type(problem) is ValueError:
            return 400, said
        return 500, f"Something went wrong, and nothing was changed. {said}"


# The server


class Handler(BaseHTTPRequestHandler):
    timeout = 30  # Seconds for each wait, so a stuck request ends.

    def version_string(self):
        return "desk"

    def log_message(self, *_):
        """Write nothing. A line could hold the secret address."""

    def _send(self, status, body, sort="application/json", policy="default-src 'none'"):
        body = body if isinstance(body, str) else json.dumps(body)
        raw = body.encode("utf8")
        self.send_response(status)
        self.send_header("Content-Type", sort + "; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        policy += "; frame-ancestors 'none'"
        for name, value in {**SAFE, "Content-Security-Policy": policy}.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(raw)

    def _path(self):
        """What is asked for, if the address has the secret of this start."""
        only = self.headers.get_all("Host") == [self.server.host]
        need(only, 403, "This page is only for this computer.")
        _, secret, *rest = (self.path + "/").split("/", 2)
        right = secrets.compare_digest(secret.encode(), self.server.desk.secret.encode())
        need(right, 404, "There is no page here. Open My ads through your assistant.")
        return rest[0].removesuffix("/") if rest else None

    def _answer(self, run):
        try:
            try:
                answer = 200, *run()
            except (ConnectionError, TimeoutError):
                raise
            except Exception as problem:
                status, said = self.server.desk.told(problem)
                answer = status, dict(error=said)
            self._send(*answer)
        except (ConnectionError, TimeoutError):
            pass  # The browser left. What was saved stays saved.

    def send_error(self, code, *_):
        """For a request that isn't one. Python's own page would repeat it."""
        self._send(code, dict(error="This page can’t do that."))

    def do_GET(self):
        self._answer(self._get)

    def _get(self):
        asked_for, desk = self._path(), self.server.desk
        if asked_for == "state":  # The page asks again and again. That's no visit.
            return (dict(version=desk.version()),)
        whole = self.path == f"/{desk.secret}/"
        need(whole, 404, "There is no page here. Only My ads opens this way.")
        desk.used = time.monotonic()
        text, policy = desk.page()
        return text, "text/html", policy

    def do_POST(self):
        self.left = 0
        self._answer(self._post)
        self._drain()

    def _post(self):
        length = self.headers.get("Content-Length", "")
        number = length.isascii() and length.isdigit() and len(length) < 12
        self.left = int(length) if number else 0
        need(self._path() == "check", 404, "There is nothing to do here.")
        ours = self.headers.get_all("Origin") == [f"http://{self.server.host}"]
        need(ours, 403, "Only My ads itself can send something here.")
        sort = self.headers.get_content_type() == "application/octet-stream"
        need(sort and number, 400, "This page is from another version. Load it again.")
        need("Transfer-Encoding" not in self.headers, 400, "Load the page again.")
        most = CARDS * LIMITS["image"] + HEAD
        need(4 < self.left <= most, 413, f"That is over {most // MB} MB in total.")
        return (self.server.desk.take(self._read, self.left),)

    def _read(self, size):
        """So many bytes. Less means that the browser left."""
        found = self.rfile.read(size)
        self.left -= len(found)
        if len(found) < size:
            raise ConnectionAbortedError
        return found

    def _drain(self):
        """Take the rest and throw it away. Otherwise the browser misses the answer."""
        end = time.monotonic() + 5
        with suppress(OSError):
            self.wfile.flush()
            while self.left > 0 and time.monotonic() < end:
                found = self.rfile.read(min(CHUNK, self.left))
                if not found:
                    break
                self.left -= len(found)


class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False

    def __init__(self, desk):
        super().__init__(("127.0.0.1", 0), Handler)
        self.desk, self.timeout = desk, 0.5
        self.host = f"127.0.0.1:{self.server_address[1]}"

    def server_bind(self):
        """Without the name lookup of HTTPServer, which can ask the network."""
        TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]

    def handle_error(self, request, address):
        """A traceback could hold words of an ad, so only its kind is named."""
        problem = sys.exception() if hasattr(sys, "exception") else sys.exc_info()[1]
        if not isinstance(problem, (ConnectionError, TimeoutError)):
            print(f"A request failed: {type(problem).__name__}", file=sys.stderr)


def _opened(address, open_page):
    """If the browser took the address. A browser in the terminal never comes back."""
    answer = []

    def run():
        with suppress(Exception):
            answer.append(bool(open_page(address)))

    thread = Thread(target=run, daemon=True)
    thread.start()
    thread.join(10)
    return bool(answer and answer[0])


def _said(address, opened, again=False):
    say = (
        "My ads is open in the browser. Drop the new ad on the page Check a new ad. It"
        " stays on this computer."
        if opened
        else "The browser didn’t open by itself. Open the address under url in a browser"
        " on this computer."
    )
    then = (
        "It was open already, so this command is done."
        if again
        else "Leave this command running while the person uses the page. It stops by"
        " itself after an hour without a visit, or with Ctrl+C."
    )
    return dict(
        network=False,
        opened=opened,
        url=address,
        say=say,
        then=then + " When they say “Go on with new-001”, run check-ad new-001 and follow"
        " its then. The address is private, so don’t pass it on.",
    )


def _tell(answer):
    print(json.dumps(answer, ensure_ascii=False, indent=2), flush=True)


@contextmanager
def _stoppable():
    """End like Ctrl+C if the assistant stops the command or the window closes."""

    def stop(*_):
        raise KeyboardInterrupt

    # A shell that starts this in the background turns Ctrl+C off, so ask for it again.
    names = ("SIGINT", "SIGTERM", "SIGHUP") if current_thread() is main_thread() else ()
    old = {getattr(signal, n): None for n in names if hasattr(signal, n)}
    for number in old:
        old[number] = signal.signal(number, stop)
    try:
        yield
    finally:
        for number, before in old.items():
            signal.signal(number, before)


def serve(workspace, *, quiet=QUIET, open_page=None, explain=_plain):
    """Open My ads with the form, and stay until someone stops it or an hour is quiet."""
    workspace, open_page = Path(workspace), open_page or webbrowser.open
    root = workspace / "ads"
    check((root / "ids.json").is_file(), "Load your ads first. Then open My ads here.")
    Store(workspace).load()  # It refuses a folder that leads somewhere else.
    note, lock = root / "desk-open.json", _writer(root, "desk.writer", Busy)
    try:
        lock.__enter__()
    except Busy:
        address = read(note)["url"] if note.is_file() else None
        check(address, "My ads is just being opened. Look at your browser.")
        _tell(_said(address, _opened(address, open_page), again=True))
        return
    try:
        note.unlink(missing_ok=True)  # Of one that stopped. Its address is dead.
        with changing(workspace):
            recover(workspace)
            _page(workspace)
        desk = Desk(workspace, explain)
        with Server(desk) as server, _stoppable():
            _run(server, desk, note, quiet, open_page)
    finally:
        note.unlink(missing_ok=True)
        lock.__exit__(None, None, None)


def _run(server, desk, note, quiet, open_page):
    address = f"http://{server.host}/{desk.secret}/#new"
    write_current(note, _dump(dict(url=address)))
    said = "My ads closed after a quiet hour. Start it again when you need it."

    def first():
        _tell(_said(address, _opened(address, open_page)))

    try:
        Thread(target=first, daemon=True).start()
        while desk.lock.locked() or time.monotonic() - desk.used < quiet:
            server.handle_request()
    except KeyboardInterrupt:
        said = "My ads is closed."
        if desk.lock.locked():
            print("One check is still being saved. Wait for it.", file=sys.stderr)
        with suppress(KeyboardInterrupt):  # A second Ctrl+C doesn't wait.
            desk.lock.acquire(timeout=120)
    print(said, file=sys.stderr)
