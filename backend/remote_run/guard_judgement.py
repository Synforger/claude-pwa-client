"""What this machine's guard is asked about a run, and how its answer is read. No file, git or process is touched.

The guard is the command `remote_run_check` names (the command of Claude Code's `PreToolUse` hook of the guard). It is asked as it
is asked about a `Bash` call: the words to run, as one command line, on its standard input. Its answer is read as the hook's
answer is: exit 0 with nothing or a JSON that decides nothing lets the command run; `permissionDecision: "deny"` or exit 2
refuses it; `updatedInput` (= the guard would run a changed command) refuses it, since a run is never rewritten; anything else is
an answer that could not be read, and nothing is run. Called by `guard_check.py`.
"""
from __future__ import annotations

import json
import shlex
from dataclasses import dataclass
from pathlib import Path

from backend.remote_run.request_judgement import Refusal, RunRequest

#: The code of a command the guard refused, and of one whose answer could not be had or read
GUARD_REFUSED = "remote_run_guard_refused"
GUARD_FAILED = "remote_run_guard_failed"
#: The exit code with which a guard command refuses, the way a hook does
REFUSING_EXIT_CODE = 2
#: The name that tells the guard where the run works (= the folder the command runs in)
WORK_FOLDER_VARIABLE = "GUARD_WORK_FOLDER"


@dataclass(frozen=True)
class GuardAnswer:
    """What the guard command did: its exit code (None when it did not start or did not end in time), what it printed on its
    standard output, and the last line it wrote on its standard error (empty when none)."""

    exit_code: int | None
    stdout: str
    reason: str


def guard_input(request: RunRequest, folder: Path, run_id: str) -> str:
    """The JSON the guard reads: the command as one `Bash` call, the folder it runs in, and the run's name as the session."""
    return json.dumps({
        "hook_event_name": "PreToolUse",
        "tool_name": "Bash",
        "tool_input": {"command": shlex.join(request.command), "description": f"remote-run {request.label}"},
        "cwd": str(folder),
        "session_id": f"remote-run-{run_id}",
    }, ensure_ascii=False)


def read_answer(answer: GuardAnswer) -> Refusal | None:
    """None when the guard lets the command run, else the refusal that is to be given: `GUARD_REFUSED` when the guard said no,
    `GUARD_FAILED` when it gave no answer that can be read."""
    if answer.exit_code is None:
        return Refusal(GUARD_FAILED, f"この機械の番人が答えませんでした: {answer.reason}")
    if answer.exit_code == REFUSING_EXIT_CODE:
        return Refusal(GUARD_REFUSED, f"この機械の番人が断りました: {answer.reason or '理由は書かれていません'}")
    if answer.exit_code != 0:
        return Refusal(GUARD_FAILED, f"この機械の番人が終了コード {answer.exit_code} で終わりました: {answer.reason}")
    return _read_output(answer.stdout)


def _read_output(stdout: str) -> Refusal | None:
    if not stdout.strip():
        return None
    try:
        decided = json.loads(stdout)
    except ValueError:
        return Refusal(GUARD_FAILED, "この機械の番人の答えが JSON として読めません")
    if not isinstance(decided, dict):
        return Refusal(GUARD_FAILED, "この機械の番人の答えが JSON の物ではありません")
    hook_output = decided.get("hookSpecificOutput")
    if hook_output is None:
        return None
    if not isinstance(hook_output, dict):
        return Refusal(GUARD_FAILED, "この機械の番人の答えの hookSpecificOutput が物ではありません")
    if "updatedInput" in hook_output:
        return Refusal(GUARD_REFUSED, "この機械の番人が命令を書き換えようとしました。 流しは命令を書き換えて流しません")
    decision = hook_output.get("permissionDecision")
    if decision is None:
        return None
    if decision == "deny":
        reason = hook_output.get("permissionDecisionReason")
        return Refusal(GUARD_REFUSED, f"この機械の番人が断りました: {reason if isinstance(reason, str) and reason else '理由は書かれていません'}")
    return Refusal(GUARD_FAILED, f"この機械の番人の判定 {decision!r} は読めません")
