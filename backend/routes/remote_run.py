"""The doors of `tabs remote-run` (`docs/reference/remote-run.md`): run a command on the other machine at a commit that is pushed.

`POST /remote-runs/{machine}` and `GET /remote-runs/{machine}/{run_id}` are called by `tabs remote-run` on this machine and hand
the request to the other machine (`backend/remote_run/relay.py`). The doors under `/agent-messages/remote-runs` are the receiving
end: they answer the configured other machine only, and are the ones the other machine's backend calls. The work is
`backend/remote_run/`; this file reads the request and gives the answer.
"""
from __future__ import annotations

import asyncio

from fastapi import APIRouter, Body, Request

from backend._common import config as _config
from backend._common.errors import raise_error
from backend._common.local_door import require_this_machine
from backend.remote_run import guard_judgement, relay, repo_list, request_judgement, run_state, runner
from backend.remote_run.request_judgement import Refusal
from backend.routes.agent_messages import require_peer

router = APIRouter()

LOCAL_ONLY = "remote_run_local_only"
NOT_ACCEPTED = "remote_run_not_accepted"
UNKNOWN_RUN = "remote_run_unknown"
#: The status of a run that could not begin, by its code; any other is 502
_STATUS_OF = {runner.DUPLICATE: 409, request_judgement.BAD_CWD: 400, guard_judgement.GUARD_REFUSED: 403,
              guard_judgement.GUARD_FAILED: 503}


# --- the doors of this machine's programs ---


@router.post("/remote-runs/{machine}", status_code=202)
async def post_remote_run(request: Request, machine: str, body: dict = Body(...)) -> dict:
    """Ask `machine` to run `body` = `{repo, ref, label, command}`. → `{run_id}` as the other machine answered it, or its
    refusal as it was given."""
    require_this_machine(request, LOCAL_ONLY)
    return await relay.start(machine, body)


@router.get("/remote-runs/{machine}/{run_id}")
async def get_remote_run(request: Request, machine: str, run_id: str) -> dict:
    """How the run `run_id` goes on `machine`: `{state: running|done|lost, exit_code, tail, log_path}`."""
    require_this_machine(request, LOCAL_ONLY)
    return await relay.read(machine, run_id)


# --- the receiving end: the other machine's backend calls these on the machine that runs the command ---


@router.post("/agent-messages/remote-runs", status_code=202)
async def post_relayed_remote_run(request: Request, body: dict = Body(...)) -> dict:
    """Run a command at a commit for the other machine. Refused (400) when the repository is not in the platform's list, the commit
    or the label is not of the form, the command is empty, or `cwd` is not a folder of the commit inside its root (400);
    refused (409 `remote_run_duplicate`, 502 `remote_run_not_started`) when it could not begin; refused (403 `remote_run_not_accepted`)
    on a machine whose configuration has no `remote_run_check`. This machine's guard is asked about the command once the worktree is
    cut: it refuses with 403 `remote_run_guard_refused`, and gives no answer that can be read with 503 `remote_run_guard_failed`; no
    command was run for these. → `{run_id}` once the commit is checked out and the command is going."""
    require_peer(request)
    check = _config.REMOTE_RUN_CHECK
    if not check:
        raise_error(403, NOT_ACCEPTED, "この機械は別の機械からの流しを受けない設定です (remote_run_check)")
    repos = repo_list.known_repos()
    judged = request_judgement.judge(body, repos)
    if isinstance(judged, Refusal):
        raise_error(400, judged.code, judged.message)
    try:
        run_id = await runner.start(judged, repos[judged.repo], check)
    except runner.NotStarted as error:
        raise_error(_STATUS_OF.get(error.code, 502), error.code, str(error))
    return {"run_id": run_id}


@router.get("/agent-messages/remote-runs/{run_id}")
async def get_relayed_remote_run(request: Request, run_id: str) -> dict:
    """How the run goes here: `{state: running|done|lost, exit_code, tail, log_path}`. `lost` for a run that a stop of this backend
    ended; the tail (the last 200 lines of the log) comes with `done` and `lost`."""
    require_peer(request)
    state = runner.current(run_id)
    if state is None:
        raise_error(404, UNKNOWN_RUN, f"その id の流しはありません: {run_id}", id=run_id)
    tail = "" if state.state == run_state.RUNNING else await asyncio.to_thread(run_state.tail, state.log_path)
    return {"state": state.state, "exit_code": state.exit_code, "tail": tail, "log_path": state.log_path}
