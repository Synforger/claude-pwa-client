"""`tabs remote-run`: run a command on the other machine at a commit that is pushed, and wait for it (`docs/reference/remote-run.md`).

    tabs remote-run <machine> --repo <name> --ref <commit> --label <label> [--timeout-minutes N] [--cwd <folder>] -- <command...>

`<machine>` is a key of the client's `agent_message_peers`. `--cwd` is a folder of the repository, relative to its root, that the
command runs in (the root when it is left out). This machine's backend hands the request to that machine's, which
fetches the commit, runs the command in a worktree of its own and takes the worktree away. The command reads this machine's
backend every `POLL_INTERVAL_SEC` seconds (never the other machine's) until the run is over.

When the run is over, the command ends with the exit code of the command that ran there, prints the last 200 lines of its log, and
ends its output with the line `remote-run log: <machine>:<the log's absolute path there>`. When the command could not be run
there, it prints one line on stderr, `remote-run: <exit code>: <reason>`, and ends with one of:

    NOT_STARTED (75)   nothing was run: the machine does not answer, the same label at the same commit is running, fetching
                       or the worktree failed there, or its guard gave no answer that can be read. The caller may run the command here
    REFUSED (77)       refused: the repository is not listed, the commit or the label is not of the form, the command is empty,
                       the folder is absolute, leaves the root or is not in the commit, the machine is not one of the peers, the
                       machine has no guard command for runs, or its guard refused the command
    LOST (70)          the run went missing: the other backend restarted, the machine stopped answering, or the wait ran out.
                       The caller may run the command again here

`tabs.py` reads the command word and hands the rest here with its way of calling the backend.
"""
from __future__ import annotations

import sys
import time
from collections.abc import Callable
from dataclasses import dataclass

from backend.remote_run import request_judgement
from backend.remote_run.request_judgement import Refusal

USAGE = ("tabs remote-run <machine> --repo <name> --ref <commit> --label <label> [--timeout-minutes N] [--cwd <folder>] "
         "-- <command...>")
NOT_STARTED = 75
REFUSED = 77
LOST = 70
USAGE_EXIT = 2
#: Seconds between two reads of the run, and how long the wait is unless `--timeout-minutes` says
POLL_INTERVAL_SEC = 10
DEFAULT_TIMEOUT_MINUTES = 120
#: How many reads in a row may get no answer before the run is given up as lost (= two minutes, longer than a backend's restart)
SILENT_READ_LIMIT = 12
#: How long this backend may take to answer a start (it waits for the other machine's fetch) and a read
START_TIMEOUT_SEC = 170
READ_TIMEOUT_SEC = 40
#: The statuses of a start that are a refusal (= the request is wrong); every other failure to start is `NOT_STARTED`
REFUSED_STATUSES = (400, 403, 422)
UNKNOWN_RUN = "remote_run_unknown"
OPTIONS = {"--repo": "repo", "--ref": "ref", "--label": "label", "--timeout-minutes": "timeout_minutes", "--cwd": "cwd"}

#: The backend's call: (path, form, method, timeout, body) → (HTTP status, JSON body); status 0 when nothing answered
Call = Callable[..., tuple[int, object]]


@dataclass(frozen=True)
class _Arguments:
    machine: str
    request: dict
    timeout_minutes: int


def run(argv: list[str], call: Call, *, sleep: Callable[[float], None] = time.sleep,
        monotonic: Callable[[], float] = time.monotonic) -> int:
    """Run `tabs remote-run` with `argv` (= the words after `remote-run`). → the exit code of the command that ran there, or one
    of `NOT_STARTED`, `REFUSED` and `LOST`; 2 when the words are not of the form."""
    arguments = _read(argv)
    if arguments is None:
        print(f"usage: {USAGE}", file=sys.stderr)
        return USAGE_EXIT
    judged = request_judgement.judge(arguments.request, None)
    if isinstance(judged, Refusal):
        return _stop(REFUSED, f"{judged.message} [{judged.code}]")
    status, body = call(f"/remote-runs/{arguments.machine}", method="POST", body=arguments.request, timeout=START_TIMEOUT_SEC)
    run_id = body.get("run_id") if isinstance(body, dict) else None
    if status not in (200, 202) or not isinstance(run_id, str):
        return _stop(REFUSED if status in REFUSED_STATUSES else NOT_STARTED, _reason(status, body))
    return _wait(arguments, run_id, call, sleep, monotonic)


def _read(argv: list[str]) -> _Arguments | None:
    """The machine, the request and the wait, or None when the words are not of the form."""
    if "--" not in argv or not argv or argv[0].startswith("-"):
        return None
    split = argv.index("--")
    words, command = argv[1:split], argv[split + 1:]
    values: dict[str, str] = {}
    for option, value in zip(words[::2], words[1::2]):
        if option not in OPTIONS or OPTIONS[option] in values:
            return None
        values[OPTIONS[option]] = value
    minutes = values.pop("timeout_minutes", str(DEFAULT_TIMEOUT_MINUTES))
    if len(words) % 2 or not {"repo", "ref", "label"} <= values.keys() or not minutes.isdigit() or int(minutes) < 1:
        return None
    return _Arguments(argv[0], {**values, "command": command}, int(minutes))


def _wait(arguments: _Arguments, run_id: str, call: Call, sleep: Callable[[float], None], monotonic: Callable[[], float]) -> int:
    deadline = monotonic() + arguments.timeout_minutes * 60
    silent_reads = 0
    while True:
        status, body = call(f"/remote-runs/{arguments.machine}/{run_id}", timeout=READ_TIMEOUT_SEC)
        answer = body if status == 200 and isinstance(body, dict) else {}
        if answer.get("state") == "done":
            _print_log(arguments.machine, answer)
            exit_code = answer.get("exit_code")
            return exit_code if isinstance(exit_code, int) else 1
        if answer.get("state") == "lost" or _code_of(body) == UNKNOWN_RUN:
            _print_log(arguments.machine, answer)
            return _stop(LOST, "the other machine's backend restarted and the run went with it")
        silent_reads = 0 if answer.get("state") == "running" else silent_reads + 1
        if silent_reads >= SILENT_READ_LIMIT:
            return _stop(LOST, f"{arguments.machine} has not answered for {silent_reads} reads: {_reason(status, body)}")
        if monotonic() >= deadline:
            return _stop(LOST, f"the run did not end within {arguments.timeout_minutes} minutes (it was not stopped there)")
        sleep(POLL_INTERVAL_SEC)


def _print_log(machine: str, answer: dict) -> None:
    """The tail of the log, and the line that says where the whole log is."""
    if answer.get("tail"):
        print(answer["tail"])
    if answer.get("log_path"):
        print(f"remote-run log: {machine}:{answer['log_path']}")


def _code_of(body: object) -> str | None:
    detail = body.get("detail") if isinstance(body, dict) else None
    return detail.get("code") if isinstance(detail, dict) else None


def _reason(status: int, body: object) -> str:
    detail = body.get("detail") if isinstance(body, dict) else None
    if isinstance(detail, dict) and detail.get("message"):
        return f"{detail['message']} [{detail.get('code', status)}]"
    return f"the backend answered {status}" if status else "the backend did not answer"


def _stop(exit_code: int, reason: str) -> int:
    print(f"remote-run: {exit_code}: {reason}", file=sys.stderr)
    return exit_code
