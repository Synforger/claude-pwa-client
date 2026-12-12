"""`tabs` starts on a bare python3, one that holds the standard library only: every agent's tab runs it through
`bin/tabs`, which falls back to python3 when the client's environment is missing. Only `tabs ide` reads the
backend's dependencies, and only when it is typed. The test runs the command in a child python whose imports outside
the standard library and `backend` are refused, as on a machine where python3 lacks them."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]

#: Run in the child python: refuse every top-level import outside the standard library and the repo's `backend`,
#: then start `tabs` with the words given after the code
BARE_START = f"""
import sys
from importlib.abc import MetaPathFinder

class StandardLibraryOnly(MetaPathFinder):
    def find_spec(self, name, path=None, target=None):
        top = name.partition(".")[0]
        if top in sys.stdlib_module_names or top == "backend":
            return None
        raise ModuleNotFoundError(f"No module named {{name!r}} (bare python)", name=name)

sys.meta_path.insert(0, StandardLibraryOnly())
sys.path.insert(0, {str(REPO)!r})
import backend.cli.tabs as tabs
sys.exit(tabs.main(sys.argv[1:]))
"""


def run_bare(*words: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-I", "-c", BARE_START, *words], capture_output=True, text=True,
                          timeout=60, cwd=REPO)


def test_tabs_starts_and_prints_its_use_on_a_python_without_the_backends_dependencies():
    done = run_bare()
    assert "ModuleNotFoundError" not in done.stderr, done.stderr
    assert "tabs    list" in done.stdout + done.stderr


def test_the_guard_refuses_a_dependency_so_the_test_would_see_one_on_the_way():
    probe = BARE_START.replace("import backend.cli.tabs as tabs\nsys.exit(tabs.main(sys.argv[1:]))", "import pydantic")
    done = subprocess.run([sys.executable, "-I", "-c", probe], capture_output=True, text=True, timeout=60, cwd=REPO)
    assert done.returncode != 0 and "bare python" in done.stderr


def test_tabs_ide_alone_reads_the_dependencies_and_only_when_it_is_typed():
    done = run_bare("ide")
    assert "bare python" in done.stderr
