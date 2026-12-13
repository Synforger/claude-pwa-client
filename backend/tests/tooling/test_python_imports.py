"""The import graph that picks the tests of a change (`scripts/ci/python_imports.py`) follows every way a file reaches another.

A file is reached by an import of it, of a module below its package (which runs the package first), by a relative
import, and by the dotted name of a module written as a string (`monkeypatch.setattr("backend.a.b.f", ...)`).
"""
from __future__ import annotations

from scripts.ci.python_imports import build_graph, importers_of, module_name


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
    assert graph["backend/user.py"] == {"backend/a/b.py", "backend/a/__init__.py", "backend/__init__.py"}


def test_a_from_import_reaches_a_module_named_after_the_import_and_a_relative_import_resolves_from_the_package():
    graph = build_graph({
        "backend/a/__init__.py": "",
        "backend/a/b.py": "",
        "backend/a/c.py": "from . import b\nfrom .b import x\n",
        "backend/d.py": "from backend.a import b\n",
    })
    assert "backend/a/b.py" in graph["backend/a/c.py"]
    assert "backend/a/b.py" in graph["backend/d.py"]


def test_a_module_named_in_a_string_is_an_import():
    graph = build_graph({
        "backend/a/b.py": "",
        "backend/tests/test_b.py": 'def test(monkeypatch):\n    monkeypatch.setattr("backend.a.b.f", None)\n',
    })
    assert graph["backend/tests/test_b.py"] == {"backend/a/b.py"}


def test_a_file_that_does_not_parse_imports_nothing_and_is_not_an_error():
    assert build_graph({"backend/broken.py": "def (:\n", "backend/a.py": ""})["backend/broken.py"] == frozenset()


def test_importers_are_found_however_many_files_apart_and_a_cycle_ends():
    graph = build_graph({
        "backend/a.py": "import backend.b\n",
        "backend/b.py": "import backend.c\n",
        "backend/c.py": "import backend.a\n",
        "backend/d.py": "",
    })
    assert importers_of(graph, ["backend/c.py"]) == {"backend/a.py", "backend/b.py"}
    assert importers_of(graph, ["backend/d.py"]) == set()
