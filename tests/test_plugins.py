"""Validate the two plugin entry points and canonical skill tree without a host."""

import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from src.creative_signal import __version__
from src.creative_signal.contracts import ROOT, read

try:
    import yaml
except ImportError:
    if os.environ.get("CSK_REQUIRE_YAML") == "1":
        raise
    yaml = None  # Core-only installs still enforce the strict plain YAML subset below.

NAME = "creative-signal-kit"
MARKET = "creative-signal"
ACTIONS = ("start", "preflight", "compare", "learn")
CORE = (
    "performance-diagnosis",
    "controlled-iteration",
    "brief-synthesis",
    "evidence-selection",
    "evidence-tagging",
)
SKILLS = ROOT / "skills"
POINTERS = ROOT / ".agents/skills"


def header(path):
    # Our canonical files deliberately use exactly two plain-scalar YAML fields.
    source = path.read_text(encoding="utf-8")
    result = re.fullmatch(
        r"---\nname: ([a-z0-9]+(?:-[a-z0-9]+)*)\ndescription: ([^\n]+)\n---\n([\s\S]+)",
        source,
    )
    if not result:
        raise ValueError("Expected a two-field YAML header")
    name, desc, body = result.groups()
    if name != path.parent.name or len(name) > 60 or not body.strip():
        raise ValueError("Invalid name, path or body")
    for value in (name, desc):
        if value.lower() in {"yes", "no", "true", "false", "on", "off", "null"}:
            raise ValueError("Expected a YAML string")
    if (
        not name[0].isalpha()
        or not desc[0].isalpha()
        or not desc.isprintable()
        or desc.strip() != desc
        or len(desc) > 1024
        or any(x in desc for x in ("<", ">", ": ", " #"))
        or desc.endswith(":")
    ):
        raise ValueError("Invalid plain-scalar description")
    if yaml is not None:
        data = yaml.safe_load(source.split("---\n", 2)[1])
        if data != {"name": name, "description": desc}:
            raise ValueError("Different YAML interpretation")
    return name, desc, body


class PluginTests(TestCase):
    def test_manifests_share_identity_version_and_native_skill_root(self):
        portable = read(ROOT / "plugin.json")
        claude = read(ROOT / ".claude-plugin/plugin.json")
        self.assertEqual(
            portable["$schema"],
            "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json",
        )
        self.assertEqual(set(portable), set(claude) | {"$schema", "extensions"})
        self.assertEqual(
            set(claude),
            {"name", "version", "description", "license", "author", "keywords"},
        )
        self.assertEqual({k: portable[k] for k in claude}, claude)
        self.assertEqual(claude["name"], NAME)
        self.assertEqual(claude["license"], "MIT")
        self.assertTrue(claude["description"].strip())
        project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))[
            "project"
        ]
        self.assertEqual(claude["version"], __version__)
        self.assertEqual(claude["version"], project["version"])
        self.assertEqual(project["name"], NAME)
        self.assertRegex(__version__, r"^\d+\.\d+\.\d+$")
        # Both hosts discover skills/*/SKILL.md implicitly. Do not silently
        # register another tree, an untested hook or an MCP process.
        for path in ("mcp.json", ".mcp.json", "hooks/hooks.json"):
            self.assertFalse((ROOT / path).exists(), path)
        self.assertEqual(set(portable["extensions"]), {"com.openai"})
        meta = portable["extensions"]["com.openai"]
        self.assertEqual(set(meta), {"onboardingSkill", "interface"})
        self.assertEqual(meta["onboardingSkill"], "./skills/start/SKILL.md")
        self.assertEqual(header(ROOT / meta["onboardingSkill"])[0], "start")
        self.assertEqual(meta["interface"]["displayName"], "Creative Signal Kit")
        self.assertTrue(all(p.strip() for p in meta["interface"]["defaultPrompt"]))

    def test_marketplaces_resolve_to_the_same_installable_kit(self):
        for path in (
            ".claude-plugin/marketplace.json",
            ".agents/plugins/marketplace.json",
        ):
            with self.subTest(path=path):
                catalog = read(ROOT / path)
                self.assertEqual(catalog["name"], MARKET)
                (entry,) = catalog["plugins"]
                self.assertEqual(entry["name"], NAME)
                if path.startswith(".claude"):
                    source = entry["source"]
                    self.assertEqual(
                        catalog["owner"], read(ROOT / "plugin.json")["author"]
                    )
                    self.assertEqual(
                        entry["description"], read(ROOT / "plugin.json")["description"]
                    )
                    self.assertEqual(set(entry), {"source", "description", "name"})
                else:
                    self.assertEqual(entry["source"]["source"], "local")
                    self.assertEqual(
                        entry["policy"],
                        {"installation": "AVAILABLE", "authentication": "ON_USE"},
                    )
                    self.assertEqual(entry["category"], "Productivity")
                    source = entry["source"]["path"]
                self.assertEqual(source, "./")
                self.assertEqual((ROOT / source / "skills").resolve(), SKILLS.resolve())
                self.assertTrue((ROOT / source / "kit.py").is_file())

    def test_shared_instructions_and_documented_commands(self):
        self.assertEqual(
            (ROOT / "CLAUDE.md").read_text(encoding="utf-8").strip(), "@AGENTS.md"
        )
        router = (ROOT / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("docs/assistant-guide.md", router)
        rules = (ROOT / "docs/assistant-guide.md").read_text(encoding="utf-8")
        self.assertIn("Main Quest", rules)
        guide = (ROOT / "docs/agent-quickstart.md").read_text(encoding="utf-8")
        catalog = (SKILLS / "README.md").read_text(encoding="utf-8")
        for name in ACTIONS:
            _, _, body = header(SKILLS / name / "SKILL.md")
            self.assertIn("../../docs/assistant-guide.md", body)
            self.assertIn("../../docs/agent-quickstart.md", body)
            self.assertIn(f"../skills/{name}/SKILL.md", rules)
            for text in (catalog, guide):
                self.assertIn(f"/{NAME}:{name}", text)
                self.assertIn(f"${NAME}:{name}", text)
                self.assertIn(f"$csk-{name}", text)
        self.assertIn("claude plugin marketplace add ./\n", guide)
        self.assertIn("codex plugin marketplace add .\n", guide)
        self.assertIn(f"/plugin install {NAME}@{MARKET}", guide)
        self.assertIn(f"codex plugin add {NAME}@{MARKET}", guide)

    def test_setup_asks_what_people_want_and_have_before_it_creates_anything(self):
        start = header(SKILLS / "start/SKILL.md")[2]
        interview = header(SKILLS / "brand-onboarding/SKILL.md")[2]
        for body in (start, interview):
            with self.subTest(body[:40]):
                self.assertIn("new ad, or comparing ads you’ve already run?", body)
                self.assertRegex(
                    body, r"Never (ask for|request) credentials, account IDs"
                )
                self.assertIn("`start_with`", body)
                self.assertRegex(body, r"wait for a (clear )?yes")
        # Many ads from Meta take one command and no interview.
        self.assertIn("load-ads", start)
        self.assertIn("never open, print or copy the token file", start)
        self.assertIn("../../docs/import-wizard.md", start)
        self.assertIn("../../docs/meta.md", start)
        self.assertIn("three to five customer questions", interview)
        self.assertRegex(interview, r"only one (question|item)")

    def test_menu_groups_each_canonical_skill_once(self):
        index = (SKILLS / "README.md").read_text(encoding="utf-8")
        guide = (ROOT / "docs/agent-quickstart.md").read_text(encoding="utf-8")
        sections = dict(
            re.findall(r"^## (.+?)\n([\s\S]*?)(?=^## |\Z)", index, re.MULTILINE)
        )

        def links(text):
            return re.findall(r"\]\(([a-z0-9-]+)/SKILL\.md\)", text)

        self.assertCountEqual(links(sections["Five core skills"]), CORE)
        self.assertCountEqual(links(sections["Main Quest"]), ACTIONS)
        self.assertEqual(len(links(sections["Extended skills"])), 13)
        self.assertCountEqual(
            links(index), [p.parent.name for p in SKILLS.glob("*/SKILL.md")]
        )
        for name in CORE:
            self.assertIn(f"(../skills/{name}/SKILL.md)", guide)

    def test_all_discovered_skills_and_local_references(self):
        dirs = sorted(p for p in SKILLS.iterdir() if p.is_dir())
        self.assertEqual(len(dirs), len(ACTIONS) + len(CORE) + 13)
        self.assertEqual(set(SKILLS.rglob("SKILL.md")), {d / "SKILL.md" for d in dirs})
        names = set()
        for d in dirs:
            with self.subTest(folder=d.name):
                path = d / "SKILL.md"
                self.assertFalse(d.is_symlink() or path.is_symlink())
                name, _, body = header(path)
                self.assertNotIn(name, names)
                names.add(name)
                for match in re.findall(r"\]\(([^)\s]+)\)", body):
                    if match.startswith(("https://", "#")):
                        continue
                    target = (d / match.split("#")[0]).resolve()
                    self.assertTrue(
                        target.is_relative_to(ROOT.resolve()) and target.exists(), match
                    )

    def test_reject_broken_yaml_and_missing_body(self):
        with TemporaryDirectory() as directory:
            folder = Path(directory) / "example"
            folder.mkdir()
            path = folder / "SKILL.md"
            for bad in (
                "name: wrong\ndescription: Check this",
                "name: example\ndescription: true",
                "name: example\ndescription: Review: bad",
                "name: example\nname: example\ndescription: Test",
                "name: example\ndescription: " + "x" * 1025,
            ):
                path.write_text(f"---\n{bad}\n---\n# Body", encoding="utf-8")
                with self.assertRaises(ValueError):
                    header(path)
            path.write_text(
                "---\nname: example\ndescription: Check this\n---\n ", encoding="utf-8"
            )
            with self.assertRaises(ValueError):
                header(path)

    def test_checked_in_pointers_match_a_clean_cross_platform_build(self):
        with TemporaryDirectory(prefix="Plugin test space ") as tmp:
            root = Path(tmp)
            shutil.copytree(SKILLS, root / "skills")
            shutil.copy(ROOT / "AGENTS.md", root)
            script = root / "tools/codex_skills.py"
            script.parent.mkdir()
            shutil.copy(ROOT / "tools/codex_skills.py", script)
            for flags in ([], ["--check"]):
                subprocess.run(
                    [sys.executable, "-I", "-S", str(script), *flags],
                    cwd=root.parent,
                    check=True,
                    capture_output=True,
                )
            expected = {f"csk-{d.parent.name}" for d in SKILLS.glob("*/SKILL.md")}
            self.assertEqual(
                set(POINTERS.rglob("SKILL.md")),
                {POINTERS / name / "SKILL.md" for name in expected},
            )
            for shortcut in sorted(POINTERS.glob("*/SKILL.md")):
                self.assertFalse(shortcut.is_symlink() or shortcut.parent.is_symlink())
                name = shortcut.parent.name.removeprefix("csk-")
                _, description, _ = header(SKILLS / name / "SKILL.md")
                text = shortcut.read_text(encoding="utf-8")
                rebuilt = root / shortcut.relative_to(ROOT)
                self.assertEqual(text, rebuilt.read_text(encoding="utf-8"), name)
                self.assertIn(f"name: csk-{name}\n", text)
                self.assertEqual(
                    json.loads(text.splitlines()[2].split(": ", 1)[1]), description
                )
                self.assertIn(f"](../../../skills/{name}/SKILL.md)", text)
                if yaml is not None:
                    fields = yaml.safe_load(text.split("---\n", 2)[1])
                    self.assertEqual(
                        fields, {"name": "csk-" + name, "description": description}
                    )
