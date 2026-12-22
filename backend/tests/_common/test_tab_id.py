"""The shape of a tab's id is written once, in `backend/_common/tab_id.py`, which the `tabs` command can read without the
backend's dependencies; making an id and telling one use that one place."""
from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

import pytest

from backend._common import tab_id

BACKEND = Path(__file__).resolve().parents[2]
TAB_ID_FILE = BACKEND / "_common" / "tab_id.py"
# What writing the shape again looks like: the pattern of the id, or an id made by hand from the prefix and hex digits.
WRITTEN_AGAIN = re.compile(r"ses_\[0-9a-f\]|f[\"']ses_\{")


def test_a_new_tab_id_has_the_shape_and_differs_each_time():
    made = {tab_id.new_tab_id() for _ in range(50)}
    assert len(made) == 50
    assert all(tab_id.is_tab_id(one) for one in made)


@pytest.mark.parametrize("text, expected", [
    ("ses_0123456789ab", True),
    ("ses_0123456789AB", False),        # upper case is not made
    ("ses_0123456789a", False),         # one digit short
    ("ses_0123456789abc", False),       # one digit more
    ("home:ses_0123456789ab", False),   # a tab of another machine is not a bare id
    ("api_line-group", False),
])
def test_only_a_whole_tab_id_is_told_as_one(text, expected):
    assert tab_id.is_tab_id(text) is expected


def test_the_file_of_the_shape_imports_only_the_standard_library():
    tree = ast.parse(TAB_ID_FILE.read_text(encoding="utf-8"))
    imported = {alias.name.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.Import) for alias in node.names}
    imported |= {node.module.split(".")[0] for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) and node.module}
    assert imported <= set(sys.stdlib_module_names) | {"__future__"}


def test_no_other_file_of_the_backend_writes_the_shape_again():
    written = [str(path.relative_to(BACKEND)) for path in BACKEND.rglob("*.py")
               if path != TAB_ID_FILE and "tests" not in path.relative_to(BACKEND).parts
               and WRITTEN_AGAIN.search(path.read_text(encoding="utf-8"))]
    assert written == []
