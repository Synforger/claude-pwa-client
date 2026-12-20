"""The import graph that picks the tests of a change (`scripts/ci/python_imports.py`) follows every way a file reaches another.

A file is reached by an import of it, of a module below its package (which runs the package first), by a relative
import, and by the dotted name of a module written as a string (`monkeypatch.setattr("backend.a.b.f", ...)`). What is
written in a function body is kept apart, and followed only from the changed file itself.
"""
from __future__ import annotations

from scripts.ci.python_imports import Imports, build_graph, importers_of, module_name


def test_a_file_is_named_by_the_module_it_is_imported_as():
    assert module_name("backend/a/b.py") == "backend.a.b"
    assert module_name("backend/a/__init__.py") == "backend.a"


def test_an_import_reaches_the_module_and_the_packages_above_it():
    graph = build_graph({
        "backend/__init__.py": "",
        "backend/a/__init__.py": "",
        "backend/a/b.py": "",
        "backend/user.py": "import backend.a.b\n",
    })
    assert graph["backend/user.py"].at_import == {"backend/a/b.py", "backend/a/__init__.py", "backend/__init__.py"}


def test_a_from_import_reaches_a_module_named_after_the_import_and_a_relative_import_resolves_from_the_package():
    graph = build_graph({
        "backend/a/__init__.py": "",
        "backend/a/b.py": "",
        "backend/a/c.py": "from . import b\nfrom .b import x\n",
        "backend/d.py": "from backend.a import b\n",
    })
    assert "backend/a/b.py" in graph["backend/a/c.py"].at_import
    assert "backend/a/b.py" in graph["backend/d.py"].at_import


def test_a_module_named_in_a_string_is_an_import():
    graph = build_graph({
        "backend/a/b.py": "",
        "backend/user.py": 'def late():\n    return "backend.a.b"\n',
    })
    assert graph["backend/user.py"].in_functions == {"backend/a/b.py"}


def test_a_name_in_the_body_of_a_test_or_a_fixture_counts_as_an_import_since_pytest_calls_them():
    graph = build_graph({
        "backend/changed.py": "",
        "backend/near.py": "import backend.changed\n",
        "backend/tests/test_near.py": 'def test(monkeypatch):\n    monkeypatch.setattr("backend.near.f", None)\n',
        "backend/tests/helper.py": "def make():\n    import backend.near\n",
    })
    assert graph["backend/tests/test_near.py"].at_import == {"backend/near.py"}
    assert importers_of(graph, ["backend/changed.py"]) == {
        "backend/near.py", "backend/tests/test_near.py", "backend/tests/helper.py"}


def test_a_module_named_in_a_string_outside_a_function_is_an_import_that_runs_when_the_file_is_imported():
    graph = build_graph({"backend/a/b.py": "", "backend/user.py": 'TARGETS = ["backend.a.b"]\n'})
    assert graph["backend/user.py"].at_import == {"backend/a/b.py"}


def test_a_file_that_does_not_parse_imports_nothing_and_is_not_an_error():
    assert build_graph({"backend/broken.py": "def (:\n", "backend/a.py": ""})["backend/broken.py"] == Imports(frozenset(), frozenset())


def test_importers_are_found_however_many_files_apart_and_a_cycle_ends():
    graph = build_graph({
        "backend/a.py": "import backend.b\n",
        "backend/b.py": "import backend.c\n",
        "backend/c.py": "import backend.a\n",
        "backend/d.py": "",
    })
    assert importers_of(graph, ["backend/c.py"]) == {"backend/a.py", "backend/b.py"}
    assert importers_of(graph, ["backend/d.py"]) == set()


def test_a_name_written_in_a_function_body_is_kept_apart_from_the_ones_that_run_when_the_file_is_imported():
    graph = build_graph({
        "backend/a.py": "",
        "backend/b.py": "",
        "backend/c.py": "",
        "backend/user.py": (
            "import backend.a\n"
            "def late():\n    import backend.b\n    return 'backend.c'\n"
            "class Holder:\n    def method(self):\n        from backend import b\n"
        ),
    })
    assert graph["backend/user.py"].at_import == {"backend/a.py"}
    assert graph["backend/user.py"].in_functions == {"backend/b.py", "backend/c.py"}


def test_what_a_default_value_or_a_decorator_spells_runs_when_the_file_is_imported():
    graph = build_graph({
        "backend/a.py": "",
        "backend/b.py": "",
        "backend/user.py": "@registry('backend.a')\ndef f(path='backend.b'):\n    pass\n",
    })
    assert graph["backend/user.py"].at_import == {"backend/a.py", "backend/b.py"}
    assert graph["backend/user.py"].in_functions == frozenset()


def test_a_file_that_imports_the_changed_one_in_a_function_is_reached_with_the_files_that_import_that_file_at_the_top():
    graph = build_graph({
        "backend/changed.py": "",
        "backend/late.py": "def f():\n    import backend.changed\n",
        "backend/above_late.py": "import backend.late\n",
        "backend/early.py": "import backend.changed\n",
        "backend/above_early.py": "import backend.early\n",
        "backend/unrelated.py": "def f():\n    import backend.above_late\n",
    })
    assert importers_of(graph, ["backend/changed.py"]) == {
        "backend/late.py", "backend/above_late.py", "backend/early.py", "backend/above_early.py"}


def test_a_function_import_further_along_the_chain_does_not_carry_it_on_but_one_at_the_top_does():
    graph = build_graph({
        "backend/changed.py": "",
        "backend/near.py": "import backend.changed\n",
        "backend/far_late.py": "def f():\n    import backend.near\n",
        "backend/far_early.py": "import backend.near\n",
        "backend/beyond.py": "import backend.far_early\n",
        "backend/beyond_late.py": "import backend.far_late\n",
    })
    assert importers_of(graph, ["backend/changed.py"]) == {"backend/near.py", "backend/far_early.py", "backend/beyond.py"}
