#!/usr/bin/env python3
"""Check that every test file is tied to a promise in the contract table of its area.

Run by `task lint:test-contracts`, a step of `task ci`. An area is a folder of tests with a table `contracts.txt`
of lines `<guarded thing> | <test file> | <promise>`; blank lines and lines starting with `#` are comments. Paths are
written from the area's base folder: `frontend/` for the screen's table, the repository root for the others. A guarded
thing that has no space and begins with a folder of that base is read as a path, anything else as the name of a door or
a setting.

Findings (exit 1): a test file on no line, a line naming a test file or a guarded path that is not there, and a line of
another shape. An area whose table is not there is named as pending, and its test files are not counted.

The hyphens in the file name follow the other checks of this folder, which are run as commands and never imported.

Usage:
  python3 .tooling/local-ci/check-test-contracts.py [--root <repo>]
"""
from __future__ import annotations

import argparse
import os
import sys
from fnmatch import fnmatchcase
from pathlib import Path
from typing import NamedTuple

TABLE_NAME = "contracts.txt"


class Area(NamedTuple):
    base: str  # the folder the table's paths are written from, "" for the repository root
    patterns: tuple[str, ...]  # the names the area's test runner takes as test files


AREAS: dict[str, Area] = {
    "backend/tests": Area("", ("test_*.py", "*_test.py")),
    "frontend/tests": Area("frontend", ("*.test.js", "*.test.jsx", "*.test.ts")),
    "tests/e2e": Area("", ("*.spec.js", "*.spec.ts")),
}
# Folders inside an area that hold installed packages or the output of a run.
SKIPPED_FOLDERS = {"node_modules", "__pycache__", "test-results", "playwright-report"}


def test_files(root: Path, area: str) -> set[str]:
    """The test files under an area, as its table writes them: paths from the area's base folder."""
    base, patterns = AREAS[area]
    found: set[str] = set()
    for folder, folders, names in os.walk(root / area):
        folders[:] = [name for name in folders if name not in SKIPPED_FOLDERS]
        found.update((Path(folder) / name).relative_to(root / base).as_posix() for name in names
                     if any(fnmatchcase(name, pattern) for pattern in patterns))
    return found


def is_missing_path(base: Path, guarded: str) -> bool:
    """Whether a guarded thing is written as a path from the base folder and nothing is there."""
    if any(char.isspace() for char in guarded) or not (base / guarded.split("/", 1)[0]).is_dir():
        return False
    return not (base / guarded).exists()


def check_area(root: Path, area: str) -> tuple[list[str], str]:
    """The findings of one area and the line that says what was counted."""
    table = f"{area}/{TABLE_NAME}"
    present = test_files(root, area)
    if not (root / table).is_file():
        if present:
            return [f"{table}: no table for {len(present)} test files"], f"{area}: {len(present)} test files, no table"
        return [], f"{area}: no test files"
    named: set[str] = set()
    findings: list[str] = []
    row_count = 0
    for number, line in enumerate((root / table).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        columns = [column.strip() for column in line.split("|", 2)]
        if len(columns) != 3 or not all(columns):
            findings.append(f"{table}:{number}: not `<guarded thing> | <test file> | <promise>`: {line}")
            continue
        guarded, test_file, _promise = columns
        row_count += 1
        named.add(test_file)
        if test_file not in present:
            findings.append(f"{table}:{number}: no such test file under {area}: {test_file}")
        if is_missing_path(root / AREAS[area].base, guarded):
            findings.append(f"{table}:{number}: the guarded path is not there: {guarded}")
    findings.extend(f"{table}: test file on no line: {path}" for path in sorted(present - named))
    return findings, f"{area}: {len(present)} test files, {len(present & named)} named by {row_count} lines"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    root: Path = parser.parse_args(argv).root.resolve()
    findings: list[str] = []
    for area in AREAS:
        area_findings, summary = check_area(root, area)
        findings.extend(area_findings)
        print(summary)
    for finding in findings:
        print(finding, file=sys.stderr)
    if findings:
        print(f"test-contracts: {len(findings)} finding(s). Tie each test file to a promise in the table of its area.",
              file=sys.stderr)
        return 1
    print("test-contracts: clean")
    return 0


if __name__ == "__main__":
    sys.exit(main())
