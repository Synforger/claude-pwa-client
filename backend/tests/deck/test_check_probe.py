"""The look at the machine for a check: which command each kind runs, how its answer is judged, and that a tool that cannot be run leaves the check not met. The commands are replaced by
a function that answers from a table, so no test asks a real VM, port or repository."""
from __future__ import annotations

from pathlib import Path

from backend.deck.doors import check_probe
from backend.deck.doors.check_probe import CommandResult
from backend.deck.rules.done_check_rules import DoneCheck


class Machine:
    """Answers each command from `answers` (the words of the command joined by a space) and writes down what it was asked."""

    def __init__(self, **answers: CommandResult) -> None:
        self.answers = {key.replace("__", " "): value for key, value in answers.items()}
        self.asked: list[list[str]] = []

    def run(self, command: list[str]) -> CommandResult:
        self.asked.append(command)
        return self.answers.get(" ".join(command), CommandResult("", None))


def test_a_stopped_vm_meets_its_check_and_a_running_one_does_not() -> None:
    check = DoneCheck("vm_stopped", ("Windows 11",))
    stopped = Machine(**{"utmctl__status__Windows 11": CommandResult("stopped\n", 0)})
    assert check_probe.look(check, run=stopped.run).met and stopped.asked == [["utmctl", "status", "Windows 11"]]
    started = Machine(**{"utmctl__status__Windows 11": CommandResult("started\n", 0)})
    assert not check_probe.look(check, run=started.run).met


def test_a_tool_that_cannot_be_run_leaves_the_check_not_met_and_says_so() -> None:
    verdict = check_probe.look(DoneCheck("vm_stopped", ("x",)), run=Machine().run)
    assert not verdict.met and "utmctl" in verdict.detail
    assert not check_probe.look(DoneCheck("port_closed", ("80",)), run=Machine().run).met
    assert not check_probe.look(DoneCheck("branch_gone", ("/r", "b")), run=Machine().run).met


def test_a_port_with_no_listener_is_closed() -> None:
    machine = Machine(**{"lsof__-nP__-iTCP:8443__-sTCP:LISTEN__-t": CommandResult("", 1)})
    assert check_probe.look(DoneCheck("port_closed", ("8443",)), run=machine.run).met


def test_a_branch_is_gone_after_two_looks_one_in_the_repo_and_one_at_origin() -> None:
    check = DoneCheck("branch_gone", ("/repo", "feature/x"))
    machine = Machine(**{"git__-C__/repo__rev-parse__--verify__--quiet__refs/heads/feature/x": CommandResult("", 1),
                         "git__-C__/repo__ls-remote__--exit-code__--heads__origin__refs/heads/feature/x": CommandResult("", 2)})
    assert check_probe.look(check, run=machine.run).met and len(machine.asked) == 2
    still_at_origin = Machine(**{"git__-C__/repo__rev-parse__--verify__--quiet__refs/heads/feature/x": CommandResult("", 1),
                                 "git__-C__/repo__ls-remote__--exit-code__--heads__origin__refs/heads/feature/x": CommandResult("abc\trefs/heads/feature/x\n", 0)})
    verdict = check_probe.look(check, run=still_at_origin.run)
    assert not verdict.met and "origin" in verdict.detail


def test_a_process_whose_pid_file_is_gone_is_gone_and_one_whose_pid_is_alive_is_not(tmp_path: Path) -> None:
    pid_file = tmp_path / "vm.pid"
    check = DoneCheck("process_gone", (str(pid_file),))
    assert check_probe.look(check, pid_exists=lambda pid: True).met
    pid_file.write_text("4242\n", encoding="utf-8")
    assert not check_probe.look(check, pid_exists=lambda pid: pid == 4242).met
    assert check_probe.look(check, pid_exists=lambda pid: False).met
    pid_file.write_text("garbage", encoding="utf-8")
    assert not check_probe.look(check, pid_exists=lambda pid: False).met
