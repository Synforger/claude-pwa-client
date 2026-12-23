"""The tests a change needs (`scripts/ci/related_tests.py`): the ones that reach it, and every test when it is shared.

A repository of one module `backend/a.py`, imported by `backend/b.py`, which `backend/tests/x/test_b.py` tests, beside
a test that is tied to a path by a row and one that spells a path, and the two patrol tests that look over the tree.
"""
from __future__ import annotations

import subprocess

import pytest

from scripts.ci import related_tests
from scripts.ci.python_imports import build_graph

BACKEND_TESTS = frozenset({
    "backend/tests/x/test_b.py", "backend/tests/x/test_row.py", "backend/tests/x/test_spells.py",
    "backend/tests/observability/test_patrol.py", "backend/tests/architecture/test_layers.py",
})
FRONTEND_TESTS = frozenset({"frontend/tests/chat/send.test.jsx"})


RULES = related_tests.Rules(shares_everything=lambda path: path in {"Taskfile.yml", "uv.lock"},
                            needs_no_test=lambda path: path.endswith(".md"))


def facts(**more_sources: str) -> related_tests.Facts:
    sources = {
        "backend/a.py": "", "backend/b.py": "import backend.a\n",
        "backend/tests/x/test_b.py": "import backend.b\n", "backend/tests/x/test_row.py": "", "backend/tests/x/test_spells.py": "",
        "backend/tests/observability/test_patrol.py": "", "backend/tests/architecture/test_layers.py": "",
        **more_sources,
    }
    return related_tests.Facts(
        backend_tests=BACKEND_TESTS, frontend_tests=FRONTEND_TESTS,
        contract_rows=(("backend/tied.py", "backend/tests/x/test_row.py"),),
        import_graph=build_graph(sources),
        test_texts={"backend/tests/x/test_spells.py": "reads bin/tabs and shell/ios/App", "frontend/tests/chat/send.test.jsx": ""},
    )


def choose(*changes: str) -> related_tests.Plan:
    return related_tests.choose(changes, RULES, facts)


def test_a_change_runs_the_tests_that_import_it_however_far_and_the_patrol_tests():
    plan = choose("backend/a.py")
    assert set(plan.backend_files) == {"backend/tests/x/test_b.py", *(t for t in BACKEND_TESTS if "patrol" in t or "layers" in t)}
    assert not plan.backend_all and not plan.frontend_all and not plan.vscode


def test_a_late_import_of_the_backend_is_followed_one_step_and_a_test_s_own_function_imports_always():
    more = {
        "backend/c.py": "import backend.a\n",
        "backend/late.py": "def f():\n    import backend.a\n",
        "backend/later.py": "def f():\n    import backend.c\n",
        "backend/tests/x/test_late.py": "def test():\n    import backend.a\n",
        "backend/tests/x/test_of_c_late.py": "def test():\n    import backend.c\n",
        "backend/tests/x/test_of_late.py": "import backend.late\n",
        "backend/tests/x/test_of_later.py": "import backend.later\n",
    }
    tests = BACKEND_TESTS | {test for test in more if test.startswith("backend/tests/")}
    plan = related_tests.choose(("backend/a.py",), RULES, lambda: facts(**more)._replace(backend_tests=tests))
    assert {"backend/tests/x/test_late.py", "backend/tests/x/test_of_c_late.py",
            "backend/tests/x/test_of_late.py"} <= set(plan.backend_files)
    assert "backend/tests/x/test_of_later.py" not in plan.backend_files      # backend/later.py reaches c only in a function


def test_a_row_of_the_table_ties_a_path_to_its_test():
    assert "backend/tests/x/test_row.py" in choose("backend/tied.py").backend_files


def test_a_path_that_is_no_python_runs_the_tests_that_spell_it_or_one_of_its_folders():
    assert "backend/tests/x/test_spells.py" in choose("bin/tabs").backend_files
    assert "backend/tests/x/test_spells.py" in choose("shell/ios/App/Info.plist").backend_files


def test_a_path_no_test_names_runs_nothing_and_says_so():
    plan = choose("engines/apple-speech/main.swift")
    assert plan.backend_files == () and plan.frontend_related_to == () and "no test names" in plan.notes[0]


@pytest.mark.parametrize("path", ["Taskfile.yml", "uv.lock", "backend/tests/conftest.py"])
def test_a_shared_path_runs_every_test(path):
    plan = choose("backend/a.py", path)
    assert plan.backend_all and plan.frontend_all and plan.vscode


def test_the_conftest_of_a_folder_runs_the_tests_of_that_folder_and_those_that_import_it():
    more = {"backend/tests/x/conftest.py": "import backend.a\n", "backend/tests/y/test_borrows.py": "from backend.tests.x import conftest\n",
            "backend/tests/y/test_apart.py": "", "backend/tests/xy/test_like_named.py": ""}
    tests = BACKEND_TESTS | {test for test in more if "/test_" in test}
    plan = related_tests.choose(("backend/tests/x/conftest.py",), RULES, lambda: facts(**more)._replace(backend_tests=tests))
    assert set(plan.backend_files) == (BACKEND_TESTS | {"backend/tests/y/test_borrows.py"})
    assert not plan.backend_all and not plan.frontend_all


def test_a_removed_conftest_of_a_folder_still_runs_the_tests_of_that_folder():
    assert set(choose("backend/tests/x/conftest.py").backend_files) == BACKEND_TESTS


def test_a_json_file_of_the_screen_runs_the_related_tests_and_those_that_read_it_from_the_disk():
    texts = {"frontend/tests/i18n/parity.test.js": "path.join(SRC, 'i18n', 'en.json')",
             "frontend/tests/deck/view.test.jsx": "resolve(`../../src/i18n/${name}.json`)",
             "frontend/tests/chat/send.test.jsx": "import { send } from '../../src/chat/send'"}
    plan = related_tests.choose(("frontend/src/i18n/en.json",), RULES,
                                lambda: facts()._replace(frontend_tests=frozenset(texts), test_texts=texts))
    assert plan.frontend_related_to == ("src/i18n/en.json", "tests/deck/view.test.jsx", "tests/i18n/parity.test.js")
    assert not plan.frontend_all and plan.backend_files == ()


WORDS = "frontend/src/i18n/en.json"
WORDS_TESTS = {"frontend/tests/i18n/parity.test.js": "path.join(SRC, 'i18n', 'en.json')",
               "frontend/tests/voice/input.test.js": "expect(reason).toBe(tRaw('voice.mic_stopped'))",
               "frontend/tests/voice/refused.test.js": "refusal(409, 'mic_stopped')",
               "frontend/tests/chat/send.test.jsx": "import { send } from '../../src/chat/send'"}


def test_words_that_only_gained_keys_run_the_tests_that_read_the_file_or_spell_a_gained_key():
    plan = related_tests.choose((WORDS,), RULES, lambda: facts()._replace(
        frontend_tests=frozenset(WORDS_TESTS), test_texts=WORDS_TESTS, gained_keys={WORDS: frozenset({"voice.mic_stopped"})}))
    assert plan.frontend_related_to == ("tests/i18n/parity.test.js", "tests/voice/input.test.js", "tests/voice/refused.test.js")


@pytest.mark.parametrize(("after", "gained"), [
    ({"a": "1", "b": "2", "c": "3"}, frozenset({"c"})),
    ({"b": "2", "a": "1"}, frozenset()),      # only the order differs
    ({"a": "1", "b": "9", "c": "3"}, None),   # a word was changed
    ({"a": "1", "c": "3"}, None),             # a word was removed
])
def test_only_words_that_kept_every_key_count_as_having_gained(after, gained):
    assert related_tests.gained_keys({"a": "1", "b": "2"}, after) == gained


def test_the_gained_keys_are_read_against_the_commit_the_change_starts_from(tmp_path, monkeypatch):
    from scripts.ci import run_tests

    def git(*words: str) -> str:
        return subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@example.com",
                               "-c", "core.hooksPath=/dev/null", *words], check=True, capture_output=True, text=True).stdout.strip()

    folder = tmp_path / related_tests.WORDS_FOLDER
    folder.mkdir(parents=True)
    for name in ("en", "ja", "broken"):
        (folder / f"{name}.json").write_text('{"a": "1"}', encoding="utf-8")
    git("init", "-q")
    git("add", ".")
    git("commit", "-qm", "words")
    base = git("rev-parse", "HEAD")
    (folder / "en.json").write_text('{"a": "1", "b": "2"}', encoding="utf-8")
    (folder / "ja.json").write_text('{"a": "9", "b": "2"}', encoding="utf-8")
    (folder / "broken.json").write_text("{", encoding="utf-8")
    (folder / "new.json").write_text('{"a": "1"}', encoding="utf-8")
    assert run_tests.read_gained_keys(tmp_path, base) == {WORDS: frozenset({"b"})}
    assert run_tests.read_gained_keys(tmp_path, None) == {}
    monkeypatch.setenv("TEST_BASE", base)
    assert run_tests.read_base_commit(tmp_path) == base


def test_a_document_a_table_and_a_scenario_run_no_test():
    plan = choose("README.md", "backend/tests/contracts.txt", "tests/e2e/scenarios/a.spec.js")
    assert plan._replace(changes=()) == related_tests.Plan()
    assert plan.changes == ("README.md", "backend/tests/contracts.txt", "tests/e2e/scenarios/a.spec.js")


def test_a_test_file_runs_itself_and_a_frontend_script_runs_what_vitest_finds_related_to_it():
    plan = choose("backend/tests/x/test_row.py", "frontend/src/features/chat/send.js", "frontend/tests/chat/send.test.jsx")
    assert "backend/tests/x/test_row.py" in plan.backend_files
    assert plan.frontend_related_to == ("src/features/chat/send.js", "tests/chat/send.test.jsx")


def test_a_change_that_needs_no_file_reading_reads_none():
    def refuse() -> related_tests.Facts:
        raise AssertionError("the repository's files were read")

    plan = related_tests.choose(("README.md", "frontend/src/a.js", "vscode/src/b.ts", "Taskfile.yml"), RULES, refuse)
    assert plan.backend_all


def test_a_frontend_file_vitest_does_not_read_runs_every_frontend_test_and_a_vscode_file_the_extension():
    plan = choose("frontend/index.html", "vscode/src/extension.ts")
    assert plan.frontend_all and plan.vscode and not plan.backend_all


def test_a_plan_written_for_the_stages_is_the_plan_they_read(tmp_path):
    from scripts.ci import run_tests

    plan = related_tests.Plan(backend_files=("backend/tests/x/test_b.py",), frontend_related_to=("src/a.js",), vscode=True,
                              notes=("no test names bin/x",))
    run_tests.write_plan(tmp_path, plan)
    assert run_tests.load_plan(tmp_path) == plan
