"""What a run is, and where it is kept: `<state>/remote-runs/<run id>.json` and its log `<run id>.log`.

The file is written whole or not at all, so a backend that stops in the middle of a write leaves the state before it. Called by
`runner.py` (it writes) and `routes/remote_run.py` (it reads, through the runner).
"""
from __future__ import annotations

import json
import os
import re
import time
import uuid
from dataclasses import asdict, dataclass
from pathlib import Path

from backend._common import paths

RUNNING = "running"
DONE = "done"
LOST = "lost"
#: How many lines of the log the answer carries
TAIL_LINES = 200
#: How far back from the end of the log the tail looks: a line is far shorter than this on average, and a log of one
#: endless line is cut to what fits
TAIL_READ_BYTES = 256 * 1024
RUN_ID_PATTERN = re.compile(r"^[0-9a-f]{32}$")
#: How long the state and the log of a run are kept after they were last written (= the caller reads them within its wait)
KEEP_SEC = 7 * 24 * 60 * 60


@dataclass(frozen=True)
class RunState:
    """One run: what was asked, the state (`running`, `done` with its exit code, or `lost`) and where the log is."""

    run_id: str
    repo: str
    ref: str
    label: str
    command: list[str]
    state: str
    exit_code: int | None
    log_path: str
    cwd: str | None = None


def runs_dir() -> Path:
    """The folder of the states and logs (= read where it is used, so that a test can point it elsewhere)."""
    return paths.DATA_DIR / "remote-runs"


def new_run_id() -> str:
    return uuid.uuid4().hex


def log_path_of(run_id: str) -> Path:
    return runs_dir() / f"{run_id}.log"


def save(state: RunState) -> None:
    """Write the state whole (a new file, then renamed over the old)."""
    folder = runs_dir()
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    target = folder / f"{state.run_id}.json"
    scratch = target.with_suffix(".json.tmp")
    scratch.write_text(json.dumps(asdict(state), ensure_ascii=False), encoding="utf-8")
    os.replace(scratch, target)


def load(run_id: str) -> RunState | None:
    """The state kept for `run_id`, or None when there is none (or it is not a run id, or the file cannot be read)."""
    if not RUN_ID_PATTERN.match(run_id):
        return None
    try:
        return RunState(**json.loads((runs_dir() / f"{run_id}.json").read_text(encoding="utf-8")))
    except (OSError, ValueError, TypeError):
        return None


def tail(log_path: str) -> str:
    """The last `TAIL_LINES` lines of the log, or nothing when it cannot be read."""
    try:
        with open(log_path, "rb") as log:
            log.seek(0, os.SEEK_END)
            log.seek(max(0, log.tell() - TAIL_READ_BYTES))
            text = log.read().decode("utf-8", errors="replace")
    except OSError:
        return ""
    return "\n".join(text.splitlines()[-TAIL_LINES:])


def prune(now: float | None = None) -> None:
    """Take away the states and logs of the runs last written `KEEP_SEC` ago or more, except a state that still says `running`
    (= read as `lost` first). A file that cannot be read or removed is left."""
    folder = runs_dir()
    if not folder.is_dir():
        return
    limit = (time.time() if now is None else now) - KEEP_SEC
    for path in folder.iterdir():
        run_id = path.name.split(".", 1)[0]
        if not RUN_ID_PATTERN.match(run_id) or path.suffix not in (".json", ".log"):
            continue
        state = load(run_id)
        try:
            if path.stat().st_mtime < limit and (state is None or state.state != RUNNING):
                path.unlink()
        except OSError:
            continue
