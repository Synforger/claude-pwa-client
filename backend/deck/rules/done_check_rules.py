"""What a request's `done_check` may say and how it is judged, pure: the kinds of check there are (`vm_stopped`, `process_gone`, `port_closed`, `branch_gone`),
how a line is read into a check (`parse_check`), what a write of the field is refused for (`check_problems`), the command each kind runs (`command_of`: a list, never a
shell line) and what its output means (`judge_*`). The line is never run as written: only a kind from the list, with the number of arguments it takes, is run, so a
tab that may write a row cannot make the machine run anything it likes. Used by `rules/required_fields.py`, `doors/check_probe.py` and `service/check_service.py`.
"""
from __future__ import annotations

import shlex
from dataclasses import dataclass

from backend.deck.item import Item
from backend.deck.vocabulary import OPERATOR, Level

VM_STOPPED = "vm_stopped"
PROCESS_GONE = "process_gone"
PORT_CLOSED = "port_closed"
BRANCH_GONE = "branch_gone"
# How many arguments each kind takes: a VM's name or UUID, the file that holds a pid, a port, a repository's path and a branch.
ARGUMENT_COUNTS: dict[str, int] = {VM_STOPPED: 1, PROCESS_GONE: 1, PORT_CLOSED: 1, BRANCH_GONE: 2}
# What `utmctl status` prints for a machine that is off.
VM_STOPPED_WORD = "stopped"
PORT_MAX = 65535
# The exit code `git ls-remote --exit-code` gives when no ref matches, and the one `lsof` gives when nothing is found.
GIT_NO_MATCH_CODE = 2
LSOF_NO_MATCH_CODE = 1


@dataclass(frozen=True, slots=True)
class DoneCheck:
    """A check read from its line: `kind` is one of `ARGUMENT_COUNTS` and `arguments` are the words after it."""

    kind: str
    arguments: tuple[str, ...]

    @property
    def line(self) -> str:
        """The check as one line, each argument quoted so that it reads back as the same check."""
        return " ".join([self.kind, *(shlex.quote(argument) for argument in self.arguments)])


@dataclass(frozen=True, slots=True)
class Verdict:
    """What looking at a check found: `met` when what it names is as the check says, and `detail` the one line of what was seen (it goes into the proof of the closed row).
    A check that could not be looked at is not met, and `detail` says why."""

    met: bool
    detail: str


def parse_check(text: str) -> DoneCheck | str:
    """The check a line says, or the reason it is not one (`unreadable`, `unknown_kind`, `argument_count`, `argument_form`)."""
    try:
        words = shlex.split(text)
    except ValueError:
        return "unreadable"
    if not words or words[0] not in ARGUMENT_COUNTS:
        return "unknown_kind"
    kind, arguments = words[0], tuple(words[1:])
    if len(arguments) != ARGUMENT_COUNTS[kind]:
        return "argument_count"
    if not all(_argument_is_fit(kind, position, argument) for position, argument in enumerate(arguments)):
        return "argument_form"
    return DoneCheck(kind, arguments)


def check_problems(item: Item) -> list[str]:
    """`invalid_check:<reason>` for a `done_check` that is not one of the kinds with its arguments, and for one on a row that is not a request made for the operator
    (a subtask whose assignee is the operator). Empty for a row with no check."""
    if item.done_check is None:
        return []
    if item.level is not Level.SUBTASK or item.assignee != OPERATOR:
        return ["invalid_check:operator_request_only"]
    found = parse_check(item.done_check)
    return [f"invalid_check:{found}"] if isinstance(found, str) else []


def command_of(check: DoneCheck, *, remote: bool = False) -> list[str]:
    """The command a kind runs, as a list for `subprocess` (no shell). `process_gone` runs none (it reads a file and asks the system about a pid). `branch_gone` runs two:
    the local one, and with `remote` the one that asks `origin`."""
    if check.kind == VM_STOPPED:
        return ["utmctl", "status", check.arguments[0]]
    if check.kind == PORT_CLOSED:
        return ["lsof", "-nP", f"-iTCP:{check.arguments[0]}", "-sTCP:LISTEN", "-t"]
    if check.kind == BRANCH_GONE:
        repo, branch = check.arguments
        if remote:
            return ["git", "-C", repo, "ls-remote", "--exit-code", "--heads", "origin", f"refs/heads/{branch}"]
        return ["git", "-C", repo, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}"]
    raise ValueError(f"{check.kind} runs no command")


def judge_vm(output: str, exit_code: int) -> Verdict:
    """`utmctl status` printed `output`: met when it says the machine is stopped."""
    word = output.strip().lower()
    if exit_code != 0:
        return Verdict(False, f"utmctl status が終了コード {exit_code} を返した")
    return Verdict(word == VM_STOPPED_WORD, f"utmctl status = {word or '(空)'}")


def judge_port(output: str, exit_code: int) -> Verdict:
    """`lsof -t` on the port printed `output`: met when nothing listens (it exits 1 with no output then)."""
    listeners = output.split()
    if listeners:
        return Verdict(False, f"LISTEN が居る (pid {', '.join(listeners)})")
    if exit_code in (0, LSOF_NO_MATCH_CODE):
        return Verdict(True, "LISTEN が居ない")
    return Verdict(False, f"lsof が終了コード {exit_code} を返した")


def judge_branch(local_exit_code: int, remote_exit_code: int) -> Verdict:
    """The two looks at a branch: `rev-parse` exits 1 when the local branch is not there, `ls-remote --exit-code` exits `GIT_NO_MATCH_CODE` when `origin` has none. Met when both say so."""
    if local_exit_code not in (0, 1) or remote_exit_code not in (0, GIT_NO_MATCH_CODE):
        return Verdict(False, f"git が見られなかった (local={local_exit_code}, origin={remote_exit_code})")
    if local_exit_code == 0 or remote_exit_code == 0:
        where = " と ".join(name for name, code in (("local", local_exit_code), ("origin", remote_exit_code)) if code == 0)
        return Verdict(False, f"枝が {where} に在る")
    return Verdict(True, "local にも origin にも枝が無い")


def judge_process(pid_text: str | None, *, alive: bool | None) -> Verdict:
    """`process_gone`: `pid_text` is what the file holds (`None` when the file is not there) and `alive` whether that pid is a process now (`None` when it was not asked)."""
    if pid_text is None:
        return Verdict(True, "pid の file が無い")
    if alive is None:
        return Verdict(False, f"pid の file の中身が数でない: {pid_text.strip()[:40]}")
    return Verdict(not alive, f"pid {pid_text.strip()} は{'居る' if alive else '居ない'}")


def pid_of(text: str) -> int | None:
    """The pid a file's text holds (its first line, a positive number), or `None`."""
    first = text.strip().splitlines()[0].strip() if text.strip() else ""
    return int(first) if first.isdigit() and int(first) > 0 else None


def proof_line(check: DoneCheck, verdict: Verdict, seen_at: str) -> str:
    """The one line kept as the proof of a row the machine closed: the check, when it was looked at and what was seen."""
    return f"機械の確かめ `{check.line}` ({seen_at}): {verdict.detail}"


def _argument_is_fit(kind: str, position: int, argument: str) -> bool:
    """Whether one argument is of the form its kind wants: never an option for a command (a leading `-`) and never empty; a port is a number, a path is absolute or `~/`."""
    if not argument or argument.startswith("-"):
        return False
    if kind == PORT_CLOSED:
        return argument.isdigit() and 0 < int(argument) <= PORT_MAX
    if kind == PROCESS_GONE or (kind == BRANCH_GONE and position == 0):
        return argument.startswith(("/", "~/"))
    return True
