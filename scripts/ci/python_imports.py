"""Which Python file of the repository imports which, so a change can name the tests that reach it.

Used by related_tests.py (the judgment), which run_tests.py feeds. Nothing here runs the code it reads: a file's
imports come from its syntax tree, and a string that is the dotted name of a module (`"backend.tickets.relay_home"`,
as `monkeypatch.setattr` and `importlib.import_module` take it) counts as an import too. A module that imports
`backend.a.b` also runs `backend/__init__.py` and `backend/a/__init__.py`, so those are its imports as well.
"""

from __future__ import annotations

import ast
import re
from collections.abc import Iterable, Mapping
from pathlib import Path

PYTHON_SUFFIX = ".py"
PACKAGE_FILE = "__init__.py"
DOTTED_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)+$")


def module_name(path: str) -> str:
    """The dotted name a file is imported under: `backend/a/b.py` is `backend.a.b`, `backend/a/__init__.py` `backend.a`."""
    parts = path.removesuffix(PYTHON_SUFFIX).split("/")
    if parts[-1] == PACKAGE_FILE.removesuffix(PYTHON_SUFFIX):
        parts = parts[:-1]
    return ".".join(parts)


def _names_in(source: str, own_module: str, is_package: bool) -> set[str]:
    """Every dotted name a file's source imports or spells as a module's name, resolved from the repository's root."""
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return set()
    package = own_module if is_package else own_module.rpartition(".")[0]
    names: set[str] = set()
    for node in ast.walk(tree):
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
    return names


def build_graph(sources: Mapping[str, str]) -> dict[str, frozenset[str]]:
    """For each file (a path from the root), the files of the repository it imports; `sources` maps path to text."""
    by_module = {module_name(path): path for path in sources}
    graph: dict[str, frozenset[str]] = {}
    for path, source in sources.items():
        own = module_name(path)
        imported: set[str] = set()
        for name in _names_in(source, own, Path(path).name == PACKAGE_FILE):
            parts = name.split(".")
            # The module itself and each package above it, which the import runs first.
            imported.update(by_module[".".join(parts[:end])] for end in range(1, len(parts) + 1)
                            if ".".join(parts[:end]) in by_module)
        imported.discard(path)
        graph[path] = frozenset(imported)
    return graph


def importers_of(graph: Mapping[str, frozenset[str]], starts: Iterable[str]) -> set[str]:
    """The files that reach any of `starts` through imports, however many files apart; `starts` themselves not included."""
    reverse: dict[str, set[str]] = {}
    for importer, imported in graph.items():
        for path in imported:
            reverse.setdefault(path, set()).add(importer)
    reached: set[str] = set()
    pending = list(starts)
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
