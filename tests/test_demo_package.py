"""Offline releases must contain only reviewed inputs and working local links."""

import hashlib
import io
import json
import os
import stat
import posixpath
import re
from html.parser import HTMLParser
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from urllib.parse import urlsplit
from zipfile import ZipFile

from tools import package_demo as demo


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.targets = []

    def handle_starttag(self, tag, attrs):
        for key, value in attrs:
            if key in ("href", "src") and value:
                self.targets.append(value)


class DemoRelease(TestCase):
    def test_packaged_pages_and_docs_resolve_inside_the_zip(self):
        with TemporaryDirectory() as root:
            dest = Path(root) / "release"
            original = os.umask(0o077)
            try:
                archive = demo.build(dest)
            finally:
                os.umask(original)
            site = dest / "site"
            if os.name == "posix":
                for path in [site, *site.rglob("*")]:
                    self.assertEqual(
                        stat.S_IMODE(path.stat().st_mode),
                        0o755 if path.is_dir() else 0o644,
                        path,
                    )
            for name in (
                "share.png",
                "board/art/frame-0.webp",
                "board/art/frame-1.webp",
            ):
                self.assertEqual(
                    (site / name).read_bytes(),
                    (demo.ROOT / "examples" / name).read_bytes(),
                    name,
                )
            # Git gives text files Windows line endings there, so compare the text.
            for name in ("vision/bike.json", "vision/prompt.txt"):
                self.assertEqual(
                    (site / name).read_text(encoding="utf8"),
                    (demo.ROOT / "examples" / name).read_text(encoding="utf8"),
                    name,
                )
            with ZipFile(io.BytesIO((site / "five-skills.zip").read_bytes())) as skills:
                self.assertEqual(
                    {f for f in skills.namelist() if f.endswith(".md")},
                    {f"{name}.md" for name in demo.CORE_SKILLS},
                )
                for name in demo.CORE_SKILLS:
                    text = skills.read(f"{name}.md").decode()
                    self.assertIn(f"name: {name}\n", text)
                    for target in re.findall(r"\]\(([^)\s]+)\)", text):
                        if not urlsplit(target).scheme:
                            self.assertIn(urlsplit(target).path, skills.namelist())
                self.assertEqual(
                    skills.read("look-at-one-ad.txt").decode(),
                    (demo.ROOT / "examples/vision/prompt.txt").read_text(
                        encoding="utf8"
                    ),
                )
                self.assertIn("look-at-one-ad.txt", skills.read("START.txt").decode())
                case = json.loads(skills.read("examples/performance-diagnosis.txt"))
                self.assertTrue(case["synthetic"])
                self.assertIn(case["source"], skills.namelist())
                self.assertIsNone(skills.testzip())
            checksum = hashlib.sha256(archive.read_bytes()).hexdigest()
            self.assertEqual(
                (dest / "SHA256SUMS").read_text().strip(),
                f"{checksum}  {archive.name}",
            )
            with ZipFile(archive) as zipped:
                files = set(zipped.namelist())
                self.assertEqual(
                    files,
                    set(demo.PAGES)
                    | set(demo.REFERENCES)
                    | {"START.txt", "five-skills.zip"},
                )
                self.assertTrue(
                    {
                        "campaign.html",
                        "import.html",
                        "docs/first-campaign.md",
                        "docs/import-wizard.md",
                    }
                    <= files
                )
                for name in files:
                    info = zipped.getinfo(name)
                    self.assertEqual(info.create_system, 3)
                    self.assertEqual(info.external_attr >> 16, 0o100644)
                    data = zipped.read(name)
                    self.assertEqual(data, (dest / "site" / name).read_bytes())
                    if name.endswith(".html"):
                        links = Links()
                        links.feed(data.decode())
                        targets = links.targets
                    elif name.endswith(".md"):
                        targets = re.findall(r"\]\(([^)\s]+)", data.decode())
                    else:
                        continue
                    for link in targets:
                        target = urlsplit(link)
                        if target.scheme or not target.path:
                            continue
                        path = posixpath.join(posixpath.dirname(name), target.path)
                        self.assertIn(posixpath.normpath(path), files, (name, link))


class DemoGuard(TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.enterContext(patch.object(demo, "ROOT", self.root))
        self.enterContext(
            patch.object(demo, "PAGES", ("board.html", "index.html", "demo.webp"))
        )
        self.enterContext(patch.object(demo, "REFERENCES", ("docs/guide.md",)))
        self.verify = self.enterContext(patch.object(demo, "_verify_fixtures"))
        (self.root / "tools").mkdir()
        (self.root / "docs").mkdir()
        (self.root / "examples").mkdir()
        self.manifest = self.root / "tools" / "demo_manifest.json"
        (self.root / "examples/index.html").write_bytes(
            b'<a href="../docs/guide.md">Read</a>\r\n'
        )
        (self.root / "examples/board.html").write_bytes(b"Fictional board\n")
        (self.root / "examples/demo.webp").write_bytes(b"binary\r\ndata")
        (self.root / "docs/guide.md").write_bytes(
            b"[![Open](screenshot.png)](../examples/board.html#compare) [More](more.md) "
            b"![Photo](../examples/demo.webp) [Site](https://example.org/)"
        )

    def test_review_is_required_for_all_payload_files(self):
        target = self.root / "output"
        with self.assertRaisesRegex(ValueError, "manifest"):
            demo.build(target)
        demo._payload(refresh=True)
        approved = self.manifest.read_bytes()
        names = set(json.loads(approved))
        self.assertEqual(
            names, {"examples/" + p for p in demo.PAGES} | set(demo.REFERENCES)
        )
        for name in names:
            path = self.root / name
            original = path.read_bytes()
            path.write_bytes(original + b"unreviewed report")
            with (
                self.subTest(name=name),
                self.assertRaisesRegex(ValueError, "manifest"),
            ):
                demo.build(target)
            self.assertFalse(target.exists())
            self.assertEqual(self.manifest.read_bytes(), approved)
            path.write_bytes(original)

    def test_canonical_text_binary_preservation_and_links(self):
        demo._payload(refresh=True)
        board = self.root / "examples" / "board.html"
        board.write_bytes(b"Fictional board\r\n")
        payload = demo._payload()
        self.assertEqual(payload["board.html"], b"Fictional board\n")
        self.assertEqual(payload["demo.webp"], b"binary\r\ndata")
        self.assertIn(b'href="docs/guide.md"', payload["index.html"])
        self.assertIn(b"[Open](../board.html#compare)", payload["docs/guide.md"])
        self.assertIn(b"![Photo](../demo.webp)", payload["docs/guide.md"])
        self.assertIn(b"[Site](https://example.org/)", payload["docs/guide.md"])
        self.assertIn(b"More *(full source)*", payload["docs/guide.md"])
        self.assertNotIn(b"(more.md)", payload["docs/guide.md"])

    def test_cannot_approve_unreconciled_fixtures_or_missing_page_targets(self):
        self.verify.side_effect = ValueError("synthetic check failed")
        with self.assertRaisesRegex(ValueError, "synthetic check"):
            demo._payload(refresh=True)
        self.assertFalse(self.manifest.exists())
        self.verify.side_effect = None
        (self.root / "examples/index.html").write_bytes(
            b'<a href="../docs/absent.md">Missing</a>'
        )
        with self.assertRaisesRegex(ValueError, "Missing offline target"):
            demo._payload(refresh=True)
        self.assertFalse(self.manifest.exists())
