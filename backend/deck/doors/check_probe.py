"""Looking at the machine for a `done_check` (`rules/done_check_rules.py`): asks the VM tool, the system's list of listening ports, git (over the repository's own references only, with its configuration's hooks and monitor off and no network) and the file system what the
check names, and says whether it holds. The one place that runs a command for a check: a list of words that `done_check_rules.command_of` makes from a kind and its
arguments, handed to `subprocess` with no shell, with a time limit. `run` and `process_exists` are what a test replaces, so that no test asks a real machine.
Used by `service/check_service.py`.
"""
from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Callable, NamedTuple

from backend.deck.rules import done_check_rules
from backend.deck.rules.done_check_rules import (
    BRANCH_GONE, GIT_SAFE_ENVIRONMENT, PID_FILE_BYTES, PORT_CLOSED, PROCESS_GONE, VM_STOPPED, DoneCheck, Verdict,
)

# How long one command may run before the look gives up (a look that gave up is not met).
COMMAND_TIMEOUT_SEC = 20.0


class CommandResult(NamedTuple):
    """What a command printed and its exit code; `exit_code` is `None` when it could not be run (the tool is not there, or it ran past the time limit)."""

    output: str
    exit_code: int | None


Runner = Callable[[list[str]], CommandResult]
PidAsker = Callable[[int], bool]


def run_command(command: list[str]) -> CommandResult:
    """Run `command` as the words it is (no shell) and give back what it printed."""
    try:
        done = subprocess.run(command, capture_output=True, text=True, timeout=COMMAND_TIMEOUT_SEC, check=False, env={**os.environ, **GIT_SAFE_ENVIRONMENT})
    except (OSError, subprocess.TimeoutExpired):
        return CommandResult("", None)
    return CommandResult(done.stdout, done.returncode)


def process_exists(pid: int) -> bool:
    """Whether the system has a process with this pid (asked with signal 0, which sends nothing); a process of another user is there."""
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def look(check: DoneCheck, *, run: Runner = run_command, pid_exists: PidAsker = process_exists) -> Verdict:
    """Look at the machine for `check`. Not met, with the reason, when the machine could not be looked at."""
    if check.kind == VM_STOPPED:
        result = run(done_check_rules.command_of(check))
        return _not_looked("utmctl") if result.exit_code is None else done_check_rules.judge_vm(result.output, result.exit_code)
    if check.kind == PORT_CLOSED:
        result = run(done_check_rules.command_of(check))
        return _not_looked("lsof") if result.exit_code is None else done_check_rules.judge_port(result.output, result.exit_code)
    if check.kind == BRANCH_GONE:
        return _look_at_branch(check, run)
    if check.kind == PROCESS_GONE:
        return _look_at_process(check, pid_exists)
    return Verdict(False, f"知らない種類: {check.kind}")


def _look_at_branch(check: DoneCheck, run: Runner) -> Verdict:
    local = run(done_check_rules.command_of(check))
    tracking = run(done_check_rules.command_of(check, tracking=True))
    if local.exit_code is None or tracking.exit_code is None:
        return _not_looked("git")
    return done_check_rules.judge_branch(local.exit_code, tracking.exit_code)


def _look_at_process(check: DoneCheck, pid_exists: PidAsker) -> Verdict:
    pid_file = Path(check.arguments[0]).expanduser()
    try:
        with pid_file.open("rb") as opened:
            text = opened.read(PID_FILE_BYTES).decode("utf-8", errors="replace")
    except FileNotFoundError:
        return done_check_rules.judge_process(None, file_found=False, alive=None)
    except OSError as error:
        return Verdict(False, f"pid の file が読めない: {error.strerror or 'OS の断り'}")
    pid = done_check_rules.pid_of(text)
    return done_check_rules.judge_process(pid, file_found=True, alive=None if pid is None else pid_exists(pid))


def _not_looked(tool: str) -> Verdict:
    return Verdict(False, f"{tool} が動かせなかった (無いか、 {COMMAND_TIMEOUT_SEC:.0f} 秒を超えた)")
