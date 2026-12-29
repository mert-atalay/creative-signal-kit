"""Run the complete unittest discovery in balanced, isolated worker processes."""

import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor


def flatten(group):
    for test in group:
        if isinstance(test, unittest.TestSuite):
            yield from flatten(test)
        else:
            yield test


def discover():
    loader = unittest.TestLoader()
    tests = list(flatten(loader.discover("tests")))
    if loader.errors or not tests:
        raise RuntimeError("\n".join(loader.errors) or "No tests found")
    names = [t.id() for t in tests]
    if len(set(names)) != len(names):
        raise RuntimeError("Duplicate test IDs in discovery")
    return tests


def split(tests, workers):
    modules = defaultdict(list)
    for t in tests:
        # Keep each class together. Large suites contain a few very expensive
        # classes, so assign larger groups before filling shorter lanes.
        modules[(type(t).__module__, type(t).__qualname__)].append(t.id())
    lanes = [[] for _ in range(workers)]
    for module in sorted(modules, key=lambda k: (-len(modules[k]), k)):
        min(lanes, key=len).extend(modules[module])
    return [part for part in lanes if part]


def run(part):
    with tempfile.TemporaryDirectory() as tmp:
        log = Path(tmp) / "output.txt"
        env = dict(os.environ, TMPDIR=tmp, TEMP=tmp, TMP=tmp, PYTHONUTF8="1")
        with log.open("wb") as file:
            process = subprocess.run(
                [sys.executable, __file__, "--worker"],
                input="\n".join(part).encode(),
                env=env,
                stdout=file,
                stderr=subprocess.STDOUT,
            )
        return process.returncode, log.read_text(encoding="utf8", errors="replace")


def main():
    sys.path.insert(0, str(Path.cwd()))
    tests = discover()
    if sys.argv[1:] == ["--worker"]:
        requested = set(sys.stdin.read().splitlines())
        chosen = [t for t in tests if t.id() in requested]
        if len(chosen) != len(requested) or not chosen:
            raise RuntimeError("Discovery changed between workers")
        result = unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite(chosen))
        return int(not result.wasSuccessful() or result.testsRun != len(requested))
    parts = split(tests, min(os.cpu_count() or 1, 4))
    assigned = [x for part in parts for x in part]
    if sorted(assigned) != sorted(t.id() for t in tests):
        raise RuntimeError("Not all tests were assigned exactly once")
    print(f"Running {len(tests)} tests with {len(parts)} workers.", flush=True)
    with ThreadPoolExecutor(max_workers=len(parts)) as pool:
        results = list(pool.map(run, parts))
    for code, text in results:
        print(text)
    return int(any(code for code, _ in results))


if __name__ == "__main__":
    sys.exit(main())
