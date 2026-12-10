"""The resident backend as `cpc retier` stops and starts it: the LaunchAgent that runs it, `launchctl`, and whether its
port answers. Called by `retier.py`.

The LaunchAgent's name differs from machine to machine, so it is found by what it runs: the plist whose working folder is
this checkout and whose arguments start `backend.main:app`.
"""

from __future__ import annotations

import os
import plistlib
import socket
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

#: Where the user's LaunchAgents are
LAUNCH_AGENTS_DIR = Path.home() / "Library" / "LaunchAgents"
#: What the arguments of the backend's LaunchAgent start
APP = "backend.main:app"
#: `launchctl print` ends with this when no service has the name
NO_SUCH_SERVICE = 113
#: How long to wait for a stopped service to be gone, and how often to look
STOP_WAIT_SEC = 60.0
STOP_POLL_SEC = 0.5
#: How often a start that fails is tried (= launchd refuses for a moment after a stop), and the pause between
START_ATTEMPTS = 10
START_PAUSE_SEC = 1.0
#: How long to wait for something to answer on a port before taking it as free
PROBE_TIMEOUT_SEC = 1.0
#: The backend's port when nothing names one
DEFAULT_PORT = 8765
REPO_ROOT = Path(__file__).resolve().parents[2]


@dataclass(frozen=True)
class LaunchAgent:
    """One LaunchAgent: its name, its file, the port its arguments give the backend and the platform root its
    environment sets (None for either it does not say)."""

    label: str
    plist: Path
    port: int | None
    platform_root: str | None


def backend_agents(label: str | None = None) -> list[LaunchAgent]:
    """The LaunchAgents that run this checkout's backend; with `label`, the ones of that name whatever they run."""
    found = []
    for plist in sorted(LAUNCH_AGENTS_DIR.glob("*.plist")):
        try:
            with plist.open("rb") as file:
                content = plistlib.load(file)
        except Exception:  # noqa: BLE001 - another program's broken file is not the backend's
            continue
        if not isinstance(content, dict) or not isinstance(content.get("Label"), str):
            continue
        arguments = [str(argument) for argument in content.get("ProgramArguments") or []]
        if label is not None:
            if content["Label"] != label:
                continue
        elif APP not in arguments or not _is_this_checkout(content.get("WorkingDirectory")):
            continue
        environment = content.get("EnvironmentVariables")
        root = environment.get("AGENT_PLATFORM_ROOT") if isinstance(environment, dict) else None
        found.append(LaunchAgent(content["Label"], plist, _port_of(arguments), root if isinstance(root, str) else None))
    return found


def configured_port() -> int:
    """The port when no LaunchAgent says one: `PWA_PORT`, the `PORT` of the checkout's `.env`, else the default."""
    if os.environ.get("PWA_PORT", "").isdigit():
        return int(os.environ["PWA_PORT"])
    env_file = REPO_ROOT / ".env"
    for line in env_file.read_text(encoding="utf-8").splitlines() if env_file.is_file() else []:
        name, _, value = line.partition("=")
        if name.strip() == "PORT" and value.strip().isdigit():
            return int(value.strip())
    return DEFAULT_PORT


def stop(agent: LaunchAgent) -> bool:
    """Unload the service and wait until launchd no longer knows it. → False when it is still there after the wait."""
    target = f"gui/{os.getuid()}/{agent.label}"
    launchctl("bootout", target)
    deadline = time.monotonic() + STOP_WAIT_SEC
    while launchctl("print", target) != NO_SUCH_SERVICE:
        if time.monotonic() >= deadline:
            return False
        time.sleep(STOP_POLL_SEC)
    return True


def start(agent: LaunchAgent) -> bool:
    """Load the service again from its file. → False when it could not be loaded and is not loaded already."""
    domain = f"gui/{os.getuid()}"
    for attempt in range(START_ATTEMPTS):
        if attempt:
            time.sleep(START_PAUSE_SEC)
        if launchctl("bootstrap", domain, str(agent.plist)) == 0 or launchctl("print", f"{domain}/{agent.label}") == 0:
            return True
    return False


def launchctl(*arguments: str) -> int:
    """Run `launchctl` and give its exit status; what it prints is dropped."""
    try:
        return subprocess.run(["/bin/launchctl", *arguments], capture_output=True, check=False).returncode
    except OSError:
        return 127


def answers(port: int) -> bool:
    """Whether something accepts a connection on the local `port`."""
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=PROBE_TIMEOUT_SEC):
            return True
    except OSError:
        return False


def _is_this_checkout(folder: object) -> bool:
    return isinstance(folder, str) and Path(folder).expanduser().resolve() == REPO_ROOT


def _port_of(arguments: list[str]) -> int | None:
    for at, argument in enumerate(arguments):
        name, equals, value = argument.partition("=")
        if name == "--port":
            if not equals:
                value = arguments[at + 1] if at + 1 < len(arguments) else ""
            return int(value) if value.isdigit() else None
    return None
