"""What a request's `done_check` may say, how a line is read, which command each kind runs and what its output means. Pure: no machine is asked."""
from __future__ import annotations

import pytest

from backend.deck.rules.done_check_rules import (
    GIT_SAFE_ENVIRONMENT, GIT_SAFE_OPTIONS, PID_MAX, DoneCheck, Verdict, check_problems, command_of, judge_branch, judge_port, judge_process, judge_vm, parse_check, pid_of,
    proof_line,
)
from backend.deck.vocabulary import OPERATOR
from backend.tests.deck.builders import operator_subtask, subtask, task


@pytest.mark.parametrize("text, expected", [
    ("vm_stopped Windows11", DoneCheck("vm_stopped", ("Windows11",))),
    ('vm_stopped "Windows 11"', DoneCheck("vm_stopped", ("Windows 11",))),
    ("vm_stopped 8E5C7B7A-0000-4000-8000-000000000001", DoneCheck("vm_stopped", ("8E5C7B7A-0000-4000-8000-000000000001",))),
    ("process_gone ~/agent-platform/state/vm.pid", DoneCheck("process_gone", ("~/agent-platform/state/vm.pid",))),
    ("process_gone /tmp/vm.pid", DoneCheck("process_gone", ("/tmp/vm.pid",))),
    ("port_closed 8443", DoneCheck("port_closed", ("8443",))),
    ("branch_gone /srv/work/repo feature/x", DoneCheck("branch_gone", ("/srv/work/repo", "feature/x"))),
])
def test_a_line_of_one_of_the_four_kinds_with_its_arguments_is_read_into_a_check(text: str, expected: DoneCheck) -> None:
    assert parse_check(text) == expected


@pytest.mark.parametrize("text, reason", [
    ("", "unknown_kind"),
    ("rm_everything /", "unknown_kind"),
    ("vm_stopped; rm -rf /", "unknown_kind"),
    ("vm_stopped Windows; rm -rf /", "argument_count"),
    ("vm_stopped", "argument_count"),
    ("vm_stopped a b", "argument_count"),
    ("port_closed", "argument_count"),
    ("branch_gone /repo", "argument_count"),
    ('vm_stopped "unclosed', "unreadable"),
    ("vm_stopped --help", "argument_form"),
    ("branch_gone /repo -D", "argument_form"),
    ("port_closed http", "argument_form"),
    ("port_closed 0", "argument_form"),
    ("port_closed 65536", "argument_form"),
    ("process_gone relative.pid", "argument_form"),
    ("branch_gone repo main", "argument_form"),
    ('vm_stopped ""', "argument_form"),
])
def test_a_line_that_is_not_one_of_the_kinds_with_the_arguments_it_takes_is_refused_with_the_reason(text: str, reason: str) -> None:
    assert parse_check(text) == reason


def test_a_check_is_read_back_as_the_same_check_from_its_line() -> None:
    check = DoneCheck("vm_stopped", ("Windows 11",))
    assert parse_check(check.line) == check


def test_a_check_is_asked_only_of_a_request_made_for_the_operator_and_only_when_it_is_one() -> None:
    assert check_problems(operator_subtask(done_check="port_closed 80")) == []
    assert check_problems(operator_subtask()) == []
    assert check_problems(operator_subtask(done_check="port_closed http")) == ["invalid_check:argument_form"]
    assert check_problems(subtask(done_check="port_closed 80")) == ["invalid_check:operator_request_only"]
    assert check_problems(task(done_check="port_closed 80")) == ["invalid_check:operator_request_only"]
    assert check_problems(subtask(assignee=OPERATOR, done_check="nonsense")) == ["invalid_check:unknown_kind"]


def test_each_kind_runs_a_list_of_words_and_never_a_shell_line() -> None:
    assert command_of(DoneCheck("vm_stopped", ("Windows 11",))) == ["utmctl", "status", "Windows 11"]
    assert command_of(DoneCheck("port_closed", ("8443",))) == ["lsof", "-nP", "-iTCP:8443", "-sTCP:LISTEN", "-t"]
    branch = DoneCheck("branch_gone", ("/repo", "feature/x"))
    assert command_of(branch) == ["git", "-c", "core.fsmonitor=false", "-c", "core.hooksPath=/dev/null", "-C", "/repo", "rev-parse", "--verify", "--quiet", "refs/heads/feature/x"]
    assert command_of(branch, tracking=True)[-1] == "refs/remotes/origin/feature/x"


def test_git_is_never_sent_to_the_network_and_runs_with_the_repositorys_hooks_and_monitor_off() -> None:
    for tracking in (False, True):
        command = command_of(DoneCheck("branch_gone", ("/repo", "feature/x")), tracking=tracking)
        assert command[1:1 + len(GIT_SAFE_OPTIONS)] == GIT_SAFE_OPTIONS
        assert "ls-remote" not in command and "fetch" not in command and "origin" not in command[:-1]
    assert GIT_SAFE_ENVIRONMENT == {"GIT_CONFIG_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0"}
    with pytest.raises(ValueError):
        command_of(DoneCheck("process_gone", ("/tmp/x.pid",)))


@pytest.mark.parametrize("output, exit_code, met", [("stopped\n", 0, True), ("started\n", 0, False), ("paused", 0, False), ("", 0, False), ("stopped", 1, False)])
def test_a_vm_is_stopped_only_when_the_tool_says_stopped(output: str, exit_code: int, met: bool) -> None:
    assert judge_vm(output, exit_code).met is met


@pytest.mark.parametrize("output, exit_code, met", [("", 1, True), ("", 0, True), ("1234\n5678\n", 0, False), ("", 2, False)])
def test_a_port_is_closed_when_nothing_listens_and_lsof_did_not_fail(output: str, exit_code: int, met: bool) -> None:
    assert judge_port(output, exit_code).met is met


@pytest.mark.parametrize("local, remote, met", [(1, 1, True), (0, 1, False), (1, 0, False), (0, 0, False), (128, 1, False), (1, 128, False), (1, 2, False)])
def test_a_branch_is_gone_only_when_neither_the_repo_nor_its_trace_of_origin_has_it_and_both_looks_worked(local: int, remote: int, met: bool) -> None:
    assert judge_branch(local, remote).met is met


def test_a_process_is_gone_when_its_file_is_gone_or_its_pid_is_no_process_and_not_when_the_file_is_unreadable() -> None:
    assert judge_process(None, file_found=False, alive=None).met
    assert judge_process(4242, file_found=True, alive=False).met
    assert not judge_process(4242, file_found=True, alive=True).met
    assert not judge_process(None, file_found=True, alive=None).met


def test_the_sentence_of_a_pid_file_says_the_number_and_nothing_else_of_what_the_file_holds() -> None:
    assert judge_process(4242, file_found=True, alive=True).detail == "pid 4242 は居る"
    assert judge_process(None, file_found=True, alive=None).detail == "pid の file の中身が数でない"


def test_the_pid_a_file_holds_is_its_first_line_when_that_is_a_positive_number() -> None:
    assert pid_of("4242\nmore") == 4242
    assert pid_of("  17  ") == 17
    assert pid_of("0") is None and pid_of("-3") is None and pid_of("abc") is None and pid_of("") is None
    assert pid_of(str(PID_MAX)) == PID_MAX and pid_of(str(PID_MAX + 1)) is None


def test_the_proof_of_a_closed_row_names_the_check_when_it_was_looked_at_and_what_was_seen() -> None:
    line = proof_line(DoneCheck("port_closed", ("8443",)), Verdict(True, "LISTEN が居ない"), "2026-12-21T09:00:00+09:00")
    assert line == "機械の確かめ `port_closed 8443` (2026-12-21T09:00:00+09:00): LISTEN が居ない"
