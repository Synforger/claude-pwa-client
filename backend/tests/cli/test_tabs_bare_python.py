"""`tabs` starts on a bare python3, one that holds the standard library only: every agent's tab runs it through
`bin/tabs`, which falls back to python3 when the client's environment is missing. That holds for `tabs ide` too:
every command in its table is imported on the way. The test runs the command in a child python whose imports outside
the standard library and `backend` are refused, as on a machine where python3 lacks them."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
COMMANDS_FOLDER = REPO / "backend/cli/ide_commands"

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


def test_tabs_ide_prints_every_command_of_its_table_on_a_python_without_the_backends_dependencies():
    from backend.cli import ide

    done = run_bare("ide")
    assert "bare python" not in done.stderr and "ModuleNotFoundError" not in done.stderr, done.stderr
    assert done.returncode == 2
    for word in ide.COMMANDS:
        assert f"tabs ide {word}" in done.stderr, word


def test_every_file_of_the_commands_of_tabs_ide_imports_on_a_python_without_the_backends_dependencies():
    names = sorted(path.stem for path in COMMANDS_FOLDER.glob("*.py") if path.stem != "__init__")
    probe = BARE_START.replace(
        "import backend.cli.tabs as tabs\nsys.exit(tabs.main(sys.argv[1:]))",
        "import importlib\nfor name in sys.argv[1:]:\n    importlib.import_module(f'backend.cli.ide_commands.{name}')")
    done = subprocess.run([sys.executable, "-I", "-c", probe, *names], capture_output=True, text=True, timeout=60,
                          cwd=REPO)
    assert done.returncode == 0, done.stderr


def test_the_hands_wait_as_long_as_the_table_the_commands_read_says():
    from backend.ide import hand_limits
    from backend.ide.hands import HANDS

    assert set(hand_limits.WAIT_SEC_BY_KIND) <= set(HANDS)
    for kind, hand in HANDS.items():
        if hand.flow == "query":
            assert hand.wait_sec == hand_limits.wait_sec_of(kind), kind


def test_the_kinds_the_commands_send_are_kinds_of_a_hand():
    from backend.cli.ide_commands import fill_timeline, find_files, list_breakpoints, open_url, read_debug_state
    from backend.cli.ide_commands import read_notebook, review_scm, tasks
    from backend.ide.hands import HANDS

    kinds = [module.KIND for module in (fill_timeline, find_files, list_breakpoints, open_url, read_debug_state,
                                        read_notebook, review_scm)] + [tasks.LIST_KIND, tasks.RUN_KIND]
    for kind in kinds:
        assert kind in HANDS, kind
