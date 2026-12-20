"""The one command a `peer-update` runs on this machine: start the platform's update service through launchd.

Called by `routes/peer_update.py`. The command is fixed: nothing the other machine sends reaches it. Without `-k`, a service
that is already running is left alone (= launchd answers 0 and starts nothing), so a call during an update is harmless. Before
it, the rerun mark of the platform (`rerun_mark_path`) is set to now: the platform's update runs once more at the end of a run
that began before the mark, so a merge that landed after that run fetched is still taken in at once.
"""
from __future__ import annotations

import logging
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

from backend._common import paths

logger = logging.getLogger(__name__)

LAUNCHCTL = "/bin/launchctl"
#: The launchd label of the platform's update service (`manifest`'s `platform update`).
UPDATE_LABEL = "com.synforger.platform-update"
#: What launchctl answers for a label that is not loaded in the user's domain (`Could not find service`).
NO_SERVICE_EXIT_CODE = 113
#: Shorter than the caller's wait (`relay.CALL_TIMEOUT_SEC`), so that a launchctl that hangs is answered as a failure, not left unanswered.
KICKSTART_TIMEOUT_SEC = 5.0
#: Where the platform keeps its state, under its root (`AGENT_PLATFORM_ROOT`, else `~/agent-platform`).
DEFAULT_PLATFORM_ROOT = Path.home() / "agent-platform"
#: The mark the platform's update reads at the end of a run: newer than the run's start asks for one more run.
RERUN_MARK = ("state", "platform", "update-rerun")


@dataclass(frozen=True)
class Kicked:
    """How the start went. `exit_code` is launchctl's, or None when the command could not be run or did not end in time;
    `message` is what it said (empty when it said nothing)."""

    exit_code: int | None
    message: str

    @property
    def started(self) -> bool:
        return self.exit_code == 0

    @property
    def no_service(self) -> bool:
        return self.exit_code == NO_SERVICE_EXIT_CODE


def kickstart_command() -> list[str]:
    """The command's words: the service of the user that runs this backend, never killed (no `-k`)."""
    return [LAUNCHCTL, "kickstart", f"gui/{os.getuid()}/{UPDATE_LABEL}"]


def rerun_mark_path() -> Path:
    """The platform's rerun mark: `<platform root>/state/platform/update-rerun`."""
    return (paths.PLATFORM_ROOT or DEFAULT_PLATFORM_ROOT).joinpath(*RERUN_MARK)


def mark_rerun() -> bool:
    """Make the rerun mark, or set its time to now. → whether it was set. Only inside a platform's state folder that is there
    (= nothing is made on a machine without the platform); a mark that cannot be set is logged and the start still goes."""
    mark = rerun_mark_path()
    if not mark.parent.is_dir():
        logger.warning("peer-update: no platform state folder for the rerun mark %s", mark)
        return False
    try:
        mark.touch(exist_ok=True)
        os.utime(mark, None)
    except OSError as error:
        logger.warning("peer-update: the rerun mark %s could not be set: %s", mark, error)
        return False
    return True


def kick() -> Kicked:
    """Set the rerun mark (`mark_rerun`), then run the command once and say how it went."""
    mark_rerun()
    try:
        done = subprocess.run(kickstart_command(), capture_output=True, text=True, timeout=KICKSTART_TIMEOUT_SEC, check=False)
    except (OSError, subprocess.TimeoutExpired) as error:
        return Kicked(None, str(error))
    return Kicked(done.returncode, (done.stderr or done.stdout).strip())
