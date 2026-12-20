"""Which tests a change needs: the judgment of the gates' test stage, with no file, git or process touched.

Used by run_tests.py, which reads the repository and hands the facts here. The template's own selection
(.tooling/runners/select_tests.py) works by area, and every path of this repository falls in the backend area
(its table is written from the root), so any change would run all the backend tests. This narrows a change to the
tests that reach it. A changed path is decided in this order:

  1. a path that every test shares (`all` of .tooling/repo/test-select.txt, the lock files, a conftest) runs everything;
  2. a path that needs no test (`docs` of that file, a contract table, the weights of the shards, the end-to-end
     scenarios, which the gates never run) runs nothing;
  3. a test file runs itself;
  4. a Python file of the backend or of scripts/ runs the tests that import it, the tests a row of the backend's
     contract table ties to it, and the tests that spell its path. An import is followed however many files apart,
     except an import written in a function body, which is followed only from the changed file itself: a file that
     imports it that way is selected, but what imports that file is not (a cycle is usually why it is in a function).
     A test file's functions are the exception: pytest calls them, so what they import or patch always counts;
  5. a frontend script, stylesheet or test runs what vitest finds related to it (vitest reads the module graph);
     any other file of frontend/ runs every frontend test;
  6. a file of vscode/ runs the extension's checks;
  7. any other path runs the tests that spell its path or one of its folders, and nothing when no test does.

The tests that look over the whole backend (the patrol folders) join whenever a backend test is selected. A push to the
base branch runs the same selection on what the push changed (`ci_push_select: diff`), so a test this misses is caught by the
run of every test: the night's (nightly.yml, which runs once its file is on the default branch) or one started by
hand (`gh workflow run ci.yml --ref develop`, or TEST_SELECT=all).
"""

from __future__ import annotations

import functools
import posixpath
from collections.abc import Callable, Mapping
from typing import NamedTuple

from scripts.ci.python_imports import importers_of

BACKEND_TESTS_FOLDER = "backend/tests/"
FRONTEND_FOLDER = "frontend/"
VSCODE_FOLDER = "vscode/"
END_TO_END_FOLDER = "tests/e2e/"
CONFTEST = "conftest.py"
# Scripts and styles under these folders of frontend/ are in vitest's module graph; the rest of frontend/ is not.
FRONTEND_GRAPH_FOLDERS = ("frontend/src/", "frontend/tests/", "frontend/testing/")
FRONTEND_GRAPH_SUFFIXES = (".js", ".jsx", ".ts", ".tsx", ".mjs", ".css")
# The backend's tests that read the whole tree instead of one module; a backend change runs them whatever it touches.
PATROL_FOLDERS = ("backend/tests/observability/", "backend/tests/architecture/")
# A folder this deep or deeper is specific enough to say that a test which spells it is about the path.
MENTIONED_FOLDER_DEPTH = 2
# Paths no test reads and the gates check by their own step.
NO_TEST_PATHS = (
    "backend/tests/contracts.txt", "frontend/tests/contracts.txt", "tests/e2e/contracts.txt",
    "vscode/tests/contracts.txt", ".tooling/repo/test-seconds.txt",
)


class Rules(NamedTuple):
    """What the repository declares about paths; cheap to read, so it is read before any change is looked at."""

    shares_everything: Callable[[str], bool]  # the path is one that every test shares
    needs_no_test: Callable[[str], bool]  # the path is one that no test reads (docs)


class Facts(NamedTuple):
    """What the repository's files say; dear to read (every Python file is parsed), so `choose` asks for it only when
    a changed path needs it. Every path is from the repository's root."""

    backend_tests: frozenset[str]
    frontend_tests: frozenset[str]
    contract_rows: tuple[tuple[str, str], ...]  # (guarded thing, test file) of the backend's table
    import_graph: Mapping[str, frozenset[str]]  # Python file (backend, scripts) -> files it imports
    test_texts: Mapping[str, str]  # text of every backend and frontend test file


class Plan(NamedTuple):
    """The tests to run; an empty plan runs none."""

    backend_all: bool = False
    backend_files: tuple[str, ...] = ()
    frontend_all: bool = False
    frontend_related_to: tuple[str, ...] = ()  # paths from frontend/ (sources, tests) whose related tests vitest runs
    vscode: bool = False
    notes: tuple[str, ...] = ()
    changes: tuple[str, ...] = ()  # the paths that differ from the base branch; empty when every test runs on no reading

    def runs_everything(self) -> bool:
        """Whether the plan is the one of a run of everything, which also runs every lint over every file."""
        return self.backend_all and self.frontend_all and self.vscode

    def summary(self) -> str:
        """One line for the log: what each stage runs."""
        backend = "all" if self.backend_all else str(len(self.backend_files))
        frontend = "all" if self.frontend_all else f"related-to-{len(self.frontend_related_to)}"
        return f"test-plan: backend={backend} frontend={frontend} vscode={'yes' if self.vscode else 'no'}"


def everything_plan(note: str, changes: tuple[str, ...] = ()) -> Plan:
    """The plan that runs every test, with the reason."""
    return Plan(backend_all=True, frontend_all=True, vscode=True, notes=(note,), changes=changes)


def _is_under(path: str, folder: str) -> bool:
    return path.startswith(folder)


def _tests_spelling(path: str, facts: Facts, *, folders: bool) -> set[str]:
    """The tests whose text holds the path; with `folders`, also one of its folders at least two deep."""
    needles = [path]
    if folders:
        parent = posixpath.dirname(path)
        while parent and parent.count("/") + 1 >= MENTIONED_FOLDER_DEPTH:
            needles.append(parent)
            parent = posixpath.dirname(parent)
    return {test for test, text in facts.test_texts.items() if any(needle in text for needle in needles)}


def _tests_of_row(path: str, facts: Facts) -> set[str]:
    """The tests the backend's contract table ties to the path, or to a folder that holds it."""
    return {test for guarded, test in facts.contract_rows
            if path == guarded or path.startswith(guarded.rstrip("/") + "/")}


def _tests_reaching(path: str, facts: Facts) -> set[str]:
    """The tests that run the file: those importing it, those the table ties to it, those spelling its path."""
    reaching = {*importers_of(facts.import_graph, [path]), *_tests_of_row(path, facts),
                *_tests_spelling(path, facts, folders=False)}
    return {test for test in reaching if test in facts.backend_tests or test in facts.frontend_tests}


def choose(changes: tuple[str, ...], rules: Rules, read_facts: Callable[[], Facts]) -> Plan:
    """The plan for the changed paths (see the list at the top of this file); `read_facts` is called at most once."""
    facts = functools.cache(read_facts)
    backend: set[str] = set()
    related: set[str] = set()
    frontend_all = vscode = False
    notes: list[str] = []
    for path in changes:
        if path in NO_TEST_PATHS:
            continue
        if rules.shares_everything(path) or posixpath.basename(path) == CONFTEST:
            return everything_plan(f"runs every test: {path}", changes)
        if rules.needs_no_test(path) or _is_under(path, END_TO_END_FOLDER):
            continue
        if _is_under(path, FRONTEND_FOLDER):
            if _is_under(path, FRONTEND_GRAPH_FOLDERS) and path.endswith(FRONTEND_GRAPH_SUFFIXES):
                related.add(path.removeprefix(FRONTEND_FOLDER))
            else:
                frontend_all = True
                notes.append(f"every frontend test: {path}")
        elif _is_under(path, VSCODE_FOLDER):
            vscode = True
        elif path in facts().backend_tests:
            backend.add(path)
        else:
            found = _tests_reaching(path, facts()) if path in facts().import_graph else (
                _tests_spelling(path, facts(), folders=True) | _tests_of_row(path, facts()))
            backend.update(test for test in found if test in facts().backend_tests)
            related.update(test.removeprefix(FRONTEND_FOLDER) for test in found if test in facts().frontend_tests)
            if not found:
                notes.append(f"no test reaches {path}" if path in facts().import_graph else f"no test names {path}")
    if backend:
        backend.update(test for test in facts().backend_tests if test.startswith(PATROL_FOLDERS))
    return Plan(False, tuple(sorted(backend)), frontend_all, tuple(sorted(related)), vscode, tuple(notes), changes)
