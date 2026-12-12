"""`tabs` runs on the system python, which has none of the backend's dependencies: importing `backend/cli/tabs.py` must
need the standard library alone. The python here is started with `-S`, so that the environment's packages are out of
reach as they are for the system python."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]


def _import_without_packages(module: str) -> subprocess.CompletedProcess:
    code = f"import sys; sys.path.insert(0, {str(REPO_ROOT)!r}); import {module}"
    return subprocess.run([sys.executable, "-S", "-c", code], capture_output=True, text=True, timeout=60)


def test_the_environments_packages_are_out_of_reach_without_site():
    assert _import_without_packages("pydantic").returncode != 0


def test_tabs_imports_with_the_standard_library_alone():
    imported = _import_without_packages("backend.cli.tabs")
    assert imported.returncode == 0, imported.stderr
