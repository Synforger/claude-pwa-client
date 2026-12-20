"""Run one stage of the gates' tests (backend, frontend or vscode) for the tests a change needs, and for this job's shard.

  python -m scripts.ci.run_tests {plan|backend|frontend|vscode|all} [-- <arguments for the runner>]

Run from the repository's root by the Taskfile. `plan` picks the tests and writes the plan to `logs/ci/test-plan.json`;
`backend`, `frontend` and `vscode` run one stage of that plan (`task test:backend` and the others run `plan` first, so
the three stages that run at the same time pick once, not three times); `all` picks the tests once and runs the three
stages one after the other (`task test`).
It reads the change from git, picks the tests with related_tests.py, keeps the share of this job (`TEST_SHARD=k/N`, as
ci.yml and the template's runners read it) and runs it. The change is the paths that differ from the base branch (fetched
first; `GITHUB_BASE_REF` on a pull request), and after a push to the base branch the paths that differ from the commit the branch was at before the
push (`TEST_BASE`, which ci.yml sets with `ci_push_select: diff`). Every test runs for `TEST_SELECT=all`, for a run started by
hand or by the night's schedule (`workflow_dispatch`), and whenever the change cannot be read. The backend's files are split by seconds (`.tooling/repo/test-seconds.txt`, the template's form) or by size
without it, heaviest first into the lightest shard; vitest splits its own files with `--shard`. After a backend run it
prints each file's seconds as `===== <path> (<seconds>s) =====`, which `.tooling/runners/ci_seconds.py` reads from a CI log.
Exit code: the runner's, 0 when nothing is selected.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import xml.etree.ElementTree as ElementTree
from collections import defaultdict
from pathlib import Path

from scripts.ci import related_tests
from scripts.ci.python_imports import build_graph, module_name, read_sources

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
for _template_folder in (".tooling/runners", ".tooling/local-ci"):
    sys.path.insert(0, str(REPOSITORY_ROOT / _template_folder))
import change_source  # noqa: E402  (the template's reader of the changed paths)
import check_test_contracts  # noqa: E402  (the template's reader of the areas)
import select_rules  # noqa: E402  (the template's globs and declaration)
import shards  # noqa: E402  (the template's split into shards)

BACKEND_TABLE = "backend/tests/contracts.txt"
FRONTEND_TABLE = "frontend/tests/contracts.txt"
SECONDS_FILE = ".tooling/repo/test-seconds.txt"
SELECT_FILE = ".tooling/repo/test-select.txt"
PYTHON_SOURCE_GLOBS = ("backend/**/*.py", "scripts/**/*.py")
FORCE_VARIABLE = "TEST_SELECT"
FORCE_VALUE = "all"
SHARD_VARIABLE = "TEST_SHARD"
BASE_VARIABLE = "GITHUB_BASE_REF"
TEST_BASE_VARIABLE = "TEST_BASE"
NO_COMMIT = "0" * 40
FETCH_FAILURE_PREFIX = "could not fetch"
PLAN_FILE = "logs/ci/test-plan.json"
ROW_FIELDS = 3
# A file without measured seconds weighs its size over this. The value is the total bytes of the files in the seconds
# file over their total seconds (10 300 for the full run it was last written from), so a file without seconds weighs
# what a measured one of its size does; work it out again whenever that file is written from a new full run.
BYTES_PER_WEIGHT = 10_000


def read_table_rows(root: Path, table: str) -> tuple[tuple[str, str], ...]:
    """The (guarded thing, test file) of each row of a contract table that names a test."""
    rows = []
    for line in (root / table).read_text(encoding="utf-8").splitlines():
        fields = [field.strip() for field in line.split("|")]
        if line.lstrip().startswith("#") or len(fields) != ROW_FIELDS or fields[1].startswith("-"):
            continue
        rows.append((fields[0], fields[1]))
    return tuple(rows)


def read_test_files(root: Path) -> dict[str, list[str]]:
    """The test files of each area, by the path of the area's table."""
    areas, findings = check_test_contracts.read_areas(root)
    if findings:
        raise SystemExit("\n".join(findings))
    return {area.table: check_test_contracts.list_test_files(root, area.globs) for area in areas}


def read_facts(root: Path) -> related_tests.Facts:
    """The repository's files as related_tests.py judges them: the test files, the table and the imports."""
    tests = read_test_files(root)
    backend_tests, frontend_tests = tests[BACKEND_TABLE], tests[FRONTEND_TABLE]
    python_files = check_test_contracts.list_test_files(root, PYTHON_SOURCE_GLOBS)
    return related_tests.Facts(
        backend_tests=frozenset(backend_tests),
        frontend_tests=frozenset(frontend_tests),
        contract_rows=read_table_rows(root, BACKEND_TABLE),
        import_graph=build_graph(read_sources(root, python_files)),
        test_texts=read_texts(root, [*backend_tests, *frontend_tests]),
    )


def read_rules(root: Path) -> related_tests.Rules:
    """The globs of `.tooling/repo/test-select.txt` as the two questions about a path that the judgment asks."""
    declaration, findings = select_rules.parse_declaration((root / SELECT_FILE).read_text(encoding="utf-8"), SELECT_FILE)
    if findings:
        raise SystemExit("\n".join(findings))
    return related_tests.Rules(
        shares_everything=lambda path: select_rules.matches_any(path, declaration.everything),
        needs_no_test=lambda path: select_rules.matches_any(path, declaration.docs),
    )


def read_texts(root: Path, paths: list[str]) -> dict[str, str]:
    """The text of each file, whatever its language."""
    return {path: (root / path).read_text(encoding="utf-8", errors="replace") for path in paths}


def read_changes_since(root: Path, commit: str) -> change_source.ChangeSet:
    """The paths that differ between a commit and this one."""
    differing = change_source.run_git(root, "diff", "--name-only", "--no-renames", "-z", commit, "HEAD")
    if differing.returncode != 0:
        return change_source.ChangeSet((), f"git could not list what changed since {commit[:7]}")
    return change_source.ChangeSet(tuple(sorted(path for path in differing.stdout.split("\0") if path)))


def read_changes_from_base(root: Path, base: str) -> change_source.ChangeSet:
    """What changed since the commit `base` (`TEST_BASE`, the commit the branch was at before a push), else why not: a
    commit of all zeros (a new branch) and one this clone does not hold cannot be read, and every test runs."""
    if base == NO_COMMIT:
        return change_source.ChangeSet((), "the push started a new branch, so there is no commit before it")
    if change_source.run_git(root, "cat-file", "-e", f"{base}^{{commit}}").returncode != 0:
        return change_source.ChangeSet((), f"the commit before the push, {base[:7]}, is not in this clone")
    return read_changes_since(root, base)


def read_plan(root: Path) -> related_tests.Plan:
    """The tests this change needs.

    Every test runs when `TEST_SELECT=all` is set by hand, when a run is started by hand or by the night's schedule
    (ci.yml sets `TEST_SELECT=all` for `workflow_dispatch` and `schedule`), and when the change cannot be read.
    After a push to the base branch, where ci.yml sets `TEST_BASE` (`ci_push_select: diff`), the change is what came after
    that commit; `TEST_SELECT=all` wins over it, as in the template's select_tests.py.

    The jobs of a run must pick the same tests, since each runs its share of them. A change that cannot be read for
    a reason that is the same in every job (no such commit) runs everything; one that cannot be read because the
    network failed in this job alone stops the job, so a run that picked differently is run again.
    """
    if os.environ.get(FORCE_VARIABLE) == FORCE_VALUE:
        return related_tests.everything_plan(f"{FORCE_VARIABLE}={FORCE_VALUE} is set")
    base = os.environ.get(TEST_BASE_VARIABLE, "").strip()
    if base:
        read = read_changes_from_base(root, base)
    else:
        base_branch = os.environ.get(BASE_VARIABLE) or change_source.read_base_branch(root)
        read = change_source.read_changes(root, base_branch)
    if read.unreadable_reason and os.environ.get(SHARD_VARIABLE, "").strip() and read.unreadable_reason.startswith(FETCH_FAILURE_PREFIX):
        raise SystemExit(f"{read.unreadable_reason}: the jobs of a run must pick the same tests, so run this job again")
    if read.unreadable_reason:
        return related_tests.everything_plan(read.unreadable_reason)
    return related_tests.choose(read.paths, read_rules(root), lambda: read_facts(root))


def write_plan(root: Path, plan: related_tests.Plan) -> None:
    """Keep the plan for the stages that run after this."""
    path = root / PLAN_FILE
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(plan._asdict()), encoding="utf-8")


def load_plan(root: Path) -> related_tests.Plan:
    """The plan `plan` wrote; one is picked here when none is there (a stage run by hand)."""
    path = root / PLAN_FILE
    if not path.is_file():
        return read_plan(root)
    return related_tests.Plan(**{name: tuple(value) if isinstance(value, list) else value
                                 for name, value in json.loads(path.read_text(encoding="utf-8")).items()})


def read_shard() -> shards.Shard | None:
    """This job's shard from `TEST_SHARD`, none when the variable is empty."""
    text = os.environ.get(SHARD_VARIABLE, "").strip()
    return shards.parse_shard(text) if text else None


def weigh(root: Path, paths: list[str]) -> dict[str, float]:
    """What each file weighs for the split: its measured seconds, else its size."""
    seconds_file = root / SECONDS_FILE
    measured = shards.parse_seconds(seconds_file.read_text(encoding="utf-8"), SECONDS_FILE) if seconds_file.is_file() else {}
    return {path: measured.get(path, max((root / path).stat().st_size / BYTES_PER_WEIGHT, 0.1)) for path in paths}


def share_of(root: Path, paths: list[str], shard: shards.Shard | None) -> list[str]:
    """The files of this job: all of them without a shard, else the k-th of N by weight."""
    if shard is None:
        return paths
    return shards.split(weigh(root, paths), shard.count)[shard.index - 1]


# The machine's gate for heavy runs (from the repository template): it waits until the memory has room, then runs the
# command and returns its exit code. Missing before the template brings it, and not used in CI (a runner of its own).
HEAVY_GATE = Path(__file__).resolve().parents[2] / ".tooling" / "runners" / "heavy_run.py"


def through_gate(command: list[str], label: str) -> list[str]:
    """`command` behind the heavy-run gate when this machine has it, else as it is."""
    if os.environ.get("CI") or not HEAVY_GATE.is_file():
        return command
    return [sys.executable, str(HEAVY_GATE), "--label", label, "--", *command]


def run(command: list[str], folder: Path, label: str | None = None) -> int:
    """Run a command in a folder with its output going on; its exit code. A `label` sends it through the heavy-run gate."""
    if label is not None:
        command = through_gate(command, label)
    print(f"$ {' '.join(command)}", flush=True)
    return subprocess.run(command, cwd=folder, check=False).returncode


def print_seconds(junit_file: Path, root: Path) -> None:
    """Print the seconds each test file took, from pytest's JUnit report, in the form ci_seconds.py reads."""
    path_of = {module_name(path): path for path in check_test_contracts.list_test_files(root, ("backend/tests/**/*.py",))}
    seconds: dict[str, float] = defaultdict(float)
    for case in ElementTree.parse(junit_file).iter("testcase"):
        parts = case.get("classname", "").split(".")
        for end in range(len(parts), 0, -1):
            if ".".join(parts[:end]) in path_of:
                seconds[path_of[".".join(parts[:end])]] += float(case.get("time", 0))
                break
    for path in sorted(seconds):
        print(shards.file_header(path, seconds[path]))


def run_backend(root: Path, plan: related_tests.Plan, shard: shards.Shard | None, extra: list[str]) -> int:
    """pytest over this job's share of the selected backend tests."""
    files = read_test_files(root)[BACKEND_TABLE] if plan.backend_all else list(plan.backend_files)
    mine = share_of(root, files, shard)
    if not mine:
        print("backend: no test for this job")
        return 0
    junit_file = Path(os.environ.get("TMPDIR", "/tmp")) / f"cpc-pytest-{os.getpid()}.xml"
    code = run([sys.executable, "-m", "pytest", "-q", f"--junitxml={junit_file}", *extra, *mine], root, "test:backend")
    if junit_file.is_file():
        print_seconds(junit_file, root)
        junit_file.unlink()
    return code


def run_frontend(root: Path, plan: related_tests.Plan, shard: shards.Shard | None, extra: list[str]) -> int:
    """vitest over every test, or over the tests related to the paths the change touches."""
    folder = root / "frontend"
    split = [f"--shard={shard.label()}"] if shard else []
    if plan.frontend_all:
        return run(["pnpm", "exec", "vitest", "run", *split, *extra], folder, "test:frontend")
    if not plan.frontend_related_to:
        print("frontend: no test selected")
        return 0
    return run(["pnpm", "exec", "vitest", "related", "--run", *split, *extra, *plan.frontend_related_to], folder, "test:frontend")


def run_vscode(root: Path, plan: related_tests.Plan, shard: shards.Shard | None) -> int:
    """The extension's install, type check and tests, in the one job that runs it."""
    if not plan.vscode:
        print("vscode: no test selected")
        return 0
    if shard and shard.index != 1:
        print("vscode: run by the first shard")
        return 0
    folder = root / "vscode"
    for command in (["pnpm", "install", "--frozen-lockfile"], ["pnpm", "run", "typecheck"], ["pnpm", "test"]):
        if code := run(command, folder):
            return code
    return 0


def main(arguments: list[str] | None = None) -> int:
    """Pick the tests of this change, keep this job's share, run the stage."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0], allow_abbrev=False)
    parser.add_argument("stage", choices=("plan", "backend", "frontend", "vscode", "all"))
    parser.add_argument("runner_arguments", nargs="*", help="arguments for pytest or vitest, after `--`")
    parsed = parser.parse_args(arguments)
    root = Path.cwd()
    if parsed.stage == "all" and parsed.runner_arguments:
        parser.error("arguments for the runner go to one stage: pytest and vitest take different ones")
    plan = read_plan(root) if parsed.stage in ("plan", "all") else load_plan(root)
    shard = read_shard()
    print(plan.summary(), *(f"note: {note}" for note in plan.notes), sep="\n")
    if parsed.stage == "plan":
        write_plan(root, plan)
        return 0
    stages = ("backend", "frontend", "vscode") if parsed.stage == "all" else (parsed.stage,)
    for stage in stages:
        if stage == "backend":
            code = run_backend(root, plan, shard, parsed.runner_arguments)
        elif stage == "frontend":
            code = run_frontend(root, plan, shard, parsed.runner_arguments)
        else:
            code = run_vscode(root, plan, shard)
        if code:
            return code
    return 0


if __name__ == "__main__":
    sys.exit(main())
