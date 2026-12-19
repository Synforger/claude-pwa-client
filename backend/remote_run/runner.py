"""Run a command for the other machine: fetch the commit, give the run a worktree, run the command at a low priority with its
output in one log, take the worktree away, and keep what came of it.

A run lives in this backend's process. A state file that still says `running` when no run of this process holds it was
left by a backend that stopped, and is read as `lost`. Called by `routes/remote_run.py`.
"""
from __future__ import annotations

import asyncio
import logging
import signal
from dataclasses import replace
from pathlib import Path

from backend.remote_run import guard_check, request_judgement, run_state, worktree
from backend.remote_run.request_judgement import RunRequest
from backend.remote_run.run_state import RunState

logger = logging.getLogger(__name__)

#: The exit code a shell gives a command that cannot be started
CANNOT_START_EXIT_CODE = 127
#: What a command that a signal ended is given as, the way a shell shows it (128 + the signal)
SIGNAL_EXIT_BASE = 128

NOT_STARTED = "remote_run_not_started"
DUPLICATE = "remote_run_duplicate"

#: The worktree of each run this process holds → its run id; and the tasks, kept so that none is dropped while it runs
_held: dict[Path, str] = {}
_tasks: dict[str, asyncio.Task] = {}


class NotStarted(Exception):
    """The run could not begin: nothing was run. `code` and the message are the answer's."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


async def start(request: RunRequest, clone: Path, check: list[str]) -> str:
    """Fetch the commit and open the worktree, ask this machine's guard (`check` = the words of `remote_run_check`) about the
    command, then begin it in the background. → the run id.
    `NotStarted` when this run is already going (the same label at the same commit), git failed, the commit has no folder `cwd`,
    or the guard refused the command or gave no answer that can be read (the worktree is taken away again; nothing was run)."""
    if not (clone / ".git").exists():
        raise NotStarted(NOT_STARTED, f"この機械に {clone.name} の clone がありません")
    try:
        sha = await asyncio.to_thread(worktree.fetch_and_resolve, clone, request.ref)
    except worktree.GitFailed as error:
        raise NotStarted(NOT_STARTED, str(error)) from None
    path = worktree.worktree_path(clone, request.label, sha)
    if path in _held:
        raise NotStarted(DUPLICATE, f"同じ label と commit の流しが走っています: {request.label} {sha[:request_judgement.SHORT_SHA_LENGTH]}")
    await asyncio.to_thread(run_state.prune)
    run_id = run_state.new_run_id()
    _held[path] = run_id  # nothing awaits between the check above and this line, so two requests never both pass
    try:
        await asyncio.to_thread(worktree.add, clone, path, sha)
    except worktree.GitFailed as error:
        del _held[path]
        raise NotStarted(NOT_STARTED, str(error)) from None
    if request.cwd is not None and not worktree.is_folder_in(path, request.cwd):
        await _give_up(clone, path)
        raise NotStarted(request_judgement.BAD_CWD, f"その commit に folder がありません: {request.cwd}")
    try:
        refusal = await guard_check.judge(check, request, (path / request.cwd if request.cwd else path).resolve(), run_id)
    except asyncio.CancelledError:
        await _give_up(clone, path)
        raise
    if refusal is not None:
        await _give_up(clone, path)
        raise NotStarted(refusal.code, refusal.message)
    state = RunState(run_id, request.repo, sha, request.label, list(request.command), run_state.RUNNING, None,
                     str(run_state.log_path_of(run_id)), request.cwd)
    run_state.save(state)
    _tasks[run_id] = asyncio.create_task(_run(state, request, clone, path))
    return run_id


def current(run_id: str) -> RunState | None:
    """The run `run_id` as it is now, or None when this machine knows no such run. A run that the file says is going and that
    this process does not hold is `lost`, and is kept so."""
    state = run_state.load(run_id)
    if state is not None and state.state == run_state.RUNNING and run_id not in _held.values():
        state = replace(state, state=run_state.LOST)
        run_state.save(state)
    return state


async def _give_up(clone: Path, path: Path) -> None:
    """Take away the worktree of a run that did not begin, and let the same label and commit begin again."""
    try:
        await asyncio.to_thread(worktree.remove, clone, path)
    except worktree.GitFailed as error:
        logger.warning("remote run: the worktree could not be taken away: %s", error)
    del _held[path]


async def _run(state: RunState, request: RunRequest, clone: Path, path: Path) -> None:
    exit_code = CANNOT_START_EXIT_CODE
    try:
        exit_code = await _command_exit_code(state, request, path)
    finally:
        try:
            await asyncio.to_thread(worktree.remove, clone, path)
        except worktree.GitFailed as error:
            logger.warning("remote run %s: the worktree could not be taken away: %s", state.run_id, error)
        run_state.save(replace(state, state=run_state.DONE, exit_code=exit_code))
        _held.pop(path, None)
        _tasks.pop(state.run_id, None)
        logger.info("remote run %s: repo=%s label=%s exit=%s", state.run_id, state.repo, request.label, exit_code)


async def _command_exit_code(state: RunState, request: RunRequest, path: Path) -> int:
    heavy_run = path / request_judgement.HEAVY_RUN_PATH
    argv = request_judgement.command_line(request.label, request.command, heavy_run=str(heavy_run) if heavy_run.is_file() else None)
    folder = path / request.cwd if request.cwd else path
    with open(state.log_path, "wb") as log:
        try:
            process = await asyncio.create_subprocess_exec(*argv, cwd=folder, stdin=asyncio.subprocess.DEVNULL, stdout=log,
                                                           stderr=asyncio.subprocess.STDOUT)
        except OSError as error:
            log.write(f"remote-run: the command could not be started: {error}\n".encode())
            return CANNOT_START_EXIT_CODE
        try:
            code = await process.wait()
        except asyncio.CancelledError:
            process.send_signal(signal.SIGKILL)
            raise
    return code if code >= 0 else SIGNAL_EXIT_BASE - code
