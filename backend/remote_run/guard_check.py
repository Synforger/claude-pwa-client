"""Ask this machine's guard about a run before its command is started: run the command `remote_run_check` names, give it the
run as a `Bash` call on its standard input and the folder it works in, and read its answer (`guard_judgement.py`).

A guard that does not start, does not end in `GUARD_TIMEOUT_SEC`, or whose answer cannot be read refuses the run too. Called by
`runner.py`.
"""
from __future__ import annotations

import logging
import os
import subprocess
from pathlib import Path

from backend._internal.check_process import run_check_process
from backend.remote_run import guard_judgement
from backend.remote_run.guard_judgement import GuardAnswer
from backend.remote_run.request_judgement import Refusal, RunRequest

logger = logging.getLogger(__name__)

#: How long the guard may take to answer
GUARD_TIMEOUT_SEC = 30.0


async def judge(check: list[str], request: RunRequest, folder: Path, run_id: str) -> Refusal | None:
    """Ask the guard `check` (= the words of `remote_run_check`) whether `request` may run in `folder` (the folder of its worktree
    that it runs in). → None when it may, else the refusal."""
    argv = [os.path.expanduser(word) for word in check]
    environment = {**os.environ, guard_judgement.WORK_FOLDER_VARIABLE: str(folder)}
    try:
        done = await run_check_process(argv, GUARD_TIMEOUT_SEC, stdin_text=guard_judgement.guard_input(request, folder, run_id),
                                       env=environment)
    except subprocess.TimeoutExpired:
        return guard_judgement.read_answer(GuardAnswer(None, "", f"{GUARD_TIMEOUT_SEC:.0f} 秒で終わりませんでした"))
    except OSError as error:
        logger.warning("remote run %s: the guard could not be started: %s", run_id, error)
        return guard_judgement.read_answer(GuardAnswer(None, "", "起動できませんでした"))
    lines = [line.strip() for line in done.stderr.splitlines() if line.strip()]
    return guard_judgement.read_answer(GuardAnswer(done.returncode, done.stdout, lines[-1] if lines else ""))
