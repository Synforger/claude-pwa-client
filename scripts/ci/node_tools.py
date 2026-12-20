"""Say whether the change needs node, the frontend's dependencies or contracts:check: `true` or `false` on the output.

  python -m scripts.ci.node_tools {node|frontend|contracts}

Run from the repository's root with the system's python3 (it needs no installed package) by the setup action, which
skips node and pnpm on `false` and reads this line from `$GITHUB_OUTPUT`, and by the Taskfile (`install:frontend:if-needed`,
`contracts:check:if-needed`), which skip the install and the check on `false`. The judgment is node_needs.py, on the plan of
run_tests.py (`run_tests plan --share` in the setup action, else the plan that `task test:plan` wrote). The three answers
go to the error output in one line for the log. Exit code: 0 whatever the answer, so a failure is a failure to read the plan.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from scripts.ci.node_needs import node_needs
from scripts.ci.run_tests import load_plan


def main(arguments: list[str] | None = None) -> int:
    """Print whether the named node tool is needed by this change."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], allow_abbrev=False)
    parser.add_argument("tool", choices=("node", "frontend", "contracts"))
    tool = parser.parse_args(arguments).tool
    root = Path.cwd()
    needs = node_needs(load_plan(root), lambda path: (root / path).is_file())
    answers = {"node": needs.any(), "frontend": needs.frontend, "contracts": needs.contracts}
    print(f"node tools: frontend={needs.frontend} contracts={needs.contracts} vscode={needs.vscode}".lower(), file=sys.stderr)
    print("true" if answers[tool] else "false")
    return 0


if __name__ == "__main__":
    sys.exit(main())
