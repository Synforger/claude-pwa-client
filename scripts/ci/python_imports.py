"""Which Python file of the repository imports which, so a change can name the tests that reach it.

Used by related_tests.py (the judgment), which run_tests.py feeds. Nothing here runs the code it reads: a file's
imports come from its syntax tree, and a string that is the dotted name of a module (`"backend.tickets.relay_home"`,
as `monkeypatch.setattr` and `importlib.import_module` take it) counts as an import too. A module that imports
`backend.a.b` also runs `backend/__init__.py` and `backend/a/__init__.py`, so those are its imports as well.

A name written inside the body of a function is only reached when that function is called (such an import is usually
there to avoid a cycle), so a file's imports come in two lists: those that run when the file is imported and those
spelled in a function. `importers_of` follows the second only from the changed file itself: the files that import
it from a function are named, but what imports those files is found by the first list alone. Following both lists
all the way reaches most of the repository from one low file. A file in a `tests` folder is the exception: pytest
calls its tests and fixtures, so a name in one of their bodies (an import, or the string a `monkeypatch.setattr`
takes) takes effect on every run and counts as an import.
"""

from __future__ import annotations

import ast
import re
from collections.abc import Iterable, Mapping
from pathlib import Path
from typing import NamedTuple

PYTHON_SUFFIX = ".py"
PACKAGE_FILE = "__init__.py"
DOTTED_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)+$")
FUNCTION_NODES = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)
#: The folder of test files, whose functions pytest calls, so a name in their bodies counts as an import
TEST_FOLDER = "tests"


class Imports(NamedTuple):
    """What a file imports (dotted names, or the files they name): what takes effect when it is imported, and what is
    spelled only in the body of a function."""

    at_import: frozenset[str]
    in_functions: frozenset[str]


def module_name(path: str) -> str:
    """The dotted name a file is imported under: `backend/a/b.py` is `backend.a.b`, `backend/a/__init__.py` `backend.a`."""
    parts = path.removesuffix(PYTHON_SUFFIX).split("/")
    if parts[-1] == PACKAGE_FILE.removesuffix(PYTHON_SUFFIX):
        parts = parts[:-1]
    return ".".join(parts)


def _walk(node: ast.AST, inside_function: bool = False) -> Iterable[tuple[ast.AST, bool]]:
    """Each node of the tree under `node` with whether it is in the body of a function (a default value or a decorator is not)."""
    stack = [(node, inside_function)]
    while stack:
        current, inside = stack.pop()
        yield current, inside
        for field, value in ast.iter_fields(current):
            children = value if isinstance(value, list) else [value]
            body_of_function = isinstance(current, FUNCTION_NODES) and field == "body"
            stack.extend((child, inside or body_of_function) for child in children if isinstance(child, ast.AST))


def _names_in(source: str, own_module: str, is_package: bool) -> Imports:
    """Every dotted name a file's source imports or spells as a module's name, resolved from the repository's root."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return Imports(frozenset(), frozenset())
    package = own_module if is_package else own_module.rpartition(".")[0]
    at_import: set[str] = set()
    in_functions: set[str] = set()
    for node, inside_function in _walk(tree):
        names = in_functions if inside_function else at_import
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                anchor = package.rsplit(".", node.level - 1)[0] if node.level > 1 else package
                base = f"{anchor}.{base}" if base else anchor
            names.add(base)
            names.update(f"{base}.{alias.name}" for alias in node.names)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and DOTTED_NAME.match(node.value):
            names.add(node.value)
    return Imports(frozenset(at_import), frozenset(in_functions))


def _files_named(names: Iterable[str], by_module: Mapping[str, str]) -> set[str]:
    """The files of the repository the names reach: each module itself and each package above it, which the import runs first."""
    files: set[str] = set()
    for name in names:
        parts = name.split(".")
        files.update(by_module[".".join(parts[:end])] for end in range(1, len(parts) + 1)
                     if ".".join(parts[:end]) in by_module)
    return files


def build_graph(sources: Mapping[str, str]) -> dict[str, Imports]:
    """For each file (a path from the root), the files of the repository it imports; `sources` maps path to text."""
    by_module = {module_name(path): path for path in sources}
    graph: dict[str, Imports] = {}
    for path, source in sources.items():
        names = _names_in(source, module_name(path), Path(path).name == PACKAGE_FILE)
        if TEST_FOLDER in Path(path).parts:
            names = Imports(names.at_import | names.in_functions, frozenset())
        graph[path] = Imports(frozenset(_files_named(names.at_import, by_module) - {path}),
                              frozenset(_files_named(names.in_functions, by_module) - {path}))
    return graph


def _reverse(graph: Mapping[str, Imports], *, with_functions: bool) -> dict[str, set[str]]:
    """For each file, the files that import it; those that import it from a function only with `with_functions`."""
    reverse: dict[str, set[str]] = {}
    for importer, imports in graph.items():
        for path in (*imports.at_import, *(imports.in_functions if with_functions else ())):
            reverse.setdefault(path, set()).add(importer)
    return reverse


def importers_of(graph: Mapping[str, Imports], starts: Iterable[str]) -> set[str]:
    """The files that reach any of `starts` through imports, however many files apart; `starts` themselves not included.

    A file that imports one of `starts` from inside a function is reached, but what imports that file is looked for
    through the imports that run at import time only (see the top of this file).
    """
    starts = list(starts)
    first_step = _reverse(graph, with_functions=True)
    reached = {importer for start in starts for importer in first_step.get(start, ())}
    reverse = _reverse(graph, with_functions=False)
    pending = list(reached)
    while pending:
        for importer in reverse.get(pending.pop(), ()):
            if importer not in reached:
                reached.add(importer)
                pending.append(importer)
    return reached - set(starts)


def read_sources(root: Path, paths: Iterable[str]) -> dict[str, str]:
    """The text of each Python file among `paths` (paths from the root); a file that is gone is left out."""
    return {path: (root / path).read_text(encoding="utf-8", errors="replace")
            for path in paths if path.endswith(PYTHON_SUFFIX) and (root / path).is_file()}
