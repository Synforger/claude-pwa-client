"""The check of the contract tables (`.tooling/local-ci/check-test-contracts.py`), run as a command on a made-up
repository: red for a test file on no line and for a line naming a file that is not there, green otherwise, with an area
with no test files and no table passing, and red for an area whose test files have no table. The screen's table writes its paths from `frontend/`."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[3] / ".tooling" / "local-ci" / "check-test-contracts.py"


def _check(root: Path, table: str, screen_table: str | None = None) -> subprocess.CompletedProcess[str]:
    """Run the check on a repository with a source file and a test for the backend and the screen, and these tables."""
    for path in ("backend/a.py", "backend/tests/test_a.py", "frontend/src/a.js", "frontend/tests/a.test.js"):
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text("")
    (root / "backend/tests/contracts.txt").write_text(table)
    if screen_table is not None:
        (root / "frontend/tests/contracts.txt").write_text(screen_table)
    return subprocess.run([sys.executable, str(SCRIPT), "--root", str(root)], capture_output=True, text=True)


def test_tables_that_name_every_test_file_pass_and_an_area_without_tests_needs_no_table(tmp_path):
    done = _check(tmp_path, "# comment\nbackend/a.py | backend/tests/test_a.py | A holds.\n"
                            "GET /a b | backend/tests/test_a.py | A door answers.\n",
                  screen_table="src/a.js | tests/a.test.js | The screen holds.\n")
    assert done.returncode == 0, done.stderr
    assert "backend/tests: 1 test files, 1 named by 2 lines" in done.stdout
    assert "frontend/tests: 1 test files, 1 named by 1 lines" in done.stdout
    assert "tests/e2e: no test files" in done.stdout


def test_an_area_with_test_files_and_no_table_is_named(tmp_path):
    done = _check(tmp_path, "backend/a.py | backend/tests/test_a.py | A holds.\n")
    assert done.returncode == 1
    assert "frontend/tests/contracts.txt: no table for 1 test files" in done.stderr


def test_a_test_file_on_no_line_is_named(tmp_path):
    done = _check(tmp_path, "# nothing yet\n")
    assert done.returncode == 1
    assert "test file on no line: backend/tests/test_a.py" in done.stderr


def test_a_line_naming_what_is_not_there_or_of_another_shape_is_named(tmp_path):
    done = _check(tmp_path, "backend/a.py | backend/tests/test_a.py | A holds.\n"
                            "backend/gone.py | backend/tests/test_gone.py | Gone holds.\n"
                            "backend/a.py | backend/tests/test_a.py\n")
    assert done.returncode == 1
    assert "no such test file under backend/tests: backend/tests/test_gone.py" in done.stderr
    assert "the guarded path is not there: backend/gone.py" in done.stderr
    assert "contracts.txt:3: not `<guarded thing>" in done.stderr
