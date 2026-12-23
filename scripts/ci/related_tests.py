"""Which tests a change needs: the judgment of the gates' test stage, with no file, git or process touched.

Used by run_tests.py, which reads the repository and hands the facts here. The template's own selection
(.tooling/runners/select_tests.py) works by area, and every path of this repository falls in the backend area
(its table is written from the root), so any change would run all the backend tests. This narrows a change to the
tests that reach it. A changed path is decided in this order:

  1. a path that every test shares (`all` of .tooling/repo/test-select.txt, the lock files, the conftest of all the
     backend's tests) runs everything;
  2. a path that needs no test (`docs` of that file, a contract table, the weights of the shards, the end-to-end
     scenarios, which the gates never run) runs nothing;
  3. a test file runs itself, and the conftest of a folder of the backend's tests runs the tests of that folder, the
     only ones pytest gives it to, and the tests that import it;
  4. a Python file of the backend or of scripts/ runs the tests that import it, the tests a row of the backend's
     contract table ties to it, and the tests that spell its path. An import is followed however many files apart,
     except an import written in a function body, which is followed only from the changed file itself: a file that
     imports it that way is selected, but what imports that file is not (a cycle is usually why it is in a function).
     A test file's functions are the exception: pytest calls them, so what they import or patch always counts;
  5. a frontend script, stylesheet, test or JSON file runs what vitest finds related to it (vitest reads the module
     graph); a JSON file also runs the tests that spell its name or its folder's, which may read it from the disk;
     a file of the screen's words that only gained keys runs those and the tests that spell a gained key, but not what
     vitest finds, which is every test of a component that shows a word: the words those look up are as they were;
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
FRONTEND_GRAPH_SUFFIXES = (".js", ".jsx", ".ts", ".tsx", ".mjs", ".css", ".json")
# A file of this kind is also read from the disk by tests (the two languages compared, say), which no module graph shows.
READ_FROM_DISK_SUFFIX = ".json"
# The screen's words, one file for each language: a flat object that the screen reads one key at a time.
WORDS_FOLDER = "frontend/src/i18n/"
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
    gained_keys: Mapping[str, frozenset[str]] = {}  # file of the words that only gained keys -> those keys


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


def _is_folder_conftest(path: str) -> bool:
    """Whether the path is the conftest of one folder of the backend's tests, not the one all of them share."""
    return (posixpath.basename(path) == CONFTEST and _is_under(path, BACKEND_TESTS_FOLDER)
            and path != BACKEND_TESTS_FOLDER + CONFTEST)


def _tests_under_conftest(path: str, facts: Facts) -> set[str]:
    """The tests a folder's conftest acts on: those of its folder, and those elsewhere that import it."""
    folder = posixpath.dirname(path) + "/"
    importing = _tests_reaching(path, facts) if path in facts.import_graph else set()
    return {test for test in facts.backend_tests if _is_under(test, folder)} | importing


def _frontend_tests_naming(path: str, facts: Facts) -> set[str]:
    """The frontend tests whose text holds the file's name, or the name of its folder as part of a path."""
    names = (posixpath.basename(path), posixpath.basename(posixpath.dirname(path)) + "/")
    return {test for test in facts.frontend_tests if any(name in facts.test_texts.get(test, "") for name in names)}


def gained_keys(before: Mapping[str, object], after: Mapping[str, object]) -> frozenset[str] | None:
    """The keys `after` has and `before` has not; None when a key of `before` is gone or holds something else."""
    if any(key not in after or after[key] != value for key, value in before.items()):
        return None
    return frozenset(after.keys() - before.keys())


def _frontend_tests_spelling_a_key(keys: frozenset[str], facts: Facts) -> set[str]:
    """The frontend tests whose text holds one of the keys, or the key without its first part, which code may put there."""
    needles = {needle for key in keys for needle in (key, key.partition(".")[2]) if needle}
    return {test for test in facts.frontend_tests if any(needle in facts.test_texts.get(test, "") for needle in needles)}


def _related_to_json(path: str, facts: Facts) -> set[str]:
    """What vitest is asked about for a changed JSON file of the screen, as paths from the repository's root."""
    keys = facts.gained_keys.get(path)
    asked = {path} if keys is None else _frontend_tests_spelling_a_key(keys, facts)
    return asked | _frontend_tests_naming(path, facts)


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
        folder_conftest = _is_folder_conftest(path)
        if rules.shares_everything(path) or (posixpath.basename(path) == CONFTEST and not folder_conftest):
            return everything_plan(f"runs every test: {path}", changes)
        if rules.needs_no_test(path) or _is_under(path, END_TO_END_FOLDER):
            continue
        if _is_under(path, FRONTEND_FOLDER):
            if _is_under(path, FRONTEND_GRAPH_FOLDERS) and path.endswith(FRONTEND_GRAPH_SUFFIXES):
                asked = _related_to_json(path, facts()) if path.endswith(READ_FROM_DISK_SUFFIX) else {path}
                related.update(name.removeprefix(FRONTEND_FOLDER) for name in asked)
            else:
                frontend_all = True
                notes.append(f"every frontend test: {path}")
        elif _is_under(path, VSCODE_FOLDER):
            vscode = True
        elif folder_conftest:
            backend.update(_tests_under_conftest(path, facts()))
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
