"""The guard's judgement of which paths this tab may read, for the commands of `tabs ide` that return paths of files
the tab did not name (references, calls, found files, breakpoints, the frames of a debugger). A command leaves out the
paths the judgement refuses and counts them in `dropped`. Imported by the files of those commands in this folder.

The judgement is the guard's own (`area-guard.py may-read`), asked as the tab's work folder: the agent's folder, and in
it the tab's tier. It is not asked in the backend: it belongs to the tab that runs the command.
"""
from __future__ import annotations

import os
import subprocess
from collections.abc import Sequence
from pathlib import Path

GUARD_SCRIPT = Path("~/.git-hooks/agent-hooks/claude-code/area-guard.py").expanduser()
#: Paths handed to the guard in one call, so that a long list never meets the limit of a command line.
PATHS_PER_CALL = 500
#: How long the guard may take for one call.
GUARD_TIMEOUT_SEC = 30.0


def readable(paths: Sequence[str]) -> tuple[list[str], int]:
    """The paths of `paths` this tab may read, in their order, and how many were left out. Every path is left out when
    the judgement cannot be asked (no guard on this machine, no agent folder, the guard failed) or answers in a way
    that does not name the refused paths."""
    folder = _work_folder()
    if folder is None or not GUARD_SCRIPT.is_file():
        return [], len(paths)
    kept: list[str] = []
    for start in range(0, len(paths), PATHS_PER_CALL):
        asked = list(paths[start:start + PATHS_PER_CALL])
        refused = _refused(folder, asked)
        kept += [path for path in asked if refused is not None and path not in refused]
    return kept, len(paths) - len(kept)


def _work_folder() -> Path | None:
    agent = os.environ.get("AGENT_ROOT")
    if not agent:
        return None
    tier = os.environ.get("AGENT_TIER", "")
    return Path(agent).expanduser() if tier in ("", "normal") else Path(agent).expanduser() / tier


def _refused(folder: Path, asked: list[str]) -> set[str] | None:
    """The paths of `asked` the guard refuses; None when its answer cannot be trusted, which refuses them all."""
    try:
        done = subprocess.run(
            ["python3", str(GUARD_SCRIPT), "may-read", *asked], capture_output=True, text=True,
            timeout=GUARD_TIMEOUT_SEC, env={**os.environ, "GUARD_WORK_FOLDER": str(folder)})
    except (OSError, subprocess.SubprocessError):
        return None
    if done.returncode == 0:
        return set()
    lines = done.stderr.splitlines()
    if done.returncode != 1 or not lines or any(line not in asked for line in lines):
        return None
    return set(lines)
