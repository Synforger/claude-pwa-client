"""What one run of the watchdog is told: where to look, what to wake, and how long is too long. Held by watch_args and watch_run."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

# A backend that has not answered for this long is read as standing still, and a backend just woken is let alone for as
# long (a start that is not over is not a stall). With launchd's looks 60 s apart the silence is first seen up to 60 s
# after the backend stood still, so 120 s puts the wake within 180 s of it; the backend takes about a minute to come up
# on the slowest machine measured.
STALL_SEC_DEFAULT = 120.0
# One answer is waited for this long; the backend answers in a few milliseconds when it is well.
TIMEOUT_SEC_DEFAULT = 10.0
LAUNCHCTL_DEFAULT = "/bin/launchctl"


@dataclass(frozen=True)
class WatchConfig:
    """The place to look (`url`), the launchd job to wake (`label`), where the state is kept, and the two times."""

    url: str
    label: str
    state_file: Path
    launchctl: str = LAUNCHCTL_DEFAULT
    stall_sec: float = STALL_SEC_DEFAULT
    timeout_sec: float = TIMEOUT_SEC_DEFAULT
