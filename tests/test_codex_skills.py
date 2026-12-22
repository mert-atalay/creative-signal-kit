"""Exercise the Codex pointer generator without changing this checkout."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless

SCRIPT = Path("tools/codex_skills.py")
ROOT = Path(__file__).resolve().parents[1]


class CodexSkills(TestCase):
    def setUp(self):
        temp = TemporaryDirectory(prefix="kit with spaces ")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        (self.root / "tools").mkdir()
        shutil.copyfile(ROOT / SCRIPT, self.root / SCRIPT)
        (self.root / "AGENTS.md").write_text("Kit instructions", encoding="utf-8")
        self.output = self.root / ".agents/skills"
        self.start = self.output / "csk-start/SKILL.md"
        self.source("start")

    def source(self, name, description="Start a review."):
        path = self.root / "skills" / name / "SKILL.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            f"---\nname: {name}\ndescription: {description}\n---\n\nPrivate fixture body.",
            encoding="utf-8",
        )
        return path

    def invoke(self, *args, status=0):
        result = subprocess.run(
            [sys.executable, "-I", "-S", str(SCRIPT), *args],
            cwd=self.root,
            capture_output=True,
            text=True,
        )
        self.assertEqual(result.returncode, status, result.stderr + result.stdout)
        self.assertNotIn("Traceback", result.stderr)
        return result

    def test_entries_forward_without_copying_bodies(self):
        names = ["start", "learn", "preflight", "compare", "creative-critique"]
        description = 'Review "proof" with café owners.'
        for name in names:
            self.source(name, description)
        self.assertIn("Needs refresh", self.invoke("--check", status=1).stdout)
        self.assertFalse(self.output.exists())
        self.assertIn("Updated 5", self.invoke().stdout)
        self.invoke("--check")
        for name in names:
            path = self.output / f"csk-{name}/SKILL.md"
            self.assertFalse(path.is_symlink())
            text = path.read_text(encoding="utf-8")
            self.assertTrue(text.startswith(f"---\nname: csk-{name}\ndescription: "))
            field = text.splitlines()[2].removeprefix("description: ")
            self.assertEqual(json.loads(field), description)
            self.assertNotIn("Private fixture body", text)
            for link in ("AGENTS.md", f"skills/{name}/SKILL.md"):
                self.assertIn(f"](../../../{link})", text)
                self.assertTrue(
                    (path.parent / "../../.." / link).samefile(self.root / link)
                )

    def test_refresh_only_when_metadata_changes(self):
        self.invoke()
        before = self.start.stat().st_mtime_ns
        self.assertIn("Updated 0", self.invoke().stdout)
        self.assertEqual(self.start.stat().st_mtime_ns, before)
        self.source("start", "New description.")
        self.invoke("--check", status=1)
        self.assertEqual(self.start.stat().st_mtime_ns, before)
        self.assertIn("Updated 1", self.invoke().stdout)
        self.assertIn("New description.", self.start.read_text(encoding="utf-8"))
        self.invoke("--check")

    def test_windows_line_endings_preserve_digest_and_edit_guard(self):
        source = self.source("start")
        source.write_text(
            source.read_text(encoding="utf-8"), encoding="utf-8", newline="\r\n"
        )
        self.invoke()
        checked_out = self.start.read_bytes().replace(b"\n", b"\r\n")
        self.start.write_bytes(checked_out)
        self.invoke("--check")
        self.assertIn("Updated 0", self.invoke().stdout)
        self.assertEqual(self.start.read_bytes(), checked_out)
        self.source("start", "Revised description.")
        self.invoke("--check", status=1)
        self.assertIn("Updated 1", self.invoke().stdout)
        self.invoke("--check")
        edited = checked_out.replace(b"Start a review.", b"Local edit.")
        self.start.write_bytes(edited)
        self.assertIn("Refusing to overwrite", self.invoke(status=1).stderr)
        self.assertEqual(self.start.read_bytes(), edited)

    def test_removed_skill_leaves_a_visible_conflict_without_deleting_files(self):
        self.invoke()
        original = self.start.read_bytes()
        (self.root / "skills/start/SKILL.md").unlink()
        self.source("compare")
        for flags in (["--check"], []):
            self.assertIn("No canonical skill", self.invoke(*flags, status=1).stderr)
            self.assertEqual(self.start.read_bytes(), original)
            self.assertFalse((self.output / "csk-compare").exists())

    def test_conflicts_abort_before_any_writes(self):
        self.invoke()
        original = self.start.read_bytes()
        self.source("compare")
        for data in (b"User file", original.replace(b"Start a review.", b"My edits.")):
            self.start.write_bytes(data)
            self.assertIn("Refusing to overwrite", self.invoke(status=1).stderr)
            self.assertEqual(self.start.read_bytes(), data)
            self.assertFalse((self.output / "csk-compare").exists())

    def test_invalid_headers_are_rejected(self):
        source = self.source("start")
        for fields in (
            "name: ../bad\ndescription: X",
            "name: other\ndescription: Y",
            "name: start\ndescription:  ",
            "name: start\ndescription: X\nkey: Y",
        ):
            source.write_text(f"---\n{fields}\n---\n", encoding="utf-8")
            self.assertIn("Invalid skill", self.invoke(status=1).stderr)
            self.assertFalse(self.output.exists())

    def test_links_are_rejected_at_each_level(self):
        outside = self.root / "elsewhere"
        outside.mkdir()
        for path in (
            self.output.parent,
            self.output,
            self.start.parent,
            self.start,
            self.root / "skills/linked-skill",
        ):
            path.parent.mkdir(parents=True, exist_ok=True)
            try:
                path.symlink_to(outside, target_is_directory=True)
            except OSError:
                self.skipTest("Directory symlinks are unavailable")
            self.assertIn("Refusing linked path", self.invoke(status=1).stderr)
            self.assertEqual(list(outside.iterdir()), [])
            path.unlink()

    @skipUnless(os.name == "nt", "Windows directory junction")
    def test_windows_junction(self):
        outside = self.root / "elsewhere"
        outside.mkdir()
        subprocess.run(
            ["cmd.exe", "/d", "/c", "mklink", "/J", ".agents", "elsewhere"],
            cwd=self.root,
            check=True,
            capture_output=True,
        )
        self.assertIn("Refusing linked path", self.invoke(status=1).stderr)
        self.assertEqual(list(outside.iterdir()), [])
