"""The one command a `peer-update` runs on this machine: start the platform's update service through launchd.

Called by `routes/peer_update.py`. The command is fixed: nothing the other machine sends reaches it. Without `-k`, a service
that is already running is left alone (= launchd answers 0 and starts nothing), so a call during an update is harmless.
"""
from __future__ import annotations

import os
import subprocess
from dataclasses import dataclass

LAUNCHCTL = "/bin/launchctl"
#: The launchd label of the platform's update service (`manifest`'s `platform update`).
UPDATE_LABEL = "com.synforger.platform-update"
#: What launchctl answers for a label that is not loaded in the user's domain (`Could not find service`).
NO_SERVICE_EXIT_CODE = 113
#: Shorter than the caller's wait (`relay.CALL_TIMEOUT_SEC`), so that a launchctl that hangs is answered as a failure, not left unanswered.
KICKSTART_TIMEOUT_SEC = 5.0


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


def kick() -> Kicked:
    """Run the command once and say how it went."""
    try:
        done = subprocess.run(kickstart_command(), capture_output=True, text=True, timeout=KICKSTART_TIMEOUT_SEC, check=False)
    except (OSError, subprocess.TimeoutExpired) as error:
        return Kicked(None, str(error))
    return Kicked(done.returncode, (done.stderr or done.stdout).strip())
