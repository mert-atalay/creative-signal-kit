"""My ads with the drop form: a real server process, and nothing it shouldn't do."""

import http.client
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import time
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipIf, skipUnless
from unittest.mock import patch
from urllib.parse import urlsplit

import ads_folder as made
import desk_workspace
import kit
from page_numbers import data_of
from src.creative_signal import desk, new_ads
from src.creative_signal.contracts import ROOT

START = (
    "import sys; sys.path.insert(0, sys.argv[1]);"
    "from src.creative_signal.desk import serve;"
    "serve(sys.argv[2], quiet=float(sys.argv[3]), open_page=lambda _: {opened})"
)
ASK = dict.fromkeys(desk.FIELDS, "") | dict(
    headline="Clay <b>& fire</b>", text="Bring a friend.", permission="yes"
)


def sent(given, files):
    raw = json.dumps(given | dict(files=[len(f) for f in files])).encode()
    return b"".join([len(raw).to_bytes(4, "big"), raw, *files])


def tree(workspace):
    """Every file that says something. Locks and small copies of pictures don't."""
    return {
        path.relative_to(workspace).as_posix(): path.read_bytes()
        for path in sorted(workspace.rglob("*"))
        if path.is_file() and path.suffix != ".writer" and "small" not in path.parts
    }


class Case(TestCase):
    @classmethod
    def setUpClass(cls):
        folder = TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.made = Path(folder.name)
        desk_workspace.make(cls.made)

    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name).resolve()
        shutil.copytree(self.made, self.home, dirs_exist_ok=True)
        self.workspace = self.home / "brand"

    def picture(self, n=1):
        return (self.home / f"new/card-{n}.png").read_bytes()

    def drafts(self):
        return [new["id"] for new in new_ads.Drafts(self.workspace).saved()]

    def start(self, quiet=600, opened=True):
        """A process of its own, like the one an assistant starts."""
        command = [sys.executable, "-B", "-c", START.format(opened=opened)]
        self.log = (self.home / "log.txt").open("w+", encoding="utf8")
        self.addCleanup(self.log.close)
        process = subprocess.Popen(
            [*command, str(ROOT), str(self.workspace), str(quiet)],
            stdout=subprocess.PIPE,
            stderr=self.log,
            text=True,
            encoding="utf8",
        )
        self.addCleanup(process.stdout.close)
        self.addCleanup(process.wait)
        self.addCleanup(process.kill)
        said = ""
        while not said.endswith("\n}\n"):
            line = process.stdout.readline()
            self.assertTrue(line, "The desk ended before it said where it is.")
            said += line
        self.said = json.loads(said)
        self.url = urlsplit(self.said["url"])
        return process

    def ask(self, method="GET", path="", body=None, **headers):
        """One request. None as a header leaves it out."""
        link = http.client.HTTPConnection("127.0.0.1", self.url.port, timeout=120)
        self.addCleanup(link.close)
        names = {"Host": self.url.netloc}
        if method == "POST":
            names["Origin"] = f"http://{self.url.netloc}"
            names["Content-Type"] = "application/octet-stream"
            names["Content-Length"] = str(len(body or b""))
        names |= {name.replace("_", "-"): value for name, value in headers.items()}
        path = path if path.startswith("/") else self.url.path + path
        link.putrequest(method, path, skip_host=True, skip_accept_encoding=True)
        for name, value in names.items():
            if value is not None:
                link.putheader(name, value)
        link.endheaders(body)
        reply = link.getresponse()
        self.headers = reply.headers
        return reply.status, reply.read().decode("utf8")

    def drop(self, *files, given=(), **headers):
        status, text = self.ask("POST", "check", sent(ASK | dict(given), files), **headers)
        return status, json.loads(text)


class Process(Case):
    def test_a_dropped_ad_is_checked_and_shown(self):
        process = self.start()
        self.assertTrue(self.said["opened"])
        self.assertFalse(self.said["network"])
        status, before = self.ask()
        self.assertEqual(status, 200)
        self.assertEqual(data_of(before)["fresh"], [])
        # Without an answer where it runs, as two places are there.
        status, done = self.drop(self.picture(1), self.picture(2))
        self.assertEqual((status, done), (200, {"ad": "new-001"}))
        (new,) = new_ads.Drafts(self.workspace).saved()
        self.assertEqual((new["format"], len(new["parts"])), ("carousel", 2))
        self.assertEqual(new["permission"], "documented")
        _, page = self.ask()
        (row,) = data_of(page)["fresh"]
        self.assertEqual(row["headline"], ASK["headline"])
        self.assertNotIn(ASK["headline"], page)  # Its signs are written another way.
        # The page on disk is the same page, and has no form and no address in it.
        alone = (self.workspace / "ads/index.html").read_text(encoding="utf8")
        self.assertEqual(data_of(alone)["fresh"][0]["id"], "new-001")
        self.assertNotIn('id="desk"', alone)
        secret = self.url.path.strip("/")
        for path, content in tree(self.workspace).items():
            if path != "ads/desk-open.json":
                self.assertNotIn(secret.encode(), content, path)
        process.send_signal(signal.SIGTERM)
        process.wait(30)
        self.log.seek(0)
        log = self.log.read()
        self.assertNotIn("Clay", log)
        self.assertNotIn(secret, log)
        if os.name != "nt":  # Windows ends it at once. The next start clears it.
            self.assertFalse((self.workspace / "ads/desk-open.json").exists())

    def test_only_this_page_on_this_computer_can_ask(self):
        self.start()
        before, body = tree(self.workspace), sent(ASK, [self.picture()])
        port, secret = self.url.port, self.url.path
        ours = f"http://127.0.0.1:{port}"
        wrong = [
            ("GET", dict(Host=f"localhost:{port}"), "", 403),
            ("GET", dict(Host="rebound.example"), "", 403),
            ("GET", dict(Host="127.0.0.1"), "", 403),
            ("GET", dict(Host=None), "", 403),
            ("GET", {}, "/", 404),
            ("GET", {}, "/wrong/", 404),
            ("GET", {}, secret[:-2] + "/", 404),
            ("GET", {}, "index.html", 404),
            ("GET", {}, "../brand.json", 404),
            ("GET", {}, "%2e%2e/brand.json", 404),
            ("GET", {}, "ads/new/new-001.json", 404),
            ("GET", {}, "?file=brand.json", 404),
            ("GET", {}, "check", 404),
            ("POST", dict(Host=f"localhost:{port}", Origin=ours), "check", 403),
            ("POST", dict(Origin="https://shop.example"), "check", 403),
            ("POST", dict(Origin=f"http://localhost:{port}"), "check", 403),
            ("POST", dict(Origin=f"http://127.0.0.1:{port + 1}"), "check", 403),
            ("POST", dict(Origin="null"), "check", 403),
            ("POST", dict(Origin=None), "check", 403),
            ("POST", {}, "/check", 404),
            ("POST", {}, "/wrong/check", 404),
            ("POST", {}, "", 404),
            ("POST", {}, "remove", 404),
            ("POST", dict(Content_Type="text/plain"), "check", 400),
            ("OPTIONS", dict(Origin="https://shop.example"), "check", 501),
            ("DELETE", {}, "check", 501),
            ("PUT", {}, "check", 501),
        ]
        for method, headers, path, status in wrong:
            with self.subTest(method=method, path=path, **headers):
                given = body if method == "POST" else None
                found, text = self.ask(method, path, given, **headers)
                self.assertEqual(found, status, text)
                self.assertTrue(json.loads(text)["error"])
                self.assertNotIn(self.url.path.strip("/"), text)
                self.assertIsNone(self.headers["Access-Control-Allow-Origin"])
        self.assertEqual(tree(self.workspace), before)
        # The same request with everything right still works.
        self.assertEqual(self.drop(self.picture())[0], 200)

    def test_the_page_can_only_run_its_own_script(self):
        self.start()
        _, page = self.ask()
        policy = self.headers["Content-Security-Policy"]
        self.assertIn("default-src 'none'", policy)
        self.assertIn("frame-ancestors 'none'", policy)
        self.assertNotIn("unsafe", policy)
        self.assertNotIn("http", policy)
        self.assertIn(policy.removesuffix("; frame-ancestors 'none'"), page)
        self.assertEqual(self.headers["Cache-Control"], "no-store")
        self.assertEqual(self.headers["X-Content-Type-Options"], "nosniff")

    def test_limits_hold_before_anything_is_read(self):
        self.start()
        before = tree(self.workspace)
        status, text = self.ask("POST", "check", b"1234", Content_Length="999999999")
        self.assertEqual(status, 413, text)
        for length in ("-4", "ten", "١٢", None):
            with self.subTest(length):
                given = length.encode("utf8").decode("latin1") if length else None
                status, _ = self.ask("POST", "check", b"", Content_Length=given)
                self.assertEqual(status, 400)
        self.assertEqual(tree(self.workspace), before)

    def test_a_request_that_breaks_off_changes_nothing(self):
        self.start()
        before = tree(self.workspace)
        body = sent(ASK, [self.picture()])
        with socket.create_connection(("127.0.0.1", self.url.port), 30) as line:
            head = (
                f"POST {self.url.path}check HTTP/1.1\r\nHost: {self.url.netloc}\r\n"
                f"Origin: http://{self.url.netloc}\r\nContent-Length: {len(body)}\r\n"
                "Content-Type: application/octet-stream\r\n\r\n"
            )
            line.sendall(head.encode() + body[:-50])
        end = time.monotonic() + 30
        while list(self.workspace.glob("ads/new/.drop-*")) and time.monotonic() < end:
            time.sleep(0.1)
        self.assertEqual(tree(self.workspace), before)
        # On a busy computer the desk can take a moment to notice that the line is gone.
        while (code := self.drop(self.picture())[0]) == 409 and time.monotonic() < end:
            time.sleep(0.1)
        self.assertEqual(code, 200)

    def test_it_stops_after_a_quiet_time_and_the_page_asking_is_no_visit(self):
        process = self.start(quiet=4)
        for _ in range(3):
            self.assertEqual(self.ask(path="state")[0], 200)
            time.sleep(0.5)
        self.assertEqual(process.wait(60), 0)
        self.log.seek(0)
        self.assertIn("closed after a quiet hour", self.log.read())
        self.assertFalse((self.workspace / "ads/desk-open.json").exists())

    @skipIf(os.name == "nt", "Windows can’t send Ctrl+C to one process")
    def test_control_c_ends_it_without_an_error(self):
        process = self.start()
        process.send_signal(signal.SIGINT)
        self.assertEqual(process.wait(60), 0)
        self.log.seek(0)
        log = self.log.read()
        self.assertIn("My ads is closed.", log)
        self.assertNotIn("Traceback", log)

    def test_a_second_start_leads_to_the_open_page(self):
        self.start()
        said, opened = StringIO(), []
        with redirect_stdout(said):
            desk.serve(self.workspace, open_page=lambda url: opened.append(url) or True)
        self.assertEqual(opened, [self.said["url"]])
        self.assertEqual(json.loads(said.getvalue())["url"], self.said["url"])
        self.assertEqual(self.ask()[0], 200)

    def test_a_browser_that_does_not_open_gets_named(self):
        self.start(opened=False)
        self.assertFalse(self.said["opened"])
        self.assertIn("Open the address under url", self.said["say"])
        self.assertEqual(self.ask()[0], 200)


class Changes(Case):
    """The same server in this process, where a step can be made to fail."""

    def setUp(self):
        super().setUp()
        desk._page(self.workspace)
        self.desk = desk.Desk(self.workspace, kit.reason)

    def send(self, *files, **given):
        """What the page gets back: a status and an answer."""
        body = memoryview(sent(ASK | given, files))
        at = 0

        def source(size):
            nonlocal at
            at += size
            return bytes(body[at - size : at])

        try:
            return 200, self.desk.take(source, len(body))
        except Exception as problem:
            return self.desk.told(problem)

    def seen(self, ident="new-001"):
        return desk.seen(new_ads.Drafts(self.workspace).one(ident))

    def kept(self, ident="new-001"):
        return new_ads.Drafts(self.workspace).one(ident)

    def test_a_file_is_what_it_contains(self):
        before = tree(self.workspace)
        words = (self.home / "new/not-a-picture.png").read_bytes()
        status, said = self.send(words)
        self.assertEqual(status, 400)
        self.assertIn("isn’t a PNG, JPEG, WebP or MP4", said)
        # The right first bytes alone don't make a picture either.
        status, said = self.send(self.picture()[:60])
        self.assertEqual(status, 400)
        self.assertIn("can’t be read", said)
        status, said = self.send(b"\0\0\0\x18ftypmp42 nothing else")
        self.assertEqual(status, 400)
        self.assertIn("can’t be read", said)
        self.assertEqual(tree(self.workspace), before)
        photo = made.picture(self.home / "photo.jpg", 30).read_bytes()
        self.assertEqual(self.send(photo)[0], 200)
        self.assertTrue(self.kept()["parts"][0]["file"].endswith(".jpg"))

    @skipUnless(shutil.which("ffprobe"), "Needs ffprobe to read a video")
    def test_a_video_goes_in(self):
        video = (ROOT / "examples/many-ads/my-ads/media/wheel.mp4").read_bytes()
        status, said = self.send(video)
        self.assertEqual(status, 200, said)
        self.assertTrue(self.kept()["parts"][0]["file"].endswith(".mp4"))

    def test_too_much_or_too_little_is_refused(self):
        one, before = self.picture(), tree(self.workspace)
        with patch.dict(desk.LIMITS, image=100):
            self.assertEqual(self.send(one)[0], 413)
        for files, given, says in (
            ([one] * 11, {}, "up to 10 cards"),
            ([], {}, "Add a picture"),
            ([b""], {}, "A file is empty"),
            ([one], dict(text="a" * 2001), "2000 characters"),
            ([one], dict(headline="a\0b"), "can’t be saved"),
            ([one], dict(market="elsewhere"), "Use a place of this workspace"),
            ([one], dict(testing="price"), "Choose what you test"),
            ([one], dict(permission="maybe"), "Say if you may use it"),
            ([one], dict(ad="../brand"), "Use new-001"),
            ([one], dict(ad="new-777"), "There is no new-777"),
            ([one], dict(remove="new-001"), "another version"),
            ([one], dict(market=["harbour"]), "another version"),
        ):
            with self.subTest(says=says, given=str(given)[:40]):
                status, said = self.send(*files, **given)
                self.assertEqual(status, 400)
                self.assertIn(says, said)
        self.assertEqual(tree(self.workspace), before)

    def test_words_change_and_a_picture_is_replaced(self):
        self.send(self.picture(1), market="hillside", testing="headline")
        first = self.kept()
        self.assertEqual((first["market"], first["testing"]), ("hillside", "headline"))
        words = dict(ad="new-001", headline="Another line", text="none")
        self.assertEqual(self.send(seen=self.seen(), **words)[0], 200)
        changed = self.kept()
        self.assertEqual(changed["parts"], first["parts"])
        self.assertEqual(changed["headline"], "Another line")
        self.assertEqual(changed["text"], "(no post text)")
        self.assertEqual(changed["permission"], "documented")
        words |= dict(seen=self.seen(), permission="")
        self.assertEqual(self.send(self.picture(2), **words)[0], 200)
        # A yes is about one picture, so another one needs its own.
        self.assertEqual(self.kept()["permission"], "")
        self.assertNotEqual(self.kept()["parts"], first["parts"])
        self.assertEqual(self.drafts(), ["new-001"])

    def test_an_old_tab_cannot_undo_a_newer_change(self):
        self.send(self.picture())
        old = self.seen()
        self.assertEqual(self.send(ad="new-001", seen=old, headline="Newer")[0], 200)
        status, said = self.send(ad="new-001", seen=old, headline="Older")
        self.assertEqual(status, 409)
        self.assertIn("Load the page again", said)
        self.assertEqual(self.kept()["headline"], "Newer")

    def test_one_change_at_a_time(self):
        with self.desk.lock:
            status, said = self.send(self.picture())
        self.assertEqual((status, said), (409, desk.BUSY))
        self.assertEqual(self.drafts(), [])
        self.assertEqual(self.send(self.picture())[0], 200)

    def test_a_command_waits_for_the_page_and_the_page_for_a_command(self):
        with desk.changing(self.workspace):
            with self.assertRaisesRegex(ValueError, "Another change"):
                with desk.changing(self.workspace, wait=0):
                    self.fail("Two at once")
        with desk.changing(self.workspace, wait=0):
            pass
        card = str(self.home / "new/card-1.png")
        args = ["--workspace", str(self.workspace), "check-ad", card, "--headline", "A"]
        with redirect_stderr(StringIO()):
            done = kit.execute(kit.parser().parse_args(args))
        self.assertEqual(done["ad"], "new-001")

    def test_a_check_that_fails_leaves_the_workspace_as_it_was(self):
        self.send(self.picture(1))
        before = tree(self.workspace)
        steps = ("_Desk.today", "report", "Drafts.tidy", "_refresh")
        for step in steps:
            for given in ({}, dict(ad="new-001", seen=self.seen(), headline="New")):
                with self.subTest(step=step, **given):
                    name = f"src.creative_signal.new_ads.{step}"
                    # The way back uses some of these too, so only the first call fails.
                    real = new_ads
                    for part in step.split("."):
                        real = getattr(real, part)
                    calls = []

                    def once(*args, **options):
                        calls.append(1)
                        if len(calls) == 1:
                            raise RuntimeError("Clay & fire")
                        return real(*args, **options)

                    with patch(name, once):
                        status, said = self.send(self.picture(2), **given)
                    self.assertEqual(status, 500)
                    self.assertIn("nothing was changed", said)
                    self.assertNotIn("Clay", said)
                    self.assertEqual(tree(self.workspace), before)
        self.assertEqual(self.send(self.picture(2)), (200, {"ad": "new-002"}))

    def broken_off(self, step, **given):
        """A process that ends at once in this step, like a computer without power."""
        body = self.home / "body"
        body.write_bytes(sent(ASK | given, [self.picture(2)]))
        code = (
            "import io, os, sys; sys.path.insert(0, sys.argv[1]);"
            "from src.creative_signal import desk, new_ads;"
            f"new_ads.{step} = lambda *a, **k: os._exit(9);"
            "raw = open(sys.argv[3], 'rb').read();"
            "desk.Desk(sys.argv[2]).take(io.BytesIO(raw).read, len(raw))"
        )
        command = [sys.executable, "-B", "-c", code, ROOT, self.workspace, body]
        self.assertEqual(subprocess.run([*map(str, command)]).returncode, 9)

    def test_a_computer_that_stops_in_the_middle_leaves_it_as_it_was(self):
        self.send(self.picture(1))
        before = tree(self.workspace)
        for given in ({}, dict(ad="new-001", seen=self.seen(), headline="New")):
            with self.subTest(**given):
                self.broken_off("_Desk.today", **given)
                self.assertNotEqual(tree(self.workspace), before)
                desk.recover(self.workspace)
                desk._page(self.workspace)
                self.assertEqual(tree(self.workspace), before)

    def test_a_whole_check_stays_even_if_the_page_was_not_written(self):
        self.broken_off("_refresh")
        desk.recover(self.workspace)
        desk._page(self.workspace)
        self.assertEqual(self.drafts(), ["new-001"])
        page = (self.workspace / "ads/index.html").read_text(encoding="utf8")
        self.assertEqual(data_of(page)["fresh"][0]["id"], "new-001")

    def test_it_writes_no_board_and_asks_for_loaded_ads_first(self):
        board = (self.workspace / "ads/board.html").stat().st_mtime_ns
        self.send(self.picture())
        self.assertEqual((self.workspace / "ads/board.html").stat().st_mtime_ns, board)
        with self.assertRaisesRegex(ValueError, "Load your ads first"):
            desk.serve(self.home)

    def test_the_file_says_how_to_get_the_form(self):
        script = (ROOT / "src/creative_signal/ads.js").read_text(encoding="utf8")
        self.assertEqual(script.count("say “Open My ads to drop a new ad”"), 1)
