"""Run flake8 (backend) or ESLint (frontend) over the files a change needs, and over every file when it needs all.

  python -m scripts.ci.run_lint {backend|frontend}

Run from the repository's root by `task lint:backend` and `task lint:frontend`, after `task test:plan` has written the
plan that run_tests.py keeps (one is picked here when it is not there). The files are chosen by lint_targets.py.
Exit code: the lint's, 0 when nothing is to be linted.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from scripts.ci import lint_targets
from scripts.ci.run_tests import load_plan

FLAKE8_ARGUMENTS = ("--jobs", "auto", "--count", "--show-source", "--statistics")
ESLINT_FOLDER = "frontend"


def run(command: list[str], folder: Path) -> int:
    """Run a command in a folder with its output going on; its exit code."""
    print(f"$ {' '.join(command)}", flush=True)
    return subprocess.run(command, cwd=folder, check=False).returncode


def main(arguments: list[str] | None = None) -> int:
    """Lint the files this change needs."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], allow_abbrev=False)
    parser.add_argument("stage", choices=("backend", "frontend"))
    stage = parser.parse_args(arguments).stage
    root = Path.cwd()
    plan = load_plan(root)
    exists = lambda path: (root / path).is_file()  # noqa: E731
    if stage == "backend":
        targets = lint_targets.python_targets(plan.changes, plan.runs_everything(), exists)
        names = ["backend", "scripts"] if targets.everything else list(targets.files)
        command = [sys.executable, "-m", "flake8", *names, *FLAKE8_ARGUMENTS]
        folder = root
    else:
        targets = lint_targets.script_targets(plan.changes, plan.runs_everything(), exists)
        names = ["."] if targets.everything else [path.removeprefix(f"{ESLINT_FOLDER}/") for path in targets.files]
        command = ["pnpm", "exec", "eslint", "--no-warn-ignored", *names]
        folder = root / ESLINT_FOLDER
    if targets.is_empty():
        print(f"lint {stage}: no file changed")
        return 0
    print(f"lint {stage}: {'every file' if targets.everything else f'{len(targets.files)} changed file(s)'}")
    return run(command, folder)


if __name__ == "__main__":
    sys.exit(main())
