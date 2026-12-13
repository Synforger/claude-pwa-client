"""The tests a change needs (`scripts/ci/related_tests.py`): the ones that reach it, and every test when it is shared.

A repository of one module `backend/a.py`, imported by `backend/b.py`, which `backend/tests/x/test_b.py` tests, beside
a test that is tied to a path by a row and one that spells a path, and the two patrol tests that look over the tree.
"""
from __future__ import annotations

import pytest

from scripts.ci import related_tests
from scripts.ci.python_imports import build_graph

BACKEND_TESTS = frozenset({
    "backend/tests/x/test_b.py", "backend/tests/x/test_row.py", "backend/tests/x/test_spells.py",
    "backend/tests/observability/test_patrol.py", "backend/tests/architecture/test_layers.py",
})
FRONTEND_TESTS = frozenset({"frontend/tests/chat/send.test.jsx"})


def facts() -> related_tests.Facts:
    sources = {
        "backend/a.py": "", "backend/b.py": "import backend.a\n",
        "backend/tests/x/test_b.py": "import backend.b\n", "backend/tests/x/test_row.py": "", "backend/tests/x/test_spells.py": "",
        "backend/tests/observability/test_patrol.py": "", "backend/tests/architecture/test_layers.py": "",
    }
    return related_tests.Facts(
        backend_tests=BACKEND_TESTS, frontend_tests=FRONTEND_TESTS,
        contract_rows=(("backend/tied.py", "backend/tests/x/test_row.py"),),
        import_graph=build_graph(sources),
        test_texts={"backend/tests/x/test_spells.py": "reads bin/tabs and shell/ios/App", "frontend/tests/chat/send.test.jsx": ""},
        shares_everything=lambda path: path in {"Taskfile.yml", "uv.lock"},
        needs_no_test=lambda path: path.endswith(".md"),
    )


def test_a_change_runs_the_tests_that_import_it_however_far_and_the_patrol_tests():
    plan = related_tests.choose(("backend/a.py",), facts())
    assert set(plan.backend_files) == {"backend/tests/x/test_b.py", *(t for t in BACKEND_TESTS if "patrol" in t or "layers" in t)}
    assert not plan.backend_all and not plan.frontend_all and not plan.vscode


def test_a_row_of_the_table_ties_a_path_to_its_test():
    assert "backend/tests/x/test_row.py" in related_tests.choose(("backend/tied.py",), facts()).backend_files


def test_a_path_that_is_no_python_runs_the_tests_that_spell_it_or_one_of_its_folders():
    assert "backend/tests/x/test_spells.py" in related_tests.choose(("bin/tabs",), facts()).backend_files
    assert "backend/tests/x/test_spells.py" in related_tests.choose(("shell/ios/App/Info.plist",), facts()).backend_files


def test_a_path_no_test_names_runs_nothing_and_says_so():
    plan = related_tests.choose(("engines/apple-speech/main.swift",), facts())
    assert plan.backend_files == () and plan.frontend_related_to == () and "no test names" in plan.notes[0]


@pytest.mark.parametrize("path", ["Taskfile.yml", "uv.lock", "backend/tests/conftest.py"])
def test_a_shared_path_runs_every_test(path):
    plan = related_tests.choose(("backend/a.py", path), facts())
    assert plan.backend_all and plan.frontend_all and plan.vscode


def test_a_document_a_table_and_a_scenario_run_no_test():
    plan = related_tests.choose(("README.md", "backend/tests/contracts.txt", "tests/e2e/scenarios/a.spec.js"), facts())
    assert plan == related_tests.Plan()


def test_a_test_file_runs_itself_and_a_frontend_script_runs_what_vitest_finds_related_to_it():
    plan = related_tests.choose(("backend/tests/x/test_row.py", "frontend/src/features/chat/send.js",
                                 "frontend/tests/chat/send.test.jsx"), facts())
    assert "backend/tests/x/test_row.py" in plan.backend_files
    assert plan.frontend_related_to == ("src/features/chat/send.js", "tests/chat/send.test.jsx")


def test_a_frontend_file_vitest_does_not_read_runs_every_frontend_test_and_a_vscode_file_the_extension():
    plan = related_tests.choose(("frontend/index.html", "vscode/src/extension.ts"), facts())
    assert plan.frontend_all and plan.vscode and not plan.backend_all
