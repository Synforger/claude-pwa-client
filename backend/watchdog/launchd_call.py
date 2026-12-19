"""Wakes the backend's launchd job with `launchctl`. Called by watch_run."""
from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path

# `launchctl kickstart -k` returns once the job is started again; a call that takes longer than this is given up.
LAUNCHCTL_TIMEOUT_SEC = 30.0
EXIT_NOT_RUN = -1
_DETAIL_CHARS = 200


@dataclass(frozen=True)
class WakeResult:
    """The command that woke the job, whether the job was in launchd before it, and how the command ended."""

    command: tuple[str, ...]
    was_loaded: bool
    exit_code: int
    detail: str = ""


def wake_job(*, launchctl: str, uid: int, label: str) -> WakeResult:
    """Start the job again with `kickstart -k`, or load it with `bootstrap` when launchd does not know it."""
    domain = f"gui/{uid}"
    target = f"{domain}/{label}"
    was_loaded = _run((launchctl, "print", target)).exit_code == 0
    if was_loaded:
        command = (launchctl, "kickstart", "-k", target)
    else:
        plist = Path.home() / "Library" / "LaunchAgents" / f"{label}.plist"
        command = (launchctl, "bootstrap", domain, str(plist))
    result = _run(command)
    return WakeResult(command, was_loaded, result.exit_code, result.detail)


@dataclass(frozen=True)
class _Ended:
    exit_code: int
    detail: str


def _run(command: tuple[str, ...]) -> _Ended:
    try:
        done = subprocess.run(command, capture_output=True, text=True, timeout=LAUNCHCTL_TIMEOUT_SEC, check=False)
    except (OSError, subprocess.SubprocessError) as error:
        return _Ended(EXIT_NOT_RUN, f"{type(error).__name__}: {error}"[:_DETAIL_CHARS])
    return _Ended(done.returncode, done.stderr.strip()[:_DETAIL_CHARS])
