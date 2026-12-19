"""How the guard is asked about a run and how its answer is read: the JSON it is given, and each kind of answer (no process is run)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from backend.remote_run import guard_judgement
from backend.remote_run.guard_judgement import GUARD_FAILED, GUARD_REFUSED, GuardAnswer
from backend.remote_run.request_judgement import RunRequest


def test_the_guard_is_given_the_command_as_one_bash_call_in_the_folder_it_runs_in():
    request = RunRequest("proj", "a" * 40, "unit:one", ("sh", "-c", "echo 'a b'; exit 3"), "frontend")
    given = json.loads(guard_judgement.guard_input(request, Path("/work/tree/frontend"), "r1"))
    assert given == {
        "hook_event_name": "PreToolUse", "tool_name": "Bash",
        "tool_input": {"command": "sh -c 'echo '\"'\"'a b'\"'\"'; exit 3'", "description": "remote-run unit:one"},
        "cwd": "/work/tree/frontend", "session_id": "remote-run-r1"}
    assert "transcript_path" not in given


@pytest.mark.parametrize("stdout", ["", "  \n", "{}", json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse"}}),
                                    json.dumps({"hookSpecificOutput": {"permissionDecisionReason": "x"}})])
def test_an_answer_that_decides_nothing_lets_the_command_run(stdout):
    assert guard_judgement.read_answer(GuardAnswer(0, stdout, "")) is None


def test_deny_refuses_with_the_guard_s_reason():
    stdout = json.dumps({"hookSpecificOutput": {"permissionDecision": "deny", "permissionDecisionReason": "closed folder"}})
    refusal = guard_judgement.read_answer(GuardAnswer(0, stdout, ""))
    assert refusal.code == GUARD_REFUSED and "closed folder" in refusal.message


def test_exit_2_refuses_with_the_last_line_of_stderr():
    refusal = guard_judgement.read_answer(GuardAnswer(2, "", "the reason"))
    assert refusal.code == GUARD_REFUSED and "the reason" in refusal.message


def test_a_changed_command_is_refused_and_not_run_as_changed():
    stdout = json.dumps({"hookSpecificOutput": {"updatedInput": {"command": "true"}}})
    refusal = guard_judgement.read_answer(GuardAnswer(0, stdout, ""))
    assert refusal.code == GUARD_REFUSED and "書き換え" in refusal.message


@pytest.mark.parametrize("answer", [
    GuardAnswer(1, "", "broken"), GuardAnswer(127, "", ""), GuardAnswer(None, "", "did not end"),
    GuardAnswer(0, "not json", ""), GuardAnswer(0, "[]", ""), GuardAnswer(0, '{"hookSpecificOutput": 3}', ""),
    GuardAnswer(0, json.dumps({"hookSpecificOutput": {"permissionDecision": "ask"}}), ""),
    GuardAnswer(0, json.dumps({"hookSpecificOutput": {"permissionDecision": "allow"}}), "")])
def test_an_answer_that_cannot_be_read_is_a_failure_of_the_guard(answer):
    assert guard_judgement.read_answer(answer).code == GUARD_FAILED
