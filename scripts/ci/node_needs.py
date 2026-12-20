"""Which node tools a change runs: the judgment that lets the gates skip node's setup and installs when none runs.

Used by node_tools.py, which reads the plan and hands it here, with no file, git or process touched except through
`exists`. A node tool runs in `task ci` in three places, and each is judged from the plan of run_tests.py:

  1. frontend/: vitest (the plan's frontend tests) and ESLint (the files lint_targets.py reads);
  2. contracts/: `contracts:check` validates the schema with node and writes the codegen output, whose drift it fails on,
     so it runs when a path it reads or writes changes (`CONTRACTS_PATHS`) and in a run of everything;
  3. vscode/: the extension's install, type check and tests (the plan's `vscode`).

Nothing else in `task ci` uses node: the template's checks, the backend's pytest and flake8 are Python and shell.
A change that touches none of these paths and picks none of these tests needs no node, and the gates leave node, pnpm
and the node dependencies out. Everything else is as before; a plan that runs everything needs all three.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import NamedTuple

from scripts.ci import lint_targets
from scripts.ci.related_tests import Plan

# What `contracts:check` (Taskfile.yml) reads or writes: the schema and its codegen, and the checked-in output it fails on.
CONTRACTS_PATHS = ("contracts/", "backend/_generated/", "frontend/src/contracts/")


class NodeNeeds(NamedTuple):
    """The places of `task ci` that run a node tool for a change."""

    frontend: bool  # vitest or ESLint runs in frontend/, which needs its installed dependencies
    contracts: bool  # contracts:check runs, which needs the installed dependencies of contracts/
    vscode: bool  # the extension's checks run, which install their own dependencies

    def any(self) -> bool:
        """Whether node and pnpm are needed at all."""
        return self.frontend or self.contracts or self.vscode


def node_needs(plan: Plan, exists: Callable[[str], bool]) -> NodeNeeds:
    """The node tools the plan's change runs; `exists(path)` is false for a file the change deleted."""
    reads_scripts = not lint_targets.script_targets(plan.changes, plan.runs_everything(), exists).is_empty()
    return NodeNeeds(
        frontend=plan.frontend_all or bool(plan.frontend_related_to) or reads_scripts,
        contracts=plan.runs_everything() or any(path.startswith(CONTRACTS_PATHS) for path in plan.changes),
        vscode=plan.vscode,
    )
