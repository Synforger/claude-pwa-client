"""The guard's script that moves a tier's folder into its parent's `_archive/` and back (`tier-archive.sh` of the guard
dispatcher). Called by `close_sequence` and `reopen_sequence`.

The script decides whether the folder may move (uncommitted or unpushed work, a destination that exists, a folder that
is no tier, a claude running under it) and answers with one line of JSON, `{"from", "to", "refused", "lines_naming_old_path",
"stops_first"}`, for a real run and for `--dry-run` alike (the look counts the running claudes in `stops_first` and does not
refuse for them; the real run does, so the tabs are stopped first). This file only runs it and reads that line; it judges nothing. The script
is looked for under the platform root (`tools/guard-dispatcher/scripts/tier-archive.sh`); a machine without it
answers `tier_close_unavailable`, and nothing runs.

The script reads a `CLAUDE_CODE_SESSION_ID` in its environment as a call from a Claude Code tool, and then asks for a
message the operator typed in that conversation. The backend calls it for the operator's own door, so the variable is left
out of the script's environment (`WITHHELD_VARIABLES`): a backend restarted from a tab's shell would carry that tab's.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

from backend._common.paths import PLATFORM_ROOT

logger = logging.getLogger(__name__)

SCRIPT_RELATIVE = Path("tools") / "guard-dispatcher" / "scripts" / "tier-archive.sh"
#: How long the script gets: it moves a folder and counts the lines that name it, and a folder with a long history is slow to look at
RUN_TIMEOUT_SEC = 120.0
#: Left out of the script's environment: with it, the script would take the backend for a Claude Code tool call
WITHHELD_VARIABLES = ("CLAUDE_CODE_SESSION_ID",)


@dataclass(frozen=True)
class GuardAnswer:
    """What the guard's script answered: where the folder is and would go, why it refused (None when it did not), and how many
    lines of the operator's screens name the old path. `stops_first` is how many claudes run under the folder now (the look counts
    them and does not refuse; the real run refuses with `running_claude`, so the tabs are stopped first)."""

    source: str | None
    destination: str | None
    refused: str | None
    lines_naming_old_path: int
    stops_first: int = 0


def script_path() -> Path | None:
    """The guard's script on this machine, None when there is no platform root or no such file."""
    if PLATFORM_ROOT is None:
        return None
    path = PLATFORM_ROOT / SCRIPT_RELATIVE
    return path if path.is_file() else None


def is_available() -> bool:
    """Whether this machine has the guard's script."""
    return script_path() is not None


async def archive(tier_folder: str, evidence: str, *, dry_run: bool) -> GuardAnswer:
    """Move the folder `tier_folder` (from the platform root) into the `_archive/` of the folder above it, or ask what the move
    would do (`dry_run`). `evidence` is `operator-door` or `operator-said`."""
    words = ["--tier", tier_folder, "--evidence", evidence, *(["--dry-run"] if dry_run else [])]
    return await _run(words)


async def restore(archived_folder: str, evidence: str) -> GuardAnswer:
    """Move a folder that is in an `_archive/` back to where it came from. `evidence` is `operator-door` or `operator-said`."""
    return await _run(["--restore", archived_folder, "--evidence", evidence])


async def _run(words: list[str]) -> GuardAnswer:
    script = script_path()
    if script is None:
        return GuardAnswer(None, None, "the guard's tier-archive script is not on this machine", 0)
    return await asyncio.to_thread(_call, script, words)


def _call(script: Path, words: list[str]) -> GuardAnswer:
    try:
        done = subprocess.run(["bash", str(script), *words], capture_output=True, text=True, errors="replace",
                              timeout=RUN_TIMEOUT_SEC, check=False, env=script_environment())
    except (OSError, subprocess.TimeoutExpired) as error:
        logger.warning("tier-archive did not finish: %s", type(error).__name__)
        return GuardAnswer(None, None, f"the guard's script did not finish ({type(error).__name__})", 0)
    answer = _read_answer(done.stdout)
    if answer is not None:
        return answer
    logger.warning("tier-archive gave no answer exit=%s", done.returncode)
    return GuardAnswer(None, None, f"the guard's script gave no answer (exit {done.returncode})", 0)


def script_environment() -> dict[str, str]:
    """The backend's environment without `WITHHELD_VARIABLES`."""
    return {name: value for name, value in os.environ.items() if name not in WITHHELD_VARIABLES}


def _read_answer(output: str) -> GuardAnswer | None:
    """The answer in the last line of `output` that is a JSON object, None when there is none."""
    for line in reversed([line.strip() for line in output.splitlines() if line.strip()]):
        try:
            value = json.loads(line)
        except ValueError:
            continue
        if isinstance(value, dict) and "refused" in value:
            refused = value.get("refused")
            count = value.get("lines_naming_old_path")
            running = value.get("stops_first")
            return GuardAnswer(source=value.get("from") if isinstance(value.get("from"), str) else None,
                               destination=value.get("to") if isinstance(value.get("to"), str) else None,
                               refused=str(refused) if refused else None,
                               lines_naming_old_path=count if isinstance(count, int) and count > 0 else 0,
                               stops_first=running if isinstance(running, int) and running > 0 else 0)
    return None
