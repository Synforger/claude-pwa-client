"""The files a change's lint reads (`scripts/ci/lint_targets.py`): the changed ones, or every file when the lint itself changed."""
from __future__ import annotations

from scripts.ci.lint_targets import LintTargets, python_targets, script_targets


def everywhere(path: str) -> bool:
    return True


def test_flake8_reads_the_changed_python_files_of_the_backend_and_scripts_only():
    changes = ("backend/a.py", "scripts/ci/b.py", "docs/c.py", "backend/d.md", "frontend/e.js")
    assert python_targets(changes, False, everywhere) == LintTargets(False, ("backend/a.py", "scripts/ci/b.py"))


def test_a_file_the_change_deleted_is_not_read():
    assert python_targets(("backend/a.py",), False, lambda path: False).is_empty()


def test_a_change_to_the_lint_s_own_configuration_or_a_run_of_everything_reads_every_file():
    assert python_targets((".flake8",), False, everywhere) == LintTargets(everything=True)
    assert python_targets((), True, everywhere) == LintTargets(everything=True)
    assert script_targets(("frontend/eslint.config.js",), False, everywhere) == LintTargets(everything=True)
    assert script_targets((), True, everywhere) == LintTargets(everything=True)


def test_eslint_reads_the_changed_scripts_of_the_frontend_only():
    changes = ("frontend/src/a.jsx", "frontend/tests/b.test.js", "frontend/src/c.css", "backend/d.js", "vscode/e.ts")
    assert script_targets(changes, False, everywhere).files == ("frontend/src/a.jsx", "frontend/tests/b.test.js")


def test_a_change_that_touches_neither_leaves_nothing_to_lint():
    assert python_targets(("README.md",), False, everywhere).is_empty()
    assert script_targets(("README.md",), False, everywhere).is_empty()
