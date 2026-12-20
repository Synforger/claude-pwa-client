"""Which files the lint of a change reads: the files that differ from the base branch, or all of them.

Used by run_lint.py. flake8's critical checks (syntax errors, undefined names) and ESLint's rules are decided file by
file, so a pull request needs them only on the files it changes, as the pre-commit hook runs them on the staged files.
A change to a lint's own configuration, or a run of everything (`TEST_SELECT=all`: the night's run and one started by
hand; a push to the base branch lints only what the push changed, `ci_push_select: diff`), lints every file: that run
is what catches a file this skipped.
"""

from __future__ import annotations

from typing import NamedTuple

PYTHON_SUFFIXES = (".py",)
PYTHON_FOLDERS = ("backend/", "scripts/")
PYTHON_LINT_CONFIG = (".flake8", "pyproject.toml", "uv.lock")
SCRIPT_SUFFIXES = (".js", ".jsx", ".ts", ".tsx", ".mjs")
SCRIPT_FOLDER = "frontend/"
SCRIPT_LINT_CONFIG = ("frontend/eslint.config.js", "frontend/package.json", "frontend/pnpm-lock.yaml")


class LintTargets(NamedTuple):
    """The files one lint reads; `everything` is the lint over its whole tree, whatever `files` holds."""

    everything: bool
    files: tuple[str, ...] = ()

    def is_empty(self) -> bool:
        """Whether there is nothing to lint."""
        return not self.everything and not self.files


def _targets(changes: tuple[str, ...], runs_everything: bool, config: tuple[str, ...], folders: tuple[str, ...],
             suffixes: tuple[str, ...], exists) -> LintTargets:
    if runs_everything or any(path in config for path in changes):
        return LintTargets(everything=True)
    return LintTargets(False, tuple(sorted(path for path in changes
                                           if path.startswith(folders) and path.endswith(suffixes) and exists(path))))


def python_targets(changes: tuple[str, ...], runs_everything: bool, exists) -> LintTargets:
    """The Python files flake8 reads; `exists(path)` is false for a file the change deleted."""
    return _targets(changes, runs_everything, PYTHON_LINT_CONFIG, PYTHON_FOLDERS, PYTHON_SUFFIXES, exists)


def script_targets(changes: tuple[str, ...], runs_everything: bool, exists) -> LintTargets:
    """The frontend files ESLint reads, as paths from the repository's root."""
    return _targets(changes, runs_everything, SCRIPT_LINT_CONFIG, (SCRIPT_FOLDER,), SCRIPT_SUFFIXES, exists)
