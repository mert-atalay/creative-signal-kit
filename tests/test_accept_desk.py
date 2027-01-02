"""My ads with the drop form, tried from outside: what a stranger, a slip or a stop can do.

The cases come from docs/many-ads.md, docs/pilot.md and SECURITY.md. They use no helper of
tests/test_desk.py, so a wrong idea there can't hide here.
"""

import http.client
import io
import json
import os
import re
import shutil
import signal
import socket
import struct
import subprocess
import sys
import threading
import time
import unittest
import zlib
from base64 import b64encode
from contextlib import redirect_stderr, redirect_stdout, suppress
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from PIL import Image

import ads_folder as made
import kit
from page_numbers import data_of
from src.creative_signal import desk, in_order, new_ads
from src.creative_signal.ad_import import add_ads
from src.creative_signal.contracts import ROOT, read
from src.creative_signal.onboard import onboard
from src.creative_signal.workspace import load_workspace

WORDS = dict(headline="Clay for two", text="Bring a friend on Friday.", button="Book")
MARKUP = "</script><script>alert(1)</script><img src=x onerror=alert(2)>\"'&<!--"


# Every change of a file, one by one. A hook can't be taken off again, so it gets a switch.

WATCH = dict(run=None, busy=False)
CHANGES = {"os.rename", "os.remove", "os.mkdir", "os.rmdir", "os.truncate", "os.link"}


def _hook(event, args):
    if WATCH["run"] is None or WATCH["busy"]:
        return
    if event == "open":
        mode, flags = args[1], args[2]
        written = isinstance(mode, str) and set(mode) & set("wxa+")
        flags = flags if isinstance(flags, int) else 0
        if not written and not flags & (os.O_WRONLY | os.O_RDWR):
            return
    elif event not in CHANGES:
        return
    if str(args[0]).endswith(".writer"):
        return  # A lock holds nothing.
    WATCH["busy"] = True
    try:
        WATCH["run"](event, args)
    finally:
        WATCH["busy"] = False


sys.addaudithook(_hook)


class watching:
    """Run something before each change of a file."""

    def __init__(self, run):
        self.run = run

    def __enter__(self):
        WATCH["run"] = self.run

    def __exit__(self, *_):
        WATCH["run"] = None


def tree(folder):
    """All files with their bytes. Locks are empty, and small copies are made again."""
    return {
        path.relative_to(folder).as_posix(): path.read_bytes()
        for path in sorted(Path(folder).rglob("*"))
        if path.is_file() and path.suffix != ".writer" and "small" not in path.parts
    }


def saying(files):
    """What a person could miss: no page and no memory of compared pictures.

    What a stop leaves in a folder with a dot has a test of its own.
    """
    return {
        name: content
        for name, content in files.items()
        if not name.endswith(("ads/index.html", "ads/new/alike.json"))
        and not any(part.startswith(".") for part in name.split("/"))
    }


def changed(before, after):
    """The names of files that are new, gone or different. Their bytes say nothing."""
    names = sorted({*before, *after})
    return [name for name in names if before.get(name) != after.get(name)]


def packed(files, /, **given):
    head = dict.fromkeys(desk.FIELDS, "") | WORDS | dict(permission="yes")
    head |= dict(files=[len(file) for file in files]) | given
    raw = json.dumps(head).encode()
    return b"".join([len(raw).to_bytes(4, "big"), raw, *files])


def png(width, height):
    """A tiny file that says it's a picture of this size."""

    def chunk(kind, data):
        whole = kind + data
        return struct.pack(">I", len(data)) + whole + struct.pack(">I", zlib.crc32(whole))

    size = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    data = zlib.compress(b"\0" * 1000)
    start = b"\x89PNG\r\n\x1a\n"
    return start + chunk(b"IHDR", size) + chunk(b"IDAT", data) + chunk(b"IEND", b"")


def drawn(kind):
    """A good picture of a kind that the page doesn't take."""
    file = io.BytesIO()
    Image.new("RGB", (400, 500), "teal").save(file, kind)
    return file.getvalue()


class Case(unittest.TestCase):
    maxDiff = None

    """A made-up studio with four ads in two places, and pictures to drop."""

    @classmethod
    def setUpClass(cls):
        folder = TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.start = Path(folder.name).resolve()
        workspace = cls.start / "studio"
        onboard(workspace, read(ROOT / "examples/onboarding.json"))
        brand = read(workspace / "brand.json")
        (cls.here,) = brand["locations"]
        brand["locations"]["northside"] = dict(brand["locations"][cls.here])
        (workspace / "brand.json").write_text(json.dumps(brand), encoding="utf8")
        rows = [made.ad(n, Market=cls.here) for n in range(1, 5)]
        ads = cls.start / "studio-ads"
        made.write(ads, rows, [day for n in range(1, 5) for day in made.days(n)])
        with redirect_stderr(io.StringIO()):
            look = add_ads(workspace, ads)
            add_ads(workspace, ads, confirm=look["confirmation"])
        for n in range(1, 5):
            made.picture(cls.start / f"drop/{n}.png", 30 + 3 * n)

    def setUp(self):
        self.home = self.copy()
        self.studio = self.home / "studio"

    def copy(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        home = Path(folder.name).resolve() / "home"
        shutil.copytree(self.start, home)
        return home

    def picture(self, n=1):
        return (self.start / f"drop/{n}.png").read_bytes()

    def drafts(self, studio=None):
        return {new["id"]: new for new in new_ads.Drafts(studio or self.studio).saved()}

    def command(self, *words, studio=None):
        """The command that a person's assistant runs."""
        args = ["--workspace", str(studio or self.studio), *map(str, words)]
        with redirect_stderr(io.StringIO()):
            return kit.execute(kit.parser().parse_args(args))

    def take(self, files, owner=None, **given):
        """What the page sends, without the network in between."""
        owner = owner or desk.Desk(self.studio, kit.reason)
        if given.get("ad") and "seen" not in given:
            given["seen"] = desk.seen(new_ads.Drafts(owner.workspace).one(given["ad"]))
        body = packed(files, **given)
        return owner.take(io.BytesIO(body).read, len(body))["ad"]


class Served(Case):
    """The same with a server on a real port."""

    def setUp(self):
        super().setUp()
        self.owner, self.port = self.serve(self.studio)

    def serve(self, studio):
        owner = desk.Desk(studio, kit.reason)
        server = desk.Server(owner)
        thread = threading.Thread(target=server.serve_forever, args=(0.02,), daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return owner, server.server_address[1]

    def ask(self, method="GET", path=None, body=b"", headers=None, *, port=None, secret=None):
        """One request with exactly these headers. None leaves one out."""
        port = port or self.port
        names = [("Host", f"127.0.0.1:{port}")]
        if method == "POST":
            names += [("Origin", f"http://127.0.0.1:{port}")]
            names += [("Content-Type", "application/octet-stream")]
            names += [("Content-Length", str(len(body)))]
        for name, value in (headers or {}).items():
            names = [one for one in names if one[0] != name]
            values = value if isinstance(value, list) else [value]
            names += [(name, one) for one in values if one is not None]
        path = f"/{secret or self.owner.secret}/" + path if path is not None else None
        return self.raw(method, path, names, body, port)

    def raw(self, method, path, names, body=b"", port=None):
        lines = [f"{method} {path or '/' + self.owner.secret + '/'} HTTP/1.1"]
        lines += [f"{name}: {value}" for name, value in names]
        data = "\r\n".join([*lines, "", ""]).encode("latin-1") + body
        with socket.create_connection(("127.0.0.1", port or self.port), 20) as link:
            with suppress(ConnectionError):
                link.sendall(data)
            reply = http.client.HTTPResponse(link, method=method)
            reply.begin()
            self.headers = reply.headers
            return reply.status, reply.read().decode("utf8")

    def drop(self, *files, headers=None, port=None, secret=None, **given):
        status, said = self.ask(
            "POST", "check", packed(files, **given), headers, port=port, secret=secret
        )
        return status, json.loads(said)


class Strangers(Served):
    def unchanged(self):
        before = tree(self.home)
        self.addCleanup(lambda: self.assertEqual(changed(before, tree(self.home)), []))

    def test_another_website_cannot_send_an_ad(self):
        self.unchanged()
        port = self.port
        for origin in (
            None,
            "null",
            "",
            "https://shop.example",
            f"http://localhost:{port}",
            f"https://127.0.0.1:{port}",
            f"http://127.0.0.1:{port}/",
            f"http://127.0.0.1:{port}.shop.example",
            f"http://127.0.0.1:{port + 1}",
            "http://127.0.0.1",
            f"http://[::1]:{port}",
            f"http://127.0.0.1:{port} https://shop.example",
            ["https://shop.example", f"http://127.0.0.1:{port}"],
        ):
            with self.subTest(origin=origin):
                status, said = self.drop(self.picture(), headers={"Origin": origin})
                self.assertEqual(status, 403)
                self.assertNotIn(self.owner.secret, json.dumps(said))

    def test_a_form_or_a_script_of_another_site_has_the_wrong_kind_of_body(self):
        self.unchanged()
        for sort in (None, "text/plain", "multipart/form-data; boundary=x"):
            with self.subTest(sort):
                status, _ = self.drop(self.picture(), headers={"Content-Type": sort})
                self.assertEqual(status, 400)
        # Before a browser sends this kind, it asks. It gets no yes.
        status, _ = self.ask("OPTIONS", "check", headers={"Origin": "https://shop.example"})
        self.assertGreaterEqual(status, 400)
        self.assertFalse([n for n in self.headers if n.lower().startswith("access-control")])

    def test_only_one_spelling_of_this_computer_is_answered(self):
        self.unchanged()
        port = self.port
        for host in (
            None,
            "",
            "127.0.0.1",
            f"localhost:{port}",
            f"LOCALHOST:{port}",
            f"localhost.:{port}",
            f"[::1]:{port}",
            f"[::ffff:127.0.0.1]:{port}",
            f"127.1:{port}",
            f"127.0.0.1.:{port}",
            f"0.0.0.0:{port}",
            f"2130706433:{port}",
            f"0x7f.0.0.1:{port}",
            f"127.0.0.1:{port + 1}",
            f"127.0.0.1.nip.example:{port}",
            f"rebound.example:{port}",
            f"user@127.0.0.1:{port}",
            [f"127.0.0.1:{port}", "rebound.example"],
            [f"127.0.0.1:{port}", f"127.0.0.1:{port}"],
        ):
            with self.subTest(host=host):
                for path in ("", "state"):
                    status, said = self.ask(path=path, headers={"Host": host})
                    self.assertEqual(status, 403)
                    self.assertNotIn("Kiln", said)
                status, _ = self.drop(self.picture(), headers={"Host": host})
                self.assertEqual(status, 403)

    def test_it_listens_on_this_computer_only(self):
        with self.assertRaises(OSError):
            socket.create_connection(("::1", self.port), 2).close()
        server = desk.Server(self.owner)
        self.addCleanup(server.server_close)
        self.assertEqual(server.socket.family, socket.AF_INET)
        self.assertEqual(server.socket.getsockname()[0], "127.0.0.1")

    def test_a_wrong_or_cut_secret_opens_nothing(self):
        self.unchanged()
        secret = self.owner.secret
        self.assertGreaterEqual(len(secret), 40)
        turned = ("a" if secret[0] != "a" else "b") + secret[1:]
        said = set()
        for wrong in (
            secret[:-1],
            secret[1:],
            secret[:1],
            secret + "a",
            secret.swapcase(),
            turned,
            "%" + f"{ord(secret[0]):02x}" + secret[1:],
            "..",
            "é",
            "x" * 5000,
        ):
            with self.subTest(wrong[:60]):
                status, one = self.ask(path="", secret=wrong)
                self.assertEqual(status, 404)
                said.add(one)
                status, _ = self.ask(path="state", secret=wrong)
                self.assertEqual(status, 404)
                status, _ = self.drop(self.picture(), secret=wrong)
                self.assertEqual(status, 404)
        self.assertEqual(len(said), 1)  # Nothing says how close a guess was.
        for path in ("/", "//", "/favicon.ico", "/index.html", "/ads/index.html"):
            status, one = self.raw("GET", path, [("Host", f"127.0.0.1:{self.port}")])
            self.assertEqual((status, {one}), (404, said), path)

    def test_other_methods_and_paths_do_nothing(self):
        self.drop(self.picture())
        self.unchanged()
        for method in ("PUT", "DELETE", "PATCH", "OPTIONS", "TRACE", "HEAD", "PROPFIND", "get"):
            for path in ("", "check", "new-001"):
                with self.subTest(method, path=path):
                    status, _ = self.ask(method, path)
                    self.assertGreaterEqual(status, 400)
        for path in (
            "check",
            "check/",
            "state/../",
            "..",
            "../",
            "../../etc/passwd",
            "%2e%2e/%2e%2e/brand.json",
            "..%2f..%2fbrand.json",
            "..\\brand.json",
            "ads/new/new-001.json",
            "new-001",
            "desk-open.json",
            "media/" + next(iter(self.drafts().values()))["parts"][0]["file"],
            "?file=/etc/passwd",
            "#new",
            "index.html",
            "%00",
        ):
            with self.subTest(path):
                status, said = self.ask(path=path)
                self.assertEqual(status, 404)
                self.assertIn("error", json.loads(said))
        for path in ("", "state", "delete", "remove", "new-001", "check/new-001", "check?remove=1"):
            with self.subTest("POST " + path):
                status, _ = self.ask("POST", path, packed([self.picture()]))
                self.assertEqual(status, 404)

    def test_two_open_studios_stay_apart(self):
        other = self.copy() / "studio"
        owner, port = self.serve(other)
        self.assertNotEqual(owner.secret, self.owner.secret)
        before = tree(self.studio), tree(other)
        # The address of one doesn't open the other, and its page can't send there.
        status, _ = self.ask(path="", port=port)
        self.assertEqual(status, 404)
        status, _ = self.drop(self.picture(), port=port)
        self.assertEqual(status, 404)
        status, _ = self.drop(
            self.picture(),
            port=port,
            secret=owner.secret,
            headers={"Origin": f"http://127.0.0.1:{self.port}"},
        )
        self.assertEqual(status, 403)
        self.assertEqual(changed(before[0], tree(self.studio)), [])
        self.assertEqual(changed(before[1], tree(other)), [])
        status, _ = self.drop(self.picture(), port=port, secret=owner.secret)
        self.assertEqual(status, 200)
        self.assertEqual(changed(before[0], tree(self.studio)), [])
        self.assertEqual([*self.drafts(other)], ["new-001"])


class Bodies(Served):
    def test_a_name_can_never_lead_out_of_the_folder(self):
        before = tree(self.home)
        for name in (
            "../../brand",
            "../ids",
            "new-001/../../ids",
            "/etc/passwd",
            "new-001\0",
            "new-001\n",
            "NEW-001",
            "ad-001",
            "new-١٢٣",
            "new-" + "9" * 400,
        ):
            with self.subTest(name[:30]):
                status, said = self.drop(self.picture(), ad=name)
                self.assertGreaterEqual(status, 400)
                self.assertNotIn(str(self.home), said["error"])
        # A file has no name here. One that comes along is refused and not ignored.
        status, _ = self.drop(self.picture(), name="../../../x.png")
        self.assertEqual(status, 400)
        status, _ = self.drop(self.picture(), files=[dict(name="../x.png", size=3)])
        self.assertEqual(status, 400)
        self.assertEqual(changed(saying(before), saying(tree(self.home))), [])

    def test_a_file_that_is_no_picture_is_refused_by_what_it_holds(self):
        before = tree(self.home)
        for title, data in (
            ("a page", b"<html><script>alert(1)</script></html>"),
            ("a drawing with a script", b"<svg xmlns='http://www.w3.org/2000/svg'/>"),
            ("a program", b"\x7fELF" + b"\0" * 60),
            ("an archive", b"PK\x03\x04" + b"\0" * 60),
            ("a GIF", b"GIF89a" + b"\0" * 60),
            ("a whole GIF", drawn("GIF")),
            ("a whole TIFF", drawn("TIFF")),
            ("one byte", b"\x89"),
            ("the start of a PNG and then a page", b"\x89PNG\r\n\x1a\n<html><script>"),
            ("the start of a JPEG", b"\xff\xd8\xff\xe0" + b"\0" * 60),
            ("the start of a WebP", b"RIFF\0\0\0\0WEBPVP8 " + b"\0" * 60),
            ("the start of a video", b"\0\0\0\x18ftypisom" + b"\0" * 60),
            ("half of a picture", self.picture()[:300]),
            ("a picture with too many pixels", png(60000, 60000)),
        ):
            with self.subTest(title):
                status, said = self.drop(data)
                self.assertEqual(status, 400)
                self.assertRegex(said["error"], "(?i)this file")
                self.assertNotIn("script", said["error"])
        # One bad card stops the whole carousel.
        status, said = self.drop(self.picture(), b"<html>")
        self.assertEqual(status, 400)
        self.assertIn("File 2", said["error"])
        self.assertEqual(changed(saying(before), saying(tree(self.home))), [])

    def test_a_photo_of_a_phone_with_another_name_is_not_called_a_video(self):
        """A HEIC photo that someone renamed to .png. The browser believes the name."""
        status, said = self.drop(b"\0\0\0\x18ftypheic\0\0\0\0mif1heic" + b"\0" * 200)
        self.assertEqual(status, 400)
        self.assertNotRegex(said["error"], "(?i)mp4,? and that|ffprobe|file\\.mp4")

    def test_what_is_kept_is_named_by_its_content(self):
        status, _ = self.drop(self.picture())
        self.assertEqual(status, 200)
        (part,) = self.drafts()["new-001"]["parts"]
        digest = sha256(self.picture()).hexdigest()
        self.assertEqual(part["file"], digest + ".png")
        kept = [path.name for path in (self.studio / "ads/new/media").iterdir()]
        self.assertEqual(kept, [digest + ".png"])

    def test_a_length_that_lies_is_refused(self):
        before, body = tree(self.home), packed([self.picture()])
        for length, wanted in (
            (None, 400),
            ("", 400),
            ("-5", 400),
            ("+5", 400),
            ("1_000", 400),
            ("0x10", 400),
            ("٣", 400),
            ("0", 413),
            ("4", 413),
            ("99999999999", 413),
            ("9" * 30, 400),
            (str(desk.CARDS * desk.LIMITS["image"] + desk.HEAD + 1), 413),
        ):
            with self.subTest(length=length):
                sent = length.encode("utf8").decode("latin-1") if length else length
                start = time.monotonic()
                with patch.object(desk.Handler, "timeout", 0.5):
                    status, _ = self.ask("POST", "check", body, {"Content-Length": sent})
                self.assertEqual(status, wanted)
                self.assertLess(time.monotonic() - start, 8)
        chunked = {"Transfer-Encoding": "chunked"}
        status, _ = self.ask("POST", "check", body, chunked)
        self.assertEqual(status, 400)
        self.assertEqual(changed(saying(before), saying(tree(self.home))), [])

    def test_words_and_sizes_that_lie_are_refused(self):
        before, picture = tree(self.home), self.picture()
        size = len(picture)
        for title, body in (
            ("no words", b"\0\0\0\0" + picture),
            ("words longer than all", b"\xff\xff\xff\xff" + picture),
            ("no JSON", b"\0\0\0\x04nope" + picture),
            ("a list", b"\0\0\0\x02[]" + picture),
            ("deep", (60000).to_bytes(4, "big") + b"[" * 60000),
            ("too short", packed([picture], files=[size + 1])),
            ("too long", packed([picture], files=[size - 1])),
            ("less than nothing", packed([picture], files=[size + 5, -5])),
            ("yes as a size", packed([picture], files=[size - 1, True])),
            ("a part as a size", packed([picture], files=[float(size)])),
            ("empty", packed([picture, b""])),
            ("no file", packed([])),
            ("eleven cards", packed([picture] * 11)),
            ("a number as words", packed([picture], headline=5)),
            ("nothing as words", packed([picture], text=None)),
            ("too many words", packed([picture], headline="x" * 2001)),
            ("too many words above", packed([picture], text="x" * 2001)),
            ("half a sign", packed([picture], headline="\ud83d")),
            ("a sign that rings", packed([picture], headline="a\x07b")),
            ("another place", packed([picture], market="<b>nowhere</b>")),
            ("another test", packed([picture], testing="everything")),
            ("another yes", packed([picture], permission="documented")),
        ):
            with self.subTest(title):
                status, said = self.ask("POST", "check", body)
                self.assertIn(status, (400, 413), said)
                self.assertNotIn("nowhere<", json.loads(said)["error"])
        self.assertEqual(changed(saying(before), saying(tree(self.home))), [])

    def test_a_picture_over_the_limit_is_refused_before_it_is_saved(self):
        most = 64 * 1024
        with patch.dict(desk.LIMITS, image=most):
            status, said = self.drop(self.picture() + b"\0" * most)
        self.assertEqual(status, 413)
        self.assertRegex(said["error"], "MB")
        self.assertEqual(self.drafts(), {})

    def test_what_comes_after_the_end_is_not_read_as_another_request(self):
        body = packed([self.picture()])
        again = f"POST /{self.owner.secret}/check HTTP/1.1\r\n\r\n".encode() + body
        length = {"Content-Length": str(len(body))}
        status, _ = self.ask("POST", "check", body + again, length)
        self.assertEqual(status, 200)
        time.sleep(0.2)
        self.assertEqual([*self.drafts()], ["new-001"])

    def test_a_body_that_stops_coming_lets_the_next_one_through(self):
        before, body = tree(self.home), packed([self.picture()])
        with patch.object(desk.Handler, "timeout", 0.6):
            link = socket.create_connection(("127.0.0.1", self.port), 10)
            self.addCleanup(link.close)
            head = f"POST /{self.owner.secret}/check HTTP/1.1\r\nHost: 127.0.0.1:{self.port}"
            head += f"\r\nOrigin: http://127.0.0.1:{self.port}\r\nContent-Type: "
            head += f"application/octet-stream\r\nContent-Length: {len(body)}\r\n\r\n"
            link.sendall(head.encode() + body[:-100])
            deadline = time.monotonic() + 5
            while not self.owner.lock.locked() and time.monotonic() < deadline:
                time.sleep(0.01)
            # In the meantime the page still opens, and another ad has to wait.
            self.assertEqual(self.ask()[0], 200)
            status, said = self.drop(self.picture(2))
            self.assertEqual(status, 409)
            self.assertIn("try again", said["error"])
            while self.owner.lock.locked() and time.monotonic() < deadline + 5:
                time.sleep(0.02)
        self.assertEqual(changed(saying(before), saying(tree(self.home))), [])
        self.assertFalse([*(self.studio / "ads/new").glob(".*")])
        self.assertEqual(self.drop(self.picture(2)), (200, {"ad": "new-001"}))

    def test_many_silent_visitors_do_not_close_the_page(self):
        links = []
        self.addCleanup(lambda: [link.close() for link in links])
        for _ in range(80):
            links.append(socket.create_connection(("127.0.0.1", self.port), 10))
            links[-1].sendall(b"GET /")
        self.assertEqual(self.ask(path="state")[0], 200)
        self.assertEqual(self.drop(self.picture())[0], 200)

    def test_many_at_once_give_whole_ads_or_a_clear_no(self):
        replies = []

        def page(n):
            for _ in range(3):
                replies.append(self.drop(self.picture(n % 4 + 1), headline=f"Page {n}"))

        pages = [threading.Thread(target=page, args=(n,)) for n in range(8)]
        for one in pages:
            one.start()
        for one in pages:
            one.join()
        self.assertEqual({status for status, _ in replies} - {409}, {200})
        names = sorted(said["ad"] for status, said in replies if status == 200)
        self.assertEqual(names, sorted({*names}))
        self.assertEqual(names, [*self.drafts()])
        self.whole()

    def whole(self, studio=None):
        """Each saved ad has its files and its answer, and My ads shows all of them."""
        studio = studio or self.studio
        drafts, folder = self.drafts(studio), studio / "ads/new"
        for new in drafts.values():
            self.assertIn("result", new)
            for part in new["parts"]:
                data = (folder / "media" / part["file"]).read_bytes()
                self.assertEqual(sha256(data).hexdigest(), part["sha256"])
        used = {part["file"] for new in drafts.values() for part in new["parts"]}
        self.assertEqual({path.name for path in (folder / "media").iterdir()}, used)
        shown = data_of((studio / "ads/index.html").read_text("utf8"))["fresh"]
        self.assertEqual({row["id"] for row in shown}, {*drafts})

    def test_pages_and_commands_together(self):
        stop, failed, replies = time.monotonic() + 2.5, [], []

        def page(n):
            while time.monotonic() < stop:
                replies.append(self.drop(self.picture(n), headline=f"Page {n}")[0])

        def command(n):
            words = ["check-ad", self.start / f"drop/{n}.png", "--headline", f"Command {n}"]
            words = [sys.executable, "-B", ROOT / "kit.py", "--workspace", self.studio, *words]
            words += ["--text", "Words.", "--permission", "yes"]
            done = subprocess.run([*map(str, words)], capture_output=True, text=True)
            failed.extend([done.stderr] if done.returncode else [])

        workers = [threading.Thread(target=page, args=(n,)) for n in (1, 2)]
        workers += [threading.Thread(target=command, args=(n,)) for n in (3, 4)]
        for one in workers:
            one.start()
        for one in workers:
            one.join()
        self.assertEqual(failed, [])
        self.assertLessEqual({*replies}, {200, 409})
        self.assertEqual(len(self.drafts()), replies.count(200) + 2)
        said = [new["headline"] for new in self.drafts().values()]
        self.assertEqual(sum(one.startswith("Command") for one in said), 2)
        self.whole()


class Shown(Served):
    def test_signs_in_the_words_stay_words(self):
        plain = self.ask()[1]
        status, _ = self.drop(
            self.picture(), headline=MARKUP, text=MARKUP, button="<b onclick=x>"
        )
        self.assertEqual(status, 200)
        status, page = self.ask()
        self.assertEqual(status, 200)
        self.assertEqual(page.count("<script"), plain.count("<script"))
        self.assertNotIn("<img src=x", page)
        self.assertNotIn("<b onclick", page)
        (row,) = data_of(page)["fresh"]
        self.assertEqual(row["headline"], MARKUP)
        alone = (self.studio / "ads/index.html").read_text("utf8")
        self.assertNotIn("<img src=x", alone)

    def test_signs_in_the_name_of_a_place_stay_words(self):
        path = self.studio / "brand.json"
        brand = read(path)
        brand["locations"]["</script><b>"] = brand["locations"][self.here]
        path.write_text(json.dumps(brand), encoding="utf8")
        status, page = self.ask()  # A workspace may also refuse such a name.
        self.assertNotIn("</script><b>", page)

    def test_only_the_scripts_of_the_kit_may_run(self):
        _, page = self.ask()
        rule = self.headers["Content-Security-Policy"]
        self.assertIn("default-src 'none'", rule)
        self.assertNotIn("unsafe", rule)
        self.assertNotIn("http", rule)
        self.assertIn("frame-ancestors 'none'", rule)
        self.assertEqual(self.headers["Cache-Control"], "no-store")
        self.assertEqual(self.headers["X-Content-Type-Options"], "nosniff")
        for script in re.findall(r"<script>(.*?)</script>", page, re.S):
            code = b64encode(sha256(script.encode()).digest()).decode()
            self.assertIn(f"'sha256-{code}'", rule)
        self.assertIsNone(self.headers["Access-Control-Allow-Origin"])

    def test_the_saved_page_has_no_form_and_no_address(self):
        self.drop(self.picture())
        alone = (self.studio / "ads/index.html").read_text("utf8")
        self.assertNotIn('id="desk"', alone)
        for name, content in tree(self.home).items():
            self.assertNotIn(self.owner.secret.encode(), content, name)

    def test_a_problem_tells_no_path_and_no_word_of_the_ad(self):
        private = "Zebra offer for Acme"
        for error in (OSError(f"{self.home}/x"), KeyError(private), TypeError(private)):
            with (
                self.subTest(type(error).__name__),
                patch.object(new_ads, "check_ad", side_effect=error),
            ):
                status, said = self.drop(self.picture(), headline=private)
                self.assertEqual(status, 500)
                for word in ("Zebra", str(self.home), self.owner.secret):
                    self.assertNotIn(word, said["error"])


class Process(Served):
    """The command itself, as in the guide."""

    def run_desk(self, studio=None):
        words = [sys.executable, "-B", str(ROOT / "kit.py"), "--workspace"]
        log = (self.home / "log.txt").open("w+", encoding="utf8")
        self.addCleanup(log.close)
        # It opens a browser. Here that is a program that does nothing.
        process = subprocess.Popen(
            [*words, str(studio or self.studio), "desk"],
            stdout=subprocess.PIPE,
            stderr=log,
            text=True,
            encoding="utf8",
            env=dict(os.environ, BROWSER="true"),
        )
        self.addCleanup(process.stdout.close)
        self.addCleanup(process.wait)
        self.addCleanup(process.kill)
        said = ""
        while not said.endswith("\n}\n"):
            line = process.stdout.readline()
            self.assertTrue(line, "It ended before it said where it is.")
            said += line
        return process, json.loads(said), log

    @unittest.skipIf(os.name == "nt", "Windows has no such signal.")
    def test_the_command_says_its_address_once_and_writes_no_secret_down(self):
        process, said, log = self.run_desk()
        address = re.fullmatch(r"http://127\.0\.0\.1:(\d+)/([\w-]+)/#new", said["url"])
        port, secret = int(address[1]), address[2]
        self.assertFalse(said["network"])
        note = self.studio / "ads/desk-open.json"
        self.assertEqual(note.stat().st_mode & 0o077, 0)  # Others can't read it.
        for host in (None, "rebound.example"):
            self.ask(path="", port=port, secret=secret, headers={"Host": host})
        self.ask("DELETE", "", port=port, secret=secret)
        self.ask("NONSENSE " + secret, "", port=port, secret=secret)
        self.drop(b"<html>", port=port, secret=secret, headline="Zebra words")
        self.drop(self.picture(), port=port, secret=secret, headline="Zebra words")
        link = socket.create_connection(("127.0.0.1", port), 5)
        head = f"POST /{secret}/check HTTP/1.1\r\nContent-Length: 999\r\n\r\nx"
        link.sendall(head.encode())
        link.close()
        for path, content in tree(self.home).items():
            if path not in ("studio/ads/desk-open.json", "log.txt"):
                self.assertNotIn(secret.encode(), content, path)
        process.send_signal(signal.SIGINT)
        rest = process.stdout.read()
        self.assertEqual(process.wait(20), 0)
        log.seek(0)
        for text in (log.read(), rest):
            self.assertNotIn(secret, text)
            self.assertNotIn("Zebra", text)
            self.assertNotIn("Traceback", text)
        self.assertFalse(note.exists())
        self.assertEqual([*self.drafts()], ["new-001"])

    def test_a_note_of_a_stopped_desk_is_not_given_as_the_open_page(self):
        """A computer stopped while My ads was open. Later two people start it at once."""
        note = self.studio / "ads/desk-open.json"
        note.write_text(json.dumps(dict(url="http://127.0.0.1:1/gone/#new")), "utf8")
        second = io.StringIO()

        def slowly(workspace):
            with redirect_stdout(second), suppress(ValueError):
                desk.serve(workspace, open_page=lambda _: True)
            raise KeyboardInterrupt  # That was enough. The first one ends too.

        with patch.object(desk, "_page", slowly), suppress(KeyboardInterrupt):
            desk.serve(self.studio, open_page=lambda _: True)
        self.assertNotIn("gone", second.getvalue())


class SameAnswer(Served):
    """The page and the command have to say the same about the same ad."""

    ADS = {
        "a new one": ([1], dict(WORDS), {}),
        "a carousel": ([1, 2, 3], dict(WORDS), {}),
        "nothing said": ([1], dict(headline="", text="", button=""), dict(permission="")),
        "no words": ([2], dict(headline="none", text="none", button="none"), {}),
        "one place": ([2], dict(WORDS), dict(market="northside")),
        "may not": ([3], dict(WORDS), dict(permission="no")),
        "signs": ([3], dict(headline=MARKUP, text="Two\nlines, 20% off", button="Go"), {}),
        "a copy": (["ad-1"], dict(headline="Headline 1", text="Words above ad 1."), {}),
        "a test": (
            ["ad-2"],
            dict(headline="Another start", text="Words above ad 2.", button="Learn more"),
            dict(testing="headline"),
        ),
    }

    def file(self, name):
        if isinstance(name, int):
            return self.start / f"drop/{name}.png"
        return self.start / f"studio-ads/media/{name}.png"

    def both(self, files, words, more, ad=()):
        words = dict(button="") | words
        more = dict(permission="yes") | more
        given = [f"--{key}={value}" for key, value in {**words, **more}.items()]
        given = [one for one in given if one != "--permission="]  # Nobody said it yet.
        paths = [self.file(name) for name in files]
        told = self.command("check-ad", *ad, *paths, *given, studio=self.other)
        seen = {"ad": ad[0], "seen": desk.seen(self.drafts()[ad[0]])} if ad else {}
        status, said = self.drop(*[p.read_bytes() for p in paths], **words, **more, **seen)
        self.assertEqual((status, said), (200, {"ad": told["ad"]}))
        ident = said["ad"]
        self.assertEqual(self.drafts()[ident], self.drafts(self.other)[ident])
        mine, theirs = (self.command("check-ad", ident, studio=s) for s in self.studios)
        self.assertEqual(self.plain(mine), self.plain(theirs))
        page = lambda studio: data_of((studio / "ads/index.html").read_text("utf8"))["fresh"]
        self.assertEqual(self.plain(page(self.studio)), self.plain(page(self.other)))
        return mine

    def plain(self, answer):
        text = json.dumps(answer, sort_keys=True)
        for studio in self.studios:
            # A command has the folder with other slashes on Windows, and JSON doubles them.
            for name in (json.dumps(str(studio))[1:-1], studio.as_posix()):
                text = text.replace(name, "STUDIO")
        return text

    def setUp(self):
        super().setUp()
        self.other = self.copy() / "studio"
        self.studios = self.studio, self.other

    def test_new_ads(self):
        for title, (files, words, more) in self.ADS.items():
            with self.subTest(title):
                self.both(files, words, more)
        said = [new["headline"] for new in self.drafts().values()]
        self.assertIn(MARKUP, said)

    def test_changes_of_a_saved_ad(self):
        self.both([1, 2], WORDS, {})
        for files, words, more in (
            ([], dict(WORDS, headline="Clay for three"), {}),
            ([3], dict(WORDS), {}),
            ([], dict(WORDS), dict(permission="no")),
            ([], dict(WORDS), dict(market="northside", testing="picture")),
        ):
            with self.subTest(files=files, **more):
                self.both(files, words, more, ad=("new-001",))
        self.assertEqual([*self.drafts()], ["new-001"])


class Stops(Case):
    """It stops in the middle. Then the change was never there, or it's there in full."""

    CHANGES = {
        "a new ad": ([3, 4], {}),
        "other words": ([], dict(ad="new-001", headline="Other words")),
        "other cards": ([3], dict(ad="new-001", headline="Other cards")),
    }
    READING = "ads/in-order/"

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.found = {}
        folder = TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.moments_in = Path(folder.name).resolve()

    def setUp(self):
        super().setUp()
        self.assertEqual(self.take([self.picture(1), self.picture(2)]), "new-001")
        # Somebody read the cards in order. That's work nobody wants to do again.
        parts = self.drafts()["new-001"]["parts"]
        in_order.Kept(self.studio).save(parts, read=dict(cards=[], on="2026-12-01"))
        (self.reading,) = (self.studio / "ads/in-order").rglob("*.json")

    def change(self, title, studio=None):
        files, given = self.CHANGES[title]
        owner = desk.Desk(studio or self.studio, kit.reason)
        return self.take([self.picture(n) for n in files], owner, **given)

    def told(self, studio):
        """What a person would miss. The reading of the cards has tests of its own."""
        return {
            name: content
            for name, content in saying(tree(studio)).items()
            if not name.startswith((self.READING, "ads/new/desk-undo/"))
        }

    def moments(self, title):
        """The workspace before each change of a file, as a hard stop would leave it.

        It gives how it was, how it should be, and a fresh copy of each moment.
        """
        if title not in self.found:
            folder, rows = self.moments_in / title.replace(" ", "-"), []

            def keep(event, args):
                rows.append(folder / f"{len(rows):03d}")
                shutil.copytree(studio, rows[-1])

            studio = self.copied(self.studio, self.home / "one")
            before = self.told(studio)
            with watching(keep):
                self.change(title, studio)
            self.found[title] = before, self.told(studio), rows
        before, after, rows = self.found[title]
        self.assertGreater(len(rows), 20)
        self.assertNotEqual(changed(before, after), [])
        one = self.home / "moment"
        return before, after, ((n, self.copied(row, one)) for n, row in enumerate(rows))

    def copied(self, source, target):
        shutil.rmtree(target, ignore_errors=True)
        return Path(shutil.copytree(source, target))

    def test_a_hard_stop_at_every_step(self):
        for title in self.CHANGES:
            before, after, moments = self.moments(title)
            broken, ends = [], set()
            for n, moment in moments:
                with suppress(PermissionError):  # The next test is about this.
                    desk.recover(moment)
                    now = self.told(moment)
                    if now not in (before, after):
                        broken.append((n, changed(before, now)))
                    ends.add(now == after)
            with self.subTest(title):
                self.assertEqual(broken, [])
                self.assertIn(False, ends)

    def test_after_a_hard_stop_the_page_and_the_command_still_start(self):
        """Nobody should be locked out of My ads and of check-ad for good."""
        broken = []
        for n, moment in self.moments("a new ad")[2]:
            try:
                desk.recover(moment)
            except Exception as problem:
                broken.append((n, "desk", type(problem).__name__))
                try:
                    picture = self.start / "drop/4.png"
                    self.command("check-ad", picture, "--headline", "a", studio=moment)
                except Exception as problem:
                    broken.append((n, "check-ad", type(problem).__name__))
        self.assertEqual(broken, [])

    def test_a_hard_stop_leaves_no_copy_of_a_picture_or_of_words_behind(self):
        left = set()
        for _, moment in self.moments("a new ad")[2]:
            with suppress(PermissionError):
                desk.recover(moment)
            for path in (p.relative_to(moment) for p in moment.rglob("*") if p.is_file()):
                if any(part.startswith(".") for part in path.parts):
                    left.add(re.sub(r"-[^/]+/", "-…/", path.as_posix()))
        self.assertEqual(left, set())

    def test_a_hard_stop_keeps_what_was_read_of_the_old_cards(self):
        before, _, moments = self.moments("other cards")
        lost = []
        for n, moment in moments:
            with suppress(PermissionError):
                desk.recover(moment)
                if self.told(moment) == before and not [*moment.glob(self.READING + "*/*")]:
                    lost.append(n)
        self.assertEqual(lost, [], "The cards are the old ones, and their reading is gone.")

    def test_what_somebody_did_after_a_stop_is_not_taken_back(self):
        """The computer stopped. The next day they go on in the chat, and then here."""
        wrong = []
        for n, moment in self.moments("other cards")[2]:
            if n % 8 or not (moment / "ads/new/desk-undo/before.json").is_file():
                continue
            again = self.copied(moment, self.home / "again")
            with suppress(PermissionError):
                self.command("check-ad", "new-001", "--headline", "Newest", studio=moment)
                desk.recover(moment)
                if self.drafts(moment)["new-001"]["headline"] != "Newest":
                    wrong.append((n, "The new words are gone."))
                self.command("check-ad", "--remove", "new-001", studio=again)
                desk.recover(again)
                if "new-001" in self.drafts(again):
                    wrong.append((n, "The removed ad is back."))
        self.assertEqual(wrong, [])

    def failing(self, title, each):
        """The disk fails once, at one step after the other."""
        for at in range(1, 400, each):
            studio, count, error = self.copied(self.studio, self.home / "bad"), [0], None

            def fail(event, args):
                count[0] += 1
                if count[0] == at:
                    raise OSError(28, "No space left on device")

            with watching(fail):
                try:
                    self.change(title, studio)
                except Exception as problem:
                    error = type(problem).__name__
            yield at, error, self.told(studio)
            if count[0] < at:
                return

    def test_a_disk_that_fails_at_any_step(self):
        for title, each in (("a new ad", 1), ("other cards", 3)):  # To save time.
            before, after, _ = self.moments(title)
            broken, untrue = [], []
            for at, error, now in self.failing(title, each):
                if now not in (before, after) or not error and now != after:
                    broken.append((at, error, changed(before, now)))
                elif error and now != before:
                    untrue.append(at)
            with self.subTest(title, wanted="it is whole, or as it was"):
                self.assertEqual(broken, [])
            with self.subTest(title, wanted="“nothing was changed” is true"):
                self.assertEqual(untrue, [])

    def test_a_change_that_fails_at_the_end_keeps_what_was_read(self):
        """The answer says that nothing was changed. The reading has to be there too."""
        from src.creative_signal import ad_import

        real, calls = ad_import.refresh, []

        def once(*args, **more):
            calls.append(1)
            if len(calls) == 1:
                raise OSError(28, "No space left on device")
            return real(*args, **more)

        owner = desk.Desk(self.studio, kit.reason)
        with patch.object(ad_import, "refresh", once), self.assertRaises(OSError) as stopped:
            self.take([self.picture(3)], owner, ad="new-001")
        self.assertIn("nothing was changed", owner.told(stopped.exception)[1])
        self.assertEqual(len(self.drafts()["new-001"]["parts"]), 2)
        self.assertTrue(self.reading.is_file(), "The reading of the cards is gone.")


class Changes(Case):
    def test_only_the_new_ads_and_the_page_change(self):
        before = tree(self.home)
        self.take([self.picture(1)])
        self.take([self.picture(2), self.picture(3)], ad="new-001", market=self.here)
        with suppress(ValueError):
            self.take([b"<html>"])
        after = tree(self.home)
        for name in changed(before, after):
            self.assertRegex(name, r"^studio/ads/(index\.html$|new/)")
        self.assertIn("studio/ads/records/ad-001.json", before)

    def test_an_old_page_cannot_undo_what_someone_changed(self):
        self.take([self.picture(1)])
        for title, words in (
            ("headline", ["--headline", "From the chat"]),
            ("text", ["--text", "From the chat"]),
            ("button", ["--button", "From the chat"]),
            ("permission", ["--permission", "no"]),
            ("place", ["--market", "northside"]),
            ("test", ["--testing", "headline"]),
            ("picture", [self.start / "drop/2.png"]),
        ):
            with self.subTest(title):
                old = desk.seen(self.drafts()["new-001"])
                self.command("check-ad", "new-001", *words)
                before = tree(self.studio)
                with self.assertRaises(desk.Refused) as refused:
                    self.take([self.picture(3)], ad="new-001", seen=old, headline="Mine")
                self.assertEqual(refused.exception.status, 409)
                self.assertIn("Load the page again", str(refused.exception))
                self.assertEqual(changed(saying(before), saying(tree(self.studio))), [])

    def test_a_removed_ad_is_not_made_again_by_an_old_page(self):
        self.take([self.picture(1)])
        old = desk.seen(self.drafts()["new-001"])
        self.command("check-ad", "--remove", "new-001")
        with self.assertRaisesRegex(ValueError, "There is no new-001"):
            self.take([self.picture(1)], ad="new-001", seen=old)
        self.assertEqual(self.drafts(), {})
        self.assertEqual(self.take([self.picture(1)]), "new-002")

    def test_labels_of_an_agent_do_not_take_back_newer_words(self):
        """An agent's labels arrive, and in the same moment a person saves new words."""
        self.take([self.picture(1)])
        brand, real, pages = load_workspace(self.studio)[0], new_ads._relabel, []
        unit = new_ads.unit(self.drafts()["new-001"], brand)
        unit["vision"] = dict(axes={}, evidence=[], taxonomy_version="another")

        def meanwhile(*some):
            words = dict(ad="new-001", headline="Newer words")
            pages.append(threading.Thread(target=self.take, args=([],), kwargs=words))
            pages[-1].start()
            pages[-1].join(2)  # It may have to wait until the labels are saved.
            return real(*some)

        with patch.object(new_ads, "_relabel", meanwhile):
            new_ads.keep(self.studio, dict(units=[unit]))
        for page in pages:
            page.join()
        self.assertEqual(self.drafts()["new-001"]["headline"], "Newer words")

    def test_a_folder_that_leads_elsewhere_is_refused(self):
        away = self.home / "elsewhere"
        away.mkdir()
        try:
            (self.studio / "ads/new").symlink_to(away, target_is_directory=True)
        except OSError:
            self.skipTest("This computer makes no links.")
        with self.assertRaises(ValueError), redirect_stdout(io.StringIO()):
            desk.serve(self.studio, open_page=lambda _: True)
        self.assertEqual([*away.iterdir()], [])

    def test_a_closed_page_keeps_what_was_sent(self):
        """The browser leaves right after it sent everything."""
        owner, server = desk.Desk(self.studio), None
        server = desk.Server(owner)
        thread = threading.Thread(target=server.serve_forever, args=(0.02,), daemon=True)
        thread.start()
        try:
            body, port = packed([self.picture()]), server.server_address[1]
            link = socket.create_connection(("127.0.0.1", port), 5)
            head = f"POST /{owner.secret}/check HTTP/1.1\r\nHost: {server.host}\r\n"
            head += f"Origin: http://{server.host}\r\nContent-Length: {len(body)}\r\n"
            head += "Content-Type: application/octet-stream\r\n\r\n"
            link.sendall(head.encode() + body)
            link.close()
            end = time.monotonic() + 10
            while (not self.drafts() or owner.lock.locked()) and time.monotonic() < end:
                time.sleep(0.05)
        finally:
            server.shutdown()
            server.server_close()
            thread.join()
        self.assertEqual([*self.drafts()], ["new-001"])
        self.assertIn("result", self.drafts()["new-001"])


@unittest.skipUnless(
    shutil.which("node") and (ROOT / "node_modules/playwright").is_dir(),
    "Needs node and playwright",
)
@unittest.skipUnless(
    (ROOT / "node_modules/playwright").is_dir(), "Runs with the browser checks"
)
class InABrowser(unittest.TestCase):
    def test_people(self):
        """Keyboard, phone, names of the fields, and words that stay after a problem."""
        done = subprocess.run(
            ["node", str(ROOT / "tests/accept_desk_browser.cjs")],
            env=dict(os.environ, PYTHON=sys.executable),
            capture_output=True,
            text=True,
        )
        self.assertEqual(done.returncode, 0, done.stderr[-4000:])


if __name__ == "__main__":
    unittest.main()
